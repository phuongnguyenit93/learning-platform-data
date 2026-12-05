# Error Handling, Content Refusals, and Portability Limits

AI image generation can fail at multiple layers: the application sends an invalid prompt, parameters are unsupported by the model, the provider refuses the content, quota is exceeded, the network drops, or the response does not contain the expected image. When integrating with Spring AI, the application must distinguish these scenarios to choose the right response, retry strategy, and provider switching behavior.

Spring AI provides the `ImageModel`, `ImagePrompt`, `ImageResponse`, and `ImageOptions` abstractions to standardize calls across providers. However, safety policies, error codes, advanced parameters, image formats, and model limits still depend on the specific integration. This lesson focuses on error handling, content refusals, and designing applications that can switch providers without breaking behavior.

Examples reference Spring AI 2.1.0. Model names, API limits, and properties may vary depending on the release train and service in use.

## 1. Image Generation Flow and Failure Points

`ImageModel` is the dedicated interface for image generation tasks, accepting an `ImagePrompt` and returning an `ImageResponse`. The prompt can contain one or more `ImageMessage` items; options can be common `ImageOptions` properties or a provider-specific class.

```mermaid
flowchart TD
    A[Application receives request] --> B[Validate input and permissions]
    B --> C[ImagePrompt + ImageOptions]
    C --> D[ImageModel.call]
    D --> E[Provider API]
    E --> F{Provider processing}
    F -->|Generates image| G[ImageResponse]
    F -->|Refuses content| H[Policy refusal / safety block]
    F -->|Technical error| I[Provider exception]
    G --> J{Has generation and image?}
    J -->|Yes| K[Validate, store, and return asset]
    J -->|No| L[Empty / incomplete result]
    H --> M[Safety notification]
    I --> N[Classify retryable / permanent]
    L --> O[Controlled failure]
```

Both exceptions and responses must be checked. A request might not throw an exception yet still have no generation or image output; conversely, a provider might immediately return an HTTP error when rejecting a prompt.

## 2. Understanding ImageResponse Structure Before Processing

`ImageResponse` implements `ModelResponse<ImageGeneration>` and provides:

- `getResult()`: the first generation, which may have no result.
- `getResults()`: the list of returned generations.
- `getMetadata()`: overall response metadata.

Each `ImageGeneration` contains an `Image` output and `ImageGenerationMetadata`. The `Image` object can provide a URL or Base64 data via `getUrl()` and `getB64Json()`.

```java
import org.springframework.ai.image.Image;
import org.springframework.ai.image.ImageGeneration;
import org.springframework.ai.image.ImageResponse;

ImageResponse response = imageModel.call(new ImagePrompt(
    "A watercolor illustration of a quiet Vietnamese riverside market at dawn"
));

ImageGeneration generation = response.getResult();
if (generation == null || generation.getOutput() == null) {
    throw new IllegalStateException("Provider returned no image");
}

Image image = generation.getOutput();
String imageUrl = image.getUrl();
String base64 = image.getB64Json();
```

Do not assume every provider returns the same data type. One integration may return a URL, while another returns Base64 or image data in its own format. Check which values are actually present before using them.

### 2.1. Checking Multiple Results

If the request asks for multiple images, do not just read `getResult()` and discard the remaining generations:

```java
for (ImageGeneration item : response.getResults()) {
    Image output = item.getOutput();
    if (output == null) {
        continue;
    }

    if (output.getUrl() != null) {
        // Store or forward the URL according to application policy.
    }
    else if (output.getB64Json() != null) {
        // Decode Base64, validate bytes, and store the asset.
    }
}
```

If the list is empty or contains no usable images, represent this as an incomplete result. Do not return HTTP 200 with an empty list as if the model succeeded when business logic requires an image.

## 3. Classifying Errors by Root Cause

Not every error should be retried. Before deciding, classify by cause and recoverability:

| Category | Examples | Remediation |
|---|---|---|
| Invalid input | Blank prompt, out-of-range `n`, unsupported dimensions | Return validation error; fix parameters |
| Authentication/authorization | Wrong API key, missing model/project permissions | Check secrets and permissions; do not loop retries |
| Model/capability | Model does not support style, size, or response format | Select a compatible model or options |
| Policy refusal | Prompt blocked by safety/content filter | Report refusal and guide valid adjustments |
| Quota/rate limit | Quota exhausted or sending too fast | Distinguish transient rate limits from exhausted quotas; back off or wait for next cycle |
| Transient error | Timeout, dropped connection, HTTP 5xx | Bounded retry if request is still valid |
| Incomplete response | No generations, empty image URL/Base64 | Record output error; do not treat as success |
| Storage error | Expired URL, Base64 decode error, object storage unavailable | Preserve job state and handle storage separately |

Spring AI has two notable general exception categories:

- `TransientAiException`: model access errors considered temporary; a retry may succeed without modifying the request.
- `NonTransientAiException`: errors considered non-temporary; resending the same request will generally keep failing until the underlying cause is fixed.

These two classes help distinguish retryable from non-retryable failures at a high level. However, detailed error codes and policy refusal details may reside in the exception cause or provider-specific metadata. Do not conclude that every `NonTransientAiException` is a content refusal.

## 4. Distinguishing Content Refusals from Technical Errors

A policy refusal occurs when the provider or model determines a prompt cannot be processed under safety policies. This is a content policy outcome, not a network failure.

Common signs include:

- The provider returns an error with a code or message related to content policy, safety, or prohibited content.
- The model's safety filter blocks the prompt or the generated result.
- The provider returns a response with no image alongside safety/refusal details in metadata or an error section.
- Some integrations represent this case via an exception rather than an `ImageResponse` with a standardized refusal status.

Spring AI's `ImageResponse` does not define a universal refusal field across all providers. Therefore, the application needs to classify based on exceptions, response metadata, and the contract of the provider in use. Do not rely on an empty image list alone to assume a refusal; it could be another error or an incomplete response.

### 4.1. Examples of Differences Across Providers

| Provider | Mechanisms to Watch |
|---|---|
| OpenAI Image | The API may reject requests per content policy and return a client error; inspect the OpenAI SDK error code/cause |
| Google GenAI Image | Offers safety filter levels such as `BLOCK_LOW_AND_ABOVE`, `BLOCK_MEDIUM_AND_ABOVE`, `BLOCK_ONLY_HIGH`; person generation also has dedicated policy levels |
| Stability AI | Enforces service content rules and controls; inspect errors/responses per the API and model version in use |

Providers can make different decisions for the same prompt. A prompt accepted by one model is not guaranteed to be accepted by another. Policies can also change across model versions, deployment regions, and safety configurations.

### 4.2. Handling Refusals at the Application Layer

Map refusals to a dedicated business status, such as `CONTENT_REJECTED`, instead of surfacing raw SDK errors verbatim:

```java
public enum ImageJobStatus {
    COMPLETED,
    CONTENT_REJECTED,
    INVALID_REQUEST,
    RETRYABLE_FAILURE,
    FAILED
}
```

The API can return a neutral message such as: "The image generation request could not be processed. Please adjust the description to comply with content policies." Never expose stack traces, internal provider details, or sensitive error content to clients.

If offering prompt suggestions, help users clarify legitimate intent, adjust context, or remove unsuitable details. Do not automatically mutate prompts repeatedly to evade safety filters, nor silently route rejected requests to another provider to bypass policies.

## 5. Do Not Retry Blindly

Retries are appropriate for potentially transient errors, such as timeouts, dropped connections, or HTTP 5xx responses. Retries generally cannot resolve:

- Prompts rejected by policy.
- Invalid API keys or insufficient permissions.
- Non-existent or disabled models.
- Malformed or out-of-bounds parameters.
- Exhausted quotas requiring waiting for a new cycle or upgrading plans.

