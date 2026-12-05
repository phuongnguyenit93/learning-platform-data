# Limiting Impact When Telemetry Systems Are Slow or Failing

## 1. Why Telemetry Must Never Disrupt Business Operations

A Spring AI application typically emits multiple kinds of telemetry per request: ChatModel metrics, embedding and vector store spans, retrieval traces, evaluator info, provider call durations, token usage, and errors. These signals help the operations team understand the system, but they are not the business outcome the user is waiting for.

Picture a RAG request:

1. The API receives a question.
2. EmbeddingModel generates a query vector.
3. VectorStore retrieves documents.
4. ChatModel generates an answer.
5. RelevancyEvaluator or FactCheckingEvaluator evaluates the result.
6. The application returns the answer to the user.
7. Telemetry is sent to the collector and backend.

If the collector is slow, the exporter times out, or the network drops, the application can hit a dangerous failure mode: request-handling threads block trying to send spans, the telemetry queue grows unbounded, heap exhausts, latency climbs, and business requests eventually fail. A failing monitoring system then causes a bigger outage than the one it was meant to observe.

The lesson **“Limiting Impact When Telemetry Systems Are Slow or Failing”** belongs to the **Operations** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module teaches how to evaluate Spring AI quality using datasets, relevance, fact checking, and RAG/tool-calling testing; while measuring metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

**Design principle:** the telemetry shipping path must have bounded time, bounded memory, a retry policy, and overload behavior. For routine operational telemetry, business requests should never wait for an observability backend to recover.

## 2. Distinguishing the Business Path and the Telemetry Path

The business path executes the work the user requested. The telemetry path collects and ships signals that help operate the system.

| Path | Examples | Goal | On Failure |
| --- | --- | --- | --- |
| **Business path** | ChatModel, Retriever, VectorStore, API response | Complete user task | Apply business-appropriate timeout/retry/fallback |
| **Instrumentation** | Micrometer Observation, counters, timers, span creation | Record events locally | Keep operations lightweight, avoid serializing large payloads |
| **Export path** | OTLP exporter, Prometheus registry, Zipkin reporter | Ship telemetry externally | Bounded queue, timeout, drop policy |
| **Collector/backend** | OTel Collector, Prometheus, Tempo, Jaeger | Receive, process, and store data | Bounded buffers, budgeted retries |
| **Evaluation path** | Judge ChatModel, evaluator, scoring pipeline | Assess content quality | Separate policy; do not confuse with telemetry export |

An observation may be created inline on the request path, while export typically runs through a registry/reporter or batch processor. Not all libraries and handlers share the same synchronous/asynchronous behavior; inspect the actual implementation. However, application architecture should ensure you do not make direct HTTP calls to a telemetry backend on the critical request path.

```mermaid
flowchart TD
    R["Business request"] --> I["Spring AI model / RAG"]
    I --> O["Instrumentation"]
    I --> A["Business response"]
    O --> Q["Bounded telemetry queue"]
    Q --> B["Batch exporter"]
    B --> C["Collector / backend"]
    C -. "slow / unavailable" .-> B
    B -. "queue full / timeout" .-> D["Drop / sample / count"]
    D --> A
    A --> U["Return to user"]
```

The diagram illustrates the isolation principle. In a concrete implementation, the queue may live inside the OpenTelemetry `BatchSpanProcessor`, a Micrometer registry/exporter, or the collector; the application does not necessarily need to write a second custom queue.

## 3. Common Telemetry Failures

| Failure | Symptom | Impact If Unbounded |
| --- | --- | --- |
| Slow collector | Export duration rises, batches fail to flush | Queue grows, memory grows |
| Backend down | Connection refused, timeouts, HTTP 5xx | Aggressive retry storms |
| DNS/TLS failure | Cannot resolve endpoint or handshake fails | Repeated export failures across requests |
| Expired credentials | HTTP 401/403 | Exporter retries continuously |
| Queue full | Dropped spans/metrics increase | Loss of observability data |
| Batch too large | Memory spikes, payload exceeds limit | Export fails or GC pressure increases |
| Cardinality explosion | Number of time series grows rapidly | Backend exhausts RAM/CPU |
| Shutdown too short | Process exits before flushing | Final batch is lost |
| Sampling too high | Sudden spike in span volume | Collector/backend overloaded |
| Excessive debug logging | I/O and storage grow | Affects latency and cost |

