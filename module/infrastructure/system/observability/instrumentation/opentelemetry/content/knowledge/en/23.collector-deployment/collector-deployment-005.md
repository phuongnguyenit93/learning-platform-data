# CPU, Memory, and Storage by Processing Type

OpenTelemetry Collector consumes resources differently depending on data type, ingest rate, and active components. The Prometheus receiver consumes CPU based on target count and scrape frequency; `filelog` consumes CPU for reading and parsing; `k8sattributes` maintains a metadata cache; `tail_sampling` holds trace state in memory; exporter queues require RAM or disk to absorb backend slowdowns. Therefore, Collector sizing must be based on the actual workload and deployed pipelines rather than picking a fixed CPU/RAM profile for every service.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications send traces, metrics, and logs to Collector for processing and exporting. This lesson guides estimating CPU, memory, and storage per receiver, processor, connector, and exporter group; distinguishing batch buffers, tail-sampling state, persistent sending queues, and filelog checkpoints; and translating measurements into resource requests/limits and a load-testing plan.

## 1. Start from the Workload, Not the Machine Specs

Before choosing CPU, RAM, or disk capacity, describe the volume of data Collector must process:

- Spans/second and average span size.
- Metric datapoints/second, number of time series, and number of attributes/labels.
- Log records/second, average size, and multiline log ratio.
- Number of Prometheus targets, scrape interval, and response size per scrape.
- Number of concurrent OTLP-sending applications/pods and open connections.
- Number of active pipelines, processors, connectors, and exporters.
- Traffic bursts, expected backend outage duration, and desired queue retention time.

For example, two Collectors both receiving 20,000 telemetry items/second can require vastly different resources. A pipeline that only receives OTLP and batches/exports is usually much lighter than a pipeline that parses JSON logs, looks up Kubernetes metadata, runs OTTL transforms, performs tail sampling, and generates span metrics.

### 1.1. Measuring Data Rate and Size

For each signal, record at minimum:

| Metric | Use in Sizing |
|---|---|
| Items/second | Estimate processing count and per-record overhead |
| Bytes/second | Estimate network throughput and storage backlog |
| Average item size | Estimate batch and queue size |
| Peak/average ratio | Determine headroom for bursts |
| Attribute/label cardinality | Estimate caches, aggregation state, and backend series |
| Export success rate | Determine queue growth rate when backends slow down |

Do not rely only on average throughput. A system with sharp bursts can fill queues or spike memory even when the per-minute average remains low. Measure peak hours, deploys/restarts, and backend error windows.

## 2. Three Resource Groups and How They Relate

| Resource | Driven By | Signs of Resource Exhaustion |
|---|---|---|
| CPU | Decode/encode, scraping, parsing, OTTL, sampling, compression, TLS | CPU throttling, rising processing latency, growing queues |
| RAM | In-flight batches, batch processor, tail sampling, caches, in-memory queues, runtime | Memory limiter refusing data, GC pressure, OOM/restarts |
| Disk | Persistent exporter queues, filelog checkpoints, source log files, temporary storage | Queue write failures, disk full, filelog re-reading or lost checkpoints |

The three resources can partially substitute for one another, but not completely. In-memory queues use RAM to absorb bursts; persistent queues offload part of the backlog to disk, requiring I/O and remaining bounded. Adding disk does not solve insufficient CPU, and adding RAM does not fix sustained low backend throughput.

## 3. CPU by Receiver Type

Receivers have different CPU costs depending on how they ingest and convert data.

| Receiver | CPU Cost Components | Factors Increasing Load |
|---|---|---|
| `otlp` | Protobuf decoding, gRPC/HTTP request handling, pdata creation, authentication | Client count, items/second, large payloads, TLS, attribute count |
| `prometheus` | Scrape scheduling, HTTP requests, exposition format parsing, sample conversion | Target count, short scrape intervals, large responses, many series |
| `filelog` | File reading, record splitting, JSON/regex parsing, multiline recombination | Bytes/second, line count, complex regexes, long stack traces |
| `hostmetrics` | Reading OS and device counters/metrics | Scraper count, scrape frequency, monitored filesystems/interfaces/processes |
| Other receivers | Protocol parsing and custom data conversion | Format, payload size, and source count |

### 3.1. OTLP Receiver

The OTLP receiver ingests telemetry from the Java agent, Spring Boot starter, or SDK. CPU depends on request rate, batch size, TLS, and attribute count in payloads. When many applications export on synchronized schedules, batches can arrive simultaneously and create bursts.

To reduce bursts:

- Configure SDK batch/export intervals appropriate to traffic.
- Use Collector agent/gateway topologies to distribute connections.
- Avoid sending unnecessary attributes or oversized log payloads.
- Monitor receiver accepted/refused counts and exporter queues to locate bottlenecks.

### 3.2. Prometheus Receiver

The Prometheus receiver actively scrapes targets. Estimate load by target count, scrape interval, response latency, and samples per scrape. Doubling targets or halving the interval from 30 seconds to 15 seconds can nearly double scrapes, though actual CPU also depends on response size and series count.

If many targets share the same scrape schedule, requests can cluster in time. Spread scrape intervals or use sharding to avoid load spikes. Do not shrink intervals arbitrarily, because overly frequent scraping increases load on both Collector and scraped applications.

### 3.3. Filelog Receiver

Filelog CPU depends on bytes read, record counts, and parser operators. JSON parsers typically have a different cost profile than regex parsers; complex regexes or multiline recombination can consume heavy CPU when logs are large or patterns are inefficient.

Best practices:

- Use structured JSON with one event per line when applications control the format.
- Avoid regexes with heavy backtracking.
- Include only files that actually need collection.
- Verify file rotation and multiline rules so parsers do not reprocess data excessively.
- Monitor parse errors and file read rates.

## 4. CPU by Processor and Connector Type

| Component | CPU Profile | Associated Memory |
|---|---|---|
| `memory_limiter` | Low, periodic checks | Tracks memory state; not a data store |
| `batch` | Low to moderate, depending on batch/flush count | Holds records waiting for size or timeout |
| `resource` / `attributes` | Generally low, metadata manipulation | Can add attributes and enlarge payloads |
| `filter` | Low to high depending on condition count and complexity | Usually little long-lived state |
| `transform` / OTTL | Depends on statements, functions, and conversion types | May allocate intermediate copies/values during processing |
| `k8sattributes` | Cache lookups and association processing | Pod/namespace/node metadata cache can grow large |
| `resourcedetection` | Mostly at startup or per detector | Stores discovered metadata |
| `tail_sampling` | Can be high due to trace lookup, policy evaluation, and eviction | Holds spans of undecided traces |
| `spanmetrics` | Scales with spans and dimension count | Holds aggregation state and histogram buckets |
| `servicegraph` | Depends on span count and edge relationships | Holds service/peer link state |

CPU/RAM numbers cannot be inferred from component names alone. Benchmark with real payloads, policies, cardinality, and the exact Collector version.

### 4.1. Enrichment and Transform

`resource`, `attributes`, and simple operations are generally cheaper than re-parsing payloads or running many OTTL statements. However, when a pipeline runs numerous rules, regexes, conversions, or data copies, cost grows with record count and expression complexity.

Run only necessary enrichment. If Kubernetes metadata is already attached at the agent, you do not necessarily need to repeat the same lookup at the gateway unless the gateway must validate or normalize data.

### 4.2. Kubernetes Attributes Cache

`k8sattributes` caches Kubernetes metadata to correlate telemetry with pods/workloads. Memory grows with the number of watched objects, namespace scope, and extracted metadata/labels. Broad RBAC and cluster-wide watching can make the cache much larger than namespace-scoped configs.

Narrow scope using namespace filters, extract only required metadata, and allowlist labels/annotations. Avoid extracting all labels when many values change frequently or do not serve queries.

### 4.3. Tail Sampling

Tail sampling keeps spans in memory until conditions are met to make a decision. RAM depends on concurrent trace count, spans per trace, span size, and `decision_wait`. Increasing `decision_wait` or incoming traces/second increases the number of traces held simultaneously.

Parameters like `decision_wait`, `num_traces`, and `expected_new_traces_per_sec` must be set from actual throughput. When capacity is exceeded, the processor may evict or drop trace state per version semantics; this affects sampling decisions and trace completeness.

Tail sampling also requires CPU to evaluate policies and look up traces. All spans of the same trace must be routed to the same sampling instance; scaling replicas without trace-aware routing fragments traces.

### 4.4. Spanmetrics and Servicegraph

Connectors generating metrics from traces hold state per dimension/edge. High cardinality inflates aggregation RAM and CPU. For example, adding `user.id`, `order.id`, or raw URLs as dimensions can create vast numbers of metric series and overload Collector and backends.

Use only dimensions with bounded value sets and operational meaning, such as HTTP method, route template, status class, or service name. Check series counts after enabling connectors and compare before and after adding dimensions.

## 5. CPU in Exporters and the Network Layer

Exporters also consume CPU:

- Protobuf encoding and payload conversion.
- TLS handshakes and data encryption.
- Compression if enabled.
- Retry/backoff and queue management.
- Connections to multiple backends or endpoints.

TLS/compression may increase CPU while reducing security risk or network bandwidth. Measure on real workloads before changing them. Do not disable TLS or certificate verification just to save CPU.

If Collector CPU is high while exporter throughput is low, inspect backend latency, retries, DNS/TLS, and queues. If CPU is low while queues grow, the bottleneck is likely the backend/network rather than Collector processing capacity.

## 6. Memory: Modeling Retained Data Regions

Collector RAM is not just batch size. Consider memory used by:

1. Go runtime, goroutines, network buffers, and component baselines.
2. Data currently being decoded by receivers and flowing through pipelines.
3. Batch processor buffers.
4. In-memory exporter queues.
5. Tail-sampling trace state.
6. Kubernetes/resource detection caches.
7. Spanmetrics/servicegraph aggregation state.
8. Temporary allocations during parsing, transforming, encoding, and exporting.

A high-level estimation model:

\[
M_{total} \approx M_{runtime} + M_{inflight} + M_{batch} + M_{queue} + M_{sampling} + M_{cache} + M_{aggregation} + M_{overhead}
\]

This is a mental model, not an exact predictive formula. Regions can share objects or allocate temporarily; measure peak memory under realistic load.

## 7. Batch Buffers and In-Flight Data

The batch processor holds data until flush conditions trigger. RAM depends on pipeline count, open batches, record counts, and record sizes. The three signals—traces, metrics, and logs—have separate batch processors, so do not look solely at one pipeline's `send_batch_size` to calculate total memory.

Example:

```yaml
processors:
  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048
```

`send_batch_size` is the trigger threshold to emit a batch, not a hard maximum cap. `send_batch_max_size` sets the upper bound when configured. Actual byte size also depends on attributes, bodies, and encoding.

Large batches can improve export efficiency but increase RAM and latency. Small batches flush frequently, raising request overhead. Choose based on payload size and latency targets, then measure queues and memory.

## 8. `memory_limiter` and Container Limits

`memory_limiter` helps Collector react to memory pressure by temporarily refusing data as it approaches thresholds. It does not replace container RAM limits and does not guarantee the process will never OOM.

Example:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1400
    spike_limit_mib: 300
```

If a container has a 2 GiB memory limit, do not set `limit_mib` to the full 2 GiB. Collector still needs memory for runtime, goroutines, buffers, queues, and allocations not accounted for identically by the processor. Leave headroom based on peak measurements; no single fixed reserve ratio fits every workload.

Place `memory_limiter` early in every pipeline. Monitor refused data, memory usage, GC, and OOM events. If the processor refuses data frequently, identify the root cause: bursts, oversized queues, tail sampling, caches, cardinality, or slow backends.

## 9. Exporter Queue: RAM or Persistent Disk?

The exporter sending queue holds batches when backends cannot accept them immediately. Queues can live in memory or use a storage extension if supported by the exporter/component.

| Queue Type | Primary Resource | Behavior on Restart |
|---|---|---|
| In-memory queue | RAM | Queue contents are usually lost when the process stops |
| Persistent queue | Disk I/O and volume capacity | Can resume from durably written data if storage and component support it |

Persistent queue example:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/queue

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true

service:
  extensions: [file_storage]
```

This example is a config skeleton; schemas and persistent queue support depend on exporter helpers and versions. Mount a durable volume, grant Collector write permissions, and set capacity alerts. Persistent queues are not infinite storage and do not guarantee exactly-once delivery.

### 9.1. Estimating Queue Capacity

An initial estimate for queue disk space:

\[
D_{queue} \approx R_{bytes/sec} \times T_{outage} \times F_{safety}
\]

Where:

- `R_bytes/sec` is the actual byte rate enqueued after processing/encoding.
- `T_outage` is the backend unavailability duration the system aims to absorb.
- `F_safety` is a safety factor for bursts, metadata, and payload variance.

For instance, if an exporter enqueues an average of 2 MB/s and must survive a 10-minute outage, raw data is roughly 1.2 GB before overhead and safety factors. This is only an estimate; measure actual queue rates on a real system and verify the storage extension's disk usage.

When a queue fills up, the exporter may reject batches or propagate backpressure upstream to receivers. Decide clearly on priorities: protecting applications, retaining telemetry longer, or bounding disk usage.

## 10. Filelog Checkpoints Differ from Durable Sending Queues

