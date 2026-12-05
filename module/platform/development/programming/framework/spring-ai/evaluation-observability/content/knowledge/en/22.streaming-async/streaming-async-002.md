# Distinguishing First-Token Latency and Completion Time in Spring AI Streaming

> **Chapter:** Streaming and Asynchronous Processing  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluate Spring AI applications using datasets, relevance criteria, fact checking, RAG testing, and tool calling; combine metrics, traces, latency, tokens, and cost to detect quality regressions across prompt, model, and pipeline versions.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish provider-side **Time to First Token (TTFT)**, Spring AI stream **Time to First Content Chunk (TTFC)**, and UI **Time to First Visible Content**.
2. Compute **completion time** accurately at the model subscription, HTTP request, and client delivery boundaries; understand why these timestamps are not interchangeable.
3. Design streaming metrics across all three termination paths (`complete`, `error`, `cancel`), properly recording cases without a first chunk and incomplete usage data.
4. Implement observations with Reactor `Flux` and Micrometer, test with `StepVerifier`, and distinguish provider token usage from chunk counts or character lengths.
5. Isolate latency caused by retrieval, rerank, tools, prompt assembly, model, backpressure, or network; compare configurations across RAG quality, cost, and latency.

## 1. Streaming Has Two Speed Questions

Users of a Q&A application generally care about two questions:

- **"How soon is there initial content to read?"** — the perception of whether the system responds promptly.
- **"How soon is the complete answer ready?"** — when the user can rely on the full result, caveats, and citations.

These two questions can point to opposite conclusions. One model may emit its first words quickly while generating the remainder very slowly. Another model starts more slowly yet finishes a concise, accurate answer earlier.

| Quantity | Accurate Definition | Not Synonymous With |
| --- | --- | --- |
| **Provider TTFT** | From request start/dispatch at the provider boundary to the **first token emitted by the provider stream** | Time to first text in the browser or unobserved internal token processing |
| **Service TTFC** | From observed subscription start to the first `onNext` carrying content | Exactly one token; may be multiple tokens or buffered text |
| **HTTP TTFB** | From client-side request start to the **first byte** of the HTTP response per the chosen probe | First token or word; may only be headers or an SSE heartbeat |
| **Time to first visible content** | From user action until the UI renders the first text | Server-side `onNext` timestamp |
| **Stream completion time** | From subscription start to `onComplete` at the measured reactive boundary | Client having received and rendered everything |
| **End-to-end completion latency** | From request send until the client receives/marks completion per contract | Duration of the provider model call alone |

All of these are useful as long as **start point, end point, and instrumentation location** are explicitly stated. A bare "latency" label is never enough to interpret a chart.

```mermaid
flowchart LR
    UI["User submits question"] --> HTTP["HTTP auth / routing"]
    HTTP --> RAG["Retrieval + rerank + context"]
    RAG --> SUB["Subscribe model Flux"]
    SUB --> P["Provider processes and streams"]
    P --> C["onNext: first chunk"]
    C --> N["Subsequent chunks"]
    N --> TERM["complete / error / cancel"]
    TERM --> DEL["Client delivery/render completes"]
    SUB --> TTFC["Measure service TTFC"]
    C --> TTFC
    UI --> UX["Measure client first-visible"]
    C --> UX
```

**Rule:** When you only have `Flux<String>` from `ChatClient.stream().content()`, you can typically measure **TTFC at the observation point**. Never label it as exact provider TTFT without actual token-level signals/telemetry.

## 2. Example Timeline: Same Request, Multiple Clocks

Suppose a travel policy lookup application runs a RAG pipeline and delivers answers over SSE. One **hypothetical** run:

| Time Relative to Submit | Event |
| ---: | --- |
| `0 ms` | User submits question |
| `20 ms` | Routing/authentication finishes |
| `150 ms` | Vector retrieval finishes |
| `240 ms` | Reranker finishes |
| `260 ms` | Prompt assembled and model stream subscribed |
| `440 ms` | Service observes first `onNext` with content |
| `480 ms` | Browser displays first text |
| `1,200 ms` | Service observes last content chunk |
| `1,240 ms` | Model publisher emits `onComplete` |
| `1,290 ms` | Client confirms full response received |

From the same timeline:

\[
\text{Service TTFC} = 440 - 260 = 180\,\mathrm{ms}
\]

\[
\text{Subscription completion} = 1240 - 260 = 980\,\mathrm{ms}
\]

\[
\text{First visible latency} = 480 - 0 = 480\,\mathrm{ms}
\]

\[
\text{Client end-to-end completion} = 1290 - 0 = 1290\,\mathrm{ms}
\]

\[
\text{Post-first-chunk tail} = 1240 - 440 = 800\,\mathrm{ms}
\]

The model provider may have produced its first token before the service observed the chunk at `440 ms`, but **this timeline does not contain that timestamp**. Therefore, **provider TTFT cannot be calculated** from these facts.

