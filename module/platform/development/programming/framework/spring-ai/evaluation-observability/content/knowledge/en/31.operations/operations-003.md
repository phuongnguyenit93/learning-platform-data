# Queues, Batching, and Drop Policies Under Overload

## 1. Why Telemetry Needs Queues and Batching

A Spring AI application can emit hundreds or thousands of observations per second. A single RAG request can generate spans for HTTP, embedding, vector search, ChatModel, tool calls, and evaluators. Sending every span as a separate network request drives up connection and serialization overhead. If the exporter ships slower than telemetry is produced, data accumulates in memory.

Two mechanisms address two related problems:

- **Queues** absorb temporary mismatches between telemetry production speed and export speed.
- **Batching** groups multiple telemetry items into a single send to reduce overhead and improve transmission efficiency.

Neither mechanism gives the backend infinite capacity. When producer rate exceeds consumer rate over a sustained period, the queue will eventually fill. The system must decide what data to keep, what to drop, where to throttle, and how to protect business requests.

The lesson **“Queues, Batching, and Drop Policies Under Overload”** belongs to the **Operations** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module teaches evaluating Spring AI quality using datasets, relevance, fact checking, and RAG/tool-calling tests; while measuring metrics, traces, cost, and latency to pinpoint regressions across prompt, model, and pipeline versions.

After this lesson, you will be able to design bounded queues, calculate capacity by event count and bytes, choose batch sizes/flush intervals, understand backpressure, define drop policies by telemetry type, configure the OpenTelemetry SDK/Collector, and test system behavior when load exceeds export capacity.

## 2. Data Flow: Producer, Queue, Batch Processor, and Exporter

In a telemetry pipeline, each component has a distinct role:

| Component | Role | Examples |
| --- | --- | --- |
| Producer | Generates observation data | Spring AI observation, Micrometer meter, custom event |
| Queue | Holds data awaiting processing | BatchSpanProcessor queue, Collector sending queue |
| Batch processor | Groups items into batches | Collect 256 spans or flush after a delay |
| Exporter | Ships batches to the backend | OTLP exporter, Zipkin reporter |
| Receiver/backend | Receives and stores telemetry | OTel Collector, Tempo, Jaeger, Prometheus |

A trace pipeline typically looks like this:

```mermaid
flowchart LR
    A["Spring AI observations"] --> B["Span processor"]
    B --> C["Bounded queue"]
    C --> D["Batch builder"]
    D --> E["OTLP exporter"]
    E --> F["Collector"]
    F --> G["Trace backend"]
    C -. "full" .-> H["Drop policy"]
```

In the OpenTelemetry Java SDK, `BatchSpanProcessor` manages the queue and batching for spans. In the OpenTelemetry Collector, an exporter can have its own sending queue and retry policy. These two queues live at different tiers: the application-side queue does not replace the Collector queue, and the Collector queue cannot recover spans already dropped by the SDK before sending.

Metrics have a different lifecycle from traces. Micrometer generally aggregates counters, timers, and histograms in the registry; the registry/exporter reads or pushes snapshots periodically. Do not assume metrics always pass through the same per-event queue as spans.

## 3. Queues Solve Bursts, Not Sustained Overload

Suppose the producer emits 1,000 spans/second and the exporter handles 1,200 spans/second. The queue can drain after a burst because the consumer is faster than the producer.

If the producer emits 1,500 spans/second continuously while the exporter handles only 1,000 spans/second, the backlog grows by an average of 500 spans/second. With a queue capacity of 10,000, the queue will fill in about 20 seconds starting from empty if rates stay constant.

Distinguish clearly among:

- **Burst:** short-term rate spike that a queue can absorb.
- **Sustained overload:** producer rate stays above consumer rate long-term; the queue will fill.
- **Backend outage:** consumer throughput may drop to 0 during the outage.
- **Recovery:** the backend returns, but backlog drain rate must also be bounded.

A queue only buys buffer time. Solving sustained overload requires reducing producer rate, increasing consumer capacity, shrinking payload/cardinality, adding exporter workers, or shedding telemetry per policy.

