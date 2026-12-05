# Checking Missing Data and Differences Across Providers

## 1. Why Can a Successful Response Still Lack Critical Data?

A Spring AI application may switch providers to optimize quality, cost, or latency. Calling code still uses shared interfaces such as `ChatModel`, `EmbeddingModel`, or `TranscriptionModel`, yet response metadata and telemetry can differ:

- Provider A returns input tokens, output tokens, and response model.
- Provider B returns only total tokens without an input/output split.
- Provider C omits usage from responses but exposes a separate billing API.
- Provider D returns a successful result without a response ID.
- One adapter emits built-in observations; another emits only HTTP metrics or lacks GenAI observations altogether.
- One model supports streaming, while another supports only synchronous calls.

If a dashboard treats absent fields as 0, operations teams may wrongly conclude Provider B consumes zero tokens. If an adapter fills in a default model ID when missing from the response, reports may attribute usage to the wrong model. If the application switches providers while keeping the same cost calculation, estimates can diverge from invoices.

The lesson **"Checking Missing Data and Differences Across Providers"** belongs to the **Embeddings and Multimodal** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module targets evaluating Spring AI application quality using datasets, relevance criteria, fact checking, and RAG/tool-calling tests; while tracking metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

**Objectives:** identify root causes of missing data, compare providers by capability and semantics, normalize data while preserving provenance, design controlled fallbacks, and test so provider switches do not distort dashboards or cost ledgers.

## 2. "Missing Data" Has Multiple Meanings

An absent field value is not always an error. Classify it before deciding on retries, alerts, or calculations.

| Status | Meaning | Example | How to Handle |
| --- | --- | --- | --- |
| **REPORTED** | Source returned a value | Provider reports 1,200 input tokens | Store value and source |
| **REPORTED_ZERO** | Source explicitly confirmed 0 | Provider returns usage = 0 per contract | Store 0, retain evidence |
| **NOT_REPORTED** | Provider did not send that field | Response omits token usage | Keep unknown, never auto-fill 0 |
| **NOT_SUPPORTED** | API/model lacks capability or field | Model lacks streaming | Mark capability status |
| **NOT_REQUESTED** | App did not request the info/feature | No specific response format requested | Do not treat as a provider bug |
| **NOT_APPLICABLE** | Field has no meaning for this operation | Image size on a transcription call | Do not trigger missing-data alerts |
| **REDACTED** | Data existed but policy blocks storing/exporting | Transcript omitted from trace | Retain redacted status |
| **EMPTY** | Field exists with empty content | Transcript is an empty string | Handle via business validation |
| **ERROR** | Failed to retrieve data due to error | Timeout calling usage endpoint | Log error and retry per policy |
| **PENDING** | Data not yet ready | Billing report aggregated later | Wait for reconciliation |
| **STALE** | Outdated value no longer current | Unrefreshed capability cache | Refresh per TTL/version |

**Distinguish three easily confused cases:**

- **NOT_REPORTED:** provider may support it, yet this request lacked the data.
- **NOT_SUPPORTED:** the field cannot be expected from the current implementation/model.
- **REDACTED:** data may exist, yet the system intentionally withholds it for security.

If a usage metric is missing, first determine whether the provider omits usage, instrumentation failed to capture metadata, the exporter has not scraped yet, or the request never completed. Each cause demands a different fix.

### Never Interchange Null and Zero

```text
reportedInputTokens = 0
    -> provider confirmed zero input tokens per contract.

reportedInputTokens = null
availability = NOT_REPORTED
    -> no data available to draw a conclusion.

reportedInputTokens = null
availability = REDACTED
    -> data withheld from storage/export by policy.
```

A dashboard may render 0 on a chart for visual clarity, yet storage and calculation layers must preserve the original status. **Display values must never erase data semantics.**

## 3. Provider Differences Go Beyond Model Names

When migrating from Provider A to Provider B, compare across multiple layers:

| Layer | Potential Differences | Questions to Verify |
| --- | --- | --- |
| **Capability** | Supports chat, embedding, image, transcription, or TTS? | Does the model/adapter truly support this operation? |
| **Input modality** | Text, image, audio, video, PDF, or mixed | Which formats are accepted? What are size limits? |
| **Options** | Temperature, dimensions, voice, size, response format | Are options honored or silently ignored? |
| **Output semantics** | Text, vector, URL, Base64, byte stream | What are the payload types and result counts? |
| **Usage metadata** | Input/output/total tokens, image units, audio duration | Which fields are returned and in which units? |
| **Streaming** | Streams or synchronous only; differing chunk semantics | How are first chunk and completion defined? |
| **Errors** | HTTP status, exceptions, safety refusals, quotas | Are transient errors distinguished from request errors? |
| **Limits** | Context length, batch size, file size, rate limits | Which limits are published by the provider? |
| **Observability** | Built-in observation, HTTP span, app timer | Which metrics/spans are actually emitted? |
| **Billing** | Tokens, images, duration, characters, requests, or tiers | Which unit and rounding rules does the invoice use? |

