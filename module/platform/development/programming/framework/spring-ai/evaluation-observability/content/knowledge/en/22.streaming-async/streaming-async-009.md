# Avoiding Redundant Per-Token Metrics or Spans in Spring AI

> **Chapter:** Streaming and Asynchronous Processing  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluate Spring AI application quality using datasets, relevance, fact checking, RAG testing, and tool calling; simultaneously measure metrics, traces, tokens, cost, and latency to isolate root causes of regressions across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **metric update frequency**, **time-series cardinality**, **span count**, and **span event count**; understand why they generate different kinds of overhead.
2. Choose appropriate observability granularity at the request, model call, attempt, and stream levels instead of emitting a metric or span per token.
3. Capture chunk count, output size, first-content latency, stream duration, and token usage by **accumulating locally and recording once at termination**.
4. Design metric names, tags, histograms, and exemplars with bounded cardinality.
5. Use one span for a meaningful operation, add events only at key milestones, and record aggregated statistics when the stream finishes.
6. Distinguish real provider token usage from character/chunk estimates; handle partial/unavailable usage and per-attempt cost.
7. Test that a multi-chunk stream still records a single duration observation and a single summary emission at the chosen boundary.
8. Connect lightweight telemetry to relevance, groundedness, evidence provenance, retries, and RAG quality regressions.

## 1. Problem: The Longer the Stream, the More Telemetry Explodes

A model streams an answer of thousands of tokens. If an application emits a metric sample, log line, or span event for every token, telemetry volume scales with response length and concurrent users. If it creates a child span per token, a single trace can contain thousands of spans for one model call that represents a single logical operation.

Common consequences:

- Collectors, exporters, and tracing backends must process orders of magnitude more records than real requests.
- Storage and query costs spike while most spans say nothing beyond "a token arrived."
- Dashboards have huge sample counts yet obscure trends in first-content latency, timeouts, retries, or cost.
- Traces are drowned in repetitive spans/events, making real root causes harder to spot.
- Instrumentation adds CPU allocations and contention directly on the streaming hot path.

```mermaid
flowchart TD
    A["One model stream"] --> B["N chunks / tokens"]
    B --> C["Wrong: metric/span per token"]
    C --> D["N records, heavy export and storage"]
    B --> E["Right: accumulate locally"]
    E --> F["One summary at termination"]
    F --> G["Duration, TTFC, chunk count, usage"]
```

The goal is not to drop telemetry. The goal is to retain enough data to answer key operational questions: how long did the request take, when did initial content arrive, how did the stream end, how many model calls occurred, how many tokens were consumed, and did the answer meet quality criteria?

## 2. Four Distinct Concepts: Metric Updates, Cardinality, Spans, and Events

These concepts are often lumped together as "telemetry volume," yet they must be distinguished:

| Concept | Meaning | Primary Cost |
| --- | --- | --- |
| **Metric update/sample** | One update to a Counter, Timer, Histogram, or DistributionSummary | Update CPU, contention, export/aggregation |
| **Time-series cardinality** | Number of distinct metric series formed by metric name + tag/label combinations | RAM, series count in registry/backend, indexing, and queries |
| **Span** | An operation with start/end, trace ID, span ID, parent, and attributes | Object allocation, export, storage, and queries |
| **Span event** | An event attached to an existing span | Payload/export size and trace size |

**Cardinality is not the same as update frequency.** A `Counter` with the same metric name and tags updated a million times still creates only one time series. However, a million updates still burn CPU and pressure export/aggregation. Conversely, updating once per request with a unique `request_id` tag creates cardinality roughly equal to request volume.

Creating a span per token does not directly increase metric cardinality, yet it produces massive span counts. Creating a `token_text` metric label both explodes cardinality and leaks content. These two issues require separate solutions.

### Side-by-Side Comparison

| Approach | A 2,000-Token Answer | Remarks |
| --- | ---: | --- |
| Span per token | 2,000 spans for one model call | Usually unnecessary |
| Event per token | 2,000 span events | Bloats traces |
| Counter update per token | 2,000 updates on one series | Cardinality can be low, update rate is high |
| One summary per stream | 1 write of chunk/token totals at termination | Sufficient for most ops dashboards |
| One span per model attempt | 1 span with duration and outcome | Represents a meaningful operation |
| Events at first content and terminal | Roughly 1–2 events/attempt | Marks key milestones without logging every token |

There is no single fixed number for every system. Deep debugging may temporarily need event-level detail, provided sampling, limits, and retention are strictly bounded.

## 3. Choosing Granularity: Request, Call, Attempt, Stream, and Chunk

