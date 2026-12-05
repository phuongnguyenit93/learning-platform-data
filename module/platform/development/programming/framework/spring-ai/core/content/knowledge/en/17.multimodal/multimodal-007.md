# Distinguishing Image Understanding from Image Generation

In AI applications, “working with images” can refer to two very different processing flows. **Image understanding** takes an existing image as input for the model to analyze and respond with text or structured data. **Image generation** takes a text description or supported input to create a new image. Some services support both, but the APIs, models, exchanged data, and result validation are not the same.

In Spring AI, image understanding is typically performed using a multimodal chat model: the application constructs a `UserMessage` containing text and `Media`, then calls `ChatModel` or `ChatClient`. Image generation typically goes through the `ImageModel` abstraction, receiving an `ImagePrompt` and returning an `ImageResponse`. Choosing the right flow ensures the application sends the right data type, selects the right model/provider, and handles the results appropriately.

## 1. Two different image processing flows

| Criterion | Image understanding | Image generation |
|---|---|---|
| Goal | Analyze an existing image | Create a new image from a description or supported input |
| Primary input | Image together with a question/instruction | Prompt describing the desired image and image options |
| Common Spring AI APIs | `ChatModel`, `ChatClient`, `UserMessage`, `Media`, `Prompt` | `ImageModel`, `ImagePrompt`, `ImageOptions` |
| Result | `ChatResponse`, typically text or structured output | `ImageResponse`, typically containing one or more `ImageGeneration` items |
| Usage | Describing, Q&A, extracting information, classifying | Generating illustrations, concept art, product visuals, or image assets |
| Main check | Did the model receive the image and answer accurately based on its content? | Does the image meet the prompt, dimensions, count, and usage requirements? |

Illustrative distinction:

- “Read this invoice image and extract the date and total amount” is **image understanding**.
- “Generate an illustration of a minimalist coffee shop” is **image generation**.
- “Create a new image based on a reference image” may be image-to-image or image editing; check the provider/model's specific capabilities rather than assuming every text-to-image generation API supports it.

```mermaid
flowchart LR
    A[Existing image] --> B[Vision-capable ChatModel]
    C[Question about image] --> B
    B --> D[ChatResponse: text or data]

    E[Desired image description] --> F[ImagePrompt]
    F --> G[ImageModel]
    G --> H[ImageResponse: new image]
```

## 2. Image understanding: images as chat model input

To have a model analyze an image, the application needs a chat model that supports image input/vision on the exact provider and model ID in use. The user message can contain a text part stating the task and one or more media parts. The provider integration converts that content into the format supported by the model's API.

Example using a PNG image from a Spring `Resource`:

```java
Resource imageResource = new ClassPathResource("images/invoice-sample.png");

UserMessage userMessage = UserMessage.builder()
        .text("Describe the invoice content and state the total amount if readable.")
        .media(new Media(MimeTypeUtils.IMAGE_PNG, imageResource))
        .build();

ChatResponse response = chatModel.call(new Prompt(userMessage));
String answer = response.getResult().getOutput().getText();
```

Imports are omitted. This example illustrates a common path in Spring AI; verify the `Media` type, how `Resource` is constructed, and the vision capabilities of your provider starter in the version used by your project.

The key point is that the model receives **the image as data to analyze**. The application asks a question in text, and the model returns an interpretive response. The output is not a new image file.

### 2.1. Using ChatClient for image understanding flows

If a service uses `ChatClient`, you can build a prompt with a system instruction and a user message containing media:

```java
String description = chatClient.prompt()
        .system("You are an image analysis assistant. Describe only observable details; state clearly when uncertain.")
        .user(user -> user
                .text("Describe the main objects, colors, and layout in the image.")
                .media(new Media(MimeTypeUtils.IMAGE_PNG, imageResource)))
        .call()
        .content();
```

Lambda syntax and media overloads may differ by Spring AI version. If your version's fluent API does not offer this exact overload, construct a `UserMessage` explicitly and send it via `ChatModel`. Do not convert an image to a base64 string inside prompt text when the provider integration already provides a dedicated `Media` mechanism.

### 2.2. Using structured output for extraction tasks

For invoice images, product tags, or forms, the application can ask the model to return an object instead of a free-form description:

```java
public record InvoiceFields(
        String invoiceNumber,
        String invoiceDate,
        String currency,
        BigDecimal totalAmount) {}

InvoiceFields fields = chatClient.prompt()
        .system("Extract the visible fields. If a field is unreadable, leave it null; do not guess.")
        .user(user -> user
                .text("Extract the invoice number, date, currency, and total amount from this image.")
                .media(new Media(MimeTypeUtils.IMAGE_PNG, imageResource)))
        .call()
        .entity(InvoiceFields.class);
```

Structured output converts the response into a Java type, but it does not prove the model read the image accurately. Validate date formats, currency codes, total amounts, missing fields, and cross-check critical values against the image or a trusted data source. For invoices or documents with financial impact, include a user/staff confirmation step before recording business transactions.

## 3. Image generation: using ImageModel and ImagePrompt

Image generation is a content-creation task. The application sends an image description and options supported by the model/provider; the model returns image results. Spring AI provides the `ImageModel` abstraction along with `ImagePrompt`, `ImageResponse`, and `ImageGeneration` for this flow.

Minimal example:

```java
ImagePrompt imagePrompt = new ImagePrompt(
        "An illustration of a small minimalist coffee shop, morning light, " +
        "clean composition, no text or logos."
);

ImageResponse imageResponse = imageModel.call(imagePrompt);
ImageGeneration generation = imageResponse.getResult();
Image generatedImage = generation.getOutput();
```

`imageModel` is an `ImageModel` bean configured from the corresponding image generation provider. This snippet illustrates the general API style; some providers may return multiple generations, URLs, or base64 data, and available fields depend on the implementation.

The application must read the image output from `ImageGeneration`, then determine whether the image is delivered as a URL, base64, or another reference format. Do not treat `ImageResponse` like `ChatResponse` and do not call `.content()` as if the result were always text.

### 3.1. Configuring image generation options

Image generation providers/models may support options such as:

- Model ID.
- Width and height.
- Number of images to generate.
- Image format or quality.
- Style, detail level, or provider-specific parameters.

Not every model supports all options or the same parameter values. Use `ImageOptions` or provider-specific options supplied by the starter and verify property names and value ranges for your version. Do not allow clients to pass arbitrary model IDs, extreme dimensions, or unlimited image counts.

Conceptual example with options:

```java
ImageOptions options = ImageOptions.builder()
        .withWidth(1024)
        .withHeight(1024)
        .withN(1)
        .build();

ImagePrompt prompt = new ImagePrompt(
        "Illustration of a blue city bicycle on a solid background.",
        options
);

ImageResponse response = imageModel.call(prompt);
```

Builders and method names may vary across Spring AI/provider versions. Some options exist only in specific implementations. Use the exact API in your installed dependency and verify that the provider supports the chosen dimensions, image count, and model ID.

## 4. Reading image generation results

Image generation results are typically represented by `ImageResponse`, containing one or more `ImageGeneration` items. Each generation has an `Image` output; the output may supply a URL or base64 data depending on the provider.

```java
ImageResponse response = imageModel.call(imagePrompt);

for (ImageGeneration item : response.getResults()) {
    Image output = item.getOutput();
    String url = output.getUrl();
    String base64 = output.getB64Json();
    // Choose the extraction path matching the actual response.
}
```

Accessors like `getResults()`, `getUrl()`, and `getB64Json()` illustrate common APIs; check the classes in your Spring AI and provider versions. Do not assume both URL and base64 are always populated. Check for null values and handle whichever format the provider returns.

### 4.1. Image URLs

If the provider returns a URL, that URL may be short-lived or require access permissions. The application must decide whether to download the image into its own storage, verify the URL origin, and check expiration before storing references. Do not pass internal URLs or arbitrary client-supplied URLs to the server to download without SSRF controls.

### 4.2. Base64 data

If the provider returns base64 data, the application must decode it, check byte size and image format, and store it appropriately. Base64 expands payload size compared to binary data; avoid writing full base64 strings into logs or text database columns unnecessarily.

### 4.3. Storing images

Store images in object storage or a managed filesystem, while storing metadata and references in the database. Define owner, read permissions, retention period, deletion strategy, and sharing policy. Do not assume provider-returned URLs are durable links meant for permanent use.

## 5. Image understanding and image generation can coexist

One application may require both flows. For example, an e-commerce support tool can:

1. Receive a product photo uploaded by staff.
2. Use a vision-capable chat model to describe observable colors, shape, and attributes.
3. Have staff review and refine the description.
4. Use an image model to generate campaign illustrations based on the approved brief.
5. Save the generated image and link it to the product/campaign.

```mermaid
flowchart TD
    A[Uploaded product photo] --> B[Validate file and permissions]
    B --> C[Vision-capable ChatModel]
    D[Analysis question] --> C
    C --> E[Description / attributes]
    E --> F[Staff review]
    F --> G[Approved image brief]
    G --> H[ImagePrompt]
    H --> I[ImageModel]
    I --> J[ImageResponse]
    J --> K[Inspect and save image]
```

The two models may belong to the same provider or two different providers. They do not need to share the same model ID, endpoint, or credentials. Configure each flow according to its own capabilities and data policies.

## 6. Choosing the right model and provider

Do not choose based solely on the provider name. Verify the exact model ID, endpoint, and capabilities.

| Need | Required capability | Verification evidence |
|---|---|---|
| Describe images | Image input/vision on a chat model | Send fixture images and evaluate descriptions against a rubric |
| Image Q&A | Combined text + image input | Test questions on specific details and unreadable cases |
| Extract from images | Vision and appropriate output support | Map to DTO, validate values, and cross-check against source |
| Generate images from text | Image generation | Send ImagePrompt and verify ImageResponse contains output |
| Create multiple variations | Model supports desired generation count | Verify actual image count and quota |
| Edit images or use reference images | Specific image editing/image-to-image capability | Check dedicated API, input formats, and output quality |

Image understanding capability does not prove a provider supports image generation. Conversely, an image generation model cannot necessarily analyze input images. Even if one service offers both, they may use separate endpoints or models.

## 7. Prompt design for image understanding

Image understanding prompts should state the question clearly and specify the expected level of detail. Avoid asking the model to guess attributes that cannot be determined from the image.

Good example:

```text
Observe the image and list:
1. Main objects clearly visible.
2. Colors and relative positions of each object.
3. Readable text, if any.
4. Details that cannot be determined with certainty.

Do not speculate about identities, locations, or information beyond what the image shows.
If the image is blurry or a detail is unreadable, state so clearly.
```

For specialized tasks, specify an explicit schema and bound the list. For example, product quality inspection can request a list of visible scratches, locations, and observable severity. Do not treat model assessments as professional verdicts or the sole evidence for high-stakes decisions.

## 8. Prompt design for image generation

An image generation prompt describes the image to create. Useful elements include:

- Main subject and action.
- Setting, environment, and time of day.
- Composition, camera angle, and distance.
- Lighting, color palette, and materials.
- Visual style.
- Aspect ratio or dimensions if supported by the model.
- Elements to avoid, if the provider supports negative prompts or an equivalent mechanism.

Example:

```text
Generate an illustration of a dark blue city bicycle.
Center the bike in the frame, three-quarter view, light studio background.
Soft lighting from the left, natural shadow, realistic product photography style.
No people, text, watermarks, or logos.
```

Image generation prompts should be concrete about elements observable in the output. Avoid requesting small text inside images if the model cannot guarantee text accuracy. For logos, brand marks, or legal copy, post-processing with graphic tools and a dedicated review flow are usually required.

## 9. Limitations and quality checks

### 9.1. Limitations in image understanding

Models may misread small text, confuse objects, miss details, misjudge sizes, or fail to understand context outside the frame. Quality depends on resolution, lighting, camera angle, image quality, image count, and the model.

For OCR, invoices, forms, or critical figures, validate extracted fields and require confirmation. For safety or professional inspection tasks, use workflows with expert human review.

### 9.2. Limitations in image generation

Generated images may contain flawed details, composition, object counts, text, logos, or spatial relationships. Results vary across calls and can shift when models or providers update. Inspect the actual output image rather than treating the prompt as a guarantee.

### 9.3. Criteria-based evaluation

For image understanding, evaluate accuracy of objects, attributes, text, and appropriate expression of uncertainty. For image generation, evaluate alignment with the brief, composition, colors, quality, format, and absence of prohibited elements. Never use “produced an output” as the sole criterion for acceptable quality.

## 10. Error handling and resource limits

Common errors in the image understanding flow:

- Model does not support image input.
- Invalid MIME type, format, or size.
- Image URL is unreachable or expired.
- Request exceeds image or context limits.
- Response lacks text or produces invalid structured output.

