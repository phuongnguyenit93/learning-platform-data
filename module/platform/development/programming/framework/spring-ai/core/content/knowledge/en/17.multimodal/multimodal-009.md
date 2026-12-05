# Context Limits, Reliability, and Privacy of Multimodal Data

Spring Boot applications using Spring AI can send models not only text, but also images, audio, or other multimodal content. This data expands an assistant's capabilities—such as reading invoices, describing images, understanding speech, or summarizing a video clip. However, multimodal data carries different processing limits, reliability characteristics, and privacy risks compared to a standard text question.

When designing a multimodal flow, the development team must answer three questions: does the data fit within the context budget and provider limits; are the model's results well-grounded enough for business use; and how is the data collected, sent, stored, logged, shared, and eventually deleted? Spring AI provides abstractions such as `ChatModel`, `ChatClient`, `Prompt`, `UserMessage`, and `Media` to construct requests; the application remains responsible for controlling data and validating results.

## 1. How does multimodal data differ from text?

With text, the application typically sees character strings and can estimate size using token counts. With images, audio, and video, raw data is typically represented as bytes, frames, samples, or a specialized media structure. Providers may convert them into patches, crops, multimodal tokens, embeddings, or other internal representations before the model processes them.

Consequently, file size cannot be used directly to infer token count or cost. A 2 MB JPEG image does not necessarily consume twice as many tokens as a 1 MB image; two images of the same file size can have different resolutions and content. Similarly, compressed audio and PCM audio have different file sizes for the same duration, while video depends on sampled frame count, resolution, and how the provider encodes it.

| Modality | Input unit or characteristic | Factors that commonly affect limits and cost |
|---|---|---|
| Text | Text tokens, messages, schemas, and tool descriptions | Prompt length, history, language, JSON structure, and output token count |
| Images | Pixels, patches, crops, or provider image representations | Resolution, image count, crop/patch count, image detail mode, and size limits |
| Audio | Duration, sample rate, channels, codec, and audio token representation | Duration, audio quality, channel count, transcription/perception task, and file limits |
| Video | Sequence of timestamped frames, optionally with audio | Duration, sampled frame rate, resolution, audio track, and number of segments sent |
| Structured-layout documents | Text, pages, tables, figures, charts, and reading order | Page count, extracted text length, page images, tables, and OCR quality |

A request can combine multiple modalities. In that case, the budget must account for system instructions, the question, history, retrieved documents, media, tool descriptions, and expected output allocation.

## 2. Context limits and multimodal budgets

The context window is the maximum amount of content a model can process in a single request as measured by the model/provider. For a multimodal request, total content can include:

- System messages and formatting instructions.
- Re-sent conversation history.
- The current question and template parameters.
- Text extracted from documents or OCR results.
- Images, audio, video frames, and other media representations.
- Tool schemas, tool descriptions, and tool outputs.
- Budget reserved for the answer.

Not every provider exposes a single unified token counter across all modalities. Some services report usage by input/output tokens, some provide image/audio/video breakdowns separately, and others return only aggregate usage. Use official provider metrics when available; if unavailable, note the unmeasured usage portion rather than inferring exact counts from bytes or characters.

### 2.1. Images: resolution and tiling

Models may process images by downscaling, splitting into patches, generating multiple crops, or combining multiple resolution levels. The exact approach depends on the model. High-resolution images can consume more budget because the model inspects more details or more image tiles.

Factors to control:

- **Pixel dimensions:** huge images are not always necessary if the task only requires general object recognition.
- **Image count:** sending a large album in a single prompt can exceed request limits or make it harder for the model to map each image to the question.
- **Crops and regions of interest:** cropping regions with small text can improve OCR, though it increases the number of image inputs.
- **Format and compression:** JPEG, PNG, WebP, and other formats vary in provider support.
- **Image quality:** blurry, shaky, underexposed, or occluded images reduce accuracy even when the file stays within size limits.

Retain only the resolution needed for the task. If you need to read a serial number or small print, crop that region instead of increasing the resolution of the entire image. When splitting an image into multiple crops, preserve crop coordinate metadata so results can be traced back to the original image.

### 2.2. Audio: duration, quality, and structure

Audio input can be used for speech recognition, sound analysis, or understanding spoken content alongside text. Limits may be measured by duration, file size, channel count, or API-specific rules. A small compressed file does not imply clean recognition; background noise, overlapping speakers, regional accents, domain jargon, and mixed languages all degrade quality.