Implementing the same interface does not guarantee identical secondary behavior. Spring AI docs describe shared abstractions to reduce provider lock-in, while each integration still exposes provider-specific options. Portability lies in the **shared contract**; specific capabilities and options still require verification.

## 4. Example Differences per Spring AI 2.1.0 Observability Scope

Spring AI 2.1.0 Observability docs enumerate built-in model observation scope by model type:

| Model Interface | Providers Listed with Observability in 2.1.0 Docs |
| --- | --- |
| `EmbeddingModel` | Mistral AI, Ollama, OpenAI |
| `ImageModel` | OpenAI, Stability AI |
| `TextToSpeechModel` | OpenAI, ElevenLabs, Google GenAI |
| `TranscriptionModel` | OpenAI, Google GenAI |

This is the **Spring AI instrumentation list**, not the full list of providers offering a matching API.

Audio illustrates this clearly: 2.1.0 TTS API docs list OpenAI, ElevenLabs, Google GenAI, and Qxotic jinfer, yet the TTS observability table lists only OpenAI, ElevenLabs, and Google GenAI. Transcription API docs likewise include Qxotic jinfer while the transcription observability table omits it.

This shows three claims must be verified independently:

1. **The provider has an API/implementation** for the operation.
2. **The Spring AI adapter includes built-in observation** for that implementation.
3. **Telemetry actually exports to the registry/backend** in your runtime config.

If a provider is absent from the built-in observation list, the model can still run. To monitor it, add boundary `Timer`/Observation instrumentation while labeling it clearly as **application-level telemetry**.

### Do Not Hardcode the Provider Matrix in Source Code

The table above is version-bound and evolves as Spring AI adds adapters or instrumentation. Maintain capability matrices by release, verify docs matching your BOM, and validate with integration tests. Never cite a table from a snapshot branch as proof for a different stable version in production.

## 5. Portable Interfaces vs. Provider-Specific Options

Common abstractions:

| Model Type | Shared Interface | Purpose |
| --- | --- | --- |
| Chat | `ChatModel` / `ChatClient` | Generate responses |
| Embedding | `EmbeddingModel` | Generate vectors |
| Image | `ImageModel` | Generate images |
| Transcription | `TranscriptionModel` | Speech-to-text |
| Text-to-Speech | `TextToSpeechModel` | Text-to-speech |

For instance, a service can depend purely on the shared interface:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Service;

@Service
public class SearchEmbeddingService {

    private final EmbeddingModel embeddingModel;