In Spring AI, one request does not necessarily equal one model call. An agent may call the model to plan, invoke a tool, and call the model again. One model call may retry multiple attempts; each attempt may stream multiple chunks.

| Unit | Example | Telemetry to Record |
| --- | --- | --- |
| **Request** | User asks a question | End-to-end duration, outcome, request-level cost, and quality |
| **Model call** | One orchestration call to `ChatModel` | Model family, purpose, prompt/pipeline version where appropriate |
| **Attempt** | One provider invocation, including retries | Attempt duration, outcome, provider usage, retry reason |
| **Stream** | Sequence of response events for one attempt | TTFC, total duration, chunk count, output size, finish reason |
| **Chunk** | One content delta | Update in-memory accumulator; usually no dedicated span/metric |
| **Token** | Token unit counted by tokenizer/provider | Aggregate usage from final metadata or billing record |

A sensible observation hierarchy:

```text
request span
  retrieval span
  model call span
    attempt 1 span (timeout)
    attempt 2 span (completed)
  tool span
  model call span
    attempt 1 span (completed)
  evaluation span/job
```

Each attempt is an independently failable operation that consumes tokens and has its own duration. Chunks and tokens within an attempt aggregate into stream-level metrics. You do not need a child span for every chunk to know whether a stream emitted 120 chunks or 2,000 chunks.

### When Does an Individual Chunk Need Separate Recording?

Only when a specific product or operational question requires event-level detail, such as:

- Determining the exact first chunk the UI actually rendered.
- Investigating a streaming protocol with dropped or out-of-order sequence numbers.
- Diagnosing a parser failure occurring on a specific event type.

Even then, prefer recording the **first milestone**, **error milestone**, **final milestone**, or a strictly bounded sample. Never store every token in traces by default.

## 4. Telemetry Budgeting Before Writing Instrumentation

Before adding metrics or spans, define:

1. **Question to answer:** latency, throughput, errors, usage, cost, or quality?
2. **Unit to observe:** request, call, attempt, or stream?
3. **Time boundaries:** starting from subscribe, provider request, first content, or client-visible?
4. **Recording frequency:** once per request/attempt or per event?
5. **Cardinality:** which tags does each metric carry, and how many distinct values can each tag take?
6. **Sampling/retention:** how long are normal traces, slow/error traces, and temporary debug captures kept?
7. **Privacy:** could telemetry leak prompts, answers, document text, tenant IDs, or personal data?

### Example Telemetry Budget for One Model Stream

| Signal | Granularity | Typical Writes |
| --- | --- | ---: |
| `ai.stream.duration` | One stream/attempt | 1 |
| `ai.stream.time_to_first_content` | One stream with content | 0 or 1 |
| `ai.stream.content.chunks` | Total chunks in stream | 1 increment by total count |
| `ai.stream.output.utf16_units` | Total output size of stream | 0 or 1 summary |
| `ai.stream.usage.input_tokens` | Attempt final usage | 0 or 1 |
| `ai.stream.usage.output_tokens` | Attempt final usage | 0 or 1 |
| `ai.model.attempt` span | One provider attempt | 1 span |
| `first_content` span event | First content milestone | 0 or 1 |
| `stream_terminal` span event | Terminal milestone | 1 if span is recording |
| `token_received` event | Per token | 0 in normal design |

These figures are a reference budget, not a framework limit. If a request performs three model calls and four attempts, metrics/spans scale with attempts and requests as intended—still not with token count.

## 5. Metric Names and Tags: Keeping Time-Series Cardinality Controlled

A metric series is typically identified by metric name plus tag/label combination. Adding a tag with millions of values—such as `request_id`, `trace_id`, `token_text`, or `document_id`—causes registries and backends to create vast numbers of series.

### Appropriate Tags

| Tag | Usually Suitable? | Reason |
| --- | --- | --- |
| `provider_family=openai/azure/bedrock/...` | Yes | Small value set, useful for comparison |
| `model_family=small/medium/large` | Yes | Controlled model groups |
| `outcome=completed/error/cancelled/timeout` | Yes | Small value set |
| `stage=retrieval/model/tool/evaluation` | Yes | Small value set |
| `streaming=true/false` | Yes | Bounded boolean |
| `request_id` | No | Every request can introduce a new value |
| `trace_id` / `span_id` | No | Nearly unique identifiers |
| `prompt_text` / `token_text` | No | Extremely high cardinality and data leakage risk |
| `document_id` / `chunk_id` | Usually no | Large, shifting value set |
| `user_id` / raw `tenant_id` | Usually no | Cardinality and privacy |
| `pipeline_version` | Conditional | Only if version count is bounded with appropriate retention |

