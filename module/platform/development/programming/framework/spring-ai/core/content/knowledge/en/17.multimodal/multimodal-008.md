# Reading Results Containing Text or Media Data

## Learning objectives

After this lesson, you will be able to:

- Distinguish text content, metadata, and media data in model responses.
- Read text content from `ChatResponse`, `Generation`, and `AssistantMessage`.
- Recognize when a provider returns media references, binary data, or custom multimodal structures.
- Handle image or audio outputs through the appropriate Spring AI API when supported by the provider.
- Verify MIME type, size, data source, and usage rights before storing or displaying media.
- Design mixed-response handling and test missing, error, or malformed cases.

## 1. What can a multimodal result contain?

A single model call can produce text content, media data, or metadata describing the generation process. How it is represented depends on the model type, endpoint, and provider adapter.

Common result forms:

| Form | Example | How the application handles it |
| --- | --- | --- |
| Text | An answer, image description, or audio summary. | Read text, validate content, then display or pass to the next business step. |
| Media reference | An image URL or URI returned by the provider. | Check origin, expiration, access permissions, and download policy. |
| Binary data | Bytes or Base64 string of an image/audio. | Decode with size limits, verify format, and store securely. |
| Typed content parts | A response containing text and one or more content parts. | Iterate parts by type, preserving order and metadata if supported by the API. |
| Metadata | Model ID, finish reason, token usage, or provider info. | Monitor, diagnose, and manage operations; do not display as answer text. |

Not every `ChatModel` can return all of the forms above. Some chat APIs return only text and metadata; image generation, audio generation, or speech-to-text tasks may use separate abstractions such as `ImageModel`, `AudioModel`, or a dedicated provider API.

Therefore, before reading a response, know which model type and endpoint the application is calling. Do not assume that a model accepting image input can also generate image output.

## 2. ChatResponse structure

In a standard Spring AI chat flow, `ChatModel` returns a `ChatResponse`. The response contains generations produced by the model along with response-level metadata. Each generation's output is an `AssistantMessage`.

Typical access path:

```text
ChatResponse
    └── Generation
          └── AssistantMessage
                ├── text/content
                └── message metadata (if present)
```

Example reading text content:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

ChatResponse response = chatModel.call(prompt);
Generation generation = response.getResult();
AssistantMessage output = generation.getOutput();
String text = output.getText();
```

`getResult()` is typically used when the application wants the primary generation. If you need to handle multiple choices returned by a provider, inspect the list of results/generations and the model's semantics. Do not assume every provider returns multiple generations or supports the same selection behavior.

`ChatResponse` also carries observability metadata such as model info or token usage when provided by the adapter. Metadata is not the text requested by the user. Read it via the API of your Spring AI version and check for fields that may be absent.

## 3. Reading text safely

In a text-only chat flow, you can use `ChatClient` to retrieve content directly:

```java
String answer = chatClient.prompt()
        .user("Summarize the following content into three main points: " + documentText)
        .call()
        .content();
```

If you need both text and metadata, retrieve the response instead of calling only `.content()`:

```java
ChatResponse response = chatClient.prompt()
        .user("Briefly explain this content.")
        .call()
        .chatResponse();

String answer = response.getResult().getOutput().getText();
```

The exact API to retrieve `ChatResponse` may vary by Spring AI version. Check the method chain in the Javadoc of your project's dependency. In all cases, verify that response, generation, and text exist before using them.

Example checking for null and blank strings:

```java
if (response == null || response.getResult() == null
        || response.getResult().getOutput() == null) {
    throw new IllegalStateException("Model did not return a valid generation");
}

String text = response.getResult().getOutput().getText();
if (text == null || text.isBlank()) {
    throw new IllegalStateException("Model returned no text content");
}
```

Output may contain Markdown or model-generated markup. If the UI renders HTML, encode or sanitize it appropriately for the context; never inject untrusted HTML directly into a page.

## 4. Distinguishing text from metadata

A response can contain operational information alongside the main content:

- The actual model or deployment that processed the request.
- Finish reason or generation termination status.
- Input and output token usage if returned by the provider.
- Request identifiers from the provider.
- Custom metadata mapped by the adapter.

These fields can differ across providers and versions. Some fields will be absent if the endpoint does not return them or the adapter does not map them.

Do not append metadata to the user's answer. Instead, emit needed fields as structured logs or metrics. Avoid logging API keys, authorization headers, raw prompts, or media bytes.

## 5. Results containing media references or binary data

For generated images or audio, a provider may return one of the following:

- A URL to a resource hosted by the service.
- A Base64 string containing binary data.
- A typed object or content part defined by the adapter/provider.
- An identifier for the application to fetch the resource via another API.

There is no universal rule that all media sits inside `AssistantMessage.getText()` or that every `ChatResponse` shares the same media list. Inspect the specific response type returned by your provider integration. If the chat API does not represent output media in the shared abstraction, use that modality's dedicated API or a supporting adapter.

When receiving a URL, do not assume it is public, long-lived, or reachable from the user's browser. A URL may expire, require credentials, or be valid only within the provider's network.

When receiving Base64, do not decode it before checking size limits. Large payloads can consume excessive memory and cause denial of service.

## 6. Reading image generation results via ImageModel

In Spring AI, image generation tasks typically use `ImageModel` and `ImagePrompt`/`ImageResponse` types, rather than assuming `ChatModel` returns image bytes in chat content.

Minimal example:

```java
import org.springframework.ai.image.Image;
import org.springframework.ai.image.ImageModel;
import org.springframework.ai.image.ImagePrompt;
import org.springframework.ai.image.ImageResponse;

