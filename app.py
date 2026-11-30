import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
from io import BytesIO
from pathlib import Path


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Rheology Plotter",
    page_icon="📈",
    layout="wide",
)

st.title("Rheology Plotter")

st.markdown(
    """
Upload a **Kinexus/rSpace CSV file** from an amplitude sweep or
frequency sweep.

The application automatically identifies the measurement type and
plots the storage modulus **G′** and loss modulus **G″**.
"""
)


# ============================================================
# EXPECTED KINEXUS/RSPACE COLUMNS
# ============================================================

STRAIN_COL = "Complex shear strain(%)"
FREQUENCY_COL = "Frequency(Hz)"

GP_COL = "Shear modulus (elastic component)(Pa)"
GPP_COL = "Shear modulus (viscous component)(Pa)"

ACTION_COL = "Action Name"
SAMPLE_COL = "Sample Description"


# ============================================================
# FUNCTIONS
# ============================================================

def read_kinexus_csv(file):
    """
    Read a Kinexus/rSpace CSV file.

    Common export format:
    - Semicolon separator
    - Decimal comma
    """

    try:
        df = pd.read_csv(
            file,
            sep=";",
            decimal=",",
            encoding="utf-8-sig"
        )

    except UnicodeDecodeError:
        file.seek(0)

        df = pd.read_csv(
            file,
            sep=";",
            decimal=",",
            encoding="latin1"
        )

    # Remove leading and trailing spaces from column names
    df.columns = (
        df.columns
        .astype(str)
        .str.strip()
    )

    return df


def detect_measurement_type(df):
    """
    Identify whether the file contains an amplitude sweep
    or a frequency sweep.
    """

    # Primary method: inspect the Action Name column
    if ACTION_COL in df.columns:

        actions = (
            df[ACTION_COL]
            .astype(str)
            .str.lower()
            .str.cat(sep=" ")
        )

        if "amplitude" in actions:
            return "Amplitude Sweep"

        if "frequency" in actions:
            return "Frequency Sweep"

    # Backup method: inspect how strain and frequency vary
    if STRAIN_COL in df.columns and FREQUENCY_COL in df.columns:

        strain = pd.to_numeric(
            df[STRAIN_COL],
            errors="coerce"
        )

        frequency = pd.to_numeric(
            df[FREQUENCY_COL],
            errors="coerce"
        )

        number_of_strain_values = strain.nunique()
        number_of_frequency_values = frequency.nunique()

        if number_of_strain_values > number_of_frequency_values:
            return "Amplitude Sweep"

        if number_of_frequency_values > number_of_strain_values:
            return "Frequency Sweep"

    return None


def clean_numeric_columns(df, columns):
    """
    Convert selected columns to numeric values and remove rows
    containing invalid or missing values.
    """

    cleaned = df.copy()

    for column in columns:
        cleaned[column] = pd.to_numeric(
            cleaned[column],
            errors="coerce"
        )

    cleaned = cleaned.dropna(
        subset=columns
    )

    return cleaned


def create_png(fig):
    """
    Convert the Matplotlib figure into a 300-dpi PNG file.
    """

    buffer = BytesIO()

    fig.savefig(
        buffer,
        format="png",
        dpi=300,
        bbox_inches="tight"
    )

    buffer.seek(0)

    return buffer


# ============================================================
# FILE UPLOAD
# ============================================================

uploaded_file = st.file_uploader(
    "Upload Kinexus/rSpace CSV",
    type=["csv"]
)


