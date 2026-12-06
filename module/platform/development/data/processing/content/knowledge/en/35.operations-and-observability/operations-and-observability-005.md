# Correlating Logs, Metrics, and Traces with a Shared Processing Context

A pipeline may successfully read data yet produce an incorrect report, run unusually slowly, or stall at the sink write step. When that happens, each observability signal answers only part of the question: **logs** describe what happened, **metrics** measure frequency and magnitude of impact, and **distributed traces** show timing and relationships across processing steps. If the three signals do not share context, operators struggle to tell whether they refer to the same batch, window, or execution.

This lesson belongs to the **Operations and Observability** chapter in the **DATA_PROCESSING** module. We will attach logs, metrics, and traces across normalization, filtering, transformation, grouping, join, and aggregation steps using Java Collections/Stream API, while examining **batch, streaming, distributed processing, checkpoints, backpressure, retries, and result verification**.

The goal is to design a consistent context, propagate it across processing boundaries, and verify that an operator can navigate from a high-level symptom to the exact failing step without logging sensitive business data.

## 1. Three Complementary Observability Signals

| Signal | Primary question | Example at the `join` step | Caveat to remember |
|---|---|---|---|
| **Log** | What happened, and under what circumstances? | `run_id=... stage=join error_code=KEY_MISMATCH` | Events can be missing, duplicated, or sampled |
| **Metric** | How often, at what rate/latency, and did it breach a threshold? | Error record count, p95 latency, consumer lag | Usually aggregated by labels; should not contain per-record/run IDs |
| **Trace** | How are operations linked and where was time spent? | `read → normalize → join → aggregate → write` | Only collected/stored traces can be queried; may be sampled |

Example: metrics show `join_unmatched` rate jumped from 1% to 18% over 5 minutes. An operator queries logs by time range and stage to discover that the dimension table version just changed, then opens a related trace to see dimension lookup wait times spiking. All three signals lead to a faster conclusion when they share **pipeline name, stage, version, and timestamps** under one convention.

**Correlation does not mean putting the exact same ID everywhere.** Logs and traces can carry `run_id`/`trace_id` because individual events have bounded volume; time-series metrics must use labels with **finite, stable** value sets such as `pipeline`, `stage`, and `outcome`. To jump from a metric to a specific trace, use **exemplars** if supported by your stack rather than turning `trace_id` into a metric label.

## 2. Designing a Shared Processing Context

Before adding logging/tracing libraries, standardize identifiers and field semantics.

| Field | Scope | Role |
|---|---|---|
| `pipeline` | Stable logical name, from an allowlist | Groups logs/metrics/traces for a pipeline |
| `stage` | Stable step name (`read`, `validate`, `join`, `write`…) | Pinpoints the failing or slow step |
| `run_id` | One logical run or well-defined unit of work | Finds logs for the same batch/job or window sequence |
| `attempt_id` | One execution attempt, changes on retry/restart | Distinguishes retries from the initial execution |
| `trace_id` | One trace of a distributed system per tracing standard | Opens the span tree or correlated path |
| `span_id` | One operation within a trace | Attaches logs to the active span |
| `partition`, `checkpoint_id` | Partition and progress milestone when meaningful | Investigates replays, lag, and commit boundaries |
| `window_start`, `window_end` | Specific event-time window | Investigates late events, watermarks, and aggregates |
| `transform_version` | Version of rules/code/schema | Compares runs before and after changes |

Not every stage needs every field. For example, a whole-file batch has `run_id` though not necessarily `partition`; streaming has `partition`/`checkpoint_id` or `window` though not every event shares a single global run. For continuous systems, explicitly define the **unit of observation** (job, partition, micro-batch, window, or event) before attaching IDs.

### Distinguishing Run, Attempt, and Trace

- **`run_id`** identifies the logical processing unit. When replaying the same batch after an error, preserve `run_id` to find all attempts. IDs must be opaque strings generated independently of sensitive data.
- **`attempt_id`** is generated fresh for each attempt; you can see failure in attempt 1 and success in attempt 2.
- **`trace_id`** is issued and managed by the tracing system according to span relationships. A replay hours later **can be a new trace** while still carrying the same `run_id`; store a reference or span link between runs if needed. Do not force all retries over long spans of time into a single giant trace.
- **`span_id`** changes per operation; never construct it manually by slicing `run_id`.

