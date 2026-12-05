# Options for Count, Dimensions, Quality, and Format When Supported

When integrating image generation into a Spring Boot application, a prompt only describes the desired content. The application may also need to decide how many images are generated, the output dimensions, quality, and how image data is delivered. Spring AI represents these settings via `ImageOptions`, `ImagePrompt`, and provider-specific implementations such as `OpenAiImageOptions`.

Options do not always share the same meaning or value domains across models. One model may only permit a fixed set of dimensions, cap the number of images per request, or not support a particular response format. Therefore, the application must choose options based on the actual model/provider and validate the results before storing or distributing images.

## 1. Key Components of the Image Generation API

Spring AI provides a dedicated abstraction for image generation:

| Component | Role |
| --- | --- |
| `ImageModel` | Abstraction that executes the image generation request to the provider |
| `ImagePrompt` | Carries the prompt content and options for a single image generation call |
| `ImageOptions` | Common contract for options such as model, count, width, height, and response format |
| `OpenAiImageOptions` | Specialized options for the OpenAI integration, which may contain additional parameters specific to that API |
| `ImageResponse` | Response containing generations and related information |
| `Image` | Represents an output image, which may contain a URL or encoded image data depending on the response format |

Basic flow:

```mermaid
flowchart TD
    A[Use case selects configuration] --> B[Create ImageOptions]
    A --> C[Write image description prompt]
    B --> D[ImagePrompt: prompt + options]
    C --> D
    D --> E[ImageModel.call]
    E --> F[Provider and image generation model]
    F --> G[ImageResponse]
    G --> H[Verify image count and data]
    H --> I[Store or distribute images]
```

`ImageModel` is typically auto-configured when the application adds the provider starter and configures valid credentials. If the application uses multiple providers or models, create and inject the appropriate bean per use case, such as one image model for product photos and another model for illustrations.

## 2. Creating an ImagePrompt with Per-Request Options

With the OpenAI integration, you can build `OpenAiImageOptions` and pass it into `ImagePrompt`. The following example illustrates common options in APIs that support them:

```java
import org.springframework.ai.image.ImageOptions;
import org.springframework.ai.image.ImagePrompt;
import org.springframework.ai.image.ImageResponse;
import org.springframework.ai.openai.OpenAiImageOptions;

ImageOptions options = OpenAiImageOptions.builder()
        .withModel("dall-e-3")
        .withN(1)
        .withWidth(1024)
        .withHeight(1024)
        .withQuality("hd")
        .withResponseFormat("url")
        .build();

ImagePrompt imagePrompt = new ImagePrompt(
        "A clean editorial illustration of a small indoor herb garden, soft natural light",
        options
);

ImageResponse response = imageModel.call(imagePrompt);
```

Builder method names and model IDs may vary across Spring AI/provider versions. Check the API reference for the exact starter in use. This example illustrates how to attach options to a single call; it does not assert that all OpenAI models accept the same count, dimensions, or quality.

Options are attached to `ImagePrompt`, so each request can use its own configuration. There is no need to mutate shared configuration state on `ImageModel` before each request.

## 3. Choosing the Number of Images with n

The image count option is commonly represented by `n`: the number of images the application asks the provider to generate in a single request.

Example:

```java
ImageOptions options = OpenAiImageOptions.builder()
        .withN(3)
        .withWidth(1024)
        .withHeight(1024)
        .build();
```

If the provider/model supports `n = 3`, the response may contain multiple generations. The application needs to read the result list rather than only taking the first image:

```java
var images = response.getResults().stream()
        .map(generation -> generation.getOutput())
        .toList();

if (images.size() != 3) {
    // Record the actual count and apply the use case policy.
}
```

Do not assume `n` has the same limit across all models. Some models/APIs only allow one image per request; others allow multiple images with an upper limit. Also note that requesting multiple images usually increases cost and processing time. If a large quantity is needed, you may need to split it into multiple requests within provider limits.

