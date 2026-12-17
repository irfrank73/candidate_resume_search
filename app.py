
import streamlit as st
import pandas as pd
import json
import re
import plotly.express as px
from pathlib import Path

# ==================================================
# 1. PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Resume Screening Platform",
    page_icon="📄",
    layout="wide"
)

st.title("📄 Resume Screening Platform")
st.caption("Search, explore, and evaluate candidate profiles.")

# ==================================================
# 2. FILE LOCATIONS AND DATA LOADING
# ==================================================

RESUME_DIR = Path("resumes")

possible_json_paths = [
    RESUME_DIR / "parsed_resumes_finala.json",
    Path("parsed_resumes_finala.json"),
    RESUME_DIR / "parsed_resumes_v3a.json",
    Path("parsed_resumes_v3a.json"),
    RESUME_DIR / "parsed_resumesa.json",
    Path("parsed_resumesa.json")
]

DATA_FILE = next(
    (path for path in possible_json_paths if path.exists()),
    None
)

if DATA_FILE is None:
    raise FileNotFoundError("No parsed resume JSON file found.")

print(f"Loading candidate data from: {DATA_FILE}")


@st.cache_data
def load_resumes(json_path):
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, dict) and "parsed_resumes" in data:
        data = data["parsed_resumes"]

    return data if isinstance(data, dict) else {}


if DATA_FILE is None:
    st.error(
        "Could not find a parsed resume JSON file. "
        "Expected parsed_resumes_v3a.json or parsed_resumesa.json "
        "in the project folder or resumes folder."
    )
    st.stop()

resumes = load_resumes(str(DATA_FILE))

# Display which JSON file Streamlit actually loaded
st.caption(f"Resume data source: {DATA_FILE.resolve()}")

if not resumes:
    st.info("No candidate records found in the JSON file.")
    st.stop()


# ==================================================
# 3. HELPER FUNCTIONS
# ==================================================

def get_text(value):

    if value is None:
        return ""

    if isinstance(value, list):
        return ", ".join(
            get_text(item) for item in value if item is not None
        )

    if isinstance(value, dict):
        return ", ".join(
            f"{key}: {get_text(val)}"
            for key, val in value.items()
            if val is not None
        )

    return str(value)


def get_list(value):

    if value is None:
        return []

    if isinstance(value, list):
        return [get_text(x) for x in value if x is not None]

    if isinstance(value, dict):
        return [get_text(value)]

    if isinstance(value, str):
        return [value] if value.strip() else []

    return [str(value)]


def normalize(value):
    return str(value).strip().casefold()


