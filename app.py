
import streamlit as st
import pandas as pd
import json
import re
import html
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
    RESUME_DIR / "parsed_resumes_final.json",
    Path("parsed_resumes_final.json"),
    RESUME_DIR / "parsed_resumes_v3.json",
    Path("parsed_resumes_v3.json"),
    RESUME_DIR / "parsed_resumes.json",
    Path("parsed_resumes.json")
]

DATA_FILE = next(
    (path for path in possible_json_paths if path.exists()),
    None
)

if DATA_FILE is None:
    raise FileNotFoundError("No parsed resume JSON file found.")


@st.cache_data
def load_resumes(json_path):
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, dict) and "parsed_resumes" in data:
        data = data["parsed_resumes"]

    return data if isinstance(data, dict) else {}


resumes = load_resumes(str(DATA_FILE))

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

    if isinstance(value, (int, float)) and not isinstance(value, bool):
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

    return ", ".join(parts) if parts else None


def display_employment(job):

    if not isinstance(job, dict):
        st.write(get_text(job))
        return

    title = (
        job.get("job_title")
        or job.get("title")
        or "Position not specified"
    )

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

        st.markdown("**Selected Accomplishments**")

        for accomplishment in accomplishments:

            if isinstance(accomplishment, dict):

                metric = accomplishment.get("metric", "")
                value = accomplishment.get("value", "")

                if metric or value:
                    st.markdown(f"- **{metric}:** {value}")

            else:
                st.markdown(f"- {get_text(accomplishment)}")

    st.divider()


def display_education(school):

    if not isinstance(school, dict):
        st.markdown(f"**{get_text(school)}**")
        return

    institution = (
        school.get("institution")
        or "Institution not specified"
    )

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
    title = (
        current_role.get("job_title")
        or current_role.get("title")
        or "Not specified"
    )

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
        "employer": employer,
        "title": title,
        "years": years,
        "skills": skills,
        "industries": industries,
        "strategies": strategies,
        "certifications": certifications,
        "experience": experience,
        "education": education,
        "summary": resume.get("professional_summary"),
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
        industry
        for items in df["industries"]
        for industry in items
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

search = st.text_input(
    "Keyword search",
    placeholder=(
        "Search names, employers, skills, education, "
        "or resume keywords..."
    )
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
        item for items in df["industries"] for item in items
    ))

    all_strategies = sorted(set(
        item for items in df["strategies"] for item in items
    ))

    all_skills = sorted(set(
        item for items in df["skills"] for item in items
    ))

    if search_mode == "Search by requisition":

        st.caption(
            "Define the role's must-have and preferred qualifications."
        )

        st.divider()
        st.subheader("Requisition")

        job_title = st.text_input(
            "Job Title",
            placeholder="e.g. Fundamental Equity Analyst"
        )

        st.divider()
        st.markdown("### Must-have criteria")

        st.caption(
            "Candidates must match each category selected below. "
            "Multiple selections within a category use OR logic."
        )

        st.markdown("**Required Experience**")

        required_min_years = st.number_input(
            "Minimum Years of Experience",
            min_value=0.0,
            max_value=50.0,
            value=0.0,
            step=0.5,
            help=(
                "Candidates below this minimum are excluded. "
                "Set to 0 if there is no minimum experience requirement."
            )
        )

        required_locations = st.multiselect(
            "Required Location",
            locations
        )

        required_industries = st.multiselect(
            "Required Industry",
            all_industries
        )

        required_strategies = st.multiselect(
            "Required Investment Strategy",
            all_strategies
        )

        st.divider()
        st.markdown("### Preferred criteria")

        st.caption(
            "Candidates receive relevance points for each preferred "
            "qualification they match. These do not exclude anyone."
        )

        st.markdown("**Preferred Experience**")

        preferred_min_years = st.number_input(
            "Preferred Minimum Years of Experience",
            min_value=0.0,
            max_value=50.0,
            value=0.0,
            step=0.5,
            help=(
                "Candidates meeting this threshold receive an additional "
                "relevance point. Candidates below it remain eligible."
            )
        )

        preferred_industries = st.multiselect(
            "Preferred Industry",
            all_industries
        )

        preferred_strategies = st.multiselect(
            "Preferred Investment Strategy",
            all_strategies
        )

        preferred_skills = st.multiselect(
            "Preferred Skills",
            all_skills
        )

        preferred_keywords = st.text_input(
            "Additional Preferred Keywords",
            placeholder="e.g. Python, financial modeling"
        )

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
# 8. APPLY KEYWORD SEARCH
# ==================================================

