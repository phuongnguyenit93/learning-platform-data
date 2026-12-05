# Observing ImageModel Within Supported Instrumentation Scope

## 1. Why Does ImageModel Need Dedicated Observability?

In a Spring AI system, an image generation request can pass through multiple stages: receiving a prompt, calling the model provider, obtaining a URL or image payload, downloading the image if needed, validating format, persisting the object, and rendering it to the user. A UI showing only "Processing" for 15 seconds does not reveal whether the time was spent in the model or in downloading and storing the image.

Suppose a user requests:

> Generate a product illustration, white background, size 1024×1024.

The application may execute:

1. Validate request content and access permissions.
2. Call `ImageModel.call(ImagePrompt)`.
3. Receive `ImageResponse` containing one or more `ImageGeneration` results.
4. Extract the image URL or Base64 payload.
5. Download/decode and validate MIME type, dimensions, and file size.
6. Persist the image file to access-controlled object storage.
7. Return a valid link to the user.

In step 2, **`ImageModel` observation reflects only the instrumented model-call scope**; it does not automatically cover image download time, storage, content processing, or when the user actually sees the image.

The lesson **"Observing ImageModel Within Supported Instrumentation Scope"** belongs to the **Embeddings and Multimodal** chapter in the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module focuses on evaluating Spring AI applications using datasets, relevance, fact checking, and RAG/tool-calling tests; while using metrics, traces, cost, and latency to detect causes of quality regressions across prompt, model, and pipeline versions.

**Objectives:** accurately read provider-support documentation; distinguish built-in observations from custom instrumentation; track latency, returned image counts, and conditional token usage; build tracing from model call to stored artifact; and design auditable instrumentation and regression tests.

## 2. What Is ImageModel, and What Is It Not?

Spring AI's `org.springframework.ai.image.ImageModel` is the interface for **image generation models**. Its core signature in the 2.1.x branch is:

```java
@FunctionalInterface
public interface ImageModel extends Model<ImagePrompt, ImageResponse> {

    ImageResponse call(ImagePrompt request);
}
```

Related types:

| Type | Role | What to Observe |
| --- | --- | --- |
| `ImagePrompt` | Holds the image request, `ImageMessage` items, and `ImageOptions` | Request count, model, size, style, output format |
| `ImageModel` | Invokes the provider to generate images | Call duration, provider errors, traces |
| `ImageResponse` | Result of a model call | `ImageGeneration` count, metadata when available |
| `ImageGeneration` | A single image generation result | Whether valid image output is present |
| `Image` | Image output | URL or Base64 when supported by provider/format |
| `ImageResponseMetadata` | Shared response metadata | Creation timestamp, usage if present |

**Do not conflate `ImageModel` with `EmbeddingModel`.** Embedding models map text or supported modalities into vectors for search; Spring AI's `ImageModel` is for image generation. Observing `ImageModel` does not automatically measure retrieval vector quality, OCR, image captioning, or full image-understanding pipelines.

Depending on the provider, capabilities may include text-to-image, reference images, image editing, or format selection. Not every implementation accepts the same inputs or options; verify each provider and version specifically.

### One Request Does Not Necessarily Produce Exactly One Image

An `ImagePrompt` can request `n` images if supported by the provider/model. `ImageResponse.getResults()` may return multiple `ImageGeneration` items. Therefore:

```text
Model calls          = 1
Requested images     = 4
Returned generations = 4  (illustrative expectation)
Usable image outputs = 3  (if one result is empty/corrupt)
Persisted artifacts  = 2  (if one upload fails)
```

These four units are distinct. Never equate one `gen_ai.client.operation` with one saved image, or assume HTTP 200 means every returned image is valid.

## 3. Instrumentation Scope Supported in Spring AI 2.1.0

According to **Spring AI Reference 2.1.0 – Observability**, the `Image Model` section lists observability support for implementations of:

- **OpenAI ImageModel**;
- **Stability AI ImageModel**.

The documentation also notes that additional providers may be supported in future releases. Meanwhile, the **Image Model API** page lists image generation implementations including OpenAI, Stability AI, and **Google GenAI**.

These two lists reflect **two distinct capabilities**:

| Provider / Implementation | Has ImageModel API? | Can You Assume Default ImageModel Observations per 2.1.0 Docs? |
| --- | --- | --- |
| OpenAI | Yes | Yes, within the documented scope; still verify configuration |
| Stability AI | Yes | Yes, within the documented scope; still verify actual telemetry |
| Google GenAI | Yes | **Not listed in the ImageModel observability support list** on the 2.1.0 page |
| Custom-built provider adapter | App-dependent | Not automatic; must verify or add custom instrumentation |
| Other providers in future releases | Possibly | Check documentation for the exact Spring AI/adapter version running |

