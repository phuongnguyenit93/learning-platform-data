# Distinguishing Token Counts, Images, Audio Duration, and Billing Units

## 1. Why One Usage Number Cannot Cover Every Data Type

A Spring AI application can perform several kinds of work within a single request:

- Sending text to `ChatModel` to generate an answer.
- Sending one or more images for model analysis.
- Generating new images from a prompt.
- Converting audio to text (transcription/STT).
- Converting text to speech (TTS).
- Embedding text into vectors for search.

When operations teams look at a dashboard showing **usage = 12,000** and ask: "Is 12,000 tokens, images, or audio seconds?", if the system summed every number into one shared counter, the answer may no longer be recoverable.

**Tokens, image counts, and audio duration are different units.** One million text tokens cannot be directly compared to one thousand images or 60 minutes of audio. Even if a provider internally converts certain modalities into tokens, that does not mean every API or pricing schedule bills the same way.

The lesson **"Distinguishing Token Counts, Images, Audio Duration, and Billing Units"** belongs to the **Embeddings and Multimodal** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module focuses on evaluating Spring AI application quality using datasets, relevance criteria, fact checking, and RAG or tool-calling tests; while tracking metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

After this lesson, you will be able to:

1. Distinguish input/output units by modality.
2. Read usage from responses/observations without over-extrapolating.
3. Map usage onto the provider's actual billing units.
4. Build a cost ledger with pricing schedule versions and data status.
5. Design metrics, traces, and tests to avoid double counting or missing costs.

## 2. Four Conceptual Layers: Data, Usage, Billing, and Outcome

Before calculating cost, separate four layers:

| Layer | Question | Example |
| --- | --- | --- |
| **Input/output volume** | How much data did the app send or receive? | 4 images, 90-second audio file, 2,000 characters |
| **Provider-reported usage** | Which units did the provider report consuming? | 3,200 input tokens, 90 audio seconds, 4 image units |
| **Billing basis** | Which unit and rate does the invoice bill by? | USD/1M tokens, USD/minute, USD/image by size |
| **Business outcome** | Did the task complete and produce usable output? | Acceptable transcript, saved image, grounded answer |

These layers are related, not interchangeable.

For instance, a 90-second audio file may be sent in one STT request. The provider may report usage in audio seconds or audio tokens; the application may measure file size in bytes. **90 seconds, byte count, and audio tokens are not three ways of writing the same quantity.**

Similarly, a request asking for four generated images may return three images; of those, two download and persist cleanly. Billing may be based on generated images, request count, or a custom rule. You cannot infer the invoice from the final number of files delivered to the user.

```mermaid
flowchart TD
    A["Input / output data"] --> B["Observed volume"]
    B --> C["Provider-reported usage"]
    C --> D["Provider billing rules + price version"]
    D --> E["Estimated / invoiced cost"]
    A --> F["Validation and business outcome"]
    E --> G["Cost per successful outcome"]
    F --> G
```

A good observability system preserves the link from **request → provider call → usage → billing calculation → business outcome**, rather than storing a unitless usage field.

## 3. Tokens Are Tokenizer Units, Not Word or Character Counts

A token is the unit a model/tokenizer uses to represent content. One token may correspond to a word, part of a word, punctuation, or a character sequence. Therefore:

- 1,000 characters do not necessarily equal 1,000 tokens.
- 1,000 words do not necessarily equal 1,000 tokens.
- The exact same text can yield different token counts across models/tokenizers.
- Changing formatting, metadata, system prompts, or tool schemas alters input token counts.

In a text model call, common usage types include:

| Unit | Meaning |
| --- | --- |
| **input_tokens / prompt_tokens** | Input tokens as defined by the provider |
| **output_tokens / completion_tokens** | Generated tokens |
| **total_tokens** | Total tokens per the response contract |
| **cached_tokens** | Input portion served via provider caching, if applicable |
| **reasoning_tokens** | Reasoning-type tokens if disclosed by the provider |
| **audio_tokens** | Tokens tied to audio processing if the API/provider uses this unit |
| **image_tokens** | Tokens representing image inputs if the API/provider reports this usage type |

Field names and calculation rules vary across providers/models. Do not assume every response includes all of the fields above.

