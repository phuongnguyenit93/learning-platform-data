# ImageModel and Image Generation Task Scope

Spring AI provides the `ImageModel` abstraction so a Spring Boot application can send image generation requests to a model/provider and receive results via `ImageResponse`. This approach is similar to using `ChatModel` for conversations: the application works with Spring AI's common API, while the provider adapter handles connection, authentication, and request formatting details.

However, it is important to properly define the scope of `ImageModel`. Generating images from a text description (text-to-image) differs from asking a model to understand an existing image (image understanding), edit images, create variations, remove backgrounds, or upscale resolution. These tasks may use different APIs or models; you should not assume every provider implements the same set of capabilities just because they have an image creation API.

This lesson introduces the role of `ImageModel`, the structure of `ImagePrompt` and `ImageResponse`, how to choose providers and options, how to process image results, as well as cost, security, operational, and testing boundaries.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of `ImageModel` in the Spring AI architecture.
- Distinguish image generation from multimodal chat and image editing tasks.
- Describe the `ImagePrompt` → `ImageModel` → `ImageResponse` flow.
- Inject and invoke `ImageModel` in a Spring Boot application.
- Understand the role of `ImageOptions` and provider-specific differences.
- Handle image URLs or Base64 image data returned by a provider.
- Design limits for dimensions, quantity, cost, and processing time.
- Test the image generation flow without relying on a fixed output image.

## 1. What is `ImageModel`?

`ImageModel` is Spring AI's abstraction for image generation tasks. The application provides an `ImagePrompt`, the model processes the request, and returns an `ImageResponse`. The response may contain one or more generated image results, depending on the model, options, and provider capabilities.

Overview flow:

```mermaid
flowchart TD
    A[Spring Boot Application] --> B[ImagePrompt]
    B --> C[ImageOptions]
    B --> D[ImageModel]
    D --> E[Provider adapter]
    E --> F[Image generation API]
    F --> G[ImageResponse]
    G --> H[ImageGeneration]
    H --> I[Image output]
    I --> J[Validate and store image]
```

Key components:

- **`ImagePrompt`**: describes the image generation request and may carry options for the call.
- **`ImageOptions`**: represents the image generation parameters supported by the abstraction or provider adapter.
- **`ImageModel`**: the interface for calling the image generation model.
- **`ImageResponse`**: the overall response, typically containing metadata and a list of results.
- **`ImageGeneration`**: a single generated image result within the response.
- **`Image`**: the output data of a single result, which can be a URL, Base64 data, or a representation supported by the adapter.

Specific method names and available fields depend on the Spring AI version and provider starter. During implementation, check the API of the dependency version in your project and the documentation of the selected provider.

### `ImageModel` in the Spring AI Ecosystem

Spring AI provides multiple abstractions for different types of tasks:

| Abstraction | Primary Purpose | Examples |
|---|---|---|
| `ChatModel` | Generate conversational or text content | Q&A, summarization, classification |
| `ImageModel` | Generate images | Creating illustrations from descriptions |
| Embedding model | Convert content into vectors | Semantic search, RAG |
| Multimodal model/adapter | Accept or process multiple content types | Q&A based on images, audio, or media |

`ChatModel` and `ImageModel` should not be used interchangeably. A chat model may understand input images but lack the capability to generate images; an image generation model can create images but cannot answer questions about input images.

## 2. Image Generation Task Scope

### Text-to-image

This is the core task of `ImageModel`: the application sends a text description for the model to generate a new image.

Example request:

> Create an illustration of a small coffee shop on a tree-lined street in the morning, natural photography style, horizontal layout, without any text or logos.

A prompt should describe the main subject, setting, composition, lighting, style, and elements to avoid. Properties such as aspect ratio, dimensions, or quality can be set in options if the provider supports them.

### Image understanding

Image understanding is the task of passing an existing image into a model to recognize, describe, compare, or answer questions about the image. This is typically a multimodal chat flow, where the image is sent in a message to a vision-capable model.

