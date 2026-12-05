# Collecting End-of-Stream Usage and Handling Incomplete Responses in Spring AI

> **Chapter:** Streaming and Asynchronous Processing  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluate Spring AI applications using datasets, relevance criteria, fact checking, RAG testing, and tool calling; simultaneously measure metrics, traces, tokens, cost, and latency to detect quality regressions across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **why token usage may arrive only at the end of a stream**, appear only on certain events, or be completely absent from the provider response.
2. Distinguish content `Flux<String>` from `Flux<ChatResponse>` and **usage metadata**; know when to observe the full response instead of plain text alone.
3. Design a **per-subscription / per-model-attempt collector** to capture final usage or provisional snapshots without double-counting cumulative values.
4. Properly handle **completed, empty, errored, cancelled, truncated, and fallback** responses and missing usage without defaulting tokens or cost to 0.
5. Write Java/Reactor examples, test with `StepVerifier`, emit metrics, persist provenance, and calculate conditional costs.
6. Evaluate **complete answers and partial outputs** with separate rubrics; link results to RAG evidence, tool calls, model/prompt versions, and traces.

## 1. Why "Having Text" Does Not Mean "Having Usage"

Streaming lets you display content while the model is still generating. Data typically arrives as **events/chunks**. Each event may carry text, part of a tool call structure, metadata, or a finish signal. You cannot assume that the event carrying the first text also carries the final token usage.

Suppose a hypothetical model stream:

```text
T = 0 ms    subscribe / start model attempt
T = 180 ms  event #1: text = "Per "
T = 220 ms  event #2: text = "policy..."
T = 900 ms  event #3: text = " [1]."
T = 930 ms  event #4: finish_reason = stop
T = 940 ms  event #5: usage = input=1200, output=170, total=1370
T = 950 ms  onComplete
```

If an application consumes only text events, it may miss event #5 because it **carries no displayable content**. If the consumer cancels at 700 ms, the final usage event may **never arrive**, even though the provider has already processed some tokens.

Depending on the provider, SDK, and Spring AI version, usage may appear:

- In the metadata of a `ChatResponse` at the end of the stream.
- In a dedicated metadata-only event after text has finished.
- Across multiple progressively updated usage snapshots; sometimes snapshots are only estimates.
- Only in a summary response or via an out-of-band billing/usage API.
- Absent upon cancellation, network errors, or responses cut off before the final event.

**Principle:** *Not receiving usage* means **no reliable usage measurement is available**, not that the model used **0 tokens**.

```mermaid
flowchart TD
    A["subscribe to Flux<ChatResponse>"] --> B["Multiple response events"]
    B --> C["Displayable content?"]
    B --> U["Usage metadata?"]
    C --> D["Emit delta to UI"]
    U --> E{"Usage type?"}
    E -->|Cumulative snapshot| P["Keep latest snapshot"]
    E -->|Authoritative final| F["Keep final usage"]
    E -->|None| N["Do not fill in 0"]
    B --> T{"Terminal signal"}
    T -->|Complete| Q["Classify complete + usage state"]
    T -->|Error| R["Classify partial/error + usage state"]
    T -->|Cancel| S["Classify partial/cancel + usage state"]
    P --> Q
    F --> Q
    N --> Q
```

This diagram illustrates a collector at the **application stream boundary**. It does not assert that every provider emits a separate usage event or attaches metadata after every text event.

## 2. Four Kinds of "Completion" That Must Not Be Equated

A streaming response has at least four perspectives:

| Boundary | What Does "Complete" Mean? | What Might Still Be Missing? |
| --- | --- | --- |
| **Provider generation** | Provider reports a finish reason such as stop, length, or tool handoff | Usage, full receipt of final content, delivery status |
| **Reactor subscription** | Publisher at the observed point emits `onComplete` | Semantic completeness, token usage, client receipt of everything |
| **HTTP/SSE delivery** | Server completes transmission at the transport boundary | Browser rendering or user reading |
| **User answer** | Final answer covers all required facts/citations per contract | Sufficient evidence, factual accuracy |

A model may emit `onComplete` normally while the answer was **truncated due to an output token limit** if the finish reason is `length`. That is an operational success at the subscription layer, not necessarily a **complete answer**.

Conversely, a stream may be cancelled downstream with `CANCEL` because the client already received the portion it needed, while the provider attempt may still have finalized usage in billing. Do not infer that the provider did not charge or that the user received an incomplete answer from `SignalType.CANCEL` alone.

### Reactor's Three Primary Terminal Signals

| `doFinally` Signal | Typical Situation | Appropriate Response State |
| --- | --- | --- |
| `ON_COMPLETE` | Publisher ends normally | *Stream* completed; also inspect finish reason and content |
| `ON_ERROR` | Provider, adapter, or operator emits an error | `PARTIAL_ERROR` if output was emitted, otherwise `FAILED_NO_OUTPUT` |
| `CANCEL` | Subscriber cancels, downstream timeout, `take`, disconnect | `PARTIAL_CANCELLED` if output was emitted, otherwise `CANCELLED_NO_OUTPUT` |

`doOnComplete` does not run on error or cancellation. Use `doFinally` to record **terminal outcomes** across all three paths; use `doOnError` to record error details. Hooks may observe **different outcomes** depending on whether they sit before or after `timeout`, `retry`, or `onErrorResume`.

## 3. Choosing the Streaming API Based on Needed Telemetry

In Spring AI versions supporting `ChatClient`, the API is typically expressed in two forms:

```java
// Suitable when you only want to send text to the UI.
Flux<String> visibleText = chatClient.prompt()
        .user(question)
        .stream()
        .content();

// Suitable when you need response metadata alongside text.
Flux<ChatResponse> responseEvents = chatClient.prompt()
        .user(question)
        .stream()
        .chatResponse();
```

This is an **API concept example**; import `Flux`, `ChatClient`, and `ChatResponse` matching your project dependencies. Depending on Spring AI version and provider, APIs may differ—especially regarding how usage is carried on each `ChatResponse`.

**Limitation of `content()`:** This stream yields extracted text content only. If an adapter delivers usage on a `ChatResponse` with no text, you cannot expect `Flux<String>` to preserve metadata. To observe usage, start from the **`ChatResponse`** stream or the corresponding provider callback/billing telemetry.

