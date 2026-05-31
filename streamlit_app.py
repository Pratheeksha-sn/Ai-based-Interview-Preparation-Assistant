import streamlit as st
import time
from google import genai
from google.genai.errors import ClientError

# =========================
# CONFIG
# =========================
client = genai.Client()
MODEL = "models/gemini-flash-latest"  # free-tier safe

# =========================
# SESSION STATE
# =========================
st.session_state.setdefault("role", None)
st.session_state.setdefault("interview_active", False)
st.session_state.setdefault("conversation", [])
st.session_state.setdefault("question_count", 0)
st.session_state.setdefault("current_question", "")
st.session_state.setdefault("current_feedback", "")
st.session_state.setdefault("awaiting_next", False)

# =========================
# DIFFICULTY LOGIC
# =========================
def get_difficulty(count):
    return ["Easy", "Medium", "Hard"][count % 3]

# =========================
# MERGED GEMINI CALL
# =========================
def question_and_feedback(role, history, difficulty, prev_q=None, prev_a=None):
    prompt = f"""
You are a professional technical interviewer.

Role: {role}
Difficulty: {difficulty}

Previous interview context:
{history}

"""

    if prev_q and prev_a:
        prompt += f"""
Previous Question:
{prev_q}

Candidate Answer:
{prev_a}

Give SHORT feedback (2–3 lines max):
- One line: what was good
- One line: what to improve
- Optional tip
"""

    prompt += f"""
Now ask ONE {difficulty.lower()} interview question.
Do NOT explain.
Do NOT include answers.

Return in this EXACT format:

FEEDBACK:
<feedback text or NONE>

QUESTION:
<next interview question>
"""

    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt
        )
        time.sleep(1.2)
        return response.text.strip()

    except ClientError as e:
        if "RESOURCE_EXHAUSTED" in str(e):
            st.warning("⏳ Daily free-tier quota reached. Please continue later.")
            st.stop()
        else:
            raise e

# =========================
# UI
# =========================
st.title("🎤 AI Interview Preparation Assistant")

# =========================
# START INTERVIEW
# =========================
if not st.session_state.interview_active:
    role = st.selectbox(
        "Select Job Role",
        ["Software Engineer", "Data Analyst", "Machine Learning Engineer"]
    )

    if st.button("Start Interview"):
        st.session_state.role = role
        st.session_state.interview_active = True
        st.session_state.conversation = []
        st.session_state.question_count = 0
        st.session_state.awaiting_next = False

        difficulty = get_difficulty(0)
        output = question_and_feedback(role, "", difficulty)

        feedback, question = output.split("QUESTION:")
        st.session_state.current_question = question.strip()
        st.session_state.current_feedback = ""

        st.rerun()

# =========================
# INTERVIEW LOOP
# =========================
if st.session_state.interview_active:
    difficulty = get_difficulty(st.session_state.question_count)

    st.subheader(f"Role: {st.session_state.role}")
    st.caption(f"Question Difficulty: **{difficulty}**")

    st.markdown("### Interview Question")
    st.write(st.session_state.current_question)

    answer_key = f"answer_{st.session_state.question_count}"
    answer = st.text_area("Your Answer", key=answer_key)

    col1, col2 = st.columns(2)

    # SUBMIT ANSWER
    if col1.button("Submit Answer") and answer.strip():
        st.session_state.conversation.append(
            f"[{difficulty}] Q: {st.session_state.current_question}\nA: {answer}\n"
        )

        st.session_state.question_count += 1
        next_diff = get_difficulty(st.session_state.question_count)
        history = "\n".join(st.session_state.conversation)

        output = question_and_feedback(
            st.session_state.role,
            history,
            next_diff,
            st.session_state.current_question,
            answer
        )

        feedback_part, question_part = output.split("QUESTION:")
        feedback_text = feedback_part.replace("FEEDBACK:", "").strip()

        st.session_state.current_feedback = feedback_text
        st.session_state.current_question = question_part.strip()
        st.session_state.awaiting_next = True
        st.rerun()

    # SHOW FEEDBACK
    if st.session_state.awaiting_next:
        st.markdown("### 🔍 Quick Feedback")
        st.write(st.session_state.current_feedback)

        if st.button("Continue"):
            st.session_state.awaiting_next = False
            st.rerun()

    # STOP INTERVIEW
    if col2.button("🛑 Stop Interview"):
        st.session_state.interview_active = False
        st.rerun()

# =========================
# FINAL REVIEW
# =========================
if not st.session_state.interview_active and st.session_state.conversation:
    st.subheader("📊 Final Interview Review")

    transcript = "\n".join(st.session_state.conversation)

    final_prompt = f"""
You are a senior interviewer.

Role: {st.session_state.role}

Full interview transcript:
{transcript}

Give a structured final review:
- Overall performance
- Strengths
- Weaknesses
- Skill gaps
- Improvement roadmap
- Interview readiness verdict
"""

    try:
        final_response = client.models.generate_content(
            model=MODEL,
            contents=final_prompt
        )
        st.write(final_response.text)
    except ClientError:
        st.warning("⏳ Final review unavailable due to free-tier limits.")