Example: "Read the product label in the image and state the expiration date." This task requires a model capable of accepting image inputs; simply injecting `ImageModel` cannot perform this task.

### Image editing and image variation

Editing images, creating variations from a reference image, inpainting, outpainting, or modifying a region of an image usually requires separate endpoints, input media, and options. Some providers support these features, while others only support generating new images from text.

Do not assume a general image generation interface covers all editing APIs. Verify whether the provider adapter you are using has a corresponding abstraction or requires integrating a dedicated API.

### Other Image Tasks

Tasks such as upscaling, background removal, compression, format conversion, cropping, OCR, or image moderation may be handled by specialized services or image processing libraries. They do not automatically fall within the scope of `ImageModel`.

### Task Classification Table

| Task | Input | Output | Typically Appropriate Component |
|---|---|---|---|
| Generate new image | Text description | Generated image | `ImageModel` |
| Image understanding | Image + question | Text/structured response | Vision-capable `ChatModel` or multimodal model |
| Image editing | Original image + instructions/edit region | Edited image | Provider's image editing API/model |
| Image variation | Reference image + request | One or more variation images | Variation API/model if supported |
| OCR | Document image | Text/data fields | OCR service or appropriate vision model |
| Upscale/background removal | Image | Processed image | Specialized image processing service |

## 3. Creating Requests with `ImagePrompt`

`ImagePrompt` encapsulates the image generation description and can contain `ImageOptions`. For simple cases, the application only needs to create a prompt from a description string and call the model.

```java
ImagePrompt prompt = new ImagePrompt(
    "A small modern coffee shop on a tree-lined street in the morning"
);

ImageResponse response = imageModel.call(prompt);
```

This is the basic invocation form of `ImageModel`. In a real application, the description is typically constructed from a validated request and product policy. You should not pass every user-entered field verbatim into the prompt if it could contain sensitive data or disallowed content.

### Designing Image Generation Prompts

A useful prompt typically specifies:

1. **Subject**: the person, object, product, or scenery to appear.
2. **Setting**: location, time, environment, and activity.
3. **Composition**: viewing angle, subject placement, negative space, and desired aspect ratio.
4. **Lighting and colors**: natural light, contrast, color palette.
5. **Style**: photography, illustration, 3D, poster, or appropriate design style.
6. **Constraints**: content to avoid, details to preserve, and requirements to exclude text/logos if needed.

Not every provider supports negative prompts or all style attributes in the same way. If the API does not have a dedicated option, that requirement can be described as text in the prompt; the result still depends on the model's capabilities.

### Prompts Are Not Technical Configuration

Image content descriptions belong in `ImagePrompt`. API keys, endpoints, timeouts, and connection details belong in provider configuration. Dimensions, image count, quality, or style can be in `ImageOptions` if supported by the adapter. Separating these groups allows switching providers without mixing connection details into prompt content.

## 4. `ImageOptions` and Image Generation Parameters

`ImageOptions` represents the options applied to an image generation call. Providers may support different sets of parameters. Common properties in image generation APIs include:

- Model or model identifier.
- Number of images to generate (`n`).
- Width and height.
- Quality or detail level.
- Style or generation mode.
- Response format, such as URL or Base64 if supported by the provider.

Not all of the above properties are common options supported by every adapter. Some options only exist in provider-specific options classes. Use the exact builder/type provided by the starter and check the documentation for the version in use.

### Choosing Options by Use Case

| Need | Considerations |
|---|---|
| Thumbnail image | Small dimensions, low latency and cost |
| Product image | Sufficiently detailed dimensions, consistent background and composition |
| Banner | Aspect ratio fitting the layout, empty space for UI content |
| Multiple options | Number of images, quota, and cost per generation |
| Images requiring storage | Choose appropriate response format and download/storage workflow |

If the provider supports the corresponding options, you can create an options object and pass it along with `ImagePrompt`. The illustrative example below uses a provider-specific builder style; class and method names must be replaced with the actual API of the starter in use:

```java
ImageOptions options = providerImageOptionsBuilder()
    .model(configuredModel)
    .width(1024)
    .height(1024)
    .n(1)
    .build();

ImagePrompt prompt = new ImagePrompt(description, options);
ImageResponse response = imageModel.call(prompt);
```

`providerImageOptionsBuilder()` in the snippet is an illustrative name, not a common Spring AI API. The intent is to show that options are constructed according to the provider's capabilities and attached to the prompt before calling the model. Do not copy this exact builder name into a project.

### Do Not Allow Clients to Arbitrarily Increase Resources

The backend should enforce limits on image count, width, height, model, and quality. Do not allow public requests to pass arbitrary image counts or large dimensions, as this can increase cost, latency, and system load. Map product selections to pre-approved configurations.

## 5. Calling `ImageModel` in Spring Boot

Once the provider starter has been added and configured, Spring AI can auto-configure an `ImageModel` bean if the provider supports image generation. A service receives the bean via constructor injection:

```java
@Service
public class ImageGenerationService {
    private final ImageModel imageModel;

    public ImageGenerationService(ImageModel imageModel) {
        this.imageModel = imageModel;
    }

    public ImageResponse generate(String description) {
        if (description == null || description.isBlank()) {
            throw new IllegalArgumentException("description must not be blank");
        }

        ImagePrompt prompt = new ImagePrompt(description.trim());
        return imageModel.call(prompt);
    }
}
```

This is a minimal example to illustrate dependency injection and invocation. In a real application, the service should validate prompt length, content policy, allowed options, and concurrent request limits. Controllers should delegate requests to a use case/service rather than calling the provider directly.

### Multiple Image Models or Providers

If the application configures multiple `ImageModel` beans, use `@Qualifier` or explicit bean configuration to select the appropriate model. Do not rely on bean initialization order. Provider/model selection should be decided by the backend based on task or environment, without accepting arbitrary bean names or endpoints from users.

### Provider Configuration

API keys, base URLs, regions, timeouts, and default models are typically configured under the provider starter's namespace or via environment variables/a secret manager. Do not hard-code keys in source code, committed YAML files, or prompts. Exact property names depend on the starter and Spring AI version; verify against the corresponding documentation.

## 6. Reading `ImageResponse` and Image Generation Results

`ImageResponse` represents the overall result of the call. A response can contain multiple `ImageGeneration` instances. Each generation has an image output along with metadata supported by the provider adapter.

Example of retrieving the first result using the common API:

```java
ImageResponse response = imageModel.call(prompt);

if (response == null || response.getResult() == null
        || response.getResult().getOutput() == null) {
    throw new ImageGenerationException("Provider returned no image");
}

Image image = response.getResult().getOutput();
String imageUrl = image.getUrl();
String imageBase64 = image.getB64Json();
```

The `getResult()`, `getOutput()`, `getUrl()`, and `getB64Json()` methods reflect the common API in Spring AI image responses. The response format and which fields are populated depend on the provider; URL and Base64 may not be present simultaneously. Always check for null and handle according to the requested format.

If multiple images are requested, read the list of results from the response according to the API of the version in use rather than only taking the first result. Do not assume the provider always returns the exact requested number of images; the application must check the actual count.

### Image URLs

Some providers return a URL for the application to download or display the image. URLs may expire, require access permissions, or depend on the provider's retention policy. Do not treat returned URLs as permanent storage addresses unless the provider guarantees it.

If persistent image storage is needed, the backend can download the content from the URL after validating the scheme, host, and network policy, then store it in application-managed object storage. Do not download arbitrary user-provided URLs; protect against SSRF and enforce download size/rate limits.

### Base64 Image Data

Some providers return image data in Base64 format. The backend can decode it into a byte array and then store it in object storage or pass it to an image processing component. Base64 increases data size compared to binary format and can consume significant memory if many images are held in RAM.

Validate data size before and after decoding, determine the MIME type from actual data or trusted metadata, and enforce a maximum size limit. Do not trust file extensions or content types declared by the client.

### Storing and Distributing Images

A typical storage flow:

1. Receive `ImageResponse` and verify it has a valid output.
2. Determine whether the output is a URL or Base64 data based on the actual response.
3. Fetch image bytes via an allowed and bounded path.
4. Validate MIME type, dimensions, format, and content according to policy.
5. Write the image to object storage or the application's media store.
6. Save metadata such as model, prompt version, dimensions, timestamp, and moderation status.
7. Return an internal URL or signed URL to the frontend based on access permissions.

Do not store API keys or prompts containing sensitive data in image metadata. If the image is private, do not issue non-expiring public URLs.

## 7. Designing Application APIs for Image Generation

Do not let controllers expose all provider options publicly. You can define a business request:

```java
public record ImageGenerationRequest(
    String description,
    ImagePurpose purpose
) {}

public enum ImagePurpose {
    THUMBNAIL,
    PRODUCT_VISUAL,
    BANNER
}
```

The backend maps `ImagePurpose` to allowed options. For example, `THUMBNAIL` may use small dimensions, `BANNER` a horizontal aspect ratio, and `PRODUCT_VISUAL` a dedicated preset. Presets must match the selected model/provider.

The application response should contain data needed by the frontend, such as media ID, internal URL, processing status, and dimension info. It is not necessary to return the entire `ImageResponse` or the provider's raw URL to a public API.

For long-running image generation tasks, an asynchronous job pattern can be used: create a job ID, process in a worker, persist `PENDING/COMPLETED/FAILED` status, and let the frontend poll for status. This approach works well when provider latency is unpredictable or synchronous requests risk hitting HTTP gateway timeouts.

## 8. Limits, Cost, and Performance

Image generation cost typically depends on the model, dimensions, quality, image count, and provider pricing policy. It is not necessarily billed the same way as chat model token usage. Even a short prompt can generate an image with significant cost.

Recommended controls:

- Limit the number of images per request.
- Restrict dimensions and quality presets.
- Apply per-user/tenant rate limits and daily or monthly quotas.
- Set reasonable timeouts and limit concurrent generations.
- Monitor latency, returned image count, errors, and estimated cost.
- Implement idempotency if clients may retry requests on timeout.
- Consider caching by normalized prompt, model, options, and policy version if business rules permit.

Generated images are non-deterministic. The same prompt and options may produce different images across calls, depending on the model/provider. Caching must rely on an intentional request key; do not assume results will automatically reproduce identically.

## 9. Security and Content Control

Image generation can produce content unsuitable for product goals or violating content policies. The application must validate input prompts and outputs according to product, provider, and applicable regulatory requirements.

Core principles:

- Authenticate users and verify feature permissions before calling the model.
- Do not include API keys, secrets, or unnecessary personal data in prompts.
- Limit prompt length and resource parameters.
- Apply appropriate moderation or content filtering before and after image generation.
- Inspect outputs before saving or distributing.
- Do not trust model-returned URLs without validating host, scheme, and size when downloading.
- Store private images with appropriate access controls; use expiring signed URLs when needed.
- Do not log full prompts or sensitive data in default logs.

If the product allows users to generate images from reference images, verify usage rights for the image and individuals appearing in it per product policy. A provider accepting a request does not replace the application's data governance responsibility.

## 10. Handling Errors from ImageModel/Provider

Errors can occur at several stages:

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Authentication failure | Missing/invalid API key or insufficient permissions | Check secret, project, and model permissions |
| Model not found | Incorrect model ID or deployment name | Verify the model is authorized by the provider |
| Invalid option | Unsupported dimensions, quality, or parameter | Use valid presets per adapter/model |
| Rate limit/quota | Request limit or budget exceeded | Bounded backoff, quota, and rate control |
| Timeout | Slow provider processing or unstable network | Check timeouts, job status, and retry policy |
| Empty response | Provider returned no image or adapter failed to map output | Inspect response and request ID |
| Download failure | Expired URL, inaccessible, or blocked | Check permissions, host allowlist, and URL expiration |
| Invalid image data | Corrupted Base64, invalid MIME type, or invalid data | Reject output and log sanitized error |