## 4. Little’s Law and Reading Queue Depth

In a stable system, Little’s Law states:

```text
L = λ × W

L = average number of items in the system
λ = average throughput (items/second)
W = average time an item spends in the system
```

For example, if the exporter processes 800 spans/second and a span waits an average of 0.25 seconds before being sent:

```text
L = 800 × 0.25 = 200 spans
```

This is the steady-state average item count, not the queue capacity you should provision. Capacity must account for bursts, outage tolerance, batching behavior, memory budget, and headroom.

If queue depth climbs steadily, `W` increases too. Once the queue is nearly full, telemetry is already stale before reaching the backend; real-time dashboards may be displaying data delayed by many seconds or minutes.

## 5. Sizing Capacity by Rate and Outage Duration

A simple sizing formula:

```text
required_capacity =
    peak_producer_rate
    × tolerated_export_outage
    × safety_factor
```

Example:

```text
Peak producer rate       = 600 spans/second
Outage window            = 15 seconds
Safety factor             = 1.5

Required capacity        = 600 × 15 × 1.5
                         = 13,500 spans
```

A capacity of 13,500 spans is only an initial estimate. If the queue already holds a backlog, account for remaining headroom. If the backend outage lasts longer than 15 seconds, the queue can fill and begin dropping per policy.

Another formula sizes the queue in bytes:

```text
queue_memory_bytes =
    queue_capacity
    × average_serialized_event_bytes
    × overhead_factor
```

Assuming 13,500 spans, average payload size of 1.5 KB, and an overhead factor of 2.5:

```text
13,500 × 1.5 KB × 2.5 = 50,625 KB
                           ≈ 49.4 MiB
```

This is only an approximation. Heap objects can be larger than serialized payloads due to Strings, maps, attributes, object references, and allocator overhead. Measure actual heap usage under a representative workload; never size queues solely from compressed JSON size.

### Capacity Needs Both an Item Limit and a Byte Limit

A queue capped at 10,000 events can still trigger OOM if a single event holds a massive RAG context. Cap payload sizes and attribute counts, avoid storing full prompts/documents/audio bytes, and consider byte budgets in the exporter/collector.

## 6. Bounded Queues: Why Not Use Unbounded Queues?

An unbounded queue turns overload into a delayed memory leak. When the backend slows down or goes offline, producers keep appending items until the heap runs out.

A bounded queue forces the system to make an explicit decision at capacity:

- reject new events;
- evict old events;
- reduce sampling;
- prioritize specific telemetry classes;
- spill to a persistent buffer if genuinely required;
- or block producers within a controlled bound.

For routine operational telemetry, blocking request threads is usually risky because it propagates collector trouble onto the business path. For mandatory audit events, design a dedicated durable outbox rather than treating the trace queue as guaranteed storage.

## 7. Batching: Grouping Data to Reduce Overhead

Batching combines multiple items into one export request. Benefits:

- reduces the number of requests opened/sent;
- amortizes TLS, HTTP, and serialization costs;
- uses larger payloads more efficiently;
- lowers processing overhead on the collector/backend.

Batches that are too small increase request counts and CPU/network overhead. Batches that are too large increase memory usage, latency, payload-limit failures, and retry duration.

A batch is typically flushed when any of these conditions occurs:

1. item count reaches max export batch size;
2. schedule delay or flush interval expires;
3. the queue needs to be drained;
4. shutdown invokes lifecycle flush;
5. implementation-specific triggers per SDK/exporter.

Batching generally uses a **whichever comes first** rule: enough items or timer expiration. Thus batches may be smaller at low traffic and full under high traffic.

## 8. Choosing Batch Size and Flush Interval

| Parameter | Too Low | Too High |
| --- | --- | --- |
| Max batch size | Many tiny requests, higher overhead | Huge payloads, high memory, risks hitting limits |
| Schedule delay | Frequent exports, increased overhead | Delayed telemetry arrival at backend |
| Export timeout | Batches fail prematurely on tight timeout | Workers hang long when backend stalls |
| Queue size | Frequent drops during bursts | Consumes memory and increases data age |
| Concurrent exporters | Low throughput | More connections, CPU, and backend pressure |