    public SearchEmbeddingService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public float[] embedQuery(String query) {
        if (query == null || query.isBlank()) {
            throw new IllegalArgumentException("Empty query");
        }
        return embeddingModel.embed(query);
    }
}
```

The service need not know whether the backing model is OpenAI or Mistral to call the shared method. Yet when provider-specific options like task type, dimensions, or vendor flags are required, the application must use the matching options class/contract.

**Do not force every option into one generic field and ignore differences.** If a provider does not support `dimensions`, silently ignoring the option can leave the index schema and output vectors incompatible.

### Rules for Normalizing Options

- Shared fields: normalize only when semantics are genuinely equivalent.
- Provider-specific fields: keep inside provider-specific configuration.
- Unsupported fields: return an explicit capability status.
- Ignored fields: record `IGNORED_BY_ADAPTER` whenever silent drops can occur.
- Defaulted fields: store effective values needed to reproduce requests, not just caller-supplied values.

## 6. Distinguishing Capability, Configuration, and Observed Behavior

A provider may advertise streaming support, yet a specific model or deployment may not have it enabled. Setting `stream=true` also does not prove multiple chunks were received.

Separate three layers:

| Layer | Example | Source |
| --- | --- | --- |
| **Declared capability** | Provider docs state the model supports streaming | Documentation / model catalog |
| **Configured capability** | App enables streaming and selects a specific model | Runtime configuration |
| **Observed behavior** | Live request returns multiple chunks and a completion event | Integration test / runtime telemetry |

Similarly, a model may support image inputs while a specific deployment restricts formats. Provider-level capability does not guarantee uniformity across all models, regions, or accounts.

A capability profile structure:

```json
{
  "provider": "provider-a",
  "model": "model-vision-v3",
  "apiVersion": "2026-10",
  "springAiVersion": "2.1.0",
  "operation": "chat",
  "capabilities": {
    "textInput": "SUPPORTED",
    "imageInput": "SUPPORTED",
    "audioInput": "NOT_SUPPORTED",
    "streaming": "SUPPORTED",
    "toolCalling": "SUPPORTED",
    "usageBreakdown": "PARTIAL"
  },
  "verifiedAt": "2026-11-27T10:00:00Z",
  "verificationSource": "integration-test"
}
```

This is an application-designed schema. `SUPPORTED` in a profile should be bound to the specific model, API version, region, and relevant configuration—not just the provider name.

## 7. Designing a Normalized Usage Schema Without Losing Units

A sound internal schema should capture:

- `modality`: `text`, `image`, `audio`, `video`, or `embedding`;
- `operation`: `chat`, `image_generation`, `transcription`, `text_to_speech`, `embedding`;
- `unit`: `token`, `image`, `audio_second`, `character`, `byte`, or specific unit;
- `quantity`: numeric value when available;
- `availability`: data availability status;
- `source`: `provider_reported`, `application_measured`, `estimated`, `billing_export`;
- `provider`, `model`, `apiVersion`, `springAiVersion`;
- `requestId`, `attempt`, `observedAt`;
- `billingBasis`, `priceVersion`, `currency` when estimating cost.

Example partial usage response:

```json
{
  "provider": "provider-a",
  "model": "text-model-v3",
  "operation": "chat",
  "modality": "text",
  "usage": {
    "inputTokens": {
      "value": 1200,
      "unit": "token",
      "availability": "REPORTED",
      "source": "provider_reported"
    },
    "outputTokens": {
      "value": null,
      "unit": "token",
      "availability": "NOT_REPORTED",
      "source": "provider_response"
    },
    "totalTokens": {
      "value": 1200,
      "unit": "token",
      "availability": "REPORTED",
      "source": "provider_reported"
    }
  }
}
```

In this example, do not infer `outputTokens = 0` merely because the provider omitted the output split. Even if `total` covers input and output by contract, you may deduce output is 0 **only when** `total` and `input` share exact semantics with no cached, reasoning, or other excluded tokens. Otherwise, keep `NOT_REPORTED`.

### Preserve Raw Metadata Alongside Normalized Fields

Do not discard all raw metadata after building a normalized object. A newer adapter may expose fields your internal schema did not previously model. Good pattern:

- **Normalized view:** well-understood shared fields with explicit units.
- **Raw provider metadata:** selective raw metadata under strict access and retention controls.
- **Normalization version:** version of the transformation logic.
- **Unknown fields:** retained in a bounded extension map without promoting arbitrary fields into metrics.

Never store API keys, sensitive prompts, transcripts, or binary image/audio payloads merely to keep raw payloads. Storing response IDs, model IDs, usage metadata, and required hashes is fine where data policy permits.

## 8. Java: Representing Stateful Values Instead of Nullable Numbers

An internal value type can look like this:

```java
import java.math.BigDecimal;

public enum DataAvailability {
    REPORTED,
    REPORTED_ZERO,
    NOT_REPORTED,
    NOT_SUPPORTED,
    NOT_REQUESTED,
    NOT_APPLICABLE,
    REDACTED,
    EMPTY,
    ERROR,
    PENDING,
    STALE
}