`prompt_version`, `corpus_version`, `dataset_version`, and `judge_version` are very valuable for quality analysis. However, if these change constantly or every experiment generates a new version, store them in trace attributes, audit/evaluation stores, or an analytics warehouse instead of putting all of them into metric labels.

### Do Not Put Identifying Data in Metrics to Find Traces

To jump from an anomalous metric to a specific trace, use **exemplars** if your metrics backend supports them, or correlate logs/traces by trace ID. An exemplar attaches a trace reference to a metric sample without creating a separate time series per trace.

## 6. Metrics Worth Measuring for AI Streaming

The following metrics answer most operational questions without per-token telemetry:

| Metric | Type | Meaning |
| --- | --- | --- |
| `ai.stream.duration` | Timer/Histogram | Time from stream boundary start to terminal |
| `ai.stream.time_to_first_content` | Timer/Histogram | Time to first useful content |
| `ai.stream.content.chunks` | Counter | Total chunk count, incremented once per stream |
| `ai.stream.output.utf16_units` | DistributionSummary | Output length in UTF-16 code units, not tokens |
| `ai.stream.max_inter_chunk_gap` | Timer/Histogram | Longest silence gap between content chunks |
| `ai.model.attempts` | Counter | Provider attempt count |
| `ai.model.retry` | Counter | Retry count |
| `ai.model.usage.input_tokens` | Counter | Input tokens from reliable usage |
| `ai.model.usage.output_tokens` | Counter | Output tokens from reliable usage |
| `ai.model.usage.unavailable` | Counter | Attempts missing final usage |
| `ai.request.cost` | DistributionSummary/Counter | Cost per request or attempt per pricing policy |

Follow your metrics backend's naming conventions; the examples above describe meaning and are not mandatory Spring AI standard names.

### Do Not Confuse Chunk Count with Token Count

A chunk may contain a partial token, multiple tokens, metadata, or an empty string. Tokenization depends on the model and tokenizer. Therefore:

- `chunk_count` measures content events/chunks.
- `output_utf16_units` measures string length in Java UTF-16 code units.
- `output_tokens` comes from provider usage or a matching tokenizer.

Never report chunk counts or character lengths as actual token usage unless the metric is explicitly named as an estimate and the estimation method is documented.

## 7. Accumulating Stats in Memory, Recording Metrics at Termination

An effective pattern creates a dedicated accumulator per stream subscription. Each chunk updates local state only; on complete/error/cancel, the recorder writes one summary.

```java
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;

final class StreamAccumulator {
    private static final long UNSET = -1L;

    private final long startedNanos = System.nanoTime();
    private final AtomicLong firstContentNanos =
            new AtomicLong(UNSET);
    private final AtomicLong lastContentNanos =
            new AtomicLong(UNSET);
    private final AtomicLong maxGapNanos =
            new AtomicLong(0L);
    private final LongAdder chunkCount = new LongAdder();
    private final LongAdder outputUtf16Units = new LongAdder();

    void onContent(String chunk) {
        if (chunk == null || chunk.isBlank()) {
            return;
        }

        long now = System.nanoTime();
        chunkCount.increment();
        outputUtf16Units.add(chunk.length());
        firstContentNanos.compareAndSet(UNSET, now);

        long previous = lastContentNanos.getAndSet(now);
        if (previous != UNSET) {
            long gap = now - previous;
            maxGapNanos.accumulateAndGet(gap, Math::max);
        }
    }

    StreamSnapshot finish(String outcome) {
        long endedNanos = System.nanoTime();
        long first = firstContentNanos.get();

        return new StreamSnapshot(
                outcome,
                endedNanos - startedNanos,
                first == UNSET ? -1L : first - startedNanos,
                maxGapNanos.get(),
                chunkCount.sum(),
                outputUtf16Units.sum());
    }
}

record StreamSnapshot(
        String outcome,
        long durationNanos,
        long timeToFirstContentNanos,
        long maxInterChunkGapNanos,
        long chunkCount,
        long outputUtf16Units) {}
```

The accumulator never calls `MeterRegistry`, exporters, or tracing APIs inside `onContent`. It only updates local numbers. `System.nanoTime()` measures elapsed time within the same process; never use it as a UTC timestamp. `String.length()` counts UTF-16 code units, so the field is explicitly named `outputUtf16Units`.

Reactive Streams requires signals to a single subscriber to be serialized; `LongAdder` and atomics here ensure the example tolerates callbacks coordinated across threads. If your adapter guarantees single-thread serialization and further optimization is needed, you can use unsynchronized state after benchmarking.

### Why Must the Accumulator Be Created Inside `defer`?