A reasonable starting point for benchmarking might be 256–512 spans per batch and a 1–5 second schedule delay, though these are **not universal SDK defaults**. Check defaults for your version and benchmark under representative load.

Optimize for three goals simultaneously:

- export throughput high enough that backlogs do not grow;
- p95 telemetry delivery latency suited to operational needs;
- memory and network usage within budget.

Never maximize throughput by growing batches indefinitely; latency and memory matter just as much.

## 9. Configuring OpenTelemetry BatchSpanProcessor

The OpenTelemetry SDK provides `BatchSpanProcessor` to group spans before export. Several settings can be configured via environment variables:

```properties
OTEL_BSP_MAX_QUEUE_SIZE=2048
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=10000
```

Meaning:

| Variable | Meaning |
| --- | --- |
| `OTEL_BSP_MAX_QUEUE_SIZE` | Maximum number of spans in the queue |
| `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` | Maximum number of spans in a single batch |
| `OTEL_BSP_SCHEDULE_DELAY` | Delay the scheduler waits before exporting a batch |
| `OTEL_BSP_EXPORT_TIMEOUT` | Maximum time allowed for a single export |

These numbers are examples. Variable names, units, and whether auto-configuration reads them depend on SDK version and tracer initialization. Do not assume Spring Boot properties, Micrometer, and OpenTelemetry SDK share the same namespace.

### Batch Size Rule

Keep max export batch size less than or equal to max queue size. If batch size exceeds queue capacity, a full batch can never accumulate. Queue size should also not be too small relative to burst rates.

For workloads with large spans, a smaller batch size may be needed even at modest item counts because collector/backend byte payload limits are the actual bottleneck.

## 10. Queues and Batching in OpenTelemetry Collector

The Collector can receive telemetry from many applications, batch it, and ship it to the backend. The Collector's exporter queue absorbs brief outages at the destination backend.

Illustrative configuration:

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

This is a structural example; component schemas and field names vary by Collector version. Validate using the matching version's binary/config checker before deploying.

`send_batch_size` can act as the trigger threshold for sending a batch, while `send_batch_max_size` if configured caps maximum size; verify exact semantics in your release's processor documentation. Exporter `sending_queue.queue_size` may be measured in requests or units depending on the exporter/extension; never assume bytes without verifying.

## 11. Backpressure: Where to Throttle Producers?

Backpressure is the regulation mechanism when consumers cannot keep up with producers. For telemetry, it can be applied at several points:

| Location | Regulation Mechanism | Notes |
| --- | --- | --- |
| Before instrumentation | Do not emit unnecessary events | Reduces payload early |
| Sampling | Emit/export only a subset of traces | Decide at the trace level |
| SDK queue | Bounded queue, drop when full | Avoid blocking requests if possible |
| Collector receiver | Refuse/reject when overloaded | SDK must handle send failures |
| Collector processor | Filter/drop per policy | Avoid breaking trace structure |
| Exporter queue | Limit backlog when backend is slow | Monitor queue utilization |
| Backend ingestion | Rate limit/quota | May return 429/5xx |

Not every layer can safely propagate backpressure to incoming requests. For telemetry, **load shedding** (controlled dropping) is generally preferable to slowing down business requests.

## 12. Drop Policies When the Queue Is Full

Common strategies:

| Policy | How It Works | Pros | Risks |
| --- | --- | --- | --- |
| Drop newest | Discard incoming item when queue is full | Preserves older waiting data | Can lose ongoing failure events |
| Drop oldest | Evict oldest item to accept incoming item | Prioritizes current state | Older traces may lose spans |
| Drop by priority | Drop lower-priority types first | Preserves high-priority telemetry | Complex, requires per-group quotas |
| Sample before enqueue | Reduce producer rate before queue | Reduces load across whole pipeline | Poor policy may drop useful traces |
| Block producer | Wait for space in queue | No immediate loss of new items | Can stall business requests |
| Spill to disk | Write buffer to disk | Survives longer outages | Complex I/O, quotas, recovery, and security |

