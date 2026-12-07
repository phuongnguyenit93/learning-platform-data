# Defining Acceptable Data Loss Per Signal

OpenTelemetry collects traces, metrics, and logs to explain the behavior of Java/Spring Boot applications. These three signals serve different purposes, so acceptable data-loss tolerances differ as well. A missing trace can hinder investigating a single request; a gap in metrics can mask an SLO breach; a missing error log can make incident root-cause analysis difficult. For audit logs or security evidence, retention requirements can be even stricter than ordinary operational telemetry.

Do not apply the same retry, queue, and storage policy to every signal without evaluating the impact. First define which data truly must be kept, the maximum acceptable loss, target recovery time, and corresponding resource cost. Only then choose sampling, batching, sending queues, persistent storage, retries, and backend retention for each pipeline.

## What Does Data Loss Mean?

In a telemetry pipeline, data loss can occur at many points:

- The application fails to generate telemetry because instrumentation is disabled, sampling drops it, or code bypasses instrumented APIs.
- The SDK queue fills up or the application process stops before exporting.
- The OTLP connection to the Collector breaks and the client exceeds its retry duration.
- The Collector refuses data due to memory pressure, a full queue, or an invalid payload.
- The Collector restarts when its queue resides only in RAM.
- The exporter fails to deliver data to the backend before the retry window expires.
- The backend receives data but drops it due to quotas, retention, schema, or ingest limits.
- Data is written yet cannot be queried due to indexing, tenant, or access-permission errors.

Therefore, the question "how much telemetry loss is acceptable?" requires specifying the measurement boundary. You can measure from application recording to Collector receipt, from Collector to backend, or from backend acknowledgement to queryable visibility. Each segment can have its own policy and protections.

## Defining RPO and RTO for Telemetry

RPO (Recovery Point Objective) describes the maximum amount of data or time window of data that can be lost after an incident. For telemetry, RPO can be expressed by duration, percentage, or record count:

- Time-based RPO: how many seconds/minutes of telemetry loss is acceptable at most.
- Rate-based RPO: what maximum percentage of records can be lost within a window.
- Data-type RPO: accepting loss of debug/info logs while requiring retention of error logs or SLO metrics.

RTO (Recovery Time Objective) is the target time for the pipeline to return to normal processing. A queue might retain all data through an outage yet still fail requirements if it takes hours to drain the backlog after backend recovery.

When setting targets, answer:

1. Which signals must be preserved, and for what operational purpose?
2. Does losing data over a short interval impact alerts, investigations, or compliance?
3. Can the data be reconstructed from another source?
4. What is the maximum outage duration that must be tolerated?
5. After recovery, how quickly must the pipeline clear the backlog?
6. What are the RAM, disk, network, and backend costs for that protection level?

Telemetry RPO/RTO does not automatically match business data RPO/RTO. Operational traces, metrics, and logs are observational data; they should not substitute for database transactions, audit ledgers, or event stores carrying durability commitments.

## Differing Criticality Across Traces, Metrics, and Logs

| Signal | Primary value | Impact of loss | Typical policies to consider |
|---|---|---|---|
| Traces | Follow a request across services and pinpoint slow/failing dependencies. | Missing diagnostic context for some requests; sampling can leave traces incomplete. | Intentional sampling, prioritizing error/slow traces, budgeted queues and retries. |
| Metrics | Track trends, SLI/SLO, rate, errors, and saturation. | Creates gaps in charts; can miss SLO breaches or alerts. | Prioritize essential metrics, stable collection/export, and cardinality limits. |
| Logs | Record events, errors, and detailed diagnostic context. | Loss of evidence on errors or actions; impact depends on severity and log type. | Prioritize error/security logs; filter debug/info by load and retention policy. |

No single default loss rate fits all systems. An internal experimental service can tolerate losing far more debug traces than a payment system handling active incidents. A metric powering SLO calculations needs a stricter policy than a purely informational metric. An audit log may need a dedicated durable store rather than relying on an in-memory Collector queue.

## Signal-Specific Policies for Traces