When using `filelog`, Collector stores offsets to track how far it has read in files. Checkpoint storage helps the receiver resume tracking files after restarts.

Checkpoints only save file read positions; they do not durably persist log contents already read but not yet exported successfully. The persistent exporter queue is what holds pending outbound batches when configured and supported.

| Storage State | What It Stores | If Storage Is Lost |
|---|---|---|
| Filelog checkpoint | Offset/identity of read files | May re-read or skip file portions depending on `start_at` and file state |
| Exporter persistent queue | Telemetry batches awaiting export | Unexported queued batches may be lost |
| Application log file | Source log contents | Logs may be lost if rotated/deleted before Collector reads them |

Do not conflate "persistent storage" across these three purposes. Define separate retention, volumes, and access permissions for source files, checkpoints, and exporter queues.

## 11. Storage for Filelog and Source Log Files

`filelog` reads files produced by applications or runtimes. Collector does not manage source file retention unless another system owns it. Source log space depends on bytes/second, retention duration, and compression/rotation.

Example source log capacity estimate:

\[
D_{logs} \approx R_{log-bytes/sec} \times T_{retention}
\]

If an app writes 500 KB/s and retains files for 24 hours, raw data is about 43.2 GB before overhead and compression. Verify whether Collector reads faster than peak write rates; otherwise, files may rotate/delete before being read.

Factors to consider:

- Average and peak log write rates.
- Rotation size/interval and number of retained files.
- Collector read/parse speed.
- Shared volume throughput and IOPS.
- Checkpoint durability.
- Old file deletion policies and potential Collector downtime.

## 12. Disk I/O and Contention

Persistent queues and `filelog` may share the same volume. `filelog` reads sequentially, whereas persistent queues can generate many small reads/writes depending on the storage implementation. When a volume is slow or has low IOPS, exporter queue latency rises and `filelog` reading can lag behind.

For heavy workloads:

- Separate volumes for source logs and persistent queues when contention occurs.
- Choose storage classes/volumes with adequate throughput and IOPS.
- Monitor disk utilization, latency, queue depth, and free filesystem space.
- Avoid placing queues on ephemeral filesystems if they must survive pod rescheduling/recreation.
- Check filesystem permissions and ownership inside containers.
- Alert before volumes fill up.

Do not look solely at GB capacity. A volume with plenty of free GB yet low IOPS can still slow Collector down and grow queues.

## 13. Sizing by Topology: Agent, Sidecar, and Gateway

| Topology | Workload | Resource Allocation Approach |
|---|---|---|
| Agent/DaemonSet | Ingests telemetry from node workloads, enriches host/Kubernetes metadata | Size by pods and throughput per node; avoid one agent serving too many namespaces/nodes |
| Sidecar | Processes telemetry for a single pod or application | Bound CPU/RAM per workload; multiply overhead across replica counts |
| Gateway | Ingests telemetry from many nodes/services, centralized sampling or routing | Size by total throughput, queues, tail-sampling state, and connection counts; scale horizontally with care |

Agents reduce network hops and can associate by pod connection IP, though total Collector instances grow with node count. Gateways reduce endpoint configuration in apps but centralize CPU, RAM, network, and queues. Sidecars isolate workloads better yet expand total cluster footprint.

If using tail sampling at the gateway, horizontal scaling requires trace-aware routing so spans of the same trace hit the same instance. CPU-only HPA may miss tail-sampling memory pressure or queue backlogs; consider multiple capacity signals.

## 14. Kubernetes Requests, Limits, and Replica Counts

`resources.requests` affects scheduling; `resources.limits` enforces container caps. Overly low CPU limits cause throttling, increasing latency and queues even when the node has spare CPU. Overly low memory limits cause OOMKills before pipelines can apply backpressure.

Example Deployment resource block:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "1Gi"
  limits:
    cpu: "2"
    memory: "2Gi"