Not every error should be retried. A 401 caused by bad credentials will not heal itself after a few attempts; a 429 may require honoring `Retry-After`; a timeout does not prove the backend failed to receive the data. Unbounded retries can amplify an outage.

## 4. Failure Policy: Telemetry and Business Needs Require Different Decisions

For routine operational telemetry, **fail-open** is appropriate: if export fails, continue serving requests and record drop counts if possible. For business actions that legally or operationally require an audit record, do not blindly apply the same policy.

| Data | Examples | Appropriate Policy |
| --- | --- | --- |
| Operational metrics | Latency, throughput, error counters | Prioritize keeping business traffic running; measure any data loss |
| Distributed traces | RAG request spans | Accept bounded sampling/dropping; never block requests |
| Debug logs | Diagnostic logs | Can reduce log level when backend is slow |
| Evaluation result | Judge model verdict | Decide by use case; never treat judge failure as PASS |
| Audit/compliance record | Approval history, mandatory transactions | Use separate durable storage and appropriate fail-closed rules |
| Billing usage ledger | Cost reconciliation data | Persist durably/idempotently; do not rely solely on traces |

**Telemetry is not an audit ledger.** Spans may be sampled, aged out by retention, or dropped when queues fill. If the business requires proof that an event occurred, persist that event in durable storage with idempotency and dedicated retention; you may attach a trace ID, but never substitute a trace for proof.

Similarly, an evaluator is a model call with its own cost and failure modes. If evaluation is purely for monitoring, it can be skipped when the evaluator is unavailable per policy. If evaluation acts as a release gate in CI, an evaluator failure should mark the pipeline indeterminate/failed per rule rather than turning into a pass.

## 5. Defense Layers in Order

A resilient system does not rely on a single timeout. Place limits at every layer:

1. **Request path:** never wait on network export; avoid processing large telemetry payloads.
2. **Queue:** bounded capacity; do not allow producers to enqueue without limit.
3. **Batch:** bound span/metric count and payload size per send.
4. **Exporter:** explicit connect/read/export timeouts.
5. **Retry:** bounded attempts, backoff, and jitter; never retry permanent errors.
6. **Circuit breaker or cooldown:** avoid hammering a failing endpoint continuously.
7. **Collector:** memory limiter, batch processor, queue, and exporter retries.
8. **Backend:** quotas, retention, cardinality controls, and alerts.
9. **Shutdown:** bound flush time so the process does not hang indefinitely.

Each layer needs its own health metrics. If you only measure model latency without measuring queue/export health, operations will struggle to notice telemetry loss.

## 6. Bounded Queues and Backpressure

A telemetry queue absorbs speed mismatches between producers and exporters. An unbounded queue does not solve a slow backend; it merely delays the crash until the heap fills.

A queue should define:

- maximum capacity;
- maximum batch size;
- maximum wait time when polling a batch;
- overflow policy;
- maximum retry count;
- queue depth and dropped event metrics.

For non-critical telemetry, producers should use a non-blocking operation like `offer` or equivalent; when full, apply the configured drop/sample policy. Avoid blocking `put` without timeout on request threads because it turns telemetry trouble into backpressure on business logic.

### Estimating Queue Size

An initial estimate:

```text
queue_capacity =
    peak_events_per_second
    × tolerated_export_outage_seconds
    × safety_factor
```

Example:

```text
Peak telemetry events       = 250 events/second
Tolerated exporter outage   = 20 seconds
Safety factor               = 1.2

Estimated capacity          = 250 × 20 × 1.2
                            = 6,000 events
```

This is only a starting point. Measure average event size, heap object overhead, spans per trace, burst rates, and the heap budget available for telemetry. If each serialized event is ~2 KB, 6,000 events already equal ~12 MB of raw payload; object overhead and buffers can push real RAM usage much higher.

Size capacity according to memory budget, not just desired outage tolerance. A queue cannot hold all telemetry across an arbitrarily long outage.

