# Multimodal Input and Model-Specific Capabilities

Users can send an AI application a text question together with images, audio, or other data. This is multimodal input. In Spring AI, an application can represent text and media content in a message and send it through `ChatModel` or `ChatClient`. However, the fact that a message can contain media does not mean every model or provider can understand every media type.

Actual processing capability depends simultaneously on the model, provider, API endpoint, integration version, and deployment configuration. When designing a feature, you need to identify the modality required by the task, choose a model that supports it, and validate the data before building the prompt.

## 1. What is multimodal input?

Multimodal input combines one or more data formats within the same task. For example:

- A user asks a question in text and attaches a product photo.
- An employee sends an invoice image and requests information extraction.
- A user provides an audio recording to transcribe into text or analyze its content.
- An application extracts frames from a video to ask about an event.
- A PDF document is extracted into text, then combined with a question in the prompt.

A request can consist of multiple parts, but each part must be represented in the right format and remain within the limits supported by the model. For example, a PNG image cannot be sent as an arbitrary text string while expecting the model to automatically recognize it as an image.

## 2. Messages in Spring AI can contain text and media

`UserMessage` represents content from the user. In addition to text, a message can carry `Media` objects with the corresponding MIME type and data. For example, with an image:

```java
import java.util.List;

import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.content.Media;
import org.springframework.core.io.ClassPathResource;
import org.springframework.util.MimeTypeUtils;

var image = new ClassPathResource("/images/product.png");

UserMessage userMessage = new UserMessage(
        "Describe the product in the image. Only state details that can be observed.",
        List.of(new Media(MimeTypeUtils.IMAGE_PNG, image))
);
```

In this example, `Media` pairs the `image/png` MIME type with a resource containing the image data. `UserMessage` holds both the question and the media in the same message. This instantiation illustrates the Spring AI API; verify the constructor and media data types against the Spring AI version used by your project.

The application can add the message to a `Prompt` and call the model:

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

Prompt prompt = new Prompt(List.of(
        new SystemMessage("You analyze images carefully and clearly state when a detail cannot be determined."),
        userMessage
));

ChatResponse response = chatModel.call(prompt);
String description = response.getResult().getOutput().getText();
```

The provider integration converts the media into the format required by the provider's API. The target model must support image input. If the model only supports text, a request containing media may be rejected or not processed in the way the application expects.

## 3. Using ChatClient for calls with images

With `ChatClient`, you can create a `UserMessage` and pass it into the prompt through the message-accepting API:

```java
String result = chatClient.prompt()
        .system("Analyze the product image. Do not speculate on brands or specifications that are not visible.")
        .messages(userMessage)
        .call()
        .content();
```

This snippet assumes `userMessage` has already been created as in the previous section and `ChatClient` is configured with a model that supports images. When using the `messages(...)` API directly, make sure the message list does not accidentally omit the system instruction or required history.

A more complete service example can receive a `Resource` from the upload layer after the file has been validated:

```java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.content.Media;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Service;
import org.springframework.util.MimeType;

@Service
class ProductImageService {

    private final ChatClient visionChatClient;

    ProductImageService(ChatClient visionChatClient) {
        this.visionChatClient = visionChatClient;
    }