**Crucial point:** a model having a callable API does not mean Spring AI generates full metrics and spans for it. Conversely, omission from the documentation list does not prove the provider lacks HTTP-level tracing or custom metrics at another layer.

Support lists are **version-specific**. Do not rely on Spring AI 1.0, 2.0, or snapshot docs to claim an attribute is default in 2.1.0. When upgrading, check the exact Spring AI version, provider starter, and observation handlers active in your runtime.

### Three States to Distinguish

1. **SUPPORTED_BY_REFERENCE:** the provider/implementation falls within the documented feature scope.
2. **OBSERVED_IN_RUNTIME:** a live model call ran and metrics/spans appeared with the expected keys.
3. **USAGE_AVAILABLE:** the provider returned valid usage numbers and the system recorded them.

A provider may satisfy states 1 and 2 yet **report no token usage** because its API omits usage data. An application using its own `Timer` can emit runtime metrics even if the adapter lacks built-in Spring AI observations.

## 4. What Do Built-in Observations Actually Measure?

According to Spring AI documentation:

- `gen_ai.client.operation` is recorded when calling `ImageModel` on supported implementations, measuring **the completion time of the model call method** and propagating tracing context.
- `gen_ai.client.token.usage` can measure input/output token counts reported by the provider for a model call.

```mermaid
flowchart TD
    U["User request"] --> P["Validation / prompt template"]
    P --> I["ImageModel.call(ImagePrompt)"]
    I --> R["ImageResponse"]
    R --> D["Download / decode / image validation"]
    D --> S["Object storage / CDN"]
    S --> V["User-visible result"]
    I --> O["gen_ai.client.operation"]
    I --> T["gen_ai.client.token.usage when available"]
    P --> A["App-layer request timer"]
    D --> B["App-layer artifact metrics"]
    S --> C["App-layer storage metrics"]
    O --> X["Tracing / Metrics"]
    T --> X
    A --> X
    B --> X
    C --> X
```

**Measurement boundaries:**

| Component | Starts / Ends When? | Is It a Built-in ImageModel Metric? |
| --- | --- | --- |
| Model call | Wraps `ImageModel.call(...)` | Yes, on supported implementations |
| Prompt normalization / policy | Before the model call | No; requires separate instrumentation |
| Image URL download | After response if provider returns URL | Not by default |
| Base64 decoding / image validation | After response | Not by default |
| Uploading image to storage | After image creation | Not by default |
| Displaying image in browser | CDN/network/client | No |
| Visual image quality | Prompt adherence, composition, safety | Not a default attribute of `gen_ai.client.operation` |

If end-to-end image delivery p95 is 18 seconds while model call p95 is 7 seconds, optimizing the model alone is not enough. You must examine download, decode, storage, and client network latency.

Never sum all nested span durations into an end-to-end total. An application-layer span can enclose the model-call span; summing them double-counts the same elapsed time.

## 5. Observation Attributes and Cardinality

Spring AI 2.1.0 documentation lists:

| Key | Cardinality | Role |
| --- | --- | --- |
| `gen_ai.operation.name` | Low | Operation type, e.g., `image` |
| `gen_ai.system` | Low | System/provider per client instrumentation |
| `gen_ai.request.model` | Low | Requested model |
| `gen_ai.request.image.response_format` | High | Requested image response format, when present |
| `gen_ai.request.image.size` | High | Requested size, e.g., `1024x1024` |
| `gen_ai.request.image.style` | High | Requested style, when present |
| `gen_ai.usage.input_tokens` | High | Provider-reported input tokens, when present |
| `gen_ai.usage.output_tokens` | High | Provider-reported output tokens, when present |
| `gen_ai.usage.total_tokens` | High | Provider-reported total tokens, when present |

By convention, **low-cardinality keys** belong on metrics and traces; **high-cardinality keys** belong on traces only. Do not assume every high-cardinality attribute appears in practice.

Some options are not supported by every model. For instance, certain models accept aspect ratios, quality tiers, or discrete size presets instead of arbitrary width/height. In that case, a missing `gen_ai.request.image.size` metric/attribute may simply mean **the adapter did not populate it**, not necessarily a misconfiguration.

### Why Not Turn Prompts into Metric Labels?

A prompt is an almost unique string per request. Putting prompt text, user IDs, image URLs, Base64 payloads, or request IDs into metric tags can:

- explode time-series cardinality;
- inflate observability compute and storage costs;
- inadvertently leak personal or confidential information;
- make aggregation across models and providers harder.