Traces typically have high volume and are generated per request. Sampling controls volume, yet sampling means intentionally not keeping a fraction of traces. Distinguish intentional drops from unintentional data loss caused by full queues or export errors.

### Choosing Sampling Around Investigation Goals

- Head sampling decides early whether to keep a trace, typically based on probability or attributes available at start time. It cuts spans to send, but can drop a trace before knowing whether the request failed or ran slowly.
- Tail sampling decides after the Collector has received enough spans within a wait window. It can prioritize error or slow traces, but requires state, memory, and routing so all spans of a trace reach the same Collector instance.
- No sampling keeps more data, but raises ingest, queue, storage, and query costs.

A policy might keep a small ratio of normal traces while retaining traces with errors or latency above threshold. Exact ratios must fit traffic volume, investigation SLOs, and backend budget; do not pick arbitrary numbers and treat them as a guarantee that every error has a trace.

### Completeness of a Trace

A trace can miss spans even when other spans are sent. For instance, the root span is kept while a client span is dropped by queue overflow, or one service uses a different sampler than others. During investigations, incomplete traces can distort latency breakdowns and parent-child relationships.

To reduce this:

- Use consistent sampling policies across services participating in the same trace.
- Propagate trace context across HTTP, messaging, and async boundaries.
- With tail sampling, route by Trace ID so spans of the same trace land on the same Collector instance.
- Monitor refused spans, exporter failures, and sampling decisions.
- Do not assume an exported trace guarantees every span in the request was preserved.

### When Do Traces Need Higher Protection?

Raise trace protection when they support severe incident investigations, payment requests, or rare hard-to-reproduce flows. You can use error/latency-biased samplers, separate trace-backend queues, or dedicated pipelines with matching retention policies. Weigh cost and privacy because spans can carry sensitive attributes.

## Signal-Specific Policies for Metrics

Metrics commonly power SLI/SLO tracking and alerting. A brief gap makes dashboards harder to read; sustained loss within an evaluation window can prevent alerts from firing on breaches. Identify which metrics are essential and which merely aid analysis.

### Classifying Metrics by Purpose

| Metric group | Examples | Priority level |
|---|---|---|
| SLI/SLO | Request rate, error rate, latency, availability. | High; requires stable collection and export. |
| Saturation | CPU, memory, queue depth, connection pools. | High when used to alert on resource exhaustion. |
| Business operations | Successful orders, failed payments. | Aligned with criticality of operational decisions. |
| Diagnostic metrics | Cache hit ratio, retry counts, per-dependency breakdown. | Medium or high depending on reproducibility. |
| Debug/temporary | Experimental or dev-only metrics. | Can be deprioritized under resource pressure. |

Metrics are usually aggregated over time. Losing one measurement point does not necessarily mean losing all data for that interval; the impact depends on temporality, aggregation, collection interval, and backend storage behavior. With cumulative counters, a skipped collection cycle may still be reflected in the next read if the process and SDK kept state. With delta temporality or process restarts, lost data may be unrecoverable. Check actual temporality and reader/exporter behavior before assessing RPO.

### Protecting Essential Metrics

- Separate SLO metrics from less critical diagnostic metrics if different export policies are needed.
- Avoid sampling metrics in ways that distort counters or histograms.
- Control cardinality so sudden series explosions do not overwhelm queues and backends.
- Monitor collection/export failures and data gaps.
- Consider independent scrape or metric pipelines for sources requiring high reliability.
- If numbers feed financial settlement or audits, store the source of truth in a business system; metrics are aggregated observations.

Metrics cannot be fully recovered by retries if points were dropped before the reader collected them or the process lost state. Retries only help data still existing inside the pipeline.

## Signal-Specific Policies for Logs

Logs vary in importance by severity and purpose. Debug logs can often be throttled or dropped under overload; error logs and security events may require higher priority. However, operational logs are not automatically audit records with storage guarantees.

### Classifying Logs

