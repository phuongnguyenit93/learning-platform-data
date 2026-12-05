# Media, MIME Types, and Resources in Messages

A message sent to a chat model does not have to contain only text. Spring AI lets you attach images, audio, video, or documents to a `UserMessage` via `Media`. Each media item has a MIME type describing its format, and its data is retrieved from a `Resource`, `URI`, or another supported data source.

These three concepts address three distinct questions:

- **`Media`** describes a file or multimodal content attached to a message.
- **MIME type** specifies what format the data is in, such as `image/png` or `application/pdf`.
- **`Resource`** provides a way to access the content from the classpath, filesystem, memory, or another data source.

In Spring AI 2.1.0, `UserMessage` content is represented as an ordered list of `MessagePart` objects, consisting of `TextPart` and `MediaPart`. This allows combining text and multiple media items in the same message.

## 1. Where does Media live in a message?

`Media` belongs to the `org.springframework.ai.content` package. A `Media` object contains a MIME type, raw data, and optional metadata such as `id` or `name`. It is used as the content of a `MediaPart` inside a `UserMessage`.

```mermaid
flowchart TD
    A[Prompt] --> B[UserMessage]
    B --> C[TextPart: question / instruction]
    B --> D[MediaPart]
    D --> E[Media]
    E --> F[MimeType]
    E --> G[Resource / URI / bytes]
    B --> H[Ordered MessagePart]
```

A message can contain only text, only media, or a combination of both. For multimodal tasks, an application typically sends a text question alongside one or more media items for the model to analyze.

For example, a user asks “What trend does this chart show?” and attaches a PNG image. The question resides in `TextPart`, and the image resides in `MediaPart`.

## 2. Creating Media with a MIME type and Resource

The basic constructor of `Media` accepts a `MimeType` and a `Resource`:

```java
import org.springframework.ai.content.Media;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;
import org.springframework.util.MimeTypeUtils;

Resource image = new ClassPathResource("/images/sales-chart.png");

Media media = new Media(
    MimeTypeUtils.IMAGE_PNG,
    image
);
```

`MimeTypeUtils.IMAGE_PNG` represents `image/png`. The MIME type is format metadata sent along with the media so the adapter/provider knows how to interpret the data. It does not itself verify whether the file content is actually PNG.

You can create `Media` using the builder when you need to add a name or ID:

```java
Media media = Media.builder()
    .mimeType(MimeTypeUtils.IMAGE_PNG)
    .data(new ClassPathResource("/images/sales-chart.png"))
    .name("sales-chart")
    .build();
```

`Media.Builder` supports data from `Resource`, `byte[]`, `String`, `URI`, or `URL`. `mimeType` and `data` are required when calling `build()`. If reading the `Resource` content fails, the builder may throw an `IllegalArgumentException`.

The media name is a model-facing label. Use neutral names like `sales-chart` or `attachment-01`; avoid names that look like instructions. Media names can influence how the model interprets the data and should be controlled as part of the prompt.

## 3. What is a MIME type and how should you choose one?

A MIME type (media type) describes a data type in `type/subtype` form, sometimes with parameters. Spring AI uses `org.springframework.util.MimeType` from Spring Framework.

Some common MIME types:

| Content | Example MIME type |
|---|---|
| PNG | `image/png` |
| JPEG | `image/jpeg` |
| GIF | `image/gif` |
| WebP | `image/webp` |
| PDF | `application/pdf` |
| MP3 | `audio/mp3` or the value required by the provider |
| WAV | `audio/wav` |
| MP4 | `video/mp4` |

You can use predefined constants in `MimeTypeUtils` or parse a MIME type string:

```java
import org.springframework.util.MimeType;
import org.springframework.util.MimeTypeUtils;

MimeType pdfType = MimeTypeUtils.parseMimeType("application/pdf");
MimeType audioType = MimeTypeUtils.parseMimeType("audio/mp3");
```

Choose the MIME type based on the actual content and the provider's contract. Do not rely solely on the filename extension. For instance, renaming `report.txt` to `report.pdf` does not turn text data into a PDF.

### 3.1. A MIME type does not guarantee model support

A MIME type only describes the format; acceptance also depends on the chat model, provider, endpoint, and configuration. One provider may accept PNG but not GIF; a model may understand images but not support audio or video.

Before sending media, check:

- Whether the model and endpoint support that modality.
- Whether the MIME type format is in the provider's accepted list.
- Whether there are limits on size, duration, resolution, or media count.
- Whether the provider accepts raw data, URLs, or both.
- Whether the model requires a specific format, such as WAV audio instead of MP3.

For example, Spring AI's OpenAI Chat documentation lists `audio/mp3` and `audio/wav` as supported audio input types for that integration; this limit should not be assumed to apply to other providers or endpoints.

