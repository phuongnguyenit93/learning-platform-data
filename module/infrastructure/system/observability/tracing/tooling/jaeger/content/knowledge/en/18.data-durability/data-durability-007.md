# Backpressure, Queue Limits, and Choosing Between Waiting or Rejecting

A Jaeger v2 tracing pipeline can receive spans faster than it can process or write them to storage. If a collector keeps accepting data when downstream cannot keep up, queues grow, memory fills up, retries lengthen, and eventually the process can OOM or data gets rejected. A resilient pipeline therefore needs backpressure, explicit queue limits, and a policy for handling capacity exhaustion.

In an OpenTelemetry/OTLP flow, applications send spans to a receiver; processors can filter, limit memory, or batch; exporters send data to storage or intermediate components. Each stage must establish who holds the data, when requests are acknowledged, when retries happen, and what happens when space runs out.

When queues fill up, systems typically choose between **waiting to apply backpressure** and **rejecting data to protect resources**. Waiting can preserve data if upstream throttles down and timeouts are generous, yet increases latency and holds connections/resources. Rejecting frees resources faster, but is safe only when upstream receives clear errors and has proper retry/backoff logic. Neither choice guarantees zero trace loss unless components align on delivery semantics.

## 1. What Is Backpressure?

Backpressure is the mechanism by which a downstream component signals upstream that it is overloaded, causing send rates to slow down or data to be rejected in a controlled manner. It keeps ingestion rates from exceeding the pipeline's sustainable processing capacity.

~~~text
Application / OpenTelemetry SDK
          |
          | OTLP spans
          v
Collector receiver
          |
          v
Memory limiter -> Batch
          |
          v
Exporter sending queue -> Retry
          |
          v
Storage exporter
          |
          v
Jaeger trace storage
~~~

If storage is slow, the exporter queue holds data within bounds. As the queue nears capacity, the collector can slow ingestion or reject batches depending on receiver/exporter mechanics and configuration. If the queue fills without backpressure, data can be dropped or the process can exhaust memory.

A queue only absorbs rate mismatches temporarily; it does not make storage process faster. If arrival rate persistently exceeds processing rate, any finite queue will eventually fill.

## 2. Identifying Potential Bottlenecks

A Jaeger v2 pipeline can accumulate data at several locations:

| Location | Data held | Cause of backlog growth |
|---|---|---|
| Application SDK/exporter | Batches and retries inside app process | Collector cannot keep up or connection errors |
| Collector receiver/processors | In-flight requests, batches, and RAM data | High ingestion rate or slow processors |
| Exporter sending queue | Batches waiting to be sent downstream | Slow storage, network errors, or exporter retries |
| Persistent queue | Batches written to disk awaiting send | Prolonged downstream outage or insufficient disk |
| Intermediate Kafka/broker | Messages awaiting ingester reads | Growing consumer lag or stopped ingester |
| Ingester pipeline | Batches after consumption | Slow storage exporter |
| Storage backend | Write buffers, bulk requests, indexing queues | CPU, disk, shards, network, or cluster capacity |

Never inspect a single queue and conclude you have found the bottleneck. Low exporter queue depth may occur because the receiver is already refusing traffic upstream; low queue depth paired with high storage write latency may mean the exporter has queuing disabled. Observe input rate, output rate, rejected request counts, and errors at every stage.

### Distinguishing Queues from Batches

The batch processor groups multiple spans into one send unit to reduce overhead. Queues hold pending batches or requests awaiting processing. Larger batches can boost efficiency, yet create bigger payloads and longer wait times; larger queues extend burst absorption, yet demand more memory or disk.

Batch size and queue capacity are distinct parameters. Increasing batch size does not increase outage absorption; increasing queue size does not cut per-span processing cost.

## 3. Why Must Queues Be Bounded?

Unbounded queues merely postpone failures. If consumers process slower than producers long enough, backlogs grow until RAM or disk runs out.

Queues must be bounded to:

- Protect collector/ingester memory and disk.
- Keep recovery time predictable.
- Prevent one slow downstream from crashing other pipelines.
- Emit clear signals when processing capacity is insufficient.
- Bound the amount of data at risk during a single failure.
- Enable sizing and capacity planning.

Queues must be designed in the exact unit the component counts. Some queues count requests, some count batches, and some use item or byte sizers. Never assume `queue_size: 10000` means 10,000 spans. Check component documentation and measure actual request sizes.