### What Causes Timestamps to Diverge?

Pre-subscription time includes routing, authorization, retrieval, rerank, tool calls, and prompt assembly. After the provider produces its first token, the SDK, network, buffering, serialization, server, and browser can further delay when text becomes visible.

**Why measure by stage:** If end-to-end first-visible increases by 200 ms while service TTFC barely changes, investigate retrieval/rerank, HTTP delivery, or rendering **before concluding that the model is slower at producing its first token**.

## 3. Defining TTFT, TTFC, and TTFB Precisely

### 3.1. Provider TTFT

In provider benchmarks or low-level adapters, this is typically measured from **sending a model request** until receiving the first token event from the stream. Contracts vary by SDK/provider:

- Does measurement start right before network dispatch or after the connection is established?
- Is the first event **metadata/role** or a **content token**?
- Are caching, queueing, batching, tool calls, or reasoning/hidden tokens involved?
- Is the first token timestamped at the **receiving adapter** or on the **provider server**?

Without answering these questions, two providers can both report a metric named `TTFT` whose numbers are not directly comparable.

### 3.2. Time to First Content Chunk (TTFC)

In Spring AI, some versions support:

```java
Flux<String> content = chatClient.prompt()
        .user(question)
        .stream()
        .content();
```

A single `String` element may contain **one token, multiple tokens, whitespace, or buffered text**. To measure content responsiveness, you typically pick the **first meaningful chunk** rather than the first chunk regardless of content.

For example:

```text
onNext("")          -> does not count as content
onNext(" ")         -> depends on policy: skip whitespace
onNext("Per ")      -> first readable content
onNext("policy")    -> next chunk
```

If your rubric uses `!text.isBlank()` for detection, explicitly document it as **first non-blank chunk** rather than "first provider token". A space character may be an actual token without displaying visible words; skipping it is a deliberate UX choice.

### 3.3. HTTP Time to First Byte (TTFB)

TTFB in a browser or network monitor is a different milestone. With SSE, response headers or heartbeats may arrive early without any answer content. Conversely, if a proxy buffers output, `onNext` has already fired in the service while the browser has not yet received a single byte.

Measure both **server TTFC** and **client first-visible** when optimizing UX. Do not use TTFB as a proxy for first-token/first-word latency when the transport emits non-content events.

### 3.4. Completion Time

Subscription completion is identified by `SignalType.ON_COMPLETE`. This marks when the publisher at the **observed boundary** finishes normally—not necessarily when all HTTP bytes are flushed or rendered on the client. With tool calling or multi-turn streaming, a single `onComplete` may only end **one model call**, not the entire user request.

**Key takeaway:** Metric names should state both the **milestone** and the **boundary**, such as `app.ai.model.subscription.ttfc` or `app.ai.http.first_visible`; avoid naming everything `response_time`.

## 4. Head and Tail Latency Reflect Different Bottlenecks

For a stream that emits content, completion duration can generally be split into:

\[
\text{Subscription duration} =
\text{TTFC} + \text{post-first-chunk tail}.
\]

This identity holds only when using the **same clock and subscription boundary**, when a first chunk was observed, and when the stream reached completion. Separating the tail helps investigate throughput after generation begins.

| Symptom | Common Hypothesis | How to Verify |
| --- | --- | --- |
| TTFC rises, tail stays flat | Provider queue, model prefill, large prompt, network dispatch, pre-model RAG | Decompose pre-subscription and provider timing |
| TTFC stays flat, tail rises | Model generates more tokens, slower decoding, buffering/backpressure | Output token usage, inter-chunk intervals, provider latency |
| Low TTFC but very high full completion | Stream opens early but answer is long or stalls mid-stream | Token throughput and time between chunks |
| Good server TTFC, slow browser first-visible | Proxy buffering, SSE serialization, network, or rendering | Browser timing and HTTP instrumentation |
| Low completed duration, rising cancel rate | Slow requests cancel early rather than the system getting faster | Report outcomes, chunk counts, and completion rate |

### Token Throughput Differs from Chunk Throughput

Where the provider exposes token-level data, post-first-token emission rate can be estimated as:

\[
\text{Tokens per second}_{\mathrm{tail}}
 \approx \frac{N_{\mathrm{output}}-1}{t_{\mathrm{last\ token}}-t_{\mathrm{first\ token}}}
\]

This is an **estimate assuming** both token count and token timestamps are observable; if only chunks are available, do not apply this formula directly. When only total output tokens and model duration are known, `tokens/s` over total duration has a different meaning from **post-first-token** rate because it includes the wait before the first token.

If output has only one token, or the last-token timestamp is missing, the division above is undefined. Do not fill in 0 or an arbitrary placeholder.

## 5. Streaming Does Not Have a Single Termination Path

Reactor has three paths to track per subscription:

| Termination at Measurement Boundary | Signal | Valid Completion Latency? | Can Measure TTFC? |
| --- | --- | --- | --- |
| Normal completion | `ON_COMPLETE` | Yes: complete timestamp - start | Yes, **if** a content chunk was emitted |
| Failure | `ON_ERROR` | **Not successful completion time**; measure time-to-error | Yes if a chunk arrived before the error |
| Cancellation | `CANCEL` | **Not successful completion time**; measure time-to-cancel | Yes if a chunk arrived before cancellation |

A stream can complete **with no content**. In that case, completion duration is valid while TTFC is **N/A**. A stream that fails before its first chunk also has no TTFC. When subscribing mid-stream to a hot publisher after content has already been emitted, the subscriber's TTFC does not reflect provider TTFT.

```mermaid
flowchart TD
    S["subscribe"] --> E{"First content chunk seen?"}
    E -->|Yes| F["Record TTFC"]
    E -->|No| Z["TTFC = N/A"]
    F --> T{"Terminal signal"}
    Z --> T
    T -->|ON_COMPLETE| C["completion_duration"]
    T -->|ON_ERROR| R["time_to_error"]
    T -->|CANCEL| X["time_to_cancel"]
    C --> M["doFinally: record outcome"]
    R --> M
    X --> M
```

### Should Error/Cancel Be Dropped from Latency Charts?

Do not drop them from **reliability dashboards**, but do not mix error/cancel durations into the "time to complete success" distribution as if they represented the same experience. Recommended breakdown:

- `completed_subscription_duration`, p50/p95 **on completed runs only**.
- `time_to_error` and `time_to_cancel` alongside error/cancel rates.
- `first_content_latency` on **subscriptions that actually produced a chunk**, segmented by outcome.
- `completion_rate` and `empty_completion_rate`.

The completed subset can be biased: harder queries or slow model runs get cancelled more often, making completed p95 look artificially good. Always report sample counts and outcome ratios next to latency.

## 6. Reactor: Measuring TTFC and Terminal Duration per Subscription

This Java 17+ example uses `Flux.defer` to create state **once per subscription**, `doOnNext` to capture the first chunk, and `doFinally` to record completion/error/cancellation. `System.nanoTime()` is suitable for measuring **elapsed intervals** (do not use it as a wall-clock timestamp).

The helper accepts `Supplier<Flux<T>>` to defer upstream construction until subscription. This prevents starting a timer when no one subscribes and allows tests to run without calling a real model.

```java
import java.util.Objects;
import java.util.OptionalLong;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Consumer;
import java.util.function.LongSupplier;
import java.util.function.Predicate;
import java.util.function.Supplier;

import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

public final class StreamLatencyProbe {
    private StreamLatencyProbe() {}

    public record Sample(
            SignalType terminal,
            OptionalLong firstContentLatencyNanos,
            long terminalDurationNanos,
            int totalChunks,
            int meaningfulChunks) {}

    public static <T> Flux<T> observe(
            Supplier<Flux<T>> sourceFactory,
            Predicate<T> meaningful,
            LongSupplier nanoClock,
            Consumer<Sample> onSample) {

        Objects.requireNonNull(sourceFactory);
        Objects.requireNonNull(meaningful);
        Objects.requireNonNull(nanoClock);
        Objects.requireNonNull(onSample);

        // Defer ensures each subscription gets its own state and clock.
        return Flux.defer(() -> {
            long started = nanoClock.getAsLong();
            AtomicLong first = new AtomicLong(-1L);
            AtomicInteger total = new AtomicInteger();
            AtomicInteger nonempty = new AtomicInteger();

            Flux<T> source;
            try {
                source = Objects.requireNonNull(sourceFactory.get());
            } catch (Throwable failure) {
                // Keep the error inside the stream so doFinally still executes.
                source = Flux.error(failure);
            }

            return source
                    .doOnNext(value -> {
                        total.incrementAndGet();
                        if (meaningful.test(value)) {
                            nonempty.incrementAndGet();
                            long elapsed = nanoClock.getAsLong() - started;
                            first.compareAndSet(-1L, Math.max(0L, elapsed));
                        }
                    })
                    .doFinally(terminal -> {
                        long elapsed = Math.max(
                                0L, nanoClock.getAsLong() - started);
                        OptionalLong firstContent = first.get() < 0
                                ? OptionalLong.empty()
                                : OptionalLong.of(first.get());
                        onSample.accept(new Sample(
                                terminal,
                                firstContent,
                                elapsed,
                                total.get(),
                                nonempty.get()));
                    });
        });
    }
}
```

### Exact Meaning of the Sample

- `firstContentLatencyNanos` is the **TTFC at this subscription boundary**, if a chunk satisfied `meaningful`. If the stream is empty, fails/cancels before a chunk, or only emits chunks failing the predicate, it is `OptionalLong.empty()`.
- `terminalDurationNanos` measures until termination **regardless of outcome**; only refer to it as `completion duration` when `terminal == ON_COMPLETE`.
- `totalChunks` counts all `onNext` events received at this layer; `meaningfulChunks` counts only chunks passing the predicate.
- `nanoClock` is injected for deterministic testing. If a non-monotonic fake clock is used, the code clamps to 0, but production must use a monotonic clock.
- `onSample` must execute quickly and never throw; an exporter failure can disrupt the terminal path. In real systems, use a reliable recorder or guard the callback per telemetry policy.