OpenTelemetry `BatchSpanProcessor` uses a bounded queue; when full, new spans can be dropped according to SDK behavior. Do not assume every implementation lets you toggle drop-oldest vs. drop-newest via a property. If complex prioritization is required, design it in the application or collector layer and verify its impact on trace integrity.

### Trace Integrity Matters More Than Prioritizing a Single Span

A trace consists of parent-child spans. Keeping an error span while dropping its parent can leave investigators unable to tell which request spawned it. Keeping isolated child spans strips away context.

Therefore, make sampling decisions at the trace level whenever possible. Tail sampling in the collector can retain traces based on latency/errors, provided the collector receives the related spans and holds them long enough to decide. Once the application SDK drops spans due to a full queue, the collector cannot reconstruct what was lost.

## 13. Drop Policies by Telemetry Type

Not all telemetry types have the same value and semantics:

| Type | Under Overload | Reason |
| --- | --- | --- |
| Debug logs | Lower sampling or drop repetitive logs | Reproducible from code/tests |
| Distributed traces | Controlled trace-level sampling/dropping | Keep representative traces and key errors |
| Metrics counters/timers | Keep aggregation, reduce cardinality | High-value trend data |
| High-cardinality attributes | Strip or push down to traces/logs | Avoid time-series explosion |
| Evaluation details | Cap queue/concurrency and sample | Judge calls carry separate cost |
| Audit events | Write to separate durable store/outbox | Must not be dropped like telemetry |
| Billing usage events | Persist durably and idempotently | Needed for cost reconciliation |

Metrics can continue recording full counters in the registry even when trace sampling is low. If the metrics backend is overloaded, adjust scrape/export intervals, cardinality, and retention; do not apply per-observation span-queue dropping to metrics.

## 14. Limiting Payload and Cardinality Before Enqueueing

A span can carry dozens or hundreds of attributes. Putting full prompts, completions, RAG contexts, tool arguments, transcripts, or Base64 images into attributes makes every span much larger.

When queue capacity is counted in items, large payloads cause unpredictable memory growth. Therefore:

- do not store full prompts/completions in default telemetry;
- bound attribute counts and string lengths;
- never put user IDs, request IDs, or document IDs into metric labels;
- omit binary payloads;
- retain only essential diagnostic metadata such as operation, provider, model profile, duration, and outcome;
- enforce payload limits at the exporter/collector if supported.

Shrinking event size is usually more effective than growing queues. Bigger queues just hold more sensitive payload in RAM and stretch delivery lag to the backend.

## 15. Java: Bounded Queue and Non-Blocking `offer`

The following example illustrates a bounded buffer for **custom telemetry events**. It does not replace `BatchSpanProcessor` or the Micrometer registry.

```java
import java.util.Collection;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.atomic.LongAdder;

public final class TelemetryQueue<T> {

    private final BlockingQueue<T> queue;
    private final LongAdder dropped = new LongAdder();

    public TelemetryQueue(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException(
                    "capacity must be greater than 0");
        }
        this.queue = new ArrayBlockingQueue<>(capacity);
    }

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

    public int drainTo(
            Collection<? super T> batch, int maxElements) {
        if (maxElements <= 0) {
            throw new IllegalArgumentException(
                    "maxElements must be greater than 0");
        }
        return queue.drainTo(batch, maxElements);
    }

    public int size() {
        return queue.size();
    }

    public int remainingCapacity() {
        return queue.remainingCapacity();
    }

    public long droppedCount() {
        return dropped.sum();
    }
}
```

`offer` returns immediately without waiting for the consumer to free space. When the queue is full, the `dropped` counter increments. A dedicated worker can call `drainTo` to collect a batch and invoke the exporter with a timeout.

This buffer does not handle shutdown, retries, serialization, fairness, queue byte budgets, or persistence. Never call `drainTo` and export synchronously on a request thread. In production systems, prefer battle-tested SDKs/exporters; custom queues are only appropriate for specialized needs and must be thoroughly tested.

## 16. Unit Test: Verify Queue Drops When Full

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;