### What to Check on a Response Event

- Does `ChatResponse.getMetadata()` contain metadata?
- Does metadata carry `Usage` and token counts, or only a default/placeholder object?
- Is usage a **cumulative snapshot, per-event delta, or authoritative final record**?
- Where are `finishReason`, tool calls, or content-filter outcomes located? Are they emitted on the stream?
- Does a `ChatResponse` with metadata but no generated text pass through the adapter?
- Does usage appear in the **final model call**, per attempt, or aggregated across calls by a provider wrapper?

Some Spring AI versions expose `ChatResponse.getMetadata().getUsage()` and corresponding token count fields. **Do not assume exact getter names, presence, or finality semantics across all versions/providers.** Write your adapter against your actual dependencies and verified provider fixtures.

### Do Not Subscribe Twice Just to Get Both Text and Usage

The snippet below is risky when `ChatClient` returns a cold publisher:

```java
// DESIGN BUG: may trigger two independent model calls.
chatClient.prompt().user(question).stream().content().subscribe(ui::send);
chatClient.prompt().user(question).stream().chatResponse()
        .subscribe(usageCollector::accept);
```

These two calls are **not guaranteed to be two views of the same provider request**. They may be dispatched separately, produce different outputs, and each incur its own usage and cost. The right design is **one subscription to the shared upstream response stream**, splitting text and usage handling within **a single pipeline** or using deliberate multicasting with tested semantics.

## 4. Final Usage, Cumulative Snapshots, and Deltas Are Three Different Things

Before calculating cost or emitting metrics, an adapter must define **count semantics**.

| Usage Form | Example in Stream | How to Collect |
| --- | --- | --- |
| **Final authoritative snapshot** | End of stream reports `input=1200, output=170` | Keep as final count for that model attempt |
| **Cumulative partial snapshot** | Event 1 `output=20`, event 2 `output=80` | Keep the **latest** snapshot; do not sum 20+80 |
| **Incremental delta** | Event 1 `+20`, event 2 `+60` | Sum only if provider contract confirms **delta**, with deduplication rules |
| **Provider estimate** | SDK estimates output=140 before stream end | Record status `ESTIMATED` or `PARTIAL` |
| **No usage available** | No usage event | `UNAVAILABLE`; never substitute 0 |

Example:

```text
Event A: usage.output = 40  (cumulative)
Event B: usage.output = 90  (cumulative)
Event C: usage.output = 130 (final)

RIGHT: final output = 130
WRONG: 40 + 90 + 130 = 260
```

Even when every event contains a `usage` field, the values may be **repeated cumulative totals**. Never sum usage across events unless you have verified they are incremental deltas.

### Naming Token Counts per the Actual Contract

Providers may distinguish:

- **Input/prompt tokens** and **output/completion tokens**.
- Cached input tokens, reasoning tokens, or differently priced modalities.
- `totalTokens` reported directly, which may not equal simple addition under every pricing model.

Do not enforce `total = input + output` across every provider adapter if the usage contract includes other categories. Store token counts as reported and normalize groups only when clearly defined by the provider.

### The Final Event Is Not Necessarily the "Last Event with Text"

A metadata-only event may arrive after the last text chunk. If a collector records usage only inside `doOnNext(text)` of a `Flux<String>`, it can miss final usage. Inspect metadata **across all `ChatResponse` events**, including events that emit no text to the UI.

## 5. Designing Usage State and Incomplete Responses

A useful record separates **terminal outcome**, **content completeness**, and **usage reliability**.

| Field | Illustrative Values | Meaning |
| --- | --- | --- |
| `stream_outcome` | `COMPLETED / ERROR / CANCELLED` | Signal at the observed boundary |
| `content_state` | `COMPLETE / PARTIAL / EMPTY / UNKNOWN` | Completeness of content per contract |
| `finish_reason` | `stop / length / tool_calls / unknown` | Provider stop reason if available |
| `usage_state` | `FINAL / PARTIAL / ESTIMATED / UNAVAILABLE / INVALID` | Confidence level of token counts |
| `usage_source` | `stream_metadata / provider_billing / estimate` | Source of the figures |
| `usage_observed_at` | Event index or timestamp | When usage was observed |
| `attempt_id`, `call_id` | Model attempt identifiers | Prevents double-counting across requests/retries |

Not every pair of states lines up neatly. For example:

- `stream_outcome=COMPLETED`, `usage_state=UNAVAILABLE`: stream finished, but provider reported no usage.
- `stream_outcome=CANCELLED`, `usage_state=PARTIAL`: a snapshot arrived before the client cancelled.
- `stream_outcome=COMPLETED`, `content_state=PARTIAL`: model stopped due to length limit or tool handoff without a final answer yet.
- `stream_outcome=ERROR`, `usage_state=FINAL`: possible if usage was finalized before downstream hit a transport error; still distinguish boundaries.

### Handling Partially Emitted Content

A string like:

> "Per the policy, it must normally be submitted 3 days in advance, unless..."

may **not yet be a complete claim**. If the client cancels right after "unless", it must not be treated as a full answer and scored for completeness under the same rubric as a completed response.

Retain:

1. `partial_text` or a reference to the emitted snapshot, if permitted by security policy.
2. `emitted_content_chunk_count`, `first_content_latency`, `last_content_latency`.
3. `content_finalized=false` with `reason=cancel/error/length`.
4. Evaluate only **complete claims that appeared**; unfinished fragments keep status `NOT_JUDGED`.
5. `usage_state` independent of `content_state`: partial text guarantees neither presence nor absence of usage.

If the system streams structured JSON, a half-emitted object **is not valid JSON**. Never append a synthetic `}` to "repair" it and treat it as model-generated output; mark it `STRUCTURED_OUTPUT_INCOMPLETE` or the equivalent error state.

## 6. Java: Collector Capturing Usage per **Single Subscription** with Correct Finality

The example below uses **Java 17+ and Project Reactor**. The collector is an intermediate layer **independent of Spring AI/provider**; the `ChatResponse` adapter is responsible for extracting usage and deciding whether it is final or cumulative partial.