**Do not add `total_tokens` to `input_tokens` and `output_tokens`** if `total` already encompasses both. Likewise, do not add cached tokens again if the provider already counts them inside input totals; read the specific usage definitions.

### Token Counts Can Be Provider-Reported or App-Estimated

Two sources must carry distinct labels:

- **Provider-reported:** extracted from response metadata or the provider's usage API.
- **Locally estimated:** counted by the application via a tokenizer/heuristic prior to sending the request.

An estimate useful for enforcing context limits does not automatically equal billable tokens. If storing both, use distinct fields such as **reportedInputTokens** and **estimatedInputTokens** without overwriting one with the other.

## 4. Images: Counting Files Is Not Enough to Know Processing or Cost

For input images, application-measurable attributes include:

- number of images sent;
- pixel dimensions (width × height);
- file format and byte size;
- number of images accepted by the model;
- detail/resolution level or processing mode if supported by the API.

However, **one image does not necessarily map to one fixed billing unit**. Depending on model and provider, images may be billed by:

- image count;
- resolution or quality tier;
- internal crops/patches/tiles;
- image tokens or token equivalents;
- request count or a combination of factors.

A 256×256 image and a 4,000×3,000 pixel image can generate very different workloads. One API may normalize/resize images before model ingestion; another may tile images into multiple regions. Simply counting **input_images = 1** misses total consumption.

### Input Images and Generated Images Are Two Distinct Workloads

| Type | Data Direction | Example Metrics |
| --- | --- | --- |
| **Image understanding** | App sends images to model | `input_images`, pixels, image tokens if provider reports |
| **Image generation** | Model creates images for app | `requested_images`, `returned_generations`, size, quality |
| **Image editing** | App sends source image plus edit request | `source_images`, `generated_outputs`, mask/reference inputs if any |

Do not sum input images and generated images into **images_processed** without an explicit definition. An image-editing call may have one input image and one generated image; they play different roles and are billed differently.

### Example

A user uploads three product images. The API returns a successful response and model usage reports **image_tokens = 2,400**. The application records:

- `input_images` = 3;
- `input_bytes` = total file size;
- `reported_image_tokens` = 2,400 if genuinely reported by the provider;
- `model_calls` = 1.

Never record **2,400 tokens per image** if the response only reported a batch total. Nor should you divide evenly into 800 tokens/image and label it a measured usage figure.

## 5. Audio: Duration, Audio Tokens, and Text Tokens

Audio typically involves at least two data representations:

1. **Waveform/audio payload:** file or stream containing audio.
2. **Associated text:** input/output transcripts, or input text passed to TTS.

An API may bill by audio duration (seconds/minutes), audio tokens, text tokens, characters, or other units. TTS and STT can have completely different billing bases.

| Task | Input | Output | Units You May Need to Track |
| --- | --- | --- | --- |
| STT / transcription | Audio | Transcript | Input audio seconds, audio tokens, transcript chars/tokens |
| TTS / speech generation | Text | Audio | Input text chars/tokens, output audio seconds/audio tokens |
| Realtime audio | Audio stream and/or text | Audio/text stream | Input/output audio duration, tokens, session duration |
| Audio understanding | Audio | Text/labels/summary | Audio duration, audio tokens, output text tokens |

**File size does not equal duration.** Compressed audio has variable bitrates, sample rates, and codecs. You cannot divide byte count by an arbitrary constant to determine exact audio length in seconds.

To measure duration, use a metadata reader/decoder suited to the codec, sample rate, channel count, and frame count. For streaming audio, define duration by actual audio received/processed, not how long the user kept a connection open.

### Keep STT and TTS Usage Directions Separate

- STT typically focuses on **audio input duration** and provider input usage.
- TTS typically focuses on **text input** and **audio output duration/bytes**.
- A realtime session may have both audio input and output; keep the two fields separate.

If a dashboard only displays **audio_seconds**, viewers will not know whether it reflects user-submitted audio or model-synthesized speech.

## 6. Units the Application Should Collect Before Billing

A general volume schema may contain independent fields:

| Field | Unit | Example |
| --- | --- | --- |
| `input_text_chars` | characters | 4,500 |
| `reported_input_tokens` | tokens | 1,200 |
| `reported_output_tokens` | tokens | 600 |
| `input_images` | images | 3 |
| `input_image_pixels` | pixels | total pixels per app definition |
| `output_images_requested` | images | 4 |
| `output_images_returned` | images | 3 |
| `input_audio_duration_ms` | milliseconds | 90,000 |
| `output_audio_duration_ms` | milliseconds | 45,000 |
| `audio_bytes_uploaded` | bytes | 1,800,000 |
| `audio_bytes_returned` | bytes | 900,000 |
| `model_calls` | calls | 1 |
| `successful_artifacts` | artifacts | 2 |

Not all of these fields come built-in from a Spring AI response. Several must be measured at the upload API, decoder, image processor, response validator, or storage layer.

**Keep unit conventions explicit:** track internal durations in milliseconds for precision; when billing per minute, convert to minutes using the provider's exact rounding rules. Use bytes or MiB consistently; avoid writing "MB" without specifying decimal vs. binary when precision matters.

## 7. Provider-Reported Usage in Spring AI: Reading Its Limits Accurately

Spring AI provides abstractions for chat, image, audio, and embeddings, yet **no single generic usage field guarantees every modality and provider returns the same unit type**.

For example:

- Chat responses can supply token usage via model metadata.
- Embedding responses can include usage when supported by the provider.
- Image responses may contain usage metadata, though not every provider reports tokens or image units by default.
- Audio models may emit operation observations; token or duration usage depends on the API/provider.
- Some providers expose billing usage via a separate API or post-hoc invoice.

Spring AI observability docs define **gen_ai.client.operation** and **gen_ai.client.token.usage**. The name token usage **does not mean every image or audio item must be expressed in tokens**. If a provider omits token usage, the counter may not increment. If a provider reports duration or image counts via a separate API, add adapter/app instrumentation to capture it.

### Do Not Confuse Generic Usage with Every Billing Unit

A `Usage` object exposing `promptTokens`, `completionTokens`, and `totalTokens` is only meaningful under the contract of the API that returned it. You cannot derive from `totalTokens`:

- how many input images were processed;
- how many seconds of audio TTS generated;
- how many minutes of audio STT processed;
- storage or network egress costs;
- total persisted artifacts.

Read metadata from the matching model response and provider usage API. When absent, mark it **UNAVAILABLE** or **NOT_REPORTED**.

## 8. Billing Basis: What Does the Provider Charge For?

A provider may publish multiple pricing structures for the same model or modality. A billing basis may be:

| Billing Basis | Illustrative Rate Unit | Applies To |
| --- | --- | --- |
| Input tokens | USD / 1 million input tokens | Text or tokenized multimodal input |
| Output tokens | USD / 1 million output tokens | Text generation |
| Cached input tokens | USD / 1 million cached tokens | When provider offers dedicated cache pricing |
| Image units | USD / image | Image generation or certain vision APIs |
| Resolution/quality tier | USD / image by tier | Image generation |
| Audio duration | USD / minute or second | STT/TTS when provider bills by duration |
| Audio/text tokens | USD / million tokens | Token-billed audio models |
| Characters | USD / 1 million characters | Certain speech services |
| Request/session | USD / request or session | Per-call or session-duration services |
| Storage/egress | USD / GB or request | Artifact storage and transfer, not model usage |

These are **common unit types**, not an assertion that any specific provider applies all of them.

Pricing schedules can vary by date, region, model snapshot, batch mode, service tier, caching, quality, dimensions, or account type. Therefore, every cost record must capture **pricing version or effective date**.

### Never Apply One Modality's Price Table to Another

Do not apply text token rates to image tokens if the provider has a separate rate. Do not apply per-character TTS rates to per-minute STT. Do not bundle object storage or bandwidth into model rates. Keep cost line items separate for invoice reconciliation.

## 9. Unit-Safe Cost Estimation Formulas

A formula is valid only when **usage unit and price unit match**.

When priced per million tokens:

```text
Cost =
    ReportedTokens / 1,000,000
    * PricePerMillionTokens
```

When priced per audio minute:

```text
Cost =
    BillableAudioSeconds / 60
    * PricePerMinute
```

When priced per image:

```text
Cost =
    BillableImageCount
    * PricePerImage
```

When priced per character:

```text
Cost =
    BillableCharacters / 1,000,000
    * PricePerMillionCharacters
```

**Never invent rounding rules** before checking whether the provider bills per exact second, per started minute, per time block, or raw duration. For instance, 61 seconds might be billed as 61/60 minutes or rounded up to two minutes under a specific service's rules. Those yield different totals.

### Hypothetical Numerical Example

The figures below illustrate the arithmetic only and **are not current provider prices**:

| Task | Hypothetical Usage | Hypothetical Rate | Estimated Cost |
| --- | --- | --- | ---: |
| Text input | 800,000 tokens | 0.30 USD / 1M | 0.24 USD |
| Text output | 120,000 tokens | 1.20 USD / 1M | 0.144 USD |
| Image generation | 12 billable images | 0.04 USD / image | 0.48 USD |
| STT | 90 audio minutes | 0.006 USD / minute | 0.54 USD |
| TTS | 30 minutes audio output | 0.012 USD / minute | 0.36 USD |

Do not sum the five lines above into "total token usage." You may sum **monetary costs** once normalized to the same currency and time period, while retaining the breakdown by modality and billing basis.

## 10. Example Cost Ledger: One Record per Provider Call

An event should state its units explicitly:

```json
{
  "eventId": "usage-20261127-001",
  "traceId": "trace-audio-204",
  "provider": "provider-A",
  "model": "model-v3",
  "operation": "transcription",
  "modality": "audio",
  "usage": {
    "unit": "audio_seconds",
    "quantity": 90.0,
    "source": "provider_reported"
  },
  "billing": {
    "basis": "per_audio_minute",
    "priceVersion": "pricing-2026-11",
    "unitPrice": 0.006,
    "priceUnit": "USD/minute",
    "currency": "USD",
    "estimatedCost": 0.009
  },
  "executionStatus": "SUCCESS",
  "billingStatus": "ESTIMATED"
}
```

This record is an **application-designed schema**, not default JSON from Spring AI. Using 90 seconds at 0.006 USD/minute yields 1.5 minutes × 0.006 = 0.009 USD if the provider bills per exact second. If the provider rounds up to full-minute blocks, apply that rule instead.

Minimum recommended fields:

- Unique IDs for the event, request/trace, and attempt.
- Provider, model, operation, modality.
- Usage quantity, unit, and source (provider-reported vs. local estimate).
- Billing basis, price version, currency, and unit rate.
- Estimated cost and invoice reconciliation status.
- Execution status, retry count, and occurrence timestamp.

If a single business request makes multiple model calls (e.g., STT → ChatModel → TTS), create a separate record per provider call. A parent business request can aggregate child event costs without erasing the underlying breakdown.

## 11. Java: Modeling Usage with Explicit Units

Avoid unitless usage numbers. An application-defined record model can look like this:

```java
import java.math.BigDecimal;
import java.util.Currency;

public record UsageAmount(
        String modality,
        String unit,
        BigDecimal quantity,
        String source) {

    public UsageAmount {
        if (modality == null || modality.isBlank()) {
            throw new IllegalArgumentException("Missing modality");
        }
        if (unit == null || unit.isBlank()) {
            throw new IllegalArgumentException("Missing unit");
        }
        if (quantity == null || quantity.signum() < 0) {
            throw new IllegalArgumentException("Invalid usage");
        }
        if (source == null || source.isBlank()) {
            throw new IllegalArgumentException("Missing usage source");
        }
    }
}

public record PriceRate(
        String unit,
        BigDecimal pricePerUnit,
        Currency currency,
        String priceVersion) {
}

public final class CostCalculator {

    private CostCalculator() {
    }

    public static BigDecimal estimate(
            UsageAmount usage, PriceRate price) {

        if (!usage.unit().equals(price.unit())) {
            throw new IllegalArgumentException(
                    "Usage unit does not match billing unit");
        }
        if (price.pricePerUnit().signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }

        return usage.quantity()
                .multiply(price.pricePerUnit());
    }
}
```

This is a minimal model for **one usage unit and one unit rate sharing the same unit**. When a provider bills per million tokens or per minute, store rates in the normalized base unit (e.g., USD/token or USD/second) or add a tested conversion step. Never let `CostCalculator` guess rounding or unit conversions.

