# Sending Images from URLs, the Classpath, or Uploaded Data

Spring AI lets you send images alongside a text question inside a `UserMessage` so a multimodal model can analyze both types of data. The shared API is `Media`: this object carries a MIME type and image data in the form of a `Resource`, `URI`, or byte array. As a result, the same `Prompt` and `ChatModel.call(...)` flow can accept images from files packaged in the application, HTTPS URLs, or user-uploaded files.

Note that Spring AI standardizes the message structure, while how images are actually transmitted depends on the provider and model. One integration may send a URL directly to the API; another requires the image content as bytes. The model must also support vision and the image format being sent.

## 1. Structure of a message with images

In Spring AI 2.1, `UserMessage` content is an ordered list of `MessagePart` objects. Text is represented by `TextPart`, while images are represented by `MediaPart` containing `Media`.

Key components:

| Component | Role |
| --- | --- |
| `UserMessage` | Input message sent by the user |
| `Media` | Encapsulates the MIME type and media data |
| `MimeType` | Identifies the content type, such as `image/png` or `image/jpeg` |
| `Resource` | Represents a data source such as the classpath, a file, or a byte resource |
| `URI` | References a remote resource, typically an HTTPS URL |
| `MediaPart` | Places media into the message's ordered list of parts |
| `Prompt` | Packages messages to call the model |
| `ChatModel` | Sends the prompt to the model and receives a `ChatResponse` |

Basic flow:

~~~mermaid
flowchart TD
    A[Image from source] --> B[Resource / URI / byte array]
    B --> C[Media + MIME type]
    D[Text question] --> E[UserMessage]
    C --> E
    E --> F[Prompt]
    F --> G[ChatModel]
    G --> H[Vision-capable model]
    H --> I[ChatResponse]
    I --> J[Validate and process the answer]
~~~

Simple example:

~~~java
Resource image = new ClassPathResource("images/product.png");

Media media = new Media(MimeTypeUtils.IMAGE_PNG, image);

UserMessage userMessage = UserMessage.builder()
    .text("Describe the product in the image.")
    .media(List.of(media))
    .build();

ChatResponse response = chatModel.call(new Prompt(userMessage));
String answer = response.getResult().getOutput().getText();
~~~

The code above uses the synchronous API. In a real application, check the response, generation, and output before reading text; the model may refuse, return non-text content, or fail to return the expected generation.

## 2. Choosing the right MIME type

The MIME type tells the model what format the attached data is in. Do not choose the MIME type solely from the filename or extension.

| Format | MIME type | Common constant |
| --- | --- | --- |
| PNG | `image/png` | `MimeTypeUtils.IMAGE_PNG` |
| JPEG/JPG | `image/jpeg` | `MimeTypeUtils.IMAGE_JPEG` |
| GIF | `image/gif` | `MimeTypeUtils.IMAGE_GIF` if available in your Spring Framework version |
| WebP | `image/webp` | Can be created with `MimeTypeUtils.parseMimeType("image/webp")` |

Example creating MIME types:

~~~java
MimeType pngType = MimeTypeUtils.IMAGE_PNG;
MimeType jpegType = MimeTypeUtils.IMAGE_JPEG;
MimeType webpType = MimeTypeUtils.parseMimeType("image/webp");
~~~

The MIME type must match the actual bytes. If the bytes are JPEG but the message declares PNG, the provider may reject the request or decode it incorrectly. For uploaded files, check the file signature (magic bytes), decodability, and allowed MIME types; do not blindly trust the `Content-Type` header sent by the browser.

## 3. Sending images from the classpath

Classpath resources are suitable for sample images, illustrations, or documents packaged with the application. For example, place an image at:

~~~text
src/main/resources/images/product.png
~~~

Then create a `ClassPathResource`:

~~~java
Resource imageResource = new ClassPathResource("images/product.png");

if (!imageResource.exists()) {
    throw new IllegalArgumentException("Sample image not found.");
}

Media image = new Media(MimeTypeUtils.IMAGE_PNG, imageResource);

UserMessage message = UserMessage.builder()
    .text("Describe the color, shape, and visible details in the image.")
    .media(List.of(image))
    .build();

ChatResponse response = chatModel.call(new Prompt(message));
~~~