Use **bounded tags** such as `stage=generation/persistence`, `outcome=success/error`, and application-managed profiles; use trace IDs to correlate records in a tracing backend rather than as a tag on every metric.

## 6. Configuring Spring Boot Actuator and Registry

To collect metrics and traces, the application needs Micrometer, Actuator, and the appropriate exporter infrastructure. Common dependencies include:

- `spring-boot-starter-actuator`;
- `micrometer-registry-prometheus` for Prometheus scraping;
- a tracing bridge such as `micrometer-tracing-bridge-otel` and an exporter for distributed tracing.

Verify compatibility across the Spring Boot BOM, Spring AI BOM, provider starters, and Micrometer.

Example configuration for an **internal testing environment**:

```properties
management.endpoints.web.exposure.include=health,info,metrics,prometheus
management.metrics.distribution.percentiles-histogram.gen_ai.client.operation=true
management.tracing.sampling.probability=1.0

# Keep default to protect prompt content:
spring.ai.image.observations.log-prompt=false
```

In production, expose only truly required endpoints behind authentication and network controls, and consider lowering tracing sampling rates to prevent overload and sensitive data exposure.

After a **real image generation call**, check:

```text
GET /actuator/metrics
GET /actuator/metrics/gen_ai.client.operation
GET /actuator/prometheus
```

If metrics do not appear, do not immediately assume the provider is unsupported. Check whether a request actually executed, which bean was invoked, whether the adapter has instrumentation, whether `MeterRegistry` is wired, whether endpoints are enabled, and which Spring AI version is running.

**Do not enable `log-prompt=true` just to get traces.** Tracing works with metadata without logging prompt text; prompt logging serves a different purpose and defaults to `false` to protect data.

## 7. Reading Prometheus Metrics for ImageModel

When exported to Prometheus, the `gen_ai.client.operation` observation typically produces these timer series:

| Prometheus Name | Meaning |
| --- | --- |
| `gen_ai_client_operation_seconds_count` | Number of completed model calls |
| `gen_ai_client_operation_seconds_sum` | Total elapsed seconds |
| `gen_ai_client_operation_seconds_max` | Maximum duration in the registry observation window |
| `gen_ai_client_operation_seconds_bucket` | Histogram buckets when histograms are enabled |
| `gen_ai_client_token_usage_total` | Counter of provider-reported token usage, if present |

**These series are shared across multiple model operations**, not exclusive to `ImageModel`. Filter by the operation, provider, and model labels actually emitted in runtime.

Example for a system emitting `gen_ai_operation_name="image"`:

```promql
sum by (gen_ai_system, gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="image"
  }[5m])
)
```

This yields **model calls per second**, not images per second. Inspect `/actuator/prometheus` in your deployment to confirm the exact `gen_ai_operation_name` value; do not treat an empty query as proof of missing instrumentation if the label differs.

Average model call duration:

```promql
sum by (gen_ai_system, gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_sum{
    gen_ai_operation_name="image"
  }[5m])
)
/
sum by (gen_ai_system, gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="image"
  }[5m])
)
```

The unit is **seconds per call**, not seconds per finished image, because one call can return multiple results. When no calls occur, the denominator is 0; render this as **NO_DATA**.

### p95 Requires Histograms

After enabling histograms, for example:

```promql
histogram_quantile(
  0.95,
  sum by (le, gen_ai_system, gen_ai_request_model) (
    rate(gen_ai_client_operation_seconds_bucket{
      gen_ai_operation_name="image"
    }[5m])
  )
)
```

If `_bucket` is missing, verify histograms are enabled, the registry exports buckets, and traffic exists. You cannot compute an accurate p95 from `_sum` and `_count` alone.

Model call p95 is not **end-to-end p95**; to measure how long users wait until an image is usable, add a dedicated timer spanning download, validation, upload, and delivery.

## 8. Token Usage: Presence in the API Does Not Mean Every Provider Reports It

Spring AI 2.1.0 documentation lists `gen_ai.client.token.usage` for `ImageModel`. However, image generation services may bill by **image count, size, quality, resolution, tokens, or provider-specific units**.

For providers that do report token usage, you may see these token types:

- `input`: input tokens counted by the model/provider;
- `output`: output tokens counted by the model/provider;
- `total`: total tokens reported by the provider.

Example query for input tokens/second if the series exists:

```promql
sum by (gen_ai_request_model) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_operation_name="image",
    gen_ai_token_type="input"
  }[5m])
)
```

**No data** does not mean **0 tokens** were used, and certainly does not mean the provider is free. If a provider emits `input`, `output`, and `total`, do not sum all three labels or you will double-count.

Usage fields depend on the provider returning usage and the adapter forwarding it into metadata/observations. If the provider does not report usage, token metrics will not increment and cannot be used to compute invoices.