A publisher can be subscribed to multiple times. Creating the accumulator outside `Flux.defer` lets multiple subscribers share counters, mixing one request's chunks and latency with another's. Create state inside `defer` so each subscription gets its own isolated summary.

## 8. Recording `Timer`, `Counter`, and `DistributionSummary` Once

The recorder receives the summary when the stream ends. Tags contain only low-cardinality groups:

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.Timer;

final class StreamMetricsRecorder {
    private final MeterRegistry registry;

    StreamMetricsRecorder(MeterRegistry registry) {
        this.registry = registry;
    }

    void record(
            StreamSnapshot snapshot,
            String providerFamily,
            String modelFamily) {

        Tags tags = Tags.of(
                "provider", providerFamily,
                "model_family", modelFamily,
                "outcome", snapshot.outcome());

        registry.timer("ai.stream.duration", tags)
                .record(snapshot.durationNanos(), TimeUnit.NANOSECONDS);

        if (snapshot.chunkCount() > 0) {
            Counter.builder("ai.stream.content.chunks")
                    .tags(tags)
                    .register(registry)
                    .increment(snapshot.chunkCount());
        }

        if (snapshot.outputUtf16Units() > 0) {
            DistributionSummary.builder("ai.stream.output.utf16_units")
                    .tags(tags)
                    .register(registry)
                    .record(snapshot.outputUtf16Units());
        }

        if (snapshot.timeToFirstContentNanos() >= 0) {
            registry.timer("ai.stream.time_to_first_content", tags)
                    .record(snapshot.timeToFirstContentNanos(),
                            TimeUnit.NANOSECONDS);
        }

        if (snapshot.maxInterChunkGapNanos() > 0) {
            registry.timer("ai.stream.max_inter_chunk_gap", tags)
                    .record(snapshot.maxInterChunkGapNanos(),
                            TimeUnit.NANOSECONDS);
        }
    }
}
```

The recorder is called once per summary. `Counter.increment(amount)` adds the total chunk count in a single update; `DistributionSummary.record(amount)` records the stream's total output size. Each `Timer` gets one measurement per stream, not one per token.

In production, the registry caches meters by name and tags; re-registering the same meter ID returns the existing meter. Keep tag sets bounded—never put request IDs or token text into `Tags`.

### Wiring the Recorder into Reactor

Example stream measurement boundary:

```java
import java.util.concurrent.atomic.AtomicReference;

import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<String> measured(
        Flux<String> source,
        StreamMetricsRecorder recorder,
        String providerFamily,
        String modelFamily) {

    return Flux.defer(() -> {
        StreamAccumulator accumulator = new StreamAccumulator();
        AtomicReference<Throwable> failure = new AtomicReference<>();

        return source
                .doOnNext(accumulator::onContent)
                .doOnError(failure::set)
                .doFinally(signal -> {
                    String outcome = outcomeOf(signal, failure.get());
                    StreamSnapshot snapshot =
                            accumulator.finish(outcome);
                    recorder.record(
                            snapshot, providerFamily, modelFamily);
                });
    });
}

String outcomeOf(SignalType signal, Throwable error) {
    if (signal == SignalType.ON_COMPLETE) {
        return "completed";
    }
    if (signal == SignalType.CANCEL) {
        return "cancelled";
    }
    if (error instanceof java.util.concurrent.TimeoutException) {
        return "timeout";
    }
    return "error";
}
```

Place `measured(...)` at the boundary you want to measure. If `source` sits downstream of timeout/retry, this yields the final request summary; if placed inside each attempt, it yields an attempt summary. When a `timeout` operator sits **outside** the measured publisher, `source` may see `CANCEL` while downstream sees `TimeoutException`; record outcomes at both boundaries when you need to distinguish attempt cancellation from request timeout.

Do not attach the same recorder at the adapter, `ChatClient`, and controller if all three measure the same stream duration. Pick one owner per metric to avoid double recording.

## 9. Recording Token Usage Once at Attempt End

Token usage is billing/usage data, not chunk count. Providers may send usage in the final `ChatResponse`, response metadata, or a separate billing API. With streaming:

- Some providers send usage only on the final event.
- Some adapters do not expose usage when calling `.content()`.
- Some providers emit cumulative usage snapshots; verify semantics before summing.
- On cancel or timeout, final usage may be missing even though the provider consumed resources.

### Rules for Recording Usage

1. Attach usage to the **provider call/attempt ID**, not to individual token events.
2. Mark `FINAL` only when the provider/adapter confirms final usage.
3. If only a provisional snapshot exists, store `PARTIAL` and the data source.
4. If no metadata arrived, record `UNAVAILABLE`; never default to 0.
5. On retries, total request cost sums attempts that actually incurred cost, without double-counting cumulative snapshots within one attempt.
6. Reconcile against billing records when the provider delivers delayed usage data.

Example adapter receiving final response usage:

```java
record TokenUsage(
        long inputTokens,
        long outputTokens,
        String usageState) {}