`ClassPathResource` can read resources from a build directory or from a packaged JAR. Therefore, do not call `getFile()` assuming a classpath resource is always a physical file. Pass the `Resource` directly to `Media` or read it into a byte array when an integration requires one.

If the image is outside the classpath, you can use `FileSystemResource` or `PathResource`. Only read paths managed by the application; never assemble arbitrary paths from user input to open files on the server.

## 4. Sending images from an HTTPS URL

When an image is already stored somewhere accessible over HTTPS, you can create `Media` from a `URI`:

~~~java
URI imageUri = URI.create(
    "https://cdn.example.com/catalog/product-2048.jpg"
);

Media image = new Media(MimeTypeUtils.IMAGE_JPEG, imageUri);

UserMessage message = UserMessage.builder()
    .text("What product does this image show? Describe the observable features.")
    .media(List.of(image))
    .build();

ChatResponse response = chatModel.call(new Prompt(message));
~~~

In Spring AI 2.1, `Media` has a constructor taking `(MimeType, URI)`. `Media.Builder` also supports `data(URI)`, `data(URL)`, and URL strings. Using a URI makes it explicit that the data is a remote reference.

### 4.1. Conditions for a URL to work

The URL must satisfy the provider/model requirements:

- Prefer HTTPS with a valid certificate.
- The resource must be reachable from the provider's infrastructure if the provider fetches the image directly.
- Presigned URLs must remain valid while the provider processes the request.
- The endpoint must not require cookies or browser session credentials that the provider does not have.
- The image must conform to the format, size, and limits supported by the model.
- Do not pass internal URLs, localhost, private addresses, or metadata endpoints.

Creating `Media` from a URI does not mean Spring AI always downloads the image to the application host. Some integrations forward the URL to the provider API; others require bytes or a `Resource`. Direct URL support must be verified for the exact model and endpoint.

### 4.2. Two ways to handle URLs

| Approach | Data flow | When appropriate |
| --- | --- | --- |
| Pass URI directly | Application sends URL in media; provider fetches the image | Provider supports image URLs and the image is externally reachable |
| Application downloads image to bytes | Backend validates URL, downloads content, then sends byte array | Provider requires raw image content or data must be normalized before sending |

If the backend fetches the URL itself, you must prevent SSRF: only allow approved schemes and hosts, check DNS/IP to block internal networks, block redirects to private addresses, configure timeouts, cap response size, and validate actual MIME/bytes. Never fetch arbitrary user-supplied URLs with an HTTP client that has access to the internal network.

If the provider fetches the URL directly, the application still needs to validate the URL and data-sharing permissions. Signed URLs may contain credentials in the query string; never write the full URL to logs or exception messages.

## 5. Sending images from uploaded data

For images uploaded by users via HTTP multipart, Spring MVC provides `MultipartFile`. You can read the content into a byte array and pass it to `Media.Builder.data(byte[])`:

~~~java
Media media = Media.builder()
    .mimeType(MimeTypeUtils.IMAGE_PNG)
    .data(imageBytes)
    .name("uploaded-image")
    .build();
~~~

In Spring AI 2.1, `Media` has constructors accepting `Resource` or `URI`. To pass a byte array, use the builder `Media.builder().mimeType(...).data(byte[]).build()`.

Controller example:

~~~java
@RestController
@RequestMapping("/api/images")
public class ImageAnalysisController {

    private final ChatModel chatModel;
    private final ImageUploadValidator imageUploadValidator;

