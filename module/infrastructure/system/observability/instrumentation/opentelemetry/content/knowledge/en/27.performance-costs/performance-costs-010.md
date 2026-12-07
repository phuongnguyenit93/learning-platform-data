# Traffic Spikes and Telemetry Pipeline Self-Protection Mechanisms

Request traffic to a Java/Spring Boot application is not always steady. A flash sale, batch job, retry storm, or dependency outage can make trace, metric, and log volumes surge within minutes. If the telemetry pipeline lacks limits, queues can exhaust memory, the Collector can OOM, the backend can overload, or telemetry export can degrade the very application it is meant to protect.

A safe pipeline must absorb short bursts, cap resources under overload, and degrade predictably. Bounded queues, batching, time-bounded retries, persistent queues, sampling, and load shedding work together to absorb fluctuations. They cannot indefinitely sustain a data source whose arrival rate exceeds consumption capacity over long periods.

In the **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY** module, the Java/Spring Boot application emits telemetry, the Collector receives and processes it, and exporters send it to the backend. This article explains how to protect each stage of that flow during traffic spikes while preserving enough observability to operate the system.

## 1. Bursts Differ from Sustained Overload

A burst is a short-lived surge in traffic. Sustained overload occurs when incoming data continuously exceeds processing or export capacity.

| Scenario | Characteristics | Primary response |
|---|---|---|
| Short burst | Arrival rate spikes briefly then subsides | Batching, bounded queues, capacity headroom |
| Backend slow for minutes | Collector receives faster than exporter sends | Queues, bounded retries, persistent storage |
| Prolonged backend outage | Queue continues filling to its limit | Cap retry time, shed data deliberately, restore backend |
| Application retry storm | One request triggers multiple calls and spans | Control business retries, sampling, and rate control |
| Cardinality explosion | Series or index terms grow rapidly | Bound dimensions and strip unneeded attributes |
| Collector CPU/memory shortage | Processors cannot keep up with ingest | `memory_limiter`, batch tuning, scaling, and shedding |

Bursts can be absorbed when queues and resources are sized adequately. Enlarging queues only postpones exhaustion when load exceeds processing capacity over a long period. Therefore, distinguish smoothing a burst from lacking sustained capacity.

## 2. Arrival Rate, Service Rate, and Backlog Model

Let:

- \(\lambda\): incoming telemetry rate, in spans, records, or batches per second.
- \(\mu\): rate at which a stage can process and forward items.
- \(Q\): number of items waiting in the queue.

When \(\lambda \leq \mu\), queues stabilize after brief fluctuations. When \(\lambda > \mu\), the backlog grows at the rate difference:

\[
\Delta Q \approx (\lambda-\mu)\times \Delta t
\]

For example, if the Collector receives 12,000 spans/s while the exporter sends only 8,000 spans/s, in 60 seconds the backlog grows by roughly:

\[
(12{,}000-8{,}000)\times60=240{,}000\text{ spans}
\]

Once the arrival rate drops to 5,000 spans/s while the exporter keeps processing 8,000 spans/s, the queue drains by roughly 3,000 spans/s. Draining the 240,000-span backlog under those conditions takes about 80 seconds.

\[
\text{drain time}\approx\frac{Q}{\mu-\lambda}
\]

These equations are approximate models. Batch sizes, payload sizes, retries, multiple pipelines, and uneven processing times mean actual capacity must be measured under representative loads.

## 3. Potential Bottleneck Stages in the Telemetry Pipeline

Telemetry passes through multiple queues and processing points. Saturation at one stage can delay, reject, or drop data at an earlier stage.

~~~mermaid
flowchart LR
    APP[Spring Boot app] --> SDK[SDK batch processor queue]
    SDK --> RX[Collector receiver]
    RX --> PROC[Collector processors]
    PROC --> EQ[Exporter sending queue]
    EQ --> BE[Telemetry backend]
    BE --> STORE[Storage and index]
~~~

| Stage | Risk during burst | Protection mechanism |
|---|---|---|
| SDK/Agent | Queue full, slow export | Batch processor, queue limits, sampling |
| Network/receiver | Surge in connections, requests, or payloads | Connection limits, flow control, receiver capacity |
| Collector processors | CPU/memory spikes | `memory_limiter`, batching, processor bounds |
| Exporter queue | Slow or disconnected backend | Bounded sending queue, retries, persistent storage |
| Backend ingest | Ingest quota or index overload | Tenant quotas, rate limits, retention, and capacity |
| Storage/query | Slow indexing, compaction, or queries | Cardinality control, retention, tiering |