Image generation also incurs cost and creates a new result on each call. If a client times out after the provider already processed the request, retrying can generate a second image and incur extra charges. Therefore, bound retries and persist job states to avoid unintended duplicate submissions.

### 5.1. Configuring Retries

Spring AI provides a common retry property group. Example configuring a max attempt cap and disabling retries on 4xx client errors:

```yaml
spring:
  ai:
    retry:
      max-attempts: 3
      on-client-errors: false
      backoff:
        initial-interval: 1s
        multiplier: 2
        max-interval: 10s
```

The values above illustrate a conservative retry policy; verify properties for your exact Spring AI version. Provider clients may also have their own retry settings. For example, OpenAI has `spring.ai.openai.max-retries`; if both the SDK layer and the Spring AI layer retry, the actual number of requests multiplies. Account for total attempts across all layers.

If the provider returns `Retry-After`, respect that wait duration. Set an overall deadline per job so requests are not retried for too long.

### 5.2. Classifying Errors in the Service

You can catch the general exceptions and translate them into internal states:

```java
import org.springframework.ai.retry.NonTransientAiException;
import org.springframework.ai.retry.TransientAiException;

public ImageResponse generate(ImagePrompt prompt) {
    try {
        return imageModel.call(prompt);
    }
    catch (TransientAiException ex) {
        throw new ImageGenerationUnavailableException(
            "Image generation service is temporarily unavailable", ex);
    }
    catch (NonTransientAiException ex) {
        // Inspect cause/provider error code to distinguish
        // input, authentication, quota, and policy refusal.
        throw new ImageGenerationRequestException(
            "Provider rejected the image generation request", ex);
    }
}
```

`ImageGenerationUnavailableException` and `ImageGenerationRequestException` are application-defined exceptions. In production systems, use a dedicated adapter to inspect provider error codes and map them to domain states like `CONTENT_REJECTED`, `INVALID_REQUEST`, or `AUTHENTICATION_FAILED`.

Do not map every `NonTransientAiException` to a refusal state. For example, a 401 error is an authentication failure; a 400 error could be an invalid parameter or a policy refusal. Rely on structured provider error codes and payloads.

## 6. Validating ImageResponse and Image Data

Even when no exception is thrown, the application must still verify the response:

1. Does the response exist?
2. Does `getResults()` contain generations?
3. Does each generation have an `Image` output?
4. Does the output have a URL or Base64?
5. If using a URL, can the application fetch it within its validity window?
6. If using Base64, is the data decodable with valid size and format?

Example validating a single generation:

```java
ImageGeneration generation = response.getResult();
if (generation == null) {
    throw new ImageGenerationException("No image was generated");
}

Image image = generation.getOutput();
if (image == null) {
    throw new ImageGenerationException("Generation contains no image output");
}

boolean hasUrl = image.getUrl() != null && !image.getUrl().isBlank();
boolean hasBase64 = image.getB64Json() != null && !image.getB64Json().isBlank();
if (!hasUrl && !hasBase64) {
    throw new ImageGenerationException("Image output contains neither URL nor base64");
}
```

`ImageGenerationException` is an illustrative business exception. You can add checks for MIME type, size, and file signature after downloading or decoding the data.

### 6.1. URL and Base64 Have Different Lifecycles

| Output Form | Advantages | Considerations |
|---|---|---|
| URL | Small metadata response, convenient for downloading images | URL may expire; download and store the asset promptly |
| Base64 | Image data is embedded right in the response | Large payload; must decode, validate, and store as binary |

If the provider returns a temporary URL, do not store that URL as a permanent asset address. Download the image immediately using a size-bounded HTTP client, verify the response, and save it to application object storage. If the provider returns Base64, decode and validate the data before storing; avoid putting large Base64 strings in the database or logs without reason.

## 7. Portability Limits of ImageOptions