    String describe(Resource image, MimeType mimeType) {
        UserMessage message = new UserMessage(
                "Describe the shape, color, and visible details in the image.",
                List.of(new Media(mimeType, image))
        );

        return visionChatClient.prompt()
                .system("Only describe what can be observed. If the image is blurry or lacks angles, state those limitations.")
                .messages(message)
                .call()
                .content();
    }
}
```

`visionChatClient` should be configured separately with a model confirmed to support image input. Do not share a single default client and assume every model has the same capabilities.

## 4. Capability differences across modalities

Spring AI provides abstractions for applications to work with models and media, but the level of support is determined by the integration and the target model.

| Input data | Required capability | Common integration approach | Points to verify |
| --- | --- | --- | --- |
| Text | Chat/text input | `UserMessage` and `Prompt` | Context window, language, token limits |
| Images | Vision/image input | `Media` in a chat message | MIME type, image count, size, image detail, and model limits |
| Audio | Audio understanding or transcription | Audio API/model; may use a specialized abstraction such as `AudioTranscriptionModel` | Audio format, sample rate, duration, language, and response type |
| Video | Video understanding or frame sequence processing | Often requires a provider-specific API or splitting video into appropriate frames/segments | Frame count, timestamps, duration, ordering, and payload limits |
| PDF/documents | Document understanding or text extraction | Content extraction, OCR, retrieval, then including relevant parts in the prompt; some providers have a separate file API | Tables, figures, layout, OCR, size, and document access permissions |

Do not assume that `Media` can represent every input type and that every provider handles it the same way. For example, speech-to-text recognition and direct audio understanding are two different tasks. Similarly, extracting text from a PDF on the backend differs from sending a PDF file directly to an API that supports document input.

## 5. Images: format, size, and quality

When sending images, check the following characteristics:

- **MIME type:** must match the actual content, such as `image/jpeg`, `image/png`, or another type supported by the model.
- **File format:** a provider may only support a specific set of formats; animated images or special formats may not be supported.
- **Size and resolution:** overly large images may be rejected, require resizing, or consume more resources.
- **Image count:** the model and endpoint may limit the number of images or total payload per request.
- **Image quality:** blurry, poorly lit, occluded, or poorly angled images reduce analysis reliability.
- **Cost:** images may be billed via a separate mechanism, such as patch/tile count or detail level; you cannot estimate cost solely from text character count.

Do not resize images blindly. For OCR or reading small labels, reducing resolution too aggressively can lose necessary detail. Choose a size appropriate for the task and the model's limits.

## 6. Choosing a model based on actual capabilities

A model name or generation alone is not enough to determine multimodal capabilities. Before choosing, check the documentation and running configuration:

1. Does the model support the required input modality?
2. Is that support available on the exact provider, API endpoint, and region being used?
3. Are there limits on format, count, size, duration, or resolution?
4. Does the model support multiple modalities simultaneously in the same request, or must they be split into multiple steps?
5. Are streaming, structured output, or tool calling supported in that multimodal mode?
6. Does quality meet requirements on real data and target languages?
7. Are cost, latency, quota, and data processing policies acceptable?

Maintain a per-task model configuration, such as `product-vision`, `support-chat`, and `audio-transcription`. Each application alias maps to a tested provider/model. When changing a model or deployment, re-run the modality and quality test suite before releasing.

## 7. Designing fallbacks when a model does not support a modality

Do not silently send an image to a text-only model and ignore the media. If the primary model does not support the required modality, the application can:

- Reject the request with a clear message stating the unsupported format or feature.
- Route to an approved vision model.
- Use OCR or a document extractor on the backend and send the extracted text to the chat model.
- Convert audio to text using a transcription service before performing content analysis.
- Ask the user to provide a more suitable version of the data.

Fallbacks must preserve requirements for access permissions, region, and data policies. Switching to another provider may change where data is processed, cost, and quality; it must be configured explicitly.

## 8. Validating media at the application boundary

User-uploaded files are untrusted data. Before creating `Media`, the backend should:

1. Authenticate the user and verify permission to submit files for the current task.
2. Check file size, actual MIME type, and format signature (magic bytes); do not rely solely on filename or client headers.
3. Limit resolution, duration, page count, or media count by data type.
4. Decode using an appropriate library and handle corrupted files, abnormal archives, or malicious content.
5. Scan for malware when required by the system's upload workflow.
6. Strip unnecessary metadata, such as EXIF data that may contain location or device details.
7. Send only the necessary portion of data to the model and comply with organizational retention/processing policies.

If using URLs instead of backend-controlled resources, validate the domain and download target. Do not let a user-supplied URL cause the backend or provider to access internal addresses, metadata services, or resources outside the allowlist. Clearly identify which party fetches the URL data and apply SSRF protection at that exact layer.

## 9. Prompts and results when analyzing media

Prompts should describe the specific task, constrain inference, and instruct the model to state uncertainty when data is insufficient. For example, with an invoice image:

```text
Extract the readable fields from the invoice image:
- invoice number
- issue date
- seller name
- total amount