### Reading Response Metadata When Available

In 2.1.x, `ImageResponseMetadata` Javadoc includes methods like `getCreated()` and `getUsage()`. However, not every response populates usage.

```java
import org.springframework.ai.image.ImageModel;
import org.springframework.ai.image.ImagePrompt;
import org.springframework.ai.image.ImageResponse;
import org.springframework.ai.image.ImageResponseMetadata;
import org.springframework.ai.chat.metadata.Usage;

public final class ImageUsageInspector {

    private final ImageModel imageModel;

    public ImageUsageInspector(ImageModel imageModel) {
        this.imageModel = imageModel;
    }

    public void inspect() {
        ImageResponse response = imageModel.call(
                new ImagePrompt("Illustration of a mug on a white background"));

        ImageResponseMetadata metadata = response.getMetadata();

        Usage usage = metadata == null
                ? null : metadata.getUsage();

        System.out.println(
                "generations = " + response.getResults().size());

        if (usage == null) {
            System.out.println("reportedTokens = UNAVAILABLE");
        }
        else {
            System.out.println(
                    "reportedTotalTokens = " + usage.getTotalTokens());
        }
    }
}
```

This example **reads fields already returned**, without requiring the provider to supply tokens. Never dump the full `ImageResponse` or raw image payloads into logs.

## 9. Requests, Generated Images, and Usable Artifacts

A single call can return multiple `ImageGeneration` items. For operational quality, distinguish:

| Metric | Denominator or Unit | Meaning |
| --- | --- | --- |
| `image_model_calls` | Calls | Number of image model calls |
| `requested_images` | Images | Total images requested by the app, if request specifies `n` |
| `returned_generations` | Generations | Number of elements in the response |
| `usable_images` | Images | Results containing valid image payload/location per app rules |
| `downloaded_images` | Files | URL-based images successfully downloaded |
| `persisted_images` | Files | Artifacts confirmed stored in object storage |
| `delivered_images` | Files | Usable image results delivered to users |

A model call that succeeds at the transport level but yields no valid images is an **output business failure**, even without a provider exception.

### URL and Base64 Have Different Semantics

`Image.getUrl()` may return a temporary image URL hosted by the provider. URLs may require credentials, expire quickly, or lack durability guarantees; verify provider policies before relying on them.

`Image.getB64Json()` holds Base64-encoded image data in the API-specified format. A non-empty string does not prove the image decodes cleanly, matches the expected MIME type, or meets requested dimensions.

Design these processing steps:

1. Verify either a URL or Base64 payload is present matching the expected response format.
2. If URL: download with SSRF protections, domain allowlists where appropriate, timeouts, size limits, and access controls.
3. If Base64: decode safely with size limits.
4. Verify actual file format by inspecting image headers rather than trusting file extensions alone.
5. Store in application-controlled storage and record the artifact identifier.
6. Report end-to-end success only after a valid artifact is persisted.

None of these steps are **automatically measured by `gen_ai.client.operation`**.

## 10. Java: Inspecting Result Counts Without Logging Sensitive Images

The following example counts **descriptive result telemetry** without placing URLs, Base64 payloads, or prompts into metrics.

```java
import java.util.List;

import org.springframework.ai.image.Image;
import org.springframework.ai.image.ImageGeneration;
import org.springframework.ai.image.ImageModel;
import org.springframework.ai.image.ImagePrompt;
import org.springframework.ai.image.ImageResponse;

public final class ImageOutputInspector {

    private final ImageModel model;

    public ImageOutputInspector(ImageModel model) {
        this.model = model;
    }

    public ImageOutputCount generate(String instruction) {
        if (instruction == null || instruction.isBlank()) {
            throw new IllegalArgumentException("Empty prompt");
        }

        ImageResponse response = model.call(
                new ImagePrompt(instruction));
        if (response == null || response.getResults() == null) {
            throw new IllegalStateException("Missing ImageResponse");
        }

        List<ImageGeneration> results = response.getResults();
        int usable = 0;

        for (ImageGeneration generation : results) {
            if (generation == null) {
                continue;
            }
            Image image = generation.getOutput();
            if (image == null) {
                continue;
            }
            boolean urlAvailable = image.getUrl() != null
                    && !image.getUrl().isBlank();
            boolean base64Available = image.getB64Json() != null
                    && !image.getB64Json().isBlank();
            if (urlAvailable || base64Available) {
                usable++;
            }
        }

        return new ImageOutputCount(results.size(), usable);
    }

    public record ImageOutputCount(
            int returnedGenerations,
            int outputsWithLocationOrPayload) {
    }
}
```