public Image generate(String description) {
    ImageResponse response = imageModel.call(
            new ImagePrompt(description));

    if (response == null || response.getResult() == null
            || response.getResult().getOutput() == null) {
        throw new IllegalStateException("Image provider returned no image");
    }

    return response.getResult().getOutput();
}
```

`Image` may provide a URL or Base64 data depending on the provider and configuration. Example checking the two common formats:

```java
Image image = generate("A mountain landscape in the morning");

String imageUrl = image.getUrl();
String imageBase64 = image.getB64Json();

if (imageUrl == null && imageBase64 == null) {
    throw new IllegalStateException("Image response contains neither URL nor Base64");
}
```

Image generation APIs and method names may vary across Spring AI/provider versions. Verify the actual model output. Some providers return only a URL, while others return Base64 or a different reference type.

Do not pass internal URLs or large Base64 payloads directly to every client. Store media in application-managed object storage, then issue time-limited URLs with appropriate access controls.

## 7. Handling audio and other modalities

Audio can appear in multiple forms: text transcripts, audio bytes, reference URLs, or responses with metadata about codec, sample rate, and duration. Audio generation, speech recognition, and audio input processing may be distinct tasks with separate abstractions.

When receiving audio results, the application needs to know:

- Container format and codec, such as WAV, MP3, or a provider-specific format.
- Sample rate, channel count, and duration if available.
- Whether the data is bytes, Base64, or a URL.
- Limits on size, duration, and access permissions.
- Whether the content is a transcript or generated audio.

Do not treat a transcript as raw audio data. A transcript can lose vocal tone, background sounds, or unrecognized details. If the business workflow needs recordings preserved, store audio and transcripts under their own data policies.

Video or newer modalities may use lists of frames, timestamps, or resource references. Process them only when the provider and adapter publish an explicit schema; do not infer structure from a plain text field.

## 8. Handling mixed responses containing text and media

A multimodal task may require both an explanation and a media asset. For example, an application generates a product image and also returns a description for the UI.

At the application layer, normalize results into a clearly typed DTO:

```java
public record GeneratedAssetResponse(
        String description,
        String mediaType,
        String mediaUrl,
        String modelId) {
}
```

The service can combine text from a chat response with media from an image generation API, then return this DTO to the controller. The DTO is an application-owned contract; it does not mean the provider must return a single JSON object with that exact structure.

If a provider returns multiple content parts in one response, iterate each part by type and preserve order if ordering matters. Do not coerce all parts into strings with `toString()`: that can lose MIME types, bytes, timestamps, or metadata.

If the adapter does not expose a shared API to read a particular part type, place the decoding logic inside an adapter/provider-specific service. The business layer should receive a stable DTO type so it does not couple directly to individual provider schemas.

## 9. Validating MIME type, size, and content

A MIME type supplied by a provider or external source is only declared metadata. Do not trust it blindly. Before storing or distributing media, check:

1. Is the MIME type on the application's allowlist?
2. Is the byte size within limits?
3. Does the actual format match the declared data type?
4. Can the file be decoded by an appropriate library?
5. Does the content violate safety policies, usage rights, or copyright?
6. Is there superfluous metadata or payload that needs to be stripped?

For images, verify the signature/decoder and enforce limits on width, height, and pixel count. For audio, verify codec, duration, and size. Never rely solely on the file extension.

When storing media, generate application-managed filenames instead of directly using filenames supplied by a model or user. Never allow the payload to dictate filesystem write paths.

## 10. Safety when fetching media from URLs

If a provider returns a URL and the application needs to download the content, treat that URL as untrusted input. Never fetch arbitrary URLs without validation, as doing so can lead to SSRF or internal network access.

Recommended safeguards:

- Allow only required schemes such as HTTPS.
- Use a provider host allowlist when the deployment model permits.
- Block loopback, link-local, private network, and cloud metadata addresses.
- Validate DNS and destination IP after redirects; limit or disable redirects.
- Configure connect/read timeouts, byte limits, and download attempt limits.
- Never forward internal cookies or credentials to unverified hosts.
- Verify MIME type and content after downloading.

If the URL is an expiring signed URL, avoid logging it or sharing it publicly. When clients need access, prefer proxying through a controlled service or issuing an application-managed storage URL.

## 11. Handling Base64 data

Base64 is a character encoding of bytes. It is neither security encryption nor proof that the content is safe.

A safe processing flow:

1. Verify the Base64 string is present and its length is within limits.
2. Decode with a standard decoder, handling invalid-character errors.
3. Verify the decoded byte count.
4. Detect the actual format via signature or decoder.
5. Store the file using an application-controlled name and location.
6. Attach metadata about origin, model, and creation time if traceability is needed.

Do not write full Base64 strings into logs, database text fields, or analytics events when you only need to store media. Store bytes in object storage or an appropriate file store and keep metadata/URI in the database.

## 12. Common errors when reading media responses

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Empty text despite successful request | Model returned only media or adapter did not map content to text. | Check the response type and modality API being called. |
| No URL present | Provider returned Base64 or another reference type. | Inspect output fields supported by the provider. |
| Base64 fails to decode | Truncated response, wrong encoding, or field is not raw Base64. | Check schema, finish reason, and response limits. |
| URL expired or returns 403 | Expiring URL or requires authentication. | Fetch within validity window with valid credentials or regenerate the asset. |
| MIME type mismatch | Provider mislabeled it, gateway altered it, or payload is malformed. | Check signature/decoder and reject if unsafe. |
| Image/audio too large | Size exceeds application or memory limits. | Enforce byte, dimension, duration, and concurrency limits. |
| Missing metadata | Provider omitted it or adapter did not map it. | Treat optional fields as unknown; do not fabricate values. |
| Text present but media missing | Model does not support output modality or endpoint returns text only. | Verify capabilities and select the right API/model. |

Distinguish provider errors from application-side decoding errors. A provider can return a successful response while the application still fails when fetching the URL, decoding Base64, or verifying the MIME type.

## 13. Testing text and media responses

Maintain dedicated tests for each output type:

| Test category | Cases to verify |
| --- | --- |
| Chat text | Response with generation, empty text, multiple generations, and missing metadata. |
| Image response | URL present, Base64 present, both missing, invalid MIME type, and oversized payload. |
| Audio response | Supported codec, empty bytes, duration exceeding limits, and missing transcript. |
| Mixed response | Part ordering, coexisting text/media, unsupported parts, and custom metadata. |
| URL retrieval | Disallowed host, redirect, timeout, oversized response, and MIME mismatch. |
| Base64 | Valid string, malformed string, truncated data, and exceeding byte limits. |

Unit tests should use response fixtures or mock adapters so they do not call real providers. Integration tests verify actual schemas against test endpoints. With real models/providers, run only necessary tests, manage credentials securely, and avoid storing user media without permission.

## 14. Tracking and managing media lifecycle

For each media asset, store essential metadata such as:

- Application-generated ID.
- Provider, model, and request/correlation ID.
- Verified MIME type.
- Byte size, image dimensions, or audio duration.
- Creation timestamp, retention deadline, and access permissions.
- URI in application-managed storage.

Do not store expiring signed URLs as permanent identifiers. If a provider supplies only temporary URLs, download and store the asset under permitted policy or re-generate on demand.

Configure retention and deletion policies suited to the media type. Images, voice, and video can contain personal or sensitive data; access controls, encryption at rest, and audit logging must align with system policies.

## 15. Takeaways

Multimodal results can include text, metadata, URLs, Base64, or typed content parts. For standard chat, read text via `ChatResponse` → `Generation` → `AssistantMessage`. For image or audio generation, use the corresponding abstraction/API when supported by the provider and read its specific response type.

Do not assume every `ChatResponse` carries media bytes or every model supports the same modalities. Verify the schema per provider, validate MIME types and sizes, fetch URLs with SSRF controls, decode Base64 within bounds, and normalize responses into application-owned DTOs. Valid structure does not imply safe content or usage rights.

## Self-check questions

1. How are `ChatResponse`, `Generation`, and `AssistantMessage` related?
2. Why can't you assume all output media resides in `AssistantMessage.getText()`?
3. When should you use `ImageModel` instead of `ChatModel`?
4. What checks are needed before fetching media from a provider-returned URL?
5. Why is Base64 not a security encryption mechanism?
6. Why should you separate application DTOs from provider-specific response schemas?