Under the W3C Trace Context standard, trace IDs and span IDs are **32** and **16** hex characters respectively. The system must rely on tracing/propagation libraries to generate and validate compliant IDs, never constructing IDs from emails, business keys, or offsets.

A structured log event can look like this:

```json
{
  "timestamp": "2026-11-29T03:00:08.120Z",
  "level": "INFO",
  "pipeline": "orders_daily",
  "stage": "join_catalog",
  "run_id": "c45eab80-5fad-4b11-a207-ff308b6b19c1",
  "attempt_id": "2",
  "trace_id": "7b00dfc36eae4573aa137bf451241c2e",
  "span_id": "e82ba756a35b710e",
  "transform_version": "v4",
  "input_rows": 10000,
  "output_rows": 9930,
  "unmatched_rows": 70,
  "event": "stage_completed"
}
```

This is **simulated sample data**. In practice, `trace_id` and `span_id` must come from an active valid span context, and the logger must be configured to emit JSON or an equivalent structured format. Merely adding keys to a context object without configuring the log backend does not guarantee they appear in your observability store.

## 3. Model for Propagating Context Through the Pipeline

```mermaid
flowchart TD
    A[Receive input / batch / message] --> B[Create or extract ProcessingContext]
    B --> C[Span: read]
    C --> D[Span: validate / normalize]
    D --> E[Span: join]
    E --> F[Span: aggregate]
    F --> G[Span: write]
    G --> H[Commit results and checkpoint]
    D -. log by run and stage .-> L[(Log store)]
    E -. metrics with bounded labels .-> M[(Metric store)]
    F -. span and safe attributes .-> T[(Trace store)]
    G -. log + metric + span .-> L
    G -. counter / histogram .-> M
    G -. duration, status .-> T
```

An effective implementation creates an **immutable `ProcessingContext`** and passes it explicitly to functions that need execution metadata:

```java
import java.util.Objects;
import java.util.UUID;

record ProcessingContext(
        String pipeline,
        UUID runId,
        UUID attemptId,
        String transformVersion) {
    ProcessingContext {
        Objects.requireNonNull(pipeline);
        Objects.requireNonNull(runId);
        Objects.requireNonNull(attemptId);
        Objects.requireNonNull(transformVersion);
    }
}
```

This context holds **approved** operational identifiers—no raw records, tokens, emails, or passwords. Values like `pipeline` and `transformVersion` should come from an approved config/version catalog rather than directly from external requests.

`ProcessingContext` can be propagated via:

1. Function parameters of `normalize`, `filter`, `join`, and `aggregate` steps.
2. Queued job metadata or message headers, with schema validation, size limits, and source checks.
3. The observability library's tracing context (typically via scope/context propagation).
4. Durable checkpoint/run metadata when an execution may restart.

Different mechanisms serve different boundaries. **Do not rely solely on `ThreadLocal` or MDC** for propagation: they belong only to the current thread and are lost when work hops to another thread or another worker.

## 4. Context-Aware Structured Logging

For batch pipelines, log **stage-level events** rather than logging every record after each `map` or `filter`.

```text
timestamp=... level=INFO  pipeline=orders_daily stage=read
run_id=R1 attempt_id=A1 event=stage_completed input_rows=10000

timestamp=... level=INFO  pipeline=orders_daily stage=validate
run_id=R1 attempt_id=A1 event=stage_completed
input_rows=10000 valid_rows=9900 rejected_rows=100

timestamp=... level=ERROR pipeline=orders_daily stage=write
run_id=R1 attempt_id=A1 error_code=SINK_TIMEOUT event=stage_failed

timestamp=... level=INFO  pipeline=orders_daily stage=write
run_id=R1 attempt_id=A2 event=stage_completed output_rows=9900
```

In this example, `R1` is the same run while `A1` and `A2` are two attempts. Re-logging the stage on attempt 2 does not mean business data was written twice; **correctness still must be verified at the sink and checkpoint**.

### Choosing Log Fields and Log Levels

| Scenario | Fields to log | Do not log by default |
|---|---|---|
| Stage start/end | Run, attempt, stage, version, status, counts, duration | Full input/output payloads |
| Validation errors | Rule code, rejected row count, error counts by category | Emails, financial details, raw failing records |
| Join errors | Error code, logical source/sink, unmatched count | Join keys containing personal data |
| Sink/retry errors | Fixed error code, attempt, retry count, commit status if known | Connection strings, tokens, parameterized queries |
| Checkpoint completion | Checkpoint ID, partition, confirmed progress | Checkpointed payload |

