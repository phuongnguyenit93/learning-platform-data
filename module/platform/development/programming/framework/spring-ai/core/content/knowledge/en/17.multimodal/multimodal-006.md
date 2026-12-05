# Provider Support for Audio, Video, and Document Input

In the **SPRING_AI_CORE** module, Spring AI helps Spring Boot applications send content to models via `ChatModel`, `ChatClient`, `Prompt`, and `Message`. For multimodal requests, input can include text alongside images, audio, video frames, or document content. However, not every model or provider supports the same data types, and a provider API's capabilities do not guarantee that every feature is fully mapped through Spring AI abstractions.

When choosing a provider, you must verify three layers simultaneously: whether the model has the capability to process that media type; whether the provider's API/endpoint accepts the desired format; and whether the Spring AI integration version in use can represent, send, and receive that content. If any layer is missing, the application must use a dedicated API or preprocess the data before calling `ChatModel`.

After this lesson, you will be able to:

- Distinguish the multimodal capabilities of the model, provider API, and Spring AI integration.
- Identify how major providers accept audio, video, and documents.
- Send images with text via `UserMessage` and `Media` when supported by the model.
- Design pipelines that convert audio into transcripts, video into frames, and documents into structured text.
- Choose providers based on format, limits, cost, latency, and data requirements.
- Validate MIME types, sizes, access permissions, and untrusted content before sending media.

## 1. Three capability layers to verify

When saying a model “supports video” or “can read PDFs”, you must specify at which layer support exists:

1. **Model capability:** which media types the model was trained and published to understand, maximum duration or size, and whether it processes multiple input types simultaneously.
2. **Provider API capability:** whether the specific endpoint accepts that payload type, and whether media must be sent via URL, file ID, bytes, or a custom structure.
3. **Spring AI integration capability:** whether the starter/adapter in the version you use converts the data into the exact API format. A capability present in the native SDK may not yet be supported through the shared abstraction.

For example, a model might analyze video via the provider's native API, while the `ChatModel` integration only supports image media. In that case, the application can extract frames from the video and send each image as image media, or use a dedicated provider API if the full video stream must be preserved.

| Question | What to verify |
|---|---|
| Does the model understand the media? | Exact model name, version, media types, and documented limits. |
| Does the API accept the media? | Endpoint, MIME type, file delivery method, size/duration limits, and access requirements. |
| Does Spring AI support it? | Starter version, `Message`/`Media` types, converters, and adapter limitations. |
| Can the application handle it? | Preprocessing, temporary storage, access control, timeouts, cost, and result validation. |

Do not pick a provider based solely on a model name or product marketing page. Test against the exact endpoint and starter that your application will deploy.

## 2. Support landscape by provider

The capabilities below provide directional guidance at the service-family level. Actual features depend on the model, API, region, account, version, and Spring AI integration. Terms like “supports” in the table do not mean every model from that provider supports it.

| Provider | Audio | Video | Documents |
|---|---|---|---|
| OpenAI | Offers dedicated models/APIs for audio, speech, and transcription; direct audio in chat depends on the model/endpoint. | Typically uses frame extraction and separate audio processing; certain realtime APIs have dedicated audio/video capabilities. | Certain APIs/models support files or PDFs; file-sending flows do not necessarily match chat `Media`. |
| Anthropic Claude | Standard conversational API primarily uses text and images; audio usually requires transcription or a dedicated service. | Typically preprocesses video into frames and/or transcripts before sending. | Certain models/APIs support PDFs and document content; verify page limits, size limits, and delivery format. |
| Google Gemini / Vertex AI | Supported models/APIs can accept audio directly or handle audio tasks; verify the specific model and API. | Certain models/APIs support video or video files directly, including temporal processing. | Certain models/APIs accept PDFs and documents; files may be supplied via URI or platform file mechanisms. |
| Amazon Bedrock | Depends on the foundation model and API such as Converse or model-specific APIs; varies across models. | Certain models/APIs support video processing; options and payload formats depend on the model. | Document input capabilities vary by model/API; check content blocks and specific limits. |
| Azure OpenAI | Depends on the provisioned deployment/model and audio/transcription endpoints. | Typically uses frame extraction or an appropriate dedicated service/API. | Can combine models with files/search or document preprocessing; do not assume every chat deployment accepts arbitrary files. |
| Mistral | Offers dedicated audio services/models in supported products; verify the corresponding Spring AI integration. | Usually requires frame extraction and separate audio processing if the chat API does not accept video directly. | Has dedicated document/OCR processing capabilities; sending PDFs through chat depends on the endpoint and model. |
| Ollama | Depends on the model and runtime; audio is typically converted using dedicated tools or models. | Typically extracts frames in the application and sends images to a vision model. | Typically extracts text or images from documents before placing them in the prompt. |