if uploaded_file is not None:

    # --------------------------------------------------------
    # READ FILE
    # --------------------------------------------------------

    try:
        df = read_kinexus_csv(uploaded_file)

    except Exception as error:
        st.error(
            f"Could not read the CSV file.\n\n{error}"
        )

        st.stop()


    # --------------------------------------------------------
    # DETECT MEASUREMENT TYPE
    # --------------------------------------------------------

    measurement_type = detect_measurement_type(df)

    if measurement_type is None:
        st.error(
            "The measurement type could not be detected."
        )

        st.write("Columns found in the CSV file:")
        st.write(df.columns.tolist())

        st.stop()

    st.success(
        f"Detected measurement: {measurement_type}"
    )


    # --------------------------------------------------------
    # DEFINE X-AXIS AND OUTPUT NAMES
    # --------------------------------------------------------

    if measurement_type == "Amplitude Sweep":

        x_col = STRAIN_COL
        x_label_default = "Strain (%)"
        default_title = "Amplitude Sweep"
        output_filename = "amplitude_sweep.png"

    else:

        x_col = FREQUENCY_COL
        x_label_default = "Frequency (Hz)"
        default_title = "Frequency Sweep"
        output_filename = "frequency_sweep.png"


    # --------------------------------------------------------
    # CHECK REQUIRED COLUMNS
    # --------------------------------------------------------

    required_columns = [
        x_col,
        GP_COL,
        GPP_COL
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:

        st.error(
            "The following required rheology columns were not found:"
        )

        for column in missing_columns:
            st.write(f"- {column}")

        st.write("Available columns:")
        st.write(df.columns.tolist())

        st.stop()


    # --------------------------------------------------------
    # CLEAN DATA
    # --------------------------------------------------------

    df_plot = clean_numeric_columns(
        df,
        required_columns
    )

    if df_plot.empty:

        st.error(
            "No valid numerical rheology data were found."
        )

        st.stop()

    # Sort X values from low to high
    df_plot = df_plot.sort_values(
        by=x_col,
        ascending=True
    ).reset_index(drop=True)


    # ========================================================
    # SAMPLE INFORMATION
    # ========================================================

    sample_name = Path(
        uploaded_file.name
    ).stem

    if SAMPLE_COL in df.columns:

        sample_values = (
            df[SAMPLE_COL]
            .dropna()
            .astype(str)
            .str.strip()
        )

        sample_values = sample_values[
            sample_values != ""
        ].unique()

        if len(sample_values) > 0:
            sample_name_from_file = sample_values[0]
        else:
            sample_name_from_file = sample_name

    else:
        sample_name_from_file = sample_name


    info_col1, info_col2, info_col3 = st.columns(3)

    with info_col1:
        st.metric(
            "Measurement",
            measurement_type
        )

    with info_col2:
        st.metric(
            "Valid data points",
            len(df_plot)
        )

    with info_col3:
        st.metric(
            "Sample",
            sample_name_from_file
        )


    # ========================================================
    # DATA PREVIEW
    # ========================================================

    with st.expander(
        "Show cleaned rheology data"
    ):

        preview = df_plot[
            [
                x_col,
                GP_COL,
                GPP_COL
            ]
        ].copy()

        preview.columns = [
            x_label_default,
            "G′ (Pa)",
            "G″ (Pa)"
        ]

        st.dataframe(
            preview,
            use_container_width=True,
            hide_index=True
        )


    # ========================================================
    # FREQUENCY-SWEEP DATA ANALYSIS
    # ========================================================

    if measurement_type == "Frequency Sweep":

        st.subheader("Frequency sweep analysis")

        frequency_min = float(
            df_plot[FREQUENCY_COL].min()
        )

        frequency_max = float(
            df_plot[FREQUENCY_COL].max()
        )

        number_of_points = len(df_plot)

        # Arithmetic mean across all frequency points
        gp_mean = float(
            df_plot[GP_COL].mean()
        )

        gpp_mean = float(
            df_plot[GPP_COL].mean()
        )

        # Sample standard deviation: pandas uses ddof=1 by default
        gp_sd = float(
            df_plot[GP_COL].std()
        )

        gpp_sd = float(
            df_plot[GPP_COL].std()
        )

        gp_min = float(
            df_plot[GP_COL].min()
        )

        gp_max = float(
            df_plot[GP_COL].max()
        )

        gpp_min = float(
            df_plot[GPP_COL].min()
        )

        gpp_max = float(
            df_plot[GPP_COL].max()
        )

        st.write(
            f"Statistics calculated across the complete measured "
            f"frequency range of **{frequency_min:g}–{frequency_max:g} Hz** "
            f"using **{number_of_points} valid frequency points**."
        )

        analysis_col1, analysis_col2 = st.columns(2)

        with analysis_col1:

            st.metric(
                "Mean G′",
                f"{gp_mean:.2f} Pa"
            )

            st.caption(
                f"Mean ± SD: {gp_mean:.2f} ± {gp_sd:.2f} Pa"
            )

        with analysis_col2:

            st.metric(
                "Mean G″",
                f"{gpp_mean:.2f} Pa"
            )

            st.caption(
                f"Mean ± SD: {gpp_mean:.2f} ± {gpp_sd:.2f} Pa"
            )


        # ----------------------------------------------------
        # VALUE CLOSEST TO 1 HZ
        # ----------------------------------------------------

        closest_to_one_hz_index = (
            df_plot[FREQUENCY_COL] - 1.0
        ).abs().idxmin()

        one_hz_row = df_plot.loc[
            closest_to_one_hz_index
        ]

        measured_reference_frequency = float(
            one_hz_row[FREQUENCY_COL]
        )

        gp_at_reference_frequency = float(
            one_hz_row[GP_COL]
        )

        gpp_at_reference_frequency = float(
            one_hz_row[GPP_COL]
        )

        st.markdown("#### Reference values near 1 Hz")

        reference_col1, reference_col2, reference_col3 = st.columns(3)

        with reference_col1:

            st.metric(
                "Measured frequency",
                f"{measured_reference_frequency:g} Hz"
            )

        with reference_col2:

            st.metric(
                "G′ near 1 Hz",
                f"{gp_at_reference_frequency:.2f} Pa"
            )

        with reference_col3:

            st.metric(
                "G″ near 1 Hz",
                f"{gpp_at_reference_frequency:.2f} Pa"
            )

        if measured_reference_frequency != 1.0:

            st.info(
                "The CSV does not contain a point at exactly 1 Hz. "
                f"The closest measured frequency, "
                f"{measured_reference_frequency:g} Hz, is shown instead."
            )


        # ----------------------------------------------------
        # ANALYSIS SUMMARY TABLE
        # ----------------------------------------------------

        summary_df = pd.DataFrame(
            {
                "Parameter": [
                    "G′",
                    "G″"
                ],
                "Mean (Pa)": [
                    gp_mean,
                    gpp_mean
                ],
                "SD (Pa)": [
                    gp_sd,
                    gpp_sd
                ],
                "Minimum (Pa)": [
                    gp_min,
                    gpp_min
                ],
                "Maximum (Pa)": [
                    gp_max,
                    gpp_max
                ],
                "Value near 1 Hz (Pa)": [
                    gp_at_reference_frequency,
                    gpp_at_reference_frequency
                ]
            }
        )

        st.markdown("#### Statistical summary")

        st.dataframe(
            summary_df.round(3),
            use_container_width=True,
            hide_index=True
        )


        # ----------------------------------------------------
        # RECOMMENDED REPORTING TEXT
        # ----------------------------------------------------

        st.markdown("#### Suggested reporting")

        reporting_text = (
            f"Across the measured frequency range of "
            f"{frequency_min:g}–{frequency_max:g} Hz "
            f"(n = {number_of_points} frequency points), "
            f"the mean storage modulus G′ was "
            f"{gp_mean:.2f} ± {gp_sd:.2f} Pa and the mean loss modulus "
            f"G″ was {gpp_mean:.2f} ± {gpp_sd:.2f} Pa. "
            f"At {measured_reference_frequency:g} Hz, G′ and G″ were "
            f"{gp_at_reference_frequency:.2f} Pa and "
            f"{gpp_at_reference_frequency:.2f} Pa, respectively."
        )

        st.info(reporting_text)


        # ----------------------------------------------------
        # DOWNLOAD FREQUENCY ANALYSIS
        # ----------------------------------------------------

        summary_export_df = summary_df.copy()

        summary_export_df.insert(
            1,
            "Frequency range minimum (Hz)",
            frequency_min
        )

        summary_export_df.insert(
            2,
            "Frequency range maximum (Hz)",
            frequency_max
        )

        summary_export_df.insert(
            3,
            "Number of frequency points",
            number_of_points
        )

        summary_export_df.insert(
            4,
            "Reference frequency (Hz)",
            measured_reference_frequency
        )

        summary_csv = summary_export_df.to_csv(
            index=False
        ).encode("utf-8")

        st.download_button(
            label="Download frequency analysis as CSV",
            data=summary_csv,
            file_name="frequency_sweep_analysis.csv",
            mime="text/csv"
        )


    # ========================================================
    # PLOT SETTINGS
    # ========================================================

    st.subheader("Plot settings")

    settings_left, settings_middle, settings_right = st.columns(3)


    # --------------------------------------------------------
    # TEXT SETTINGS
    # --------------------------------------------------------

    with settings_left:

        st.markdown("#### Text")

        plot_title = st.text_input(
            "Plot title",
            default_title
        )

        x_label = st.text_input(
            "X-axis label",
            x_label_default
        )

        y_label = st.text_input(
            "Y-axis label",
            "Modulus (Pa)"
        )

        show_title = st.checkbox(
            "Show plot title",
            value=True
        )


    # --------------------------------------------------------
    # AXIS SCALE SETTINGS
    # --------------------------------------------------------

    with settings_middle:

        st.markdown("#### Axis scale")

        x_scale = st.selectbox(
            "X-axis scale",
            [
                "Linear",
                "Logarithmic"
            ],
            index=0
        )

        y_scale = st.selectbox(
            "Y-axis scale",
            [
                "Linear",
                "Logarithmic"
            ],
            index=0
        )

        show_grid = st.checkbox(
            "Show grid",
            value=False
        )

        show_markers = st.checkbox(
            "Show data points",
            value=True
        )


    # --------------------------------------------------------
    # CURVE SETTINGS
    # --------------------------------------------------------

    with settings_right:

        st.markdown("#### Curve appearance")

        gp_color = st.color_picker(
            "G′ color",
            "#1f77b4"
        )

        gpp_color = st.color_picker(
            "G″ color",
            "#ff7f0e"
        )

        gp_legend = st.text_input(
            "G′ legend name",
            "G′"
        )

        gpp_legend = st.text_input(
            "G″ legend name",
            "G″"
        )


    # ========================================================
    # FONT SETTINGS
    # ========================================================

    st.subheader("Font sizes")

    font_col1, font_col2, font_col3, font_col4 = st.columns(4)

    with font_col1:

        title_font_size = st.slider(
            "Title font size",
            min_value=8,
            max_value=30,
            value=14
        )

    with font_col2:

        label_font_size = st.slider(
            "Axis-label font size",
            min_value=8,
            max_value=24,
            value=12
        )

    with font_col3:

        tick_font_size = st.slider(
            "Axis-number font size",
            min_value=6,
            max_value=20,
            value=10
        )

    with font_col4:

        legend_font_size = st.slider(
            "Legend font size",
            min_value=6,
            max_value=20,
            value=11
        )


    # ========================================================
    # ADVANCED PLOT SETTINGS
    # ========================================================

    with st.expander(
        "Advanced plot settings"
    ):

        line_width = st.slider(
            "Line width",
            min_value=0.5,
            max_value=5.0,
            value=2.0,
            step=0.5
        )

        marker_size = st.slider(
            "Marker size",
            min_value=2,
            max_value=12,
            value=5
        )

        custom_limits = st.checkbox(
            "Set custom axis limits",
            value=False
        )

        if custom_limits:

            xmin_default = float(
                df_plot[x_col].min()
            )

            xmax_default = float(
                df_plot[x_col].max()
            )

            ymin_default = float(
                min(
                    df_plot[GP_COL].min(),
                    df_plot[GPP_COL].min()
                )
            )

            ymax_default = float(
                max(
                    df_plot[GP_COL].max(),
                    df_plot[GPP_COL].max()
                )
            )

            limit_col1, limit_col2 = st.columns(2)

            with limit_col1:

                xmin = st.number_input(
                    "X minimum",
                    value=xmin_default
                )

                xmax = st.number_input(
                    "X maximum",
                    value=xmax_default
                )

            with limit_col2:

                ymin = st.number_input(
                    "Y minimum",
                    value=ymin_default
                )

                ymax = st.number_input(
                    "Y maximum",
                    value=ymax_default
                )


    # ========================================================
    # VALIDATE LOGARITHMIC SCALE
    # ========================================================

    if x_scale == "Logarithmic":

        if (df_plot[x_col] <= 0).any():

            st.error(
                "The X-axis contains zero or negative values. "
                "These values cannot be displayed on a logarithmic scale."
            )

            st.stop()


    if y_scale == "Logarithmic":

        if (
            (df_plot[GP_COL] <= 0).any()
            or
            (df_plot[GPP_COL] <= 0).any()
        ):

            st.error(
                "G′ or G″ contains zero or negative values. "
                "These values cannot be displayed on a logarithmic scale."
            )

            st.stop()


    # ========================================================
    # CREATE FIGURE
    # ========================================================

    fig, ax = plt.subplots(
        figsize=(8, 5.5)
    )


    # --------------------------------------------------------
    # SELECT MARKERS
    # --------------------------------------------------------

    if show_markers:

        gp_marker = "o"
        gpp_marker = "s"

    else:

        gp_marker = None
        gpp_marker = None


    # --------------------------------------------------------
    # PLOT G PRIME
    # --------------------------------------------------------

    ax.plot(
        df_plot[x_col],
        df_plot[GP_COL],
        color=gp_color,
        marker=gp_marker,
        markersize=marker_size,
        linewidth=line_width,
        label=gp_legend
    )


    # --------------------------------------------------------
    # PLOT G DOUBLE PRIME
    # --------------------------------------------------------

    ax.plot(
        df_plot[x_col],
        df_plot[GPP_COL],
        color=gpp_color,
        marker=gpp_marker,
        markersize=marker_size,
        linewidth=line_width,
        label=gpp_legend
    )


    # ========================================================
    # APPLY AXIS SCALES
    # ========================================================

    if x_scale == "Linear":
        ax.set_xscale("linear")
    else:
        ax.set_xscale("log")

    if y_scale == "Linear":
        ax.set_yscale("linear")
    else:
        ax.set_yscale("log")


    # ========================================================
    # LABELS AND TITLE
    # ========================================================

    ax.set_xlabel(
        x_label,
        fontsize=label_font_size
    )

    ax.set_ylabel(
        y_label,
        fontsize=label_font_size
    )

    if show_title:

        ax.set_title(
            plot_title,
            fontsize=title_font_size
        )


    # ========================================================
    # AXIS NUMBERS
    # ========================================================

    ax.tick_params(
        axis="both",
        labelsize=tick_font_size,
        direction="out"
    )


    # ========================================================
    # LEGEND
    # ========================================================

    ax.legend(
        frameon=False,
        fontsize=legend_font_size
    )


    # ========================================================
    # GRID
    # ========================================================

    if show_grid:

        ax.grid(
            True,
            which="both",
            alpha=0.25
        )


    # ========================================================
    # CUSTOM AXIS LIMITS
    # ========================================================

    if custom_limits:

        valid_limits = True

        if xmax <= xmin:

            st.warning(
                "X maximum must be greater than X minimum."
            )

            valid_limits = False

        if ymax <= ymin:

            st.warning(
                "Y maximum must be greater than Y minimum."
            )

            valid_limits = False

        if x_scale == "Logarithmic" and xmin <= 0:

            st.warning(
                "X minimum must be greater than zero "
                "when using a logarithmic X-axis."
            )

            valid_limits = False

        if y_scale == "Logarithmic" and ymin <= 0:

            st.warning(
                "Y minimum must be greater than zero "
                "when using a logarithmic Y-axis."
            )

            valid_limits = False

        if valid_limits:

            ax.set_xlim(
                xmin,
                xmax
            )

            ax.set_ylim(
                ymin,
                ymax
            )


    # ========================================================
    # FIGURE STYLE
    # ========================================================

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    fig.tight_layout()


    # ========================================================
    # DISPLAY FIGURE
    # ========================================================

    st.subheader("Rheology plot")

    st.pyplot(
        fig,
        use_container_width=False
    )


    # ========================================================
    # DOWNLOAD FIGURE
    # ========================================================

    png_buffer = create_png(fig)

    st.download_button(
        label="Download plot as PNG (300 dpi)",
        data=png_buffer,
        file_name=output_filename,
        mime="image/png"
    )


    # ========================================================
    # DOWNLOAD CLEANED DATA
    # ========================================================

    export_df = df_plot[
        [
            x_col,
            GP_COL,
            GPP_COL
        ]
    ].copy()

    export_df.columns = [
        x_label_default,
        "G_prime_Pa",
        "G_double_prime_Pa"
    ]

    cleaned_csv = export_df.to_csv(
        index=False
    ).encode("utf-8")

    st.download_button(
        label="Download cleaned data as CSV",
        data=cleaned_csv,
        file_name="cleaned_rheology_data.csv",
        mime="text/csv"
    )


    # Close the Matplotlib figure to free memory
    plt.close(fig)