class TelemetryQueueTest {

    @Test
    void dropsNewEventWhenQueueIsFull() {
        TelemetryQueue<String> queue = new TelemetryQueue<>(2);

        assertTrue(queue.offer("span-1"));
        assertTrue(queue.offer("span-2"));
        assertFalse(queue.offer("span-3"));

        assertEquals(2, queue.size());
        assertEquals(0, queue.remainingCapacity());
        assertEquals(1, queue.droppedCount());

        List<String> batch = new ArrayList<>();
        assertEquals(2, queue.drainTo(batch, 10));
        assertEquals(List.of("span-1", "span-2"), batch);
    }
}
```

The test verifies the sample drop-newest buffer, not the OpenTelemetry SDK or Collector. Real test suites should also cover concurrency, slow consumers, producer bursts, shutdown, and dropped metrics.

## 17. Batch Worker: Flushing by Size or Time

A background worker typically collects a batch when:

- the queue reaches a size threshold;
- the flush interval expires;
- the application shuts down;
- or the exporter requests a flush.

Pseudo-code:

```java
while (running || !queueIsEmpty()) {
    List<Event> batch = new ArrayList<>(maxBatchSize);

    Event first = queue.poll(flushInterval, MILLISECONDS);
    if (first != null) {
        batch.add(first);
        queue.drainTo(batch, maxBatchSize - 1);
    }

    if (!batch.isEmpty()) {
        exporter.exportWithTimeout(batch, exportTimeout);
    }
}
```

This is pseudo-code illustrating lifecycle flow, not a complete implementation. Real implementations must handle interrupts, export failures, retry budgets, duplicate delivery, poison events, shutdown deadlines, and queue saturation. Never spawn a new thread per event; use bounded, application-managed workers.

## 18. Retries and Queues: Avoiding Backlog Multiplication

When a batch export fails, the exporter may retry. Unbounded retries tie up workers on stale batches while the queue keeps growing. Define clearly:

- retryable errors;
- retry count or max elapsed time;
- exponential backoff and jitter;
- `Retry-After` if returned by the backend;
- whether the whole batch is retried;
- whether the exporter could succeed while the response is lost;
- how duplicates are handled if the same batch is resent.

A timeout does not prove the backend missed the batch. If the backend ingested it but the ACK was lost, retrying can create duplicates. Trace backends usually tolerate some duplicate telemetry, though absolute deduplication should not be assumed. For audit/billing events, include event IDs and idempotency in durable storage.

Once the retry budget is spent, the exporter must take deterministic action: drop, dead-letter, or persistent spool. Never keep retrying indefinitely in an in-memory queue.

## 19. Persistent Queues and Spill-to-Disk

A persistent queue can weather longer outages than an in-memory queue, at the cost of extra complexity:

- data must be serialized and written to disk;
- disk quotas must be bounded;
- encryption and access controls are required;
- corrupt files and mid-write crashes must be handled;
- cleanup and retention are needed;
- replay speed must be throttled to avoid overwhelming the backend upon recovery.

Persistent queues make sense when telemetry value justifies the operational cost. Never use one as an audit/billing database unless it provides proper durability, transactional, and idempotency semantics.

A generally better choice for mandatory business events is a transactional outbox in a database or message broker. Telemetry traces may be sampled/dropped; business event outboxes follow stricter retention rules.

## 20. Monitoring Queues, Batching, and Drops with Metrics

The pipeline must observe itself. Suggested metrics:

| Metric | Meaning | Unit |
| --- | --- | --- |
| `telemetry.queue.size` | Items currently waiting | events |
| `telemetry.queue.capacity` | Total capacity | events |
| `telemetry.queue.utilization` | size/capacity | ratio |
| `telemetry.queue.dropped` | Total dropped items | events |
| `telemetry.batch.size` | Items per batch | events |
| `telemetry.batch.bytes` | Batch payload | bytes |
| `telemetry.export.duration` | Export duration | seconds |
| `telemetry.export.failures` | Failed exports | events |
| `telemetry.export.retries` | Retry attempts | events |
| `telemetry.export.last_success` | Timestamp of last successful export | timestamp |
| `telemetry.collector.memory` | Collector memory | bytes |

These names are application/collector-defined examples, not all built-in Spring AI metrics. OpenTelemetry SDK and Collector provide their own self-telemetry metrics; exact names vary by version.

### Illustrative PromQL

Queue utilization:

```promql
telemetry_queue_size
/
clamp_min(telemetry_queue_capacity, 1)
```

5-minute drop rate:

```promql
sum by (service, environment) (
  rate(telemetry_queue_dropped_total[5m])
)
```

Average batch size:

```promql
sum(rate(telemetry_batch_size_sum[5m]))
/
clamp_min(sum(rate(telemetry_batch_size_count[5m])), 1)
```

p95 export duration if the exporter emits a histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(telemetry_export_duration_seconds_bucket[5m])
  )
)
```