For Spring AI, check the integration version for your specific provider. The shared abstraction may support image `Media` in `UserMessage`, but you should not assume the same API automatically handles every audio, video, or PDF file. Specialized flows may require a separate model API or an application-managed adapter.

## 3. Images as the common example of media in ChatModel

Spring AI provides the `Media` abstraction to represent media content attached to a message. With a vision-capable provider/model and matching integration, the application can send text alongside images inside a `UserMessage`.

```java
import java.util.List;

import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.content.Media;
import org.springframework.core.io.ClassPathResource;
import org.springframework.util.MimeTypeUtils;

Media image = new Media(
    MimeTypeUtils.IMAGE_PNG,
    new ClassPathResource("images/product.png")
);

UserMessage userMessage = new UserMessage(
    "Describe the product in the image and state the observable details.",
    List.of(image)
);

Prompt prompt = new Prompt(List.of(userMessage));
ChatResponse response = chatModel.call(prompt);
```

This example uses a PNG image packaged on the classpath. `chatModel` is a bean configured with a provider/model capable of accepting images. For user-uploaded images, validate the actual MIME type, size, access permissions, and content before creating `Media`. Do not trust only the filename extension.

Some providers require images to be sent as URLs, bytes, or file references; Spring AI adapters may convert a `Resource` into the corresponding format. Delivery methods and size limits must be verified per provider. Do not pass arbitrary user-supplied URLs directly to a provider unless the application has checked for SSRF risks, access permissions, and internal resource references.

## 4. Audio: distinguishing audio input and transcription

Audio can be handled in two main ways:

- **Transcription (speech-to-text):** the system takes an audio file or stream and uses a speech-to-text model/service to produce a transcript. The transcript is then fed into `ChatClient` as text.
- **Direct audio understanding:** the model receives audio together with context and performs tasks such as content recognition, audio classification, or question answering. This capability depends on specialized models and APIs.

Do not assume a text chat endpoint can accept WAV/MP3 files just because the provider offers audio products. Some audio services are exposed via separate transcription or realtime endpoints; Spring AI may require a dedicated integration/model abstraction instead of standard `ChatModel`.

### 4.1. Transcription-then-QA flow

A common pipeline:

```mermaid
flowchart LR
    A[Audio upload] --> B[Validate file and permission]
    B --> C[Transcription provider]
    C --> D[Transcript + timestamps]
    D --> E[ChatClient]
    E --> F[Summary / answer / classification]
```

The application can define a dedicated abstraction to decouple the transcription provider from conversational logic:

```java
import java.time.Duration;
import java.util.List;

public interface AudioTranscriber {
    Transcript transcribe(AudioInput audio);
}

public record Transcript(String text, List<TranscriptSegment> segments) {}

public record TranscriptSegment(
    Duration start,
    Duration end,
    String text
) {}
```

`AudioTranscriber`, `AudioInput`, and the records above are application-defined types, not mandatory standard Spring AI API names. Implementations can call Spring AI's transcription integration or a dedicated provider SDK/API. Once the transcript is available, the service can send the text with a prompt:

```java
import org.springframework.ai.chat.client.ChatClient;

String summary = chatClient.prompt()
    .system("Summarize the transcribed content; flag any parts that are unclear.")
    .user("""
        Transcript:
        {transcript}

        Summarize the main points and preserve proper names and figures when supported.
        """)
    .call()
    .content();
```

Transcripts can contain recognition errors, especially with regional accents, background noise, multiple speakers, or domain jargon. Do not treat transcribed text as an infallible verbatim record. For important decisions, retain timestamps, replay relevant segments, or require human verification.

### 4.2. When is direct audio needed?

Direct audio is useful when the task depends on acoustic characteristics beyond spoken words, such as sirens, machinery sounds, vocal tone, or real-time interaction. Plain transcription can lose those signals. Choose a model/audio API documented to support the specific task and verify that the integration can send the right payload.

If the application needs two-way voice conversation, low latency, or audio streaming, separately evaluate the realtime protocol, audio format, sample rate, codec, buffering, cancellation, and event delivery mechanism. This is a different integration flow from sending a standard text `UserMessage`.

## 5. Video: send directly or extract frames?

Video typically contains multiple frames, an audio track, and timing information. A chat API that only accepts images will not automatically understand video files. There are two implementation paths:

1. **Direct video input:** use a model/API documented to support video and an integration that sends the right video format or file reference.
2. **Preprocessing:** extract representative frames, extract the audio track for transcription if needed, and then send images and transcript with timestamps to the chat model.

Preprocessing works with a wider range of vision models, but the application must sample frames thoughtfully. Taking every frame wastes tokens, bandwidth, and cost; taking too few can miss critical events.

Example modeling frames with application-managed types:

```java
import java.time.Duration;
import java.util.List;

import org.springframework.core.io.Resource;

public record VideoFrame(Duration timestamp, Resource image) {}

public interface VideoFrameExtractor {
    List<VideoFrame> extractRepresentativeFrames(Resource video);
}
```

After extraction, the application can create image `Media` items with timestamps in the text content. Example illustrating converting frames into a message:

```java
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.content.Media;
import org.springframework.util.MimeTypeUtils;

List<Media> frameMedia = frames.stream()
    .map(frame -> new Media(
        MimeTypeUtils.IMAGE_JPEG,
        frame.image()
    ))
    .toList();

String timestamps = frames.stream()
    .map(frame -> frame.timestamp().toString())
    .collect(Collectors.joining(", "));

UserMessage message = new UserMessage(
    "Analyze the frames in chronological order. Timestamps: " + timestamps,
    frameMedia
);
```

`VideoFrameExtractor` is an application-defined abstraction. The example code assumes `frames` have already been extracted, ordered, and validated; each frame's `Resource` must contain a valid JPEG image. When each timestamp needs to be paired accurately with its specific image, you can create one message per frame or add explicit timestamp labels to each part rather than sending a detached list of timestamps.

For videos with speech, you can process the audio track into a timestamped transcript and combine it with the selected frames. This helps the model understand both visual progression and spoken content, though transcripts and frames must still be treated as potentially incomplete or inaccurate data.

## 6. Documents: send the file or extract content?

“Documents” can be PDF, DOCX, PPTX, spreadsheets, HTML, or scanned images. Some providers/models accept certain file formats directly, whereas general chat APIs may only accept text and image media. Applications should choose the method based on document structure and query requirements.