**Check limitations:** `outputsWithLocationOrPayload` only counts results that **contain a non-empty field**; it does not prove the URL is downloadable, the Base64 decodes properly, the image matches the prompt, or the artifact was saved. In production, add a separate `validatedImages` stage after inspecting the actual file bytes.

The code follows Spring AI 2.1.x API structure, though it has not been compiled/run against a real model. Verify provider options, permissions, and response formats for your specific implementation.

## 11. When Built-in Instrumentation Is Missing, Instrument at the Application Boundary

For providers not listed in the `ImageModel` observation scope, or when you need to measure **request-to-model-response duration** independently of default instrumentation, wrap the call with a Micrometer `Timer` in your application service.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.Counter;
import org.springframework.ai.image.ImageModel;
import org.springframework.ai.image.ImagePrompt;
import org.springframework.ai.image.ImageResponse;
import org.springframework.stereotype.Service;

@Service
public final class ObservedImageGenerationService {

    private final ImageModel model;
    private final MeterRegistry meters;

    public ObservedImageGenerationService(
            ImageModel model, MeterRegistry meters) {
        this.model = model;
        this.meters = meters;
    }

    public ImageResponse generate(String prompt) {
        if (prompt == null || prompt.isBlank()) {
            throw new IllegalArgumentException("Empty prompt");
        }

        Timer.Sample sample = Timer.start(meters);
        String outcome = "success";

        try {
            ImageResponse response = model.call(
                    new ImagePrompt(prompt));

            if (response == null || response.getResults() == null
                    || response.getResults().isEmpty()) {
                outcome = "empty_output";
                throw new IllegalStateException("No images returned");
            }

            meters.summary("app.image.generations.returned",
                    "stage", "model_response")
                    .record(response.getResults().size());

            return response;
        }
        catch (RuntimeException ex) {
            if ("success".equals(outcome)) {
                outcome = "error";
            }
            throw ex;
        }
        finally {
            sample.stop(Timer.builder("app.image.model.boundary")
                    .description("Image model call at app boundary")
                    .tag("outcome", outcome)
                    .tag("stage", "generation")
                    .register(meters));
        }
    }
}
```

These are **custom-defined `Timer` and `DistributionSummary` meters**, not built-in Spring AI metrics. They use bounded tags and **do not store prompts**. In production, classify errors into provider exceptions, timeouts, quotas, invalid responses, policy refusals, and appropriate retry handling.

If the model already emits `gen_ai.client.operation`, `app.image.model.boundary` will **measure an overlapping wrapper** around the model call. Do not add both timers together as independent durations; compare their delta or standardize on one source of truth.

**Do not treat service exception rate as the exact provider error rate** when the service also performs response validation. An `empty_output` error is distinct from network, token, or quota errors.

## 12. Adding Spans for the Full Image-Generation Pipeline

A typical pipeline includes:

```mermaid
sequenceDiagram
    participant U as User
    participant W as Web/API layer
    participant M as ImageModel
    participant D as Downloader / Validator
    participant S as Object Storage
    participant O as Observability
    U->>W: Prompt + requested size
    W->>W: Check permissions / policy / options
    W->>M: ImagePrompt
    M-->>W: ImageResponse (URL/Base64)
    W->>D: Download / decode / validate
    D-->>W: Valid artifact bytes
    W->>S: Controlled file write
    S-->>W: Artifact ID
    W-->>U: Accessible image link/ID
    M-->>O: Model observation when supported
    D-->>O: Download / decode / validation duration
    S-->>O: Storage duration, errors
    W-->>O: End-to-end duration