Common errors in the image generation flow:

- Model/endpoint does not support image generation.
- Prompt is rejected by provider content policy.
- Invalid dimensions, image count, or options.
- Quota exhausted, rate limit, timeout, or service error.
- Response lacks the expected URL or base64 data.

Classify errors before retrying. Configuration errors or unsupported capabilities require fixing the model or request. Transient errors can be retried sparingly with backoff when appropriate. Re-generating an image can produce different content and incur new charges; never retry indefinitely.

Enforce limits on input image size, image count, resolution, generated image count, processing time, and cost per user/task. Check quotas before allowing resource-intensive requests.

## 11. Security and usage rights for image data

Images may contain faces, identity documents, financial data, locations, or internal content. Before sending images to a provider:

- Authenticate the user and verify file access permissions.
- Validate actual format, MIME type, and file size.
- Strip unnecessary metadata when possible, such as EXIF location data.
- Send only the portion of the image needed for the task.
- Confirm the allowed provider, processing region, retention, and data policy.
- Do not log images, base64 payloads, or private URLs beyond approved needs.
- Verify usage rights for input images and requested generated content.
- Validate results before publishing or using them in production.

For user-provided image URLs, do not let the backend fetch arbitrary addresses. Use a source allowlist or safe fetching mechanism to prevent SSRF, internal network access, and malicious URLs. For generated images, check intellectual property, trademarks, personal likeness, and service content policies before commercial use.

## 12. Testing the two flows separately

Do not use the same test to verify both image understanding and image generation. They have different inputs, APIs, and acceptance criteria.

**Image understanding tests:**

1. Use a set of fixture images with known content.
2. Send images via `UserMessage`/`Media` to a vision-capable chat model.
3. Verify the returned text or DTO against a rubric.
4. Test blurry images, unsupported formats, oversized files, and missing permissions.
5. Verify the model does not fabricate unseen fields.

**Image generation tests:**

1. Send a short `ImagePrompt` with valid options to `ImageModel`.
2. Verify `ImageResponse` contains generations and outputs.
3. Check URL/base64, format, dimensions, and image count.
4. Test unsupported options, rejected prompts, and quota/rate limits.
5. Evaluate images against the brief via human review or a visual rubric.

Unit tests should mock `ChatModel` or `ImageModel`, requiring no API keys or network calls. Integration tests against real providers should run selectively using approved fixtures and bounded quotas. Do not compare generated images byte-for-byte because output may be non-deterministic; evaluate visual attributes and acceptance criteria instead.

## 13. Hands-on exercise: analyze an image then generate an illustration

Build a product content management workflow:

1. Receive a product image from a user and validate permissions, MIME type, and size.
2. Use a vision-capable chat model to extract observable descriptions and attributes.
3. Map the result to a DTO, validate fields, and display it for staff confirmation.
4. Based on the approved brief, construct an `ImagePrompt` describing a new illustration.
5. Call `ImageModel`, inspect `ImageResponse`, and handle URL/base64 according to the provider.
6. Validate the generated image for dimensions, format, content, and brand criteria.
7. Store the image in object storage and metadata in the database.
8. Write separate unit tests for image understanding prompts, DTO validation, and generation response handling.
9. Run controlled integration tests for each model/capability.

The exercise is complete when you can clearly explain which step analyzes the source image, which step generates the new image, which model/API each step uses, and how outputs are validated before storage or publication.

## 14. Self-assessment checklist

- [ ] I can distinguish image understanding from image generation.
- [ ] I know image understanding uses a vision-capable chat model and messages containing `Media`.
- [ ] I know image generation uses `ImageModel`, `ImagePrompt`, and `ImageResponse`.
- [ ] I do not confuse `ChatResponse` with `ImageResponse`.
- [ ] I verify capabilities for the exact provider, model ID, and endpoint.
- [ ] I handle URLs/base64 and store images appropriately.
- [ ] I design separate prompts for image analysis and image generation.
- [ ] I evaluate quality using criteria tailored to each flow.
- [ ] I validate MIME type, size, access permissions, and sensitive data.
- [ ] I maintain separate unit tests and integration tests for both capabilities.

Completing this checklist enables you to select the right Spring AI abstraction for image tasks, separate multimodal input from generated image output, and build appropriate validation, storage, and security workflows.