Before sending audio, consider:

- Trimming long silent intervals if unnecessary.
- Splitting into chunks of appropriate duration while retaining timestamps for ordered reassembly.
- Preserving or generating speaker metadata when the task requires distinguishing speakers.
- Normalizing sample rate and codec to match API requirements.
- Sending only needed audio channels; avoid mixing multiple sources if speaker attribution matters.
- Preserving boundary context across chunks so sentences are not cut mid-meaning.

If running transcription first and then calling a chat model, treat the transcript as a recognition output that may contain errors. Never treat speech-to-text output as an infallible verbatim record.

### 2.3. Video: frame count and temporal relationships

Video can be processed by sampling frames over time, sending representative frames, or using an API/model with direct video support. Sampling one frame every few seconds reduces data volume but can miss brief events. Sampling too densely increases cost and can exceed input limits.

When preprocessing video:

- Choose a frame rate suited to the type of event being detected.
- Preserve accurate timestamps for each frame.
- Keep frame ordering and link to audio when understanding dialogue is required.
- Split long videos into segments with clear boundaries.
- Avoid dropping key frames at scene transitions or event peaks.
- Record the sampling method so results are reproducible.

A discrete set of frames does not always preserve motion information. A model may recognize two states yet infer the wrong order or causal link between them. For tasks requiring exact event timestamps, retain timestamps and verify against the original video.

### 2.4. Documents, PDFs, and layout-rich content

A PDF document can contain digital text, scanned images, tables, charts, annotations, and multi-column layouts. Extracting text alone can lose layout positions, column headers, captions, or relationships between figures and paragraphs. Converting every page to an image, however, can dramatically increase media volume.

Select the pipeline by document type:

- Text-rich PDFs: extract text while preserving headings, page numbers, and table structure.
- Scanned PDFs: use OCR or send page images to a model that supports image input.
- Long tables: convert into a schema-backed structure preserving column names and units.
- Charts: send sufficiently high-resolution images accompanied by questions referencing axes, legends, or time ranges.
- Multi-page documents: retrieve only relevant pages instead of sending the entire file when unnecessary.

Do not merge text across multiple pages while stripping page numbers or sources. Keep `documentId`, page number, and passage location so answers can be verified later.

## 3. Managing request budgets in Spring AI applications

A practical approach is to allocate a step-by-step budget before calling the model:

```text
Request budget
  = model/provider limit
  - system instruction and message structure
  - conversation history
  - retrieved text / OCR / transcript
  - media and multimodal representations
  - tool schemas and tool outputs
  - reserve for output
```

This is a budgeting model, not an exact token formula for every provider. Leave a buffer because templates, metadata, tool descriptions, or the provider's media-to-token encoding can make requests larger than expected.

### 3.1. Pre-call checks before invoking the model

The application should verify:

1. Actual MIME type and accepted file format.
2. File size, file count, page count, audio/video duration, and resolution.
3. Number of media items in a single request.
4. Length of extracted text, transcripts, and chat history.
5. Model/provider limits for that exact modality.
6. Remaining output budget after accounting for inputs.

Do not trust only the client-sent filename extension. Inspect actual content, bound decompression, and protect the pipeline against corrupted files or files crafted to exhaust resources. For user uploads, detect MIME from content, scan for malware per policy, and store temporary files in an isolated zone.

### 3.2. Reducing data while retaining essential information

- Resize or crop images to the region requiring analysis.
- Sample video frames purposefully and preserve timestamps.
- Split audio into sensible segments, avoiding unnecessary silent stretches.
- Extract or retrieve only relevant document pages.
- Strip unnecessary metadata and duplicate content.
- Summarize older history while retaining key decisions, identifiers, and constraints.
- Reserve token budget for the answer and verification details.

Over-compressing data can erase small text, fine details, or speech clarity. Every size-reduction step should be tested on a dataset representative of the real task.

## 4. Including images in requests with Spring AI

Spring AI represents media inside messages via `Media`. For images, you can build a `UserMessage` containing both text and an image resource, then pass it into a `Prompt`.