## 7. Drop Policy: What to Drop When the Queue Is Full?

Not every span is equally valuable. Under overload, an intentional policy is needed:

| Policy | Behavior | Pros/Cons |
| --- | --- | --- |
| Drop newest | Discard incoming events when queue is full | Simple; may lose traces of currently failing requests |
| Drop oldest | Evict oldest events to accept new ones | Keeps current visibility; may leave older traces incomplete |
| Sample before enqueue | Reduce events before entering the queue | Sheds load early; requires targeted sampling |
| Priority queue | Prioritize certain event types | Complex, requires per-class bounds |
| Block producer | Wait for space in queue | Can slow down or hang business requests |
| Spill to disk | Buffer events to disk | Increases durability but adds I/O, quota, and data-security concerns |

For distributed traces, dropping individual spans independently fragments trace structure. It is better to decide sampling at the trace level or use tail sampling in the collector rather than arbitrarily prioritizing individual spans. Once an SDK/exporter queue is full, the drop policy is usually dictated by the implementation; check its documentation rather than assuming a universal property can change it.

For metrics, avoid creating a queue event per counter increment when the registry already aggregates per meter. Metrics have a different storage model than traces; prioritize controlling cardinality and exporting periodically.

## 8. Batching and Timeouts: Bounding Backend Wait Times

Batching reduces network overhead, but oversized batches can exceed payload limits, spike memory, or lengthen flushes.

Parameters to review:

- maximum queue size;
- maximum export batch size;
- schedule delay/flush interval;
- export timeout;
- transport connect timeout and read timeout;
- retry delay and retry limit;
- collector/backend payload byte limit.

When using OpenTelemetry `BatchSpanProcessor`, the SDK exposes queue size, batch size, schedule delay, and export timeout settings. Some SDK versions support standard environment variables such as:

```properties
OTEL_BSP_MAX_QUEUE_SIZE=2048
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=10000
```

These values are examples only. Exact names and support must be verified against the OpenTelemetry SDK/auto-configuration version in your application. Do not assume Spring Boot properties and OTel SDK environment variables share the same precedence or are always read across every tracer setup.

For Micrometer metrics exporters, step and timeout settings depend on the registry. For instance, OTLP metrics export can configure a push interval; connect/read timeout properties must be checked against your exact Spring Boot and registry version. **Do not copy a timeout property from another exporter and assume it takes effect.**

## 9. Bounded Retries, Backoff, and Jitter

Retries help recover from transient failures, while infinite retries add load at the exact moment the backend is weakest.

A typical policy:

1. Retry only likely transient errors such as timeouts, connection resets, 429, or 5xx per exporter rules.
2. Never retry permanent configuration errors indefinitely, such as 401/403 or invalid endpoints.
3. Cap the number of retries and total retry time.
4. Use exponential backoff.
5. Add jitter so multiple instances do not retry in lockstep.
6. Honor `Retry-After` if the backend returns an appropriate header.
7. Once the retry budget is exhausted, drop or route to separate durable storage if business rules permit.

Example wait schedule:

```text
attempt 1: 200 ms + jitter
attempt 2: 400 ms + jitter
attempt 3: 800 ms + jitter
then: stop retrying / drop according to policy
```

Do not stack retries at every layer simultaneously. If the SDK retries 3 times, the collector retries 5 times, and a proxy retries again, a single event multiplies sends and worsens the outage. Know whether retry budgets apply at the exporter, collector, or transport layer.

Telemetry exporters should generally favor **bounded retries** and non-blocking producers. Never reuse model-generation retry policies for telemetry exporters; the semantics and consequences are different.

## 10. Circuit Breaker and Cooldown

If an exporter fails repeatedly, a circuit breaker can halt subsequent calls for a period:

- **Closed:** send normally.
- **Open:** pause sending after failures cross a threshold.
- **Half-open:** allow a limited number of probes to check whether the backend has recovered.

For SDK exporters with built-in queues and retries, do not wrap an arbitrary extra circuit breaker around them because it can conflict with flushing or drop whole batches. Circuit breakers are more useful in custom services that send telemetry directly or call a separate usage/billing endpoint.

