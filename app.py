import os
import hmac
from pathlib import Path

import streamlit as st
from gradio_client import Client, handle_file

SPACE_ID = "hugging-apps/qwen-image-2-1"

st.set_page_config(page_title="Content Encore | Image Studio", page_icon="☕", layout="wide")

# Fail closed: the app will not expose generation controls until APP_PASSWORD is configured.
try:
    APP_PASSWORD = st.secrets.get("APP_PASSWORD", "")
except Exception:
    APP_PASSWORD = ""

if not APP_PASSWORD:
    st.error("Private access is not configured. Ask the app owner to add APP_PASSWORD in Streamlit Secrets.")
    st.stop()

if not st.session_state.get("authenticated", False):
    st.title("content encore — private image studio")
    st.caption("Restricted access")
    entered_password = st.text_input("Studio password", type="password")
    if st.button("Unlock studio", type="primary"):
        if hmac.compare_digest(entered_password, APP_PASSWORD):
            st.session_state["authenticated"] = True
            st.rerun()
        else:
            st.error("Incorrect password.")
    st.stop()

header_col, logout_col = st.columns([5, 1])
with header_col:
    st.title("content encore — image studio")
    st.caption("Creative direction for cafés · Cloud image generation powered by Qwen Image 2.1")
with logout_col:
    if st.button("Lock studio"):
        st.session_state["authenticated"] = False
        st.rerun()

st.info(
    "Private studio. Image generation is handled by the Qwen Hugging Face Space, "
    "not by your computer. Keep your Hugging Face token in Streamlit Secrets."
)

with st.form("image_request"):
    left, right = st.columns([3, 1])
    with left:
        prompt = st.text_area(
            "Creative prompt",
            height=220,
            placeholder="Describe the café scene, composition, lighting, materials and camera treatment…",
        )
        reference_files = st.file_uploader(
            "Reference images (optional; up to 10)",
            type=["png", "jpg", "jpeg", "webp"],
            accept_multiple_files=True,
        )
        negative_prompt = st.text_area(
            "Negative prompt",
            value=(
                "text, typography, watermark, logo, illustration, CGI, plastic-looking surfaces, "
                "oversaturated colours, artificial lighting, distorted hands, duplicated objects"
            ),
            height=100,
        )
    with right:
        resolution = st.selectbox("Resolution", ["1024", "1536", "2048"], index=1)
        aspect_ratio = st.selectbox(
            "Aspect ratio", ["9:16", "3:4", "2:3", "1:1", "4:3", "3:2", "16:9", "Auto"], index=0
        )
        steps = st.slider("Inference steps", 8, 60, 40)
        seed = st.number_input("Seed", min_value=0, max_value=2147483647, value=0, step=1)
    submitted = st.form_submit_button("Generate image", type="primary", use_container_width=True)

if submitted:
    if not prompt.strip():
        st.error("Enter a creative prompt first.")
    elif reference_files and len(reference_files) > 10:
        st.error("Please upload no more than 10 reference images.")
    else:
        try:
            token = st.secrets.get("HF_TOKEN", os.getenv("HF_TOKEN", ""))
            with st.spinner("Connecting to Qwen and generating your image…"):
                client = Client(SPACE_ID, hf_token=token) if token else Client(SPACE_ID)
                image_inputs = []
                for index, uploaded in enumerate(reference_files or []):
                    suffix = Path(uploaded.name).suffix or ".png"
                    temp_path = Path("/tmp") / f"ce_reference_{index}{suffix}"
                    temp_path.write_bytes(uploaded.getvalue())
                    image_inputs.append({"image": handle_file(str(temp_path))})

                result = client.predict(
                    prompt=prompt.strip(),
                    input_images=image_inputs,
                    negative_prompt=negative_prompt or "",
                    true_cfg_scale=1.0,
                    num_inference_steps=int(steps),
                    seed=int(seed),
                    resolution=str(resolution),
                    aspect_ratio=aspect_ratio,
                    api_name="/generate",
                )

            output_path = None
            if isinstance(result, dict):
                output_path = result.get("path") or result.get("url")
            elif isinstance(result, (tuple, list)):
                first = result[0] if result else None
                output_path = first.get("path") if isinstance(first, dict) else first
            else:
                output_path = result

            if output_path:
                st.success("Image generated.")
                st.image(output_path, caption="Qwen Image 2.1 output", use_container_width=True)
                with open(output_path, "rb") as image_file:
                    st.download_button(
                        "Download generated image",
                        data=image_file.read(),
                        file_name="content-encore-qwen-output.png",
                        mime="image/png",
                    )
            else:
                st.error("Qwen returned an unexpected response. Check the current /generate API schema.")
                st.write(result)
        except Exception as exc:
            st.error(f"Generation failed: {exc}")
            st.caption(
                "The Qwen Space may be busy, sleeping, or its API inputs may have changed. "
                "Share the full error message (never your token) so the connector can be corrected."
            )

with st.expander("Content Encore production notes"):
    st.markdown(
        """
        - Use **9:16** for Instagram Reels.
        - Generate one scene at a time.
        - Keep venue details, lighting direction, camera treatment and palette consistent.
        - Reuse approved reference images only when you have permission to process them.
        - Review realism, commercial suitability and visual consistency before publishing.
        """
    )