filtered = df.copy()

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
# 9. REQUISITION MATCHING AND FILTERING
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

    # Preferred experience
    if preferred_min_years > 0:

        if (
            pd.notna(candidate["years"])
            and candidate["years"] >= preferred_min_years
        ):
            matched.append(
                f"Experience: {preferred_min_years:g}+ years"
            )

    # Preferred industries
    for item in preferred_industries:

        if matches_any(candidate["industries"], [item]):
            matched.append(f"Industry: {item}")

    # Preferred strategies
    for item in preferred_strategies:

        if matches_any(candidate["strategies"], [item]):
            matched.append(f"Strategy: {item}")

    # Preferred skills
    for item in preferred_skills:

        if matches_any(candidate["skills"], [item]):
            matched.append(f"Skill: {item}")

    # Additional preferred keywords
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

    # Required experience
    if required_min_years > 0:

        filtered = filtered[
            filtered["years"].notna()
            & (filtered["years"] >= required_min_years)
        ]

    # Required location
    if required_locations:

        filtered = filtered[
            filtered["location"].apply(
                lambda x: matches_any([x], required_locations)
            )
        ]

    # Required industry
    if required_industries:

        filtered = filtered[
            filtered["industries"].apply(
                lambda x: matches_any(x, required_industries)
            )
        ]

    # Required investment strategy
    if required_strategies:

        filtered = filtered[
            filtered["strategies"].apply(
                lambda x: matches_any(x, required_strategies)
            )
        ]

    # Preferred qualification scoring
    preferred_keyword_list = [
        x.strip()
        for x in preferred_keywords.split(",")
        if x.strip()
    ]

    preferred_total = (
        len(preferred_industries)
        + len(preferred_strategies)
        + len(preferred_skills)
        + len(preferred_keyword_list)
        + (1 if preferred_min_years > 0 else 0)
    )

    filtered = filtered.copy()

    filtered["match_reasons"] = filtered.apply(
        get_preferred_matches,
        axis=1
    )

    filtered["preferred_match_count"] = (
        filtered["match_reasons"].apply(len)
    )

    filtered["preferred_total"] = preferred_total

    filtered["match_score"] = filtered["preferred_match_count"]

    # Sort by preferred match score, then experience, then name
    filtered = filtered.sort_values(
        ["match_score", "years", "name"],
        ascending=[False, False, True],
        na_position="last"
    )

    if job_title:
        st.markdown(f"### Results for: {job_title}")

    st.caption(
        "Candidates meeting all selected must-have criteria, "
        "ranked by preferred qualifications matched. "
        "Experience is used as a secondary ranking criterion."
    )

else:

    # General exploration filters
    if selected_locations:

        filtered = filtered[
            filtered["location"].isin(selected_locations)
        ]

    if selected_industries:

        filtered = filtered[
            filtered["industries"].apply(
                lambda x: matches_any(x, selected_industries)
            )
        ]

    if selected_strategies:

        filtered = filtered[
            filtered["strategies"].apply(
                lambda x: matches_any(x, selected_strategies)
            )
        ]

    if min_years > 0:

        filtered = filtered[
            filtered["years"].notna()
            & (filtered["years"].round() >= min_years)
        ]

    filtered = filtered.sort_values("name")


# ==================================================
# 10. CANDIDATE RESULTS
# ==================================================

st.subheader("Candidate Results")

st.write(
    f"Found **{len(filtered)} candidates** matching your search."
)

if filtered.empty:

    st.info("No candidates match the selected criteria.")

