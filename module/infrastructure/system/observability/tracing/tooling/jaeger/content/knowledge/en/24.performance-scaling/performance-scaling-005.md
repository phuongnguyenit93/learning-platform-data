# Tuning Batch Size, Write Concurrency, and Queues

Jaeger v2 receives traces via OpenTelemetry/OTLP, processes spans in the Collector pipeline, and ships data to storage. Write-path performance depends heavily on how spans are grouped into batches, how many requests are sent concurrently, and how much data is held in queues when storage slows down. Batches that are too small generate excessive requests and overhead; batches that are too large increase memory usage, wait times, and bulk sizes; concurrency that is too low underutilizes the backend, while concurrency that is too high triggers indexing rejections, timeouts, and resource contention. Queues absorb load mismatches over a finite window, but cannot fix a system whose average write rate is lower than its average ingest rate.

This article explains how to tune these three factors together. The focus is on distinguishing the batch processor from the exporter sending queue, estimating queue capacity, choosing concurrent write consumers, managing retries/backpressure, and establishing a data-driven tuning workflow. Configuration examples use OpenTelemetry Collector conventions; verify exact components and versions in your Jaeger v2 distribution before applying them.

## 1. The Trace Write Path and Where Batching, Concurrency, and Queues Sit

A basic flow consists of the OTLP receiver, processors, exporter, and storage backend. The receiver accepts spans from applications. The batch processor groups spans into appropriately sized requests. The exporter sends requests to storage or a downstream gateway. A queue can live inside the exporter to hold requests waiting for consumers to ship them.

```mermaid
flowchart LR
    A["Applications / OTLP"] --> B["OTLP receiver"]
    B --> C["Memory limiter"]
    C --> D["Batch processor"]
    D --> E["Exporter sending queue"]
    E --> F["Exporter consumers"]
    F --> G["Storage / gateway"]
    G --> H["Jaeger Query"]
```

Three frequently confused concepts:
- **Batch processor:** groups multiple spans into one batch before passing them to the exporter. It controls batch size and collection time.
- **Sending queue:** holds requests/batches waiting for exporter consumers to process. It absorbs bursts and decouples pipeline speed from send speed.
- **Concurrency:** number of consumers or write requests that can execute simultaneously. It governs exporter parallelism and write pressure on the backend.

The batch processor is not a durable queue. An in-memory sending queue is also not long-term storage. To survive restarts, you need a persistent queue or message broker supported by the component and explicitly configured.

## 2. How Batch Size Affects Requests and Latency

Larger batches usually reduce request counts for the same volume of spans. The backend can process bulk writes more efficiently by amortizing HTTP, serialization, routing, and index planning costs. However, batches take time to accumulate; during low traffic, the flush timeout dominates latency. Large batches also consume memory for payloads and may exceed request size limits on proxies or backends.

Smaller batches may fit better when:
- Traces must appear quickly in Query.
- Traffic is low or sporadic.
- Spans carry large payloads and easily hit byte limits.
- The backend handles small requests more efficiently than huge bulk requests.

Larger batches may fit better when:
- Ingestion is steady and high.
- Per-request or network round-trip overhead is significant.
- The backend has a bulk API with enough CPU, heap, and disk I/O to process it.
- Queues and memory budgets accommodate multiple in-flight batches.

Do not size batches by span count alone. A span with minimal attributes is far smaller than a span carrying stack traces, events, and many tags. Measure both spans per batch and actual byte size, especially at p95/p99.

## 3. Distinguishing `send_batch_size` and `send_batch_max_size`

In the OpenTelemetry Collector batch processor, `send_batch_size` is typically the threshold that triggers sending once a target count is reached; it is not necessarily a hard ceiling. `send_batch_max_size` is the upper bound that splits batches if the configuration and version support this field. `timeout` controls the maximum wait before flushing an under-filled batch.

Illustrative example:

```yaml
processors:
  batch:
    timeout: 1s
    send_batch_size: 1024
    send_batch_max_size: 2048
```

With this setup, the processor can emit a batch upon hitting 1024 spans, flush on timeout if fewer arrive, and cap batches at 2048 spans. This is a conceptual overview; exact semantics, item units, and field support must be verified against your Collector version.

