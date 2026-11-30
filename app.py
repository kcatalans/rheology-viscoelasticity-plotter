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
Upload a **Kinexus/rSpace CSV** from an amplitude sweep or
frequency sweep.

The application automatically identifies the measurement and plots:

- **Storage modulus G′**
- **Loss modulus G″**

Both axes are displayed on a **linear scale**.
"""
)


# ============================================================
# EXPECTED KINEXUS COLUMNS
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
    Read Kinexus/rSpace CSV.

    Typical Kinexus exports use:
        separator = ;
        decimal = ,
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

    # Clean column names
    df.columns = (
        df.columns
        .astype(str)
        .str.strip()
    )

    return df


def detect_measurement_type(df):
    """
    Detect whether the uploaded file is an amplitude sweep
    or frequency sweep.
    """

    # First try Action Name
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

    # Backup detection from column behavior

    if STRAIN_COL in df.columns and FREQUENCY_COL in df.columns:

        strain = pd.to_numeric(
            df[STRAIN_COL],
            errors="coerce"
        )

        frequency = pd.to_numeric(
            df[FREQUENCY_COL],
            errors="coerce"
        )

        n_strain = strain.nunique()
        n_frequency = frequency.nunique()

        if n_strain > n_frequency:
            return "Amplitude Sweep"

        if n_frequency > n_strain:
            return "Frequency Sweep"

    return None


def clean_numeric_columns(df, columns):
    """
    Convert selected columns to numerical values.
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
    # DETECT MEASUREMENT
    # --------------------------------------------------------

    measurement_type = detect_measurement_type(df)

    if measurement_type is None:

        st.error(
            "The measurement type could not be detected."
        )

        st.write("Columns found in the CSV:")

        st.write(df.columns.tolist())

        st.stop()


    st.success(
        f"Detected measurement: {measurement_type}"
    )


    # --------------------------------------------------------
    # DEFINE X AXIS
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
        col
        for col in required_columns
        if col not in df.columns
    ]

    if missing_columns:

        st.error(
            "Required rheology columns were not found:"
        )

        for column in missing_columns:
            st.write(f"- {column}")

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
            "No valid numerical data were found."
        )

        st.stop()


    # Sort low -> high X values
    df_plot = df_plot.sort_values(
        by=x_col,
        ascending=True
    )


    # --------------------------------------------------------
    # SAMPLE INFORMATION
    # --------------------------------------------------------

    sample_name = Path(
        uploaded_file.name
    ).stem

    if SAMPLE_COL in df.columns:

        sample_values = (
            df[SAMPLE_COL]
            .dropna()
            .astype(str)
            .unique()
        )

        if len(sample_values) > 0:
            sample_name_from_file = sample_values[0]
        else:
            sample_name_from_file = sample_name

    else:

        sample_name_from_file = sample_name


    # --------------------------------------------------------
    # SUMMARY
    # --------------------------------------------------------

    col1, col2, col3 = st.columns(3)

    with col1:

        st.metric(
            "Measurement",
            measurement_type
        )

    with col2:

        st.metric(
            "Data points",
            len(df_plot)
        )

    with col3:

        st.metric(
            "Sample",
            sample_name_from_file
        )


    # --------------------------------------------------------
    # DATA PREVIEW
    # --------------------------------------------------------

    with st.expander(
        "Show rheology data"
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
            use_container_width=True
        )


    # ========================================================
    # PLOT SETTINGS
    # ========================================================

    st.subheader("Plot settings")

    left, right = st.columns(2)


    with left:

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


    with right:

        show_markers = st.checkbox(
            "Show data points",
            value=True
        )

        show_grid = st.checkbox(
            "Show grid",
            value=False
        )

        show_title = st.checkbox(
            "Show plot title",
            value=True
        )


    # --------------------------------------------------------
    # ADVANCED SETTINGS
    # --------------------------------------------------------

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
            "Set custom axis limits"
        )

        if custom_limits:

            xmin_default = float(
                df_plot[x_col].min()
            )

            xmax_default = float(
                df_plot[x_col].max()
            )

            ymax_data = max(
                df_plot[GP_COL].max(),
                df_plot[GPP_COL].max()
            )

            xmin = st.number_input(
                "X minimum",
                value=xmin_default
            )

            xmax = st.number_input(
                "X maximum",
                value=xmax_default
            )

            ymin = st.number_input(
                "Y minimum",
                value=0.0
            )

            ymax = st.number_input(
                "Y maximum",
                value=float(ymax_data * 1.1)
            )


    # ========================================================
    # CREATE FIGURE
    # ========================================================

    fig, ax = plt.subplots(
        figsize=(8, 5.5)
    )


    # Markers

    if show_markers:

        gp_marker = "o"
        gpp_marker = "s"

    else:

        gp_marker = None
        gpp_marker = None


    # G PRIME

    ax.plot(
        df_plot[x_col],
        df_plot[GP_COL],
        marker=gp_marker,
        markersize=marker_size,
        linewidth=line_width,
        label="G′"
    )


    # G DOUBLE PRIME

    ax.plot(
        df_plot[x_col],
        df_plot[GPP_COL],
        marker=gpp_marker,
        markersize=marker_size,
        linewidth=line_width,
        label="G″"
    )


    # ========================================================
    # LINEAR SCALE
    # ========================================================

    ax.set_xscale("linear")
    ax.set_yscale("linear")


    # --------------------------------------------------------
    # LABELS
    # --------------------------------------------------------

    ax.set_xlabel(
        x_label,
        fontsize=12
    )

    ax.set_ylabel(
        y_label,
        fontsize=12
    )


    if show_title:

        ax.set_title(
            plot_title,
            fontsize=14
        )


    # --------------------------------------------------------
    # LEGEND
    # --------------------------------------------------------

    ax.legend(
        frameon=False,
        fontsize=11
    )


    # --------------------------------------------------------
    # GRID
    # --------------------------------------------------------

    if show_grid:

        ax.grid(
            True,
            alpha=0.25
        )


    # --------------------------------------------------------
    # CUSTOM LIMITS
    # --------------------------------------------------------

    if custom_limits:

        if xmax > xmin:
            ax.set_xlim(
                xmin,
                xmax
            )

        else:
            st.warning(
                "X maximum must be greater than X minimum."
            )

        if ymax > ymin:
            ax.set_ylim(
                ymin,
                ymax
            )

        else:
            st.warning(
                "Y maximum must be greater than Y minimum."
            )


    # --------------------------------------------------------
    # STYLE
    # --------------------------------------------------------

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    ax.tick_params(
        direction="out"
    )

    fig.tight_layout()


    # ========================================================
    # DISPLAY
    # ========================================================

    st.subheader("Rheology plot")

    st.pyplot(
        fig,
        use_container_width=False
    )


    # ========================================================
    # EXPORT
    # ========================================================

    png_buffer = create_png(fig)

    st.download_button(
        label="Download plot as PNG (300 dpi)",
        data=png_buffer,
        file_name=output_filename,
        mime="image/png"
    )


    # --------------------------------------------------------
    # DATA EXPORT
    # --------------------------------------------------------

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

    csv_output = export_df.to_csv(
        index=False
    ).encode("utf-8")

    st.download_button(
        label="Download cleaned data as CSV",
        data=csv_output,
        file_name="cleaned_rheology_data.csv",
        mime="text/csv"
    )


    # Free figure memory
    plt.close(fig)