Spring AI defines `ImageOptions` to provide a common set of properties, such as model, image count, width, height, and response format. This lets application code depend on `ImageModel` and `ImagePrompt` rather than a specific SDK.

However, a common contract cannot give every provider identical capabilities. Model names, valid dimensions, output formats, seeds, styles, safety filters, and maximum image counts still differ.

| Option | Portability | Common Differences |
|---|---|---|
| `model` | Common field | Model names and versions cannot be transferred verbatim across providers |
| `n` | Common field | Maximum image limits vary by model |
| `width`, `height` | Common field | Providers may require fixed sizes, multiples, or aspect ratios |
| `responseFormat` | Common field | Values may be URL/base64, JSON, or binary image data |
| `style`, `quality` | Supported by some integrations | Names, enums, and semantics vary; may only exist in provider-specific options |
| `seed` | Not supported by all providers | May be restricted by watermarks or model versions |
| `safetyFilter` | Provider-specific | Filter levels and policies vary |

Therefore, `ImageOptions` is an abstraction over the intersection, not a guarantee that every provider supports every option.

## 8. Comparing Limits Across Providers

Spring AI 2.1.0 documentation highlights the following differences:

| Aspect | OpenAI Image | Stability AI | Google GenAI Image |
|---|---|---|---|
| Image count | 1–10 depending on model; DALL·E 3 only supports `n=1` | 1–10 | 1–4 |
| Dimensions | Some models require discrete sizes | Width/height per engine, typically multiples of 64 | Select aspect ratio; some models offer 1K/2K image size |
| Style/quality | Options like quality/style exist, supported by only some models | Has style presets and sampler | Model-specific options |
| Seed | Depends on model/API | Has seed; `0` or omitted uses random per docs | Has seed; unavailable when watermarking is enabled |
| Safety | Policies and refusals per OpenAI API | Stability AI service policies | Has safety filter levels and person-generation policy |
| Output format | `URL` or `b64_json` per API/model | JSON or `image/png` depending on configuration | Has output MIME type |

Do not copy an options configuration from one provider to another expecting equivalent results. When switching providers, review every field, the selected model, and actual limits.

### 8.1. OpenAI-Specific Options Example

```java
import org.springframework.ai.openai.OpenAiImageOptions;

OpenAiImageOptions options = OpenAiImageOptions.builder()
    .model("dall-e-3")
    .quality("hd")
    .style("natural")
    .n(1)
    .width(1024)
    .height(1024)
    .build();

ImageResponse response = imageModel.call(
    new ImagePrompt("A clean editorial illustration of a botanical greenhouse", options)
);
```

Parameters `quality`, `style`, `n`, and dimensions depend on the model. The example above illustrates the OpenAI options API; do not pass `OpenAiImageOptions` to `StabilityAiImageModel` or `GoogleGenAiImageModel`.

### 8.2. Stability AI-Specific Options Example

```java
import org.springframework.ai.stabilityai.api.StabilityAiImageOptions;

StabilityAiImageOptions options = StabilityAiImageOptions.builder()
    .stylePreset("cinematic")
    .n(1)
    .width(1024)
    .height(1024)
    .steps(30)
    .build();
```

Stability AI provides dedicated options such as `stylePreset`, sampler, `cfgScale`, `steps`, and seed. Dimensions must satisfy engine rules; current documentation notes width and height must be divisible by 64.

### 8.3. Google GenAI Image Safety Options Example

Google GenAI Image has options such as `safetyFilterLevel`, `personGeneration`, aspect ratio, output MIME type, and image size. Safety filter levels include `BLOCK_LOW_AND_ABOVE`, `BLOCK_MEDIUM_AND_ABOVE`, `BLOCK_ONLY_HIGH`, and `BLOCK_NONE` per the API.

Do not automatically choose a weaker filter level just because a request was blocked. Safety configuration must comply with application policies and provider terms; refusal decisions must be respected.

## 9. Designing Adapters to Preserve Portability