Span-count limits alone do not protect requests from oversized payloads. If the component supports metadata-based batching or byte limits at the exporter, evaluate those as well. Otherwise, monitor actual bulk sizes and 413/request-too-large errors from backends or proxies.

## 4. Count-Based vs. Byte-Based Batching

When spans vary in size, two batches of 1,000 spans can yield a 2 MB request or a 20 MB request. Batch sizing should therefore consider:
- Number of spans per batch.
- Serialized bytes or wire request size.
- Average events and attributes per span.
- Proportion of unusually large spans.
- Payload limits at proxies, load balancers, and storage.

If an exporter or receiver enforces a byte limit, set batch targets below that limit to leave room for metadata and payload variance. Do not configure batches right up against maximum limits because compression, encoding, and envelopes can push actual requests larger than expected.

When batch-size metrics are unavailable, measure in staging via exporter telemetry, proxy access logs, or safe request-body statistics at a gateway. Avoid logging full trace payloads in production, as that risks exposing sensitive data and adds load.

## 5. Flush Timeouts and End-to-End Latency

Batch timeout contributes to latency. Under high traffic, batches usually fill before timing out. Under low traffic, spans may wait nearly the entire timeout before shipping. Too long a timeout delays new traces from appearing; too short a timeout creates tiny batches and multiplies request counts.

End-to-end latency to Jaeger Query also includes:

```text
Latency end-to-end ≈ batch wait + queue wait + export time + storage indexing/refresh + query visibility
```

This is an analytical model, not an exact sum for every request. Stages can overlap and queue wait varies with load. Measure p50/p95/p99 separately from span creation until Query finds the trace, rather than measuring only when the OTLP request is ACKed.

If traces must become visible within seconds, set timeouts and queue policies accordingly, then inspect storage refresh/indexing delays. Lowering batch timeout will not fix slow backend refreshes or high consumer lag.

## 6. Exporter Concurrency and Storage Pressure

Concurrency is the number of batches/requests an exporter can send in parallel. Increasing concurrency utilizes CPU, network, and backend capacity when a single request cannot saturate resources. However, each concurrent request consumes memory, connections, worker threads, and indexing capacity. Beyond the saturation point, latency climbs, backends return 429/5xx, or timeouts and retries compound the load.

Signs concurrency is too low:
- Queues grow while the backend still has spare CPU, disk, and indexing capacity.
- The exporter has few active requests and low throughput.
- Single requests finish quickly, yet aggregate throughput misses targets.

Signs concurrency is too high:
- Backend bulk rejections or thread-pool queues rise.
- P95/p99 write latency spikes when adding consumers.
- Heap pressure, GC, disk I/O, or network saturation climbs.
- Timeouts and retries climb alongside queue backlogs.
- Live queries slow down due to indexing resource contention.

Increase concurrency incrementally. The optimal point usually sits just before throughput flattens out while latency and rejections start rising sharply.

## 7. Consumer Count and Initial Estimation

For exporters using a sending queue, `num_consumers` typically sets the number of worker consumers draining the queue. Field names and configurability depend on the exporter helper/version. Not every exporter in every Jaeger v2 build exposes the exact same fields.

An initial estimate can be derived from a single consumer's write rate:

```text
Required consumers ≈ target throughput / measured single-consumer throughput
```

For example, if one consumer steadily writes 250 batches/second in a representative test and the target is 1,000 batches/second, division gives 4 consumers as a starting point. Real-world throughput can be lower due to contention, batch sizes, backend behavior, and networking. Do not scale linearly by consumer count without measuring.

Test 1, 2, 4, 6, or 8 consumers depending on scale; at each step record throughput, queue utilization, p95 write latency, rejections, and backend CPU/heap. Stop increasing when throughput stops improving or errors/latency cross thresholds.

## 8. How the Sending Queue Absorbs Bursts

Queues buffer batches when exporter consumers fall behind or the backend temporarily slows down. When batch arrival rate exceeds processing rate, queued items grow. When the backend recovers, consumers drain the queue. Queues are effective for short bursts or brief disruptions, provided sufficient capacity and retry duration exist.