Handle exception messages carefully: exceptions from databases/HTTP clients can contain URLs, SQL parameters, headers, or response bodies. Unless safety is verified, log **error codes and categories** rather than dumping `exception.getMessage()` or full stack traces to public log streams. Deeper diagnostics can be stored in a restricted channel with separate access controls.

Logs need rate limits, per-event size caps, and retention bounds. When one bad input triggers millions of identical errors, aggregate counts over time to avoid turning observability itself into an outage.

## 5. Metrics: Same Semantics Without High-Cardinality IDs

In metrics, every label combination can create a new time series. If a metric has a `run_id` label across 100,000 daily runs, series count explodes rapidly; adding `event_id` or `customer_id` makes it far worse.

Pick a low, stable label set:

```text
pipeline = orders_daily
stage    = validate | join | aggregate | write
outcome  = success | error
error_code = MISSING_FIELD | JOIN_MISS | SINK_TIMEOUT  # if code count is bounded
```

| Metric group | Description | Example usage |
|---|---|---|
| Records read/processed counter | Increments by records passing each stage | Detect throughput drops |
| Categorized error counter | Increments per classified error | Detect validation/retry spikes |
| Stage duration histogram | Processing time distribution | Find p95/p99 and slow stages |
| Queue or in-flight gauge/histogram | Instantaneous backlog | Detect backpressure |
| Consumer lag / checkpoint age | Lag behind source progress | Find slow partitions or stuck workers |
| Watermark lag / late events | Event-time lag | Identify windowing issues |
| Telemetry dropped / export failures | Lost observability signals | Know when dashboards lack full evidence |

Depending on tooling, metrics may differ in names, units, and suffixes. More important than exact names is **explicit definition**: does the count track records read, records attempted, records durably written, or records confirmed post-checkpoint? Never reuse one `processed_total` metric for four different meanings.

### Metrics During Retries or Replays

An event may be reprocessed after a failure between output commit and checkpoint. Therefore:

- An `attempted_rows` counter can increment **on every attempt**, including replayed events.
- A `rejected_rows` counter must follow its published counting rule; if counted per attempt, state that explicitly.
- A `committed_rows` counter tracks operations confirmed successful at the sink, yet observational metrics still do not guarantee "exactly once" because exporters can lag/drop data and instrumentation can rerun.
- **Exact revenue or final row counts** must come from the durable sink/reconciliation, never using metric sums as a business ledger.

If your stack supports **exemplars**, a histogram observation can attach a reference to a `trace_id` so you can jump from a latency chart straight to a trace. Exemplars differ from time-series labels: they do not create a separate time series per trace.

## 6. Traces: Exposing Boundaries and Processing Time

A trace captures related **spans**. Depending on scale and sampling policy, the trace unit can be a request, micro-batch, or short job; avoid creating a separate span for every record in a stream of millions of events/second if it bottlenecks the system.

```text
trace: batch orders_daily run=R1 attempt=A1
  read_source                   42 ms
  validate                    110 ms
  join_dimension              280 ms
    fetch_dimension           230 ms
  aggregate                    70 ms
  write_sink                  410 ms
    database_commit           350 ms
```

The goal of the trace here is to reveal total processing time and which stage is slow. Do not attach raw record data, emails, or full SQL strings to span attributes/events.

**Execution paths are not always a straight tree.** In a two-source join, one output depends on two distinct inputs/traces. Where appropriate, use **span links** to model relationships to multiple source contexts rather than claiming a single parent captures all causality. In continuous streaming, do not keep one root span open for days; split traces by finite units of work and connect them via run/checkpoint/window context.

### Sampling and Completeness

Sampling is typically applied to detailed traces due to high volume. Options include:

- Rate-based sampling at ingestion (head sampling) for normal executions.
- Preferentially retaining error/slow traces after observing outcomes (tail sampling), if supported by infrastructure and budget.
- Retaining aggregated metrics and key state logs under separate policies; **never rely on sampled traces** to compute exact record counts or pipeline-wide error rates.