void recordFinalUsage(
        TokenUsage usage,
        MeterRegistry registry,
        String providerFamily,
        String modelFamily) {

    if (!"FINAL".equals(usage.usageState())) {
        registry.counter(
                "ai.model.usage.not_final",
                "provider", providerFamily,
                "model_family", modelFamily,
                "usage_state", usage.usageState())
                .increment();
        return;
    }

    registry.counter(
            "ai.model.usage.input_tokens",
            "provider", providerFamily,
            "model_family", modelFamily)
            .increment(usage.inputTokens());

    registry.counter(
            "ai.model.usage.output_tokens",
            "provider", providerFamily,
            "model_family", modelFamily)
            .increment(usage.outputTokens());
}
```

This example shows a recorder called **once per attempt**. In a real app, read the provider adapter's usage object/fields and validate against nulls or negatives per contract. When `usageState` is not `FINAL`, increment a counter with bounded state tags; never construct metric labels from raw provider responses.

### `content()` vs. `chatResponse()`

`ChatClient.stream().content()` is convenient when only text is needed, yet it may strip metadata such as usage, finish reason, or response ID depending on version/adapter. If evaluation, cost tracking, or auditing needs end-of-stream metadata, use an appropriate response stream (such as `chatResponse()` where supported by your API/version) or an adapter that preserves both content and metadata. Never open a second subscription just for usage if doing so triggers a second model call at the provider.

## 10. One Span per Operation, Events for Key Milestones

A span should represent an operation with a clear start and end, such as:

- One AI request.
- One model call/attempt.
- One retrieval or tool operation.
- One background evaluation job.

Do not create a span per token or chunk. A 3,000-chunk stream still needs only one span for the model attempt, carrying aggregated attributes:

| Attribute / Event | When Recorded |
| --- | --- |
| `provider.family`, `model.family` | At span creation |
| `stream.first_content` | Once when the first useful content appears |
| `stream.retry` | Once at the retry boundary when a new attempt starts |
| `stream.chunk_count` | Aggregated count recorded at termination |
| `stream.output_utf16_units` | Aggregated count recorded at termination |
| `stream.usage_state` | When final usage arrives or at termination |
| `stream.outcome` | Complete/error/cancel/timeout |
| `stream.duration_ms` | Aggregated duration at termination if needed as attribute |

### OpenTelemetry Span Lifecycle Example

```java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import reactor.core.publisher.Flux;