Conceptual configuration example for an exporter supporting the exporter helper:

```yaml
exporters:
  otlp/next-hop:
    endpoint: otel-gateway.observability.svc:4317
    sending_queue:
      enabled: true
      num_consumers: 8
      queue_size: 2000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m
```

This is an example for an OTLP exporter forwarding to a gateway, not the default config for every storage exporter in Jaeger v2. Use only fields supported by your actual exporter and Collector distribution. Some versions allow configuring queue storage, sizers, or overflow behavior; check release schemas before deploying.

In classic exporter helper configurations, `queue_size` typically counts pending requests/batches, not spans. Some versions/components support measuring by items or bytes. Do not assume a queue of 2,000 holds exactly 2,000 spans; batch sizes and payloads can vary significantly.

## 9. Estimating Queue Capacity from Bursts and Recovery Time

Size the queue by asking: how long must the system absorb a burst exceeding write speed? If arrival rate is `A` batches/second and processing rate is `S` batches/second, with `A > S`, backlog grows by roughly `A - S` batches per second.

```text
Backlog growth per second ≈ max(0, arrival_rate - service_rate)
Time to fill ≈ queue_capacity / backlog_growth_rate
```

Example: 500 batches/second arrive while storage processes only 350 batches/second; the queue grows by about 150 batches/second. An empty 3,000-slot queue fills in roughly 20 seconds if rates hold steady. This is an idealized estimate; retries, shifting batch sizes, and multiple exporter consumers alter real behavior.

When storage stops completely, service rate drops near zero. A 3,000-slot queue at 500 batches/second holds only around 6 seconds. Surviving multi-minute outages requires a much larger queue or persistent buffering like Kafka, paired with matching disk capacity and retention policies.

Do not grow queues indefinitely. Large queues consume more memory/disk, age out data, and lengthen post-recovery drain time. If post-incident write speed merely matches current arrival speed, the backlog will not shrink. Spare drain capacity is needed to clear the queue within an acceptable operational window.

## 10. Calculating Memory for Batches and Queues

The batch processor, exporter queue, and in-flight requests all consume memory. Rough estimate:

```text
Memory for queued data ≈ queued batches × average serialized batch size × overhead factor
Memory for active writes ≈ concurrent requests × average in-flight request memory
```

The overhead factor depends on in-memory representation, encoding, compression, and how components copy data. Serialized size does not equal exact in-memory object size. Use calculations to set initial limits, then measure RSS/heap in load tests.

Do not size queues based on total Pod RAM while forgetting the memory limiter, batch processor, runtime, and active requests. If queues consume nearly the entire memory limit, Pods can OOM before the exporter can drain. Set the memory limiter within the total budget and keep headroom for spikes, GC, and metadata.

With persistent queues, primary capacity moves to disk, yet RAM is still needed for metadata, buffers, and active batches. Monitor volume usage, IOPS, write latency, inodes, and queue state across restarts.

## 11. Coordinating Retries with Queues

Retries help with transient errors like timeouts, connection resets, 429s, or 5xx responses. Exponential backoff and jitter prevent consumers from retrying in lockstep. However, retries cannot fix mapping, schema, authentication, or permission errors. Infinite retries can trap old batches in the queue, starve new data, and mask permanent failures.

A retry policy should define:
- Error classes eligible for retry versus immediate failure.
- Initial interval, max interval, and jitter.
- Total retry duration or attempt limit.
- Behavior upon retry exhaustion: return error, move to a DLQ if supported, or drop per policy.
- How to monitor oldest batch and queue age.

When a bulk API returns partial success, understand how the exporter handles failed items. Retrying the whole batch can re-send already succeeded items. Sinks need safe duplicate-write semantics or exporters must handle item-level results properly. Do not treat HTTP 2xx as proof that every span in a bulk request was stored.

## 12. Backpressure and Queue Overflow

When a queue fills, the exporter can no longer accept batches. Behavior depends on the component: it may block callers, return errors, reject data, or apply a specific overflow policy. Verify actual behavior instead of assuming queues always expand.