Cooldowns should be time-bounded and include recovery checks. When the backend recovers, the exporter resumes sending new batches; do not dump an unbounded backlog onto a freshly recovered backend.

## 11. OpenTelemetry Collector: Protecting Collector and Backend

The Collector also needs memory and queue limits. An illustrative Collector configuration using a memory limiter, batch processor, and exporter queue:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
    spike_limit_mib: 128

  batch:
    send_batch_size: 512
    timeout: 5s

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      queue_size: 2048
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 10s
      max_elapsed_time: 60s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

This is a structural example illustrating defense layers; schema and component/field names must match your installed Collector and exporter version. Do not paste configuration verbatim without running Collector validation.

The memory limiter helps the collector refuse/throttle incoming data as it approaches its memory ceiling. The batch processor aggregates data. The exporter queue and retries absorb brief outages, though the queue remains bounded. When the queue fills or retries expire, data may be dropped; alert on exporter send failures and queue utilization.

Never set the Collector memory limit higher than the container/VM RAM allocation. Leave headroom for receivers, processors, exporters, and the Go runtime.

## 12. Sampling to Shed Load When Traffic Spikes

Sampling reduces volume, but distinguish clearly among:

- **Trace sampling:** chooses which traces are exported.
- **Evaluation sampling:** chooses which answers are sent to the judge model.
- **Log sampling:** reduces repetitive or debug logs.
- **Metric cardinality control:** limits time series count; this is not trace sampling.

Spring Boot exposes a trace sampling probability property, for example:

```properties
management.tracing.sampling.probability=0.10
```

`0.10` is an illustrative 10% example, not a universal recommendation. Sampling needs an appropriate parent-based strategy so child spans do not detach from parent traces. If you want to keep error/slow traces conditionally, use tail sampling in the collector, ensuring enough data reaches the collector and adequate queue/memory budget is provisioned.

Evaluation sampling is application-defined. In production, you can sample routine traffic at a low rate while keeping 100% of golden test suites and selected high-risk flows per policy. Do not slash evaluator sampling in CI merely to speed up pipelines if the goal is a full regression gate.

## 13. Keep the Request Path Light: Do Not Export Synchronously in Controllers

An anti-pattern is:

```java
// Anti-pattern: request thread calls the telemetry backend directly.
public Answer handle(Question question) {
    Answer answer = ragService.answer(question);
    telemetryHttpClient.post("/spans", buildSpanPayload());
    return answer;
}
```

If the telemetry endpoint has a 5-second timeout, the user may wait an extra 5 seconds even though the answer is ready. If the backend errors out, the business request fails too.

A better design lets Micrometer/OTel instrumentation record locally while exporters/batch processors handle shipping separately. If the application needs to emit a custom event, push it to a bounded queue and return immediately whether enqueued or dropped per policy.

**Do not turn request threads into exporter workers.** Do not call `forceFlush` per request; synchronous flushes create latency spikes and defeat batching.

## 14. Java: Bounded Queue for Custom Telemetry

The following example illustrates a small buffer for **application-defined telemetry events**. It does not replace the queue/batch processor of OpenTelemetry or Micrometer.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.atomic.LongAdder;

public final class BoundedTelemetryBuffer<T> {

    private final BlockingQueue<T> queue;
    private final LongAdder dropped = new LongAdder();

    public BoundedTelemetryBuffer(int capacity) {
        if (capacity < 1) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        this.queue = new ArrayBlockingQueue<>(capacity);
    }

    // Do not block producer when queue is full.
    public boolean offer(T event) {
        if (event == null) {
            throw new IllegalArgumentException("event must not be null");
        }

        boolean accepted = queue.offer(event);
        if (!accepted) {
            dropped.increment();
        }
        return accepted;
    }

    // Only the dedicated worker drains batches.
    public int drainTo(
            java.util.Collection<? super T> batch,
            int maxElements) {
        return queue.drainTo(batch, maxElements);
    }

    public int size() {
        return queue.size();
    }

    public int capacity() {
        return queue.size() + queue.remainingCapacity();
    }