If business needs require swapping providers, make controllers and business services depend on an application-owned interface. A dedicated adapter translates generic requests into `ImagePrompt` and provider-specific options.

Application-layer contract example:

```java
public record ImageRequest(
    String prompt,
    int width,
    int height,
    int count
) { }

public record GeneratedAsset(
    String storageKey,
    String mediaType,
    int width,
    int height
) { }

public interface ImageGenerationService {
    List<GeneratedAsset> generate(ImageRequest request);
}
```

An implementation using a specific `ImageModel` will:

1. Validate the request against provider capabilities.
2. Build `ImagePrompt` and the corresponding options.
3. Call the model.
4. Classify exceptions and missing-image responses.
5. Normalize URLs/Base64 into application-managed assets.
6. Return DTOs decoupled from `ImageResponse` or SDK options classes.

Do not let `OpenAiImageOptions`, `StabilityAiImageOptions`, or `GoogleGenAiImageOptions` leak into controllers or domain models. Keeping them inside the adapter keeps the rest of the application provider-independent.

### 9.1. Capabilities Instead of Assumptions

If a feature is not available across all providers, model its capability explicitly. For example, one adapter may support seeds, reference images, or certain aspect ratios; another adapter may not.

Validate capabilities before sending the request and return an `UNSUPPORTED_OPTION` error if the user requests an unavailable feature. Never silently drop an important option because doing so alters the intent of the user's request.

If the application has a fallback provider, define which options translate safely. For example, `width` and `height` may need to map to an aspect ratio; `style=natural` is not necessarily equivalent to a style preset with the same name on another provider.

## 10. Handling Content Refusals While Maintaining a Good Experience

A business workflow can persist job statuses instead of only throwing exceptions. For example:

| Job Status | Meaning | Client Action |
|---|---|---|
| `COMPLETED` | Image generated and stored | Display asset |
| `CONTENT_REJECTED` | Provider refused content | Display message and allow user to edit prompt |
| `INVALID_REQUEST` | Invalid prompt/options | Request input correction |
| `RETRYABLE_FAILURE` | Transient failure | Allow retry after wait period |
| `FAILED` | Unrecoverable error | Provide support reference code |

When returning a refusal message:

- Use neutral phrasing without judging the user.
- Do not disclose internal filters, system prompts, or provider implementation details.
- Briefly state that the request must be adjusted to align with content policies.
- Keep internal error codes and provider request IDs in controlled logs.
- Never automatically rewrite prompts or resend to another provider to bypass safety decisions.

## 11. Observability and Error Traceability

To investigate image generation failures, record minimal operational metadata:

- Application job ID and provider request ID if available.
- Provider name, model, and configuration version.
- Start/end timestamps, latency, and retry count.
- Requested dimensions, aspect ratio, image count, and response format.
- Normalized error category and HTTP status/provider error code when available.
- Number of images returned and whether output storage succeeded or failed.

Never log API keys, full sensitive prompts, image Base64 data, or URLs containing access tokens. If prompts must be retained for investigation, apply masking, access controls, and retention limits per organizational policy.

Metrics can track completion rates, refusals, transient errors, timeouts, retries, and costs. Avoid using prompts or user IDs as metric labels due to high cardinality and potential personal data exposure.

## 12. Testing Errors, Refusals, and Portability

Calling a real provider is unnecessary for every unit test. Test adapters and domain services with a mock `ImageModel`, then supplement with selective integration tests.

### 12.1. Unit Tests

Cases to include:

- Response with a single URL image.
- Response with a Base64 image.
- `getResult()` is null or `getResults()` is empty.
- Generation exists but output has neither URL nor Base64.
- Provider throws `TransientAiException`.
- Provider throws `NonTransientAiException`.
- Adapter identifies a provider error code as a content refusal.
- Request includes options unsupported by the provider.
- Retries do not exceed configured attempts and deadlines.
- Image storage fails after the provider already generated an image.