**About operator placement:** The probe is wrapped outside `sourceFactory` in this example. If `timeout` is added outside the probe, upstream may see `CANCEL` when timeout cancels it while downstream sees `ON_ERROR`. Document the measurement boundary so those two signals are not mistaken for a contradiction.

### Connecting to Spring AI

Some Spring AI versions provide `ChatClient.prompt().user(...).stream().content()`:

```java
import reactor.core.publisher.Flux;
import org.springframework.ai.chat.client.ChatClient;

// Inside a service with chatClient and recordSample:
Flux<String> answer = StreamLatencyProbe.observe(
        () -> chatClient.prompt()
                .user(question)
                .stream()
                .content(),
        value -> value != null && !value.isBlank(),
        System::nanoTime,
        sample -> recordSample(sample));

// Return 'answer' to the HTTP/WebFlux layer.
// Without a subscriber, sourceFactory has not executed yet.
```

This is a **snippet inside a method**; you must implement `recordSample` in your application and configure `ChatClient`. Streaming APIs/signatures depend on your Spring AI and provider versions. This helper does not automatically extract provider token usage, measure network delivery, propagate trace context, or assemble chunks into a full answer for groundedness evaluation.

### Why Not Use `doOnComplete` to Measure All Durations?

`doOnComplete` runs only on normal completion, missing errors and cancellations and risking **leaks** if an observation was started. `doFinally` sees all three—`ON_COMPLETE`, `ON_ERROR`, and `CANCEL`—at the attached boundary, allowing samples to be recorded with the true outcome.

## 7. Micrometer: Recording Distributions Instead of Logging Individual Requests Only

A `Sample` can be translated into metrics with low-cardinality tags. The adapter below uses Micrometer's `MeterRegistry` and records:

- `app.ai.stream.first_content` when a first chunk is present.
- `app.ai.stream.completed_duration` for completed streams.
- `app.ai.stream.terminated_duration` tagged with outcome to inspect other termination paths.
- `app.ai.stream.terminal_count` to compute completion/error/cancel rates.

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import reactor.core.publisher.SignalType;

public final class StreamLatencyMeters {
    private final MeterRegistry registry;