public record MeasuredValue(
        BigDecimal value,
        String unit,
        DataAvailability availability,
        String source) {

    public MeasuredValue {
        if (unit == null || unit.isBlank()) {
            throw new IllegalArgumentException("Missing unit");
        }
        if (availability == null) {
            throw new IllegalArgumentException("Missing availability");
        }
        if ((availability == DataAvailability.REPORTED
                || availability == DataAvailability.REPORTED_ZERO)
                && value == null) {
            throw new IllegalArgumentException(
                    "Reported state requires a value");
        }
        if (availability == DataAvailability.REPORTED_ZERO
                && value != null && value.signum() != 0) {
            throw new IllegalArgumentException(
                    "REPORTED_ZERO must have value equal to 0");
        }
        if (value != null && value.signum() < 0) {
            throw new IllegalArgumentException("Negative value is invalid");
        }
    }

    public static MeasuredValue notReported(String unit, String source) {
        return new MeasuredValue(
                null, unit, DataAvailability.NOT_REPORTED, source);
    }

    public static MeasuredValue reportedZero(String unit, String source) {
        return new MeasuredValue(
                BigDecimal.ZERO, unit,
                DataAvailability.REPORTED_ZERO, source);
    }
}
```

This is a proposed application type, not a Spring AI class. For quantities that can legitimately be negative (such as scores ranging from -1 to 1), tailor validation to the domain rather than enforcing non-negativity. This example targets usage quantities and counters.

`MeasuredValue` frees downstream code from guessing what `null` means. When calculating cost, accept only valid populated states; `NOT_REPORTED`, `REDACTED`, or `ERROR` cannot be silently turned into 0.

When placing this into a Java project, split `DataAvailability` and `MeasuredValue` into separate public top-level files; the snippet combines them to illustrate the relationship between the enum and record.

## 9. Normalizing Usage: Know the Semantics Before Renaming Fields

Suppose Provider A returns `prompt_tokens` and `completion_tokens`; Provider B returns `inputTokenCount` and `outputTokenCount`; Provider C returns only `totalTokenCount`.

Do not simply rename keys. You must know:

- which token field already includes cached input;
- whether reasoning tokens are inside output or separate;
- whether `total` equals `input + output`;
- whether usage covers tool-calling overhead;
- whether the number is model-reported tokens, tokenizer estimates, or billing units;
- whether usage is scoped to a request, batch, session, or individual item.

A safe mapping approach:

| Provider Field | Internal Field | Condition |
| --- | --- | --- |
| `prompt_tokens` | `input_tokens` | Provider defines prompt tokens as request input |
| `completion_tokens` | `output_tokens` | Provider defines completion tokens as output |
| `total_tokens` | `total_tokens` | Store total directly without re-summing components |
| `inputTokenCount` | `input_tokens` | Verified semantics and unit |
| `totalTokenCount` | `total_tokens` | Never infer output when split is missing |

If only `total` is present, the normalized view must record `input_tokens = NOT_REPORTED`, `output_tokens = NOT_REPORTED`, `total_tokens = REPORTED`. Never split totals proportionally using estimates and store them as provider-reported data.

### Adapter Mapping Example

```java
import java.math.BigDecimal;
import java.util.Map;

public final class UsageNormalizer {

    private UsageNormalizer() {
    }