The design prefers the **latest final snapshot**, falling back to the **latest cumulative partial** if no final exists. The collector **does not sum deltas** because it does not know the event contract; to handle deltas, an adapter must accumulate them beforehand while verifying against duplicates/replays.

```java
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Supplier;

import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

public final class StreamUsageCollector {
    private StreamUsageCollector() {}

    public enum UsageKind {
        PARTIAL_CUMULATIVE,
        AUTHORITATIVE_FINAL
    }

    public enum UsageState {
        FINAL, PARTIAL, UNAVAILABLE
    }

    // Use nullable Long for token categories not reported by the provider.
    public record UsageSample(
            Long inputTokens,
            Long outputTokens,
            Long totalTokens,
            UsageKind kind) {

        public UsageSample {
            Objects.requireNonNull(kind, "kind");
            if (inputTokens == null && outputTokens == null
                    && totalTokens == null) {
                throw new IllegalArgumentException(
                        "Usage sample has no observed fields");
            }
            if ((inputTokens != null && inputTokens < 0)
                    || (outputTokens != null && outputTokens < 0)
                    || (totalTokens != null && totalTokens < 0)) {
                throw new IllegalArgumentException(
                        "Token counts cannot be negative");
            }
        }
    }

    public record Report(
            SignalType termination,
            UsageState usageState,
            Optional<UsageSample> usage,
            int responseEventCount,
            int extractionFailures) {}

    public static <T> Flux<T> observe(
            Supplier<Flux<T>> sourceFactory,
            Function<T, Optional<UsageSample>> extractor,
            Consumer<Report> reportSink) {

        Objects.requireNonNull(sourceFactory, "sourceFactory");
        Objects.requireNonNull(extractor, "extractor");
        Objects.requireNonNull(reportSink, "reportSink");

        // Flux.defer: fresh state for EACH subscription.
        return Flux.defer(() -> {
            AtomicReference<UsageSample> lastPartial =
                    new AtomicReference<>();
            AtomicReference<UsageSample> lastFinal =
                    new AtomicReference<>();
            AtomicInteger events = new AtomicInteger();
            AtomicInteger extractionFailures = new AtomicInteger();

            Flux<T> source;
            try {
                source = Objects.requireNonNull(
                        sourceFactory.get(), "source Flux");
            } catch (RuntimeException failure) {
                // Also terminates through doFinally(ON_ERROR).
                source = Flux.error(failure);
            }

            return source
                    .doOnNext(event -> {
                        events.incrementAndGet();
                        try {
                            Optional<UsageSample> candidate =
                                    Objects.requireNonNull(
                                            extractor.apply(event),
                                            "extractor result");
                            candidate.ifPresent(sample -> {
                                if (sample.kind()
                                        == UsageKind.AUTHORITATIVE_FINAL) {
                                    lastFinal.set(sample);
                                } else {
                                    lastPartial.set(sample);
                                }
                            });
                        } catch (RuntimeException extractionError) {
                            // Telemetry extraction must not break the UI stream.
                            // Audit/log the error safely at the recorder layer.
                            extractionFailures.incrementAndGet();
                        }
                    })
                    .doFinally(signal -> {
                        UsageSample finalValue = lastFinal.get();
                        UsageSample partialValue = lastPartial.get();
                        UsageSample selected = finalValue != null
                                ? finalValue : partialValue;
                        UsageState state = finalValue != null
                                ? UsageState.FINAL
                                : partialValue != null
                                    ? UsageState.PARTIAL
                                    : UsageState.UNAVAILABLE;

                        Report report = new Report(
                                signal, state,
                                Optional.ofNullable(selected),
                                events.get(), extractionFailures.get());
                        try {
                            reportSink.accept(report);
                        } catch (RuntimeException telemetryFailure) {
                            // Production policy: minimal log/audit
                            // without letting telemetry errors alter the stream.
                        }
                    });
        });
    }
}
```

### Reading Collector Results Correctly

- `UsageState.FINAL` is valid only when the **provider adapter confirms** a usage event as authoritative final. The collector cannot infer finality from "the last event seen".
- `PARTIAL` is the **most recent** cumulative snapshot; it is not final and does not reliably represent actual billing.
- `UNAVAILABLE` means no valid usage sample was received. If `extractionFailures > 0`, investigate the instrumentation error source; **never** report usage as 0.
- `responseEventCount` counts **`onNext` events** (including metadata-only events), not text chunks or output tokens.
- Each subscription is measured independently; with an outer `retry`, one request can produce multiple reports.
- The collector catches `RuntimeException` during metadata extraction so the content stream is not disrupted. In production, report telemetry errors in a controlled manner so diagnostics are not silently lost.

**Intentional limitations:** This code does not treat partial snapshots as sufficient for exact billing, does not automatically distinguish deltas from cumulatives, does not perform billing reconciliation, does not guarantee persistence of the callback, and does not buffer content for evaluation. Automatic finality detection can rely only on the provider/version contract or an authoritative signal.

### Example Result on a Completed Stream

```java
import java.util.List;
import java.util.Optional;
import reactor.core.publisher.Flux;

record DemoEvent(
        String text,
        StreamUsageCollector.UsageSample usage) {}

var finalUsage = new StreamUsageCollector.UsageSample(
        1200L, 170L, 1370L,
        StreamUsageCollector.UsageKind.AUTHORITATIVE_FINAL);

Flux<DemoEvent> observed = StreamUsageCollector.observe(
        () -> Flux.fromIterable(List.of(
                new DemoEvent("Per ", null),
                new DemoEvent("policy [1].", null),
                new DemoEvent("", finalUsage))),
        event -> Optional.ofNullable(event.usage()),
        report -> {
            // Stream completes: report.usageState() == FINAL
            // report.usage().orElseThrow().outputTokens() == 170
            // report.responseEventCount() == 3 (not 170)
        });
```

This is a snippet inside a method or test fixture; it does not represent a provider's response schema. In integration code, `DemoEvent` is replaced by `ChatResponse` or a corresponding event adapter.

## 7. Spring AI Adapter: Observe the Response Once, Split Text and Usage

A practical design uses **a single `Flux<ChatResponse>` source**, one adapter converting usage metadata to `UsageSample`, and one adapter extracting **text deltas** per provider semantics.

