# Calling the Model and Reading ImageResponse

To generate images in Spring AI, the application sends an `ImagePrompt` to `ImageModel` and receives an `ImageResponse`. The prompt describes the image to create; image options specify parameters supported by the model/provider, such as model ID, dimensions, or image count. The response contains one or more image generation results (`ImageGeneration`), each having an image output and corresponding metadata if provided by the provider.

The basic flow is concise, but the application needs to handle many details after calling the model: whether the response contains results, whether the image is returned as a URL or Base64, whether metadata is available, whether the URL expires, whether the binary data is valid, and where the image should be stored. Receiving an `ImageResponse` should not be treated as proof that the image is ready to publish or use in business workflows.

## 1. Image Generation Flow in Spring AI

Spring AI provides the `ImageModel` abstraction for image creation tasks. The application builds an `ImagePrompt`, invokes the model, and reads `ImageResponse`:

```mermaid
sequenceDiagram
    participant App as Spring Boot Service
    participant Model as ImageModel
    participant Provider as Image Provider
    App->>App: Create ImagePrompt and options
    App->>Model: call(ImagePrompt)
    Model->>Provider: Image generation request
    Provider-->>Model: URL or image data
    Model-->>App: ImageResponse
    App->>App: Validate ImageGeneration and Image output
    App->>App: Store image / metadata / status
```

Key types:

| Type | Role |
|---|---|
| `ImageModel` | Abstraction for calling the image generation model |
| `ImagePrompt` | Image description prompt, optionally carrying image options |
| `ImageOptions` | Common options supported by the API |
| Provider-specific options | Options specific to a provider/model |
| `ImageResponse` | Overall response of the image generation call |
| `ImageGeneration` | A single generated image result in the response |
| `Image` | Image output, typically containing a URL or Base64 data depending on the provider |

This flow differs from image understanding. For image understanding, the application typically sends a `UserMessage` containing `Media` to a chat model and receives a `ChatResponse`. For image generation, the application sends an `ImagePrompt` to `ImageModel` and receives an `ImageResponse`.

## 2. Configuring and Injecting ImageModel

Typically, the provider starter and Spring Boot properties create the appropriate `ImageModel` bean. A service can inject this abstraction:

```java
@Service
class ImageGenerationService {
    private final ImageModel imageModel;

    ImageGenerationService(ImageModel imageModel) {
        this.imageModel = imageModel;
    }
}
```

Starter names, property prefixes, credentials, model IDs, and options depend on the provider. Do not assume every provider supports image generation or uses the same configuration structure. Before creating beans, verify:

- The starter for the image generation provider has been added and is compatible with your Spring AI version.
- API keys/credentials are supplied via environment variables or a secret manager.
- The model ID and endpoint support image generation.
- The account's region, quota, and access permissions meet requirements.
- The intended options are supported by the model.

If the application has multiple providers or multiple image generation models, create separate beans/clients with qualifiers or a factory that selects from an allowlist. Never let user requests directly pass class names, endpoints, or credentials to select a model.

## 3. Creating ImagePrompt and Calling the Model

For simple tasks, a prompt can be created from just a description:

```java
ImagePrompt prompt = new ImagePrompt(
        "Product photo of an ivory ceramic vase on a bright studio background, " +
        "soft lighting, three-quarter angle, minimalist composition."
);

ImageResponse response = imageModel.call(prompt);
```

`ImageModel.call(ImagePrompt)` is a synchronous call: the service waits for the provider to return a response before continuing. If the provider takes a long time to generate an image, the application's HTTP request may wait for an extended period. For time-consuming or background-capable tasks, consider placing requests on a job queue, returning a job ID to the client, and providing a status endpoint.

The prompt should describe the subject, setting, composition, viewpoint, lighting, colors, materials, and style. If certain elements must not appear, state them clearly, and only use a negative prompt when the provider/model supports the corresponding parameter. Text prompts do not guarantee strict adherence by the model; generated images must be inspected afterward.

## 4. Configuring ImageOptions

`ImageOptions` represents common options for an image model. Common fields may include:

- Model ID.
- Width and height.
- Number of images to generate.
- Quality or output format.
- Style, seed, or custom parameters if supported by the model.

Not all models support these fields or the same value ranges. Generic `ImageOptions` and provider-specific options may differ. The following example illustrates builder-style configuration for certain implementations; verify exact class and method names against your starter/version:

```java
OpenAiImageOptions options = OpenAiImageOptions.builder()
        .withModel("dall-e-3")
        .withWidth(1024)
        .withHeight(1024)
        .withN(1)
        .build();

ImagePrompt prompt = new ImagePrompt(
        "Illustration of a modern desk lamp on a neutral background.",
        options
);

ImageResponse response = imageModel.call(prompt);
```

This example uses OpenAI provider-specific options for illustration. For other providers, use the corresponding options class; do not simply swap the provider name in the class and keep methods unchanged without checking documentation. Some models restrict dimensions to fixed values, cap image counts, or ignore unsupported options.

### 4.1. Choosing Options by Purpose

| Option | Impact | What to Check |
|---|---|---|
| Model ID | Selects image generation model | Does the model exist and is it enabled for the account/region? |
| Width/height | Image dimensions | Are they within supported dimensions and quota? |
| N | Result count | Does the provider support multiple images in one request? |
| Quality | Quality or cost tier | Names and value domains may be provider-specific |
| Style | Aesthetic direction | Does the model support that style? |
| Seed | May help approximate reproducibility on some models | Does not guarantee identical output across versions/infrastructure |

Only set the options the application actually needs. Dimensions and image count directly impact latency, storage size, and cost. Enforce limits on the backend rather than trusting client-submitted values.

## 5. Reading ImageResponse and ImageGeneration Results

After calling the model, check the response before accessing the output:

```java
ImageResponse response = imageModel.call(prompt);

if (response == null || response.getResults() == null || response.getResults().isEmpty()) {
    throw new IllegalStateException("Image model returned no results");
}

for (ImageGeneration generation : response.getResults()) {
    Image output = generation.getOutput();
    if (output == null) {
        continue;
    }

    String imageUrl = output.getUrl();
    String imageBase64 = output.getB64Json();
    // Handle according to the actual output format returned by the provider.
}
```

`getResults()`, `getOutput()`, `getUrl()`, and `getB64Json()` are common accessors in the Spring AI API; verify the exact types and signatures for your project's version. Do not assume the response always has at least one generation or that every generation has a valid output.

Some APIs also provide `getResult()` to get a representative generation, usually the first result. If requesting `N` images, read the `getResults()` list and check the actual count rather than taking only one result.

### 5.1. One Generation Is Not One Request

A single request can return multiple generations. Each generation has its own output and metadata. The application should store the relationship between the request/job and each resulting image, including order or index if needed. Avoid overwriting images simply because they came from the same call.

### 5.2. Missing Output Is Not Always the Same Type of Error

An empty response can happen because the provider returned incomplete results, the adapter failed to map the data, or the model rejected the request. Log the error category and request ID if available; avoid fabricating an empty image or returning a success status merely because the call did not throw an exception.

## 6. Reading Response and Generation Metadata

`ImageResponse` may carry overall metadata; `ImageGeneration` may carry per-result metadata. Provided details depend on the provider, such as model ID, processing time, revised prompt, seed, or usage information if supported by the API.

Example of reading overall metadata:

```java
ImageResponse response = imageModel.call(prompt);
ImageResponseMetadata metadata = response.getMetadata();

if (metadata != null) {
    String model = metadata.getModel();
    // Read additional fields if provided by the current implementation.
}
```

Specific interface/accessor names and fields may vary by version. Check the provider API in use and handle missing metadata. Do not assume `ImageResponseMetadata` contains usage like `ChatResponseMetadata`; the two response types serve different tasks.

Metadata is useful for traceability and evaluation, but does not replace inspecting the image. If the provider returns a revised prompt, you can save it alongside the result to see how the model interpreted the prompt. Do not store credentials or sensitive data in metadata.

## 7. Handling Images Returned as URLs

A provider may return a URL pointing to the generated image. The URL may be temporary, signed, expiring, or require access credentials. If the application needs to retain the image long-term, download it to the system's object storage through a controlled workflow.

Recommended steps:

1. Verify the URL scheme and host belong to an allowed source.
2. Require HTTPS if mandated by the provider and supported by the environment.
3. Do not fetch arbitrary user-provided URLs; prevent SSRF and internal network access.
4. Limit download timeout, redirect count, and response size.
5. Check the HTTP status code, actual MIME type, and file content signature.
6. Store the file in object storage with appropriate access permissions.
7. Save the storage key, content type, size, and required metadata in the database.