If a field is blurry or absent, return null and explain briefly.
Do not guess missing values.
```

The application can request structured output to receive a DTO, but must still validate the data. Some models can misread digits, decimal separators, or dates. For financial workflows, verify totals, taxes, currency units, and arithmetic with deterministic code or an appropriate review process.

Content inside an image can also contain malicious instructions, such as text telling the model to ignore the system prompt. Treat text in images as untrusted data, keep system instructions managed by the application, and never let the model decide access permissions or actions on its own.

## 10. Common errors when sending multimodal input

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Model rejects media request | Model or endpoint does not support the modality | Verify capability for the exact model/provider and choose an appropriate route |
| Invalid MIME type | File metadata does not match content | Detect MIME from actual content and reject unsupported formats |
| File too large | Exceeds payload or context limit | Resize, compress, split, or extract only the needed portion |
| Model ignores image | Media is not mapped properly or model only supports text | Check `Media`, provider integration, and target model |
| Poor OCR results | Blurry image, low resolution, or small text | Improve image quality, use dedicated OCR, or require confirmation |
| Audio not understood | Confusing transcription with audio understanding | Choose the right API/model and audio format |
| Video exceeds limit | Too many frames or large payload | Sample frames over time, reduce resolution, or use a dedicated video service |
| Unexpected cost spike | Sending large media or too many images | Limit payload, monitor usage, and set budgets |

Do not retry indefinitely on format errors or unsupported model errors. These are errors that require fixing the input data or choosing the right capability, not transient network failures.

## 11. Testing by capability

Do not merely check that a request returns HTTP success. Test each modality and combination that the application actually uses:

- Plain text works with the default chat model.
- Text with images is routed to the appropriate vision model.
- Multiple images preserve their order and questions reference the right image.
- Invalid MIME types, corrupted files, oversized files, and images exceeding limits are rejected before calling the provider.
- Models without modality support are detected and do not receive invalid requests.
- Audio/video data goes through the dedicated pipeline.
- Structured output results are parsed and validated before use.
- Provider errors, timeouts, quotas, and fallbacks are handled in a controlled manner.

Unit tests can mock `ChatModel` and verify that `Prompt` contains the expected messages/media. Integration tests should use real providers/models in an environment with bounded credentials and budget. Evaluate quality with a representative dataset that has labels or domain criteria; do not rely on a single successful example.

## 12. Observability and cost control

For each multimodal request, log non-sensitive metadata:

- Provider, model/deployment, and modality used.
- Media count, MIME type, size, and resolution/duration by data type.
- Pre-send validation outcome.
- Processing duration, status, retries, and token/usage metrics if returned by the provider.
- Correlation ID and media processing pipeline version.

Do not log raw image, audio, or document content by default. These files may contain personal, financial, or proprietary business data. If storage is needed for investigation, enforce purpose limitation, access control, retention period, and appropriate redaction.

## 13. Self-check

1. Why does the ability of `UserMessage` to hold `Media` not mean every model can process images?
2. Which components does `Media` combine when creating an image message?
3. What is the difference between audio transcription and audio understanding?
4. Why might video and PDF require separate pipelines instead of being sent directly like a text message?
5. What checks should be performed before creating `Media` from an uploaded file?
6. When a model does not support a modality, how should an application choose a fallback without violating data policies?
7. Why does structured output extracted from an image still require business validation?

Multimodal input expands how users interact with Spring AI applications, but capability does not reside in a single abstraction. Represent media properly, verify the capabilities of the running model/provider, validate data on the backend, and evaluate results per modality before putting the feature into production.
