import os
import numpy as np
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment


# ============================================================
# USER SETTINGS
# ============================================================

folder = r"C:\Users\oa2414\PycharmProjects\Shock"

input_file = os.path.join(folder, "Input.xlsx")
output_file = os.path.join(folder, "_Shock_output.xlsx")

# Shock criterion:
# ABS(S_w slope - S_g slope) < shock_tolerance
shock_tolerance = 0.001


# ============================================================
# 1. CHECK INPUT FILE
# ============================================================

if not os.path.exists(input_file):
    raise FileNotFoundError(
        f"Input file not found:\n{input_file}"
    )


# ============================================================
# 2. READ INPUT.xlsx
# ============================================================

df = pd.read_excel(input_file)

print("======================================")
print("INPUT FILE")
print("======================================")
print(f"File: {input_file}")
print(f"Number of rows = {len(df)}")
print()


# ============================================================
# 3. CHECK REQUIRED COLUMNS
# ============================================================

required_columns = [
    "Sg",
    "Sw",
    "So",
    "lambda_w",
    "lambda_g",
    "lambda_t"
]

missing_columns = [
    column
    for column in required_columns
    if column not in df.columns
]

if missing_columns:
    raise ValueError(
        "The following required columns are missing:\n"
        + ", ".join(missing_columns)
    )


# ============================================================
# 4. CONVERT REQUIRED COLUMNS TO NUMERIC
# ============================================================

for column in required_columns:
    df[column] = pd.to_numeric(
        df[column],
        errors="coerce"
    )


# Remove rows where the important saturation data are missing
valid_state_mask = (
    df["Sg"].notna()
    & df["Sw"].notna()
    & df["So"].notna()
)

if not valid_state_mask.any():
    raise ValueError(
        "No valid saturation rows were found in Input.xlsx."
    )


# ============================================================
# 5. FIND RIGHT STATE
#
# Right state = row with minimum Sg
# ============================================================

right_index = df.loc[valid_state_mask, "Sg"].idxmin()

SwR = df.loc[right_index, "Sw"]
SgR = df.loc[right_index, "Sg"]

lambda_w_R = df.loc[right_index, "lambda_w"]
lambda_g_R = df.loc[right_index, "lambda_g"]
lambda_t_R = df.loc[right_index, "lambda_t"]


# Check lambda_t
if pd.isna(lambda_t_R) or lambda_t_R == 0:
    raise ValueError(
        "lambda_t of the right state is zero or missing."
    )


# Right-state fractional flows
fwR = lambda_w_R / lambda_t_R
fgR = lambda_g_R / lambda_t_R


# Excel row number:
# pandas index 0 = Excel row 2 because row 1 is header
right_excel_row = int(right_index) + 2


print("======================================")
print("RIGHT STATE")
print("======================================")
print(f"Excel row = {right_excel_row}")
print(f"SwR = {SwR}")
print(f"SgR = {SgR}")
print(f"fwR = {fwR}")
print(f"fgR = {fgR}")
print()


# ============================================================
# 6. CALCULATE FRACTIONAL FLOWS
#
# fw = lambda_w / lambda_t
# fg = lambda_g / lambda_t
# ============================================================

df["fw"] = np.where(
    df["lambda_t"] != 0,
    df["lambda_w"] / df["lambda_t"],
    np.nan
)

df["fg"] = np.where(
    df["lambda_t"] != 0,
    df["lambda_g"] / df["lambda_t"],
    np.nan
)


# ============================================================
# 7. CALCULATE SHOCK SLOPES
#
# S_w slope =
#
#       fw - fwR
# ---------------------
#       Sw - SwR
#
#
# S_g slope =
#
#       fg - fgR
# ---------------------
#       Sg - SgR
#
# ============================================================

delta_Sw = df["Sw"] - SwR
delta_Sg = df["Sg"] - SgR


df["S_w"] = np.where(
    delta_Sw != 0,
    (df["fw"] - fwR) / delta_Sw,
    np.nan
)


df["S_g"] = np.where(
    delta_Sg != 0,
    (df["fg"] - fgR) / delta_Sg,
    np.nan
)