Flux<String> traced(
        Flux<String> source,
        io.opentelemetry.api.trace.Tracer tracer) {

    return Flux.defer(() -> {
        Context parent = Context.current();
        Span span = tracer.spanBuilder("app.ai.model.stream")
                .setParent(parent)
                .startSpan();
        Context streamContext = parent.with(span);
        StreamAccumulator accumulator = new StreamAccumulator();
        AtomicBoolean firstEventRecorded = new AtomicBoolean(false);
        AtomicReference<Throwable> failure = new AtomicReference<>();

        return source
                .doOnNext(chunk -> {
                    accumulator.onContent(chunk);
                    if (chunk != null && !chunk.isBlank()
                            && firstEventRecorded.compareAndSet(false, true)
                            && span.isRecording()) {
                        try (Scope ignored = streamContext.makeCurrent()) {
                            span.addEvent("stream.first_content");
                        }
                    }
                })
                .doOnError(error -> {
                    failure.set(error);
                    if (span.isRecording()) {
                        span.recordException(error);
                        span.setStatus(StatusCode.ERROR);
                    }
                })
                .doFinally(signal -> {
                    String outcome = outcomeOf(signal, failure.get());
                    StreamSnapshot snapshot = accumulator.finish(outcome);
                    try (Scope ignored = streamContext.makeCurrent()) {
                        span.setAttribute(
                                "stream.outcome", snapshot.outcome());
                        span.setAttribute(
                                "stream.chunk_count", snapshot.chunkCount());
                        span.setAttribute(
                                "stream.output_utf16_units",
                                snapshot.outputUtf16Units());
                        if (snapshot.timeToFirstContentNanos() >= 0) {
                            span.setAttribute(
                                    "stream.ttfc_ms",
                                    snapshot.timeToFirstContentNanos()
                                            / 1_000_000.0);
                        }
                    } finally {
                        span.end();
                    }
                });
    });
}
```

This is a skeleton for a span at the stream boundary; add dependency injection and operator-aware timeout classification. `span.isRecording()` avoids unnecessary event/attribute work when a span is unsampled. Never attach chunk or token text to spans. Scopes open only inside synchronous callbacks and close right away; `span.end()` is called once inside `doFinally`.

### Bounded Events

A span may record a few events such as `first_content`, `retry_scheduled`, `timeout`, and `stream_terminal`. Avoid emitting an event on every chunk when you only need total output size. To diagnose anomalous streams, you can record:

- The first chunk.
- The first chunk after an anomalous idle gap.
- An event when crossing an alert threshold (e.g., gap exceeding SLA).
- The terminal outcome.

Cap events per span and never attach text payloads.

## 11. Use Spring AI's Built-In Observations Instead of Duplicating Them

Spring AI / Spring Boot may already provide observations and metrics for components such as `ChatClient`, `ChatModel`, embeddings, or vector stores depending on version and configuration. Before adding spans or timers:

1. Inspect existing observations and actual operation names in traces.
2. Determine whether an observation measures request orchestration, model attempt, or transport.
3. Determine whether built-in metrics already record duration or token usage.
4. Add only missing boundaries, such as first visible content or total stream chunk counts.
5. Never create a second custom observation for the exact same model call just to count tokens or chunks.

A clean design keeps `ChatModel`'s standard observation, adds an application-level span/metric only if the boundary differs, and writes aggregated chunk summaries at termination. Every signal has one clear owner and clear semantics.

### Avoiding Double-Counted Tokens

If Spring AI or provider instrumentation already records final usage, a custom recorder should not add the same usage again into a metric with identical semantics. You can:

- Use the existing standard metric.
- Add a separate metric with a distinct name/namespace if the purpose genuinely differs (such as reconciled usage).
- Record provenance and usage state in the audit store.

Never add usage on every response snapshot if snapshots are cumulative. Verify whether the provider emits deltas or cumulatives before summing.

## 12. Histograms, Percentiles, and Exemplars

Timers and histograms reveal latency distributions instead of just averages. Useful metrics:

- p50/p90/p95/p99 stream duration.
- p50/p95 time-to-first-content.
- p95 max inter-chunk gap.
- Distribution of chunk counts and output sizes per stream.

Choose histogram buckets matching your SLA and real latency range. Too many buckets or tags inflate backend storage and query cost. Whether percentiles are computed client-side or backend-side depends on the system; understand the semantics before comparing across instances.

### Exemplars

Exemplars let a metric sample point to a concrete trace, usually carrying `trace_id`/`span_id`. When p99 latency spikes, operators can open an exemplar trace to inspect which attempt was slow, whether retries fired, or which tool call dragged.

An exemplar is not an ordinary label. Never add `trace_id` as a metric tag to achieve the same effect, as that creates a new time series for every trace.

### Span Sampling

You do not necessarily need to export every successful trace in production:

| Trace Type | Recommended Policy |
| --- | --- |
| Normal, low-latency requests | Head sampling at an appropriate rate |
| Errors / timeouts / exhausted retries | Prioritize keeping via tail sampling or matching policy |
| Anomalous p95/p99 latency | Keep representative samples and exemplars |
| Token/chunk protocol debugging | Temporary sampling, capped events, short retention |
| Sensitive data | Never log raw prompts/answers; sampling does not replace privacy controls |

Tail sampling requires a collector able to buffer traces and decide after the trace finishes. If a span was dropped before reaching the collector, a tail policy cannot recover it.

## 13. Logs: One Summary Entry Instead of One Line per Token

A structured log at termination might look like:

```json
{
  "event": "ai.stream.terminal",
  "request_id": "req-91",
  "call_id": "answer-1",
  "attempt": 2,
  "provider_family": "provider-a",
  "model_family": "medium",
  "outcome": "completed",
  "chunk_count": 84,
  "output_utf16_units": 6420,
  "time_to_first_content_ms": 310,
  "stream_duration_ms": 2480,
  "usage_state": "FINAL",
  "input_tokens": 1100,
  "output_tokens": 980
}
```

This is an illustrative summary log; trace IDs can be injected automatically by the logging bridge. Keep request/call/attempt IDs in logs and audits for lookup; never use them as metric tags. Never log raw answers, prompts, or source documents into standard logs.

### When Should You Log Individual Chunks?

Only during targeted debugging, with:

- Explicit sampling (e.g., a tiny fraction of requests).
- Caps on chunks/bytes per request.
- Redaction and access controls.
- Short retention.
- Time-boxed feature flags with an accountable owner.

Normal production dashboards should rely on summaries and operation-level traces.

## 14. Token Usage, Cost, and Quality at the Attempt and Request Levels

One request can span multiple attempts. If attempt 1 timed out after consuming tokens and attempt 2 completed, request cost is not just attempt 2's usage. Conversely, if a provider emits cumulative snapshots within one attempt, summing every snapshot double-counts.

| Level | What to Aggregate |
| --- | --- |
| **Attempt** | Final input/output tokens, provider request ID, pricing version, usage state, attempt cost |
| **Model call** | Sum of costs across attempts in that call; retry count; terminal result |
| **Request** | Sum of costs across associated model/tool calls; latency; outcome; answer quality |
| **Dataset evaluation** | Relevance, groundedness, completeness, citation support per case/version |

### Cost Is Not Equivalent to Token Count

Cost can depend on:

- Input tokens, output tokens, and cached tokens.
- Model/provider pricing tier.
- Tool usage, image/audio tokens, or dedicated compute.
- Batch/priority/region tiers.
- Discounts, currency, and effective date of the price table.

Record `pricing_version` in audit/evaluation records so cost calculations are reproducible. Never create a separate metric series per unique request cost ID or per user.

### Connecting to Quality

A 1,000-token answer is not automatically better than a 300-token answer. To evaluate trade-offs:

- Compare groundedness, relevance, and completeness on the same dataset.
- Compare token usage and cost on identical model/prompt/corpus versions.
- Compare TTFC and stream duration alongside outcome and partial state.
- Inspect the final evidence manifest sent to the model.
- Track partial-response, timeout, and retry rates.

Lightweight metrics are sufficient to catch regressions when linked to appropriate version/provenance metadata in traces or evaluation stores.

## 15. Testing: Many Chunks, Yet Only One Summary Recorded

The test below uses `SimpleMeterRegistry` to verify the recorder: a multi-chunk stream still records one duration observation, one output-size sample, and the exact total chunk count. This is a granularity test, not a load benchmark.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamMetricsGranularityTest {

    @Test
    void recordsOneSummaryForManyChunks() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        StreamMetricsRecorder recorder =
                new StreamMetricsRecorder(registry);

        Flux<String> measured = measured(
                Flux.just("one ", "two ", "three ", "four"),
                recorder,
                "provider-a",
                "medium");

        StepVerifier.create(measured)
                .expectNext("one ", "two ", "three ", "four")
                .verifyComplete();

        var tags = io.micrometer.core.instrument.Tags.of(
                "provider", "provider-a",
                "model_family", "medium",
                "outcome", "completed");

        assertEquals(1,
                registry.timer("ai.stream.duration", tags).count());
        assertEquals(4.0,
                registry.counter("ai.stream.content.chunks", tags)
                        .count());
        assertEquals(1,
                registry.summary(
                        "ai.stream.output.utf16_units", tags).count());
    }
}
```