def normalize_filename(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def find_resume_file(filename, candidate_name):

    if not RESUME_DIR.exists():
        return None

    files = [
        f for f in RESUME_DIR.iterdir()
        if f.is_file()
        and f.suffix.lower() in {".pdf", ".docx"}
    ]

    possible_names = [
        Path(str(filename)).stem,
        candidate_name
    ]

    for name in possible_names:

        normalized = normalize_filename(name)

        if not normalized:
            continue

        for file in files:

            if normalize_filename(file.stem) == normalized:
                return file

    return None


def parse_experience(value):

    if isinstance(value, (int, float)):
        return float(value)

    if isinstance(value, str):

        match = re.search(r"\d+(?:\.\d+)?", value)

        if match:
            return float(match.group())

    return None


def find_nested_values(obj, target_keys):
    results = []

    if isinstance(obj, dict):

        for key, value in obj.items():

            if key.lower() in target_keys and value:
                results.extend(get_list(value))

            else:
                results.extend(
                    find_nested_values(value, target_keys)
                )

    elif isinstance(obj, list):

        for item in obj:
            results.extend(
                find_nested_values(item, target_keys)
            )

    return list(dict.fromkeys(results))


def get_employment_location(job):

    if not isinstance(job, dict):
        return None

    location_keys = [
        "location",
        "job_location",
        "work_location",
        "office_location",
        "city_location"
    ]

    for key in location_keys:

        value = job.get(key)

        if value:

            location = get_text(value).strip()

            if location:
                return location

    parts = []

    for key in ["city", "state", "country"]:

        value = job.get(key)

        if value:
            parts.append(get_text(value).strip())

    if parts:
        return ", ".join(parts)

    return None


def display_employment(job):

    if not isinstance(job, dict):
        st.write(get_text(job))
        return

    title = job.get("job_title") or "Position not specified"
    company = job.get("company") or "Organization not specified"

    start = job.get("start_date")
    end = job.get("end_date")

    if job.get("is_current") is True:
        end = "Present"

    dates = " – ".join(
        str(x) for x in [start, end] if x
    )

    st.markdown(f"**{title}**")
    st.markdown(f"*{company}*")

    if dates:
        st.caption(dates)

    job_location = get_employment_location(job)

    if job_location:
        st.caption(f"Location: {job_location}")

    responsibilities = job.get("responsibilities") or []

    if isinstance(responsibilities, str):
        responsibilities = [responsibilities]

    for responsibility in responsibilities:
        st.markdown(f"- {responsibility}")

    accomplishments = job.get("accomplishments") or []

    if accomplishments:

        metrics = []

        for accomplishment in accomplishments:

            if isinstance(accomplishment, dict):

                metric = accomplishment.get("metric", "")
                value = accomplishment.get("value", "")

                if metric or value:
                    metrics.append(f"**{metric}:** {value}")

            else:
                metrics.append(get_text(accomplishment))

        if metrics:

            st.markdown("**Selected Accomplishments**")

            for metric in metrics:
                st.markdown(f"- {metric}")

    st.divider()


def display_education(school):

    if not isinstance(school, dict):
        st.markdown(f"**{get_text(school)}**")
        return

    institution = school.get("institution") or "Institution not specified"
    degree = school.get("degree") or ""
    field = school.get("field_of_study") or ""
    graduation = school.get("graduation_date")

    st.markdown(f"**{institution}**")

    qualification = degree

    if field and field.lower() not in degree.lower():
        qualification += f" — {field}" if qualification else field

    if qualification:
        st.write(qualification)

    if graduation:
        st.caption(f"Graduated: {graduation}")


# ==================================================
# 4. NORMALIZE CANDIDATE DATA
# ==================================================

candidates = []

for filename, resume in resumes.items():

    if not isinstance(resume, dict):
        continue

    personal = resume.get("personal_information") or {}

    if not isinstance(personal, dict):
        personal = {}

    name = (
        personal.get("name")
        or personal.get("full_name")
        or " ".join(filter(None, [
            personal.get("first_name"),
            personal.get("last_name")
        ]))
        or Path(str(filename)).stem
    )

    personal_location = (
        personal.get("location")
        or personal.get("city")
        or None
    )

    # summary = (
    #     resume.get("professional_summary")
    #     or resume.get("summary")
    #     or ""
    # )

    experience = resume.get("employment_history") or []
    education = resume.get("education") or []

    if not isinstance(experience, list):
        experience = []

    if not isinstance(education, list):
        education = [education]

    skills = get_list(resume.get("skills"))
    industries = get_list(resume.get("industries"))
    certifications = get_list(resume.get("certifications"))

    strategies = find_nested_values(
        resume,
        {"strategy", "investment_strategy", "strategies"}
    )

    years = parse_experience(
        resume.get("total_years_experience")
    )

    current_role = next(
        (
            job for job in experience
            if isinstance(job, dict)
            and job.get("is_current") is True
        ),
        experience[0] if experience else {}
    )

    if not isinstance(current_role, dict):
        current_role = {}

    employer = current_role.get("company") or "Not specified"
    title = current_role.get("job_title") or "Not specified"

    employment_location = get_employment_location(current_role)

    if employment_location:
        location = employment_location
        location_source = "Most recent employment"

    elif personal_location:
        location = get_text(personal_location).strip()
        location_source = "Resume-provided location"

    else:
        location = "Not specified"
        location_source = "Not available"

    original_resume = find_resume_file(filename, name)

    candidates.append({
        "name": name,
        "filename": str(filename),
        "location": location,
        "location_source": location_source,
        "email": personal.get("email"),
        "phone": personal.get("phone"),
        "linkedin": personal.get("linkedin"),
        # "summary": get_text(summary),
        "employer": employer,
        "title": title,
        "years": years,
        "skills": skills,
        "industries": industries,
        "strategies": strategies,
        "certifications": certifications,
        "experience": experience,
        "education": education,
        "original_resume": original_resume,
        "searchable_text": get_text(resume).lower(),
        "raw": resume
    })

df = pd.DataFrame(candidates)

if df.empty:
    st.info("No usable candidate profiles were found.")
    st.stop()


# ==================================================
# 5. CANDIDATE OVERVIEW
# ==================================================

st.subheader("Candidate Overview")

col1, col2, col3 = st.columns(3)

col1.metric("Total Candidates", len(df))

col2.metric(
    "Locations",
    df.loc[
        df["location"] != "Not specified",
        "location"
    ].nunique()
)

col3.metric(
    "Industries",
    len(set(
        i for items in df["industries"] for i in items
    ))
)

st.divider()


# ==================================================
# 6. SEARCH MODE
# ==================================================

st.subheader("Find Candidates")

search_mode = st.radio(
    "How would you like to search?",
    [
        "Search by requisition",
        "Explore all candidates"
    ],
    horizontal=True
)

# Shared candidate search

search = st.text_input(
    "Keyword search",
    placeholder="Search names, employers, skills, education, or resume keywords..."
)


# ==================================================
# 7. SIDEBAR: SEARCH CRITERIA
# ==================================================

with st.sidebar:

    st.header("Search Criteria")

    locations = sorted(
        x for x in df["location"].dropna().unique()
        if x != "Not specified"
    )

    all_industries = sorted(set(
        i for items in df["industries"] for i in items
    ))

    all_strategies = sorted(set(
        s for items in df["strategies"] for s in items
    ))

    all_skills = sorted(set(
        s for items in df["skills"] for s in items
    ))

    # --------------------------------------------------
    # MODE A: REQUISITION SEARCH
    # --------------------------------------------------

    if search_mode == "Search by requisition":

        st.caption(
            "Define the role's required and preferred qualifications."
        )

        st.divider()

        st.subheader("Requisition")

        job_title = st.text_input(
            "Job Title",
            placeholder="e.g. Fundamental Equity Analyst"
        )

        st.divider()

        st.markdown("### Required qualifications")

        st.caption(
            "Candidates must match each category selected below. "
            "Multiple selections within a category use OR logic."
        )

        required_locations = st.multiselect(
            "Required Location",
            locations,
            help="Candidates must be located in at least one selected location."
        )

        required_industries = st.multiselect(
            "Required Industry",
            all_industries
        )

        required_skills = st.multiselect(
            "Required Skills",
            all_skills
        )

        required_years = st.number_input(
            "Required Years of Experience",
            min_value=0,
            value=0,
            step=1,
            help="Minimum years of experience required. Leave at 0 for no requirement."
        )

        required_strategies = st.multiselect(
            "Required Investment Strategy",
            all_strategies
        )

        st.divider()

        st.markdown("### Preferred qualifications")

        st.caption(
            "Candidates receive relevance points for each preferred "
            "qualification they match. These do not exclude anyone."
        )

        preferred_locations = st.multiselect(
            "Preferred Location",
            locations
        )

        preferred_industries = st.multiselect(
            "Preferred Industry",
            all_industries
        )

        preferred_skills = st.multiselect(
            "Preferred Skills",
            all_skills
        )

        preferred_years = st.number_input(
            "Preferred Years of Experience",
            min_value=0,
            value=0,
            step=1,
            help="Preferred minimum years of experience. Leave at 0 for no preference."
        )

        preferred_strategies = st.multiselect(
            "Preferred Investment Strategy",
            all_strategies
        )

        preferred_keywords = st.text_input(
            "Additional Preferred Keywords",
            placeholder="e.g. Python, financial modeling"
        )

    # --------------------------------------------------
    # MODE B: GENERAL CANDIDATE EXPLORATION
    # --------------------------------------------------

    else:

        st.caption(
            "Browse the entire candidate database using filters."
        )

        selected_locations = st.multiselect(
            "Professional Location",
            locations
        )

        selected_industries = st.multiselect(
            "Industry",
            all_industries
        )

        selected_strategies = st.multiselect(
            "Investment Strategy",
            all_strategies
        )

        known_experience = df["years"].dropna()

        if known_experience.empty:

            min_years = 0

            st.caption(
                "Years of experience filtering is unavailable "
                "because no numeric experience data was extracted."
            )

        else:

            min_years = st.slider(
                "Minimum Approximate Years of Experience",
                min_value=0,
                max_value=max(1, int(known_experience.max())),
                value=0
            )


# ==================================================
# 8. APPLY SEARCH AND FILTERS
# ==================================================

filtered = df.copy()

# Shared keyword search

if search:

    filtered = filtered[
        filtered["searchable_text"].str.contains(
            search,
            case=False,
            regex=False,
            na=False
        )
        |
        filtered["name"].str.contains(
            search,
            case=False,
            regex=False,
            na=False
        )
    ]


# ==================================================
# 9. REQUISITION MATCHING
# ==================================================

def matches_any(candidate_values, selected_values):

    if not selected_values:
        return True

    candidate_values = {
        normalize(x) for x in candidate_values
    }

    return any(
        normalize(x) in candidate_values
        for x in selected_values
    )


def get_preferred_matches(candidate):

    matched = []

    # PREFERRED: LOCATION

    for item in preferred_locations:

        if matches_any([candidate["location"]], [item]):
            matched.append(f"Location: {item}")

    # PREFERRED: INDUSTRY

    for item in preferred_industries:

        if matches_any(candidate["industries"], [item]):
            matched.append(f"Industry: {item}")

    # PREFERRED: SKILLS

    for item in preferred_skills:

        if matches_any(candidate["skills"], [item]):
            matched.append(f"Skill: {item}")

    # PREFERRED: YEARS OF EXPERIENCE

    if (
        preferred_years > 0
        and pd.notna(candidate["years"])
        and candidate["years"] >= preferred_years
    ):
        matched.append(
            f"Experience: {preferred_years}+ years"
        )

    # PREFERRED: INVESTMENT STRATEGY

    for item in preferred_strategies:

        if matches_any(candidate["strategies"], [item]):
            matched.append(f"Strategy: {item}")

    # ADDITIONAL PREFERRED KEYWORDS

    if preferred_keywords.strip():

        keywords = [
            x.strip()
            for x in preferred_keywords.split(",")
            if x.strip()
        ]

        for keyword in keywords:

            if normalize(keyword) in candidate["searchable_text"]:
                matched.append(f"Keyword: {keyword}")

    return matched


if search_mode == "Search by requisition":

    # --------------------------------------------------
    # REQUIRED QUALIFICATIONS
    # --------------------------------------------------

    # REQUIRED: LOCATION

    if required_locations:

        filtered = filtered[
            filtered["location"].apply(
                lambda x: matches_any(
                    [x],
                    required_locations
                )
            )
        ]

    # REQUIRED: INDUSTRY

    if required_industries:

        filtered = filtered[
            filtered["industries"].apply(
                lambda x: matches_any(
                    x,
                    required_industries
                )
            )
        ]

    # REQUIRED: SKILLS

    if required_skills:

        filtered = filtered[
            filtered["skills"].apply(
                lambda x: matches_any(
                    x,
                    required_skills
                )
            )
        ]

    # REQUIRED: YEARS OF EXPERIENCE

    if required_years > 0:

        filtered = filtered[
            filtered["years"].notna()
            & (filtered["years"] >= required_years)
        ]

    # REQUIRED: INVESTMENT STRATEGY

    if required_strategies:

        filtered = filtered[
            filtered["strategies"].apply(
                lambda x: matches_any(
                    x,
                    required_strategies
                )
            )
        ]

    # --------------------------------------------------
    # PREFERRED QUALIFICATION SCORING
    # --------------------------------------------------

    preferred_keywords_list = [
        x.strip()
        for x in preferred_keywords.split(",")
        if x.strip()
    ]

    preferred_total = (
        len(preferred_locations)
        + len(preferred_industries)
        + len(preferred_skills)
        + len(preferred_strategies)
        + (1 if preferred_years > 0 else 0)
        + len(preferred_keywords_list)
    )

    filtered = filtered.copy()

    # Handle zero search results without raising a pandas error.

    if filtered.empty:

        filtered["match_reasons"] = pd.Series(
            index=filtered.index,
            dtype="object"
        )

        filtered["match_score"] = pd.Series(
            index=filtered.index,
            dtype="int64"
        )

    else:

        filtered["match_reasons"] = filtered.apply(
            get_preferred_matches,
            axis=1
        )

        filtered["match_score"] = (
            filtered["match_reasons"].apply(len)
        )

    # SORT BY PREFERRED MATCHES, THEN CANDIDATE NAME

    filtered = filtered.sort_values(
        ["match_score", "name"],
        ascending=[False, True]
    )

    if job_title:
        st.markdown(f"### Results for: {job_title}")

    st.caption(
        "Candidates meeting all selected required qualifications, "
        "sorted by preferred qualifications matched."
    )

else:

    # --------------------------------------------------
    # GENERAL CANDIDATE EXPLORATION FILTERS
    # --------------------------------------------------

    if selected_locations:

        filtered = filtered[
            filtered["location"].isin(selected_locations)
        ]

    if selected_industries:

        filtered = filtered[
            filtered["industries"].apply(
                lambda x: matches_any(
                    x,
                    selected_industries
                )
            )
        ]

    if selected_strategies:

        filtered = filtered[
            filtered["strategies"].apply(
                lambda x: matches_any(
                    x,
                    selected_strategies
                )
            )
        ]

    if min_years > 0:

        filtered = filtered[
            filtered["years"].round().fillna(-1) >= min_years
        ]

    filtered = filtered.sort_values("name")


# ==================================================
# 10. CANDIDATE RESULTS
# ==================================================

st.write(f"**{len(filtered)} candidates found**")

if search_mode == "Search by requisition" and preferred_total > 0:

    st.caption(
        f"Relevance is based on {preferred_total} preferred qualifications. "
        "A candidate can still be a good fit without matching every preference."
    )


if filtered.empty:

    st.info(
        "No candidates match your search criteria. "
        "Consider relaxing your must-have requirements."
    )

else:

    for _, candidate in filtered.iterrows():

        # Build candidate heading

        if search_mode == "Search by requisition" and preferred_total > 0:

            heading = (
                f"👤 {candidate['name']} — {candidate['employer']} "
                f"· {candidate['match_score']}/{preferred_total} preferred"
            )

        else:

            heading = (
                f"👤 {candidate['name']} — {candidate['employer']}"
            )

        with st.expander(
            heading,
            expanded=False
        ):

            # Requisition match explanation

            if search_mode == "Search by requisition":

                st.markdown("### Requisition Match")

                if preferred_total > 0:

                    st.write(
                        f"**Preferred qualifications matched:** "
                        f"{candidate['match_score']} of {preferred_total}"
                    )

                    if candidate["match_reasons"]:

                        st.success(
                            "Matched: "
                            + " · ".join(candidate["match_reasons"])
                        )

                    else:

                        st.caption(
                            "No preferred qualifications matched. "
                            "This candidate still meets the selected "
                            "must-have criteria."
                        )

                else:

                    st.caption(
                        "This candidate meets the selected must-have "
                        "criteria. No preferred criteria were specified."
                    )

                st.divider()

            # Candidate contact information

            col1, col2 = st.columns(2)

            with col1:

                st.markdown("**Professional Location**")
                st.write(candidate["location"])

                st.caption(
                    f"Source: {candidate['location_source']}"
                )

                st.markdown("**Current / Most Recent Role**")
                st.write(candidate["title"])

                st.markdown("**Employer**")
                st.write(candidate["employer"])

                st.markdown("**Years of Experience**")

                st.write(
                    f"{round(candidate['years']):.0f} years"
                    if pd.notna(candidate["years"])
                    else "Not specified"
                )

            with col2:

                if candidate["email"]:
                    st.markdown("**Email**")
                    st.write(candidate["email"])

                if candidate["phone"]:
                    st.markdown("**Phone**")
                    st.write(candidate["phone"])

                if candidate["linkedin"]:
                    st.markdown("**LinkedIn**")
                    st.write(candidate["linkedin"])

                st.markdown("**Industries**")

                st.write(
                    ", ".join(candidate["industries"])
                    or "Not specified"
                )

                st.markdown("**Investment Strategies**")

                st.write(
                    ", ".join(candidate["strategies"])
                    or "Not specified"
                )

            # Employment history

            st.markdown("### Employment History")

            if candidate["experience"]:

                for job in candidate["experience"]:
                    display_employment(job)

            else:

                st.write("No employment history available.")

            # Education

            st.markdown("### Education")

            if candidate["education"]:

                for school in candidate["education"]:
                    display_education(school)
                    st.divider()

            else:

                st.write("No education information available.")

            # Skills

            st.markdown("### Skills")

            if candidate["skills"]:
                st.write(" · ".join(candidate["skills"]))

            else:
                st.write("No skills specified.")

            # Certifications

            st.markdown("### Certifications")

            if candidate["certifications"]:
                st.write(" · ".join(candidate["certifications"]))

            else:
                st.write("No certifications specified.")

            # Original resume download

            st.markdown("### Original Resume")

            resume_path = candidate["original_resume"]

            if resume_path and resume_path.exists():

                mime_type = (
                    "application/pdf"
                    if resume_path.suffix.lower() == ".pdf"
                    else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                )

                with open(resume_path, "rb") as resume_file:

                    st.download_button(
                        label=(
                            f"Download Resume "
                            f"({resume_path.suffix.upper().replace('.', '')})"
                        ),
                        data=resume_file.read(),
                        file_name=resume_path.name,
                        mime=mime_type,
                        key=f"download_{normalize_filename(candidate['filename'])}"
                    )

            else:

                st.warning(
                    "Original resume file could not be matched. "
                    "Check the filename in the resumes folder."
                )


# ==================================================
# 11. CANDIDATE ANALYTICS
# ==================================================

st.divider()

st.subheader("Candidate Analytics")

chart1, chart2 = st.columns(2)

base_layout = {
    "plot_bgcolor": "white",
    "paper_bgcolor": "white",
    "font": {
        "color": "#555555",
        "family": "Arial"
    },
    "margin": {
        "l": 10,
        "r": 25,
        "t": 15,
        "b": 35
    },
    "showlegend": False,
    "hoverlabel": {
        "bgcolor": "white",
        "font_size": 13
    }
}

CHART_BLUE = "#0875C9"


# Geography

with chart1:

    st.markdown("**Candidates by Professional Geography**")

    location_counts = (
        filtered["location"]
        .replace("", "Not specified")
        .fillna("Not specified")
        .value_counts()
        .head(10)
        .sort_values(ascending=True)
    )

    if not location_counts.empty:

        fig = px.bar(
            x=location_counts.values,
            y=location_counts.index,
            orientation="h",
            labels={
                "x": "",
                "y": ""
            },
            text=location_counts.values
        )

        fig.update_layout(
            **base_layout,
            height=350
        )

        fig.update_xaxes(
            visible=False,
            showticklabels=False,
            showgrid=True,
            gridcolor="#EAEAEA",
            zeroline=False,
            rangemode="tozero",
            range=[0, None]
        )

        fig.update_yaxes(
            showgrid=False,
            zeroline=False,
            automargin=True
        )

        fig.update_traces(
            marker_color=CHART_BLUE,
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}: %{x} candidates<extra></extra>"
        )

        st.plotly_chart(
            fig,
            use_container_width=True,
            config={"displayModeBar": True}
        )

    else:

        st.info("No location data available.")


