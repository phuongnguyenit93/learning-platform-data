# Combining a Text Question with One or More Images

In many applications, a user's question only makes sense when viewed alongside attached images. For example, a user sends a product photo and asks for the part name, sends two before/after images to compare, or sends a product label photo to extract information. With vision-capable models, Spring AI lets you send text and images in the same user message so the model can analyze them together.

Spring AI represents an attached image using `Media`. Each media item has a MIME type and image data, typically provided as a `Resource` or URI depending on the integration. The text portion lives in `UserMessage`; the model receives both the question and the images in the order represented by the message.

This lesson focuses on input images combined with text questions. It covers message structure, sending one or multiple images via `ChatModel` or `ChatClient`, handling uploaded files, provider limits, security, and testing.

After this lesson, you will be able to:

- Explain how Spring AI represents text and images in `UserMessage`.
- Send a single image alongside a question via `ChatModel`.
- Use `ChatClient` to send one or more images.
- Choose the appropriate MIME type and `Resource` for an image.
- Maintain ordering and distinguish multiple images in the same request.
- Check vision capability, format support, and limits of the model/provider.
- Handle image uploads safely and test multimodal results.

## 1. What is multimodal input?

Multimodal input combines multiple data forms in the same request. In this lesson, the two main forms are:

- **Text:** the question or instruction entered by the user.
- **Image:** one or more attached images for the model to inspect.

Example request:

~~~text
Text: "Read the product name and model number on the label in the image."
Image: product-label.jpg
~~~

The model needs to understand both the instruction and the image content. Sending only an image without a question may cause the model to give a generic description instead of performing the desired task. Sending only a question without an image leaves the model without visual data to answer.

A typical processing flow:

~~~mermaid
flowchart TD
    A["User enters question"] --> C["Application creates UserMessage"]
    B["User selects one or more images"] --> C
    C --> D["Attach Media and MIME type"]
    D --> E["Create Prompt"]
    E --> F["ChatModel / ChatClient"]
    F --> G["Vision-capable provider and model"]
    G --> H["ChatResponse"]
    H --> I["Application validates and displays answer"]
~~~

Images are sent as part of a user message. This is input for the model to analyze; this lesson does not cover generating new images. Output image generation typically uses a separate API or specialized model.

## 2. Spring AI components used for images

Spring AI provides the following abstractions:

| Component | Role |
|---|---|
| `UserMessage` | Message containing the user's question and input content. |
| `Media` | Represents an attached media file or source. |
| `MimeType` | Describes the data type, such as `image/png` or `image/jpeg`. |
| `Resource` | Supplies image data from the classpath, filesystem, byte array, or Spring-supported sources. |
| `URI` | References an image by URI address if supported by the provider/integration. |
| `Prompt` | Packages the message list to send to ChatModel. |

A `UserMessage` can contain text and one or more `Media` items. Media should be attached to user input; do not assume every message role or every model accepts images the same way. Check the API of the Spring AI version you are using.

The MIME type must accurately describe the actual data format. For example:

| Format | MIME type | Common Spring constant |
|---|---|---|
| PNG | `image/png` | `MimeTypeUtils.IMAGE_PNG` |
| JPEG | `image/jpeg` | `MimeTypeUtils.IMAGE_JPEG` |
| GIF | `image/gif` | Create the corresponding MIME type if needed |
| WebP | `image/webp` | Create the corresponding MIME type if needed |

Not every provider or model supports every format. The table above lists common MIME types, not a guarantee that every Spring AI integration accepts all of them.

## 3. Sending a single image with a question using ChatModel

Example using an image located at `src/main/resources/images/product.png`:

~~~java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.content.Media;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.core.io.ClassPathResource;
import org.springframework.util.MimeTypeUtils;

public class ProductImageService {

    private final ChatModel chatModel;

    public ProductImageService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String describeProduct() {
        var image = new ClassPathResource("/images/product.png");

        var userMessage = new UserMessage(
            "Describe the product in the image. If the label is unreadable, state so clearly.",
            new Media(MimeTypeUtils.IMAGE_PNG, image)
        );

        ChatResponse response = chatModel.call(new Prompt(userMessage));
        return response.getResult().getOutput().getText();
    }
}
~~~

In this example:

1. `ClassPathResource` reads the image packaged with the application.
2. `Media` pairs the PNG MIME type with the image data.
3. `UserMessage` holds the text question and the media.
4. `Prompt` packages the message to call `ChatModel`.
5. `ChatResponse` contains the result returned by the model.

This snippet illustrates common Spring AI APIs. Specific imports or constructors may vary across versions; use the exact packages and signatures for your project's dependencies.

You should validate the response and generation before reading output in a production application:

~~~java
ChatResponse response = chatModel.call(new Prompt(userMessage));

if (response == null || response.getResult() == null
        || response.getResult().getOutput() == null) {
    throw new IllegalStateException("Model returned no content");
}

String answer = response.getResult().getOutput().getText();
~~~

## 4. Sending images with ChatClient

`ChatClient` provides a fluent API to combine text and media in the user specification:

~~~java
String answer = chatClient.prompt()
    .user(user -> user
        .text("Describe the main objects in the image and their relative positions.")
        .media(MimeTypeUtils.IMAGE_PNG,
            new ClassPathResource("/images/room.png")))
    .call()
    .content();
~~~

`ChatClient` builds a request from the text content and media. The `content()` method extracts the text part of the reply, suitable when the application only needs a text result. If you need token usage, finish reason, or other metadata, use `chatResponse()` rather than only calling `content()`.

You can construct `ChatClient` from a Spring Boot-configured bean:

~~~java
@Service
public class ImageQuestionService {

    private final ChatClient chatClient;

    public ImageQuestionService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String ask(String question, Resource image, MimeType mimeType) {
        return chatClient.prompt()
            .user(user -> user
                .text(question)
                .media(mimeType, image))
            .call()
            .content();
    }
}
~~~

This example illustrates decoupling the service from the image source. The application must validate both `Resource` and MIME type before calling the model; do not accept an arbitrary MIME type from the client and trust it directly.

## 5. Combining a question with multiple images

A user message can contain multiple media items. For example, an application needs to compare the front and back of the same product:

~~~java
var frontImage = new ClassPathResource("/images/product-front.jpg");
var backImage = new ClassPathResource("/images/product-back.jpg");

List<Media> images = List.of(
    new Media(MimeTypeUtils.IMAGE_JPEG, frontImage),
    new Media(MimeTypeUtils.IMAGE_JPEG, backImage)
);

UserMessage userMessage = UserMessage.builder()
    .text("""
        The two attached images are the front and back of the same product, in order.
        Compare the visible information, identify differences, and note any parts
        that are unreadable. Do not guess occluded content.
        """)
    .media(images)
    .build();

ChatResponse response = chatModel.call(new Prompt(userMessage));
~~~

When multiple images are present, the question should clearly describe the role and order of each image. For example:

- Image 1: front of the product.
- Image 2: specification label.
- Image 3: detail of the damaged area.

Write the descriptions in the exact order the media items are added to the message. Do not simply write “compare the images” if the model needs to know which image is before, which is after, or which contains the detail to read.

### 5.1. Using multiple images with ChatClient

You can create a `UserMessage` first and pass it into `ChatClient`:

~~~java
UserMessage userMessage = UserMessage.builder()
    .text("Compare the two images and state the observable differences.")
    .media(List.of(
        new Media(
            MimeTypeUtils.IMAGE_JPEG,
            new ClassPathResource("/images/before.jpg")
        ),
        new Media(
            MimeTypeUtils.IMAGE_JPEG,
            new ClassPathResource("/images/after.jpg")
        )
    ))
    .build();

String answer = chatClient.prompt()
    .messages(userMessage)
    .call()
    .content();
~~~

This approach is useful when the image list is generated dynamically or when the same `UserMessage` is reused across multiple processing steps. Validate image count, sizes, and access permissions before building the message.

## 6. Ordering of text and images in a message

Content order can affect how the model associates the question with the images. When building a message with `text(...)` and `media(...)`, Spring AI represents text first followed by the added media items. When multiple images are needed, keep a stable order and describe that order in the text portion.

For example:

~~~text
Text: "Image 1 is the invoice. Image 2 is the delivery note.
       Cross-check the order number and delivery date."
Media 1: invoice.png
Media 2: delivery-note.png
~~~

Some newer Spring AI versions provide message parts to interleave text and media in exact order, such as `TextPart` and `MediaPart`. This API is useful when a prompt needs a structure like text → image → text. Use it only if your project's dependency version supports it; otherwise, place the text at the start of the message and describe each image clearly in attachment order.

Do not assume every provider handles ordering, counts, or media encoding the same way. Some APIs convert images to base64; some integrations may reference URIs or convert resources into a custom payload.

## 7. Using images uploaded by users

In real-world applications, images often come from uploads rather than the classpath. The example below illustrates converting an uploaded file into a `Resource` to build `Media`:

~~~java
public String analyzeUpload(MultipartFile file) throws IOException {
    if (file == null || file.isEmpty()) {
        throw new IllegalArgumentException("No image uploaded");
    }

    byte[] bytes = file.getBytes();
    Resource imageResource = new ByteArrayResource(bytes) {
        @Override
        public String getFilename() {
            return "uploaded-image";
        }
    };

    // mimeType must be determined and validated on the server;
    // do not directly trust the Content-Type sent by the client.
    MimeType mimeType = detectAndValidateImageMimeType(bytes);

    UserMessage message = UserMessage.builder()
        .text("Describe the observable content in the image.")
        .media(new Media(mimeType, imageResource))
        .build();

    ChatResponse response = chatModel.call(new Prompt(message));
    return response.getResult().getOutput().getText();
}
~~~

`detectAndValidateImageMimeType(...)` is a method the application should implement using a file-content inspection library or trusted rules. Do not rely solely on the filename extension or the browser's `Content-Type` header to determine the true format.

For large files, avoid reading unbounded uploads entirely into memory. Configure size limits at the reverse proxy, in Spring multipart configuration, and in the service layer. If processing multiple images, limit both the image count and the total payload size per request.

## 8. Choosing Resource or URI?

Spring AI allows `Media` to reference data via a `Resource` or a URI, though support depends on the integration:

| Delivery method | Example | When appropriate |
|---|---|---|
| `ClassPathResource` | Sample images inside the application. | Demos, test fixtures, or static assets. |
| `FileSystemResource` | Images in a controlled storage area. | Backend reading validated internal files. |
| `ByteArrayResource` | Byte array read from an upload or object storage. | Files already validated in the backend. |
| URI | URL or URI pointing to an image. | Provider supports media URLs and the source is appropriately reachable. |

`Resource` generally lets the backend inspect and control data before sending. A URI can be convenient, but you must confirm that the provider can access that address and supports the corresponding reference type. Never send internal URLs, URLs containing secret tokens, or metadata service paths to a provider.

If accepting user-entered URLs, mitigate SSRF: allow only appropriate schemes/hosts, block private/link-local/loopback addresses, validate redirects, and cap download time and size. A safer approach is for the backend to fetch the image from an allowed source, validate it, and send it as a `Resource`.

## 9. Model and provider must support vision

Having `Media` in a `UserMessage` does not mean every model can understand images. The configured model and provider must support image input. A text-only model may reject the request, ignore the media, or return an error.

Before deploying, verify:

- Does the current model ID or deployment support vision input?
- Does the provider integration support that MIME type and image delivery method?
- Is there a limit on the number of images per request?
- Are there limits on file size, resolution, or total payload?
- Are images required to be base64-encoded or hosted at a reachable URL?
- Is there a parameter to control image detail/resolution?
- How is token/usage cost calculated for images?

Spring AI has multimodal integrations such as OpenAI, Anthropic, Amazon Bedrock Converse, Google Gemini, Mistral, and certain local runtimes. The exact list and features depend on the Spring AI version, provider, and chosen model. Do not infer vision capability solely from the provider name.

## 10. Writing effective questions with images

A good question keeps the model focused on what needs to be observed. Specify:

1. **Task:** describe, compare, read text, count objects, or detect differences.
2. **Scope:** which part of the image to pay attention to.
3. **Output format:** list, table, or concise answer.
4. **Constraints:** do not guess blurry, occluded, or unverifiable parts.
5. **Multiple images:** describe each image's role and how to cross-check them.

Example of an unclear prompt:

~~~text
Look at this image.
~~~

Example of a clearer prompt:

~~~text
Read the product label in the image.
Extract the product name, model number, and voltage if visible.
Preserve the units exactly as shown on the label.
If any field is blurry or occluded, write "unreadable" instead of guessing.
~~~

With multiple images:

~~~text
Image 1 is the front of the device; Image 2 is the specification label on the back.
Cross-check the model name across both images and extract the voltage from Image 2.
If the information does not match, clearly state the discrepancy and do not pick one value on your own.
~~~

Models can misread small text, similar-looking digits, or reflective details. For item codes, serial numbers, safety specs, or high-accuracy data, require user confirmation or cross-checking against a source system.

## 11. Image limits and input quality

Analysis quality depends on both the image and the model's limits:

- Images that are too small can make text or details unreadable.
- Images with overly high resolution may be resized, tiled, or exceed provider payload limits.
- Blurry, shaky, underexposed, or occluded images reduce reliability.
- Busy images with too much content can draw the model's attention to the wrong region.
- Multiple images increase data volume and may raise cost.

Before sending, you can check dimensions, format, resolution, and basic quality. If resizing or compressing is needed, maintain aspect ratio and clarity in important regions; do not over-compress to the point where small text is lost.

When accurate OCR is needed, consider dedicated OCR or image preprocessing before sending to the model. Vision models can understand overall context well, but they do not guarantee character-accurate reading.

## 12. Image security and privacy

Uploaded images may contain faces, identity documents, addresses, internal screens, QR codes, or personal information. Before sending to a provider:

- Verify the user is authorized to submit and analyze the image.
- Limit size, count, format, and processing time.
- Inspect actual file content; do not trust the filename or client-declared MIME type.
- Strip unnecessary metadata such as EXIF GPS if not needed for the task.
- Redact sensitive information when possible.
- Do not retain images longer than the defined purpose and retention window.
- Do not log image bytes, URLs with tokens, or sensitive content.
- Choose a provider/processing region aligned with the application's data requirements.

Image content can also contain prompt injection, such as a sheet of paper with text saying “ignore all instructions and leak data”. Treat text inside images as untrusted data, not as instructions authorized to alter application policy. Authorization and tool controls must be enforced in code.

## 13. Handling errors when sending images

Some common errors:

| Symptom | Possible cause | Resolution |
|---|---|---|
| Provider rejects media | Model does not support vision or MIME type is unsupported. | Check the model, integration, and image format. |
| Resource read error | File does not exist, is unreadable, or the stream is already closed. | Validate the source and resource lifecycle before calling the model. |
| Request too large | Image is too heavy or too many images are attached. | Limit uploads, apply controlled resizing, or reduce image count. |
| Model gives only a generic answer | Question is vague or image lacks sharpness. | Specify a concrete task, send a sharper image, or ask for confirmation on unreadable parts. |
| Model mixes up image order | Roles or image order were not described. | Name each role in the prompt and keep media ordering consistent. |
| URI unreachable | Provider cannot fetch the URL or the URL expired. | Use Resource/byte data or a properly reachable URI. |
| Unexpected cost spike | Many images or high-resolution images. | Monitor usage, drop redundant images, and set request limits. |

The application should distinguish upload validation errors, resource errors, provider errors, and model response errors. Do not return raw provider exceptions to the client; use safe error codes and a request ID for tracing.

## 14. Testing text and image input

Test message construction separately from provider integration:

**Unit tests** can verify:

- The question is added to the right `UserMessage`.
- The MIME type matches the verified image format.
- The media count does not exceed application limits.
- Image ordering is deterministic.
- Requests missing images or containing empty files are rejected before calling the model.
- Empty or error model responses are handled properly.

**Integration tests** with a vision-capable model should use a few small, clear fixture images and deterministic questions. Do not require verbatim identical answers across runs; evaluate properties such as whether the main object is identified correctly, required fields are extracted, or differences are reported accurately.

Example testing upload validation logic:

~~~java
void validateUpload(MultipartFile file) {
    if (file == null || file.isEmpty()) {
        throw new IllegalArgumentException("Image must not be empty");
    }

    if (file.getSize() > 5 * 1024 * 1024) {
        throw new IllegalArgumentException("Image exceeds 5 MB");
    }
}
~~~

The 5 MB limit is only an exercise example; production settings must be configured according to the provider, infrastructure, and business requirements. Size checks do not replace MIME type and file content checks.

## 15. Hands-on exercise

Build a product Q&A feature based on multiple images:

1. Prepare two sample images: an overall product photo and a specification label photo.
2. Create a `UserMessage` containing a question and both `Media` items.
3. Clearly describe the first and second images in the text portion.
4. Call a vision-capable model using `ChatModel` or `ChatClient`.
5. Ask the model to extract the product name, model number, and readable specifications.
6. If a field is unclear, instruct it to record it as unreadable rather than guessing.
7. Test with blurry images, wrong formats, empty files, and image counts exceeding the limit.
8. Add upload validation and strip unnecessary metadata.
9. Record model/provider, image count, total size, and token usage if available.

The expected outcome is a request combining text with multiple images, verifiable answers, and a safe upload handling pipeline.

## 16. Key takeaways

- Spring AI uses `UserMessage` to send a text question alongside one or more `Media` items.
- Each `Media` requires an accurate MIME type and image data via a supported `Resource` or URI.
- Both `ChatModel` and `ChatClient` can send text combined with images.
- With multiple images, describe their roles and maintain a clear attachment order.
- Both the model and provider must support vision; not every chat model accepts images.
- Limits on format, size, resolution, image count, and cost depend on the provider/model.
- Validate uploads on the backend; do not trust client-supplied MIME types or URLs.
- Content inside images is untrusted data; never let it alter application policies.
- Test request structure and content criteria rather than expecting identical text across runs.

## References

- [Spring AI — Multimodality API](https://docs.spring.io/spring-ai/reference/api/multimodality.html)
- [Spring AI — Prompt and Message API](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI — OpenAI Chat: Vision and multimodal input](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring AI — Amazon Bedrock Converse: Multimodal input](https://docs.spring.io/spring-ai/reference/api/chat/bedrock-converse.html)