    public StreamLatencyMeters(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(StreamLatencyProbe.Sample sample) {
        String outcome = switch (sample.terminal()) {
            case ON_COMPLETE -> "completed";
            case ON_ERROR -> "error";
            case CANCEL -> "cancelled";
            default -> "other";
        };

        Counter.builder("app.ai.stream.terminal_count")
                .tag("outcome", outcome)
                .register(registry)
                .increment();

        Timer.builder("app.ai.stream.terminated_duration")
                .tag("outcome", outcome)
                .register(registry)
                .record(sample.terminalDurationNanos(), TimeUnit.NANOSECONDS);

        sample.firstContentLatencyNanos().ifPresent(value ->
                Timer.builder("app.ai.stream.first_content")
                        .tag("outcome", outcome)
                        .register(registry)
                        .record(value, TimeUnit.NANOSECONDS));

        if (sample.terminal() == SignalType.ON_COMPLETE) {
            Timer.builder("app.ai.stream.completed_duration")
                    .register(registry)
                    .record(sample.terminalDurationNanos(),
                            TimeUnit.NANOSECONDS);
        }
    }
}
```

Micrometer `Timer` converts to the time unit configured by the registry/exporter. Standardize display units (ms or s) across dashboards. This snippet is illustrative: ensure an appropriate meter registration/tag strategy and verify that adding pipeline/model labels does not cause cardinality explosions.

### Choosing Controlled Labels

| Label to Consider | Reason |
| --- | --- |
| `outcome=completed/error/cancelled` | Bounded set, supports terminal analysis |
| `stage=model_stream/http_delivery` | Distinguishes measurement boundaries |
| `pipeline_version` with a controlled version set | Compares releases |
| `model_family` or normalized model name | Compares model groups |
| `request_id`, `trace_id`, `prompt_hash` | **Do not use as metric labels** because cardinality can grow very large; use traces/audit instead |

If you need accurate p95 values in your monitoring backend, configure **histograms/SLO buckets** or an appropriate percentile mechanism. A `Timer` records values, but default exporters do not automatically guarantee histograms or p95 computation.

## 8. Testing Complete, Error, Cancel, and Initial Latency

The code below uses Reactor Test (`reactor-test`), JUnit 5, and a fake clock to verify `StreamLatencyProbe` without calling a provider. The numbers do not simulate real latency; they only verify **measurement logic and outcomes**.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.OptionalLong;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

class StreamLatencyProbeTest {

    @Test
    void completedRecordsFirstChunkAndFullDuration() throws Exception {
        AtomicLong clock = new AtomicLong(1_000_000L);
        AtomicReference<StreamLatencyProbe.Sample> captured =
                new AtomicReference<>();
        CountDownLatch done = new CountDownLatch(1);

        Flux<String> observed = StreamLatencyProbe.observe(
                () -> Flux.just("", "Hel", "lo")
                        .doOnNext(value -> clock.addAndGet(10_000_000L)),
                text -> text != null && !text.isBlank(),
                clock::get,
                sample -> {
                    captured.set(sample);
                    done.countDown();
                });

        StepVerifier.create(observed)
                .expectNext("", "Hel", "lo")
                .verifyComplete();

        assertTrue(done.await(1, TimeUnit.SECONDS));
        var sample = captured.get();
        assertEquals(SignalType.ON_COMPLETE, sample.terminal());
        assertEquals(OptionalLong.of(20_000_000L),
                sample.firstContentLatencyNanos());
        assertEquals(30_000_000L, sample.terminalDurationNanos());
        assertEquals(3, sample.totalChunks());
        assertEquals(2, sample.meaningfulChunks());
    }

    @Test
    void errorBeforeFirstContentHasNoTtfc() throws Exception {
        AtomicReference<StreamLatencyProbe.Sample> captured =
                new AtomicReference<>();
        CountDownLatch done = new CountDownLatch(1);

        Flux<String> observed = StreamLatencyProbe.observe(
                () -> Flux.error(new IllegalStateException("test error")),
                text -> text != null && !text.isBlank(),
                System::nanoTime,
                sample -> {
                    captured.set(sample);
                    done.countDown();
                });

        StepVerifier.create(observed)
                .expectError(IllegalStateException.class)
                .verify();
        assertTrue(done.await(1, TimeUnit.SECONDS));
        assertEquals(SignalType.ON_ERROR, captured.get().terminal());
        assertTrue(captured.get().firstContentLatencyNanos().isEmpty());
    }

    @Test
    void cancelBeforeContentHasNoTtfc() throws Exception {
        AtomicReference<StreamLatencyProbe.Sample> captured =
                new AtomicReference<>();
        CountDownLatch done = new CountDownLatch(1);

        Flux<String> observed = StreamLatencyProbe.observe(
                Flux::never,
                text -> text != null && !text.isBlank(),
                System::nanoTime,
                sample -> {
                    captured.set(sample);
                    done.countDown();
                });

        StepVerifier.create(observed)
                .thenCancel()
                .verify();
        assertTrue(done.await(1, TimeUnit.SECONDS));
        assertEquals(SignalType.CANCEL, captured.get().terminal());
        assertTrue(captured.get().firstContentLatencyNanos().isEmpty());
    }
}
```

**Note on `CountDownLatch`:** `doFinally` can run after the terminal signal has been forwarded to the subscriber and `StepVerifier` finishes. Waiting on a latch avoids races when asserting the measurement callback. Configure test timeouts appropriately for your CI environment; do not treat the 1-second test limit as a production SLA.

### Additional Tests Recommended Before Production

| Scenario | Publisher or Operator | Expectation |
| --- | --- | --- |
| No subscribe | Only assemble `Flux` | No new sample/meter created |
| Empty completion | `Flux.empty()` | Outcome completed, TTFC N/A |
| Empty chunk before content | `Flux.just("", "a")` | TTFC measured when `"a"` arrives |
| Error after partial output | `Flux.concat(Flux.just("a"), Flux.error(...))` | Valid TTFC, outcome error |
| Cancel after first chunk | `take(1)` or explicit cancel | Valid TTFC; upstream may see cancel |
| Two cold subscribers | Subscribe twice to `defer` publisher | Two samples and two timings |
| `share/cache` | Multiple subscribers, one upstream | Distinguish subscriber count and provider attempts |
| Timeout | `timeout` after probe | May observe upstream cancel, downstream error |
| Retry | `retry(2)` with upstream failures | Separate per-attempt samples and request-level outcome |
| Scheduler switch | `publishOn`/`subscribeOn` | Timing and trace context preserved across boundaries |

## 9. How Retry, Timeout, and Fallback Skew Measurements

Example:

```java
Flux<String> result = StreamLatencyProbe.observe(
        () -> sourceFromProvider(),
        text -> text != null && !text.isBlank(),
        System::nanoTime,
        meters::record)
        .timeout(Duration.ofSeconds(10))
        .retry(2);
```

Suppose the first attempt times out, the second errors, and the third succeeds:

- **Per-attempt probe** may record one `cancelled` (from timeout cancelling upstream), one `error`, and one `completed`.
- **Final subscriber** may only observe `completed` because `retry` absorbed the earlier failures.
- **Request-level TTFC** is the time from the initial request to the first chunk the user actually receives; if retries occurred before the first chunk, it includes those waits and failures.
- **Attempt-level TTFC** measures only from the start of the corresponding attempt's subscription; it is usually **smaller than request-level latency** and must not be substituted for it.
- Costs can also be incurred on failed attempts, so the cost of a single request may exceed that of the successful attempt alone.

**Never unconditionally retry a stream that has already emitted content**: the subscriber may receive repeated openings or an answer that restarts mid-stream, corrupting ordering and citations. If retrying is required, define policies around pre-chunk failures, idempotency, timeouts, and tools with side effects.

### `onErrorResume` Also Affects Termination

```java
Flux<String> output = sourceFromProvider()
        .onErrorResume(ex -> Flux.just(
                "Unable to generate an answer right now."));
```

At the provider boundary there may be an error, while at the output boundary the subscriber receives a fallback message followed by `ON_COMPLETE`. Recording metrics only after `onErrorResume` hides provider errors; instrument both **provider attempt** and **response delivery**.

### Timeouts by Layer

| Timeout | What Can It Terminate? | Notes |
| --- | --- | --- |
| Provider connect timeout | Attempt before streaming content | No TTFC; records time-to-error |
| First-chunk timeout | No chunk arrives within limit | Applies only until first chunk if explicitly coded |
| Idle-between-chunks timeout | Gap between chunks is too long | Can error after a partial answer |
| Total request deadline | Overall request budget expires | May cancel upstream and return error/fallback |
| Client disconnect/proxy timeout | Transport closes | Server may detect cancellation late; requires HTTP instrumentation |

A default `Flux.timeout(Duration)` in Reactor monitors inter-signal gaps; **do not assume it acts as a total deadline policy** without checking configuration. If an overall deadline is needed, design a proper deadline mechanism and test operator ordering.

## 10. RAG and Tool Calling: Do Not Blame Every High TTFC on the Model

A RAG request can spend most of its time before the model stream is even subscribed. For example:

```text
Request received
  25 ms   authorization, tenant scope
  140 ms  vector retrieval
  90 ms   rerank
  35 ms   prompt/context assembly
  210 ms  model subscription -> first nonblank content
  780 ms  remaining stream until completion
```

For a **sequential** pipeline with these numbers, server time from request receipt to first content is:

\[
25+140+90+35+210=500\,\mathrm{ms}.
\]

Model subscription TTFC is still only **210 ms**. If rerank increases from 90 to 260 ms while model TTFC stays unchanged, overall request first-content latency increases by 170 ms. Optimizing the model at that point will not fix the primary bottleneck.

**Caution:** When branches execute in parallel, you cannot sum all span durations to get end-to-end latency because spans may **overlap**. Look at the critical path in the trace instead.

### Multi-Turn Tool Calling

A request may follow a sequence such as:

```text
model call-1: stream or return tool decision
tool call-1: searchPolicies, fetches D01/D02
model call-2: generate answer from tool output
```

If the UI only displays the answer from `call-2`, the request's "first visible answer" includes **model call-1 + tool + model call-2 TTFC**. You cannot measure it by looking only at `call-2`'s TTFC.

Record `request_id`, `call_id`, `tool_call_id`, `attempt_number`, and span timings to isolate bottlenecks. Tool outputs only serve as evidence for a model call after being appended to messages; avoid evaluating `call-1` groundedness against tool data that appeared later.

### Connection to RAG Evaluation

| Aspect | Metric to Measure | Risk of Misplaced Optimization |
| --- | --- | --- |
| Finding right sources | `Recall@K`, `Precision@K`, fact coverage | Lowering top K for lower TTFC can drop key evidence |
| Final context | Final-prompt evidence coverage | Truncating chunks to cut tokens can drop exceptions |
| Answer | Groundedness, correctness, citation support | Fast streaming with wrong claims is not a quality improvement |
| Initial latency | Service TTFC, client first-visible, provider TTFT if available | Do not compare across mismatched boundaries |
| Completion latency | Completed duration/end-to-end completion | Fast first chunk with a slow tail still degrades UX |
| Cost efficiency | Token usage, cost/successful answer, retry overhead | Cancellation does not guarantee zero cost |

## 11. Tokens, Cost, and Completion Time

When the same model generates more output, completion duration can increase even if TTFC stays constant. However, **output token count is not the only factor**: context length affects prefill, provider queueing, network backpressure, and sampling/SDK differences also play a role.

Suppose two hypothetical configurations:

| Metric | Config A | Config B |
| --- | ---: | ---: |
| Service TTFC | 240 ms | 150 ms |
| Subscription completion | 950 ms | 1,600 ms |
| Output tokens (provider-reported) | 180 | 360 |
| Grounded answer rate | 0.92 | 0.87 |
| Cost per completed answer | 0.008 USD | 0.014 USD |

B starts 90 ms earlier, yet finishes 650 ms later, generates twice as many tokens, and has lower groundedness. Saying "B is faster than A" is unqualified: **B is better only on service TTFC** in this example, while completion, cost, and quality are worse.

### Missing Usage on Cancellation

When a client cancels mid-stream, the provider may not send final usage metadata or may have processed tokens the app never received. Record the state:

- `usage_state=complete`: reliable usage returned by the provider.
- `usage_state=partial`: only partial usage available.
- `usage_state=unavailable`: no usage received from a reliable source.
- `cost_state=estimated` when estimation is necessary; record model, pricing table version, and assumptions.

Do not default `tokens=0` or `cost=0` for cancelled streams. If reporting cost on completed runs only, explain clearly why it differs from **cost per user request**.

## 12. Comparing p50/p95 on the Right Population

A streaming dashboard should display **at least two latency distributions** and **outcome ratios**:

1. TTFC on subscriptions that **emitted content** (optionally split by completed/cancelled/error).
2. Completion duration on **completed** subscriptions.
3. Error/cancel rates with sample counts; separate distributions for time-to-error and time-to-cancel.

Example with 1,000 subscriptions:

| Outcome | Count | In completed p95? | In TTFC p95? |
| --- | ---: | --- | --- |
| Completed with content | 700 | Yes | Yes |
| Completed but empty | 40 | Yes | No |
| Cancelled after first chunk | 130 | No | Yes |
| Cancelled before first chunk | 70 | No | No |
| Errored before first chunk | 60 | No | No |

Under this breakdown, `completion_rate = (700+40)/1000 = 74%`. The share with measurable TTFC is `(700+130)/1000 = 83%`. Using only the 700 streams that both completed and had content to compute TTFC **changes the denominator**, introducing selection bias.

**Never interpret p95 in isolation:** p95 TTFC can drop simply because slow requests timed out or cancelled before emitting a first chunk and dropped out of the distribution. Always read p95 alongside `first-content-availability`, cancel rate, and completion rate.

### Can You Compare p95 Between Model A and Model B?

Only when boundary definitions, measurement units, test populations, and load conditions match. If Model A is measured from the HTTP request while Model B is measured from the provider stream subscription, differences may reflect **instrumentation scope** rather than a faster model.

Because generation is stochastic, run a sufficiently large sample size, keep query/corpus/prompt/model configuration controlled, and report distributions stratified by output length buckets, input tokens, question type, and outcome.

## 13. Tracing: Finding the Critical Path and Detecting Buffering

Spring AI can integrate Micrometer Observations and tracing depending on version and configuration. Illustrative observation schema:

```text
trace_id = tr-stream-002
request_id = req-002
  http.request                  start=0, end=1290 ms
    auth                       0..20
    vector.retrieval           20..150
    reranker                   150..240
    context.assemble           240..260
    model.stream.subscribe     260..1240
      first_content_event      at 440
      last_content_event       at 1200
      terminal_signal          ON_COMPLETE at 1240
  client_first_visible         at 480
  client_completed             at 1290
```

This is **illustrative**, not the default span names emitted automatically by Spring AI. Client timestamps must be collected and **aligned by clock/measurement method** before plotting on the same timeline as server spans. A server trace does not automatically contain browser render timestamps.

### Why Can Spans Look Missing or Incorrect?

- Reactive streams switch threads via `publishOn`/`subscribeOn`, while context propagation between Micrometer and Reactor is not properly configured.
- A thread-local observation scope is opened on one thread and closed on another.
- Only `ChatModel` is instrumented, ignoring retrieval and HTTP queue time.
- Parallel child spans are summed sequentially instead of following the critical path.
- Responses are buffered at a gateway; the server sees the first chunk while the client sees nothing yet.
- Retries create multiple model attempts, yet the dashboard retains only the final request completion.

When diagnosing latency, combine **span timing**, **HTTP/SSE telemetry**, **client rendering timing**, and **provider usage** instead of guessing from a single timer.

## 14. Regression Evaluation Workflow Across Prompt, Model, and Pipeline Versions

Select a labeled question set and a fixed corpus. Record for each run:

```json
{
  "run_id": "stream-eval-002",
  "case_id": "travel-policy-01",
  "request_id": "req-example-002",
  "call_id": "call-002-answer",
  "subscription_boundary": "chatclient_content_flux",
  "outcome": "completed",
  "time_to_first_content_ms": 180,
  "subscription_completion_ms": 980,
  "client_time_to_first_visible_ms": 480,
  "client_end_to_end_completion_ms": 1290,
  "provider_ttft_ms": null,
  "provider_ttft_state": "not_measured",
  "content_chunks": 42,
  "provider_output_tokens": 166,
  "usage_state": "complete",
  "corpus_version": "policy-v3",
  "prompt_version": "answer-v5",
  "model_version": "model-a",
  "pipeline_version": "rag-stream-v2",
  "retrieval_recall_at_5": 1.0,
  "final_context_fact_coverage": 1.0,
  "groundedness": "SUPPORTED",
  "trace_ref": "tr-stream-002"
}
```

These numbers are **illustrative only**. `provider_ttft_ms=null` indicates that no TTFT signal was available from the provider, not that the provider took 0 ms. Request/call IDs belong in tracing/audit storage, **not** in time-series metric labels.

### Checklist Before Claiming "The New Version Is Faster"

| Question | What Must You Do? |
| --- | --- |
| TTFT or TTFC? | Name the metric by data source and boundary |
| Where are start/end? | Store subscription, provider, HTTP, and client milestones separately |
| How many completed/cancelled/errored? | Report rates and sample counts |
| Are token counts/output lengths comparable? | Compare output length and usage, not just latency |
| Did RAG config change? | Record candidate K, rerank, tools, and context version |
| Did prompt/model change? | Record versions and sampling settings |
| Were there retries/fallbacks? | Measure attempts separately from request-level outcomes |
| Was quality checked? | Groundedness, factual correctness, citation support, completeness |
| Was cost checked? | Cost per request/successful answer and missing-usage rate |
| Does the client actually see it faster? | Measure first-visible at browser/transport |

### A Well-Controlled Experiment

If you only want to compare streaming models, keep the question, system prompt, final context snapshot, and rendering identical; swap the model and measure **service TTFC**, **completed duration**, **output tokens**, **groundedness**, and **cost**. If you want to test a reranker, keep the model/prompt fixed and compare **pre-subscription** latency alongside final context quality.

For long or multi-source questions, a TTFC improvement means little if the model is prompted to omit exceptions to save tokens. Quality and latency must be optimized **together**.

## 15. Practice Exercise

A travel-policy assistant handles three requests:

| Request | Subscription | First Chunk | Terminal | Outcome | Output Tokens |
| --- | ---: | ---: | ---: | --- | ---: |
| **A** | `100 ms` | `340 ms` | `1,100 ms` | completed | 190 |
| **B** | `200 ms` | `320 ms` | `2,000 ms` | completed | 430 |
| **C** | `150 ms` | None emitted | `700 ms` | cancelled | No usage |

Assume every timestamp in the table is measured on the **same server clock**. Each request was sent at `0 ms`. For A, the client sees the first text at `380 ms` and receives completion at `1,160 ms`. For B, the client sees the first text at `410 ms` and receives completion at `2,080 ms`.

**Questions:**

1. Compute service TTFC and subscription duration for A, B, and C.
2. Compute first-visible latency and end-to-end completion for A and B.
3. For B, TTFC is better than A, yet completion is slower. Which additional metrics help diagnose the **tail**?
4. Can C's TTFC be recorded as `550 ms`? Why or why not?
5. If stream C was cancelled due to a gateway timeout, what outcomes might be observed at the upstream and downstream boundaries?
6. If a new model reduces TTFC by 30% while lowering groundedness, how should the change be evaluated?

### Reference Answers

1. A: TTFC = `340−100 = 240 ms`, duration = `1,100−100 = 1,000 ms`. B: TTFC = `320−200 = 120 ms`, duration = `2,000−200 = 1,800 ms`. C: TTFC = **N/A**, time-to-cancel = `700−150 = 550 ms` — **not** successful completion duration.
2. A: first-visible = `380 ms`, client completion = `1,160 ms`. B: first-visible = `410 ms`, client completion = `2,080 ms`. Even though B has a shorter service TTFC, A displays text earlier due to pre-subscription and delivery stages.
3. Measure output tokens, post-first-token tokens/s if the provider exposes it, inter-chunk intervals, tail duration, provider queue/network latency, and retry count. B produced more output tokens, which is a likely contributor to check for the longer completion time.
4. **No.** `550 ms` is time-to-cancel; because no content chunk was emitted, TTFC is undefined by this lesson's definition.
5. Upstream may see `CANCEL` when the downstream timeout cancels the subscription; downstream may see `ON_ERROR` if a timeout operator emits `TimeoutException`, or a completed fallback if the application replaces the error with a message.
6. Do not rely on TTFC alone. Report completion time, completion/error/cancel rates, output tokens, cost, and groundedness on the same question set; faster initial latency paired with weaker grounding may fail release criteria.

## Takeaways

- **TTFT, TTFC, TTFB, and first-visible are not the same:** always declare measurement boundaries; `Flux<String>` chunks alone generally cannot confirm provider TTFT.
- **Good TTFC does not guarantee fast completion:** evaluate initial latency, tail latency, and completion duration alongside output length.
- **Keep complete/error/cancel separate:** TTFC can be N/A; time-to-error and time-to-cancel are not successful completion times.
- **Measure at subscription and request boundaries:** `Flux.defer`, `doOnNext`, and `doFinally` cover the Reactor boundary; HTTP/client and provider attempts need separate telemetry.
- **Chunks are not tokens:** use provider usage for cost comparisons; cancelled streams may lack final token counts.
- **Optimize together with RAG quality:** trace retrieval/tool/model stages, prompt/context versions, and evaluate groundedness, completeness, and citations to explain why a faster version may produce worse answers.