else:

    for index, candidate in filtered.iterrows():

        name = str(candidate.get("name") or "Unknown Candidate")
        employer = str(candidate.get("employer") or "No employer")

        years = candidate.get("years")

        if pd.notna(years):
            years = float(years)
        else:
            years = None

        # ------------------------------------------
        # CANDIDATE CARD
        # ------------------------------------------

        with st.container(border=True):

            # Candidate header only; no always-visible status badges
            st.markdown(
                f"### 👤 {name} — {employer}"
            )

            # --------------------------------------
            # FULL CANDIDATE PROFILE
            # --------------------------------------

            with st.expander(
                "View full candidate profile",
                expanded=False
            ):

                # Contact information
                st.markdown("#### Contact Information")

                contact_col1, contact_col2 = st.columns(2)

                with contact_col1:

                    st.write(
                        f"**Location:** {candidate.get('location') or 'Not available'}"
                    )

                    st.write(
                        f"**Location source:** {candidate.get('location_source') or 'Not available'}"
                    )

                    st.write(
                        f"**Email:** {candidate.get('email') or 'Not available'}"
                    )

                    st.write(
                        f"**Phone:** {candidate.get('phone') or 'Not available'}"
                    )

                with contact_col2:

                    st.write(
                        f"**LinkedIn:** {candidate.get('linkedin') or 'Not available'}"
                    )

                    st.write(
                        f"**Current Employer:** {employer}"
                    )

                    st.write(
                        f"**Current Title:** {candidate.get('title') or 'Not available'}"
                    )

                # Professional summary
                summary = candidate.get("summary")

                if isinstance(summary, str) and summary.strip():

                    st.markdown("#### Professional Summary")
                    st.write(summary)

                # Experience
                st.markdown("#### Professional Experience")

                if years is not None:
                    st.write(
                        f"**Approximate Years of Experience:** {round(years)}"
                    )
                else:
                    st.write(
                        "**Approximate Years of Experience:** Not available"
                    )

                experience = candidate.get("experience", [])

                if isinstance(experience, list) and experience:

                    for job in experience:
                        display_employment(job)

                else:

                    st.write("No employment history available.")

                # Education
                st.markdown("#### Education")

                education = candidate.get("education", [])

                if isinstance(education, list) and education:

                    for school in education:
                        display_education(school)

                else:

                    st.write("No education information available.")

                # Skills
                st.markdown("#### Skills")

                skills = candidate.get("skills", [])

                if skills:
                    st.write(", ".join(str(skill) for skill in skills))
                else:
                    st.write("No skills available.")

                # Industries
                st.markdown("#### Industries")

                industries = candidate.get("industries", [])

                if industries:
                    st.write(
                        ", ".join(str(industry) for industry in industries)
                    )
                else:
                    st.write("No industry information available.")

                # Investment strategies
                st.markdown("#### Investment Strategies")

                strategies = candidate.get("strategies", [])

                if strategies:
                    st.write(
                        ", ".join(str(strategy) for strategy in strategies)
                    )
                else:
                    st.write(
                        "No investment strategy information available."
                    )

                # Certifications
                st.markdown("#### Certifications")

                certifications = candidate.get("certifications", [])

                if certifications:
                    st.write(
                        ", ".join(str(cert) for cert in certifications)
                    )
                else:
                    st.write("No certifications available.")

                # Requisition match details
                if search_mode == "Search by requisition":

                    st.markdown("#### Requisition Match")

                    if required_min_years > 0:
                        st.write(
                            f"**Required experience:** "
                            f"{required_min_years:g}+ years"
                        )
                    else:
                        st.write("**Required experience:** No minimum")

                    if preferred_min_years > 0:
                        st.write(
                            f"**Preferred experience:** "
                            f"{preferred_min_years:g}+ years"
                        )
                    else:
                        st.write(
                            "**Preferred experience:** Not specified"
                        )

                    preferred_matches = int(
                        candidate.get("preferred_match_count", 0)
                    )

                    preferred_total_for_candidate = int(
                        candidate.get("preferred_total", 0)
                    )

                    match_reasons = candidate.get("match_reasons", [])

                    st.write(
                        f"**Preferred qualifications matched:** "
                        f"{preferred_matches}/{preferred_total_for_candidate}"
                    )

                    if match_reasons:

                        st.write("**Matched qualifications:**")

                        for reason in match_reasons:
                            st.markdown(f"- {reason}")

                    else:

                        st.write("No preferred qualifications matched.")

                # Original resume download
                resume_path = candidate.get("original_resume")

                if resume_path is not None:

                    resume_file = Path(resume_path)

                    if resume_file.exists() and resume_file.is_file():

                        with open(resume_file, "rb") as file:
                            resume_bytes = file.read()

                        if resume_file.suffix.lower() == ".pdf":
                            mime_type = "application/pdf"

                        elif resume_file.suffix.lower() == ".docx":
                            mime_type = (
                                "application/vnd.openxmlformats-officedocument."
                                "wordprocessingml.document"
                            )

                        else:
                            mime_type = "application/octet-stream"

                        st.download_button(
                            label="Download Original Resume",
                            data=resume_bytes,
                            file_name=resume_file.name,
                            mime=mime_type,
                            key=f"download_{index}_{candidate.get('filename', name)}"
                        )

                    else:

                        st.caption("Original resume file not found.")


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


# Geography chart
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
            labels={"x": "", "y": ""},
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


# Industry chart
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
            labels={"x": "", "y": ""},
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