Backpressure propagates back to receivers and upstream senders. This is better than ACKing data and silently dropping it, though it can surface export errors to applications or SDKs. Ensure upstream layers have sensible timeouts, retries, or buffers; if every tier retries infinitely, the system can trigger a retry storm.

When queues hit thresholds:
1. Check backend health, indexing rejections, disk, and write latency.
2. Check queue age, arrival rate, and drain rate.
3. Reduce concurrency if the backend is overloaded; increase only if backend headroom exists.
4. Reduce batch size or ingest rate if payloads are oversized or the backend is strained.
5. Pause replay/bulk backfills if they compete with live traces.
6. Expand storage or add durable buffering if this is a long-term capacity limit.
7. Alert when queues approach full and when spans are refused/dropped.

Do not increase queue size just to silence an alert. If arrival rate persistently exceeds service rate, the queue will still fill eventually; enlarging it only delays when the failure surfaces.

## 13. Persistent Queues and Kafka When Longer Buffering Is Needed

In-memory queues suit short bursts but do not survive restarts or node failures. Persistent queues can retain data on volumes across restarts if supported by the component and flushed according to its semantics. Kafka fits when decoupling producers/consumers, longer retention, and partition-based replay are needed.

Trade-offs across options:

| Mechanism | Benefits | Limitations |
|---|---|---|
| RAM queue | Fast, low operational overhead | Data lost on process/node stop; bounded by memory |
| Persistent exporter queue | Recovers queue across restarts per component capability | Disk I/O, volumes, corruption/recovery, and capacity limits |
| Kafka | Decouples load, replication, retention, and replay | Brokers, partitions, ACLs, consumer lag, and duplicates on replay |

Do not add Kafka just to add another queue. If storage has sufficient throughput and only short bursts need smoothing, an exporter queue can be simpler. If buffering across extended outages, independent replay, or multiple consumers is required, Kafka may fit better—but must be operated as a stateful intermediate data store.

## 14. Relationship Between Batch Size and Concurrency

Batch size and concurrency must be tuned together. Larger batches cut request counts, but each request uses more memory and may take longer to process. Higher concurrency runs more batches simultaneously, multiplying in-flight requests and memory consumption.

For instance, raising batch size from 500 to 2,000 spans can cut request count roughly fourfold if total spans and overhead hold steady. Yet raising consumers from 4 to 16 at the same time can dramatically inflate in-flight payload memory. The backend may not write any faster if constrained by disk or indexing thread pools.

Vary them via a controlled matrix:

| Test | Batch | Consumers | Observation goal |
|---|---|---:|---|
| Baseline | Small/medium | Low | Measure baseline latency and throughput |
| A | Increase one step | Keep unchanged | Observe request rate and batch latency |
| B | Keep best batch | Increase one step | Observe throughput and backend saturation |
| C | Reduce batch | Keep concurrency | Observe p95 latency and memory |
| D | Keep best config | Increase further carefully | Identify saturation point |

Do not change batching, concurrency, queues, and retries simultaneously, as it becomes hard to tell which change drove an improvement or regression.

## 15. Metrics to Monitor

Exact metrics depend on Collector, exporter, and storage backend versions. Monitor at least these groups:

| Group | Metrics | Question to answer |
|---|---|---|
| Batch | Spans/batch, batch bytes, flush timeouts | Are batches filling up or flushing on timeout? |
| Queue | Queue size, capacity, utilization, oldest age | Is there a backlog and how long until full? |
| Export | Requests, duration, failures, retries, timeouts | Is the exporter writing steadily? |
| Concurrency | Active consumers, in-flight requests | Is there enough parallelism or saturation? |
| Collector | Accepted/refused/dropped spans, memory, CPU | Is the Collector receiving and retaining data? |
| Storage | Bulk rejections, indexing latency, heap, disk, IOPS | Does the backend still have headroom? |
| Query | Search latency, trace visibility delay | Are writes impacting queries? |

Alert on trends rather than single snapshots. Steadily rising queue utilization, high oldest-item age, and low drain rates are far more serious than a brief burst spike that drains quickly. Also watch refused/dropped spans to detect data loss.

## 16. Practical Tuning Workflow