In a Java project, each public top-level type (`UsageAmount`, `PriceRate`, and `CostCalculator`) lives in its own file; the code block groups them together for readability.

In production, `UsageAmount` should also include provider, model, operation, `requestId`, `attempt`, `observedAt`, and `priceVersion`; the record above simply illustrates unit-typed design.

### Safety Rules for Conversions

- Convert seconds to minutes only after confirming the billing basis.
- Use `BigDecimal` for money with documented scale/rounding rules.
- Never convert images to tokens unless the provider publishes an official mapping.
- Never convert bytes to audio seconds using an assumed bitrate.
- Never coerce `UNAVAILABLE` into quantity `0`.
- Never multiply by a price when units do not match.

## 12. Measuring Usage by Modality at the Application Layer

Suggested metrics:

| Application-Defined Metric | Valid Unit / Label | Purpose |
| --- | --- | --- |
| `app.ai.usage.text.tokens` | Token counter | Token usage when from a trusted source |
| `app.ai.usage.images.input` | Image counter | Number of input images |
| `app.ai.usage.images.output` | Image counter | Number of images returned by model |
| `app.ai.usage.audio.input.seconds` | Seconds counter | Input audio duration |
| `app.ai.usage.audio.output.seconds` | Seconds counter | Output audio duration |
| `app.ai.usage.audio.input.bytes` | Bytes counter | Size of received audio files |
| `app.ai.usage.audio.output.bytes` | Bytes counter | Size of returned audio |
| `app.ai.cost.estimated` | Monetary counter split by currency | Estimated cost |
| `app.ai.cost.unavailable` | Event counter | Insufficient data to calculate cost |
| `app.ai.usage.missing` | Event counter | Provider omitted expected usage |

These are **proposed application metrics**, not built-in Spring AI metrics. Clarify whether counters increment per provider call or per logical request, especially around retries.

### Cardinality and Data Protection

Metric tags should come from bounded value sets, such as:

- `modality=text/image/audio`;
- `operation=chat/embedding/image_generation/transcription/text_to_speech`;
- `usage_source=provider_reported/estimated/unavailable`;
- `outcome=success/error/cancelled`.

Never place `userId`, `traceId`, prompts, transcripts, image URLs, filenames, or document IDs into metric labels. Unique identifiers belong in access-controlled traces/logs.

Do not create an `app.ai.usage.total` metric summing tokens, images, seconds, and bytes into one number. If you want an aggregate metric, make it explicitly **converted monetary cost** or a clearly defined business KPI.

## 13. Prometheus: Track Each Unit Without Mixing Them

Assuming the application exports counters per modality, sample queries include:

**Input images per minute:**

```promql
sum by (provider, model) (
  rate(app_ai_usage_images_input_total[5m])
) * 60
```

**Input audio seconds per minute:**

```promql
sum by (provider, model) (
  rate(app_ai_usage_audio_input_seconds_total[5m])
) * 60
```

**Input text tokens per minute:**

```promql
sum by (provider, model) (
  rate(app_ai_usage_text_input_tokens_total[5m])
) * 60
```

Actual Prometheus metric names may be normalized from Micrometer names by the registry. Only include `provider` and `model` labels if managed with bounded cardinality; if deployment IDs have high cardinality, use a bounded profile label or traces instead.

Do not sum these three results into a single "units/minute" number. You can display all three charts on one dashboard to monitor load, keeping each unit axis separate.

### Tracking Missing Telemetry

A `usage_missing_total` counter is valuable when a provider is expected to report usage per the adapter contract yet omits it. Before alerting, distinguish:

- provider does not support usage reporting;
- provider supports it, but this specific response omitted it;
- instrumentation failed to forward usage to the metric;
- exporter/registry has not scraped yet;
- request did not complete or was cancelled.

A strong dashboard pairs **usage coverage** (percentage of calls with usage) alongside total usage. If usage coverage drops after an adapter upgrade, cost estimates derived from metrics will underreport even when traffic stays steady.

## 14. Retries, Batching, Caching, and Partial Failures Affect Accounting

Costs must be tied to **provider call attempts**, not just logical business requests.

