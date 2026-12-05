# Receiving Images as URLs or Provider-Encoded Data

## Lesson Objectives

After this lesson, you will be able to:

- Explain the two common ways image generation services return results: an image URL or encoded image data.
- Read `ImageResponse`, `ImageGeneration`, and `Image` in Spring AI.
- Extract the URL or Base64 string from an image result and understand the limitations of each form.
- Choose the image delivery method suited to how your application displays, stores, and distributes images.
- Validate MIME type, size, URL origin, and binary data before use.
- Handle multiple images, incomplete responses, expired URLs, and image download failures.

## Two Ways Providers Can Return Images

When an application asks a model to generate an image, the result is not necessarily an image file downloaded straight to the server. Depending on the provider, model, and request options, the response may contain:

- **Image URL:** an address to download or display an image hosted by the provider.
- **Encoded data:** image content represented as Base64 in the response, commonly in a field such as `b64_json`.

Both approaches share the goal of delivering the generated image, but how the application receives and manages them differs. A URL is often convenient when quick display or forwarding a reference is needed. Base64 is useful when receiving the data directly for server-side validation, storage, or processing.

Not every provider supports both formats. Some providers only return URLs, others return encoded data, and some APIs let you select the response format. Availability also depends on the model, API version, and Spring AI adapter in use.

## Image Generation Flow in Spring AI

Spring AI provides abstractions for image generation tasks. Common types include:

| Type | Role |
|---|---|
| `ImageModel` | Abstraction that invokes the image generation model. |
| `ImagePrompt` | Holds the prompt and options for the image generation request. |
| `ImageOptions` | Represents common options such as model, count, or dimensions when supported. |
| `ImageResponse` | Response from the image model, which may contain one or more generations. |
| `ImageGeneration` | A single generated image result within the response. |
| `Image` | Image content or reference, such as URL, Base64, and metadata. |

Overview flow:

```mermaid
sequenceDiagram
    participant A as Spring Boot Service
    participant S as Spring AI ImageModel
    participant P as Image Provider
    A->>S: call(ImagePrompt)
    S->>P: Send prompt and options
    P-->>S: URL or encoded image data
    S-->>A: ImageResponse
    A->>A: Read Image and validate result
    A-->>A: Display, download, or store image per policy
```

Spring AI standardizes the response shape at the abstraction level. The actual data is mapped by the provider adapter from the provider's API. Therefore, the application should check which values are actually present in `Image` instead of assuming every response includes a URL or Base64.

## Calling `ImageModel` and Reading `ImageResponse`

Basic example:

```java
ImageResponse response = imageModel.call(
    new ImagePrompt("A watercolor illustration of a small bookstore on a rainy street")
);

ImageGeneration generation = response.getResult();
Image image = generation.getOutput();
```

`ImageModel.call(...)` executes the image generation request. `ImageResponse.getResult()` accesses the first generation; `getOutput()` returns the corresponding `Image` object. When the application requests only one image, this is usually the shortest path.

In production applications, validate the response and generation before reading the output:

```java
if (response == null || response.getResults() == null || response.getResults().isEmpty()) {
    throw new ImageGenerationException("Provider returned no images");
}

ImageGeneration generation = response.getResult();
if (generation == null || generation.getOutput() == null) {
    throw new ImageGenerationException("Generation contains no image data");
}

Image image = generation.getOutput();
```

`ImageGenerationException` is an application-defined exception. Depending on the Spring AI version, constructors and how generation lists are represented may differ; check the API of the release your project uses.

## Receiving Images as URLs

When the provider returns a URL, Spring AI typically exposes it via `Image.getUrl()`:

```java
String imageUrl = image.getUrl();

if (imageUrl == null || imageUrl.isBlank()) {
    throw new ImageGenerationException("Response contains no image URL");
}
```

A URL is a reference to the image. The application can:

- Return the URL to the frontend for display.
- Use the URL in a UI component or preview page.
- Download the image to the server to save into object storage.
- Pass the image to a downstream processing service if that service is permitted to access the URL.

Internal API response example:

```java
public record GeneratedImageResponse(
    String imageUrl,
    String mimeType,
    Integer width,
    Integer height
) {}
```

```java
GeneratedImageResponse toResponse(Image image) {
    return new GeneratedImageResponse(
        image.getUrl(),
        image.getMimeType(),
        image.getWidth(),
        image.getHeight()
    );
}
```

Metadata such as MIME type, width, and height might not be returned by the provider. Keep these fields nullable or validate their values before use. Do not infer MIME type solely from the URL extension.

### Image URLs Can Be Temporary

URLs returned by a provider may be signed URLs or expiring URLs. The application should not assume the URL will remain valid forever or be accessible from every network.

If displaying immediately after generation, you can use the URL within the timeframe allowed by the provider. If the image needs to persist long-term, download and store it in application-controlled storage, then issue your own URL according to system access policies.

Do not store a temporary URL as a permanent image identifier if the provider can revoke or expire it. Also save generation metadata and the application's storage state.

## Receiving Images as Base64