A full queue differs from out-of-space storage. A full queue means the buffering component has no room for more items; out-of-space storage means the target backend cannot continue writing. Enlarging queues when storage is out of disk only shifts the failure to another component and can cause the collector to exhaust RAM/disk next.

## 4. Estimating Queue Capacity

Queues should be large enough to absorb defined bursts or brief outages while staying within resource limits. If arrival rate is \(\lambda\) units/second and processing rate is \(\mu\) units/second:

\[
\text{backlog growth} = \max(0,\lambda-\mu)
\]

When \(\lambda > \mu\), approximate time until the queue fills is:

\[
\text{time to full} =
\frac{\text{free queue capacity}}{\lambda-\mu}
\]

Once downstream recovers and \(\mu > \lambda\), approximate time to drain the backlog is:

\[
\text{drain time} =
\frac{\text{backlog}}{\mu-\lambda}
\]

These formulas assume steady rates. In practice, payload size, batching, retries, partition skew, and storage latency cause rates to fluctuate. Use them for initial estimates, then validate with benchmarks and metrics.

### Example Time-to-Full Calculation

Suppose a collector receives 12,000 spans/s while storage can write only 8,000 spans/s during overload. Backlog grows by 4,000 spans/s. If the queue holds capacity equivalent to 2.4 million spans:

~~~text
time_to_full = 2,400,000 / (12,000 - 8,000)
             = 600 seconds
             = 10 minutes
~~~

This number is meaningful only if the queue actually measures in spans. If the queue counts batches or requests, convert using average batch sizes and actual distributions. Identical request counts can consume vastly different capacities when span counts, events, and attributes vary.

### Estimating Memory

If a queue stores requests in RAM, rough estimate:

\[
\text{queue memory} \approx
\text{queued items} \times \text{average in-memory item size}
\]

You must also add memory for receivers, batch processors, retries, runtime, exporters, and other pipelines. Serialized payload size alone is insufficient to infer in-RAM object size; internal representations can be larger.

For reliable sizing, measure average and high-percentile item sizes, peak queued items, and RSS/heap as the queue grows, then set limits below the container OOM threshold while leaving runtime headroom.

## 5. Wait or Reject When the Queue Is Full?

Both strategies carry different trade-offs. Exact handling depends on receiver, exporter helper, protocol, and component configuration.

| Strategy | Behavior | Benefits | Risks |
|---|---|---|---|
| Wait (blocking/backpressure) | Holds processing until space opens or upstream slows down | Can preserve data if upstream waits and retries properly | Increases latency, holds connections/goroutines, and can trigger cascading timeouts |
| Reject | Returns error when unable to accept more data | Protects resources, surfaces errors early | Data lost if upstream lacks retries or retries expire |
| Intentional drop | Drops data per policy | Protects system under severe overload | Incomplete traces; requires clear metrics and policy |
| Spill to disk | Writes queue to disk to await sending | Absorbs longer outages than RAM queues | Requires disk capacity, I/O, and file management |

Not every component lets you choose directly between blocking and rejecting. Some queues error when full; some receivers propagate backpressure across requests; some processors refuse telemetry and rely on caller retries. Verify your running version's semantics instead of guessing from config names.

### When Should You Wait?

Waiting suits scenarios where downstream slows down only briefly, upstream can hold requests and handle retryable errors, timeouts are long enough, connections/workers are bounded, and backlogs can drain faster than new arrivals once downstream recovers.

Waiting is unsuitable if holding requests exhausts thread pools, connection pools, or memory. Requests can also hit deadlines in SDKs, gateways, or load balancers before the collector finishes.

### When Should You Reject?

Rejecting suits scenarios where availability must be protected, upstream uses retries with exponential backoff and jitter, callers can tolerate transient errors or have their own durable queues, and the system monitors/alerts on refused span counts.

Rejecting without retries or alerts merely turns overload into silent data loss. Exact response statuses depend on protocol and implementation; inspect OTLP exporter/client behavior and live logs.

## 6. Backpressure via OTLP and OpenTelemetry SDK

In an OTLP flow, applications send batches to the collector. When the collector cannot accept data, the receiver can return an error or hold requests open depending on the scenario. The SDK exporter can retry errors classified as retryable within configured limits.

Points that must align:

- Retries occur only when the SDK receives an error it treats as transient.
- Retries are bounded by time or attempt count; exceeding limits can drop batches.
- Exponential backoff and jitter prevent many applications from retrying in lockstep.
- RPC deadlines and gateway timeouts may be shorter than the retry window.
- If the collector returns success before data is durably written downstream, callers lose their chance to retry later failures.

An ACK from an OTLP receiver usually confirms only that the receiver/pipeline accepted the request per implementation semantics. Never automatically assume that ACK means traces were durably written to the backend. When multi-hop durability is needed, inspect queues, exporters, persistent storage, and each component's acknowledgement timing.

### Retries Must Be Bounded

Infinite retries can pin batches in memory forever, bloat queues, and prevent recovery from overload. Retries should define an initial interval, exponential backoff, maximum interval, maximum elapsed time, jitter, and metrics for retry counts/duration/expired batches. Specific values depend on SLAs, upstream timeouts, and storage recovery speed.

## 7. Limiting Memory with the Memory Limiter

The OpenTelemetry Collector includes a memory limiter processor in many distributions. This processor protects the process when memory nears its limit by temporarily refusing data so receivers/upstream can retry, and may also trigger garbage collection depending on implementation.

Illustrative configuration example:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1536
    spike_limit_mib: 256

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Field names and behavior must be verified per Collector/Jaeger v2 distribution version. The memory limiter is typically placed early to inspect data before subsequent processors allocate heavily.

The memory limiter is not a durable queue and does not replace container limits. It merely keeps the process within its memory budget and signals refusals per component semantics. If the SDK does not retry or retries expire, traces can still be lost.

If a Kubernetes container has a 2 GiB memory limit, do not set the memory limiter to exactly 2 GiB because the runtime, Go heap, exporters, queues, and other allocations also consume memory. Leave headroom and monitor RSS, heap, GC pauses, and OOM events.

## 8. Configuring Exporter Queues and Retries

The OpenTelemetry Collector exporter helper can provide sending queue and retry configuration. The following illustrates the concept:

~~~yaml
exporters:
  otlp/backend:
    endpoint: jaeger-ingester.observability.svc:4317
    sending_queue:
      enabled: true
      num_consumers: 10
      queue_size: 5000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m
~~~

This is a conceptual example. Exporter names, fields, `queue_size` units, defaults, and how queues integrate with persistent storage depend on component/version. Do not copy verbatim if your Jaeger v2 image lacks that exporter or schema.

### Queue Size Is Not Always Span Count

If the queue sizer counts requests, `queue_size: 5000` means 5,000 requests/batches as defined by the component. If the sizer counts items or bytes, the meaning changes. Check the queue sizer, whether an item corresponds to a request or batch, batch sizes, and whether the queue sits in RAM or persistent storage.

Increasing `num_consumers` adds parallelism when downstream has capacity. However, too many consumers generate heavy concurrent requests, overloading storage further. Increase gradually while observing exporter throughput, storage write latency, queue depth, and error rates.

Queues do not inherently guarantee span ordering. For traces requiring tail sampling or trace-level processing, check routing and separate semantics.

## 9. Persistent Queues: Retaining Data Across Restarts

In-memory queues are lost when a process restarts or a node fails. Some Collector exporters support persistent queues via a storage extension, such as a file-backed storage extension. This can preserve pending batches across controlled restarts.

Conceptual example:

~~~yaml
extensions:
  file_storage/queue:
    directory: /var/lib/otelcol/queue

exporters:
  otlp/backend:
    endpoint: jaeger-ingester.observability.svc:4317
    sending_queue:
      enabled: true
      storage: file_storage/queue

service:
  extensions: [file_storage/queue]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

This example relies on the exporter helper and file storage extension being present in your distribution. Verify schema and compatibility with the running version.

Persistent queues require a persistent volume with spare capacity, a filesystem with adequate IOPS, proper write permissions, disk space/error monitoring, data cleanup policies, and recovery testing after pod restarts.

A persistent queue does not mean exactly-once. If a process crashes between downstream writing successfully and the queue recording completion, batches may be resent. If disks/volumes are lost or fill up, data can still be lost.

## 10. Choosing In-Memory Queues, Persistent Disk, or Brokers