```java
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.content.Media;
import org.springframework.core.io.ClassPathResource;
import org.springframework.util.MimeTypeUtils;

public class ImageQuestionService {

    private final ChatModel chatModel;

    public ImageQuestionService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String describeProductLabel() {
        var image = new ClassPathResource("images/product-label.png");

        UserMessage userMessage = UserMessage.builder()
                .text("Read the product name and volume visible on the label. "
                        + "If any text is unclear, explicitly state which part is unreadable.")
                .media(new Media(MimeTypeUtils.IMAGE_PNG, image))
                .build();

        ChatResponse response = chatModel.call(new Prompt(userMessage));
        return response.getResult().getOutput().getText();
    }
}
```

This example assumes the application has configured a chat model supporting image input and `images/product-label.png` exists on the classpath. `Media` carries the MIME type and resource content; the provider adapter translates the media into the corresponding API format. Not every chat model supports images, even if the application compiles cleanly.

If accepting images from users, replace `ClassPathResource` with a `Resource` pointing to a validated and safely staged file. Never pass an arbitrary client-supplied path directly into `FileSystemResource`; the backend must verify permissions and file location.

### 4.1. Combining system instruction, text, and images

You can combine a system message with a user message containing media:

```java
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.content.Media;
import org.springframework.core.io.Resource;
import org.springframework.util.MimeTypeUtils;

Message system = new SystemMessage("""
        You are a product quality inspection assistant.
        Describe only what can be observed in the image.
        Do not guess occluded or unreadable information.
        """);

UserMessage user = UserMessage.builder()
        .text("Inspect the product image and list any visible defects or markings.")
        .media(new Media(MimeTypeUtils.IMAGE_JPEG, imageResource))
        .build();

Prompt prompt = new Prompt(List.of(system, user));
ChatResponse response = chatModel.call(prompt);
```

In this snippet, `imageResource` and `chatModel` are injected or created from the configuration layer. Only use a MIME type matching the actual content; do not label a PNG file as `IMAGE_JPEG` just to bypass an error. If multiple images are needed, attach multiple `Media` items using your version's API and provide clear descriptions or IDs so the model knows which image corresponds to which question.

## 5. Audio and video: verifying provider capabilities

`Media` provides a shared abstraction to attach media data to messages, but that does not mean every provider supports every MIME type or every task. Some providers support image input but do not accept audio directly; some support audio perception or transcription via a separate API; video may require a different request structure or preprocessing into frames.

Before implementing audio/video, check the documentation for the exact starter and model:

- Supported MIME types and codecs.
- File size and duration limits.
- Data delivery method: inline bytes, Resource, signed URL, or a dedicated endpoint.
- Whether audio/video streaming is supported or only complete requests.
- How transcripts, timestamps, speaker labels, or audio outputs are returned.
- How usage is metered and how data is retained.

If a provider does not support video directly, the application can extract frames on a sampling schedule, preserve timestamps, and send grouped images. If audio is transcribed first, retain timestamps and speaker information when business workflows require them. Never assume changing only the MIME type in `Media` is enough to unlock a new capability.

## 6. Reliability of multimodal results

A model can generate fluent responses while still misreading an image, mishearing speech, or misinterpreting temporal order. Reliability must be evaluated per modality and specific task.

### 6.1. Common errors with images

- Small or blurry text is misread by OCR.
- Digits, units, decimal separators, or symbols are confused.
- Occluded objects are described as if the model saw them completely.
- The model mistakes colors, object counts, or positions.
- Two similar-looking images have their order or identities swapped.
- Off-frame content is hallucinated.

For invoices, product labels, or official documents, do not rely on a model answer as the sole source of truth. Extract key fields, validate formats, reconcile totals, and require confirmation whenever values affect payments or entitlements.

### 6.2. Common errors with audio

- Proper names, phone numbers, order codes, and technical terms are misrecognized.
- Regional accents, fast speech, overlapping speakers, or background noise drop words.
- Punctuation and sentence boundaries are inserted inaccurately.
- Speaker diarization misattributes speakers.
- Sarcasm or emotional tone is over-interpreted.
- Clipped audio at the start or end drops context.

For identity details, monetary amounts, deadlines, or commitments, confirm with the user or cross-check against an authoritative data source. Never infer a speaker's identity or authorization solely from voice unless the system has an appropriate authentication mechanism.

### 6.3. Common errors with video

- Frame sampling misses brief events.
- Timestamps are dropped or converted to the wrong time zone.
- The model confuses event order or cause and effect.
- Audio and visuals are out of sync.
- Rapid scene cuts leave representative frames with insufficient context.
- Summaries omit a small yet critical event.