When splitting requests, control concurrency and total budget. Do not send too many concurrent requests just to produce the required image count, as that can hit rate limits or quotas.

## 4. Choosing Dimensions with width and height

Image dimensions are typically expressed as `width` and `height` in pixels. The ratio between the two values determines a square, landscape, or portrait frame:

| Orientation | Illustrative Dimensions | Common Scenarios |
| --- | --- | --- |
| Square | 1024 × 1024 | Product photos, avatars, general illustrations |
| Landscape | 1536 × 1024 | Banners, cover images, article illustrations |
| Portrait | 1024 × 1536 | Posters, story images, document covers |

The numbers above only illustrate aspect ratios and are not a list of dimensions supported by every model. A provider may require a fixed set of sizes, cap total pixels, or only accept a few ratios. Some APIs use a string `size` field instead of separate `width` and `height` fields; the provider integration maps them according to its own contract.

Example setting square dimensions:

```java
ImageOptions options = OpenAiImageOptions.builder()
        .withWidth(1024)
        .withHeight(1024)
        .build();
```

Do not pass arbitrary dimensions expecting the provider to resize automatically. If the requested dimensions are invalid, the API may reject the request. Check the model, pick a supported size, and perform resize/crop on the backend if the UI requires different dimensions.

Generation dimensions should also fit where the image is used. Thumbnails can be produced from the original image via an image processing pipeline; there is no need to ask the model to generate multiple low-resolution versions if doing so increases cost.

## 5. Choosing Image Quality

Some APIs offer a quality option such as `standard` or `hd`, or other quality levels depending on the model. Quality can affect detail level, generation time, and cost.

Example with an API that supports the `hd` value:

```java
ImageOptions options = OpenAiImageOptions.builder()
        .withQuality("hd")
        .build();
```

Do not treat `hd` as a universal standard value. Other providers may use levels such as `low`, `medium`, `high`, or have no quality parameter at all. Even within the same provider, different models may support different value sets.

Choose quality based on purpose:

- **Previews:** prioritize latency and cost; use lower or default levels if supported by the model.
- **Product photos or published content:** assess the needed level of detail and select an appropriate quality.
- **Images with small text or critical details:** check readability and clarity; high quality does not guarantee text is rendered accurately.
- **Generating multiple variations:** consider using an economical level to select concepts first, then regenerating the final version at higher quality if the provider supports it.

Model-generated image quality is not the same as resolution. An image with more pixels does not necessarily have accurate details or correct content. Evaluate against product criteria rather than relying solely on the quality label.

## 6. Distinguishing Response Format from Image File Format

The word "format" can refer to two different layers:

1. **Response format:** how the API returns image data to the application, e.g. a URL or a Base64/JSON string.
2. **Image file format:** the actual encoding format of the image file, e.g. PNG, JPEG, or WebP.

In some OpenAI APIs, `response_format` can accept `url` or `b64_json`:

```java
ImageOptions urlOptions = OpenAiImageOptions.builder()
        .withResponseFormat("url")
        .build();

ImageOptions base64Options = OpenAiImageOptions.builder()
        .withResponseFormat("b64_json")
        .build();
```

This selects how the image is delivered in the response, and does not automatically mean selecting PNG or JPEG. The actual file format depends on the model and API. Some models/providers expose a dedicated field or endpoint to select encoding; others do not allow customization.

### Receiving Images via URL

When the response contains a URL, the application can download the image into storage it manages. Provider-returned URLs may only remain valid for a limited time. Do not use temporary URLs as permanent storage paths or return them to users if the application needs to enforce access control.

Common workflow:

1. Read the URL from `Image`.
2. Validate the host against the provider and allowlist policy.
3. Download the data within a timeout, checking HTTP status and size.
4. Verify the actual content is a valid image.
5. Save to object storage or the application's file store.
6. Serve via an application-managed URL with appropriate access controls or expiration.