    public long droppedCount() {
        return dropped.sum();
    }
}
```

On the request path, call `offer` and do not wait on the network. A background worker batches events, exports with timeouts, performs bounded retries, and classifies errors. If `offer` returns `false`, the system dropped the event; increment a drop metric via an existing meter or independently scraped counter.

This sample buffer does not implement shutdown handling, retries, fairness, or persistence. It serves to demonstrate the bounded-queue principle rather than a production-complete exporter. Never put prompts, transcripts, audio bytes, or Base64 images into this queue without a data policy and payload limits.

A small unit test confirming a full queue does not block the producer:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class BoundedTelemetryBufferTest {

    @Test
    void dropsWhenCapacityIsReached() {
        BoundedTelemetryBuffer<String> buffer =
                new BoundedTelemetryBuffer<>(1);

        assertTrue(buffer.offer("first"));
        assertFalse(buffer.offer("second"));
        assertEquals(1, buffer.size());
        assertEquals(1, buffer.droppedCount());
    }
}
```

The test verifies the sample buffer's behavior, not SDK exporters or backend ingestion.

## 15. Protecting Evaluators and the Judge Model from Telemetry Failures

An evaluator triggers two distinct activities:

1. Recording observations/metrics for the evaluation run.
2. Calling the judge ChatModel to score the content.

If the telemetry exporter fails, neither the evaluator nor generation should fail as a result. If the judge provider fails, that is an evaluation-path failure, not an exporter failure.

An appropriate policy:

| Scenario | Behavior |
| --- | --- |
| Evaluator completes, exporter fails | Keep the verdict if produced; record telemetry drop |
| Sampled for evaluation but judge times out | Record `EVALUATION_ERROR`/`UNKNOWN`; never fake `PASS` |
| Evaluator queue full | Drop or defer per policy; increment skipped counter |
| Production judge budget exceeded | Controlled reduction/disabling of evaluation sampling |
| CI golden evaluation fails | Mark pipeline failed/unknown per release gate |
| Trace not sampled | Still record evaluation outcome metrics if registry is active |

Do not share one circuit breaker across both generation ChatModel and judge model if they have different quotas, providers, or SLOs. Keep evaluator concurrency/queues separate so judge traffic cannot starve primary request resources.

## 16. Avoid Oversized Telemetry or Sensitive Data

When exporters slow down, large payloads rapidly bloat queues and memory. Fields to restrict:

- full prompts and completions;
- retrieved documents or entire RAG contexts;
- tool arguments/results;
- transcripts, audio payloads, Base64 images;
- exception messages that may contain request bodies/URLs;
- high-cardinality IDs and labels.

Instead of storing full content, emit compact, safe metadata such as operation, provider, model profile, outcome, duration, token counts when available, and trace correlation IDs. When content is required for debugging, use controlled sampling, redaction, access controls, and separate retention.

**Do not enable prompt logging to troubleshoot exporter failures.** Logging extra content enlarges payloads and increases leak risk; it does not fix queue congestion or timeouts.

## 17. Metrics for Monitoring the Telemetry Pipeline Itself

A system must monitor its own telemetry export path. Suggested metrics:

| Metric | Unit | Alert When |
| --- | --- | --- |
| `telemetry.queue.size` | Events | Near capacity for sustained periods |
| `telemetry.queue.capacity` | Events | Used to compute utilization |
| `telemetry.queue.dropped` | Events | Rising continuously or crossing threshold |
| `telemetry.export.duration` | Seconds | p95 exceeds budget |
| `telemetry.export.failures` | Events | Sudden spike |
| `telemetry.export.retries` | Events | Retry budget being consumed |
| `telemetry.export.batch.size` | Events | Batches unusually small or large |
| `telemetry.collector.memory` | Bytes | Approaching memory limit |
| `telemetry.collector.queue.utilization` | Ratio | Exporter queue near full |
| `telemetry.trace.sampled` | Traces | Compared against request volume |
| `telemetry.evaluation.skipped` | Evaluations | Increasing due to queue/budget |

These metric names are application/collector-defined examples; not all are provided automatically by Spring AI. OpenTelemetry SDK and Collector expose their own self-telemetry metrics; exact names depend on version and configuration.

### Illustrative PromQL

Queue utilization:

```promql
telemetry_queue_size
/
telemetry_queue_capacity
```

5-minute export failure ratio:

```promql
sum(rate(telemetry_export_failures_total[5m]))
/
clamp_min(sum(rate(telemetry_export_attempts_total[5m])), 1)
```

Drop rate:

```promql
sum by (service, environment) (
  rate(telemetry_queue_dropped_total[5m])
)
```

Substitute the actual metric names from your exporter/SDK. If telemetry health metrics are shipped only through the same failing pipeline, alerts can vanish too. Maintain an independent health channel such as local process metrics, collector self-telemetry, or out-of-band alerting.

## 18. Alerts and SLOs for the Telemetry Pipeline

Do not page on a single failed export. Set SLOs based on impact:

- successful telemetry export ratio over a time window;
- queue utilization below threshold;
- dropped spans/metrics within budget;
- export p95 below timeout budget;
- collector memory below limit;
- evaluator queue backlog and skipped rate;
- business requests impacted by telemetry must be 0 by design.

Illustrative operational thresholds:

| Indicator | Warning | Critical |
| --- | ---: | ---: |
| Queue utilization | > 70% for 5 minutes | > 90% for 2 minutes |
| Export failure ratio | > 1% over 10 minutes | > 5% over 5 minutes |
| Drop rate | > 0.1% | > 1% |
| Collector memory | > 75% limit | > 90% limit |
| Export duration p95 | > 50% timeout budget | Near timeout budget |
| Business request latency delta | Slight rise worth investigating | Exceeds business SLO |

These are starting design examples, not universal thresholds. Tune thresholds to your baseline, throughput, memory budget, and retention needs. Low-volume systems may use absolute thresholds; high-volume systems should watch both ratios and absolute counts.

## 19. Shutdown and Restart: Bounded Flushing

When an application shuts down, exporters may try to flush queued data. Without a deadline, shutdown can stall or the process may be forcefully terminated before finishing.

Decide on:

- maximum time allowed for graceful shutdown;
- single vs. repeated flush attempts;
- what happens to remaining queue items when the deadline expires;
- termination signals and readiness state;
- behavior during rolling deployments;
- whether losing trailing telemetry is acceptable or a separate durable buffer is needed.

Do not call `forceFlush` synchronously on every request. Flush only during lifecycle/shutdown via SDK mechanisms within the configured deadline. To guarantee audit events, write to a durable outbox first; never depend on a final trace flush.

## 20. Failure Drill: Testing Behavior When the Telemetry Backend Disconnects

Run this in test/staging with synthetic data:

1. Send a steady stream of RAG requests and record baseline latency/error rate.
2. Pause the collector or block network access to the exporter.
3. Keep sending requests and observe business latency.
4. Monitor queue size, memory, retries, and dropped telemetry.
5. Confirm requests do not block waiting on synchronous exports.
6. Keep the outage long enough for the queue to reach its configured limit.
7. Confirm the drop/backpressure policy behaves as designed.
8. Restore the collector and observe exporter recovery without a retry storm.
9. Verify the queue drains at a bounded rate without overloading the backend.
10. Restart an instance while the queue holds data and confirm the shutdown deadline.
11. Reconcile business request count against sampled/exported traces; explain any gap.
12. Repeat with the judge model unavailable to verify the evaluator path is isolated separately.

### Pass Criteria

- Business request latency/error rate does not rise materially solely because the telemetry backend failed.
- Queue stays within capacity and heap does not grow unbounded.
- Retries are bounded with backoff/jitter.
- Drops are counted and alerted via an operational channel.
- Upon backend recovery, no retry storm occurs.
- Evaluator failures are never misrecorded as `PASS` verdicts.
- Mandatory audit/billing records continue persisting in separate durable storage.

Never run a failure drill in production without an approved plan, blast-radius scope, and controls. Start drills in staging.