    public static MeasuredValue readNumeric(
            Map<String, ?> metadata,
            String providerKey,
            String unit) {

        if (metadata == null || !metadata.containsKey(providerKey)) {
            return MeasuredValue.notReported(
                    unit, "provider_response");
        }

        Object raw = metadata.get(providerKey);
        if (!(raw instanceof Number number)) {
            return new MeasuredValue(
                    null, unit, DataAvailability.ERROR,
                    "invalid_provider_value");
        }

        BigDecimal value;
        try {
            value = new BigDecimal(number.toString());
        }
        catch (NumberFormatException ex) {
            return new MeasuredValue(
                    null, unit, DataAvailability.ERROR,
                    "invalid_provider_value");
        }
        if (value.signum() < 0) {
            return new MeasuredValue(
                    null, unit, DataAvailability.ERROR,
                    "negative_provider_value");
        }
        if (value.signum() == 0) {
            return MeasuredValue.reportedZero(
                    unit, "provider_reported");
        }

        return new MeasuredValue(
                value, unit, DataAvailability.REPORTED,
                "provider_reported");
    }
}
```

This example applies only to verified numeric metadata fields. Never feed arbitrary provider JSON into this method assuming every key shares the same unit. Real adapters require explicit mappings per provider, API version, and operation; keep unknown fields marked as unknown or skip them with appropriate logging rather than guessing.

## 10. Differences Across Modalities: Do Not Normalize Everything into Tokens

| Modality | Measurable Volume Units | Potential Provider Usage | Potential Billing Basis |
| --- | --- | --- | --- |
| Text/chat | Characters, input/output tokens | Input, output, total, cached, reasoning | USD/1M tokens, tier |
| Embedding | Input text count, tokens, vector count, dimensions | Input tokens or custom usage | USD/1M tokens, request |
| Image input | Image count, pixels, bytes, resolution tier | Image tokens or image units | USD/image, token, resolution tier |
| Image generation | Requested/returned image count, size, quality | Tokens/usage if supported by provider | USD/image, quality tier, request |
| STT | Audio seconds, bytes, sample rate | Audio tokens or duration | USD/minute, second, token |
| TTS | Text chars/tokens, output audio seconds/bytes | Text/audio tokens if present | USD/character, token, minute |
| Video | Frame count, duration, resolution | Video/image/audio tokens if provider reports | Tokens, duration, or custom unit |

The units in this table represent **common possibilities**, not a claim that every provider populates all fields. For example, a provider may price images internally using image tokens without exposing image tokens in the response. In that case, the application must never fabricate a provider-reported value.

### Keep Input and Output Separate

- `input_audio_seconds` differs from `output_audio_seconds`.
- `input_images` differs from `generated_images`.
- `input_tokens` differs from `output_tokens`.
- `requested_images` differs from `returned_images` and `persisted_images`.

Never sum values with different units into one `usage_total` metric. Aggregate only after converting under a **verified billing rule**, or sum monetary costs in a common currency.

## 11. Differences in Embeddings: Dimensions and Usage Are Two Distinct Data Types

Across `EmbeddingModel` providers, differences include:

- model name, deployment alias, and version;
- vector dimensions and support for configurable `dimensions`;
- task type or document/query modes;
- normalization, vector precision, and output ordering;
- presence or absence of usage metadata;
- presence or absence of built-in observations.

In Spring AI 2.1.0, the observability reference lists built-in `EmbeddingModel` observations for Mistral AI, Ollama, and OpenAI. Documentation specifies `gen_ai.client.operation` for method call duration alongside `gen_ai.client.token.usage` when usage is available; dimensions and usage are high-cardinality trace attributes.

**Dimensions are not token counts.** A 1,024-dimensional vector does not mean the input consumed 1,024 tokens. If the provider omits dimensions in traces, measure `float[].length` directly at the application boundary. If the provider omits usage, keep `NOT_REPORTED`.

When switching providers/models, check both dimensions and embedding space. Two models both outputting 768 dimensions carry no guarantee of semantic compatibility.

## 12. Differences in Image and Audio: Non-Uniform Output Metadata

### ImageModel

An `ImageResponse` may contain multiple generations; images may be returned as URLs or Base64. Providers vary in options, formats, sizes, styles, image counts, and usage metadata. Never assume:

- one model call = one image;
- URLs remain valid permanently;
- Base64 implies a valid file;
- every response includes token usage;
- requested image count equals returned/persisted image count.

Spring AI 2.1.0 observability docs list OpenAI and Stability AI for built-in `ImageModel` observations. Other providers exposing `ImageModel` APIs do not automatically emit the same built-in observations.

### Transcription and TTS

STT and TTS produce distinct outputs: transcription returns text, while TTS returns audio bytes or streams. Providers vary across language options, codecs, voices, timestamps, speaker labels, chunking, and usage.

Spring AI 2.1.0 docs list OpenAI and Google GenAI for transcription observations, and OpenAI, ElevenLabs, and Google GenAI for TTS observations. Audio payloads and transcripts are withheld from default exports due to sensitivity. Never re-read a `Resource` just to compute metrics if the stream is single-read.

### Do Not Force Responses into a Lossy Schema

You may share a common envelope for request ID, status, and trace context, while keeping modality-specific payloads faithful to their semantics. Never jam TTS bytes, image URLs, and embedding vectors into one generic `result` field and leave downstream consumers guessing the payload type.

## 13. Missingness in Observability: Many Reasons Why a Metric Fails to Appear

Suppose a dashboard shows no `gen_ai.client.token.usage`. Possible hypotheses:

1. The provider does not report usage for that operation/model.
2. The adapter does not yet map usage metadata into observations.
3. The provider/adapter lacks built-in observations for that model type.
4. The request never completed or was cancelled.
5. The registry/exporter does not accept or emit the meter.
6. Prometheus has not scraped yet or the query filters on the wrong labels.
7. Data was dropped by sampling or privacy policy.

**Never conclude a provider consumes zero tokens simply because a metric is empty.**

For `gen_ai.client.operation`, separate built-in model observations from HTTP client observations. An HTTP span may appear without a GenAI model span; conversely, a model observation may appear while response usage is absent. Each signal answers a different question.

### Investigation Matrix

| Observation | Possibility | Next Check |
| --- | --- | --- |
| API call succeeds, no GenAI span | Uninstrumented adapter or lost registry context | Version, bean wiring, `ObservationRegistry` |
| GenAI span present, no token usage | Provider omits usage or mapping missing | Response metadata / provider docs |
| HTTP span present, no GenAI span | HTTP instrumentation runs independently | Model-level instrumentation |
| Token metadata in response, no counter | Observation handler/exporter not recording | Registry, meter filters, exporter |
| Neither HTTP nor GenAI span | Request never ran or tracing unconfigured | Request logs, sampling, exporter |
| Metric exists, dashboard blank | Query label/filter mismatch or scrape failure | Raw Prometheus series |

## 14. Inspecting Responses Before Normalization

Inspect a response in sequence:

1. **Operation:** which model category does the response belong to?
2. **Provider/model identity:** are provider, model/deployment, and API version identifiable?
3. **Execution status:** success, error, refusal, cancelled, or partial?
4. **Output presence:** is valid output present per contract?
5. **Usage:** which fields did the provider report, in what unit, and at request or item scope?
6. **Metadata completeness:** which fields are missing, redacted, or unsupported?
7. **Provenance:** did data come from response, app measurement, estimate, or billing export?
8. **Timestamp:** which request/attempt does it belong to and is it still fresh?

Example of a transcription response with an empty transcript:

- The model call may succeed at the HTTP layer.
- `transcript = EMPTY` at the business layer.
- Token usage may be `NOT_REPORTED`.
- Input audio duration may be `REPORTED` from the application's decoder.
- Do not mark the overall event `SUCCESS` if the business contract requires a non-empty transcript.

Similarly, an `ImageModel` call may return two generations while only one image downloads cleanly. Track separate statuses for model response and artifact persistence.

## 15. Java: Testing Missing Data by Status

Write tests preventing downstream code from treating unknown as zero:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

class MeasuredValueTest {

    @Test
    void notReportedDoesNotBecomeZero() {
        MeasuredValue value = MeasuredValue.notReported(
                "token", "provider_response");

        assertNull(value.value());
        assertEquals(DataAvailability.NOT_REPORTED,
                value.availability());
    }

    @Test
    void reportedZeroIsAnExplicitMeasurement() {
        MeasuredValue value = MeasuredValue.reportedZero(
                "token", "provider_reported");

        assertEquals(BigDecimal.ZERO, value.value());
        assertEquals(DataAvailability.REPORTED_ZERO,
                value.availability());
    }

    @Test
    void reportedValueRequiresQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> new MeasuredValue(
                        null, "token", DataAvailability.REPORTED,
                        "provider_reported"));
    }
}
```