| Mechanism | Survives restarts | Absorption window | Cost and limitations |
|---|---|---|---|
| In-memory queue | Usually no | Short, bounded by memory | Fast, but competes with pipeline for RAM |
| Disk persistent queue | Can survive process restarts if volume remains | Longer than RAM, bounded by disk capacity | I/O, volumes, recovery, and duplicates |
| Kafka/broker | Yes, per replication and retention | Can be long per topic retention | Adds cluster, partitions, ACLs, and consumer lag |
| Direct storage backend | Stored data depends on backend durability | Not an upstream queue | Absorbs bursts poorly if write path bottlenecks |

Choose based on target outage survival duration, RPO goals, throughput, budget, and operational capacity. Durable queues still require capacity limits; disks and Kafka topics can also fill up.

## 11. Calculating Recovery and Backlog Drain Time

Once downstream recovers, processing rate must exceed new arrival rate for the backlog to shrink. Suppose the collector keeps receiving 8,000 spans/s; post-recovery storage handles 20,000 spans/s; backlog stands at 12 million spans:

~~~text
net_drain_rate = 20,000 - 8,000
               = 12,000 spans/s

drain_time = 12,000,000 / 12,000
           = 1,000 seconds
           ≈ 16 minutes 40 seconds
~~~

If storage handles at or below the new ingestion rate, backlogs never shrink. Perform controlled ingestion reduction, scale downstream capacity, or reject part of traffic per policy.

Never replay an entire backlog at maximum speed right as storage recovers. Replaying can trigger a second load wave and push the backend back into overload. Rate-limit consumer throughput or ramp up workers gradually based on metrics.

## 12. When Should Load Be Shed via Sampling?

Sampling is a policy for choosing which traces to keep, not a substitute for backpressure. Head sampling cuts data early; tail sampling can keep traces based on errors, latency, or attributes after the collector receives full spans.

During overload, adjusting sampling can lower ingestion rates, though consider:

- Overly aggressive sampling can drop rare error traces.
- Head sampling does not know the final outcome of a request when making its initial decision.
- Tail sampling requires buffers, memory, and trace-consistent routing.
- Changing sampling rates mid-incident can make observational data inconsistent.
- Sampling will not fix a misconfigured or unreachable storage backend.

If emergency load shedding is needed, apply an approved policy, prioritize retaining critical data when possible, log the change timestamp, and monitor impact. Never silently drop traces without metrics or alerts.

## 13. Observing Backpressure and Queue Saturation

Key metrics include:

| Group | Metrics to monitor | Meaning |
|---|---|---|
| Receiver | Accepted/refused spans, request rate | Is the collector able to receive data? |
| Memory | RSS, heap, GC, limiter refusals, OOM | Is the process nearing resource limits? |
| Queue | Queue size, capacity, enqueue failures | How much room remains to absorb data? |
| Exporter | Sent/failed requests, retries, send latency | Is downstream receiving data? |
| Storage | Write latency, rejected writes, disk/index pressure | Is the backend keeping up? |
| Broker (if any) | Consumer lag, bytes in/out, under-replicated partitions | Is the intermediate buffer bottlenecked? |
| End-to-end | Time from span creation to queryability | Are traces appearing quickly enough? |

Exact metric names vary by Collector version, exporter helper, Jaeger distribution, and backend. Verify live exposed metrics in your environment before building alerts.

Useful alert signals:

- Queue depth climbing steadily across multiple measurement windows.
- Queue utilization crossing alert thresholds.
- Export failures or retries spiking rapidly.
- Receiver refused spans climbing.
- Memory RSS approaching container limits.
- Storage write latency and rejected writes increasing.
- Persistent volumes or Kafka topics nearing full.
- End-to-end trace availability delay exceeding targets.

Brief queue depth spikes may simply be normal bursts. Alerts should combine upward trend, sustained duration, and drain rate to reduce false positives.

## 14. Diagnosing a Full Queue

| Symptom | Possible cause | What to check |
|---|---|---|
| Queue grows while storage is healthy | Low exporter concurrency, suboptimal batching or retries | Measure send latency, consumer count, and queue throughput |
| Queue grows alongside storage write latency | Backend overloaded or shard/volume bottleneck | Check storage CPU, disk, rejected writes, and indexing |
| Queue fills after broker outage | Retries last longer than queue capacity | Check broker health, retry window, and queue size |
| Rapid memory growth | Large RAM queue or growing item sizes | Measure item size, RSS, and batch size |
| Receiver refuses telemetry | Memory limiter or downstream backpressure | Compare receiver responses, limiter metrics, and SDK retries |
| Persistent queue full | Prolonged outage, small disk, or stalled consumers | Check disk, queue age, exporter errors, and storage |
| Adding replicas does not help | Bottleneck in partitions, storage, or network | Check consumer assignment and downstream throughput |
| Traces lost after timeouts | Retries expired or ACK occurred before durable write | Inspect protocols, ACK semantics, and every hop |