# ============================================================
# 8. CALCULATE ABS(S_w - S_g)
# ============================================================

df["ABS(S_w - S_g)"] = np.abs(
    df["S_w"] - df["S_g"]
)


# Replace infinite values with NaN
calculation_columns = [
    "fw",
    "fg",
    "S_w",
    "S_g",
    "ABS(S_w - S_g)"
]

df[calculation_columns] = df[calculation_columns].replace(
    [np.inf, -np.inf],
    np.nan
)


# ============================================================
# 9. FIND ALL MINIMUM SHOCK STATES
#
# Shock criterion:
#
# ABS(S_w - S_g) < 0.001
#
# Filter below the tolerance, find the minimum, and keep all exact ties.
# ============================================================

shock_mask = (
    df["ABS(S_w - S_g)"].notna()
    & (df["ABS(S_w - S_g)"] < shock_tolerance)
)

shock_candidates = df.loc[shock_mask]

if not shock_candidates.empty:
    minimum_difference = shock_candidates["ABS(S_w - S_g)"].min()
    shock_rows = shock_candidates.loc[
        shock_candidates["ABS(S_w - S_g)"] == minimum_difference
    ].copy()
else:
    shock_rows = shock_candidates.copy()


# Add the original Excel row number
shock_rows.insert(
    0,
    "Excel_row",
    shock_rows.index + 2
)


print("======================================")
print("SHOCK SEARCH")
print("======================================")
print(
    f"Criterion: ABS(S_w - S_g) < "
    f"{shock_tolerance}"
)
print(f"Number of shock rows = {len(shock_rows)}")
print()


if len(shock_rows) > 0:

    print("======================================")
    print("SHOCK STATES")
    print("======================================")

    print(
        shock_rows[
            [
                "Excel_row",
                "Sw",
                "So",
                "Sg",
                "fw",
                "fg",
                "S_w",
                "S_g",
                "ABS(S_w - S_g)"
            ]
        ].to_string(index=False)
    )

else:

    print("No shock state satisfies the criterion.")


print()


# ============================================================
# 10. CREATE SHEET 1 TABLE
#
# Top section:
#   Right-state parameters
#
# Bottom section:
#   All minimum shock states
# ============================================================

right_state_summary = pd.DataFrame(
    {
        "Parameter": [
            "Right-state Excel row",
            "SwR",
            "SgR",
            "fwR",
            "fgR",
            "Shock tolerance",
            "Number of shock rows"
        ],

        "Value": [
            right_excel_row,
            SwR,
            SgR,
            fwR,
            fgR,
            shock_tolerance,
            len(shock_rows)
        ]
    }
)


# Only keep useful columns in shock summary
shock_summary_columns = [
    "Excel_row",
    "Sw",
    "So",
    "Sg",
    "fw",
    "fg",
    "S_w",
    "S_g",
    "ABS(S_w - S_g)"
]

shock_summary = shock_rows[
    shock_summary_columns
].copy()


# ============================================================
# 11. SAVE Shock_output.xlsx
# ============================================================

with pd.ExcelWriter(
    output_file,
    engine="openpyxl"
) as writer:

    # --------------------------------------------------------
    # Sheet 1: Shock Summary
    # --------------------------------------------------------

    right_state_summary.to_excel(
        writer,
        sheet_name="Shock_Summary",
        index=False,
        startrow=0
    )


    # Leave two blank rows between tables
    shock_table_startrow = (
        len(right_state_summary) + 3
    )


    shock_summary.to_excel(
        writer,
        sheet_name="Shock_Summary",
        index=False,
        startrow=shock_table_startrow
    )


    # --------------------------------------------------------
    # Sheet 2: Original input + calculation columns
    # --------------------------------------------------------

    df.to_excel(
        writer,
        sheet_name="Input_with_Shock",
        index=False
    )


# ============================================================
# 12. FORMAT OUTPUT FILE
# ============================================================

wb = load_workbook(output_file)


# ------------------------------------------------------------
# Colors / fonts
# ------------------------------------------------------------