| Log type | Examples | Reference policy |
|---|---|---|
| DEBUG | Transformation details, cache lookups, dev data. | Disable or sample under high load; short retention in test envs. |
| INFO | Request lifecycle, periodic jobs, processing states. | Filter by module or volume; retain per operational needs. |
| WARN | Retries, fallbacks, dependency degradation. | Prioritize above INFO as an early indicator of incidents. |
| ERROR | Failed requests, exceptions, unavailable dependencies. | Prioritize retention and monitor dropped records. |
| SECURITY/AUDIT | Logins, permission changes, admin actions. | Define strict integrity, storage, and access requirements; use a dedicated audit pipeline when needed. |

When a log queue fills, dropping debug/info can make more sense than stalling the entire pipeline. If filtering by severity, verify the actual processor and config preserve severity fields properly. Do not delete error logs simply to cut volume if they are critical for incident response.

If audit logs must be preserved completely, send them to an audit system with durable writes, access controls, and proper retention. The OpenTelemetry Collector can forward logs, yet queues and retries do not turn it into an immutable audit store or provide exactly-once guarantees.

## Building a Data-Loss Acceptance Matrix

The following matrix is a template for teams to complete for their specific system, not default values:

| Signal/group | Priority | Acceptable data loss | Protection mechanism | Post-incident check |
|---|---|---|---|---|
| Normal traces | Medium | Per approved sampling policy. | Head sampling, batching, bounded retries. | Sampling rate, refused spans, export failures. |
| Error/slow traces | High | Lower than normal traces. | Tail sampling/error priority, queue, and trace affinity. | Ratio of error traces with complete spans. |
| SLO metrics | Very high | Gaps must stay within SLO window bounds. | Stable collection, right-sized queue, backend capacity. | Missing points, scrape/export gaps, alert coverage. |
| Diagnostic metrics | Medium | Short-term loss tolerable. | Batching, retries, and cardinality control. | Export errors and gaps. |
| DEBUG/INFO logs | Low to medium | Can filter/drop under overload per policy. | Severity filtering, bounded queue. | Dropped records by severity. |
| WARN/ERROR logs | High | Low; requires dedicated monitoring. | Sized queue, retries, persistent storage when needed. | Rejected/dropped logs and backend ingest. |
| Audit/security records | Per compliance controls | Do not use standard telemetry loss levels as baseline. | Dedicated durable audit system, access controls, integrity verification. | Reconciliation against source of truth and audit trail. |

Replace qualitative descriptions with concrete RPO/RTO numbers after measuring traffic and aligning with service owners. If a single pipeline mixes high- and low-priority data, consider splitting pipelines or exporters so one group does not starve the other's queue.

## Choosing Protection Mechanisms by RPO Level

### Sampling and Filtering

Sampling reduces telemetry right at the source or in the Collector. This is an intentional drop policy, not a recovery mechanism. Apply it only after deciding which data can be omitted. For traces, sampling is often beneficial; for SLO metrics, sampling can skew measurements; for logs, severity/module filtering may make sense once approved.

### Batching and Sending Queues

Batching groups multiple telemetry items into export requests. Sending queues hold requests awaiting exporter workers. Queues absorb short outages, though capacity must be sized by request rate, payload size, and outage duration.

In-RAM queues can lose data when the Collector restarts or is OOMKilled. Persistent-storage queues such as file storage can recover across restarts if volumes and storage extensions stay intact, yet still face disk limits and filesystem risks.

On the Java/Spring Boot side, `BatchSpanProcessor` and `BatchLogRecordProcessor` also have their own queues/batches before the SDK exports OTLP. Example:

~~~java
BatchSpanProcessor spanProcessor = BatchSpanProcessor.builder(spanExporter)
        .setMaxQueueSize(4096)
        .setMaxExportBatchSize(512)
        .setScheduleDelay(Duration.ofSeconds(1))
        .setExporterTimeout(Duration.ofSeconds(10))
        .build();
~~~

The SDK queue lives inside the application process and is normally in memory; it is not the Collector's persistent queue. If the SDK queue fills up or the JVM stops before exporting, data can be lost before the Collector ever sees it. Check queues/drops at both ends instead of only enlarging the Collector's sending queue.