Do not download arbitrary user-supplied URLs in this same flow. If the backend fetches URLs, enforce host allowlisting and SSRF protection.

### Receiving Images as Base64

With `b64_json`, the response can contain Base64 data. The application decodes it into bytes and validates it before saving:

```java
import java.util.Base64;

var generatedImage = response.getResult().getOutput();
String encoded = generatedImage.getB64Json();

byte[] imageBytes = Base64.getDecoder().decode(encoded);
// Check size and file signature before saving imageBytes.
```

Base64 increases payload size compared to raw bytes and can make JSON responses very large. Avoid logging Base64 strings or keeping multiple copies in memory. If the application only needs to store the image, decode and stream it straight into storage after validation.

## 7. Reading Generated Images in ImageResponse

`ImageResponse` can contain multiple generations. Each generation provides an `Image` output:

```java
import org.springframework.ai.image.Image;
import org.springframework.ai.image.ImageResponse;
import java.util.List;

ImageResponse response = imageModel.call(imagePrompt);

List<Image> generatedImages = response.getResults().stream()
        .map(generation -> generation.getOutput())
        .toList();

for (Image image : generatedImages) {
    String url = image.getUrl();
    String base64 = image.getB64Json();
    // Depending on response format, typically only one of the two fields is populated.
}
```

If the use case only requests one image, you can read the first generation after confirming the list is non-empty. If multiple images are requested, check the actual count and handle cases where fewer than expected are returned.

Some providers may return a revised prompt or other metadata. If the API provides a revised prompt, you can store it for traceability, but do not treat it as proof that the image fully complied with the request.

## 8. Organizing Options by Use Case

Applications often have multiple image generation needs. Do not scatter arbitrary model, dimension, and quality values across controllers. You can define policies by use case:

| Use Case | Count | Dimensions | Quality | Response Format |
| --- | --- | --- | --- | --- |
| Preview thumbnail | Few images | Small supported size | Economical or default | URL or Base64 depending on pipeline |
| Product photo | One or a few images | Matching catalog aspect ratio | Quality-verified level | Usually saved to application storage |
| Article banner | One image | Supported landscape frame | Level suited for published content | URL or Base64 depending on provider |
| Creative brainstorming | Multiple variations if API allows | Same aspect ratio for comparison | Can prioritize speed/cost | Depends on review pipeline |

You can write a factory that constructs options by task type. Model values and limits must be managed in controlled configuration, never accepted directly from external requests.

```java
ImageOptions optionsForPreview() {
    return OpenAiImageOptions.builder()
            .withModel("dall-e-3")
            .withN(1)
            .withWidth(1024)
            .withHeight(1024)
            .withQuality("standard")
            .withResponseFormat("url")
            .build();
}
```

This is an illustrative configuration for a model/API that supports these values. Check the actual model and adjust according to the capabilities of your provider version. If the model does not support the chosen `n`, `quality`, or `response_format`, the factory should select a tested fallback configuration or reject the use case.

## 9. Provider and Model Limitations

There is no single universal rule set across all image models. Before implementing, build a capability matrix for each target:

| Property | Questions to Verify |
| --- | --- |
| Count (`n`) | Are multiple images supported? What is the maximum? Does a model accept only one image per request? |
| Dimensions | Are arbitrary width/height accepted or only fixed size pairs? Are there aspect ratio or total pixel limits? |
| Quality | Is there a quality field? Which values are accepted? Does it affect price and latency? |
| Response format | Returns URL, Base64, or both? How long do URLs last? Are there payload limits? |
| File encoding | What is the actual output image format? Is there an option to select PNG/JPEG/WebP? |
| Prompt | Are there length limits, negative prompt support, style, or provider-specific parameters? |
| Operations | What are the rate limits, quotas, processing regions, timeouts, and data retention policies? |

The capability matrix should be re-verified whenever changing model ID, deployment, provider, or starter version. Code compiling cleanly does not prove the target API supports all options.