This illustrative test assumes `StreamAccumulator`, `StreamSnapshot`, `StreamMetricsRecorder`, and `measured(...)` live in an accessible test/production package. `Timer.count()` is the number of duration recordings; the Counter total is total chunks; `DistributionSummary.count()` is the number of stream summaries. A four-chunk stream still creates only one `Timer` record and one `DistributionSummary` record.

### Testing That Multiple Subscriptions Do Not Share an Accumulator

Add a test with two subscribers to a cold publisher and assert each subscription creates its own summary. If the accumulator was created outside `Flux.defer`, two subscribers share state and corrupt chunk counts and durations.

### Testing Different Terminal Paths

| Scenario | Check |
| --- | --- |
| Complete | One summary with outcome `completed` |
| Error | One summary with outcome `error`, no first content if none emitted |
| Cancel | One summary with outcome `cancelled` at the measured boundary |
| Downstream timeout | Request boundary `timeout`; upstream attempt may see `cancelled` |
| Retry | One summary per attempt plus one request summary if measured at outer boundary |
| No content | No TTFC recorded; chunk count and output size equal 0 |
| Usage unavailable | Do not record token count as 0; record `unavailable` state |

## 16. Diagnosing Telemetry When Volume Is Still Too Large

If trace or metric storage grows abnormally, investigate in order:

1. **Span volume:** spans per request, spans per model attempt, span events per span.
2. **Metric cardinality:** series counts by metric name and label combinations; look for labels containing IDs or text.
3. **Update frequency:** metric updates/second; look for `increment()` or `record()` inside `onNext`/token callbacks.
4. **Log volume:** log lines/request, bytes/request, raw content.
5. **Sampling:** fraction of traces kept, error/slow trace coverage.
6. **Duplicate instrumentation:** check whether Spring AI observation, Micrometer, OpenTelemetry agent, and custom adapters measure the same operation.
7. **Export pipeline:** queue saturation, batch size, exporter retries, and collector drops.