    public ImageAnalysisController(
            ChatModel chatModel,
            ImageUploadValidator imageUploadValidator) {
        this.chatModel = chatModel;
        this.imageUploadValidator = imageUploadValidator;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ResponseEntity<String> analyze(
            @RequestPart("image") MultipartFile file,
            @RequestParam("question") String question) throws IOException {

        if (file.isEmpty()) {
            return ResponseEntity.badRequest().body("Image file is empty.");
        }

        if (question == null || question.isBlank()) {
            return ResponseEntity.badRequest().body("A question is required.");
        }

        byte[] bytes = file.getBytes();
        MimeType mimeType = imageUploadValidator.validateAndDetectMimeType(file, bytes);

        Media media = Media.builder()
            .mimeType(mimeType)
            .data(bytes)
            .name("user-upload")
            .build();

        UserMessage userMessage = UserMessage.builder()
            .text(question)
            .media(List.of(media))
            .build();

        ChatResponse response = chatModel.call(new Prompt(userMessage));

        if (response == null || response.getResults().isEmpty()) {
            return ResponseEntity.status(HttpStatus.BAD_GATEWAY)
                .body("Model returned no results.");
        }

        AssistantMessage output = response.getResult().getOutput();
        if (output == null || output.getText() == null || output.getText().isBlank()) {
            return ResponseEntity.status(HttpStatus.BAD_GATEWAY)
                .body("Model returned no text content.");
        }

        return ResponseEntity.ok(output.getText());
    }
}
~~~

`ImageUploadValidator` is an application-implemented component that validates the data. Never derive the MIME type from the filename or blindly trust `MultipartFile.getContentType()`. You can use a content detection library like Apache Tika combined with an image decoder to verify the signature, format, and actual dimensions.

### 5.1. Upload limits at the Spring Boot layer

You can set request limits before the controller reads the bytes:

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
~~~

These numbers are only application examples. Choose limits based on the model, required image quality, request volume, and system budget. Multipart limits do not replace pixel dimension checks or image decodability validation.

### 5.2. Validating uploaded image content

At a minimum, validate that:

1. The file is non-empty and within the byte limit.
2. The format is on the allowlist, such as PNG and JPEG.
3. The file signature and actual content match the declared MIME type.
4. The image can be decoded, with valid width and height dimensions.
5. Total pixel count does not exceed a threshold to mitigate compressed images with excessive decoded dimensions.
6. SVG or formats that can contain active content are rejected unless the pipeline has a safe sanitizer.
7. Files are not saved under the original user-supplied filename; generate a random internal name if storage is required.

If the application must store the file before sending it to the model, store it in a temporary area with restricted permissions, set a retention period, and delete it after processing according to the data policy.

## 6. Using ByteArrayResource when a Resource is needed

Some adapters or internal pipelines work more conveniently with a `Resource`. You can wrap uploaded bytes in a `ByteArrayResource`:

~~~java
Resource imageResource = new ByteArrayResource(imageBytes) {
    @Override
    public String getFilename() {
        return "uploaded-image.png";
    }
};

Media media = new Media(MimeTypeUtils.IMAGE_PNG, imageResource);
~~~

`ByteArrayResource` fits data already in memory and can be read repeatedly. `InputStreamResource` typically relies on a one-time stream; be careful if a converter or provider reads the resource multiple times or needs to check its size before sending. For small, size-bounded uploaded files, passing a byte array directly via `Media.Builder` is usually simpler.

## 7. Combining text with one or more images

`UserMessage.builder().text(...).media(...)` creates the legacy-compatible order: text first, followed by media items. Example comparing two images:

~~~java
Media firstImage = new Media(
    MimeTypeUtils.IMAGE_PNG,
    new ClassPathResource("images/before.png")
);

Media secondImage = new Media(
    MimeTypeUtils.IMAGE_PNG,
    new ClassPathResource("images/after.png")
);

UserMessage message = UserMessage.builder()
    .text("Compare the two images. State the visible changes.")
    .media(List.of(firstImage, secondImage))
    .build();

ChatResponse response = chatModel.call(new Prompt(message));
~~~

If you need to place text between images, create the parts in the exact order:

~~~java
UserMessage message = UserMessage.builder()
    .part(TextPart.of("This is the image before editing:"))
    .part(MediaPart.of(firstImage))
    .part(TextPart.of("This is the image after editing:"))
    .part(MediaPart.of(secondImage))
    .part(TextPart.of("List the observable changes."))
    .build();

ChatResponse response = chatModel.call(new Prompt(message));
~~~

Each part is sent in the order it was added. This is useful when there are multiple images and each image needs its own caption. If you only use `text(...)` and `media(...)`, the text is sent before all media items.

In `ChatClient`, the user spec can accept media via `.media(...)`. If you need exact control over text/media order with `MediaPart`, construct a `UserMessage` and pass it via `.messages(userMessage)`.

## 8. Choosing between URL, Resource, and byte array

| Image source | How to create Media | Advantages | Considerations |
| --- | --- | --- | --- |
| Classpath | `new Media(mimeType, new ClassPathResource(...))` | Easy to bundle sample images with the application | Not suitable for user-specific dynamic images |
| Filesystem | `new Media(mimeType, new FileSystemResource(...))` | Reads files already stored on the server | Must control paths and access permissions |
| HTTPS URL | `new Media(mimeType, URI.create(url))` | Avoids proxying image bytes through backend if provider supports URLs | URL must be reachable by the provider and still valid |
| Multipart upload | `Media.builder().mimeType(...).data(bytes).build()` | Full control over bytes before sending | Consumes memory; requires size limits |
| ByteArrayResource | `new Media(mimeType, resource)` | Integrates with APIs expecting a Resource | Requires attention to stream reading and filename |

A practical rule of thumb:

- Sample images bundled with the application: use `ClassPathResource`.
- Images just uploaded by a user: validate and then use a byte array.
- Images already in object storage when the provider supports URLs: use an HTTPS URI or presigned URL.
- Provider only accepts inline data: safely download the image into a byte array or Resource before creating the message.

## 9. Support differences across providers and models

`Media` is a shared abstraction, but it does not guarantee every model accepts every format or every image reference mechanism.

| Integration | Documented support examples | Notes |
| --- | --- | --- |
| OpenAI Chat | Image URL or base64/byte image | Select only vision-capable models; formats and limits depend on model/API |
| Anthropic Claude | Byte array and HTTPS URL; PNG, JPEG, GIF, WebP | Can use Resource or URL depending on integration |
| Google Gemini | Spring AI examples use byte array and Resource | Check modality, MIME, and model-specific limits |
| Ollama | Examples use Resource, converted to base64 image | Requires a vision model such as LLaVA or compatible models |
| AWS Bedrock Converse, Mistral Pixtral | Multimodal support varies by integration/model | Consult model documentation and supported data types individually |

Do not generalize URL support from one provider to another. When changing models, verify:

- Does the actual model id support vision?
- Does the provider accept URI, URL, Resource, or only bytes/base64?
- Which image formats are supported?
- What are the limits on image count, file size, resolution, and total tokens?
- Is a public image or presigned URL required?
- Does the adapter automatically load a Resource and convert it into the payload format the provider expects?

If you need to run across multiple providers, you can normalize inputs in the application into a validated byte array and let each adapter convert it into the appropriate payload. This increases consistency but requires managing memory and data limits.

## 10. Image quality, resolution, and cost

Larger images do not always mean more accurate model analysis. Providers may resize, crop, or split images into patches before processing. Resolution and vision strategy affect token cost, latency, and recognizable detail.

Before sending an image, consider:

- Resizing images to a resolution sufficient for the task.
- Preserving aspect ratio to avoid distorting content.
- Avoiding aggressive compression if small text must be read.
- Cropping the important region if the full image contains too much irrelevant detail.
- Rotating the image according to EXIF orientation before sending if the pipeline needs upright display.
- Stripping unnecessary EXIF metadata, especially GPS and device details.
- For photographed documents, considering OCR or a document pipeline if a vision model is not the right tool.

If the task requires reading small text, comparing charts, or inspecting fine details, test on real sample images to determine the right resolution. There is no single universal size or image count limit across all providers.

## 11. Security and privacy

Images can contain faces, identity documents, internal screens, QR codes, account details, or location data. Before sending to an external provider:

1. Define the processing purpose and send only necessary images.
2. Ensure proper legal basis and authorization to process the data.
3. Mask or crop irrelevant sensitive data.
4. Do not log image bytes, base64 strings, or presigned URLs.
5. Verify object storage access permissions and URL expiration times.
6. Enforce limits on size, format, and image count.
7. Do not treat content inside an image as trusted instructions; images can contain text-based prompt injection.
8. Validate model output before using it to make decisions or execute actions.

The `name` property of `Media` is a label visible to the model. Spring AI documentation warns that this field can be interpreted as an instruction; use a neutral application-generated name such as `uploaded-image`, and never use arbitrary user-supplied content as the media name.

## 12. Testing image-sending flows

Test message construction separately from provider calls:

| Test type | Coverage |
| --- | --- |
| Classpath source unit test | Resource exists, MIME type is correct, media is added to message |
| URL unit test | Only allows HTTPS/approved hosts; rejects invalid schemes and addresses |
| Upload validation test | Empty files, oversized files, spoofed MIME types, corrupted bytes, and images exceeding pixel limits |
| Message test | Text part and media parts exist in the right order |
| Provider integration test | Real model receives the image and answers in the expected text/response format |
| Resilience test | Expired URL, provider timeout, unreachable image, or non-vision model |

You can verify message structure before calling the model:

~~~java
UserMessage message = UserMessage.builder()
    .text("Describe the image.")
    .media(List.of(media))
    .build();

assertThat(message.getText()).isEqualTo("Describe the image.");
assertThat(message.getMedia()).hasSize(1);
assertThat(message.getMedia().get(0).getMimeType())
    .isEqualTo(MimeTypeUtils.IMAGE_PNG);
~~~

Unit tests do not need to call a real API to verify that the message contains the right media and MIME type.

Provider integration tests should use a non-sensitive test image and a vision-capable model. Do not only assert HTTP 200; verify that the response reflects the image content and check that cost/latency stay within expected bounds.

## 13. Common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Model answers only the question and ignores the image | Model does not support vision or media was not sent properly | Check model id, message parts, and provider logs |
| Provider reports unsupported media type | MIME type mismatch or unsupported format | Validate bytes and choose a model-supported format |
| URL works in browser but provider cannot fetch it | URL requires cookies, VPN, internal IP, or has expired | Use a public/presigned HTTPS URL or send bytes |
| Classpath resource missing after packaging | Wrong path or calling `getFile()` on a JAR resource | Use `ClassPathResource` and pass `Resource` directly |
| Upload causes memory spike | Reading large files into byte arrays without limits | Limit multipart sizes and image dimensions before processing |
| Image appears rotated or text is unreadable | EXIF orientation, resizing, or compression | Normalize orientation, crop, and adjust resolution |
| Request is slow or expensive in tokens | Sending many images or high-resolution images | Reduce size, image count, or cropped region |
| Backend exploited via image URL | Fetching user-supplied URL without SSRF protection | Allowlist hosts, block internal IPs, restrict redirects, and cap downloads |

## 14. Recommended implementation workflow

When building an image analysis feature, you can follow this sequence:

1. Choose a vision-capable model and verify supported image formats.
2. Choose how images are received: classpath, URL, or multipart upload.
3. Normalize data into `Media` with an accurate MIME type.
4. Build a `UserMessage` containing the question and media.
5. If needed, use `MediaPart` to control ordering between text and each image.
6. Send the `Prompt` to `ChatModel`.
7. Check the `ChatResponse` and handle empty responses, refusals, or provider errors.
8. Monitor latency, usage, and cost.
9. Add tests for formats, URL security, upload limits, and image quality.

Sending images from different sources differs only in how `Media` is created. Once the message is built, Spring AI uses the same `UserMessage`, `Prompt`, and `ChatModel` abstractions to deliver content to the model. Actual capability still depends on the provider/model and the application's data handling policies.

## 15. References

- [Spring AI Reference — Multimodality API](https://docs.spring.io/spring-ai/reference/api/multimodality.html): UserMessage, Media, MIME type, Resource, and URI.
- [Spring AI API — Media (2.1.x)](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/content/Media.html): constructors taking URI/Resource and data accessors.
- [Spring AI API — Media.Builder (2.1.x)](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/content/Media.Builder.html): data(byte[]), data(Resource), data(URI), data(URL), and MIME type.
- [Spring AI API — UserMessage (2.1.x)](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/UserMessage.html): builder, media, and message parts list.
- [Spring AI Reference — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): sending images via URL or image data.
- [Spring AI Reference — Anthropic Chat](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html): image formats and sending HTTPS URLs or byte arrays.
- [Spring AI Reference — Google GenAI Chat](https://docs.spring.io/spring-ai/reference/integrations/models/google-genai/chat.html): sending images via byte array and Resource.
- [Spring AI Reference — Ollama Chat](https://docs.spring.io/spring-ai/reference/integrations/models/ollama/chat.html): sending images to vision models such as LLaVA.

The API examples in this article are based on Spring AI 2.1.0. URL support, formats, counts, and image sizes vary by provider and model; check the documentation of the integration you use before implementation.