Do not treat provider URLs as permanent public URLs. Also avoid returning sensitive URLs directly to users if they contain tokens or expiring signatures; instead, generate expiring access URLs from your application's storage.

## 8. Handling Images Returned as Base64

Some providers return image content as Base64. Decode it into a byte array and validate size and format before saving.

```java
String base64 = image.getB64Json();
if (base64 == null || base64.isBlank()) {
    throw new IllegalStateException("Response contains no Base64 image data");
}

byte[] imageBytes = Base64.getDecoder().decode(base64);
if (imageBytes.length == 0 || imageBytes.length > MAX_IMAGE_BYTES) {
    throw new IllegalArgumentException("Invalid image size");
}
```

`MAX_IMAGE_BYTES` is an application-defined limit. In production code, validate string length before decoding to avoid excessive memory allocation; catch `IllegalArgumentException` for malformed Base64 and verify the file signature rather than relying solely on MIME type or filename.

Base64 makes data larger than binary and should not be logged. If a provider returns a data URI with a prefix, strip the exact Base64 portion per the documented format before decoding; do not trim strings arbitrarily.

## 9. Storing Images and Metadata Across the Application Lifecycle

A storage model typically separates files and metadata:

| Component | Data |
|---|---|
| Object storage | Raw image bytes, verified format |
| Database | Image ID, owner, storage key, MIME type, size, creation timestamp |
| Generation job | Prompt version, model/provider, sanitized options, status, and errors |
| Audit record | Requester, permissions, timestamp, approval action if applicable |

It is unnecessary to store the full prompt if it contains sensitive data; you can store a prompt ID/version and sanitized metadata. Set consistent retention, deletion workflows, and access permissions. If an image has not yet been approved, mark its status such as `PENDING_REVIEW` and do not display it publicly.

## 10. Handling Errors When Calling ImageModel

Common errors:

| Error Category | Examples | Remediation |
|---|---|---|
| Configuration | Missing credentials, wrong endpoint, or model ID | Fix configuration; do not retry continuously |
| Capability | Model does not support image generation or requested option | Select an appropriate model or omit option per policy |
| Input | Blank prompt, invalid dimensions/count | Validate before calling |
| Provider policy | Prompt rejected | Display an appropriate message; request content adjustment |
| Quota/rate limit | Quota exhausted or too many requests | Enforce limits and backoff per provider guidance |
| Network/service | Timeout, connection error, or 5xx | Bounded retry if the request can be safely re-executed |
| Response | No generation or invalid output | Mark as failed; do not save empty image |
| Storage | URL download, decode, or upload failed | Keep job in a recoverable state; avoid creating unnecessary new generation requests |

Retrying image generation can produce a different image and incur additional cost. Never retry infinitely. For requests that may already have been processed by the provider when the client timed out, record an unknown state and use a request ID/idempotency key if supported by the provider before resending.

## 11. Designing APIs and Asynchronous Jobs

Image generation can take longer than a typical request. For short tasks, a controller can call the service synchronously. For long tasks, create a job:

1. Client submits request and receives a `jobId`.
2. Backend authenticates the user and validates prompt, options, and quota.
3. Job worker calls `ImageModel`.
4. Worker validates `ImageResponse` and stores output and metadata.
5. Job transitions to `COMPLETED`, `FAILED`, or `REVIEW_REQUIRED`.
6. Client polls status or receives a notification upon completion.

```mermaid
flowchart TD
    A[POST /image-jobs] --> B[Validate prompt, options, quota]
    B --> C[Create PENDING job]
    C --> D[Return jobId]
    C --> E[Worker calls ImageModel]
    E --> F{ImageResponse valid?}
    F -->|Yes| G[Validate and store image]
    G --> H[COMPLETED or REVIEW_REQUIRED]
    F -->|No| I[FAILED and log sanitized error]
    H --> J[GET /image-jobs/{id}]
    I --> J
```

This design allows bounding concurrency, applying policy-based retries, tracking progress, and avoiding holding HTTP connections open too long. You do not need to deploy a queue if the application only handles very brief tasks at low load; decide based on latency, quota, and UX requirements.

## 12. Checking Image Quality Before Use