Replace metric names with the actual series exported by your registry. If queue health metrics travel through the very same full queue, alerts may never arrive. Maintain an independent self-telemetry channel or scrape process/collector metrics separately.

## 21. Alerting When Queues Near Capacity and Backlogs Fail to Drain

A few illustrative alert rules:

```yaml
groups:
  - name: telemetry-overload
    rules:
      - alert: TelemetryQueueNearCapacity
        expr: telemetry_queue_size / clamp_min(telemetry_queue_capacity, 1) > 0.85
        for: 2m
        labels:
          severity: warning

      - alert: TelemetryDropsIncreasing
        expr: rate(telemetry_queue_dropped_total[5m]) > 0
        for: 3m
        labels:
          severity: critical

      - alert: TelemetryExporterNoRecentSuccess
        expr: time() - telemetry_export_last_success_timestamp_seconds > 300
        for: 1m
        labels:
          severity: critical
```

These are sample rules; metric names, labels, and thresholds must match your system. Drop alerts may need tuning based on volume and data-loss budgets. High queue utilization for a few seconds is not necessarily an incident if a batch is about to flush; what matters is a sustained trend and rising drop rate.

## 22. Failure Drill: Testing Overload and Recovery

Run in staging or a test environment:

1. Generate steady workload and record baseline spans/second, batch size, export latency, queue depth, and memory.
2. Step up producer rate, e.g., 1.5×, 2×, and 4× baseline.
3. Throttle the exporter or briefly block connectivity to the collector.
4. Observe queue utilization, drop count, exporter retries, and business request latency.
5. Confirm queue stays within capacity and memory does not grow unbounded.
6. Confirm drop policy triggers properly when the queue fills.
7. Restore the collector and observe backlog draining speed.
8. Verify the backend is not hit with oversized bursts immediately after recovery.
9. Restart an instance while the queue holds data and observe the shutdown deadline.
10. Reconcile business request counts against exported traces; explain gaps due to sampling/drops.
11. Confirm metric counters still report as designed.
12. Repeat with judge/evaluator traffic to confirm evaluation queues do not compete with business-path resources.

### Pass Criteria

- Queue does not exceed configured item/byte limits.
- Heap and collector memory stay within budget.
- Drop count increases cleanly under overload with no unintended producer blocking.
- Exporter retries remain bounded.
- Upon recovery, backlog drains in a controlled manner.
- Business latency/error rate does not breach SLO solely because the telemetry backend is slow.
- Mandatory audit/billing events persist in their separate store.
- Alerts fire even when the primary telemetry pipeline is degraded.