Only retry recoverable errors and enforce a bounded retry count. Retrying an image generation request can create additional new images and incur extra cost. If the client does not receive a response due to a timeout, use idempotency or job status tracking to avoid unintended duplicate generations.

Do not catch all exceptions and return an empty URL or a default image without indicating an error state. Normalize errors at the service layer and return an appropriate status to the caller.

## 11. Testing ImageModel

### Unit Testing with a Mock `ImageModel`

Mock `ImageModel` to test the service:

- Reject blank or overly long prompts.
- Select the correct options preset based on purpose.
- Invoke the model the expected number of times.
- Handle responses with no results.
- Handle missing URL/Base64 or invalid data.
- Do not retry infinitely on configuration or content errors.

### Testing Response Mapping

Create sample responses with URLs, Base64, lists of multiple images, and missing metadata. Verify that the adapter/service handles each form properly without assuming every provider returns the same fields.

### Integration Testing with a Provider

Use test credentials and synthetic prompts, limiting image count and dimensions to control cost. Verify that the model is invoked, output can be read/decoded, and the MIME type is valid. Do not compare pixels against a fixed image because image generation is non-deterministic.

### Evaluating Image Quality

Quality evaluation requires a rubric suited to the use case, for example:

- Are the subject and setting accurate?
- Do composition, aspect ratio, and negative space meet UI requirements?
- Is there unintended text or logos?
- Does the image have geometric artifacts or abnormal details?
- Does the content meet brand and policy requirements?

Manual review or a dedicated evaluation pipeline can be used. Do not treat an HTTP-level successful generation as proof that the image meets product quality standards.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `ImageModel` to ask about input images | Wrong abstraction chosen | Use a vision-capable chat model or suitable model |
| Assuming `ImageModel` supports editing/variations | API or capability does not exist in adapter | Check provider capabilities and dedicated APIs |
| Hard-coding provider API keys in code | Secret exposure | Use a secret manager/environment variables |
| Letting clients freely choose dimensions and image count | Uncontrolled cost and load spikes | Map to backend presets and quotas |
| Storing provider URLs as permanent URLs | Images may expire or lose access | Download/store in the application's media store |
| Trusting output URLs and downloading without validation | SSRF risk or unsafe file download | Allowlist host, scheme, size, and timeout |
| Holding many Base64 images in RAM | Increased memory pressure | Enforce size limits and store in object storage |
| Retrying all image generation errors | Duplicate images created and increased cost | Conditional retry, idempotency, and job status |
| Testing by comparing fixed image pixels | Flaky tests due to non-deterministic output | Verify format/metadata and evaluate against a rubric |

## 13. Image Generation Implementation Workflow

When building an image generation feature with Spring AI, you can follow this sequence:

1. Determine whether the use case is text-to-image or another image task.
2. Select a provider/model that supports the exact capability needed.
3. Configure API keys, endpoints, and models via secure configuration mechanisms.
4. Design the application request contract and allowed options presets.
5. Validate prompts, user permissions, and content policies.
6. Create `ImagePrompt` and call `ImageModel` through an injected service.
7. Inspect `ImageResponse`, result count, and actual output format.
8. Download or decode the image with size limits, then save to an appropriate media store.
9. Return a controlled media ID/URL to the frontend.
10. Monitor latency, errors, image count, and cost; configure quotas and retry policies.
11. Run unit, integration, and image quality tests on representative cases.

## Conclusion

`ImageModel` is Spring AI's abstraction for image generation tasks. The application builds an `ImagePrompt`, attaches appropriate `ImageOptions` if needed, invokes the model, and receives an `ImageResponse` containing the generated image results. This abstraction reduces coupling to provider-specific APIs, though actual capabilities still depend on the model, adapter, and version in use.

Distinguish text-to-image from image understanding and image editing; choose providers based on truly needed capabilities; limit options, quantity, cost, and concurrency; handle URLs/Base64 safely; and validate outputs before storing or distributing them. A successful API-level image generation is only the first step — the application must still ensure the image meets product quality, usage rights, and content policy requirements.