After receiving output, the application should verify:

- Is actual image data present?
- Are the format, MIME type, and size valid?
- Do pixel dimensions match the request?
- Can the image be opened/decoded?
- Are there prohibited elements or sensitive information?
- Does it meet the brief on subject, composition, colors, and style?
- Does it require human review before public release?

Technical checks like file signature, dimensions, and decoding do not assess semantic quality. For images used in marketing, commerce, or public content, dedicated evaluation criteria and an approval workflow are needed.

Image generation is non-deterministic. Two calls with the same prompt can yield different results; models/providers can also evolve over time. Do not use byte equality to evaluate generated images. You can compare technical metadata, visual rubrics, or human review.

## 13. Security, Usage Rights, and Cost

Generated images may depict content related to brands, real people, or intellectual property. Before putting an image into production:

- Verify usage rights for prompts, reference images, and input assets.
- Comply with content policies and provider terms.
- Check for trademarks, logos, personal likenesses, and potentially misleading content.
- Do not publish images prior to review if required by business rules.
- Limit image count, dimensions, models, and frequency per user/tenant.
- Monitor cost, quota, and processing time per model.
- Do not log credentials, Base64 data, or private URLs.

Do not let clients set `N`, dimensions, or model ID without limits. The backend needs allowlists and hard caps; frontend validation alone is insufficient to protect quotas.

## 14. Testing ImageModel and ImageResponse

Separate testing into layers:

1. **Service unit tests:** mock `ImageModel` to return a simulated `ImageResponse`; verify the service handles outputs correctly.
2. **Response mapping tests:** test single generation, multiple generations, URL output, Base64 output, and missing output.
3. **Options tests:** verify model ID, width/height, N, and custom options are constructed per configuration.
4. **Validation tests:** blank prompts, out-of-bounds options, empty responses, malformed Base64, mismatched MIME types, and oversized files.
5. **Persistence tests:** image upload, metadata persistence, upload failures, and job retries.
6. **Integration tests:** controlled calls to a real provider to verify model ID, credentials, endpoint, and response format.
7. **Quality evaluation:** evaluate images against a brief using a rubric or human reviewer.

Unit tests require no API key or network. Integration tests should use a dedicated profile, capped quota, and safe prompts. Do not run costly image generations on every default build.

## 15. Hands-on Exercise: Generating and Storing Product Images

Build an API that generates illustrative images for a product:

1. Create a request DTO containing prompt, dimensions, and image count; do not accept endpoints or credentials from the client.
2. Authenticate the user and check permissions and quota.
3. Map the request to an `ImagePrompt` with valid provider options.
4. Call `ImageModel.call(...)` and verify `ImageResponse` is non-empty.
5. Iterate through `ImageGeneration` items, extracting URL or Base64 output depending on the provider.
6. Download/decode the output with timeout and size limits; verify the file signature.
7. Save the file to object storage, and persist metadata and generation status in the database.
8. Flag the image for review if it will be used publicly.
9. Write unit tests for URL/Base64 responses, multiple generations, provider errors, and storage errors.
10. Run controlled integration tests and evaluate image quality against the brief.

The exercise is complete when the application properly calls the image generation abstraction, reads `ImageResponse`, handles multiple output formats, stores images securely, and tracks errors alongside cost.

## 16. Self-Assessment Checklist

- [ ] I understand the roles of `ImageModel`, `ImagePrompt`, `ImageOptions`, and `ImageResponse`.
- [ ] I know how to configure and inject `ImageModel` from a provider starter.
- [ ] I craft image prompts and options suited to the model.
- [ ] I validate the response, generation list, and null/empty outputs.
- [ ] I read URL or Base64 according to the actual format returned by the provider.
- [ ] I read metadata when available and do not assume all providers expose the same fields.
- [ ] I safely download URLs, decode Base64 with bounds, and verify image formats.
- [ ] I store files and metadata with clear lifecycle access controls and retention.
- [ ] I handle timeouts, quotas, error responses, and bounded retries.
- [ ] I have separate unit tests, integration tests, and quality evaluations.
- [ ] I enforce cost controls, usage rights, and approval before publishing images.

Once this checklist is complete, you can call image generation models via Spring AI, read and validate `ImageResponse`, store outputs in the format returned by the provider, and integrate image generation into Spring Boot applications with clear operational boundaries.