### Symptom Table

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| One request has thousands of spans | Span created inside token/chunk callback | Switch to one span per attempt with milestone events |
| Cardinality grows with request volume | `request_id`/`trace_id` inside metric tags | Move IDs to traces/logs/exemplars |
| Cardinality grows with prompt text | Raw prompt or dynamic label used as tag | Use bounded prompt version or trace attribute |
| CPU spikes despite flat series count | `Counter`/`Timer` updated on every token | Accumulate locally, record one summary at termination |
| Traces are huge despite few spans | Raw prompts/answers or chunk payloads in attributes/events | Keep aggregate metadata only; apply redaction |
| Token totals multiplied several times | Summing cumulative usage snapshots | Keep final snapshot only or compute deltas per contract |
| Cancelled streams lack usage | Provider omitted final usage | Record `unavailable`/`partial`; reconcile with billing |
| Built-in and custom metrics doubled | Two instrumentation owners recording the same metric | Pick one owner; rename or adjust semantics if distinct |

## 17. Practice Exercise

A Spring AI endpoint answers RAG questions. One stream emits 1,500 chunks and roughly 2,200 output tokens. The team added telemetry as follows:

| Component | Current Implementation |
| --- | --- |
| Token callback | Creates one child span per token |
| Metric | `ai.token.received{request_id, token_text}` increments once per token |
| Logging | Logs full token text at INFO level |
| Stream timer | Records one duration on completion |
| Usage | Sums every usage snapshot received |
| Evaluation | Records groundedness and completeness per request |

After one day, tracing backend span volume surged, the metrics registry grew to millions of series, log storage ballooned, and token totals far exceeded provider billing. The p95 duration dashboard still renders, yet slow requests are hard to trace down.

**Questions:**

1. Identify both the cardinality issue and the update-frequency issue in the current metric.
2. Propose a span hierarchy sufficient to diagnose model streams and retries.
3. Which milestones are worth recording as span events?
4. Design summary metrics for the 1,500 chunks without emitting one sample per token.
5. Where should token usage and cost come from, and how should cumulative snapshots be handled?
6. Which mechanism lets you jump from a p95 metric to a representative trace without adding `trace_id` to metric labels?
7. How can you retain investigative capability when you briefly need to debug chunk protocols?
8. How can you detect whether Spring AI's built-in instrumentation is duplicating a custom metric or span?

### Suggested Answers

1. `request_id` and `token_text` explode cardinality; updating the `Counter` on every token causes high update frequency even on a single series. `token_text` also risks leaking content.
2. One request span, one span per model call/attempt, plus retrieval/tool spans if applicable. Stream chunks roll up into attempt attributes/metrics; never create a child span per token.
3. First content, retry scheduled, timeout/error if any, and terminal complete/cancel. Add an idle-threshold-exceeded event only if needed for diagnosis.
4. A local accumulator counts chunks, output size, first-content timestamp, and max gap; at termination it writes one `Timer` duration, one `Counter` increment of 1,500 chunks, and one `DistributionSummary` record of total output size.
5. Read final usage from the provider/adapter or billing reconciliation, keyed by provider call/attempt ID. If snapshots are cumulative, take only the final snapshot or compute deltas per contract; never sum every snapshot.
6. Use exemplars supporting `trace_id`/`span_id`, or structured log/trace correlation; `trace_id` is never a metric label.
7. Enable low-rate debug sampling with strict chunk/byte and duration caps, content redaction, and short retention; turn it off after investigation.
8. Inspect observations and metrics exported by Spring AI, Micrometer Tracing, and the Java Agent; compare metric names, span names, and boundaries. Designate one owner per signal and never double-count usage.

## Takeaways

- **Metric updates differ from cardinality:** many updates to one series still burn CPU; tags holding IDs or text create huge series counts.
- **Never create spans or events per token:** one span per request/model attempt, events for first content/retries/terminal, and an end-of-stream summary are usually sufficient.
- **Accumulate locally, record once:** count chunks, output size, TTFC, and max gap in a per-subscription accumulator; record metrics on complete/error/cancel.
- **Token usage comes from reliable metadata:** chunk/character counts are not token counts; partial/unavailable usage does not mean 0.
- **Tags must stay low-cardinality:** request/call/attempt/trace IDs belong in traces/logs/audits; use exemplars to link metrics to traces.
- **Avoid duplicate instrumentation:** inspect existing Spring AI/Micrometer/OTel signals before adding custom metrics or spans.
- **Telemetry must support quality evaluation:** link aggregated usage/cost/latency with attempts, evidence manifests, prompt/model/pipeline versions, relevance, and groundedness without putting token text into metrics.