## 4. What is Resource?

`Resource` is Spring's abstraction for accessing content without coupling application code to a specific source type. Instead of manually opening files or reading streams in each provider adapter, the application passes a `Resource` to `Media`.

Commonly used implementations:

| Resource | Data source | When to use |
|---|---|---|
| `ClassPathResource` | File packaged on the classpath | Sample images, documents bundled with the application |
| `FileSystemResource` | File on the filesystem | Files in an upload directory or controlled storage area |
| `ByteArrayResource` | Byte array in memory | Already-read upload data or content generated in the application |
| `InputStreamResource` | An input stream | Single-read data stream, requiring careful lifecycle management |

Classpath example:

```java
Resource image = new ClassPathResource("/images/product.png");
Media media = new Media(MimeTypeUtils.IMAGE_PNG, image);
```

Filesystem example:

```java
import org.springframework.core.io.FileSystemResource;

Resource image = new FileSystemResource(
    "/srv/app/uploads/product-123.png");
Media media = new Media(MimeTypeUtils.IMAGE_PNG, image);
```

Byte array example:

```java
import org.springframework.core.io.ByteArrayResource;

byte[] imageBytes = loadValidatedImageBytes();
Resource image = new ByteArrayResource(imageBytes);
Media media = new Media(MimeTypeUtils.IMAGE_PNG, image);
```

The method name `loadValidatedImageBytes()` in the example represents the application's step for reading and validating the data.

### 4.1. Choosing a re-readable Resource

Some `Resource` implementations can open a stream multiple times, such as `ClassPathResource`, `FileSystemResource`, and `ByteArrayResource`. `InputStreamResource` typically represents a one-time stream; if a provider adapter needs to re-read the content or a request is retried, the stream may already be consumed.

For content that may be sent multiple times, prefer a re-readable Resource or store the validated byte array. Consider memory usage when loading large files into a `ByteArrayResource`.

Not every `Resource` has a reliable `contentLength()`. If you need to enforce size limits, check them when receiving the file or use storage metadata rather than assuming every Resource has a known length.

## 5. Using a URI instead of a Resource

`Media` also has a constructor that accepts a `MimeType` and a `URI`. This can be suitable when the provider supports referencing media by URL:

```java
import java.net.URI;
import org.springframework.ai.content.Media;
import org.springframework.util.MimeTypeUtils;

Media media = new Media(
    MimeTypeUtils.IMAGE_PNG,
    URI.create("https://cdn.example.com/images/chart.png")
);
```

A URI references a resource rather than file content already read into memory by the application. URI usability depends on the provider: some adapters pass the URL to the AI service, while other adapters or endpoints require raw data.

If using a URL, ensure the provider can access the resource. Internal URLs like `localhost`, filesystem paths on the application host, or URLs only reachable within a private network usually cannot be downloaded by a cloud service.

Do not pass user-supplied URLs directly into requests without validation. If the application fetches content from a URL itself, mitigate SSRF by restricting to the `https` scheme, allowlisting hosts where appropriate, blocking loopback/private/link-local addresses, and controlling redirects, timeouts, and download size.

## 6. Attaching media to a UserMessage

In chat, input media is usually attached to a `UserMessage`. A simple approach is using the builder with `.text(...)` and `.media(...)`:

```java
import org.springframework.ai.chat.messages.UserMessage;

UserMessage userMessage = UserMessage.builder()
    .text("Describe the chart and highlight the main trend.")
    .media(new Media(
        MimeTypeUtils.IMAGE_PNG,
        new ClassPathResource("/images/sales-chart.png")
    ))
    .build();
```

This creates a message containing a text part and media. With the convenience `.text(...).media(...)` builder calls, the text is placed before the media.

You can create a `Prompt` and call `ChatModel`:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

ChatResponse response = chatModel.call(new Prompt(userMessage));
String answer = response.getResult().getOutput().getText();
```

The model must support the corresponding modality. If the model only accepts text, successfully constructing `Media` in Java will not make the model understand image or audio content.

## 7. Controlling the order of TextPart and MediaPart

Starting in Spring AI 2.1.0, `UserMessage` stores its content as an ordered list of `MessagePart` instances. When you need to interleave text and media, add each part in the exact desired order:

```java
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.part.MediaPart;
import org.springframework.ai.chat.messages.part.TextPart;

UserMessage userMessage = UserMessage.builder()
    .part(TextPart.of("Here is the Q1 revenue chart: "))
    .part(MediaPart.of(new Media(
        MimeTypeUtils.IMAGE_PNG,
        new ClassPathResource("/images/q1.png")
    )))
    .part(TextPart.of(" And here is the Q2 chart: "))
    .part(MediaPart.of(new Media(
        MimeTypeUtils.IMAGE_PNG,
        new ClassPathResource("/images/q2.png")
    )))
    .part(TextPart.of("Please compare the two periods."))
    .build();