## 10. Validating and Storing Output Images

Model-generated images are still untrusted data that must be validated. Before using them, the backend should:

- Verify the response contains non-empty generations and outputs.
- Confirm the actual image count fits the use case.
- Check URL or Base64 according to the selected response format.
- Verify actual bytes, MIME type, file size, and image format.
- Enforce file size limits and handle decoding errors.
- Scan content or apply moderation if required by product workflows.
- Verify usage rights and storage/distribution terms per organizational policy.
- Persist metadata such as model, options, prompt version, and generation timestamp for traceability.

Do not name files solely based on the prompt or trust a provider URL as a permanent resource. Use application-generated IDs, store images in managed storage, and distribute them with appropriate access controls.

## 11. Impact on Cost and Performance

Count, dimensions, and quality usually impact resource consumption directly:

- Increasing `n` can increase billable images and total wait time.
- Larger dimensions or high detail levels may carry higher pricing tiers.
- High quality may increase generation time or cost depending on provider policy.
- Base64 increases network response size and memory footprint.
- High concurrent requests can increase rate-limit errors, timeouts, and storage pressure.

Set per-user/tenant budgets, cap count and dimensions, and configure timeouts, concurrency limits, and quotas. Record usage/cost based on provider-reported information; if the provider does not return detailed usage data, use official billing records for reconciliation rather than inferring exact figures solely from image count.

## 12. Handling Configuration Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Provider rejects `n` | Model does not support the requested count | Lower count or choose a supporting model; do not retry the same invalid request |
| Invalid dimensions | Width/height or size outside supported set | Pick a valid dimension pair from model docs |
| Quality rejected | Quality value not supported by model | Omit option or use a valid value |
| Response missing URL | Base64 was selected or provider returns another format | Read the corresponding field and check actual response format |
| Base64 fails to decode | Corrupted/truncated response or invalid Base64 data | Mark response as failed and do not save file |
| URL expired | URL has a short lifespan | Download and save to application storage immediately upon receipt |
| Image not in expected format | Provider/model returned a different encoding or inaccurate metadata | Inspect raw bytes and convert via an image library if needed |

Distinguish configuration errors from transient errors. A model not supporting a given size or quality is a request error; retrying without changing options will keep failing. For timeouts or transient network errors, bounded retries can be used, keeping in mind that generation costs may already have been incurred at the provider.

## 13. Testing Image Generation Options

Unit tests can verify that the factory builds the right options per use case and that the service handles `ImageResponse` properly. Calling a real provider is unnecessary for every case.

Cases to test:

1. `n` is bounded by capabilities and application policy.
2. Width/height only accept permitted dimension pairs.
3. Quality and response format are chosen according to the model.
4. Responses with a single image or multiple images are parsed accurately.
5. URL and Base64 responses are handled via their separate branches.
6. Expired URLs, invalid Base64, empty outputs, and invalid file formats are caught.
7. Options rejected by the provider are not retried infinitely.
8. Cost and concurrency stay within budget.

Integration tests against a real provider should use test-environment credentials, a confirmed supported model, and a capped image count to control cost. Visual quality should be evaluated using a use-case-appropriate rubric, not just checking that the request succeeded.

## 14. Self-Check

1. Which components does `ImagePrompt` combine in a single image generation call?
2. What does the `n` option mean and why can't you assume every model supports the same limit?
3. How do width and height affect aspect ratio and request constraints?
4. Why is quality not synonymous with resolution?
5. Distinguish `response_format` URL/Base64 from PNG/JPEG/WebP file formats.
6. When a provider returns a temporary URL, how should the application handle it for long-term storage?
7. What checks must be performed before distributing a model-generated image?

Options for count, dimensions, quality, and format help tailor image generation results to product requirements. Attach options to each `ImagePrompt`, verify model/provider capabilities, validate `ImageResponse`, and store images in application-managed storage. Never assume an option is supported identically across all models.