```java
import java.util.Optional;
import org.springframework.ai.chat.model.ChatResponse;

public interface ChatStreamEventAdapter {

    // Must know whether provider data is final or cumulative partial.
    Optional<StreamUsageCollector.UsageSample> usage(
            ChatResponse event);

    // Emit only real content deltas, never metadata-only events.
    // If the provider emits cumulative text, compute deltas properly.
    Optional<String> contentDelta(ChatResponse event);
}
```

Applied inside a service with a configured `ChatClient` and adapter:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;
import reactor.core.publisher.Flux;

// Example inside a method with chatClient, eventAdapter, reportSink.
Flux<ChatResponse> raw = StreamUsageCollector.observe(
        () -> chatClient.prompt()
                .user(question)
                .stream()
                .chatResponse(),
        eventAdapter::usage,
        reportSink::record);

// Never subscribe to raw separately just to collect usage!
// Build a single downstream pipeline for both UI and collector.
Flux<String> visible = raw.<String>handle((event, sink) ->
        eventAdapter.contentDelta(event)
                .filter(s -> !s.isEmpty())
                .ifPresent(sink::next));
```

When HTTP/WebFlux subscribes to `visible`, the collector subscribes **to the exact same upstream**; metadata-only events are processed by `observe` before being filtered out of the text stream.

### Why Isolate the Adapter by Version?

You cannot assume every `ChatResponse` has the same shape:

- `getResult()` or generation/output entries may be absent in metadata-only events.
- Some response streams emit text **deltas**, while some adapters may emit **cumulative snapshots**. Concatenating cumulative text repeatedly duplicates content; the adapter must normalize to deltas.
- Token usage may live at `response.getMetadata().getUsage()` or in a native metadata field; **presence of metadata alone does not prove finality**.
- Providers may emit `finishReason=length` or a tool-call handoff; `onComplete` does not mean the business answer is sufficient.
- Some Spring AI versions/providers do not expose final usage during `ChatResponse` streaming. Record `UNAVAILABLE` or use a dedicated billing source instead of fabricating support.

When implementing an adapter, verify **actual dependencies and runtime behavior** with fixtures covering final usage, metadata-only events, completion without usage, cancel, and error. API calls shown above are version-conditional, not a guarantee of identical signatures across all Spring AI releases.

### Warning Against Treating `onComplete` Time as "Final"

A collector may observe `onComplete` without ever seeing usage. That does not authorize upgrading `UsageState.UNAVAILABLE` to `FINAL`. "Stream terminal" and "usage finality" are two independent axes.

## 8. Incomplete Responses: Managing Emitted Output and Finish Reasons

On `CANCEL` or `ON_ERROR`, the application may have already sent partial text to the user. Distinguish clearly:

| Situation | Retained Content | Possible Usage | Evaluation Behavior |
| --- | --- | --- | --- |
| `ON_COMPLETE`, final reason stop | Full output returned by publisher | Final/partial/missing per provider | Score full answer if structure and content are complete |
| `ON_COMPLETE`, reason length | Text present, cut off by output limit | Final may still be present | Mark **truncated by model**; do not auto-score as complete |
| `ON_COMPLETE`, tool call handoff | Possibly no user-facing answer yet | Per-model-call usage if available | Evaluate tool workflow and subsequent call |
| `ON_COMPLETE`, empty output | No text | Usage may still exist | Do not fabricate TTFC or answer completeness |
| `ON_ERROR` after some chunks | Partial text | Partial or missing usage | Score partial claims if snapshot exists; report failed stage |
| `CANCEL` before first chunk | No text | Usually no final usage | Time-to-cancel and availability; do not score full answer |
| `CANCEL` after some chunks | Partial text | Partial/final/missing usage | Keep unfinished state; do not treat as a complete sentence |

An event with `finish_reason=stop` at the provider followed by an HTTP-layer error **afterward** can yield different outcomes between the provider call and client delivery. Logs must therefore record the **measurement boundary** for every status.

### Handling Structured Partial Output

Suppose the model is asked to produce:

```json
{
  "answer": "Travel requests must be submitted 3 business days in advance.",
  "citations": ["D01"],
  "status": "COMPLETE"
}
```

If the stream cuts off after `"citations": ["D`, that output **is not valid JSON**. Never append closing characters to "fix" it and accept it as model output. Keep the raw partial text in an authorized audit store, tag `structured_output_state=INCOMPLETE`, and do not pass it downstream as validated schema output.

In citation text, a marker like `[D01]` may span multiple chunks; wait until the parser confirms both the full marker and its source mapping. A bare `"[D"` does not prove a valid citation.

### Do Not Score Partial Responses as Full Answers

Groundedness can be evaluated on **completed atomic claims**, whereas **full-answer completeness** must be `NOT_APPLICABLE` or the corresponding unjudged status when a request terminates early. A `CANCEL` does not prove the model "omitted an exception" if that exception would have appeared in the ungenerated remainder.

## 9. Cancellation, Retry, Timeout, and Fallback Skew Usage Data

### 9.1. Timeout Can Produce Two Terminal Outcomes

```java
Flux<ChatResponse> observed =
        StreamUsageCollector.observe(
                () -> sourceFromProvider(),
                usageAdapter::usage,
                reports::record);

Flux<ChatResponse> downstream =
        observed.timeout(java.time.Duration.ofSeconds(12));
```

When `timeout` emits `TimeoutException`:

- The collector **upstream** of `timeout` may record `SignalType.CANCEL` because downstream cancelled the subscription.
- Downstream of `timeout` may record `ON_ERROR`.
- If final usage has not arrived, the collector reports `UNAVAILABLE` or `PARTIAL`, never 0 tokens.
- Record `observation_boundary` before comparing error/cancel rates across locations.

### 9.2. Retry Creates Multiple Attempts, Not One Free Model Call

```java
Flux<ChatResponse> withRetry =
        StreamUsageCollector.observe(
                () -> sourceFromProvider(),
                usageAdapter::usage,
                reports::record)
        .retry(2);
```

`retry(2)` allows up to **two re-subscriptions after the initial attempt**, meaning up to three attempts total on consecutive errors. Each attempt can incur input tokens, output tokens, and cost. If a retry happens after text chunks were already emitted, the subsequent attempt's output may **duplicate** the opening or contradict what the UI already displayed.

A deployment policy must specify:

1. **Is retry allowed after text has been emitted?** Generally restrict this due to duplication and citation corruption risks.
2. Are `attempt_number`, `provider_request_id`, and an idempotency key (if supported by the provider) recorded?
3. Is usage reported **per attempt**, or does the provider aggregate across attempts?
4. When computing cost/request, is data present from every attempt? One attempt missing usage makes the exact total cost **indeterminate**.
5. If a tool has side effects, retries can repeat actions; enforce separate idempotency rules.

**Never sum final usage across events within the same attempt.** However, if two distinct attempts were actually executed by the provider and each reported final usage, request cost may be the **sum of both attempts' costs**, depending on billing—while avoiding double-counting any provider-aggregated usage.

### 9.3. Fallback Hides Provider Errors If Measured at the Wrong Layer

```java
Flux<String> userVisible = providerText
        .onErrorResume(ex ->
                Flux.just("Unable to generate an answer right now."));
```

For the provider attempt, the outcome is error; for post-fallback output, the outcome may be completed. Do not score a fallback message as **answer completion success** for the underlying model, and do not assign model cost = 0 just because the displayed message is short.

### 9.4. Client Disconnect Does Not Guarantee Immediate Provider Billing Stop

Cancellation is a request to stop downstream delivery; whether cancellation propagates to the provider depends on the SDK, HTTP transport, and model mechanism. The provider may have already generated additional tokens or report usage through another channel. On dashboards, distinguish **observed streamed tokens**, **reported billed usage**, and **estimated cost**.

## 10. Calculating Cost: When You Can and When You Must Defer

A simple cost formula:

\[
\operatorname{Cost} =
\frac{N_\text{input}\cdot P_\text{input}
      +N_\text{output}\cdot P_\text{output}}{10^6}
\]

Here `P` is the illustrative price per **1 million tokens** for the exact model/currency/effective date, and `N` is **reliable** token usage for the model attempt. This is an illustrative formula for basic input/output pricing and excludes cached tokens, reasoning/multimodal/tool charges, taxes, or regional pricing tiers.

Suppose the provider reports final usage for an attempt:

| Category | Token Count | Illustrative Price per 1M Tokens | Cost |
| --- | ---: | ---: | ---: |
| Input | 1,200 | 0.50 USD | 0.00060 USD |
| Output | 170 | 2.00 USD | 0.00034 USD |
| **Total** | **1,370** | — | **0.00094 USD** |

These prices are **purely illustrative**, not current pricing for any provider. If a provider reports only total tokens without splitting input/output, **you cannot calculate exact cost** with the two-rate formula above without a reliable breakdown.

### Policy for Incomplete Usage

| Usage State | How Should Cost Be Reported? |
| --- | --- |
| `FINAL` with all categories present | Compute `REPORTED_BASED_COST` using the versioned price table |
| `FINAL` but missing rate categories | Report `PARTIAL_COST` or await breakdown/billing |
| `PARTIAL` cumulative snapshot | May report `PROVISIONAL_ESTIMATE` with explicit assumptions; **never treat as billed final** |
| `UNAVAILABLE` | `COST_UNKNOWN`, or estimate labeled `ESTIMATED` with error bounds |
| Reconciled via Billing API | `RECONCILED_COST`, recording source and update timestamp |

If a request had three attempts where one reported final usage and two lacked usage, **do not** report exact cost/request from the last attempt alone. Report the known subtotal alongside `incomplete_coverage` to prevent misinterpretation.

### Evaluation Costs Are Also Worth Measuring

In `SPRING_AI_EVALUATION_OBSERVABILITY`, a RAG request may also run rerankers, LLM-as-a-judge, external tools, and fact-checking. End-to-end cost must distinguish:

- Generation model calls.
- Reranker / judge model calls.
- Tool/retrieval/database compute and network, if priced.
- Retry attempts, timeouts, and failed calls.

Cost "per successful answer" differs from cost "per request"; if cancelled/errored requests rise, always show completion rate alongside cost so savings are not misread.

## 11. Micrometer: Metrics for Usage and Data Completeness

In Spring AI, Micrometer Observation/Tracing can record spans/metrics depending on dependencies and configuration. Metric names here are **application-defined examples**, not a guarantee that Spring AI exports these exact names by default.

Recommended figures to track:

| Metric | Useful Value | Notes |
| --- | --- | --- |
| `stream_termination_total` | Count of completed/error/cancelled by stage | Specify subscription boundary |
| `usage_final_total` | Attempts with confirmed final usage | Do not confuse with token totals |
| `usage_partial_total` | Attempts with provisional snapshots only | May differ from actual billing |
| `usage_unavailable_total` | Attempts lacking reliable usage | Never coerce to zero |
| `usage_extraction_error_total` | Adapter/metadata schema errors | Helps detect provider version drift |
| `input_tokens`/`output_tokens` | Token counts from final usage | Record only when fields are observed and contract matches |
| `cost_reported_based` | Cost computed from final usage | Record price table version and missingness |
| `partial_response_total` | Error/cancel/truncated runs with partial text | Do not score full-answer as completed |
| `usage_coverage_rate` | Attempts with final usage / total attempts | Break down by provider/outcome |

### Java Adapter for Conditional Metrics

The example below accepts `StreamUsageCollector.Report` and Micrometer `MeterRegistry`:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public final class StreamUsageMeters {
    private final MeterRegistry meterRegistry;

    public StreamUsageMeters(MeterRegistry meterRegistry) {
        this.meterRegistry = meterRegistry;
    }

    public void record(StreamUsageCollector.Report report) {
        String outcome = switch (report.termination()) {
            case ON_COMPLETE -> "completed";
            case ON_ERROR -> "error";
            case CANCEL -> "cancelled";
            default -> "other";
        };
        String usageState = report.usageState().name().toLowerCase();

        Counter.builder("app.ai.stream.terminated")
                .tag("outcome", outcome)
                .tag("usage_state", usageState)
                .register(meterRegistry)
                .increment();

        Counter.builder("app.ai.stream.usage_extraction_errors")
                .tag("outcome", outcome)
                .register(meterRegistry)
                .increment(report.extractionFailures());

        if (report.usageState()
                == StreamUsageCollector.UsageState.FINAL) {
            report.usage().ifPresent(usage -> {
                if (usage.inputTokens() != null) {
                    DistributionSummary.builder(
                                    "app.ai.stream.input_tokens")
                            .baseUnit("tokens")
                            .register(meterRegistry)
                            .record(usage.inputTokens());
                }
                if (usage.outputTokens() != null) {
                    DistributionSummary.builder(
                                    "app.ai.stream.output_tokens")
                            .baseUnit("tokens")
                            .register(meterRegistry)
                            .record(usage.outputTokens());
                }
            });
        }
    }
}
```

**Aggregation caution:** `DistributionSummary` here records **one sample per attempt with final usage**; it does not record per event. Never put `request_id`, `trace_id`, prompt contents, user IDs, or document IDs into metric tags due to high cardinality and data exposure risks. `Report` captures only outcome and usage, without model family, pricing version, or provider request ID; add those in a controlled recorder/trace layer.

### Measuring Telemetry Data Quality

Looking at total tokens alone is not enough. A deployment can make usage appear to "drop" simply because the new adapter **failed to parse metadata**, not because the model used fewer tokens. Always display side-by-side:

- `usage_coverage_rate` across **all model attempts**.
- `usage_extraction_error_rate`.
- `completion/error/cancel rates`.
- `token usage` across **attempts with data**, alongside sample counts and missingness rates.

If usage coverage in version B drops from 98% to 62%, any claim that "B saves 40% tokens" is suspect until missingness is resolved.

## 12. Testing with StepVerifier: Final, Partial, Missing, and Cancel

These tests use JUnit 5 and Reactor Test without calling a provider. They verify that the collector selects **final usage**, never sums snapshots, and accurately reports error/cancel outcomes.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Optional;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

class StreamUsageCollectorTest {

    record Event(String text,
                 StreamUsageCollector.UsageSample usage) {}

    private static StreamUsageCollector.UsageSample partial(long output) {
        return new StreamUsageCollector.UsageSample(
                100L, output, null,
                StreamUsageCollector.UsageKind.PARTIAL_CUMULATIVE);
    }

    private static StreamUsageCollector.UsageSample finalUsage(long output) {
        return new StreamUsageCollector.UsageSample(
                100L, output, 100L + output,
                StreamUsageCollector.UsageKind.AUTHORITATIVE_FINAL);
    }

    @Test
    void finalMetadataOnlyEventWinsOverPartialSnapshots() throws Exception {
        var captured =
                new AtomicReference<StreamUsageCollector.Report>();
        var done = new CountDownLatch(1);

        Flux<Event> stream = StreamUsageCollector.observe(
                () -> Flux.fromIterable(List.of(
                        new Event("Hel", partial(20)),
                        new Event("lo", partial(60)),
                        new Event("", finalUsage(80)))),
                event -> Optional.ofNullable(event.usage()),
                report -> {
                    captured.set(report);
                    done.countDown();
                });

        StepVerifier.create(stream).expectNextCount(3).verifyComplete();
        assertTrue(done.await(1, TimeUnit.SECONDS));

        var report = captured.get();
        assertEquals(SignalType.ON_COMPLETE, report.termination());
        assertEquals(StreamUsageCollector.UsageState.FINAL,
                report.usageState());
        assertEquals(80L,
                report.usage().orElseThrow().outputTokens());
        assertEquals(3, report.responseEventCount());
        // Do not sum 20 + 60 + 80 into 160.
    }

    @Test
    void errorAfterPartialUsageKeepsPartialState() throws Exception {
        var captured =
                new AtomicReference<StreamUsageCollector.Report>();
        var done = new CountDownLatch(1);

        var stream = StreamUsageCollector.observe(
                () -> Flux.concat(
                        Flux.just(new Event("partial", partial(30))),
                        Flux.<Event>error(
                                new IllegalStateException("network"))),
                event -> Optional.ofNullable(event.usage()),
                report -> {
                    captured.set(report);
                    done.countDown();
                });

        StepVerifier.create(stream)
                .expectNextCount(1)
                .expectError(IllegalStateException.class)
                .verify();
        assertTrue(done.await(1, TimeUnit.SECONDS));
        assertEquals(SignalType.ON_ERROR,
                captured.get().termination());
        assertEquals(StreamUsageCollector.UsageState.PARTIAL,
                captured.get().usageState());
        assertEquals(30L,
                captured.get().usage().orElseThrow().outputTokens());
    }

    @Test
    void cancellationBeforeUsageIsUnavailableNotZero() throws Exception {
        var captured =
                new AtomicReference<StreamUsageCollector.Report>();
        var done = new CountDownLatch(1);

        var stream = StreamUsageCollector.observe(
                Flux::never,
                event -> Optional.empty(),
                report -> {
                    captured.set(report);
                    done.countDown();
                });

        StepVerifier.create(stream).thenCancel().verify();
        assertTrue(done.await(1, TimeUnit.SECONDS));
        assertEquals(SignalType.CANCEL, captured.get().termination());
        assertEquals(StreamUsageCollector.UsageState.UNAVAILABLE,
                captured.get().usageState());
        assertTrue(captured.get().usage().isEmpty());
    }

    @Test
    void noSubscriptionProducesNoReport() {
        AtomicInteger reports = new AtomicInteger();
        Flux<Event> stream = StreamUsageCollector.observe(
                Flux::empty,
                event -> Optional.empty(),
                report -> reports.incrementAndGet());
        // No subscribe/StepVerifier called.
        assertEquals(0, reports.get());
    }
}
```

`CountDownLatch` avoids a race condition when `doFinally` runs after `StepVerifier` receives the terminal signal. These tests verify the collector against **simulated** provider events; they do not prove that a real provider always places final usage into `ChatResponse`.

### Mandatory Integration Tests for a Real Adapter

| Scenario | Expectation |
| --- | --- |
| Usage in a metadata-only final event | Not dropped when filtering empty text |
| Usage across multiple cumulative snapshots | Keeps latest/final, no double-counting |
| No usage despite `onComplete` | `UNAVAILABLE`, never 0 |
| Cancel before final usage | `PARTIAL` or `UNAVAILABLE`, with CANCEL outcome |
| Error after emitting text | Retain partial + error, do not score full answer |
| Finish reason `length` | Stream may complete while content is incomplete |
| Fallback after error | Report provider error separately; do not call fallback a model success |
| `retry(2)` | Multiple per-attempt reports, no duplicate cost |
| Tool handoff | First model call may have no user-facing answer |
| Client disconnect | Server cancellation reaches upstream; usage coverage accurately recorded |
| Spring AI/provider upgrade | Metadata extraction stays accurate; alert if contract shifts |

Retain **sanitized response event fixtures** without raw sensitive content. When multiple token categories exist (cached/reasoning/tool), test each pricing/usage type against the provider contract.

## 13. End-of-Stream Usage in Multi-Turn RAG and Tool Calling

A RAG request may invoke vector search, a reranker, one or more tools, and multiple `ChatModel` calls. Usage belongs **per model attempt**, not automatically aggregated across the entire request.

```text
request_id = req-400
  retrieval.search          source_ids = [D01, D02]
  model.call-1              selects searchDetails tool
    stream end              usage = 320 input, 40 output (final)
  tool.searchDetails        returns D03
  model.call-2              generates user-facing answer
    stream cancelled        usage = unavailable
  request terminal          partial_answer
```

In this example, you cannot report **total request model tokens = 360**, because `call-2` lacks usage. You can only report **known usage = 360 tokens** for `call-1`, plus `request_usage_incomplete=true`. If billing reconciliation runs later, update totals from the authoritative source without adding `call-1` again if it is already included in the aggregate.

### Linking Usage with Evidence and Quality

A complete model record needs not only token counts, but also:

- `corpus_version`, `index_version`, `prompt_version`, `model_version`.
- `call_id`, `tool_call_id`, `attempt_number`, and `trace_id`.
- List of source IDs/ranks and the **final context manifest** for that exact call.
- `input_tokens`/`output_tokens`, usage state, and pricing version.
- Terminal outcome and content state.
- Claim-level groundedness, citation support, and factual correctness evaluations where applicable.

If `call-2` cancels before finishing, you cannot score full-answer completeness as a completed request. If the prompt contained all of `D01,D02,D03` yet the model emitted a false complete claim, you can evaluate groundedness **on the emitted portion**, while keeping it distinct from full-answer quality.

### Retry/Tool Effects

If the model invokes a write tool, retries can execute the tool multiple times; model usage accrues per attempt while the business side effect of the tool changes. Never optimize "tokens per successful request" by ignoring failed tool calls or retry overhead.

## 14. Observability, Provenance, and Reconciliation Data

An illustrative per-attempt record:

```json
{
  "request_id": "req-example-004",
  "call_id": "call-2-answer",
  "attempt_number": 1,
  "stream_boundary": "chatresponse_subscription",
  "stream_outcome": "CANCELLED",
  "content_state": "PARTIAL",
  "response_event_count": 16,
  "visible_text_chunk_count": 13,
  "usage": {
    "state": "PARTIAL",
    "source": "stream_metadata",
    "input_tokens": 1200,
    "output_tokens": 80,
    "total_tokens": null,
    "snapshot_kind": "cumulative",
    "extraction_failures": 0
  },
  "cost": {
    "state": "UNKNOWN_FINAL",
    "known_or_estimated_usd": null,
    "pricing_version": "example-price-v1"
  },
  "prompt_version": "rag-answer-v5",
  "model_version": "model-a",
  "corpus_version": "travel-policy-v3",
  "pipeline_version": "rag-stream-v4",
  "final_context_manifest_ref": "audit://example/req-004/call-2",
  "evaluation": {
    "partial_claim_groundedness": "NOT_JUDGED",
    "full_answer_completeness": "NOT_APPLICABLE"
  }
}
```

This is an **application-defined schema**, not Spring AI's default `ChatResponse` object. `output_tokens=80` is a **provisional snapshot**; do not print a cost report treating it as final billed usage. For billing/reconciliation, prioritize authoritative billing data keyed by `provider_request_id` and keep an adjustment history.

### Hypothetical Trace

```text
trace_id = tr-usage-004
  request.accepted                   t=0
    retrieval                       30..140 ms
    rerank                         140..220 ms
    context.assembly               220..260 ms
    model.call-1                    outcome=completed, usage_final=true
    tool.searchDetails             outcome=completed
    model.call-2
      subscribe                      t=510 ms
      first_content                  t=720 ms
      last_content                   t=1320 ms
      subscription_terminal          t=1340 ms, outcome=CANCEL
      usage_state                    PARTIAL
  request.delivery                   partial
```

Span/event names are illustrative only. To identify slow model calls, measure `time to first content` and stream duration per attempt; to identify slow retrieval/rerank, inspect upstream spans. Usage data may arrive after the last text chunk but before termination; recording event order helps explain why final metadata was missed.

### Security and Reproducibility

Do not place raw prompts, internal documents, raw chunks, API keys, or personal data in metric labels or standard span attributes. Metric labels should stay low-cardinality—such as `outcome`, `usage_state`, `provider_family`, model group, or normalized pipeline version. `request_id` and `trace_id` belong in access-controlled traces/audit stores rather than time-series labels.

If storing partial answers for evaluation, use an encrypted, access-controlled audit store with appropriate retention and deletion policies; store a fingerprint/digest when you only need to verify which version was used. Even short raw-text samples can be inferred from hashes, so assess risk before logging.

## 15. Regression: Did the New Version Actually Save Tokens or Just Lose Usage?

Suppose two streaming pipelines run on the same question set (**hypothetical** numbers):

| Metric | Baseline A | Version B |
| --- | ---: | ---: |
| Completion rate | 94% | 86% |
| Cancellation rate | 4% | 10% |
| Error rate | 2% | 4% |
| Final usage coverage on attempts | 97% | 61% |
| Mean output tokens on attempts with final usage | 210 | 145 |
| p95 time to first content (with text) | 410 ms | 320 ms |
| Groundedness on completed | 0.91 | 0.87 |
| Cost per successful answer with complete usage | 0.010 USD | 0.009 USD |

Version B shows faster first content and lower mean output tokens **among attempts with usage**, yet missing final usage jumped sharply. Model B may genuinely emit fewer tokens, or usage events may have been dropped by an adapter version change or more requests cancelling before final metadata. Do not conclude B "saved 31% tokens" when the **measured sample changed**.

### How to Run Reliable Regressions

1. Fix `dataset`, corpus/index, access permissions, golden answers, and required facts.
2. Record `Spring AI/provider/SDK` versions, prompt/model versions, and sampling settings.
3. Apply the same **finality rules** for usage events; test real provider fixtures after every upgrade.
4. Report outcome ratios, usage coverage, sample count, and cost coverage alongside p50/p95.
5. Distinguish `estimated` from `reconciled`, and store the price table version.
6. Compare cost/request, cost/attempt, and cost/**successful answer** on clearly defined sample pools.
7. Score groundedness, factual correctness, and citation support on completed answers; measure partial quality separately when needed.
8. Inspect cases that changed outcome or lost metadata using traces and final context manifests.

**Release rule:** Token or latency improvements are **insufficient** if completion rate, RAG quality, or telemetry completeness degrades beyond acceptable thresholds.

## 16. Pre-Production Checklist for Usage Collectors

| Question | Check |
| --- | --- |
| Are you reading `ChatResponse` or an equivalent usage source? | Do not subscribe to `Flux<String>` alone and guess metadata |
| Does the provider contract use delta, cumulative, or final usage? | Adapter assigns the right `UsageKind` |
| Can final usage arrive in a metadata-only event? | Test that filtering empty text does not drop it |
| How many model attempts occur per request? | Track `call_id`/`attempt_number` and billing correlation |
| Do you accidentally subscribe twice for content and usage? | Use one upstream subscription for both |
| What happens if stream completes without usage? | Record `UNAVAILABLE`, never 0 |
| Are error/cancel after partial output recorded? | `doFinally`, partial text, and reason |
| Are finish reasons `length` / tool handoff classified? | Do not treat every `ON_COMPLETE` as a full answer |
| Do retries double-count usage? | Track per attempt; never sum cumulative snapshots |
| Does cost calculation match model/tier/version? | Match rates and token categories |
| Are adapter/extraction failures alerted on? | Track `extractionFailures` and usage coverage |
| Are traces/contexts preserved for RAG evaluation? | Manifest linked to the exact model call |
| Are privacy and cardinality policies enforced? | No raw private data in metric labels |
| Is quality scored on complete outputs? | Groundedness, fact checking, citations, completeness |

## 17. Practice Exercise

A Spring AI stream is observed across three **hypothetical** model attempts:

| Attempt | Observed Usage Events | Terminal | Text |
| --- | --- | --- | --- |
| **A** | Cumulative `output=30`; cumulative `output=70`; final `input=1,000, output=120` | `ON_COMPLETE` | Complete answer with citations |
| **B** | Cumulative `input=1,000, output=45`; no final afterward | `CANCEL` | Emitted half a sentence |
| **C** | No usage event | `ON_ERROR` | No content emitted |

Assume illustrative prices `P_input=0.50 USD` and `P_output=2.00 USD` per million tokens. For C, the provider may still bill even though no usage event arrived.

**Questions:**

1. For A, what is the final `output_tokens` value? Why must you not sum `30 + 70 + 120`?
2. Compute A's base cost using the illustrative prices (excluding cached/reasoning/tool fees).
3. Assign `UsageState` and `stream_outcome` for B and C. Can exact billed cost be calculated for B and C?
4. For B, can the emitted half-sentence be used to score **full-answer completeness**?
5. If downstream uses `onErrorResume` to display a fallback message for C, what outcome may the final subscriber see, and what must the provider boundary record?
6. When B emits partial output and `final_context_manifest` contains sufficient evidence, should an incomplete claim be scored as factually incorrect?
7. After upgrading Spring AI, final usage coverage drops from 98% to 60%. Which hypotheses must be checked before concluding the model uses fewer tokens?

### Reference Answers

1. A has **120 output tokens**. The 30 and 70 values are cumulative snapshots already included in the final 120; summing them to 220 double-counts.
2. Input cost: `1,000×0.50/1,000,000 = 0.00050 USD`. Output cost: `120×2.00/1,000,000 = 0.00024 USD`. Total **0.00074 USD** at the illustrative prices.
3. B: `usageState=PARTIAL`, `streamOutcome=CANCELLED`. C: `usageState=UNAVAILABLE`, `streamOutcome=ERROR`. Exact billed cost cannot be confirmed for B/C from current data alone; store the provisional snapshot and await billing reconciliation.
4. No. B is a partial response; groundedness can be scored on any **complete atomic claims emitted** if a snapshot and rubric exist, while full-answer completeness must be `NOT_APPLICABLE` or unjudged.
5. The subscriber after fallback may observe `ON_COMPLETE`, whereas the upstream provider attempt ended with `ON_ERROR`. Record both boundaries without masking the error.
6. No. An unfinished fragment cut off by cancellation is insufficient to judge a claim wrong. Evaluate only complete, rubric-eligible claims; mark unfinished claims `NOT_JUDGED`.
7. Check response metadata shape, `ChatResponse` adapter, whether metadata-only final usage events are filtered out as empty text, cancellation/error rates, retries, provider flags, SDK version, and billing reconciliation; check usage coverage before recalculating cost or token efficiency.

## Takeaways

- **Usage may arrive at the end or be absent:** receiving text or `onComplete` does not guarantee final usage was received.
- **Never sum cumulative snapshots:** keep the authoritative final record; partial is provisional, and deltas are summed only when the provider contract explicitly specifies delta semantics.
- **One subscription to observe both content and metadata:** use the `ChatResponse`-level stream and an adapter to avoid accidentally invoking the model twice.
- **Separate three state axes:** terminal complete/error/cancel, content completeness, and usage reliability; never fill missing values with 0.
- **Evaluate partial answers separately:** do not treat responses cut off by cancel/error/length as full answers; verify citations and groundedness on complete claims.
- **Cost is conditional:** use per-attempt token usage, price table version, and final/estimated/reconciled status; never treat cancelled requests as free.
- **Evaluate end-to-end:** link metrics, traces, provider attempts, RAG evidence, and prompt/model/pipeline versions to optimize cost without hiding errors or degrading answer quality.