Absence of a trace in storage **does not mean** the stage never ran; the trace may simply not have been sampled or exported yet. Monitor exporter health and sampling rates to avoid false inferences during investigations.

## 7. Java 17 Example: Logs, Counters, Histograms, and Spans in One Stage

This example uses **SLF4J MDC** and the **OpenTelemetry API** to illustrate capturing all three signals for a `validate` step. A real application requires SLF4J, OpenTelemetry API/context dependencies, SDK/exporter configuration, and a logging backend. The snippet presents an instrumentation contract rather than a standalone runnable program.

```java
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

import java.util.List;
import java.util.Map;
import java.util.Objects;
import static io.opentelemetry.api.common.AttributeKey.stringKey;

record Order(String id, String region, long amountCents,
             boolean valid) {}

public final class ValidationTelemetry {
    private static final Logger LOG =
            LoggerFactory.getLogger(ValidationTelemetry.class);

    private final Tracer tracer;
    private final LongCounter acceptedRows;
    private final DoubleHistogram durationMs;

    public ValidationTelemetry(Tracer tracer, Meter meter) {
        this.tracer = Objects.requireNonNull(tracer);
        Objects.requireNonNull(meter);
        this.acceptedRows = meter.counterBuilder("processing_accepted_rows")
                .setUnit("{row}")
                .build();
        this.durationMs = meter.histogramBuilder("processing_stage_duration")
                .setUnit("ms")
                .build();
    }

    public long validate(
            List<Order> batch, ProcessingContext context) {
        Objects.requireNonNull(batch);
        Objects.requireNonNull(context);

        final String stage = "validate";
        final long started = System.nanoTime();
        String outcome = "error";
        Map<String, String> previousMdc = MDC.getCopyOfContextMap();

        Span span = tracer.spanBuilder("pipeline.validate")
                .setAttribute("pipeline.name", context.pipeline())
                .setAttribute("stage.name", stage)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            MDC.put("pipeline", context.pipeline());
            MDC.put("stage", stage);
            MDC.put("run_id", context.runId().toString());
            MDC.put("attempt_id", context.attemptId().toString());

            SpanContext spanContext = Span.current().getSpanContext();
            if (spanContext.isValid()) {
                MDC.put("trace_id", spanContext.getTraceId());
                MDC.put("span_id", spanContext.getSpanId());
            } else {
                MDC.remove("trace_id");
                MDC.remove("span_id");
            }

            long validRows = batch.stream()
                    .filter(order -> order != null
                            && order.valid()
                            && order.region() != null
                            && order.amountCents() >= 0)
                    .count();

            // Metric labels use only low-cardinality values.
            Attributes labels = Attributes.of(
                    stringKey("pipeline"), context.pipeline(),
                    stringKey("stage"), stage,
                    stringKey("outcome"), "success");
            acceptedRows.add(validRows, labels);

            LOG.info("stage_completed input_rows={} accepted_rows={} " +
                     "rejected_rows={}",
                    batch.size(), validRows, batch.size() - validRows);
            outcome = "success";
            return validRows;
        } catch (RuntimeException ex) {
            // Log stable error code; keep raw exception messages
            // or unvetted record data out of telemetry.
            span.setStatus(StatusCode.ERROR, "VALIDATION_FAILED");
            LOG.error("stage_failed error_code=VALIDATION_FAILED");
            throw ex;
        } finally {
            Attributes labels = Attributes.of(
                    stringKey("pipeline"), context.pipeline(),
                    stringKey("stage"), stage,
                    stringKey("outcome"), outcome);
            durationMs.record(
                    (System.nanoTime() - started) / 1_000_000.0, labels);
            span.end();
            if (previousMdc == null) MDC.clear();
            else MDC.setContextMap(previousMdc);
        }
    }
}
```

Key takeaways from the example:

1. **Shared stage:** logs, metrics, and spans share `pipeline`/`stage` and the `success/error` outcome convention. Operators can filter metrics by stage and locate matching logs by time.
2. **Detailed identifiers:** `run_id` and `attempt_id` live in logs, while `trace_id` and `span_id` come from the active span; **none** of these IDs are added to metric labels.
3. **Duration:** uses `System.nanoTime()` for elapsed duration, while log timestamps use wall-clock time. Avoid subtracting two `Instant.now()` calls when high-stability latency measurements are needed.
4. **MDC is thread-local state:** save/restore the previous map in `finally` to prevent leaking context into unrelated tasks when thread pools reuse threads. When auto-instrumentation already injects trace IDs into logs, avoid double-configuring mechanisms that duplicate or overwrite values incorrectly.
5. **Counter semantics:** `acceptedRows` here counts records passing validation **per function call**. It does not prove data committed at the sink. If the same batch retries, the counter can increment again.
6. **Diagnostic scope:** the demo logs only a safe error code. In production, error codes must be specifically categorized; exception handling/rollback and retries follow the pipeline's separate contract.