These tests verify the **internal data model** without calling a provider. Add tests for `NOT_SUPPORTED`, `REDACTED`, `ERROR`, `PENDING`, and `STALE`, and assert the cost calculator accepts only valid populated states.

In Java projects, place each public top-level class/record/enum in its own file. The examples combine multiple types to highlight their relationships.

## 16. Testing Provider Differences with Contract Tests

A contract test should assert what the application **actually depends on**, rather than forcing every provider to emit identical JSON.

Example shared contract for embeddings:

- For a valid input, a vector output is returned.
- Vectors are non-empty and contain finite values.
- Dimensions match the profile/index.
- If the provider returns response indices, indices are unique and within range.
- If the provider lacks usage fields, status is `NOT_SUPPORTED` or `NOT_REPORTED` per capability; never fabricated.
- If model identity is absent from the response, store the configured profile separately with provenance `configured` instead of pretending it was response-reported.

Contract for audio:

- STT returns a transcript in an accepted format or status `EMPTY`.
- TTS returns bytes/streams verifiable for MIME/codec.
- Streaming contracts cover subscription, chunking, completion, errors, and cancellation.
- Usage/duration are stored with exact units and sources.

Contract for images:

- Verify returned generation count.
- Verify URL/Base64 handling and actual download/decode steps.
- Separate requested, returned, validated, and persisted image counts.
- Verify whether size/quality options were honored by the provider.

### Test Results Table Across Providers

| Test | Provider A | Provider B | Provider C |
| --- | --- | --- | --- |
| Capability operation | PASS | PASS | NOT_SUPPORTED |
| Required output shape | PASS | PASS | N/A |
| Usage breakdown | REPORTED | PARTIAL | NOT_SUPPORTED |
| Streaming semantics | PASS | DIFFERENT_CHUNKING | NOT_SUPPORTED |
| Built-in observation | PASS | NOT_SUPPORTED | NOT_SUPPORTED |
| App-level fallback timer | PASS | PASS | PASS |
| Billing reconciliation | MATCHED | PENDING | N/A |

This table is **an illustrative example**, not test results from three specific providers. `DIFFERENT_CHUNKING` is not necessarily a bug; if the app only requires a concatenated transcript, the adapter can normalize outputs while preserving chunk metadata if timestamps or speaker labels are needed.