Do not monitor Collector CPU alone. A Collector with low CPU can still have a full exporter queue because the backend is rejecting data; conversely, high CPU can stem from transforms, tail sampling, or cardinality processing.

## 4. Protecting the Application with the SDK Batch Processor

Applications should not send each span synchronously on the request thread. `BatchSpanProcessor` groups spans and exports asynchronously, cutting exporter calls and keeping backend wait times off request latency.

The batch processor uses a bounded queue. When span creation outpaces export for long enough, the queue fills and new spans may be dropped. This is a resource-protection mechanism: a telemetry pipeline must not retain unbounded data inside the business application's heap.

In the OpenTelemetry Java SDK, common environment variables tuning `BatchSpanProcessor` include:

| Variable | Role |
|---|---|
| `OTEL_BSP_MAX_QUEUE_SIZE` | Caps spans waiting for export |
| `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` | Maximum spans per export batch |
| `OTEL_BSP_SCHEDULE_DELAY` | Wait interval before the next scheduled batch export |
| `OTEL_BSP_EXPORT_TIMEOUT` | Timeout for a single export attempt |

Property names and application vary by SDK/version. Consult documentation for your exact Java SDK or Java Agent version. Do not enlarge queues just to prevent drops in an unmeasured burst; oversized queues increase heap usage, GC pressure, and stale backlog time.

Larger batches raise throughput and reduce exporter calls, yet consume more memory and hold data longer. Smaller batches lower wait latency at the expense of higher network/export overhead. Tune queue size, batch size, and schedule delay together using benchmarks.

The Logs SDK has `BatchLogRecordProcessor` with its own queue and batch controls; do not mistakenly use `OTEL_BSP_*` span variables to configure the log processor. Metrics are typically exported periodically via `MetricReader`/`PeriodicExportingMetricReader`, so monitor export interval, timeout, and corresponding reader/exporter behavior. Each signal can have different buffering and failure semantics; verify against your running SDK and exporter.

In the Java SDK, common variables for log batching use the `OTEL_BLRP` prefix, while the periodic metric reader uses `OTEL_METRIC_EXPORT_INTERVAL` and `OTEL_METRIC_EXPORT_TIMEOUT`. Support depends on SDK/version and how the Java Agent configures signals.

Corresponding log batching variables typically include `OTEL_BLRP_MAX_QUEUE_SIZE`, `OTEL_BLRP_MAX_EXPORT_BATCH_SIZE`, `OTEL_BLRP_SCHEDULE_DELAY`, and `OTEL_BLRP_EXPORT_TIMEOUT`. Metric export interval/timeout settings control metric reading and export cadence; they are not per-span queue sizes. Do not apply identical values across all three signals if their loads and latency needs differ.

## 5. Sampling at the Application to Shed Load Early

Head sampling at the SDK/Agent decides on a trace at start time. When a trace is not selected, its spans skip the rest of the export pipeline. This provides the earliest load reduction for the Collector and backend.

Trace selection options include:

- Parent-based ratio sampling to preserve parent trace decisions.
- Keeping a representative fraction of normal traffic.
- Prioritizing specific high-diagnostic-value sources or operations when supported by policy and sampler.
- Using metrics to monitor overall behavior instead of trying to keep every trace.

A low sampling ratio shrinks stored traces but can miss rare errors or abnormal latencies. Because head samplers decide at trace start, they do not yet know whether a request will fail or breach an SLO. Weigh error investigation needs against cost when choosing ratios.

Head sampling lightens application and transmission load, yet does not replace bounded queues. Bursts can still raise sampled span counts, especially when request rates surge sharply.

## 6. Tail Sampling and Pre-Decision Cost

Tail sampling at the Collector decides whether to keep a trace after receiving enough data or once a wait window expires. It can keep error, slow, or diagnostically interesting traces, yet the Collector must ingest and retain trace state while waiting to decide.

During a burst:

- Concurrent trace counts climb, increasing tail sampler memory.
- Simultaneous span arrivals raise CPU and queue pressure.
- If spans of the same trace land on different Collectors, the sampler sees incomplete data.
- A longer `decision_wait` captures more spans at the cost of holding state longer.