In systems using `groupingBy`/`join`, place a span around the stage and record `input_rows`, `output_rows`, `unmatched_rows`, and `group_count` upon completion. Avoid creating logs/spans inside every `map` call or parallel collector invocation under very high throughput.

## 8. Propagating Context Across Async, Streams, and Distributed Workers

### 8.1. Java Executors and CompletableFuture

`MDC` relies on thread-local storage. When calling `CompletableFuture.supplyAsync` or submitting tasks to an `ExecutorService`, log context may not follow automatically. Tracing context also must be explicitly **captured and activated**, unless handled by auto-instrumentation.

Example wrapper preserving both OpenTelemetry context and MDC:

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import org.slf4j.MDC;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.Executor;

final class ContextAwareTasks {
    private ContextAwareTasks() {}

    static Runnable wrap(Runnable task) {
        Objects.requireNonNull(task);

        Context capturedTraceContext = Context.current();
        Map<String, String> capturedMdc = MDC.getCopyOfContextMap();

        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try (Scope scope = capturedTraceContext.makeCurrent()) {
                if (capturedMdc == null) MDC.clear();
                else MDC.setContextMap(capturedMdc);
                task.run();
            } finally {
                if (previous == null) MDC.clear();
                else MDC.setContextMap(previous);
            }
        };
    }

    static void submit(Executor executor, Runnable task) {
        executor.execute(wrap(task)); // Capture on submitting thread.
    }
}
```

If a library or agent already propagates context automatically, avoid wrapping twice unnecessarily. For asynchronous tasks, parent spans should align with the **actual lifetime** of the work; closing a span immediately upon submission while background work continues produces misleading trace trees. Create a child span for worker execution linked via captured context.

**Parallel Streams:** `parallelStream()` executes work across ForkJoinPool worker threads. Do not assume the caller thread's MDC/ThreadLocal is present on every element. Avoid side effects/per-item logging inside `map`/`filter`; pass context explicitly when needed and instrument at stage or partition-task boundaries. If per-task tracing is truly required, establish safe context/thread handling and a telemetry budget.

### 8.2. Message Brokers, Checkpoints, and Replays

When work crosses Kafka or another broker, context does not travel automatically from sender to receiver. **Inject/extract** tracing context via message headers using a standardized propagation format (such as W3C `traceparent` and `tracestate`) and pass only vetted business metadata.

General flow:

```text
producer:
    create / use current tracing Context
    inject trace headers via configured propagator
    add validated run_id, schema_version if needed
    publish message

consumer:
    extract trace headers using configured propagator
    validate business context and trust boundary
    start consume/process span with extracted context
    log stage + run/attempt, record low-cardinality metrics
    write durable result
    confirm checkpoint only as allowed by processing contract