1. **Establish a baseline:** measure spans/second, span size, batch bytes, export latency, queue utilization, and storage resource usage.
2. **Identify the bottleneck:** receiver, processor CPU, serialization, network, exporter consumers, or backend indexing.
3. **Pick initial batching:** start with moderate batches and a short timeout matching visibility targets; cap byte/item sizes if supported.
4. **Step up batch size:** observe request rate, throughput, memory, and latency.
5. **Increase concurrency:** increase only when backend retains CPU, disk, and indexing headroom.
6. **Set queue capacity:** base on expected bursts, arrival/service rate delta, and required recovery window.
7. **Set retry/backoff:** retry transient errors, bound total duration, and verify overflow behavior.
8. **Test slow or disconnected backend:** measure queue growth, refused spans, and recovery drain speed.
9. **Test restarts:** verify whether RAM/persistent queues behave as designed.
10. **Lock in config:** record settings, workload, component versions, and measurements for repeatability.

Tests must use representative data: spans per trace, attributes/events, bursts, service mix, and concurrent queries. A benchmark sending only tiny uniform spans may look great while failing to reflect production.

## 17. Symptom-Based Troubleshooting Examples

| Symptom | Possible cause | Remediation |
|---|---|---|
| Queue grows while backend is idle | Low concurrency, slow batch flush, or network bottleneck | Check active consumers, step up concurrency, inspect batch timeout |
| High request rate, low throughput | Batches too small | Increase batch size and re-measure payload/latency |
| 413 or request too large | Batch bytes too high | Lower batch size, cap payloads, or check proxy limits |
| Rising 429s and bulk rejections | Backend overloaded or concurrency too high | Lower concurrency, apply backoff, inspect indexing pressure |
| Timeouts and retries rise with queue | Slow backend/network; retry storm | Use backoff/jitter, cap retries, investigate sink |
| Pod OOM when queue grows | Queues/batches/in-flight exceed memory budget | Lower queue or concurrency, add memory headroom, consider persistent queue |
| Traces appear late without drops | Batch timeout, queue wait, or storage refresh | Measure per-stage latency instead of immediately shrinking batches |
| Queue fills after storage outage | Capacity insufficient for outage window | Recalculate backlog, restore sink, add durable buffer if needed |
| Queue fails to drain post-recovery | Service rate does not exceed arrival rate | Scale sink capacity or throttle live/replay load |
| Duplicates after retry/restart | At-least-once delivery and non-idempotent sink writes | Inspect exporter/storage semantics and span identifiers |

When the backend returns 429s, adding consumers usually worsens the problem. When the queue grows while the backend sits idle, adding consumers can help. Both look identical on a queue chart yet require opposite actions; always read backend metrics before altering concurrency.

## 18. Pre-Production Checklist

- Measured average and p95/p99 span size in bytes.
- Batch timeout satisfies trace visibility goals.
- `send_batch_size` is understood as a send trigger, not confused with a hard maximum.
- Maximum batch caps or payload safeguards are configured per component capability.
- Concurrency is chosen via load testing, not CPU count alone.
- Queue size units are verified for the exact exporter/version.
- Memory budget covers batches, queues, and in-flight requests.
- Queue capacity handles expected bursts without exhausting RAM/disk.
- Retries use backoff, jitter, and elapsed time limits.
- Queue-full behavior and backpressure have been verified.
- Persistent queues/Kafka are used when durability needs exceed RAM queues.
- Metrics exist for queue age, utilization, export failures, retries, and refused spans.
- Backend retains headroom at target throughput and during backlog drains.
- Storage outages, restarts, replays, and recovery have been tested.
- Baseline metrics are saved alongside configuration and component versions.

Tuning batch size, write concurrency, and queues is a balancing act across overhead, latency, throughput, memory, and outage tolerance. The batch processor controls span grouping; the exporter queue holds pending batches; concurrency controls parallelism; the storage backend sets the ultimate ceiling on write speed. Measure payload sizes, queue growth, write latency, and backend resources, then change one variable at a time under control. Queues only absorb finite bursts, whereas sustainable throughput requires real processing capacity and clear backpressure.