# Industry

with chart2:

    st.markdown("**Number of Candidates with Experience by Industry**")

    industry_counts = pd.Series([
        industry
        for industries in filtered["industries"]
        for industry in industries
    ]).value_counts().head(10).sort_values(ascending=True)

    if not industry_counts.empty:

        fig = px.bar(
            x=industry_counts.values,
            y=industry_counts.index,
            orientation="h",
            labels={
                "x": "",
                "y": ""
            },
            text=industry_counts.values
        )

        fig.update_layout(
            **base_layout,
            height=350
        )

        fig.update_xaxes(
            visible=False,
            showticklabels=False,
            showgrid=True,
            gridcolor="#EAEAEA",
            zeroline=False,
            rangemode="tozero",
            range=[0, None]
        )

        fig.update_yaxes(
            showgrid=False,
            zeroline=False,
            automargin=True
        )

        fig.update_traces(
            marker_color=CHART_BLUE,
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}: %{x} candidates<extra></extra>"
        )

        st.plotly_chart(
            fig,
            use_container_width=True,
            config={"displayModeBar": True}
        )

    else:

        st.info("No industry data available.")


# ==================================================
# 12. EXPORT RESULTS
# ==================================================

st.divider()

st.subheader("Export Candidate Results")

export_df = filtered.drop(
    columns=[
        "raw",
        "searchable_text",
        "experience",
        "education",
        "original_resume"
    ],
    errors="ignore"
).copy()

for column in [
    "skills",
    "industries",
    "strategies",
    "certifications",
    "match_reasons"
]:

    if column in export_df.columns:

        export_df[column] = export_df[column].apply(
            lambda x: "; ".join(x) if isinstance(x, list) else x
        )

csv_data = export_df.to_csv(index=False).encode("utf-8")

st.download_button(
    "Download Filtered Candidates (CSV)",
    data=csv_data,
    file_name="filtered_candidates.csv",
    mime="text/csv"
)

st.caption("Resume Screening Platform | Case Study MVP")