Tail sampling shrinks data forwarded to the trace backend; it does not eliminate OTLP ingest and processing costs prior to the sampler. Combine upstream head sampling to trim baseline volume with tail sampling to selectively keep errors/slow traces if architecture and budget allow.

When scaling gateways running tail sampling, route spans by Trace ID or an equivalent mechanism so all spans of a trace land on the same sampler. Do not simply add replicas if doing so splits traces apart.

## 7. Bounded Queues and Backpressure

Every queue must have explicit bounds. Bounded queues protect memory, establish clear overload thresholds, and provide signals for capacity adjustments.

Backpressure causes an upstream stage to slow down or learn that downstream cannot accept more data. Depending on protocol and exporter, signals appear as flow control, rejected requests, or retryable export errors. Not all SDKs and receivers propagate backpressure all the way back to application request threads.

When a queue is full, behavior may include:

- Rejecting new batches.
- Returning errors so senders retry if errors are retryable.
- Dropping data when retries are exhausted or the SDK queue is full.
- Recording refused/dropped telemetry counts for alerting.

Never use unbounded queues. Unbounded queues turn bursts into delayed memory leaks; once memory limits are hit, the Collector or application can OOM and lose far more data.

## 8. Protecting the Collector with Memory Limiter

The `memory_limiter` processor monitors Collector memory and temporarily refuses data when configured thresholds are crossed. This gives the Collector breathing room to free memory instead of continuing to ingest until the process OOMs.

Common parameters:

| Parameter | Meaning |
|---|---|
| `check_interval` | Memory check cadence |
| `limit_mib` | Collector memory threshold |
| `spike_limit_mib` | Headroom margin for short spikes |

Illustrative configuration example:

This is a fragment of a Collector configuration; corresponding receivers and exporters must be declared in a complete configuration.

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1500
    spike_limit_mib: 300
  batch:
    timeout: 5s
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
~~~

Place `memory_limiter` early in the pipeline to shield downstream processors. Size limits together with container memory limits and memory reserved for runtime, queues, exporters, and other components. Never set `limit_mib` equal to the Pod memory limit; the Collector needs headroom to operate and react before the container is killed.

This example is not a default sizing recommendation for every workload. Pick values from container memory limits, payload sizes, pipeline count, and benchmarks for your deployed Collector version.

In `memory_limiter`, `limit_mib` is the configured hard limit; `spike_limit_mib` creates a buffer zone so the processor can react before hitting the limit. Keep container memory limits higher than expected Collector usage to leave room for runtime overhead and allocations outside what the limiter tracks. Verify exact semantics for your Collector version.

## 9. Batch Processor Smooths Traffic

The `batch` processor groups multiple telemetry records before forwarding. It lowers export call counts and improves network/backend efficiency when receivers handle many small requests.

Two commonly tuned parameters:

- `timeout`: maximum time to wait before flushing a batch.
- `send_batch_size`: item count threshold triggering batch dispatch; not always a hard upper cap.

Some versions also support `send_batch_max_size` to impose a hard maximum batch size. Check the schema for your exact Collector version.

Too small a batch raises export frequency and overhead. Too large a batch raises memory, wait latency, and payload size. During bursts, batching packs data into more efficient sends, yet does not increase the backend's sustained ingestion rate.

Place `memory_limiter` ahead of `batch` to constrain memory before the batch processor buffers more data. Processor order must be explicitly declared in each pipeline.

## 10. Bounded Exporter Sending Queues and Retries

The exporter queue decouples Collector processing speed from backend ingest speed. When the backend slows down briefly, the queue holds batches to send later. Retries handle transient errors such as timeouts or backend unavailability.

Retries must use backoff and time limits. Retrying indefinitely while the backend is down fills the queue and leaves no space for new data. An explicit policy is needed: buffer within bounds, reject upstream, or drop according to defined priorities.

Illustrative exporter helper configuration:

~~~yaml
exporters:
  otlp:
    endpoint: telemetry-backend.example.internal:4317
    tls:
      insecure: false
    sending_queue:
      enabled: true
      queue_size: 1000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m
~~~

This configuration is illustrative; capabilities and parameter names depend on the exporter, distribution, and Collector version. `queue_size` belongs to the exporter helper queue and should not be assumed to mean span count. Check units and component semantics before converting to capacity.

Do not enable infinite retries without a queue limit. Do not set `max_elapsed_time` longer than the window during which data retains diagnostic value if backend retention or SLAs dictate otherwise.

## 11. Persistent Queues Help Survive Restarts