For example, an STT request times out after the provider already received the audio file. The application retries and the second attempt succeeds. Depending on the provider, the first attempt may or may not be billed. Never assume every timeout is free.

| Case | What to Record |
| --- | --- |
| Retry after timeout | Each attempt, provider status, and potential billability |
| Multi-input batch | Call-level usage; separate item mapping |
| Cache hit | Whether a new model call occurred or a cached result was reused |
| Partial output | Items/images/audio chunks returned vs. valid artifacts |
| Client cancel | How much of the stream was consumed and whether the provider bills it |
| Storage failure | Model cost may still accrue even if the artifact was not delivered |
| Provider omits usage | Unavailable status; reconcile separately against billing API |

**Never count the same provider usage event twice.** If events travel over a message queue with consumer retries, enforce a unique `eventId` and idempotency in the cost ledger.

For batches, do not split batch-wide token/image usage evenly across items and store those figures as provider-reported if the provider gave no per-item breakdown. Proportional estimates are fine if explicitly tagged as estimated along with the allocation method.

## 15. From Usage to Cost per Successful Outcome

Operations teams care not only about total spend, but also about **the cost to complete one usable unit of work**.

Example image generation pipeline:

- 100 model calls;
- 180 images returned by the provider;
- 170 images pass validation;
- 160 images persist cleanly;
- reconciled provider cost is 12 USD;
- storage/egress cost is 1.50 USD.

Then:

- Provider cost / generated image = 12 / 180 = 0.0667 USD.
- Provider cost / persisted image = 12 / 160 = 0.075 USD.
- Total cost / persisted image = (12 + 1.50) / 160 = 0.084375 USD.

This is a **hypothetical example**. Define the denominator clearly: requested, returned, validated, or persisted. Using `requestedImages` captures failure overhead in efficiency; using `persistedImages` reflects the cost per usable delivered artifact.

Similarly for STT:

- cost / audio minute processed;
- cost / accepted transcript;
- cost / minute of accurate transcription (meeting a WER/CER threshold).

For TTS:

- cost / generated audio minute;
- cost / playable audio artifact;
- cost / successful spoken response.

The outcome unit should reflect real business goals. A badly garbled transcript should not count as a successful STT outcome merely because the model returned a non-empty string.

## 16. Java: Recording Missing Usage Explicitly

Never use `0` to represent both "used nothing" and "unknown usage." You can model this as:

```java
import java.math.BigDecimal;

public record ReportedUsage(
        String unit,
        BigDecimal quantity,
        UsageState state) {

    public enum UsageState {
        REPORTED,
        ESTIMATED,
        UNAVAILABLE
    }

    public static ReportedUsage unavailable(String unit) {
        return new ReportedUsage(unit, null, UsageState.UNAVAILABLE);
    }
}
```

When storing records:

- `REPORTED`: provider/API explicitly reported the quantity;
- `ESTIMATED`: application computed it using a tokenizer, metadata, or estimation rule;
- `UNAVAILABLE`: no reliable data available;
- `0` is recorded only when the source genuinely reports zero usage under its contract.

If you need a cost estimate when usage is unavailable, derive a separate estimate from app telemetry (such as measured duration) **only when the pricing schedule has a matching billing basis**. Never overwrite provider-reported usage with an estimate.

## 17. Testing the Cost Calculator and Usage Ingestion

A test suite should cover:

| Test Case | Expectation |
| --- | --- |
| Token count and price per token sharing unit | Cost calculated accurately |
| Audio seconds and price per minute | Accurate 60 seconds/minute conversion |
| Image count and price per image | Cost reflects billable image count |
| Unit mismatch | Rejected rather than producing a bogus amount |
| Usage unavailable | Not coerced to 0 |
| Retry with same event ID | Ledger does not double-count |
| Price version change | Uses rate active at event timestamp |
| Provider emits `total` plus `input`/`output` | No double counting |
| Partial image output | Separates requested, returned, and persisted |
| Audio duration rounding | Follows provider rules without arbitrary rounding |
| Cache hit | Does not record a new model call when none occurred |
| Mixed currencies | Never summed directly before conversion |

JUnit example for unit enforcement:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.util.Currency;

import org.junit.jupiter.api.Test;

class CostCalculatorTest {