## 17. Cross-Provider Fallback Must Be Driven by Capabilities and Data

Fallback is not simply "if Provider A fails, call B." Check:

- Does Provider B support the modality/operation?
- Does B accept the same input formats and options?
- Does Model B share output semantics?
- Are usage/billing measurable?
- Are there data residency, region, or privacy constraints?
- Does B meet the equivalent quality threshold?

Example: STT Provider A supports speaker diarization while B does not. If the application switches silently to B, outputs still contain transcripts yet lose speaker labels. That is **capability degradation** and must be recorded.

A fallback policy can classify scenarios:

| Condition | Action |
| --- | --- |
| Transient timeout/quota and B is compatible | Allow fallback per retry policy |
| Input format unsupported by B | Controlled conversion or return explicit error |
| B lacks a required capability | Never fail over silently |
| Usage from B is unavailable | Allow if policy permits; cost status is `UNKNOWN`/`UNAVAILABLE` |
| B falls below benchmark quality threshold | Block for critical workflows |
| Authentication/permission error | Never fail over to another provider with unauthorized credentials |

During fallback, record a new provider call event linked to the same logical request. Never overwrite Provider A's record with B; keep separate attempts, providers, models, and costs.

## 18. Normalize Errors While Preserving Root Causes

Providers may return HTTP 400, 401, 429, or 500; adapters may throw different exceptions. The application needs a unified taxonomy while keeping the original cause and provider status.

| Internal Error Class | Meaning | Typical Action |
| --- | --- | --- |
| `INVALID_REQUEST` | Invalid input/options | Do not blindly retry |
| `UNAUTHENTICATED` | Missing/invalid credentials | Fix configuration |
| `FORBIDDEN` | Insufficient permissions | Never fail over against policy |
| `RATE_LIMITED` | Quota/rate exceeded | Bounded backoff |
| `TIMEOUT` | Wait timed out | Check whether provider may have processed the request |
| `PROVIDER_UNAVAILABLE` | Provider outage/error | Safe retry/fallback |
| `UNSUPPORTED_CAPABILITY` | Model lacks option/operation | Select another model or report clearly |
| `INVALID_RESPONSE` | Missing/malformed response schema | Log controlled raw metadata and investigate |
| `SAFETY_REFUSAL` | Provider refused per safety policy | Do not classify as infrastructure failure |
| `CANCELLED` | Client/stream cancelled | Record cancellation separately |

Never discard `providerStatusCode`, `providerErrorCode`, `requestId`, or `cause` during normalization. A `RATE_LIMITED` error may require different handling depending on `Retry-After` headers or quota scope.

## 19. Observability: Built-in Metrics and Application Metrics Have Different Scopes

Spring AI 2.1.0 provides model observations across supported providers. Typical model-call signals include:

- `gen_ai.client.operation`: method call duration and trace context.
- `gen_ai.client.token.usage`: input/output token counts reported by the model/provider, when available.
- Low-cardinality keys such as operation, provider, and requested model.
- High-cardinality keys such as usage, dimensions, response ID, or options attached to traces per spec.

The application still needs custom metrics to measure:

- fraction of calls where usage fields are present;
- counts of redacted or unsupported fields;
- counts of invalid/empty responses;
- fallback and capability degradation counts;
- counts of actually persisted artifacts;
- estimated usage and cost reconciliation deltas.

### Coverage Metrics

Example definitions:

```text
usage_coverage =
    provider calls with valid reported usage
    / provider calls where usage is expected

capability_coverage =
    requested operations supported by selected model
    / all requested operations

artifact_success_rate =
    validated and persisted artifacts
    / requested artifacts
```

These ratios require **explicit denominators**. If usage is unsupported by a provider, exclude those calls from the `usage_coverage` denominator so coverage does not look artificially low; report `supported_usage_calls` and `unsupported_usage_calls` separately.

### Cardinality

Never put prompts, transcripts, image URLs, audio filenames, user IDs, request IDs, or arbitrary provider error messages into Prometheus tags. These fields can be sensitive or high-cardinality. Use access-controlled traces/logs to investigate individual requests.

## 20. Playbook for Investigating Missing Data and Provider Drift

When dashboards or applications begin showing unexpected changes:

1. **Pin versions:** Spring AI BOM, Spring Boot, provider starter, SDK, API version, model ID/deployment.
2. **Identify operation:** chat, embedding, image, transcription, TTS, or vector store.
3. **Check capabilities:** does the provider/model support the operation, options, streaming, and usage fields?
4. **Check effective configuration:** which options were sent, defaulted, or ignored by the adapter?
5. **Inspect response metadata:** is the field absent, null, zero, empty, or redacted?
6. **Verify provenance:** provider-reported, application-measured, locally estimated, or billing export?
7. **Check instrumentation:** do built-in observations support this implementation; are registry/exporters receiving it?
8. **Verify semantics:** are units, input/output direction, batch/request scope, or total/component splits confused?
9. **Check quality:** is the response valid and meeting business criteria?
10. **Check cost:** pricing version, billing basis, retries, and invoice reconciliation.
11. **Replay fixtures:** run identical inputs against old and new providers/versions and compare outputs and metadata.
12. **Record drift:** update capability profiles and contract tests; never alter history to conceal changes.

### Investigation Example

After switching embeddings from OpenAI to another implementation, the dashboard stops showing `gen_ai.client.token.usage`:

- Do not conclude the new model uses zero tokens.
- Verify whether the new implementation has built-in embedding observations in the Spring AI 2.1.0 table.
- Inspect response metadata for usage.
- If usage is present in the response yet the counter is missing, check the adapter/`ObservationRegistry`.
- If the provider omits usage, mark `NOT_REPORTED` or `NOT_SUPPORTED`, and rely on billing exports for reconciliation.
- You can still time model calls with an app `Timer`, but do not name that metric identically to built-in `gen_ai.client.operation` if semantics differ.

## 21. Practice Exercises

1. **Missing vs. zero:** a provider omits `output_tokens`. Should you store `0`, `null`, or a specific status? Why?
2. **Provider capability:** a model exposes a transcription API without built-in observations. Distinguish API support from instrumentation support.
3. **Usage totals:** a provider returns `total_tokens=1,200` with no input/output split. Which conclusions are valid and which are invalid?
4. **Images:** a model returns URLs without image usage. List application metrics you can capture and billing data to reconcile against.
5. **Audio:** STT Provider A returns transcript chunks while Provider B returns one complete transcript. What should the adapter normalize and what should it preserve?
6. **Embeddings:** Model B returns 768-dimensional vectors while the index expects 1,024. Why shouldn't you zero-pad to continue?
7. **Redaction:** transcripts are absent from traces due to policy. Why shouldn't that be treated as an instrumentation failure?
8. **Fallback:** Provider A supports diarization while Provider B does not. Design a policy so fallback never silently drops speaker labels.
9. **Cost:** a provider reports 800 audio seconds while its price sheet bills rounded-up minutes. Show the conversion and where to store the rounding rule.
10. **Contract tests:** write three assertions ensuring a provider adapter never turns `NOT_REPORTED` into `REPORTED_ZERO`.
11. **Observability:** HTTP spans appear without `gen_ai.client.operation`. List causes to investigate.
12. **Provider drift:** after an SDK upgrade, usage coverage drops from 95% to 60%. Design an investigation playbook.
13. **Cardinality:** why must response IDs and prompts never become Prometheus labels?
14. **Version matrix:** build a table of version × provider × model × operation × capability × observation × usage status for your system.

## References

- [Spring AI 2.1.0 – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): supported provider scopes for `EmbeddingModel`, `ImageModel`, TTS, and Transcription; observations, usage, cardinality, and data protection.
- [Spring AI – Model APIs](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/models/index.html): shared interfaces and provider-specific options; snapshot pages may change relative to stable releases.
- [Spring AI 2.1.0 – Text-to-Speech API](https://docs.spring.io/spring-ai/reference/api/audio/speech.html): shared TTS API and provider implementations.
- [Spring AI 2.1.x – Transcription API](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/models/audio/transcription.html): `TranscriptionModel`, response metadata, and provider-specific options; cross-check against your active stable release.
- [Spring AI – Choosing a Model Provider](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/get-started/choose-provider.html): hosted/local providers, switching, and provider-specific options.
- [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, registries, tags, and histograms.
- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): distributed tracing, sampling, and exporters.
- [OpenTelemetry – Semantic Conventions for Generative AI](https://opentelemetry.io/docs/specs/semconv/gen-ai/): semantics of GenAI attributes and operations.

> **Version Note:** The built-in observability table in this lesson comes from Spring AI 2.1.0 stable. Several provider API links reference the 2.1-SNAPSHOT branch to illustrate that capabilities evolve; do not treat snapshots as contracts for stable releases. In production, verify the exact BOM, provider adapter, model/deployment, and runtime telemetry. Extended provider matrices, normalized schemas, app metrics, and test examples are illustrative designs, not results of executed project integration tests.