```

Part order is the order in which content is sent to the model. This matters when the text refers to a specific image or document.

You can pass the built message into `ChatClient` using `.messages(userMessage)`:

```java
String answer = chatClient.prompt()
    .messages(userMessage)
    .call()
    .content();
```

`ChatClient` does not have `part(...)` on the user spec. When you need to interleave multiple text/media sections, build a `UserMessage` with `MediaPart` and `TextPart`, then pass it via `.messages(...)`.

## 8. Using media through the ChatClient fluent API

When you only need text before media, `ChatClient` provides a concise API:

```java
String answer = chatClient.prompt()
    .user(user -> user
        .text("Describe the product in the image and read the label if visible.")
        .media(
            MimeTypeUtils.IMAGE_PNG,
            new ClassPathResource("/images/product.png")
        ))
    .call()
    .content();
```

This works well for a single user message containing text and one media item. If you need multiple media items or want to place media between text segments, build a `UserMessage` with ordered parts as shown in the previous section.

## 9. Attaching multiple media items to the same message

A message can contain multiple images or different media types if supported by the provider and model. Example comparing two images:

```java
UserMessage comparison = UserMessage.builder()
    .part(TextPart.of("Compare the products in the following two images:"))
    .part(MediaPart.of(new Media(
        MimeTypeUtils.IMAGE_PNG,
        new ClassPathResource("/images/product-a.png")
    )))
    .part(MediaPart.of(new Media(
        MimeTypeUtils.IMAGE_PNG,
        new ClassPathResource("/images/product-b.png")
    )))
    .build();

String answer = chatClient.prompt()
    .messages(comparison)
    .call()
    .content();
```

If mixing multiple modalities, write the prompt to specify each media item's role and its relative order. Do not assume the provider supports every combination, such as image plus video plus audio in a single request.

## 10. Using Media for PDF and audio

Representing `Media` is not limited to images. You can create media for documents or audio using the appropriate MIME type, provided the chat model and provider accept that format.

Illustrative PDF example:

```java
import org.springframework.util.MimeTypeUtils;

Resource pdf = new ClassPathResource("/documents/policy.pdf");
Media pdfMedia = new Media(
    MimeTypeUtils.parseMimeType("application/pdf"),
    pdf
);

UserMessage message = UserMessage.builder()
    .text("Summarize the key terms in the document.")
    .media(pdfMedia)
    .build();
```

Illustrative audio example:

```java
Resource audio = new ClassPathResource("/audio/meeting.mp3");
Media audioMedia = new Media(
    MimeTypeUtils.parseMimeType("audio/mp3"),
    audio
);

UserMessage message = UserMessage.builder()
    .text("Summarize the meeting content in this audio recording.")
    .media(audioMedia)
    .build();
```

This is how messages are constructed at the Spring AI layer. Whether the request actually runs still depends on the endpoint/model supporting PDF or audio input. Some audio tasks may require a dedicated API such as speech-to-text rather than a multimodal chat model.

## 11. Inspecting media in a message

`UserMessage` provides `getParts()` to read all content in order and `getMedia()` to retrieve media parts. `getText()` is a convenience view of the text portion.

```java
var parts = userMessage.getParts();
var mediaItems = userMessage.getMedia();