    @Test
    void calculatesUsageWithMatchingUnit() {
        UsageAmount usage = new UsageAmount(
                "audio", "minute",
                new BigDecimal("1.5"), "provider_reported");

        PriceRate price = new PriceRate(
                "minute", new BigDecimal("0.006"),
                Currency.getInstance("USD"), "price-v1");

        assertEquals(
                new BigDecimal("0.0090"),
                CostCalculator.estimate(usage, price));
    }

    @Test
    void rejectsMismatchedUnits() {
        UsageAmount usage = new UsageAmount(
                "audio", "second",
                new BigDecimal("90"), "provider_reported");

        PriceRate price = new PriceRate(
                "image", new BigDecimal("0.04"),
                Currency.getInstance("USD"), "price-v1");

        assertThrows(IllegalArgumentException.class,
                () -> CostCalculator.estimate(usage, price));
    }
}
```

This tests pure calculator logic for illustration. Production systems also need tests for rounding, idempotency, currency conversion, pricing effective dates, and live usage payloads from adapters. This test does not prove a provider bills identically to the estimate; reconcile against billing reports/invoices.

## 18. Invoice Reconciliation and Variance Handling Workflow

A cost governance workflow can follow these steps:

1. Record a usage event per provider call, preserving IDs and attempts.
2. Persist the applicable rate, currency, and effective date at event time.
3. Compute estimated cost using exact billing basis and rounding rules.
4. Collect official billing exports/usage APIs or invoices.
5. Reconcile by provider, model, date, operation, and unit.
6. Record the delta between estimated and invoiced cost.
7. Investigate retries, caching, batching, tiers, regions, failed requests, or missing usage.
8. Update pricing versions under change control; never rewrite historical cost events without an audit trail.

Suggested reconciliation schema:

```json
{
  "provider": "provider-A",
  "period": "2026-11",
  "model": "model-v3",
  "operation": "text_to_speech",
  "estimatedCost": 42.50,
  "invoicedCost": 45.10,
  "currency": "USD",
  "delta": 2.60,
  "status": "REVIEW_REQUIRED",
  "investigation": "usage coverage, retries and pricing tier"
}
```

This is an application-defined structure, not a Spring AI standard. Across different currencies, convert using documented exchange rates with explicit sources and timestamps; never add USD and VND as the same unit.

## 19. Common Conceptual Mistakes

**"All usage is tokens."** False: image counts, audio duration, characters, requests, and storage bytes can all be distinct units.

**"Every image costs the same."** False: resolution, quality, model, crops/patches, or pricing tiers can all change the price.

**"A 10 MB audio file equals 10 minutes."** False: codecs and bitrates change the byte-to-duration relationship.

**"Missing token usage means 0."** False: the provider may omit usage, the adapter may drop metadata, or the exporter may miss data.

**"Total tokens = input + output + cached + total."** That causes double counting; always read field definitions.

**"If the model call succeeds, the artifact succeeded."** False: download, decode, validation, and storage can all fail after the provider has already billed you.

**"Retries cost nothing."** Not guaranteed; it depends on how far the provider processed the request and its billing rules.

**"Cost depends only on final delivered outputs."** Not always; providers often bill for requests/usage even when outputs fail to persist.

**"You can sum tokens, images, and audio seconds into total usage."** Physically and financially meaningless without an explicit conversion rule. You can sum **cost** in a shared currency, not raw quantities across different units.

**"An estimate equals the invoice."** An estimate is a calculation from available telemetry; the provider invoice/billing record is the final source of truth.

## 20. Investigation Playbook When Usage and Cost Dashboards Diverge

| Symptom | Possible Cause | Verification Step |
| --- | --- | --- |
| Token counter drops while invoice rises | Provider bills by audio/image unit or usage not exported | Billing basis, provider usage API |
| Input images increase, image tokens unchanged | Resolution/processing changed or token field absent | Image metadata, provider response |
| High audio duration, low token count | Provider bills per minute or adapter omits audio usage | Duration decoder, billing export |
| Cost estimate lower than invoice | Retries, tiers, cache, price version, missing usage | Call attempts and pricing history |
| Cost estimate higher than invoice | Cache discounts, batch discounts, free tier, unbilled failures | Provider invoice and billing policy |
| Single request billed twice | Queue redelivery or consumer retry | Event ID and idempotency |
| Cost per successful outcome rises | Usable artifact/transcript rate dropped | Outcome counts, quality metrics |
| Model latency flat while cost rises | Size/quality/duration/input tokens changed | Request options and usage units |
| Usage = 0 after adapter swap | Metadata mapping lost | Response metadata and exporter |
| Nonsensical usage totals | Summing raw units or summing `total` with components | Schema definitions and aggregation |

During investigations, never alter historical figures just to force charts to match the invoice. Preserve **original estimate, actual invoice, delta, and root cause** so you can refine the calculator next cycle.

## 21. Practice Exercises

1. **Tokens vs. characters:** a request contains 3,000 characters while the tokenizer reports 820 input tokens. Why can't you use 3,000 for token billing?
2. **Input images:** a user uploads two images with different resolutions. List the volume and usage fields to track separately.
3. **Generated images:** a request asks for 4 images, the model returns 3, and storage persists 2. Name the appropriate counters and explain the denominator for cost per artifact.
4. **Audio duration:** an 8 MB audio file lacks codec metadata. Can you infer its duration? Which tools/metadata are required?
5. **STT/TTS:** why do you need separate `audio.input.seconds` and `audio.output.seconds` metrics instead of a single `audio.seconds`?
6. **Billing units:** 90 seconds of audio at a hypothetical rate of 0.006 USD/minute. Compute cost if the provider bills per exact second; explain how the result changes if the provider rounds up to full minutes.
7. **Usage unavailable:** the provider omits token usage. Design the state tracking and fallback data source if billing is based on audio duration.
8. **Retries:** a provider call times out and the app retries. What telemetry must be recorded to know the first attempt may still have incurred charges?
9. **Double counting:** a provider reports `input=100`, `output=20`, `total=120`. Why shouldn't you sum them to 240?
10. **Cost per successful outcome:** total cost is 15 USD, 200 artifacts requested, 180 generated, and 150 persisted. Compute cost/requested, cost/generated, and cost/persisted.
11. **Schema design:** craft a JSON event for an STT request featuring `audio_seconds`, `provider_reported`, and per-minute billing basis.
12. **Prometheus:** propose three separate charts for text tokens, input images, and audio seconds. Why must they not be summed?
13. **Invoice reconciliation:** estimated cost is 42.50 USD while the invoice is 45.10 USD. List at least five causes to investigate.
14. **Quality-aware cost:** STT becomes 20% cheaper while WER doubles. Propose how to report cost per qualifying transcript.
15. **Spring AI abstraction:** why is `Usage.getTotalTokens()` insufficient for computing all `ImageModel`/`AudioModel` costs?
16. **Security:** which fields must never become Prometheus labels or be logged publicly when observing audio/images?

## References

- [Spring AI – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): model operation observations, token usage, and provider-dependent limits.
- [Spring AI – Chat Models](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): chat model request/response and usage metadata.
- [Spring AI – Image Model API](https://docs.spring.io/spring-ai/reference/api/imageclient.html): image requests, responses, and image generation implementations.
- [Spring AI – Audio Transcription](https://docs.spring.io/spring-ai/reference/api/audio/transcriptions.html): transcription models and audio inputs.
- [Spring AI – Text-to-Speech](https://docs.spring.io/spring-ai/reference/api/audio/speech.html): TTS models, options, and audio outputs.
- [Spring AI – Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings.html): embedding requests/responses and provider-supported usage.
- [Spring Boot – Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer counters, timers, distribution summaries, and Prometheus.
- [OpenAI API Pricing](https://openai.com/api/pricing/): example showing how rates depend on model and usage type; always check live pricing at deployment time.
- [Google AI Pricing](https://ai.google.dev/gemini-api/docs/pricing): reference on how billing units can differ by model and modality.

> **Pricing and Version Note:** All rates and numerical examples in this lesson are hypothetical illustrations of the math, not current vendor quotes. Billing units, usage metadata, and rounding rules change across providers, models, regions, and dates. Spring AI supplies abstractions and instrumentation within implementation-supported boundaries; applications must verify actual responses, provider billing docs, and invoices. This lesson is a guide, not an executed benchmark or live invoice reconciliation.