Some APIs return image content as a Base64 string, typically mapped to `Image.getB64Json()` in Spring AI:

```java
String base64 = image.getB64Json();

if (base64 == null || base64.isBlank()) {
    throw new ImageGenerationException("Response contains no Base64 image data");
}
```

Base64 is a text representation of binary data. It is not directly an image file, nor is it necessarily a Data URL.

Distinguish the two forms:

```text
Raw Base64:
iVBORw0KGgoAAAANSUhEUgAA...

Data URL:
data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA...
```

If the Spring AI API returns `getB64Json()`, check the provider documentation to confirm whether the field holds raw Base64 or follows another convention. Do not prepend `data:image/png;base64,` before determining the actual MIME type.

### Decoding Base64 into byte[]

Java provides `Base64.Decoder` for decoding:

```java
byte[] imageBytes = Base64.getDecoder().decode(base64);
```

The `byte[]` can be written to a file, uploaded to object storage, or passed to an image processing library. Avoid logging Base64 strings directly because the content is very large and may contain sensitive data.

Example saving data to a temporary file:

```java
byte[] imageBytes = Base64.getDecoder().decode(base64);

Path output = Files.createTempFile("generated-image-", ".bin");
Files.write(output, imageBytes);
```

The `.bin` extension in this example is intentional because the actual format has not yet been verified. Only after checking the file signature and MIME type should the application choose the appropriate extension. In real applications, store in a managed temporary directory, enforce size limits, and delete files when no longer needed.

## Choosing URL or Base64?

| Criterion | URL | Base64 |
|---|---|---|
| API response size | Usually small because it only holds a reference. | Larger because binary data is text-encoded. |
| Direct display | Frontend can load the image from the URL if access is permitted. | Server or frontend must decode or create a Data URL/blob. |
| Long-term storage | Must be downloaded if the URL is temporary or not application-controlled. | Bytes can be stored directly after validation. |
| Server-side processing | Requires fetching the image over HTTP. | Data is already present for decoding. |
| Main risks | URL expiration, unintended access, or SSRF when server fetches URL. | Memory usage, large payloads, and spoofed MIME metadata. |
| Best suited for | Quick previews or when provider hosts temporary images. | Persisting images, inspecting bytes, or immediate server-side processing. |

Neither option is best in every scenario. Decide based on how your application displays, stores, and processes images, as well as the provider's response format capabilities.

## Requesting a Response Format from the Provider

Some providers allow the request to select how the image is returned, such as URL or Base64. Depending on the provider, this property may be named something like `response_format` with values such as `url` or `b64_json`.

In Spring AI, the specific option typically resides in the adapter's options class. Illustrative example with an adapter that supports choosing the response format:

```java
ImageOptions options = OpenAiImageOptions.builder()
    .withModel("<allowed-image-model-id>")
    .withN(1)
    .withWidth(1024)
    .withHeight(1024)
    .withResponseFormat("b64_json")
    .build();

ImagePrompt prompt = new ImagePrompt(
    "A clean editorial illustration of a Java developer's desk",
    options
);

ImageResponse response = imageModel.call(prompt);
```

This example follows the builder API of certain Spring AI OpenAI adapter versions. Builder method names, format values, model IDs, valid dimensions, and support vary by version/provider. Check the Javadoc and API documentation for the exact release you are using; do not copy OpenAI options onto another adapter.

If the provider does not support selecting a format, the application must handle whichever response format the provider actually returns. You cannot ask an adapter to produce a URL or Base64 if the provider's endpoint does not offer that capability.

## Handling Multiple Images in One Response

Some APIs support requesting multiple images in a single call. In that case, the response may include multiple generations:

```java
List<Image> images = response.getResults().stream()
    .map(ImageGeneration::getOutput)
    .filter(Objects::nonNull)
    .toList();
```

The actual number of images may be fewer than requested if the provider enforces limits or the response is incomplete. Inspect both the result list and each output. Do not assume `getResult()` represents all images.

If each image is stored separately, assign an internal ID to each result and save metadata such as prompt version, model, creation timestamp, MIME type, and storage location. Avoid using the prompt directly as a filename since prompts can be long or contain invalid characters.

## Validating Image Data Before Use

Do not blindly trust the URL, Base64, or MIME type fields provided by the response. Before storing or distributing an image, verify:

- Exactly one of the output formats expected by the application is present.
- Base64 decodes cleanly and does not exceed size limits.
- Leading bytes have a file signature matching an allowed format.
- Actual MIME type matches the content.
- Pixel dimensions and file size are within bounds.
- The image can be decoded by a safe image processing library.
- The URL scheme and host comply with the allowlist policy.

Example checking Base64 length before decoding:

```java
private static final int MAX_BASE64_CHARS = 12_000_000;
private static final int MAX_IMAGE_BYTES = 8_000_000;

byte[] decodeImage(String base64) {
    if (base64 == null || base64.isBlank()) {
        throw new ImageGenerationException("Missing image data");
    }
    if (base64.length() > MAX_BASE64_CHARS) {
        throw new ImageGenerationException("Image data exceeds limit");
    }

    byte[] bytes;
    try {
        bytes = Base64.getDecoder().decode(base64);
    } catch (IllegalArgumentException ex) {
        throw new ImageGenerationException("Invalid Base64", ex);
    }

    if (bytes.length == 0 || bytes.length > MAX_IMAGE_BYTES) {
        throw new ImageGenerationException("Invalid image size");
    }
    return bytes;
}
```

