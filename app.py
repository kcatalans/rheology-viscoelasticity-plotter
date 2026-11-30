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

    df.columns = (
        df.columns
        .astype(str)
        .str.strip()
    )

    return df


def detect_measurement_type(df):

    # Primary detection using Action Name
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

    # Backup detection based on changing variables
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

    # ========================================================
    # READ FILE
    # ========================================================

    try:

        df = read_kinexus_csv(
            uploaded_file
        )

    except Exception as error:

        st.error(
            f"Could not read the CSV file.\n\n{error}"
        )

        st.stop()


    # ========================================================
    # DETECT MEASUREMENT TYPE
    # ========================================================

    measurement_type = detect_measurement_type(
        df
    )

    if measurement_type is None:

        st.error(
            "The measurement type could not be detected."
        )

        st.write(
            "Columns found in the CSV file:"
        )

        st.write(
            df.columns.tolist()
        )

        st.stop()


    st.success(
        f"Detected measurement: {measurement_type}"
    )


    # ========================================================
    # SELECT X VARIABLE
    # ========================================================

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


    # ========================================================
    # CHECK REQUIRED COLUMNS
    # ========================================================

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
            st.write(
                f"- {column}"
            )

        st.write(
            "Available columns:"
        )

        st.write(
            df.columns.tolist()
        )

        st.stop()


    # ========================================================
    # CLEAN DATA
    # ========================================================

    df_plot = clean_numeric_columns(
        df,
        required_columns
    )

    if df_plot.empty:

        st.error(
            "No valid numerical rheology data were found."
        )

        st.stop()


    # Sort X-axis from low to high
    df_plot = (
        df_plot
        .sort_values(
            by=x_col,
            ascending=True
        )
        .reset_index(drop=True)
    )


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

            sample_name_from_file = (
                sample_values[0]
            )

        else:

            sample_name_from_file = (
                sample_name
            )

    else:

        sample_name_from_file = (
            sample_name
        )


    # ========================================================
    # FILE SUMMARY
    # ========================================================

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
    # FREQUENCY SWEEP ANALYSIS
    # ========================================================

    if measurement_type == "Frequency Sweep":

        st.subheader(
            "Frequency sweep analysis"
        )


        # ----------------------------------------------------
        # FREQUENCY RANGE
        # ----------------------------------------------------

        frequency_min = float(
            df_plot[
                FREQUENCY_COL
            ].min()
        )


        frequency_max = float(
            df_plot[
                FREQUENCY_COL
            ].max()
        )


        number_of_points = len(
            df_plot
        )


        # ----------------------------------------------------
        # G PRIME STATISTICS
        # ----------------------------------------------------

        gp_mean = float(
            df_plot[
                GP_COL
            ].mean()
        )


        gp_sd = float(
            df_plot[
                GP_COL
            ].std()
        )


        gp_min = float(
            df_plot[
                GP_COL
            ].min()
        )


        gp_max = float(
            df_plot[
                GP_COL
            ].max()
        )


        # ----------------------------------------------------
        # G DOUBLE PRIME STATISTICS
        # ----------------------------------------------------

        gpp_mean = float(
            df_plot[
                GPP_COL
            ].mean()
        )


        gpp_sd = float(
            df_plot[
                GPP_COL
            ].std()
        )


        gpp_min = float(
            df_plot[
                GPP_COL
            ].min()
        )


        gpp_max = float(
            df_plot[
                GPP_COL
            ].max()
        )


        # ----------------------------------------------------
        # ANALYSIS DESCRIPTION
        # ----------------------------------------------------

        st.write(
            f"Statistics calculated across the complete "
            f"measured frequency range of "
            f"**{frequency_min:g}–{frequency_max:g} Hz** "
            f"using **{number_of_points} valid frequency points**."
        )


        # ----------------------------------------------------
        # MAIN REPORTED VALUES
        # ----------------------------------------------------

        analysis_col1, analysis_col2 = st.columns(2)


        with analysis_col1:

            st.metric(
                "Mean G′",
                f"{gp_mean:.2f} Pa"
            )

            st.caption(
                f"Mean ± SD: "
                f"{gp_mean:.2f} ± {gp_sd:.2f} Pa"
            )


        with analysis_col2:

            st.metric(
                "Mean G″",
                f"{gpp_mean:.2f} Pa"
            )

            st.caption(
                f"Mean ± SD: "
                f"{gpp_mean:.2f} ± {gpp_sd:.2f} Pa"
            )


        # ====================================================
        # VALUE CLOSEST TO 1 HZ
        # ====================================================

        closest_to_one_hz_index = (
            df_plot[
                FREQUENCY_COL
            ] - 1.0
        ).abs().idxmin()


        one_hz_row = df_plot.loc[
            closest_to_one_hz_index
        ]


        measured_reference_frequency = float(
            one_hz_row[
                FREQUENCY_COL
            ]
        )


        gp_at_reference_frequency = float(
            one_hz_row[
                GP_COL
            ]
       