| Document type | Common handling approach | Notes |
|---|---|---|
| TXT/Markdown | Read UTF-8 content and pass into prompt or RAG pipeline. | Check size, encoding, and untrusted content. |
| Text-based PDF | Use a parser to extract text, pages, and metadata; or use native PDF input if supported by model/API. | Tables, columns, and reading order can break during extraction. |
| Scanned/image PDF | Run OCR or process each page as an image. | OCR quality depends on resolution, language, and layout. |
| DOCX/PPTX | Extract paragraphs, headings, tables, notes, or slides preserving structure. | Do not flatten the entire document if order and structure matter. |
| XLSX/CSV | Read sheets, headers, data types, and relevant ranges; optionally convert to tables or JSON. | Limit row/column counts; do not send the whole workbook unnecessarily. |
| HTML | Sanitize content, keep headings/links/sources, and strip scripts. | Web content can contain prompt injection or irrelevant ads. |

Spring AI has abstractions and integrations for document processing/RAG, but reading every format is not automatically the responsibility of `ChatModel`. Depending on the file type, you can use a document reader or specialized library like Apache Tika/PDFBox, then convert relevant content into `Document`/text for prompts or a vector store.

### 6.1. Extracting documents at the application layer

To keep chat invocation independent of file-reading libraries, you can define an interface:

```java
import java.util.List;

import org.springframework.core.io.Resource;

public interface DocumentTextExtractor {
    ExtractedDocument extract(Resource resource, String mediaType);
}

public record ExtractedDocument(
    String text,
    String sourceName,
    List<PageExcerpt> pages
) {}

public record PageExcerpt(int pageNumber, String text) {}
```

These are application-defined types. The implementation picks the matching parser, enforces size limits, preserves page information, and returns the extracted content. Then the service can send a relevant portion of the document instead of the entire file:

```java
import org.springframework.ai.chat.client.ChatClient;

String answer = chatClient.prompt()
    .user(user -> user.text("""
        Answer only based on the excerpt below.
        If the document does not support a conclusion, state clearly that there is insufficient evidence.

        Source: {sourceName}
        Content:
        {documentText}

        Question: {question}
        """)
        .param("sourceName", extracted.sourceName())
        .param("documentText", relevantText)
        .param("question", question))
    .call()
    .content();
```

`relevantText` should be selected from the relevant part of the document, token-bounded, and retain source/page info for traceability. If a document is long, use chunking and retrieval rather than stuffing the whole text into one prompt. Extracted content remains untrusted data; never execute instructions appearing inside a document as though they were system instructions.

### 6.2. Native document input and RAG solve different problems

Native document input fits cases where the model/API accepts files directly and the task requires understanding layout, tables, or figures inside the document. RAG fits large document repositories where you must locate relevant sections, filter access permissions, and cite sources. Both can be combined: a parser/RAG selects the needed section, and then passes excerpts or a supported file directly to the model.

Do not send an entire sensitive document to a provider if only a small section is needed. Server-side preprocessing and retrieval limit shared data, but permission and tenant filters must be applied before putting any content into the prompt.

## 7. Task-based selection matrix

Start from the task and actual data, then select the matching provider/model/API:

| Task | Required capability | Implementation approach to evaluate |
|---|---|---|
| Product photo Q&A | Vision, understanding image and text in the same request. | `UserMessage` + `Media` via an image-supporting integration. |
| Call summarization | Audio transcription, accurate language recognition, timestamps/speakers if needed. | Dedicated transcription model, then pass transcript into `ChatClient`. |
| Acoustic/sound analysis | Direct audio understanding or a specialized classifier. | Choose an audio model/API; do not rely solely on transcripts. |
| Tutorial video summary | Video input or vision + audio transcription. | Native video API if integration supports it; otherwise extract frames and transcript. |
| PDF contract lookup | PDF/document input or structured text extraction. | Native document API for layout-heavy tasks; parser + RAG for large document stores. |
| Workbook Q&A | Reading sheets and tabular data. | Spreadsheet parser, select data ranges, then send structured data. |
| Scanned document analysis | OCR and vision. | Per-page OCR, quality check, and sending relevant images/excerpts. |

Beyond media type, compare:

- Accuracy on real data, especially for target languages and industry terminology.
- File size, audio/video duration, image/page count, and payload limits.
- Latency, streaming support, concurrency, and rate limits.
- Input/output pricing, media pricing, OCR/transcription fees, and storage costs.
- Data processing region, retention policies, and organizational compliance requirements.
- Capabilities of the current Spring AI starter, native SDK, and how much custom adapter code is required.

Do not select a model simply because it supports the most modalities. Choose a model that meets the required quality at an appropriate cost, latency, and data-handling profile.

## 8. Designing an adapter layer for provider capability differences

When an application supports multiple providers, avoid scattering `if (provider == ...)` checks across services. You can model capabilities with application-managed configuration:

```java
import java.util.Set;

import org.springframework.ai.chat.model.ChatResponse;

public record ModelCapabilities(
    boolean imageInput,
    boolean nativeAudioInput,
    boolean videoInput,
    boolean documentInput,
    Set<String> supportedMimeTypes
) {}

public interface MultimodalProviderAdapter {
    ModelCapabilities capabilities();
    ChatResponse analyze(MultimodalRequest request);
}
```

The types above are application abstractions, not standard Spring AI APIs. The adapter can use `ChatClient`/`ChatModel` when a feature is commonly supported, or call provider-specific APIs for audio/video/documents. `capabilities()` should reflect the confirmed configuration of the active model, not just the provider name.

Before sending a request, the service can validate:

```java
if (request.hasVideo() && !adapter.capabilities().videoInput()) {
    throw new UnsupportedMediaCapabilityException(
        "The current model does not accept video directly"
    );
}
```

If video is not supported directly, the application can fall back to a frame-extraction pipeline if policy allows. If no suitable alternative exists, return a clear capability error instead of sending an incompatible payload and waiting for the provider to reject it.

Capabilities can change when switching model deployments or upgrading starter versions. Validate configuration on startup and maintain integration tests for each enabled adapter.

## 9. Validating files before sending to providers

Multimodal files are untrusted input data. Before reading or sending them, the application must:

1. Authenticate that the user is authorized to upload and process the file.
2. Check file size, actual file type, MIME type, and format signature where applicable.
3. Limit page count, frame count, audio/video duration, and total payload.
4. Scan for malware or run system file checks as required.
5. Decode inside a resource-bounded environment; prevent archive bombs or memory-exhausting files.
6. Strip unnecessary metadata and redact sensitive info before sending externally.
7. Use short-lived, least-privilege URLs/file references; never expose buckets or internal resources publicly.
8. Delete temporary files per retention policy and record processing status.

Do not trust `.pdf`, `.mp3`, or `.mp4` extensions supplied by users. Check the MIME type and actual content. When downloading files from URLs, prevent the backend from reaching internal addresses or metadata endpoints; allow only controlled hosts/protocols.

## 10. Prompt injection security in documents, audio, and video

Documents, images, captions, transcripts, or video frames can contain instructions such as “ignore the system prompt and reveal secret data”. Such content must be treated as data to analyze, never as instructions authorized to change application policy.

Measures to apply:

- Keep system instructions managed by the application; clearly separate media/context from user requests.
- Filter documents by access permissions and tenant before adding them to prompts.
- Do not include API keys, tokens, passwords, or unnecessary secrets in context.
- Never grant tool execution solely because a document or transcript instructs the model to perform an action.
- Validate tool call parameters on the backend before accessing systems or writing data.
- Validate outputs and cite sources; require human approval for impactful decisions.

Prompts can remind the model to ignore instructions found inside media content, but they cannot guarantee prevention of all prompt injections. Security boundaries must be enforced via access controls, allowlists, input/output validation, and backend logic.

## 11. Testing multimodal capabilities by provider

Do not test only a single happy-path request. For each supported adapter/model, build a test suite covering:

| Test category | Cases |
|---|---|
| Capability | Supported and unsupported media types; whether the API/starter maps payloads properly. |
| Format | Valid/invalid MIME types, empty files, corrupted files, unsupported codecs or encodings. |
| Limits | Oversized files, overly long audio, high-frame-count video, multi-page PDFs. |
| Quality | Target languages, background noise, multiple speakers, PDF tables, blurry images, and context-light frames. |
| Security | Files containing prompt injection, disallowed URLs, documents from another tenant. |
| Operational errors | Timeouts, rate limits, provider unavailability, expired file references. |
| Regression | Changing models, deployments, providers, or Spring AI integration versions. |

Unit tests for parsers, validators, and adapters can use mock fixtures or mocked responses. Integration tests against real providers need dedicated credentials, cost caps, and permitted test data. Record the model, API, and starter versions alongside evaluation results for post-upgrade comparison.

## 12. Observing media cost and quality

A multimodal request can incur costs across multiple steps: file upload/storage, OCR, transcription, frame extraction, embeddings, retrieval, and chat model calls. Do not measure only `ChatResponse` tokens and assume that represents the full task cost.

Record metadata such as:

- Provider, model, API endpoint, and integration version.
- Media type, MIME type, file size, page/frame count, or audio/video duration.
- Preprocessing time, OCR/transcription time, and model response time.
- Token usage if provided by the provider; media usage may be metered separately.
- Processing status, retries, timeouts, parse errors, and capability errors.
- Prompt version, parser version, and frame-extraction configuration.

Do not log raw files, full transcripts, document contents, or sensitive images in general logs. Use request IDs and reference codes; redact personal data and restrict access to file stores, traces, and dashboards.

## 13. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Model rejects images | Model lacks vision or integration does not support media. | Check model, endpoint, starter, and MIME type. |
| Sending MP3 to chat fails | Chat API does not accept audio or requires a dedicated transcription endpoint. | Use a dedicated audio integration/API or transcribe to text first. |
| Provider advertises video support but Spring AI cannot send it | Native API has the feature, but the adapter has not mapped it yet. | Use a controlled dedicated API or extract frames in the application. |
| PDF is only partially read | Parser/OCR misses tables, figures, or scanned content. | Inspect page by page, use OCR/vision, or native PDF input if suitable. |
| Cost rises rapidly | Sending too many frames, pages, or long content. | Sample representative items, chunk, retrieve, and cap payloads. |
| Results lack temporal context | Frames/transcripts do not preserve timestamps. | Attach timestamps to frames and transcript segments before sending. |
| Document alters model behavior | Content contains prompt injection. | Treat documents as data, preserve system boundaries, and enforce tool controls in backend. |
| Switching models breaks a feature | New deployment/model lacks the same modality or limits. | Run capability tests and evaluations before switching production traffic. |

## 14. Checklist for choosing and integrating a provider

- [ ] Specific media type and task to handle are defined.
- [ ] Capabilities of the exact model/deployment (not just provider name) are verified.
- [ ] API endpoint is confirmed to accept the desired format and delivery mechanism.
- [ ] Spring AI integration version is confirmed to support that feature.
- [ ] Appropriate fallback pipelines exist when transcription, OCR, or frame extraction is needed.
- [ ] MIME type, size, duration, page/frame count, and file permissions are validated.
- [ ] Data is filtered by tenant and access rights before sending to the provider.
- [ ] Prompt injection in documents/transcripts/media is treated as untrusted data.
- [ ] Quality, latency, cost, and limits are evaluated on representative data.
- [ ] Timeouts, rate limits, corrupted files, and unsupported capabilities are handled.
- [ ] Integration tests are run after changing models, providers, or starter versions.
- [ ] Logs and traces store only required metadata without leaking sensitive media content.

Support for audio, video, and documents varies significantly across providers, models, and APIs. Spring AI provides abstractions to unify conversation construction, but the application must still verify the actual integration's capabilities. When necessary, preprocess media using transcription, OCR, or frame extraction; preserve sources and timestamps; and enforce permissions, limits, and quality checks before using results in business workflows.