header_fill = PatternFill(
    fill_type="solid",
    fgColor="D9EAF7"
)

shock_fill = PatternFill(
    fill_type="solid",
    fgColor="FFF2CC"
)

right_state_fill = PatternFill(
    fill_type="solid",
    fgColor="E2F0D9"
)

header_font = Font(
    bold=True
)


# ============================================================
# 13. FORMAT SHEET 1
# ============================================================

ws_summary = wb["Shock_Summary"]


# ------------------------------------------------------------
# Right-state table header
# ------------------------------------------------------------

for cell in ws_summary[1]:

    cell.font = header_font
    cell.fill = right_state_fill
    cell.alignment = Alignment(
        horizontal="center",
        vertical="center"
    )


# ------------------------------------------------------------
# Shock table header
#
# pandas startrow is zero-based.
# Excel row is startrow + 1.
# ------------------------------------------------------------

shock_header_excel_row = (
    shock_table_startrow + 1
)

for cell in ws_summary[shock_header_excel_row]:

    cell.font = header_font
    cell.fill = header_fill
    cell.alignment = Alignment(
        horizontal="center",
        vertical="center"
    )


# ------------------------------------------------------------
# Highlight all minimum shock-state rows
# ------------------------------------------------------------

first_shock_data_row = (
    shock_header_excel_row + 1
)

last_shock_data_row = (
    first_shock_data_row
    + len(shock_summary)
    - 1
)


if len(shock_summary) > 0:

    for row_number in range(
        first_shock_data_row,
        last_shock_data_row + 1
    ):

        for cell in ws_summary[row_number]:

            cell.fill = shock_fill


# ------------------------------------------------------------
# Column widths
# ------------------------------------------------------------

ws_summary.column_dimensions["A"].width = 24
ws_summary.column_dimensions["B"].width = 18

for column_letter in [
    "C",
    "D",
    "E",
    "F",
    "G",
    "H",
    "I"
]:

    ws_summary.column_dimensions[
        column_letter
    ].width = 18


# ============================================================
# 14. FORMAT SHEET 2
# ============================================================

ws_data = wb["Input_with_Shock"]


# Header formatting
for cell in ws_data[1]:

    cell.font = header_font
    cell.fill = header_fill
    cell.alignment = Alignment(
        horizontal="center",
        vertical="center"
    )


# Freeze header row
ws_data.freeze_panes = "A2"


# ------------------------------------------------------------
# Highlight all minimum shock rows
# ------------------------------------------------------------

for df_index in shock_rows.index:

    excel_row = int(df_index) + 2

    for cell in ws_data[excel_row]:

        cell.fill = shock_fill
        cell.font = Font(bold=True)


# ------------------------------------------------------------
# Highlight Right State row in green
#
# Do this only if the right state is NOT itself a shock row.
# ------------------------------------------------------------

if right_index not in shock_rows.index:

    for cell in ws_data[right_excel_row]:

        cell.fill = right_state_fill


# ============================================================
# 15. NUMBER FORMAT
# ============================================================

# Use enough decimal places to inspect the shock condition
for ws in [
    ws_summary,
    ws_data
]:

    for row in ws.iter_rows():

        for cell in row:

            if isinstance(
                cell.value,
                float
            ):

                cell.number_format = "0.00000000"


# ============================================================
# 16. ADJUST COLUMN WIDTHS IN SHEET 2
# ============================================================

for column_cells in ws_data.columns:

    column_letter = (
        column_cells[0].column_letter
    )

    max_length = 0

    for cell in column_cells:

        if cell.value is not None:

            cell_length = len(
                str(cell.value)
            )

            if cell_length > max_length:
                max_length = cell_length


    # Prevent extremely wide columns
    ws_data.column_dimensions[
        column_letter
    ].width = min(
        max(max_length + 2, 10),
        22
    )


# ============================================================
# 17. SAVE FORMATTED OUTPUT
# ============================================================

wb.save(output_file)


print("======================================")
print("OUTPUT CREATED")
print("======================================")
print(output_file)
print()


# Input.xlsx is read-only: preserve all original data.
print("======================================")
print("FINISHED")
print("======================================")