### Retries and Backpressure

Retries with exponential backoff handle transient errors like network resets or temporarily unavailable backends. Retries need a time limit; auth errors, wrong endpoints, or invalid payloads must be fixed rather than retried forever. When queues fill, exporters/receivers can refuse or block depending on component/version; verify actual behavior.

Backpressure can push load back upstream, yet if the SDK does not retry, the upstream queue is already full, or the application is stopped, data can still be lost. Do not assume Collector retries can recover spans/logs already dropped before reaching the Collector.

### Persistent Storage

Persistent queues help when RPO requires queued export data to survive restarts. Configure the storage extension, mount a persistent volume, provision disk space, permissions, and test recovery. Persistent queues do not guarantee exactly-once; responses can be lost after the backend received data, leading to retries and possible duplicate records.

Example OTLP exporter configuration using file storage:

~~~yaml
extensions:
  file_storage/exports:
    directory: /var/lib/otelcol/export-queue

exporters:
  otlp/traces:
    endpoint: traces-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage/exports
      queue_size: 10000
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  extensions: [file_storage/exports]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
~~~

The exporter references the storage extension using the exact ID `file_storage/exports`, and the extension must be enabled under `service.extensions`. In Kubernetes, mount `/var/lib/otelcol/export-queue` on a persistent volume and give each Collector replica isolated storage unless the component supports concurrent sharing. Check your Collector version's docs as storage and exporter-helper options differ across distributions.

## Example: Splitting Pipelines by Priority

The example below illustrates splitting logs of different priorities into two Collector pipelines. Actual configurations must be adapted to your Collector version, receivers/exporters, and severity representation:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1500
    spike_limit_mib: 300
  batch:
    send_batch_size: 1024
    timeout: 5s
  filter/drop_debug:
    logs:
      log_record:
        - 'severity_number < SEVERITY_NUMBER_INFO'

exporters:
  otlp/logs_primary:
    endpoint: logs-primary:4317
    sending_queue:
      enabled: true
      queue_size: 5000
      num_consumers: 8
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

  otlp/logs_secondary:
    endpoint: logs-secondary:4317
    sending_queue:
      enabled: true
      queue_size: 1000
      num_consumers: 2
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 20s
      max_elapsed_time: 120s

service:
  pipelines:
    logs/primary:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs_primary]
    logs/secondary:
      receivers: [otlp]
      processors: [memory_limiter, filter/drop_debug, batch]
      exporters: [otlp/logs_secondary]
~~~

This is a structural example illustrating priority-based policies. Do not copy it verbatim without verifying filter semantics and how multiple pipelines referencing the same receiver behave in your running version. When one receiver feeds two independent pipelines, understand how data fans out; otherwise, use a connector or routing processor per supported configuration to split flows explicitly. Do not send the same log record to two backends just to apply two different policies.

## Sizing Queues by RPO

To keep a queue resilient through an outage window, estimate target request slots:

\[
Q \approx R \times T \times S
\]

Where:

- \(Q\): target request slots.
- \(R\): export requests per second.
- \(T\): outage duration to absorb.
- \(S\): safety factor for bursts and load fluctuations.

Then convert to bytes using measured average payload size and overhead. Calculate separately per exporter and per signal since request sizes differ across traces, metrics, and logs.

Beyond capacity, calculate drain time. If the backend recovers yet export throughput equals or trails new request rate, the queue will not shrink. RTO is then missed even if the queue never overflowed.

## Monitoring Data Loss Per Signal

The Collector and SDK expose internal telemetry for receivers, processors, exporter queues, and export failures. Metric names vary by version, so verify your running binary's internal telemetry before building dashboards.

Monitor at minimum:

- Receiver accepted/refused by traces, metrics, and logs.
- Processor dropped/refused by signal and reason.
- Exporter queue size/capacity per exporter.
- Enqueue failures and send failures per signal.
- Retry counts, export latency, and drain time.
- Persistent queue disk usage, write errors, and volume health.
- Application-side SDK batch queue/drops if exposed by corresponding metrics.
- Backend ingest, rejected records, quotas, and queryable data.