In-memory queues lose data when a Collector process or pod restarts. A persistent queue can write pending export data to disk so exporting resumes after restart, if supported by the exporter and storage extension.

Illustrative example with the `file_storage` extension:

~~~yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

exporters:
  otlp:
    endpoint: telemetry-backend.example.internal:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true
      max_elapsed_time: 5m

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
~~~

Persistent queues require a durable volume mounted at the configured path. If a pod uses an ephemeral filesystem, the queue is still lost when the pod is replaced. Use a dedicated queue directory per replica unless the storage implementation explicitly supports sharing; never let multiple Collectors write to the same queue files arbitrarily.

Disk is not infinite. Monitor usage, IOPS, write errors, compaction, and backlog age. Set quotas or alerts before volumes fill up. Once disk is full, a persistent queue can no longer protect the exporter.

Persistent queues improve restart resilience, yet do not guarantee exactly-once delivery. Retries after failures can re-send data; backends and pipelines must tolerate appropriate delivery semantics.

## 12. Defining Policies for Queue Full Conditions

When queues fill, the system must choose behavior aligned with the value of each telemetry type:

| Signal | Typical priority | Degradation options to consider |
|---|---|---|
| Error or high-latency traces | High for incident investigation | Keep via sampling policy, route to priority pipeline |
| Normal successful traces | Medium | Lower head sampling ratio during overload |
| RED/SLO and health metrics | High | Keep critical metrics, trim unneeded dimensions |
| Detailed debug metrics | Lower | Lower collection frequency or drop secondary metrics |
| ERROR/WARN logs | High | Keep with bounds and guard against log storms |
| DEBUG/TRACE logs | Low in production | Disable or drop when exceeding budget |

The Collector does not automatically prioritize by severity or business value inside a single shared queue. When isolation is required, separate receivers/pipelines/exporters or destinations by policy. Explicitly define which queue serves which signal and how they share CPU, memory, and disk.

Do not silently drop all telemetry on overload without indicators. Record refused/dropped counts per signal and alert through an independent channel if possible.

## 13. Intentional Load Shedding

Load shedding drops lower-priority work when the system cannot process everything so critical parts stay protected. For telemetry, it can apply across multiple layers:

1. Lower head sampling ratios for normal traces.
2. Retain error traces or latency-threshold-breaching traces if the sampler supports it.
3. Temporarily disable debug instrumentation or trim event detail.
4. Strip unneeded attributes and high-cardinality dimensions.
5. Lower collection frequency of non-critical metrics.
6. Drop DEBUG/TRACE logs before dropping ERROR logs.
7. Cap oversized payloads or records per policy.

Load shedding must be tested beforehand. Turning on an untested policy mid-incident can accidentally wipe out essential evidence or create new Collector load.

Preserve a minimal telemetry baseline for system health: request rate, error rate, latency, queue occupancy, memory, exporter failures, and dropped/refused counts. When the telemetry pipeline itself is overloaded, these baseline signals show what is happening.

## 14. Retry Storms and Load Amplification Loops

Business application retries and exporter retries are two separate layers. When a dependency slows down, the application may retry requests; each attempt can emit additional spans and logs. Simultaneously, the Collector retries exports because the backend is slow. Both retry layers acting together can amplify load.

Example:

~~~mermaid
flowchart TD
    R[Dependency slow] --> A[Application retries]
    A --> T[More spans and logs]
    T --> C[Collector queues fill]
    C --> E[Exporter retries]
    E --> B[Backend still slow]
    B --> R
~~~

Curb amplification by:

- Using exponential backoff and jitter on business retries.
- Capping retry attempts and total retry duration.
- Applying circuit breakers or bulkheads on dependencies where appropriate.
- Avoiding logging full stack traces repeatedly on every attempt when unnecessary.
- Avoiding extra custom spans duplicating client instrumentation on individual attempts.
- Capping exporter retries and monitoring queue saturation.

Do not confuse telemetry exporter retries with business request retries. The two layers have different goals, timeouts, and consequences.

## 15. Splitting Pipelines So One Signal Cannot Starve Others

Traces, metrics, and logs have different data characteristics. Traces can scale with request rates and fan-out; logs can surge during exception loops; metrics typically have fewer records yet high cardinality can overload the backend.

Separating pipelines by signal or priority tier enables:

- Independent batch, queue, and exporter settings.
- Trace sampling without affecting metrics.
- Keeping ERROR logs while trimming DEBUG logs.
- Routing to different backends or tenants.
- Separate quotas and alerts per stream.

Separate pipelines do not create true isolation if all still share one queue, the same memory limit, or the same exporter destination. Define real resource boundaries and keep debug streams from consuming capacity reserved for operational signals.

## 16. Scaling the Collector Based on Bottlenecks

Collector gateways can scale horizontally when multiple replicas process independently. However, identify the bottleneck before adding replicas:

| Symptom | What to inspect |
|---|---|
| High CPU, queue not full | Add CPU or cut processor cost |
| High memory, many concurrent traces | Tune memory limits, sampling, or tail sampler capacity |
| Exporter queue growing, slow backend | Increase backend capacity or tune retries/queues |
| Receiver refusals rising | Check Collector capacity and upstream backpressure |
| Network saturated | Inspect payload sizes, compression, and topology |
| Disk queue growing continuously | Backend cannot keep up; fix throughput, do not just add disk |

Autoscaling only helps when downstream systems can absorb the additional throughput. Scaling out Collector replicas while the backend is already hitting ingest quotas can overload the backend further.

CPU is a useful signal, yet insufficient on its own. Combine CPU, memory, queue occupancy, exporter failures, receiver refusals, and throughput to make scaling decisions.

With tail sampling or stateful processors, scaling must maintain Trace-ID routing/affinity. Otherwise, traces fragment across replicas and sampling decisions become incomplete.

## 17. Kubernetes: Readiness, Shutdown, and Disruption

When running the Collector on Kubernetes, deployments need:

- Readiness probes so traffic arrives only when the Collector is ready.
- Liveness probes that are not overly sensitive, avoiding restart loops during brief backend slowdowns.
- Resource requests/limits aligned with benchmarks.
- Graceful termination long enough to flush batches and queues.
- Rolling updates keeping enough replicas available during pod replacement.
- `PodDisruptionBudget` when limiting simultaneous pod disruptions.
- Persistent volumes for queues if data must survive pod replacement.

Collector readiness should not depend entirely on the backend if the design relies on queuing and retrying during short backend outages. If probes mark every pod unready solely because the backend is slow, applications lose all receiver endpoints even while the Collector can still buffer within limits.

Conversely, readiness must not report healthy when the Collector cannot ingest data or memory is critically constrained. Tailor probes to Collector role: node agents near apps and central gateways may have different criteria.

Test graceful shutdown while queues hold data. Verify termination grace periods, flush timeouts, and persistent queue behavior for your Collector version.

## 18. Self-Monitoring the Telemetry Pipeline

The pipeline needs its own telemetry to detect when it is congested. Monitor at minimum:

- Receiver accepted and refused telemetry per signal.
- Exporter sent, failed, and retry counts.
- Sending queue size, capacity, and wait time.
- Collector process memory, CPU, and runtime health.
- Disk usage, disk I/O, and persistent queue errors.
- Batch size, export latency, and request failures.
- Backend ingest rate, quotas, and rejections.
- SDK dropped spans or exporter errors if exposed by applications.

The Collector exposes internal telemetry metrics and health endpoints depending on distribution/version. Metric names and export settings can vary; inspect the metrics endpoint of your exact build and confirm dashboards query metrics actually being emitted.

Do not send all self-telemetry exclusively through the very pipeline being monitored. When the Collector or backend overloads, the monitoring channel can go dark too. Maintain a minimal health check or independent infrastructure monitoring to detect down Collectors, pod OOMs, or full disks.

## 19. Alerting on Symptoms, Not CPU Alone

Alerts should reflect telemetry loss risk and application impact:

| Alert | Meaning |
|---|---|
| Queue occupancy rising continuously | Downstream cannot keep pace with arrival rate |
| Queue near capacity | Risk of dropping/refusing data |
| Receiver refusals rising | Collector is rejecting ingest |
| Sustained exporter failures | Backend or network is failing to accept data |
| SDK dropped spans rising | Application cannot export all spans |
| Collector memory near limit | Risk of continuous `memory_limiter` refusals or OOM |
| Persistent volume nearly full | Queue running out of storage |
| Backend ingest quota/rejections rising | Must cut volume or increase capacity |

Set thresholds based on baselines and duration. A brief queue spike can be normal if it drains quickly; a steadily growing queue or one failing to drain after a burst ends indicates insufficient throughput.