```

Do not manually build or edit `traceparent` strings by concatenation; use propagation libraries to validate format and handle sampled flags. Headers from external sources must be treated as **untrusted data**, with size bounds and explicit accept/reject rules; never use them for authorization decisions.

After a crash/replay, `run_id` for the same logical unit may stay unchanged while `attempt_id` changes. Even if a message is reprocessed under a new trace, logs can still group all attempts by `run_id`. Redelivery by the broker proves neither that the sink committed nor that it did not; telemetry must distinguish **attempted**, **written**, and **confirmed**.

### 8.3. Multi-Source Joins and Time Windows

In a two-source streaming join, an output can combine many input records. Do not store lists of thousands of input trace IDs on one span. Instead:

- Attach consistent `window_start`/`window_end` and stage fields to logs, checkpoints, and data quality events.
- Use bounded span links or sampled causal links when investigation requires them.
- Track `unmatched` counts, late events, watermark lag, and state size as low-cardinality metrics.
- For sinks updating window results, attach `output_version` or `checkpoint_id` for reconciliation rather than mistaking two writes for two final outputs.

Parallel stages may finish out of order. Log timestamps across hosts can also drift; span parent/link relationships and checkpoints/event times are more reliable for inferring order than wall clocks alone.

## 9. Tying Signals to Output Commit Lifecycle and Progress

In checkpointed pipelines, three key states must be clearly visible:

1. **`processed`:** computation finished inside the worker.
2. **`persisted`:** the sink confirmed durable persistence per contract.
3. **`confirmed`:** progress is checkpointed so the source can advance to subsequent data.

If a worker dies after sink commit but before checkpointing, events can be replayed. Logs in the first attempt may read `persisted`, and logs in the second attempt `replayed`; neither implies double-counting if the sink is idempotent.

A helpful log/checkpoint sequence:

```text
run=R1 attempt=A1 stage=write event=sink_commit_ok rows=1500
run=R1 attempt=A1 stage=checkpoint event=checkpoint_failed code=TIMEOUT
run=R1 attempt=A2 stage=read event=replay_detected count=1500
run=R1 attempt=A2 stage=write event=deduplicated rows=1500
run=R1 attempt=A2 stage=checkpoint event=checkpoint_confirmed id=C42
```

Corresponding metrics can track `checkpoint_failures_total`, `replays_total`, `deduplicated_rows_total`, and `checkpoint_age_seconds` with bounded pipeline/stage/partition labels. Traces show slow sink commits or checkpoint durations.

**Never use logs or traces as the sole source of truth for retry or exactly-once decisions.** Commit/replay decisions must rely on durable state at sources, sinks, checkpoints, and deduplication mechanisms. Telemetry explains and alerts; it does not replace data-processing protocols.

## 10. Security and Cost Control of Observability Context

Processing context should connect events without accidentally turning into a shadow copy of sensitive data.

| Risk | Mitigation |
|---|---|
| `customerId`, email, or order payload enters spans/logs | Allow only vetted schema fields; never serialize whole objects |
| SQL, parse errors, or stack traces leak sensitive values | Use error codes and sanitized messages; enforce access controls |
| `run_id`/`trace_id` become metric labels | Use low-cardinality labels, plus exemplars where supported |
| Emitting spans/logs per `Stream` element | Emit at stage, micro-batch, or window level; enforce sampling |
| Stale MDC leaking across thread-pool tasks | Capture/restore properly, clear in `finally` |
| Spoofed or oversized trace headers | Validate source, format, and length; never treat trace IDs as auth |
| Logging/exporters block processing threads | Bounded buffers, async export, timeouts, and dropped-telemetry monitoring |
| Retaining logs/traces forever | Per-signal TTLs, access control, and verified deletion lifecycles |

Operationally, **telemetry itself is a system requiring observability**. Track dropped logs/traces, exporter queues, export latency, sampling rates, memory consumption, metric series counts, and storage costs. When an exporter fails, you need to know observability data is incomplete so pipeline health is not misjudged.

## 11. Investigating Incidents with a Consistent Chain of Questions

Suppose a dashboard reports a sudden latency spike in the `orders_daily` pipeline.

| Investigation step | Tool/signal | Question to answer |
|---|---|---|
| 1. Scope the issue | `stage_duration`, lag, error metrics | Which stage is slow, since when, and how many partitions are affected? |
| 2. Isolate the execution | Logs filtered by `pipeline`, `stage`, time window | Which run, attempt, error code, and version are involved? |
| 3. Follow the execution path | Corresponding trace/spans | Is time spent in join, sink I/O, checkpointing, or queue wait? |
| 4. Separate data vs. ops errors | Error/row counters, standardized logs | Are record rejections spiking, or are resources/sinks slow? |
| 5. Verify consequences | Sink state, checkpoints, reconciliation tables | Was output lost/duplicated or is backlog still unprocessed? |
| 6. Assess recovery | Post-fix metrics and new attempt logs | Have lag, throughput, errors, and outputs returned to acceptable levels? |

An illustrative query example in a Prometheus-style metrics system:

```promql
sum by (stage) (
  rate(processing_stage_failures_total{pipeline="orders_daily"}[5m])
)
```

Metric names must match your actual system; this query illustrates locating the failing stage **without including run IDs**. You can then filter logs by `pipeline=orders_daily`, `stage=write`, and the failure window, and use `trace_id` (if collected) to open the specific execution path.

For windowed aggregations, add watermark lag, late event count, and open window count. For distributed joins, also examine emitted join pair count, per-partition skew, shuffle bytes, and dimension lookup latency. Looking only at cluster-wide CPU can hide a single hot partition.

## 12. Testing Correlation of Logs, Metrics, and Traces

You cannot claim a system "has observability" simply because code calls a logger or tracing API. Verify that telemetry is actually emitted, carries proper context, stays within resource budgets, and helps diagnose incidents.

### Recommended Test Scenarios

| Scenario | What to verify |
|---|---|
| Successful batch | Each stage emits summary logs; metrics increment per definition; trace has matching spans if sampled |
| Validation rejects 5/100 rows | Logs record `valid=95`, `rejected=5`; metric records error code; no rejected payload logged |
| Slow sink | Histogram/trace captures delay; queue/lag detectable; run still queryable in logs |
| Exception in `join` stage | Log contains error code and context; error span has safe status; error metric increments |
| Retry after crash | Same `run_id`, new `attempt_id`; context preserved; sink output reconciled |
| `CompletableFuture`/Executor | Worker logs retain run/stage; trace parent/link valid, no MDC leaks to next task |
| Streaming windows & late events | Window bounds, checkpoints, and watermarks align with final results |
| Unsampled trace | Core metrics/logs still exist per policy; never infer stage didn't run |
| Broken exporter / full queue | Dropped-telemetry alert fires; pipeline handles export errors per explicit policy |
| Concurrent multi-tenant execution | No context mixing, no sensitive data in labels/logs |

### A Repeatable End-to-End Test

1. Create a fixed batch of 100 orders: 5 failing validation, 95 valid, and 2 failing catalog lookup.
2. Assign known `run_id` and `attempt_id`, run `read → validate → join → aggregate → write` with tracing forced on for this run.
3. Verify logs contain stage-level events and correlation IDs, with zero personal data from records.
4. Verify metrics match definitions: validate saw 100, accepted 95, join unmatched 2; labels contain no `run_id` or `event_id`.
5. Query the trace by `trace_id` from logs, confirming spans for each step and injected slowdowns; do not require perfectly synchronized clocks across hosts.
6. Inject a failure after sink write but before checkpoint, restart with the same `run_id` and a new attempt. Verify logs show replay while sink results are not duplicated thanks to pipeline safeguards.
7. Simulate an unresponsive trace exporter and verify core metrics/logs and exporter alerts reflect behavior per policy.

If tests run against a sampled tracing system, **configure deterministic sampling in the test environment** or assert trace presence only on cases marked sampled. When collectors/exporters flush asynchronously, wait via timeout-bounded polling with explicit conditions rather than arbitrary sleeps.

Beyond correctness, measure instrumentation overhead: p95/p99 latency, allocations, throughput, events/second, metric cardinality, and exported bytes. Effective observability needs a **resource budget** so it never adds backpressure under peak load.

## 13. Applied Exercise

Design monitoring for a streaming pipeline that consumes transaction events, normalizes, filters, joins with a product catalog, aggregates revenue over 5-minute windows, and writes to a sink. The system has two partitions, workers use `CompletableFuture` to call a dimension service, and sink timeouts trigger retries.

1. Define the fields of `ProcessingContext`, persistence across restarts, rules for issuing a new `attempt_id`, and relationship to `trace_id`.
2. Design three log events (`stage_completed`, `stage_failed`, `checkpoint_confirmed`) with safe fields and zero sensitive record payloads.
3. Select at least five metrics with units, finite label sets, and explicit definitions of whether each counter tracks attempts or durable outcomes.
4. Sketch spans from consumer through validate/join/aggregate/write; indicate where async context capture is required and where span links belong for the two-source join.
5. Simulate a successful sink write followed by a checkpoint failure and subsequent replay. Describe how to find every attempt in logs, inspect retries via metrics, and open each attempt's trace.
6. Specify how to verify no personal data appears in logs/traces, no run IDs appear in metric labels, and no MDC leaks across worker threads.

**Completion criteria:** an operator can start from an anomalous metric, locate the exact stage/run logs, open relevant traces when available, and cross-check sink/checkpoint state to determine root cause and impact; context propagates safely across batch, async, and streaming; and observability overhead stays within its design budget.