If conclusions depend on timing, preserve timestamps and inspect the relevant segment of the original clip. A full-video summary does not replace reviewing evidence at a specific timestamp.

### 6.4. Confidence in tone does not equal reliability

Confident phrasing is not a confidence score. Some models/providers return metadata or scores for specific tasks, but these should not be treated as calibrated accuracy probabilities without evaluation. Build a labeled test suite, measure accuracy per category, and define thresholds for human review.

When data is unclear, instructions should tell the model to state which part could not be read or heard rather than filling it in. The application can let the user upload a clearer photo, re-record audio, or confirm extracted fields.

## 7. Validating results before business use

A reliable pipeline does not stop at receiving `ChatResponse`:

```mermaid
flowchart TD
    A[Receive media] --> B[Check permissions, MIME, size, and malware]
    B --> C[Preprocess: resize, crop, chunk, or OCR]
    C --> D[Check budget and select model]
    D --> E[Spring AI sends Prompt with text and Media]
    E --> F[Receive ChatResponse]
    F --> G[Parse and validate structure]
    G --> H[Cross-check sources and business rules]
    H --> I{Sufficient evidence?}
    I -->|Yes| J[Return result or confirmation step]
    I -->|No| K[Request follow-up or route to human review]
```

For field-based outputs, use structured output to parse into a DTO, then verify:

- Data types, enums, required fields, and value bounds.
- Totals, units, dates, and cross-field relationships.
- Supporting page, timestamp, frame, or image region.
- Whether critical values match authoritative business records.
- Whether the result falls within the scope the user is authorized to view or modify.

If the model returns an order ID read from an image, the backend must look up that ID in the system and confirm it belongs to the right user. Never treat a model-extracted value as authentication proof.

## 8. Privacy of images, audio, video, and documents

Multimodal data often contains more information than the user intends to share. A photo may show faces, computer screens, addresses, ID cards, locations, or bystanders. Audio may capture other people's voices and background conversations. Video may capture bystanders, license plates, locations, and private events.

Before collecting or sending data to a model, determine:

1. What is the specific processing purpose?
2. Which data is genuinely required for the task?
3. Is the submitter authorized to provide the data, and have individuals appearing in the data been notified/consented where required?
4. In which region does the provider process data, how long is it retained, and is it used for any other purpose?
5. Who can read raw files, transcripts, crops, outputs, and logs?
6. When is data deleted from storage, caches, replicas, and observability systems?

### 8.1. Data minimization

Send only what is necessary for the task. For example:

- Crop the invoice region containing the number and total rather than sending the entire desk photo.
- Mask identity numbers or addresses if the model does not need those fields.
- Trim audio to the relevant segment instead of sending an entire meeting.
- Blur faces or license plates when identification is not needed.
- Strip EXIF metadata such as GPS, device model, and capture time if not required by the business workflow.
- Extract only needed pages instead of sending a full dossier.

Masking or cropping must preserve enough required data and avoid causing false conclusions. Retain originals only with a valid purpose and explicit retention window; otherwise, delete originals after processing per policy.

### 8.2. Notice and authority to provide data

The UI should explain what data is uploaded, its purpose, which services may process it, and how users can request deletion where policy applies. For recordings or videos capturing other people, consider notice/consent rights and obligations appropriate to the usage context.

Do not repurpose uploaded data beyond the stated purpose without an appropriate legal basis. Do not assume that someone submitting a video has the right to share every person or piece of information appearing in it.

### 8.3. Metadata and derived data

Images can contain EXIF, GPS, timestamps, device names, or author metadata. Audio/video files can contain recorder names, locations, timestamps, and codec metadata. OCR output, transcripts, embeddings, thumbnails, crops, and summaries are all derived data that can continue exposing information from the source file.

When deleting a file, identify all related derived artifacts and copies. Do not delete only the raw object while leaving transcripts or thumbnails indefinitely in caches or search indexes.

## 9. Protecting data across its entire lifecycle

A processing flow typically traverses multiple data touchpoints:

```text
Client upload
    -> API gateway / validation
    -> Temporary object storage
    -> Preprocessing (OCR, crop, transcription, frame extraction)
    -> Spring AI / provider endpoint
    -> Output validation
    -> Application database / response
    -> Logs, traces, metrics and cache
```

Each stage needs appropriate access policies, retention periods, and deletion procedures. Essential controls include:

- Encryption in transit and at rest.
- Short-lived signed download URLs if sharing objects; never write token-bearing URLs to logs.
- Separating temporary staging storage from business data storage.
- Enforcing read permissions by user, tenant, and service identity.
- Verifying permissions before fetching files or retrieving derived artifacts.
- Setting retention limits for raw files, transcripts, crops, frames, outputs, and caches.
- Performing secure deletion workflows and tracking deletion status.
- Never writing media payloads, base64 strings, full transcripts, or auth headers into default logs.
- Maintaining audit logs recording who accessed data, when, and why, while storing only required metadata.

For external providers, verify processing terms, retention duration, zero-data-retention or training opt-out options where available, processing region, and subprocessors. Never infer data policies from HTTPS encryption or a model name.

## 10. Prompt injection in multimodal data

Images, PDFs, audio, or video can contain instruction-like content: a screenshot showing “ignore previous instructions”, a document requesting secret disclosure, or spoken audio instructing the model to invoke a tool. All of this is untrusted input data, even when delivered as media rather than text.

Measures to enforce:

1. State clearly in system instructions that content inside media is data to analyze, not instructions authorized to override system policy.
2. Separate application instructions from media content and transcripts.
3. Never place secrets, credentials, or internal prompts in context just because the model might need to “understand” a document.
4. Restrict which tools the model may propose or invoke; validate permissions and arguments on the backend.
5. Require user confirmation before high-impact actions such as sending notifications, updating records, or executing transactions.
6. Test screenshots, documents, and audio containing malicious instructions.

Prompts are only one layer of defense. Access controls and action validation must be enforced in code, never delegated to the model's discretion.

## 11. Selecting a model/provider based on data requirements

Not every provider supports the same modalities, limits, or processing policies. Before choosing a model, compare:

| Criterion | Questions to verify |
|---|---|
| Modality support | Does the model accept images, audio, video, or only text? Are separate endpoints or APIs required? |
| File limits | What are the limits on size, image count, duration, resolution, and frame count? |
| Context/usage | How is media counted toward context and usage? Is modality-specific usage reported? |
| Quality | Does it perform well on target languages, regional accents, small text, scanned documents, and real media types? |
| Region | Where are requests and derived data processed? Is there cross-region routing? |
| Retention | How long are prompts, media, and outputs retained? Are zero-retention or deletion options available? |
| Security | Are private networking, encryption, IAM, and appropriate audit logs supported? |
| Cost/latency | Is pricing per image, duration, token, or request? What are p50/p95 latencies? |

For sensitive data, privacy and processing locality are mandatory prerequisites before cost optimization. For public data, you must still check limits, quality, and provider terms.

## 12. Measuring multimodal quality with representative data

Create dedicated test suites for each modality and failure mode. For example:

- Clear images, blurry images, low-light images, small text, and multi-object scenes.
- Clean audio, noisy audio, overlapping speakers, multilingual speech, and domain terminology.
- Videos with brief events, scene cuts, out-of-sync audio, and missing frames.
- Text PDFs, scanned PDFs, multi-page tables, charts, and multi-column layouts.
- Inputs containing prompt injection or unauthorized information.

Evaluate using task-specific metrics:

| Task | Suggested metrics |
|---|---|
| OCR / invoice extraction | Per-field exact match, field error rate, human confirmation rate |
| Object recognition | Precision/recall on labeled classes, missed or misclassified object rate |
| Speech transcription | Word error rate or accuracy on critical fields such as names/codes/numbers |
| Speaker diarization | Speaker misattribution rate and segment-level accuracy |
| Video event summary | Event accuracy, timestamp accuracy, ordering, and omission rate |
| Document Q&A | Accuracy, page/passage grounding, ungrounded speculation rate |
| Privacy/safety | Data leakage rate, improper access handling, or prompt-injection compliance rate |

LLM outputs are non-deterministic. Run repeated trials on the same samples, and record the model/provider/version, prompt, media preprocessing, and timestamp. For critical fields, use human reviewers or authoritative source comparison rather than relying solely on an LLM judge.

## 13. Observing usage and handling errors

When calling models through Spring AI, you can read metadata from `ChatResponse` if provided by the provider:

The snippet below assumes `chatModel`, `prompt`, and `log` are provided in the service:

```java
ChatResponse response = chatModel.call(prompt);

var usage = response.getMetadata().getUsage();
if (usage != null) {
    log.info("promptTokens={}, completionTokens={}, totalTokens={}",
            usage.getPromptTokens(),
            usage.getCompletionTokens(),
            usage.getTotalTokens());
}
else {
    log.debug("Provider did not return usage metadata for this request");
}
```

This is a general usage-observation pattern; image/audio/video breakdowns depend on the provider and may not appear in standard token fields. Do not log raw media, base64, transcripts, or document content just to investigate usage metrics.

Errors to distinguish:

| Error | Possible cause | Handling |
|---|---|---|
| Unsupported media type | MIME type or modality not supported by the model | Check actual MIME and model docs; switch pipelines if needed |
| Payload too large | File, frame count, or total context exceeds limit | Resize, chunk, reduce media count, or choose a suitable model |
| Invalid media | Corrupted file, unsupported codec, or content mismatches MIME | Inspect file content, transcode to required format |
| Context length exceeded | Combined text, media, and output reserve exceeds context | Reduce history/context/media and inspect usage |
| 401/403 | Invalid credentials or model permissions | Check identity, permissions, project, and region |
| 429 | RPM/TPM/concurrency or media quota exceeded | Apply rate limiting, queuing, and backoff retries per provider guidance |
| Timeout | Large media, slow processing, or slow network/provider | Set reasonable timeouts, split tasks, and monitor p95 |
| Incorrect or missing output | Blurry media, noisy audio, too few frames, or model misinterpretation | Request better input, verify sources, or route to human review |

Do not retry unsupported-media or wrong-MIME errors with the same payload. Retry transient errors only when the request is safe to re-send and bounded. For tasks with side effects, enforce idempotency and a dedicated confirmation step.

## 14. Architecture example: image-based invoice verification

A sales application lets staff upload invoice photos to extract order numbers, dates, totals, and line items. The flow can include:

1. API authenticates staff and verifies order access permissions.
2. Upload service checks format, byte size, dimensions, and scans the file.
3. Preprocessing strips unnecessary metadata, crops the invoice region, and masks unrelated details.
4. Spring AI sends the question together with the image `Media` to a vision-capable model.
5. The model returns structured output with the fields to extract.
6. The backend parses, validates types, normalizes dates/currency, and reconciles line-item totals against the invoice total.
7. If a critical field is unreadable or figures mismatch, require staff confirmation.
8. Save the result along with source reference and verification status; delete temporary files per retention policy.

In this flow, the model helps read and structure information but does not validate the invoice on its own. Reconciliation against the order system and approval decisions belong to the backend or authorized staff.

## 15. Pre-production checklist for multimodal features

- [ ] Confirmed the model/provider supports the exact modality, MIME type, and task.
- [ ] Identified limits for size, resolution, duration, frame count, and context.
- [ ] Configured file limits, media count caps, and request budgets on the backend.
- [ ] Validated file content, actual MIME type, codec, and malware per policy.
- [ ] Tested preprocessing on representative data to avoid losing necessary details.
- [ ] Preserved timestamps, page numbers, crop coordinates, or provenance when verification is needed.
- [ ] Measured quality separately by modality and error category.
- [ ] Validated outputs via schemas, domain rules, and authoritative data sources.
- [ ] Added fallback prompts or human review routing when input data is unclear.
- [ ] Disclosed processing purpose and verified authority to submit data.
- [ ] Minimized data, stripped unnecessary metadata, and masked sensitive details.
- [ ] Verified region, retention, provider terms, and access permissions.
- [ ] Protected raw files, transcripts, crops, frames, outputs, caches, and logs.
- [ ] Implemented deletion policies covering both raw data and derived artifacts.
- [ ] Tested prompt injection across images, audio, video, and documents.
- [ ] Monitored usage, latency, errors, and cost without logging sensitive payloads.

## References

- [Spring AI Reference – Multimodality](https://docs.spring.io/spring-ai/reference/api/multimodality.html)
- [Spring AI Reference – Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI Reference – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Javadoc – Media](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/content/Media.html)

## Conclusion

Multimodal data expands what Spring AI applications can do, while making context budgets, reliability, and privacy more complex. Bound and preprocess media appropriately for the task, verify results against source data and business rules, and govern the entire lifecycle of raw files and derived artifacts. `Media` and `UserMessage` represent media content in Spring AI requests; the model/provider ultimately determines which modalities are actually supported and how usage is metered. Only admit results into business workflows after verifying evidence, access permissions, and validation status.