### 12.2. Cross-Provider Contract Tests

Use the same neutral request suite to verify each adapter:

- Does it produce a valid `ImagePrompt`?
- Which common options are mapped?
- Do dimensions, count, and output format satisfy limits?
- How are URL/Base64 responses turned into assets?
- How are safety refusals mapped to domain statuses?
- Is provider-specific metadata preserved at the adapter layer when needed?

Contract tests do not require identical images across providers. Their goal is to verify the application contract, declared limits, and normalized error states.

### 12.3. Integration Tests

Run real tests in an isolated environment with bounded credentials and budget. Use safe prompts, small dimensions, and low image counts. Record model version, options, and request ID to investigate when results change.

Do not include rejected prompts or sensitive data in public tests. For refusals, use mocked provider errors or sanitized fixtures to test how the application maps statuses.

## 13. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `ImageResponse` has no generations | Provider returned empty response or output was blocked | Check metadata/cause and transition to appropriate failure status |
| `Image.getUrl()` is null | Provider returned Base64 or another format | Check `getB64Json()` and output format |
| Image URL is no longer accessible | Temporary URL expired | Download and store asset immediately after creation |
| Retries fail to make request succeed | Prompt refused, invalid parameters, or missing permissions | Classify error and fix root cause instead of retrying |
| More images generated than expected | Repeated retries after timeout or duplicate client jobs | Manage job IDs, retry budgets, and request states |
| New provider rejects width/height | Dimensions not in supported set | Translate based on capabilities or report `UNSUPPORTED_OPTION` |
| Style/quality has no effect | Option only exists on another model | Use provider-specific options and test the specific model |
| Refusal treated as server error | Policy not distinguished from technical failure | Map refusals to a dedicated domain status |
| Switching providers alters outputs | Different models, safety, prompt interpretation, and options | Re-evaluate using contract/evaluation tests |

## 14. Self-Check Questions

1. What roles do `ImageModel`, `ImagePrompt`, and `ImageResponse` perform?
2. Why must `getResult()` and outputs be validated before returning images to clients?
3. Distinguish `TransientAiException` and `NonTransientAiException`.
4. Why should policy refusals not be retried like network errors?
5. Does Spring AI have a universal refusal field across all `ImageModel` implementations? How should applications handle it?
6. Why does `ImageOptions` not guarantee parity across providers?
7. Compare limits on `n`, dimensions, and safety options across OpenAI, Stability AI, and Google GenAI.
8. Why should images from temporary URLs be saved into application storage?
9. How do adapters and capability checks make switching providers safer?
10. What should be tested with mocks versus real integration tests?

## Conclusion

Reliable image generation handling requires distinguishing input errors, technical failures, policy refusals, and incomplete responses. Use `ImageResponse` to validate generations/outputs, classify exceptions before retrying, and map refusals to clear business states. `ImageOptions` enables sharing part of the configuration, but models, dimensions, counts, output formats, and safety controls still vary across providers. Keeping provider-specific options inside adapters, validating capabilities, saving images into application-managed storage, and running contract tests when switching providers will keep the system stable.

## References

- [Spring AI 2.1.0 – Image Model API](https://docs.spring.io/spring-ai/reference/api/imageclient.html)
- [Spring AI 2.1.0 – OpenAI Image Generation](https://docs.spring.io/spring-ai/reference/api/image/openai-image.html)
- [Spring AI – Stability AI Image Generation](https://docs.spring.io/spring-ai/reference/api/image/stabilityai-image.html)
- [Spring AI 2.1.0 – Google GenAI Image](https://docs.spring.io/spring-ai/reference/api/image/google-genai-image.html)
- [Spring AI API – ImageResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/image/ImageResponse.html)
- [Spring AI API – Image](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/image/Image.html)
- [Spring AI API – TransientAiException](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/retry/TransientAiException.html)
- [Spring AI API – NonTransientAiException](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/retry/NonTransientAiException.html)