### Investigation Runbook

1. Identify when the queue began growing and which services/pipelines are affected.
2. Compare incoming data rate against successful exporter send rate.
3. Check downstream latency, errors, and health.
4. Inspect queue capacity, item sizes, and memory/disk headroom.
5. Verify retries remain active and check remaining retry budget.
6. Check receiver refused spans and errors returned to SDKs.
7. If a broker exists, inspect consumer lag and topic retention.
8. Estimate time to queue full and time to drain at current load.
9. Choose an action: shed load, scale consumer/downstream capacity, wait in a controlled manner, or reject per policy.
10. After recovery, verify sample trace IDs are queryable and inspect dropped/refused counts.

Never simply wipe a queue to make metrics return to normal. Deleting queues destroys pending evidence and makes trace-loss incidents harder to investigate.

## 15. Example Overload Policy Configuration

A production pipeline may combine a memory limiter, batching, exporter queue, and bounded retries. Illustrative structure:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1536
    spike_limit_mib: 256
  batch:
    timeout: 2s
    send_batch_size: 1024

exporters:
  otlp/backend:
    endpoint: jaeger-ingester.observability.svc:4317
    sending_queue:
      enabled: true
      num_consumers: 8
      queue_size: 4000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 20s
      max_elapsed_time: 3m

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

These values are only a starting point for discussion. Tune them to container limits, batch size, queue sizer, storage throughput, retry SLAs, and component versions. When the queue fills, actual behavior must be verified via load testing; never assume configuration automatically blocks or rejects as desired.

In a test environment, send traces at increasing rates, throttle downstream to build a backlog, observe queue/memory/retries/refused spans, restore storage, and measure drain speed. If a persistent queue is enabled, stop the collector while items are queued and verify recovery after restart. Reconcile sent trace IDs against queryable trace IDs.

Tests must use synthetic workloads in an isolated environment. Never induce overload in production just to test overflow behavior.

## 16. Kubernetes: Resource Limits and Graceful Shutdown

In Kubernetes, RAM queues count toward the container's memory limit; persistent queues reside on volumes mounted into the Pod. Align queue sizing with resource requests/limits.

Essential practices:

- Set memory requests/limits based on peak RSS under queue growth.
- Set ephemeral-storage limits if using temporary disk; prefer PVCs for persistent queues needing survival across restarts.
- Mount volumes to the right paths and grant write permissions to the process.
- Configure termination grace periods long enough for exporter flush/drain where supported.
- Use `preStop` or shutdown lifecycle hooks if supported by components.
- Avoid scaling down many collector/ingester replicas at once while queues hold large backlogs.
- Monitor Pod evictions, OOMKilled events, and volume pressure.
- Use PodDisruptionBudgets to limit simultaneous disruptions.

Graceful shutdown helps exporters flush queues before exit, though it does not guarantee full flushing if downstream stays broken or termination deadlines are too short. Persistent queues support recovery across restarts if volumes remain intact and data was durably written to disk.

CPU-only autoscaling can react slowly when bottlenecks lie in network or storage. Combine queue depth, consumer lag, and downstream throughput; also avoid scaling collectors too aggressively in ways that amplify load on storage.

## 17. Waiting/Rejecting Policies by Priority

Not all traces carry equal business value, yet any drop/priority policy must be designed upfront and observable.

| Data type | Goal | Possible handling approach |
|---|---|---|
| Error traces or critical requests | Preserve investigation evidence | Appropriate priority sampling policy and headroom buffers |
| Routine traces | Trend visibility | Target sampling rate and load caps |
| Test/dev telemetry | Avoid impacting production | Separate topics, pipelines, or quotas |
| Traffic exceeding tenant quotas | Protect fairness | Per-tenant rejection/quotas and owner alerts |

Never assume an exporter queue knows which traces are important. If prioritization is required, classify upfront via routing/pipelines or deliberate sampling policies. Tail sampling can keep error/slow traces, yet needs sufficient data, memory, and trace-ID routing.