## 20. Testing Overload and Recovery

Do not wait for a production incident to learn how queues behave. Run controlled tests in staging:

1. Generate steady baseline load and record baseline metrics.
2. Step up request rates to simulate bursts.
3. Induce controlled fan-out or errors to simulate retry/log storms.
4. Throttle or briefly pause the backend.
5. Observe SDK queues, Collector memory, exporter queues, and refused/dropped counts.
6. Restore the backend and measure backlog drain time.
7. Restart a Collector replica while its queue holds data to test persistence and graceful shutdown.
8. Push load intentionally past capacity to confirm load shedding triggers.
9. Verify application request latency and error rates stay within acceptable bounds.
10. Repeat separately for traces, metrics, and logs to identify which signal creates the most pressure.

Define success criteria before testing: no OOMs, request SLOs protected, queues bounded, drops/refusals measured, acceptable backend drain time on recovery, and critical telemetry intact for investigation.

## 21. Runbook When the Telemetry Pipeline Is Overloaded

When queue or dropped telemetry alerts fire:

1. Identify the affected signal and pipeline: traces, metrics, or logs.
2. Compare arrival rate, export rate, and queue growth.
3. Check backend health, quotas, latency, and networking.
4. Check Collector CPU/memory, receiver refusals, and exporter failures.
5. If the backend is slow, maintain bounded retries and verify remaining queue headroom.
6. If the burst continues, apply pre-approved sampling or load shedding.
7. Trim DEBUG/TRACE logs or unneeded attributes before sacrificing ERROR/SLO signals.
8. Scale the Collector only if downstream can ingest additional data.
9. As the backend recovers, monitor drain rates and avoid triggering a new retry storm.
10. Post-incident, review dropped/refused counts and adjust capacity or policies.

Do not blindly raise queue sizes or timeouts during an incident. Doing so may merely delay exhaustion and make recovery harder to predict.

## 22. Balancing Data Durability and Cost

Every protection mechanism has a cost:

| Mechanism | Benefit | Cost/trade-off |
|---|---|---|
| SDK bounded queue | Protects app heap, absorbs short bursts | Can drop data when full |
| Head sampling | Cuts load early for app/network/Collector | Can miss rare error traces |
| Tail sampling | Keeps traces by final outcome | Uses memory/CPU and needs trace-aware routing |
| Collector batching | Reduces export call counts | Adds memory and wait latency |
| Exporter queue | Decouples ingest from backend throughput | Consumes memory or disk |
| Persistent queue | Survives restarts and short outages | Uses disk/IOPS, needs volume management |
| Retries | Recovers from transient errors | Can extend backlogs and spike recovery load |
| Load shedding | Protects pipeline and high-value signals | Drops lower-priority data per policy |
| Scale out | Increases processing throughput | Raises cost and fails if backend is the bottleneck |

No single configuration fits every system. Pick durability levels according to investigative value, tolerable outage duration, disk/memory budgets, and backend capacity. Error traces or SLO telemetry generally merit higher priority than reproducible debug data.

## 23. Checklist for Designing Self-Protection Mechanisms

1. Measure normal arrival rates, burst peaks, and export throughput per signal.
2. Enforce bounded queues across SDK, Collector, and exporters; never use unbounded queues.
3. Configure SDK batch processors and sampling appropriately to protect applications.
4. Place `memory_limiter` early in Collector pipelines and `batch` in the proper position.
5. Configure bounded exporter queues, retry backoff, and max elapsed time.
6. Use persistent queues when restart/outage survival is required and disk budget permits.
7. Separate pipelines or quotas when traces, metrics, and logs require priority isolation.
8. Keep tested load shedding ready for debug and low-value data.
9. Scale at the actual bottleneck and verify downstream capacity.
10. Ensure Trace-ID routing/affinity when using tail sampling or stateful processors.
11. Expose self-telemetry and maintain an independent monitoring channel.
12. Test overload, backend outages, restarts, and recovery in staging.

With **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, telemetry pipeline self-protection means capping rates and resources at every stage, absorbing bursts with queues/batching, recovering from transient errors with time-bounded retries, and intentionally shedding low-priority data when required. Head sampling sheds load early; tail sampling keeps valuable traces at the cost of capacity and proper routing; persistent queues survive certain restarts yet do not eliminate backlogs. Measuring queues, refused/dropped data, and backend throughput in overload tests protects Java/Spring Boot applications while retaining essential telemetry.