for (Media mediaItem : mediaItems) {
    var mimeType = mediaItem.getMimeType();
    String name = mediaItem.getName();

    log.debug("Message media: type={}, name={}", mimeType, name);
}
```

`getMedia()` returns a view list of the media parts in order; do not modify the returned list to add media. Add parts through `UserMessage.Builder`.

If you need to inspect the content, `Media` provides `getData()` and `getDataAsByteArray()`. Avoid logging byte arrays or media content because they may contain personal data, secrets, or internal documents.

## 12. Safely handling uploaded files before creating Media

MIME types sent by browsers or clients are untrusted. Filenames and extensions can also be spoofed. Before creating `Media`, the application should:

1. Limit file size and the number of files in a single request.
2. Validate the MIME type against a business and provider allowlist.
3. Check content signatures (magic bytes) or use an appropriate format detection library.
4. Scan for malware when required by the data pipeline.
5. Reject corrupted files, unsupported encodings, or content exceeding limits.
6. Use neutral media names; do not pass raw user-controlled filenames as instructions to the model.
7. Verify access permissions to the file before including it in the prompt.

For example, an invoice image may contain names, addresses, and account numbers. Send only the data the current user is authorized to process, and retain content only according to the application's retention policy.

### 12.1. Controlling URLs and URIs

If accepting URLs from users, do not fetch arbitrary addresses. An attacker may supply a metadata service address, localhost, or an internal server. Use a host allowlist when possible, block private and link-local addresses, limit redirects, and disallow unnecessary schemes.

When using `Media.Builder.data(URL)`, Spring AI preserves the URL protocol so downstream layers can perform security checks, such as blocking non-HTTP/HTTPS schemes or internal addresses. The application must still enforce URL policies before creating the media.

## 13. Size limits and performance

Media can make requests significantly larger than text prompts. High-resolution images, long audio files, or multi-page PDFs can increase processing time, token usage, and cost.

Ways to reduce load:

- Resize images to a resolution appropriate for the task.
- Compress images when it does not degrade details needed for recognition.
- Segment audio into meaningful chunks or run speech-to-text first.
- Select only relevant PDF pages instead of sending the entire document.
- Limit the media count and total request payload size.
- Store files in object storage and use short-lived URIs if the provider supports URLs.
- Monitor latency, upload errors, token usage, and payload sizes.

Avoid reading every large file into `byte[]` if it can be handled with a Resource or controlled URL. Conversely, for small files that need to be sent repeatedly, `ByteArrayResource` can be simple and easy to re-read.

## 14. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Provider reports unsupported media type | MIME type or modality is not supported by the endpoint | Check the MIME type against the model support matrix |
| Model does not recognize image | Selected a text-only model | Choose a compatible vision/multimodal model |
| File read failure | Resource does not exist or stream was already consumed | Check the Resource and use a re-readable source |
| Content misinterpreted as wrong format | MIME type does not match actual content | Check file magic bytes and MIME type before creating Media |
| Media URL unreachable | Provider cannot access the URL or URL expired | Use a public URL with an appropriate TTL or send Resource bytes |
| Request too large or times out | Large file, long audio, or too many media items | Resize, compress, split, and limit payload size |
| Text references the wrong image | Parts were added in the wrong order | Use `TextPart` and `MediaPart` in the exact intended order |
| Media content exposed in logs | Logging full messages or byte arrays | Log only necessary metadata and redact sensitive data |

## 15. Testing messages containing media

You can test message structure without calling a real model. What to verify:

- `UserMessage` contains the expected number of parts.
- Text and media appear in the expected order.
- Each media item's MIME type is accurate.
- The Resource is readable and non-empty.
- Missing or empty Resources are handled explicitly.
- Files with invalid MIME types or oversized payloads are rejected before calling the model.

Example testing media created from a byte array:

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import org.springframework.ai.content.Media;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.util.MimeTypeUtils;

class MediaMessageTest {

    @Test
    void createsPngMediaWithExpectedTypeAndBytes() {
        byte[] bytes = new byte[] { 1, 2, 3, 4 };
        Media media = new Media(
            MimeTypeUtils.IMAGE_PNG,
            new ByteArrayResource(bytes)
        );

        assertEquals(MimeTypeUtils.IMAGE_PNG, media.getMimeType());
        assertArrayEquals(bytes, media.getDataAsByteArray());
    }
}
```

The byte array in this test is only dummy data to verify mapping; it is not a real PNG file. Integration tests against a provider require a valid file and a model that supports that modality.

## 16. Knowledge self-check

1. Which three distinct responsibilities do `Media`, MIME type, and `Resource` address?
2. Why is a `.png` file extension insufficient to confirm that data is PNG?
3. When should you use `ClassPathResource`, `FileSystemResource`, and `ByteArrayResource`?
4. What is the difference between passing a `Resource` and passing a `URI`?
5. Why can the order of `TextPart` and `MediaPart` affect how the model understands a prompt?
6. When should you use `.messages(userMessage)` instead of ChatClient's `.user(...)`?
7. Why should `InputStreamResource` not be used indiscriminately in flows with retries?
8. What security checks are needed before creating `Media` from an uploaded file or URL?

## Conclusion

`Media` attaches multimodal data to a message; the MIME type describes the format; and `Resource` or `URI` defines how the application supplies the content. Use `UserMessage` to combine text and media, use `TextPart`/`MediaPart` when you need to control ordering, and pass the message into `Prompt` or `ChatClient`. The MIME type must match the actual data, the Resource must be readable, and the provider/model must support the corresponding modality. Before sending, enforce size limits, validate content, control URLs, and protect sensitive data.

## References

- [Spring AI 2.1.0 – Multimodality API](https://docs.spring.io/spring-ai/reference/api/multimodality.html)
- [Spring AI 2.1.0 – Media API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/content/Media.html)
- [Spring AI 2.1.0 – Media.Builder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/content/Media.Builder.html)
- [Spring AI 2.1.0 – UserMessage API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/UserMessage.html)
- [Spring AI 2.1.0 – OpenAI Chat multimodal support](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring Framework – Resource abstraction](https://docs.spring.io/spring-framework/reference/core/resources.html)