The thresholds above are examples and should be configured according to your use case and system limits. For large images, avoid creating multiple copies of `String`, `byte[]`, and buffers simultaneously, as this can significantly increase heap usage.

## Safety When Downloading Images from URLs

URLs in responses are external data. If the server downloads the URL itself, defend against Server-Side Request Forgery (SSRF). Never call `URL.openStream()` on an arbitrary URL without validation.

Measures to apply:

- Allow only the `https` scheme if the provider uses HTTPS.
- Allowlist the provider's hostname or domain whenever possible.
- Reject loopback, private network, link-local, cloud metadata, and internal addresses.
- Handle DNS and redirects safely; re-validate targets after each redirect or disable automatic redirects.
- Configure connection timeouts, read timeouts, download byte limits, and redirect limits.
- Never send application cookies, internal tokens, or authentication headers to untrusted hosts.
- Verify MIME type and file signature after downloading.
- Log the normalized host and request ID, not the full signed URL if it contains access tokens.

Even when only returning the URL to the frontend, consider access control and URL expiration. A signed URL can act as a bearer credential: anyone holding the URL can access it during its validity window. Do not log private URLs publicly or share them more broadly than necessary.

## Storing Images Long-Term in the Application

If an image must remain available after the provider's URL expires, store the image content in the application's object storage or file service. A common workflow:

1. Receive URL or Base64 from `Image`.
2. Obtain image bytes via safe URL download or Base64 decoding.
3. Validate size, format, and decodability.
4. Generate a random object name or internal ID.
5. Save bytes to object storage with the verified MIME type.
6. Persist metadata and user/task associations in the database.
7. Return an application-managed URL with access control or expiration.

Metadata example:

```java
public record StoredGeneratedImage(
    String imageId,
    String objectKey,
    String mimeType,
    long sizeBytes,
    Integer width,
    Integer height,
    String modelId,
    Instant createdAt
) {}
```

You do not need to store the full prompt alongside metadata if the prompt contains personal data or sensitive content. You can store a prompt version, request ID, or a redacted version per application policy.

## Handling Errors and Incomplete Responses

Cases to handle:

| Case | Handling |
|---|---|
| Response has no generations | Report generation failure or mark request as failed. |
| Generation has no output | Do not proceed to read URL/Base64; log invalid response. |
| URL present without Base64 | Use URL if permitted by use case and provider. |
| Base64 present without URL | Decode after checking limits. |
| Neither URL nor Base64 present | Return response format error. |
| URL expired or download failed | If eligible, re-invoke generation per policy; do not assume URLs can be refreshed. |
| Invalid Base64 or corrupted file | Reject storage, log error, and optionally request regeneration. |
| Provider timeout/rate limit | Bounded retry with backoff if the error may be transient. |

Never retry infinitely since image generation can incur significant costs. If a retry creates a new image, it is a new generation and not necessarily an exact recovery of the previous attempt. Use a request ID/idempotency key if supported by the provider and record every attempt.

## Testing Image Retrieval

Unit tests should use mock responses to verify:

1. Response with a valid URL.
2. Response with valid Base64.
3. Response containing both forms where the application picks the right one per policy.
4. Response with missing generation or output.
5. Malformed Base64 or oversized payload.
6. MIME type mismatching file signature.
7. Image exceeding byte size or pixel dimension limits.
8. URL not on allowlist, using HTTP, or pointing to internal networks.
9. Expired URL, disallowed redirect, or download timeout.
10. Multiple generations with some outputs missing.

Integration tests with a real provider should verify:

- Whether the provider returns a URL or Base64 according to the sent options.
- The adapter maps the response properly into `Image`.
- The model ID and dimensions are accepted.
- The URL is accessible within the expected window.
- Base64 decodes into an image format supported by the application.

Do not compare image bytes against a fixed file across runs because model outputs are non-deterministic. You can check format, dimensions, decodability, metadata, and content criteria using an appropriate evaluator.

## Key Takeaways

- Providers can return images as URLs or Base64 data; availability depends on the provider, model, and response format.
- Spring AI represents results via `ImageResponse`, `ImageGeneration`, and `Image`.
- `Image.getUrl()` retrieves the URL reference; `Image.getB64Json()` retrieves encoded data per the adapter's contract.
- Raw Base64 differs from a Data URL; determine the exact format before adding a MIME prefix.
- URLs may expire; for long-term retention, safely download the image and save it in application-controlled storage.
- Validate Base64, MIME type, file signature, size, and decodability before use.
- When the server fetches URLs, enforce allowlists, redirect controls, internal network blocking, and download limits to mitigate SSRF risks.
- Handle incomplete responses, provider errors, and bounded retries; do not assume every provider supports the same options.