```

These values are illustrative only, not a universal sizing recommendation. Load test and choose requests close to steady-state usage that must be guaranteed; limits need sufficient burst headroom while staying within cluster capacity.

Replica counts should not be chosen by CPU alone. Evaluate throughput per replica, memory per replica, queue utilization, tail-sampling state, connection counts, and routing behavior. When scaling gateways, verify exporter endpoints, load balancing, and tail-sampling semantics remain intact.

## 15. Monitoring Resources and Bottlenecks

Monitor Collector internal telemetry alongside platform metrics. Metric names may vary by version, but monitor these signal groups:

| Group | What to Observe | Signs Requiring Investigation |
|---|---|---|
| CPU | Usage, throttling, per-core saturation | Queues growing alongside CPU throttling or processor latency |
| Memory | RSS/working set, Go heap, GC, OOM | `memory_limiter` refusals, rising heap, restarts |
| Receiver | Accepted/refused items, scrape errors, parse errors | Ingest rate below producer rate or targets DOWN |
| Processor | Dropped items, processing errors, tail-sampling traces in memory | Filter/OTTL errors or sampling capacity hitting thresholds |
| Exporter | Send failures, retries, queue size/capacity | Continuously growing queues, backend unable to keep up |
| Disk | Free space, IOPS, latency, write errors | Slow persistent queues or write failures |
| Pipeline | Throughput and end-to-end delay | Growing backlogs or delayed data arrival at backends |

The health endpoint only reports process/extension status as configured; it does not prove exporters are error-free or queues still have capacity.

## 16. Capacity Planning Workflow

A repeatable sizing workflow:

1. Measure trace, metric, and log throughput during normal and peak hours.
2. Measure average payload size, attribute counts, metric series, and log parsing complexity.
3. List components actually enabled in each pipeline.
4. Estimate CPU per receiver, processor, connector, TLS/compression, and exporter.
5. Estimate RAM for runtime, in-flight data, batches, queues, tail sampling, caches, and aggregation state.
6. Estimate disk for persistent queues, filelog checkpoints, and source logs under separate retentions.
7. Choose agent/sidecar/gateway topology and initial replica counts.
8. Configure memory limiter, batching, queues, and storage matching container/volume limits.
9. Load test with realistic payloads, bursts, backend slowdowns, and restarts.
10. Increase load until identifying the CPU, RAM, disk, network, or backend bottleneck.
11. Set alerts for queue growth, refused/dropped data, memory, CPU throttling, and disk usage.
12. Re-size after adding processors, dimensions, signals, or additional applications.

## 17. Essential Load-Testing Scenarios

| Scenario | What to Confirm |
|---|---|
| Baseline traffic | CPU/RAM stable and queues do not grow continuously |
| Peak burst | Batches and queues absorb bursts without breaching memory/disk budgets |
| Slow or briefly unavailable backend | Retries/queues operate and backlogs drain after recovery |
| Extended backend outage | Queue capacity and full-queue behavior are well understood |
| Slow Kubernetes API | `k8sattributes` cache/API errors do not crash pipelines |
| Tail sampling enabled | RAM for retained traces fits within capacity |
| Cardinality spike | `spanmetrics`/`servicegraph` state/series do not exceed limits |
| Collector restart | Persistent queues/checkpoints recover as designed |
| File rotation | `filelog` neither drops nor unexpectedly duplicates lines |
| Replica scaling | Throughput increases and trace-aware routing stays accurate |

Testing should use representative data with safe boundaries. Do not trigger OOMs or fill production disks to discover capacity limits.

## 18. Example Collector Config with Resource Limits and Queues

The following example illustrates a traces/metrics/logs pipeline with a memory limiter, batching, and a persistent exporter queue:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/queue

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1400
    spike_limit_mib: 300
  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

This is a framework for discussing capacity, not a complete production config. Verify exporter persistent queue support, matching storage extension version, backend TLS/authentication, volume mounts, and write permissions. `limit_mib` must sit low enough below container memory limits to leave headroom for runtime and overhead; batch/queue values require benchmarking with real payloads.

## 19. Key Takeaways

- Sizing depends on throughput, payload size, bursts, cardinality, and actually enabled components.
- OTLP decoding, Prometheus scraping, filelog parsing, OTTL, TLS, and compression have distinct CPU profiles.
- Tail sampling, Kubernetes caches, batching, in-memory queues, and spanmetrics aggregation are key RAM consumers.
- `memory_limiter` creates backpressure but does not replace container memory limits or guarantee zero OOMs.
- Batch buffers and in-memory queues are lost on process stop; persistent queues require disk and a storage extension.
- Filelog checkpoints store only file read offsets; they differ from persistent exporter queues and source log contents.
- Estimate disk queues from bytes/second multiplied by outage duration, then add overhead/headroom and verify empirically.
- Both disk capacity and IOPS/latency matter; full volumes can stop queues from writing.
- Agents, sidecars, and gateways have distinct footprints and scaling behaviors; tail sampling requires trace-aware routing.
- Requests/limits must be grounded in load tests, CPU throttling, peak memory, queue, and disk telemetry.
- Track refused/dropped data, exporter retries, queue growth, memory, CPU, and disk to locate bottlenecks.
- Re-size after adding processors, connectors, signals, or high-cardinality dimensions.