## 18. Distinguishing Transient vs. Non-Retryable Errors

Retries help only when errors can self-recover. Network timeouts, temporarily unavailable brokers, or overloaded storage may be transient. Bad credentials, missing topics, incompatible schemas, or misconfigurations rarely resolve no matter how long you retry.

Classify accordingly:

- **Transient:** retry with backoff, time bounds, and monitoring.
- **Permanent/configuration:** fail fast, fix configuration/credentials/schemas.
- **Overload:** slow down, wait with bounds, or reject per policy.
- **Invalid data:** isolate/log errors per component capabilities; do not infinitely retry unprocessable payloads.

Retrying a configuration error for hours just fills queues and delays detection. Alert on permanent errors and distinguish them from transient errors in logs/metrics.

## 19. Common Mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Using unbounded queues | OOM or disk full | Set finite capacities and alerts |
| Enlarging queues without raising downstream throughput | Only delays time to full | Measure arrival rate and service rate |
| Infinite retries | Batches pin resources and queues stay jammed | Cap retry windows and classify errors |
| Treating OTLP ACK as durable storage write | Data can be lost downstream of ACK | Verify ACK semantics and durable queues |
| Treating queue size as span count | Mis-sizing when queue counts batches/requests | Check sizer and measure item sizes |
| Unbounded waiting | Pins connections/goroutines until timeout or exhaustion | Set deadlines and cap concurrency |
| Rejecting without SDK retries | Silent trace loss | Verify client retries and alert on refused spans |
| Putting persistent queue on ephemeral disk | Queue lost on Pod replacement | Use suitable volumes and test restarts |
| Scaling consumers past storage capacity | Overloads backend further | Scale to end-to-end path throughput |
| Deleting queues to clear alerts | Loses pending data | Investigate and drain backlogs safely |

## 20. Backpressure Design Checklist

Before putting a pipeline into production, confirm:

- Measured arrival rates and processing rates at peak.
- Every queue has explicit limits and units.
- Queue capacity covers target outages without exceeding memory/disk budgets.
- Headroom exists for batches, retries, and runtime allocations.
- Full-queue policy (wait, reject, or drop) is defined and tested.
- SDKs/clients retry only transient errors with proper backoff and deadlines.
- Retries have a maximum elapsed time or equivalent cap.
- Memory limiter is enabled and sized to container limits.
- Persistent queues use durable volumes with capacity monitoring.
- Kafka retention/consumer lag are accounted for if an intermediate broker exists.
- Storage throughput can drain post-outage backlogs.
- Metrics exist for queue depth, enqueue failures, retries, refused spans, and storage latency.
- Alerts fire before queues/disk/memory hit limits.
- Graceful shutdown and restarts have been tested in non-production environments.
- Runbooks detail how to shed load, scale, replay, and verify traces.

## 21. Key Principles to Remember

- Backpressure adapts ingestion speed to downstream capacity; queues absorb mismatches only for finite durations.
- Every queue needs clear bounds, units, and overflow policies.
- Waiting can preserve data if upstream waits and retries; waiting too long exhausts connections, goroutines, and memory.
- Rejecting protects resources, yet requires clear responses, proper retry/backoff, and alerting metrics.
- Memory limiters, batching, exporter queues, and persistent queues solve different problems; none replaces the others.
- Queue size is not automatically span count; inspect queue sizers and batch sizes.
- Persistent queues survive process restarts when volumes remain intact, yet do not guarantee exactly-once.
- Infinite retries can fill queues; separate transient, permanent, and overload errors.
- Sampling can shed load, yet is a data selection policy rather than a backpressure mechanism.
- Monitor input/output rates, queue depth, refused spans, retries, memory/disk, and storage latency.
- After downstream recovers, drain rate must exceed new arrival rate.
- Verify ACK, retry, and durability semantics for your exact Jaeger v2 distribution and component versions.

A resilient Jaeger v2 pipeline requires knowing exactly where data is held, how much queue capacity remains, and what happens when downstream falls behind. Size queues to rates and target outage durations, bound memory/disk, configure bounded retries, and test both waiting and rejection behaviors. When metrics expose backlogs, retries, and refused data at every stage, operations teams can protect collectors and storage while knowing precisely which traces were accepted, which are waiting, and which were not saved.