## 23. Playbook for Queue and Batching Incidents

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Queue grows continuously | Producer rate exceeds exporter throughput | Increase consumer capacity or throttle producer |
| Queue fills during short bursts | Low capacity or slow batch flush | Measure bursts and tune queue/flush |
| Drops rise despite low queue | Drops from sampling/filters or wrong metric | Check policies and instrumentation |
| High export p95 | Oversized batches, slow backend, or network | Inspect batch size, payload, and backend latency |
| Memory rises with queue growth | Large event payloads or oversized queue | Limit attributes/payloads and byte budget |
| Collector OOM | Queue/batch exceeds RAM | Enable memory limiter, shrink queue, scale collector |
| Recovery causes CPU spike | Backlog drains too quickly | Cap export concurrency/rate |
| Traces missing spans | Per-span dropping or queue overflow | Inspect trace sampling and processor queue |
| Metrics disappear | Registry/export step or scrape failing | Check registry/exporter independently |
| Duplicate telemetry | Retry after timeout or queue replay | Check batch identity and idempotency |
| Shutdown loses batches | Insufficient flush deadline | Increase deadline appropriately or use durable spool |
| Judge traffic fills queue | Unbounded evaluation volume | Isolate evaluator queue/concurrency and budget |

Procedure:

1. Verify whether the business path is affected.
2. Measure producer rate, consumer rate, and queue utilization.
3. Inspect batch size, flush interval, payload bytes, and retries.
4. Identify whether the queue is in the SDK, exporter, or Collector.
5. Reduce sampling or payload size before blindly expanding queues.
6. Restore backend and drain backlog at a bounded rate.
7. Reconcile drops, traces, and business records.
8. Update capacity models and failure drills.

## 24. Hands-On Exercises

1. **Queue sizing:** a producer emits 900 spans/second, needs to survive a 12-second outage, with a safety factor of 1.4. Calculate initial capacity.
2. **Memory budget:** a queue holds 15,000 events, average payload 2 KB, overhead factor 3. Estimate raw memory and explain why heap measurement is required.
3. **Little’s Law:** an exporter processes 1,200 events/second with an average wait time of 0.2 seconds. Calculate average items in the system.
4. **Batch tradeoff:** batch size 64 causes too many exporter requests; batch size 4,096 causes large payloads and high latency. Propose a benchmark approach.
5. **Queue vs batch:** explain how queue capacity and max batch size control two different concerns.
6. **Drop policy:** compare drop-newest, drop-oldest, and trace-level sampling. When is trace integrity harmed?
7. **Metrics vs traces:** why should the same queue/drop policy not be applied to counter metrics and spans?
8. **Collector:** explain the roles of memory limiter, batch processor, and exporter sending queue.
9. **Retry:** the backend receives a batch but the ACK is lost. Why can retrying create duplicates, and how should they be handled?
10. **Java:** write a unit test confirming a full queue returns `false` and increments the dropped count.
11. **PromQL:** write an alert for queue utilization above 85% for two minutes and drop rate greater than 0.
12. **Payload:** why can placing prompts/RAG contexts into spans cause queues to fill faster?
13. **Persistent queue:** when should you use a disk spool vs. a transactional outbox?
14. **Recovery:** the backend recovers after a 90-second outage. Design a backlog draining strategy without triggering a new overload.
15. **Capacity review:** choose queue capacity, batch size, flush interval, retry budget, and memory limit for a service producing 2,000 spans/second.

## References

- [OpenTelemetry – Batch Span Processor](https://opentelemetry.io/docs/specs/otel/trace/sdk/#batching-processor): queue, batch size, schedule delay, and export timeout.
- [OpenTelemetry Java SDK – Configuration](https://opentelemetry.io/docs/languages/java/configuration/): SDK and `BatchSpanProcessor` configuration.
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/): sending queue, retries, memory limiter, and handling backend unavailability.
- [OpenTelemetry Collector – Scaling](https://opentelemetry.io/docs/collector/scaling/): scaling, throughput, and collector resources.
- [OpenTelemetry Collector – Batch Processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/batchprocessor): batching configuration and batch limits.
- [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer registries, exporters, and histograms.
- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): trace sampling, span processing, and exporters.
- [Spring AI 2.1.0 – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): model observations, metrics/traces, and GenAI signals.

> **Version and Verification Note:** The `OTEL_BSP_*` variables, Collector queue/batch settings, custom metric names, and capacity examples in this lesson are illustrative configurations. Field names, defaults, and semantics may vary by OpenTelemetry SDK, Collector, exporter, and Spring Boot versions. Verify against your deployed release and run failure drills in staging. This article is a design guide and does not represent actual benchmark or overload test results on a live system.