Do not monitor only total record counts. Break dashboards down by signal, service, exporter, and priority to see which data groups are being lost. When DEBUG logs are filtered by policy, distinguish intentionally filtered records from ERROR records dropped due to full queues.

## Policy Definition Process

1. Inventory emitted traces, metrics, and logs; classify by purpose and priority.
2. Define RPO/RTO for each signal group and designate approving owners.
3. Measure export request rate, payload size, bursts, outage history, and backend throughput.
4. Select appropriate sampling/filtering; split pipelines when priorities diverge.
5. Size batches, queues, retry windows, persistent storage, and memory/disk budgets.
6. Define full-queue behavior: reject, block, or drop; verify upstream retry capability.
7. Build dashboards/alerts per signal and exporter.
8. Test backend outages, Collector restarts, queue overflows, disk full, and recovery.
9. Reconcile data at the Collector/backend post-test to measure actual loss.
10. Review policies when volume, SLOs, backends, or compliance requirements change.

## Testing Data Loss Scenarios

In staging, run controlled scenarios:

- Stop the backend for the chosen window to verify queues and retries.
- Restart the Collector with RAM vs. persistent queues to compare recovery.
- Fill queues to check enqueue failures, backpressure, and dropped telemetry.
- Burst DEBUG/INFO logs and verify filtering policies spare ERROR logs.
- Increase trace load and verify sampling preserves error/slow traces per policy.
- Interrupt the Collector during metric exports to observe gaps by temporality.
- Nearly fill volumes to check alerts and storage behavior.
- Restore the backend and measure backlog drain time.

Do not run loss-inducing tests in production without an approved plan. Record input load, accepted/refused/dropped counts, queue capacity, disk usage, and data actually queryable in the backend.

## Common Design Mistakes

| Mistake | Consequence | Action |
|---|---|---|
| One queue policy for all three signals without classification | Log bursts can starve resources needed for traces or metrics. | Separate exporters/pipelines and size capacity by priority. |
| Sampling SLO metrics like traces | Skews rates, error ratios, or histograms. | Preserve metric semantics; trim cardinality or adjust collection intentionally. |
| Treating operational logs as audit storage | Evidence can be lost on full queues or restarts. | Use a dedicated durable audit pipeline if zero-loss is required. |
| Treating RAM queues as persistent | Restarts/OOMs wipe backlog. | Use persistent storage and test recovery when RPO demands it. |
| Unlimited retries | Old requests clog queues, grow backlog, and delay recovery. | Set explicit retry windows, backoff, and capacity. |
| Monitoring only total queue | Blind to which signal is dropping. | Dashboard by signal, exporter, and priority. |
| Measuring only Collector-received data | Misses export errors or backend rejections. | Reconcile accepted, sent, rejected, and queryable data. |
| Using telemetry as business source of truth | Sampling/drops leave incomplete numbers. | Reconcile against databases, event ledgers, or audit systems. |

## Decision Checklist

- Classified traces, metrics, and logs by purpose and priority.
- Defined RPO/RTO for each signal or data group.
- Distinguished intentional sampling from unintentional data loss.
- Measured request rate, payload size, bursts, and backend throughput.
- Sized queues by outage duration and RAM/disk budget.
- Selected in-memory vs. persistent queues per restart-recovery needs.
- Aligned retry windows and backpressure with upstream capabilities.
- Separated pipelines/exporters when priorities differ.
- Built dashboards for accepted/refused/dropped/exported per signal.
- Tested outages, overflows, restarts, disk pressure, and recovery.
- Identified which data must route through dedicated audit/business storage.

Acceptable data loss must be defined according to the operational value of each signal. Traces need sufficient context for critical requests; metrics need continuity for SLI/SLO protection; logs need severity-based prioritization and separation of audit requirements from general logging. Only with clear RPO/RTO targets can a team select appropriate sampling, queues, retries, and persistent storage. Measure actual loss at every hop from Java/Spring Boot through the Collector to the backend, rather than treating a large queue or long retry window as a guarantee against data loss.