```

Custom spans/metrics should cover:

| Stage | Purpose | Suggested Low-Cardinality Tags |
| --- | --- | --- |
| `request_validation` | Policy, permissions, `n`/size limits | `outcome` |
| `image_model_call` | Provider/model call | `provider`, controlled `model_profile` |
| `artifact_download` | Downloading image URL | `outcome`, `transport=url` |
| `artifact_decode` | Decoding Base64 | `outcome`, `transport=base64` |
| `artifact_validation` | MIME, width/height, file size | `outcome`, `format_family` |
| `artifact_persistence` | Saving to object storage | `outcome`, `storage_backend` |
| `image_request_end_to_end` | Entire request duration | `outcome`, `request_type` |

**Never place image URLs, Base64 payloads, prompts, arbitrary filenames, or image IDs into metric tags.** If you need to trace a specific request, keep the correlation ID in access-controlled traces/logs rather than time-series labels.

Where possible, use the Micrometer Observation API to propagate trace context across stages. For async jobs, queues, or storage SDKs involving thread hopping, verify trace context propagation remains intact.

## 13. Cost: Token Usage Is Only Part of the Picture

Many image generation services bill by **image count, dimensions, quality tier, model, generation mode, or tokens**, depending on the provider and pricing schedule. Never compute cost from `gen_ai.client.token.usage` without understanding the pricing policy.

| Measurement Unit | Where Available? | How to Interpret |
| --- | --- | --- |
| Provider-reported tokens | Response metadata/metrics when available | Provider-reported token count; not necessarily sufficient for billing |
| Requested image count | `ImageOptions.getN()` if set and supported | Number of images requested, not actual valid outputs |
| Returned generation count | `ImageResponse.getResults().size()` | Response items, prior to file validation |
| Validated artifact count | Application validation | Usable files, not necessarily provider-billed image units |
| Size/quality/style | Request/provider-specific options | Attributes that often drive pricing tiers |
| Provider invoice | Official billing/usage API | Source of truth for reconciling actual cost |

Hypothetical calculation example:

```text
modelCalls                 = 10
requestedImagesPerCall     = 2
returnedGenerations       = 20
validatedArtifacts        = 19
assumedUnitPrice          = 0.05 USD / requested image
estimatedProviderCost     = 20 × 0.05 = 1.00 USD
```

These numbers are **fabricated purely to illustrate the arithmetic**, not current pricing for OpenAI, Stability AI, or any other provider. Providers may bill per generated image, per request, by quality tier, or by tokens; base your formula on the active pricing rules.

If an image fails to persist due to a storage outage, **the provider cost may already have been incurred**. Image delivery success rate and model cost are independent variables; do not record cost as zero just because the user never received the image.

### Classifying Cost Status

Suggested record:

```json
{
  "provider": "provider-A",
  "modelProfile": "image-v3",
  "billingBasis": "image_units",
  "reportedTokens": null,
  "requestedImages": 2,
  "returnedImages": 2,
  "priceVersion": "pricing-2026-11",
  "estimatedCostUsd": 0.10,
  "billingReconciled": false,
  "usageStatus": "TOKEN_USAGE_UNAVAILABLE"
}
```

This is a custom schema, not data automatically returned by Spring AI. During billing reconciliation, track currency, pricing effective date, retry counts, and how the provider bills failed calls.

## 14. Security of Image Prompts, URLs, and Outputs

Spring AI documentation explicitly notes that image prompts can be **large and contain sensitive data**, so they are not logged by default.

Relevant property:

```properties
spring.ai.image.observations.log-prompt=false
```

Setting `true` may aid debugging but risks logging customer names, unreleased products, personal data, reference images, or sensitive instructions. In production, keep `false` and rely on case IDs, request categories, or controlled hashes.

Protection rules:

- Never store signed image URLs or URLs with query credentials in metric labels.
- Never log Base64 image data; payloads are huge, costly to store, and expose image content.
- If storing images for QA, use dedicated buckets and IAM policies, encryption, retention policies, and deletion workflows.
- Restrict URL downloads to mitigate SSRF and prevent fetching files from untrusted hosts.
- Separate untrusted user prompt text from trusted application instructions.
- Enforce artifact access controls consistent with the creator or owning organization.
- Ensure raw provider responses do not leak unexpectedly into logs via exceptions or debug loggers.

**Do not assume disabling `log-prompt` automatically makes all other logs safe.** HTTP client debug logging, exception stack traces, or custom loggers can still expose prompts and URLs. Audit your entire logging, tracing, and exporter pipeline.

## 15. Designing Evidence-Backed Instrumentation Tests

To verify that "`ImageModel` is being observed," validate layer by layer:

### A. Unit Tests for Custom Instrumentation Logic

No real provider required: mock/stub `ImageModel` to return responses or throw exceptions, then assert custom timers/counters and response classification. For example:

- 1 response with 2 generations → custom counter increments as designed or summary records 2.
- Empty `ImageResponse` → `outcome=empty_output`.
- Provider throws exception → `outcome=error`.
- Empty prompt → validator blocks before the model call and does not count it as a model failure.

Unit tests **do not prove built-in Spring AI observations work**.

### B. Integration Tests with a Real Model Provider

In a test environment with valid API keys, quota caps, and benign sample prompts:

1. Verify Spring AI and provider starter versions.
2. Select a provider documented for the version (e.g., OpenAI/Stability AI) to verify built-in instrumentation.
3. Enable Actuator/Micrometer and, if applicable, a tracing exporter.
4. Read baseline model observation counts before calling.
5. Execute a valid `ImageModel.call(new ImagePrompt(...))`.
6. Re-read `/actuator/metrics/gen_ai.client.operation` and verify `gen_ai.operation.name`, `gen_ai.system`, and model tags.
7. Verify the span in the tracing backend matching the request timestamp.
8. Check token usage: if absent, record `UNAVAILABLE`; do not fail the test unless the provider/docs mandate token reporting.
9. Verify URL/Base64 handling and artifact persistence at the application layer if the flow includes storage.
10. Keep test images/IDs/traces scoped to the test run, clean up resources, and log any incurred costs.

You must run a **live model call** to claim automatic instrumentation is verified. Do not mark an integration test as passing solely from reading docs or compiling a class.

### C. Testing Unlisted Providers

For implementations not documented as having built-in observations:

- Run a probe request and inspect what telemetry actually appears.
- If a model-level timer is missing, add a service-level `Timer`/Observation.
- If HTTP-layer spans appear, label them accurately as **HTTP observations**, not `gen_ai.client.operation`.
- Do not assume `gen_ai.request.image.size` or token usage fields exist automatically.
- Verify fallback behavior with dedicated unit and integration tests.

## 16. Regression Testing Across Model Versions and Request Options

The same prompt can produce very different images across runs. Therefore, benchmarks must evaluate **performance**, **cost**, and **quality** side by side rather than relying on one appealing image or one fast request.

Example evaluation suite:

| Case | Target Prompt | Properties to Check |
| --- | --- | --- |
| Product on white background | Product illustration, white background | Background, subject, dimensions |
| Multi-object composition | Two products placed side by side | Both objects present, accurate counts |
| Vietnamese text in image | Poster with a Vietnamese headline | Text legibility, spelling errors |
| Brand-safe illustration | No third-party logos | Brand/legal policy compliance |
| Style consistency | Image set sharing one style | Style stability across items |
| Response format | URL/Base64 requested | Valid payload after parse/download |
| Size boundary | Supported and unsupported sizes | Clean validation and clear errors |

Measure:

- **Model call latency p50/p95**, error rate, and request throughput;
- **usable/delivered images per request**, and decode/download/storage failure rates;
- **estimated provider cost** by model, size, quality, and `n`;
- **quality score** from a dedicated rubric, human review, or calibrated vision judge where appropriate;
- **prompt template version**, provider, model, deployment, and seed/options if applicable.

`FactCheckingEvaluator` is designed to verify **text claims against documents**; do not treat it as a direct scorer of image quality. If your system uses a vision judge to evaluate images, treat it as a separate step requiring its own calibration dataset and rubric.

## 17. Diagnostic Matrix When Metrics Diverge from Expectations

| Symptom | Likely Cause | Checks |
| --- | --- | --- |
| Missing `gen_ai.client.operation` | Unsupported provider/adapter, uninstrumented bean, missing registry/exporter | Version, bean wiring, provider support, endpoints |
| Model calls counted, token counter empty | Provider omits usage or adapter drops it | Response metadata, API contract, provider docs |
| Token counter increments, cost mismatches invoice | Billed by image/quality or different unit | Price version, invoice, requested `n`/size |
| `seconds_count=1` yet 4 images generated | Single call returned multiple generations | Count `getResults()` separately |
| Image model p95 steady, users wait longer | Download, storage, decode, or client/CDN | End-to-end traces and app timers |
| Some URLs expire when viewed later | Provider-hosted URLs are short-lived | Persist artifacts into app-managed storage |
| `log-prompt=false` yet prompt appears in logs | App logger or HTTP debug logging | Audit loggers, exceptions, exporters |
| p95 missing `_bucket` | Histogram disabled or no traffic yet | Distribution config and registry |
| Model call succeeds, file fails | Invalid Base64, wrong MIME, download error | Artifact validation |
| One provider emits metrics, another does not | Different instrumentation coverage | Compare support list and fallback instrumentation |
| Delivered images fewer than requested | Partial model return, validation, or storage failure | Track each item state separately |
| Generation unchanged, cost increases | Changed model/quality/size/`n` or pricing schedule | Options version and pricing version |

### Investigation Playbook

1. Gather request/trace ID, model profile, and timestamp.
2. Check provider and library versions; determine whether built-in observations are documented.
3. Distinguish model error, empty output, and artifact-handling failure.
4. Inspect model call duration and end-to-end duration in the same trace.
5. Check model call counts, requested `n`, returned results, and validated/persisted images.
6. Check usage by token type and missing-data status.
7. Audit changes to prompt templates, models, size/quality, response format, and storage.
8. Replay a fixed test suite, record metrics, and remediate the failing stage.

## 18. Practice Exercises

1. **Support scope:** why might `GoogleGenAiImageModel` generate images successfully yet not allow you to assume it emits the same built-in `ImageModel` telemetry as OpenAI in the 2.1.0 docs?
2. **Latency math:** 100 model calls take 650 total seconds. Compute the mean per call and explain why you cannot derive p95 from it.
3. **One request, multiple images:** a call requests 4 images, the response contains 3 generations, and only 2 upload cleanly. Name the four distinct metrics.
4. **Missing usage:** `gen_ai_client_operation_seconds_count` increments while `gen_ai_client_token_usage_total` stays flat. List three possible causes and what to verify.
5. **PromQL:** write expressions for request rate and average duration of `image` operations grouped by `gen_ai_system`.
6. **Histogram:** state the property needed for Prometheus to emit buckets for `gen_ai.client.operation`; why are `_sum` and `_count` insufficient for p95?
7. **Cost:** 20 images at a hypothetical 0.07 USD/image experience one upload failure. Compute the hypothetical provider cost and explain why a storage error does not reduce provider charges to zero.
8. **Tracing:** model call takes 7 seconds, download 4 seconds, upload 3 seconds, and end-to-end request takes 15 seconds. Why shouldn't you sum the outer timer and model-call timer as independent costs?
9. **Security:** what can leak if `spring.ai.image.observations.log-prompt=true` is enabled in production? Propose a safe debugging alternative.
10. **Provider fallback:** design an `ObservedImageGenerationService` wrapping an adapter not documented as instrumented, measuring timeouts and output counts.
11. **Regression:** model B is faster but yields fewer usable images. Which metrics and rubric would you inspect before deciding on rollout?
12. **Output validation:** why does `image.getB64Json() != null` not prove a valid file? What subsequent checks are needed?
13. **Multimodal:** distinguish image generation from image embeddings, OCR, and vision-based image understanding. Which model observations apply at each step?
14. **Source of truth:** can `getUsage()` verify an image generation invoice? Why must you check the pricing model and actual image counts?

## 19. Operations Checklist

Before releasing image generation to production:

- [ ] Know the exact Spring AI version, provider, and `ImageModel` adapter.
- [ ] Cross-check the provider against **the observability scope in the matching documentation version**.
- [ ] Verify runtime evidence of `gen_ai.client.operation` or a fallback app timer.
- [ ] Apply safe-cardinality tags for provider/model/operation.
- [ ] Verify whether the provider actually reports token usage.
- [ ] Never interpret missing token usage as zero or free.
- [ ] Separate model calls, requested images, returned generations, validated artifacts, and delivered images.
- [ ] Trace download, decode, validation, storage, and end-to-end stages where needed.
- [ ] Never log prompts, signed URLs, Base64 payloads, or sensitive image data into metrics.
- [ ] Enforce timeouts, bounded retries, and per-stage error classification.
- [ ] Estimate cost per provider billing rules and record the pricing schedule version.
- [ ] Benchmark supported prompts, sizes, and quality tiers.
- [ ] Maintain dashboards for p95 latency, error rate, cost, and usable artifact rate.
- [ ] Run integration tests against a real provider before claiming instrumentation works.

## References

- [Spring AI 2.1.0 – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): `Image Model` section, documented supported providers, `gen_ai.client.operation`, `gen_ai.client.token.usage`, cardinality, and `log-prompt`.
- [Spring AI 2.1.0 – Image Model API](https://docs.spring.io/spring-ai/reference/api/imageclient.html): `ImageModel`, `ImagePrompt`, `ImageResponse`, `ImageGeneration`, and implementations.
- [Spring AI Javadoc 2.1.x – ImageModel](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/image/ImageModel.html): interface and `call(ImagePrompt)` method.
- [Spring AI Javadoc 2.1.x – ImageResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/image/ImageResponse.html): `getResults()`, `getResult()`, `getMetadata()`.
- [Spring AI Javadoc 2.1.x – ImageResponseMetadata](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/image/ImageResponseMetadata.html): `getCreated()` and `getUsage()`.
- [Spring AI Javadoc 2.1.x – Image](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/image/Image.html): `getUrl()` and `getB64Json()`.
- [Spring AI 2.1-SNAPSHOT – Metrics Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): Prometheus timer/token metric names, histograms, and token-type rules; snapshot pages may change.
- [Spring Boot – Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, Prometheus, and histogram configuration.
- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing bridges, sampling, and span exporting.

> **Version and Verification Limitations:** This lesson references Spring AI Reference 2.1.0 at the time of writing. Provider inclusion in support lists, span types, image attributes, token usage, and options depend on specific Spring AI/model versions. Java snippets, PromQL queries, cost figures, and observation workflows are technical illustrations; **we do not claim to have executed live model providers, Gradle builds, benchmarks, or specialized Content QA in this project**.