## 21. Playbook for Slow or Failing Telemetry

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| API latency rises with exporter timeouts | Export blocking request thread | Check for synchronous export and flush calls |
| Heap climbs steadily while backend is down | Unbounded queue or oversized batch payloads | Bound queue/batch, enforce drop policy |
| Exporter retries continuously | Unbounded retries or auth error | Cap retries, fix credentials |
| Queue fills after traffic burst | Producer outpaces exporter | Tune sampling, batching, capacity budget |
| Collector OOM | Missing memory limiter or oversized queue | Lower queue/batch sizes, set memory limit |
| Backend recovers but CPU spikes | Backlog drains too aggressively | Throttle export throughput |
| Traces missing child spans | Per-span dropping or broken context propagation | Check trace-level sampling and propagation |
| Metrics vanish after changing sampler | Confusing trace sampling with meter filters | Inspect registry/filters separately |
| Judge model slow | Judge traffic competing for quota/resources | Isolate concurrency, queue, and budget |
| No drop alerts visible | Health metrics share failing pipeline | Use an independent self-telemetry channel |
| Shutdown hangs | Flush has no deadline | Configure graceful shutdown/flush timeout |
| Cost rises after outage | Retries or duplicate exports/events | Check attempts, idempotency, and billing |

Procedure:

1. Determine whether the business path is impacted.
2. Identify the failing layer: instrumentation, SDK queue, exporter, network, collector, or backend.
3. Inspect queue utilization, export duration, retries, and drops.
4. If needed, lower sampling or disable non-essential telemetry via a controlled feature flag.
5. Do not disable the only alert metric tracking the incident.
6. Restore endpoint/credentials and confirm exporter recovery.
7. Monitor backlog draining.
8. Reconcile trace loss against mandatory business/audit records.
9. Document root cause and update capacity/failure drills.

## 22. Hands-On Exercises

1. **Path separation:** diagram a RAG request and point out the business path, instrumentation, and export path.
2. **Queue sizing:** a system emits 400 spans/second, needs to tolerate a 15-second outage, with a safety factor of 1.25. Compute initial capacity and list memory factors to measure.
3. **Drop policy:** why should a full queue never block a controller thread? Compare drop newest vs. drop oldest.
4. **Retry:** design a retry policy for timeouts, 429, 401, and 5xx errors. Which errors should not be retried?
5. **OTel batching:** explain the roles of max queue size, max export batch size, schedule delay, and export timeout.
6. **Collector:** describe how memory limiter, batch processor, and exporter sending queue contain failures.
7. **Sampling:** trace sampling drops from 100% to 10%; why can metric counters still remain complete?
8. **Evaluator:** the judge provider times out in production. Design the evaluation state and how to prevent generation requests from failing.
9. **Audit:** why can traces not replace an audit ledger or billing ledger?
10. **Java:** write a test verifying `BoundedTelemetryBuffer` returns `false` and increments the dropped count when full.
11. **PromQL:** write an alert for queue utilization exceeding 90% continuously for two minutes and when drop rate rises.
12. **Failure drill:** design a scenario blocking the OTLP collector in staging along with pass criteria.
13. **Shutdown:** explain why `forceFlush` must not be called per request and why graceful shutdown needs a deadline.
14. **Cardinality:** select which fields to keep in metrics, traces, and logs when the exporter is under memory pressure.
15. **Recovery:** the collector recovers after a 60-second outage. How do you drain the backlog without causing secondary overload?

## References

- [Spring AI 2.1.0 – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): model observations, metrics/traces, and instrumentation scope.
- [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Observation API, MeterRegistry, tracing, and context propagation.
- [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): registries, exporters, and histograms.
- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): sampling, exporters, and span lifecycle.
- [OpenTelemetry – Batch Span Processor](https://opentelemetry.io/docs/specs/otel/trace/sdk/#batching-processor): queue, batch, schedule delay, and export timeout.
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/): memory limiter, sending queue, retries, and handling backend unavailability.
- [OpenTelemetry Collector – Scaling](https://opentelemetry.io/docs/collector/scaling/): collector sizing, load, and resource limits.

> **Implementation Note:** Custom metric names, sample queues, alert thresholds, and Collector configurations in this lesson are design examples. Properties and exporter capabilities depend on your Spring Boot, Micrometer, OpenTelemetry SDK/Collector, and registry versions. Verify against your exact versions and validate with failure drills. This article is an operations guide and does not report benchmark or collector-outage test results on a live system.
