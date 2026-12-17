# Testing Backend Outages to Evaluate Queues, Retries, and Data Loss

When Jaeger's storage backend is temporarily unavailable, the pipeline can continue accepting spans from applications for a period of time. Whether data is retained or lost depends on where queues sit, queue type, retry policy, outage duration, span generation rate, and catch-up write throughput once the backend recovers. Controlled testing reveals real operational limits rather than inferring them from configuration alone.

Jaeger v2 is built on the OpenTelemetry Collector: receivers ingest OTLP, processors handle spans, and exporters ship data to the storage backend. Some architectures also place a Collector agent or gateway in front of Jaeger. Queues and retries belong to the specific exporter at each hop. Therefore, distinguish connection failures to the Jaeger OTLP receiver from failures between the Jaeger storage exporter and the backend. A queue on the gateway can buffer data when Jaeger cannot accept OTLP, but it does not automatically protect data Jaeger already accepted if the backend behind Jaeger goes down.

This hands-on exercise establishes a baseline, injects a backend outage in an isolated environment, observes queues and retries, restores the backend, and reconciles which spans are actually queryable. The goal is to determine precisely what data is preserved, what is dropped, whether duplicates occur, and how long backlog draining takes.

## 1. Test Objectives and Scope

After this exercise, operators should be able to answer:

- When the backend stops accepting writes, does the receiver still accept spans or start refusing them?
- Does the exporter have a queue, which component owns it, and is it measured in requests, items, or bytes?
- Do retries continue throughout the outage or stop after reaching a time limit?
- Does the queue fill up; when do enqueue failures or dropped spans appear?
- Is the queue held in RAM or persisted to disk?
- After backend recovery, does the backlog drain completely and at what catch-up rate?
- Does restarting the Collector during an outage lose the queue?
- Are spans resent or written twice after retries?
- Which limits should feed into SLOs, alerts, and operational runbooks?

The scope should be a test Jaeger v2 instance with its own storage backend, or an isolated lab namespace/cluster where outages affect no users. Never stop backends, block traffic, or saturate queues in production for testing.

## 2. Queue Model and Boundaries

A minimal topology:

```mermaid
flowchart LR
    A["Test trace generator app"] --> B["OTLP receiver"]
    B --> C["Processors"]
    C --> D["Exporter and sending queue"]
    D --> E[("Jaeger storage backend")]
    E --> F["Jaeger Query"]
    G["Prometheus / dashboard"] -.-> B
    G -.-> C
    G -.-> D
    G -.-> E
    H["Trace ID ledger"] --> I["Result reconciliation"]
    F --> I
```

If a Collector gateway sits ahead of Jaeger, add a queue at the gateway's exporter. Document clearly that that queue protects the gateway-to-Jaeger hop. Only a queue at the Jaeger storage exporter, if supported by the component and version, directly protects the Jaeger-to-storage hop.

### 2.1. Distinguishing Two Types of Outages

| Failure point | Component detecting failure | Queue that can hold data |
|---|---|---|
| Jaeger OTLP receiver unreachable | SDK or upstream Collector exporter | SDK or upstream Collector queue |
| Jaeger still receives OTLP, but storage backend cannot write | Jaeger storage exporter | Jaeger exporter queue/retry if supported |
| Storage wrote data, but Query is temporarily unreachable | Jaeger Query or read path | Write queues do not resolve query failures |
| Backend writes slowly without full outage | Exporter and backend | Queue absorbs speed mismatch within limits |
| Queue or Collector process restarts | Queue-owning component | RAM queues may be lost; persistent queues can recover if configured properly |

This is the central takeaway of the lab: to measure the impact of a storage outage, observe the exact exporter writing to storage. Making the Jaeger OTLP receiver unreachable only tests buffering in clients or upstream Collectors.

### 2.2. Checking Whether the Exporter Supports Queues/Retries

The OpenTelemetry Collector provides exporter helper mechanisms supporting sending queues and retries for many exporters, though you should not assume every exporter in every build behaves identically. Before testing:

1. Identify the exact exporter writing to the backend.
2. Check documentation for that component and Jaeger v2/Collector version.
3. Confirm the configuration accepts queue and retry fields.
4. Inspect the actual queue, retry, and send-error metrics emitted.
5. If the Jaeger storage exporter does not support queuing or persistent queues, explicitly record that limitation; upstream queues only protect the upstream hop that owns them.

Do not add queue fields to a component just because another exporter shares similar keys. Unsupported configuration may prevent startup or create a false sense that data is buffered.

## 3. Preparing the Lab Environment

Isolate test workloads from live data. Use a dedicated namespace, separate backend, or recoverable test cluster. Prepare:

- Jaeger v2 with known receiver, processor, storage exporter, and Query configuration.
- A storage backend matching the Jaeger configuration.
- A trace generator app with controllable rate and duration.
- An upstream Collector if also testing queuing on the OTLP-to-Jaeger hop.
- Prometheus or a monitoring system scraping Collector and backend metrics.
- A reversible outage mechanism, such as stopping the lab backend or applying a policy blocking only the test namespace connection.
- A trace ID ledger recording every emitted trace/span ID.

Record versions of Jaeger, Collector, and backend, plus queue, retry, batch, sampling, and storage settings. Do not vary multiple parameters between runs; whenever changing anything, save each run's configuration for comparison.

### 3.1. Fixing Input Conditions

To ensure results accurately reflect queue and retry behavior:

- Use fixed, deterministic sampling; ideally retain 100% of test traces in the lab.
- Disable filters or tail-sampling rules that might drop spans during testing.
- Use a dedicated service name and attribute, e.g., `service.name=queue-outage-lab`.
- Generate unique trace IDs and span IDs or log a ledger of every ID.
- Maintain a steady span emission rate within each phase.
- Ensure clocks across app, Collector, and backend are synchronized.
- Fix the batch size or record the exact setting used.
- Avoid running unrelated workloads against the backend during measurements.

If sampling, filters, or batching change between runs, input spans and stored spans are no longer directly comparable.

### 3.2. Recording the Baseline

Before injecting an outage, send a short burst of traces and verify:

1. The application emits the exact intended trace/span count.
2. The receiver accepts all spans.
3. The exporter sends successfully and the queue returns to baseline.
4. The backend writes data normally.
5. Jaeger Query locates Trace IDs from the ledger.
6. No unexpected retries, enqueue failures, or dropped spans occur.

The baseline confirms the healthy path works before fault injection. If the baseline already drops traces, resolve that first before running outage tests.

## 4. Defining Queues and Retries to Measure

Queues absorb rate mismatches between ingestion and exporter delivery. Retries reattempt transient failures. Both have limits.

### 4.1. In-Memory vs. Persistent Queues

| Queue type | Behavior | Risks to measure |
|---|---|---|
| In-memory queue | Buffers requests in process RAM | Unsent backlog is lost if the process/pod stops abruptly |
| Persistent queue | Writes queue items to configured durable storage | Can recover across restarts, depending on filesystem/PV, flushes, and integrity |
| Queue disabled | Exporter sends directly or relies on another internal mechanism | Backend errors can propagate back into the pipeline and trigger drops/backpressure depending on component |

Persistent queues typically require a storage extension and a directory mounted on a persistent volume. If the directory sits on an ephemeral container filesystem, the queue is still lost when the Pod is recreated. Verify path, write permissions, volume capacity, and mount behavior across rollouts.

Nor is a persistent queue an absolute guarantee: volumes can fill, corrupt, or fail to reattach; items can still be discarded when retries expire or the queue hits capacity.

### 4.2. Retry Policies

Retries typically apply to errors considered recoverable, such as timeouts, network glitches, or temporary backend unavailability. Configuration usually includes:

- `enabled`: enables or disables retries.
- `initial_interval`: initial wait before retrying.
- `max_interval`: maximum backoff interval between attempts.
- `max_elapsed_time`: maximum total retry duration before abandoning the request.

Exact field names and semantics vary by version/component. Check the actual configuration of your exporter. Retries cannot fix persistent configuration errors like wrong endpoints, invalid certificates, or missing permissions; they simply repeat requests and can amplify load right as the backend recovers.

### 4.3. Illustrative Configuration for an Upstream Collector

The snippet below illustrates an upstream OpenTelemetry Collector sending OTLP to a Jaeger v2 receiver. It tests queuing on the upstream-to-Jaeger hop; it does not prove the Jaeger storage exporter has a queue when the backend behind Jaeger goes down.

```yaml
extensions:
  file_storage/jaeger_queue:
    directory: /var/lib/otelcol/queue

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:

exporters:
  otlp/jaeger:
    endpoint: jaeger-collector.observability.svc.cluster.local:4317
    sending_queue:
      enabled: true
      storage: file_storage/jaeger_queue
      queue_size: 10000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 10m

service:
  extensions: [file_storage/jaeger_queue]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/jaeger]
```

This is an illustrative upstream Collector example; verify schema, components, and versions before using. The queue directory must be mounted on an appropriate volume to test recovery across restarts. TLS, authentication, limits, and process resources must also match the lab environment.

When testing queues inside the Jaeger v2 storage exporter, use the running Jaeger config's exact exporter and storage extension names, and confirm whether that component supports `sending_queue`, `retry_on_failure`, and persistent storage. Do not infer Jaeger's internal queue behavior from an upstream Collector config.

## 5. Designing Metrics and Calculating Queue Capacity

Measure input rate, successful write rate, queue state, and final queryable data.

### 5.1. Metrics to Collect

| Group | Signals | Purpose |
|---|---|---|
| Receiver | Accepted/refused spans | Confirm whether data reaches the Collector |
| Processor | Processed/dropped spans | Detect filters or memory limiter drops |
| Exporter | Sent spans, send failures, enqueue failures | Measure delivery capability and failures |
| Queue | Queue size, capacity, utilization | Track backlog growth and saturation risk |
| Retry | Attempt count, wait times, terminal errors | Determine whether retries continue and recover |
| Backend | Write rate, write latency, rejections, timeouts | Measure backend ingestion capacity |
| Query | Traces found, query errors, query latency | Verify data is actually readable |
| Runtime | Restarts, OOM, disk/PV usage | Identify causes of queue loss |

OpenTelemetry Collector builds may emit metrics such as `otelcol_receiver_accepted_spans`, `otelcol_exporter_sent_spans`, `otelcol_exporter_send_failed_spans`, `otelcol_exporter_enqueue_failed_spans`, `otelcol_exporter_queue_size`, and `otelcol_exporter_queue_capacity`. Exact metric names, labels, and semantics can vary by version or telemetry configuration; check the metrics endpoint before building dashboards.

### 5.2. Estimating Required Queue Capacity

If the queue counts batches/requests, incoming rate is \(R_b\) batches/second, expected outage duration is \(T_o\) seconds, and safety factor is \(F\), estimate:

\[
Q_{required} \ge R_b \times T_o \times F
\]

If the queue counts items or bytes, convert the incoming rate to that exact unit. Never multiply spans/second by time and compare against `queue_size` if the queue actually counts requests/batches.

For example, an exporter emits 20 batches/second, needs to survive a 5-minute outage, and uses a safety factor of 1.5:

\[
Q_{required} \ge 20 \times 300 \times 1.5 = 9,000\ \text{batches}
\]

If the queue counts requests, this estimates 9,000 requests. If batch sizes change, re-measure request counts and actual sizes.

For byte-based queues, use:

\[
B_{required} \ge R_{bytes} \times T_o \times F
\]

Measure actual queued data size because encoding, metadata, and overhead can make stored items larger than raw span payloads.

### 5.3. Estimating Backlog Drain Time

Once the backend recovers, write throughput must exceed incoming data rate for the backlog to shrink. If backlog holds \(B_q\) units, the backend sustains writes at rate \(W\), and new data continues arriving at rate \(R\), with \(W > R\):

\[
T_{drain} \approx \frac{B_q}{W-R}
\]

If \(W \le R\), the backlog cannot drain to zero while incoming load remains at that level. You must increase backend capacity, reduce input rate, or enforce appropriate load limits.

For example, with a backlog of 12,000 batches, backend write capacity of 80 batches/second, and continuous incoming load of 20 batches/second:

\[
T_{drain} \approx \frac{12,000}{80-20} = 200\ \text{seconds}
\]

This is a linear estimate. Retries, variable batch sizes, throttling, and compaction can lengthen actual recovery time.

## 6. Executing Phased Outage Tests

Give each run a unique run ID, start/end timestamps, and a trace ID ledger. Induce outages only on the lab backend or an isolated test network path.

### Phase A — Healthy Backend Baseline

1. Create a test namespace/index as supported by the backend.
2. Record Jaeger, queue, retry, batch, sampling, and software versions.
3. Emit a fixed number of traces, e.g., 10,000 traces at a steady rate.
4. Record emitted trace IDs/span IDs in the ledger.
5. Wait for the exporter to flush; confirm the queue returns near 0.
6. Query traces by run ID and reconcile counts.

Baseline results must include emitted traces, emitted spans, receiver accepted, exporter sent, queryable traces, and completion time. Do not proceed if numbers disagree while the backend is healthy.

### Phase B — Outage Shorter Than Queue/Retry Limits

1. Start emitting traces at the fixed rate.
2. Confirm receiver and exporter are active.
3. Disrupt the lab backend for a duration shorter than the designed queue/retry tolerance.
4. Continue emitting traces throughout the outage.
5. Monitor queue size, queue utilization, send failures, retries, and backend logs.
6. Restore the backend and wait for the exporter to catch up.
7. Wait for the queue to return to baseline, then query Trace IDs from the ledger.

Expected outcome when queue and retry work properly: backlog grows during the outage, retries continue per policy, the queue does not overflow, and after recovery the exporter drains the backlog so ledger traces become queryable. If the queue never grows while data disappears, check whether drops happen before the queue, the queue is disabled, or the exporter never receives requests.

### Phase C — Outage Longer Than Retry Limits

Repeat with an outage duration exceeding `max_elapsed_time` or the component's corresponding retry limit.

Observe:

- Are requests abandoned once maximum retry time expires?
- Do send failures or dropped spans increase?
- Does the queue retain requests after retry expiry or discard them?
- Do logs clearly state the final failure reason?
- After recovery, are abandoned traces ever resent?

Do not assume a queue retains data indefinitely once retries expire. Terminal behavior depends on the exporter helper and component; verify through metrics, logs, and the ledger. This is the crucial test for finding actual outage tolerance limits.

### Phase D — Queue Overflow

Configure a small queue capacity in the lab or raise the emission rate so the queue fills during an outage. Never intentionally fill a shared filesystem or production volume.

Observe:

1. What percentage of queue capacity is reached before errors start?
2. When do enqueue failures appear?
3. Does the receiver apply backpressure or begin refusing spans?
4. Do SDKs retry, block, or drop when the Collector refuses requests?
5. How do memory and disk usage change?
6. Once the backend recovers, does the queue drain and does the system return to baseline?

A full queue prevents new items from being enqueued. Depending on the pipeline, backpressure may propagate upstream to the receiver/SDK or spans may be dropped. Record the exact first component reporting errors rather than blaming everything on "the backend lost traces."

### Phase E — Process Restart During Outage

Run two separate variants:

- **E1 — In-memory queue:** keep the backend down, wait for queue backlog to build, then restart the lab Pod/Collector. Once the process returns, inspect what backlog survived and which ledger IDs are unqueryable.
- **E2 — Persistent queue:** repeat with a file-backed queue on a `PersistentVolume`. Restart the Pod while ensuring the volume reattaches properly, then confirm the queue recovers and drains.

If E2 loses data, check whether the exporter actually uses the storage extension, whether the directory sits on the PV, filesystem permissions, mount paths, volume lifecycle, and recovery logs. A persistent queue cannot protect data if the volume is wiped with the Pod or the exporter config omits the storage reference.

### Phase F — Backend Recovers Slowly

Instead of stopping the backend completely, throttle write capacity below the input rate in the lab. Observe whether the queue keeps growing and how long draining takes once throughput increases.

This phase simulates real-world conditions like backend throttling, heavy disk I/O, hot shards, or compaction. A backend reporting healthy cluster status can still lack sufficient write throughput to clear a backlog.

## 7. Safe Ways to Induce Outages

Choose a reversible method scoped strictly to the lab:

- Stop the test storage backend for a scheduled duration.
- Scale the lab backend workload to 0 and later restore original replicas.
- Apply a `NetworkPolicy` scoped to test Pods blocking only exporter-to-backend traffic.
- Use a lab proxy/fault injector to trigger timeouts or connection refusals.
- Limit throughput on the test backend to simulate slow writes.

Before injecting faults, double-check that namespaces, label selectors, service names, and endpoints belong to the lab. Back up pre-test configuration. Keep outage windows short and actively monitored. Prepare rollback commands ahead of time, and verify the backend is Ready and writable before concluding the lab.

Never delete volumes, delete PVCs, delete production indices, or block entire shared namespaces to simulate an outage. Never run `kubectl delete` on resources not verified to belong to the test environment.

## 8. Reading Metrics and Logs During Testing

Illustrative PromQL queries when matching metrics are enabled:

```promql
# Rate of spans successfully sent by exporter
sum(rate(otelcol_exporter_sent_spans[5m]))

# Rate of failed span sends
sum(rate(otelcol_exporter_send_failed_spans[5m]))

# Rate of enqueue failures
sum(rate(otelcol_exporter_enqueue_failed_spans[5m]))

# Aggregate queue utilization
sum(otelcol_exporter_queue_size)
/
clamp_min(sum(otelcol_exporter_queue_capacity), 1)
```

These metrics may not exist or may carry different names in your version. Verify the metrics endpoint and labels before use. Keep `exporter`/`instance` labels when identifying which replica's queue is filling; aggregate only for system-wide totals.

Reading time-series patterns:

- **Queue grows, send failures rise, receiver accepted steady:** the exporter receives data, but the backend cannot keep up.
- **Enqueue failures rise:** the queue reached capacity or cannot write to queue storage.
- **Receiver accepted drops:** the issue lies upstream of or at the receiver, not solely at the backend.
- **Send success spikes after recovery while queue drops:** the backlog is draining.
- **Queue stays at 0 while ledger misses traces:** data is dropped before the queue, abandoned after retries, filtered/sampled, or not yet visible in backend/query.
- **Restart wipes queue:** the queue was RAM-only or persistent storage failed to recover.
- **Queue fails to shrink despite healthy backend:** drain throughput does not exceed incoming rate, or the exporter hits another persistent error.

Correlate logs from receivers, processors, exporters, and the backend. Look for timeouts, connection refused, retries, queue full, enqueue failures, permanent errors, storage rejections, and recovery events. Synchronized log timestamps are essential for lining up outage phases.

## 9. Counting Lost and Duplicate Data

You cannot prove zero data loss from an exporter counter alone. A successful send counter means the exporter considers the request sent, yet final verification requires checking data inside the backend.

### 9.1. Reconciling with the Trace ID Ledger

Each test run should emit traces tagged with a dedicated run ID and log:

- trace ID;
- span ID;
- service name;
- emit timestamp;
- test phase;
- resend count if applicable.

After the queue drains and the backend stabilizes, query Jaeger by run ID/service/time window and reconcile against the ID list.

\[
N_{missing} = N_{generated} - N_{unique\_stored}
\]

\[
Loss\ Rate = \frac{N_{missing}}{N_{generated}} \times 100\%
\]

Where `N_unique_stored` is the count of unique trace ID/span ID pairs found in storage. Do not use raw total returned span records if retries could produce duplicates.

### 9.2. Measuring Duplicates and At-Least-Once Delivery

If the backend commits a write while the ACK response is lost over the network, the exporter may retry and resend. Depending on backend idempotency and storage implementation, this can create duplicates. Hence, retry success does not mean exactly-once.

Count records per trace ID/span ID pair:

\[
N_{duplicate} = N_{stored\_records} - N_{unique\_stored}
\]

Also check span contents, timestamps, and backend behavior. A backend or Jaeger storage adapter that deduplicates by ID behaves differently from one storing multiple documents for the same ID. Never assume exactly-once semantics unless verified.

### 9.3. Classifying Causes of Missing Traces

| Evidence | Cause to investigate |
|---|---|
| No receiver accepted | App, DNS, TCP, TLS, or endpoint |
| Accepted present, but processor dropped rises | Filters, sampling, or memory limiter |
| Send failures rise, queue disabled | Exporter/backend outage and component error handling |
| Queue full, enqueue failures rise | Insufficient capacity or outage lasted too long |
| Retries expire before backend recovers | Requests abandoned per retry policy |
| In-memory queue lost after restart | Unsent backlog lived only in RAM |
| Persistent queue lost after restart | Storage extension/PV/mount/permissions or wrong queue recovery |
| Exporter sent rises, but traces not queryable | Backend writes, indexing/refresh, Query, or wrong query scope |
| Multiple records share one span ID | Retry after ambiguous ACK or backend write semantics |

Distinguish "not queryable" from "not stored." Inspect backend and index/partition status directly within operational permissions, and account for refresh/indexing delay before declaring data loss.

## 10. Test Matrix and Result Reporting

Use a matrix to compare configurations and establish limits:

| Run | Queue | Retry | Outage | Restart | Outcome to observe |
|---|---|---|---|---|---|
| Baseline | Standard config | Standard config | No | No | Confirm zero data loss with healthy backend |
| A | Disabled | Disabled or default | Short | No | Direct failure behavior without buffering |
| B | RAM | Enabled | Shorter than limit | No | Retry and drain behavior |
| C | Persistent | Enabled | Shorter than limit | No | Queue durability across outage |
| D | Persistent | Enabled | Longer than max elapsed time | No | Behavior when retries expire |
| E | RAM | Enabled | Ongoing | Yes | Whether backlog disappears on restart |
| F | Persistent | Enabled | Ongoing | Yes | Whether queue recovers from volume |
| G | Small limit | Enabled | Long enough to fill | No | Enqueue failures and backpressure |

For each run, record:

| Field | Values to record |
|---|---|
| Run ID and versions | Jaeger, Collector, backend |
| Input rate | Spans/s, batches/s, or bytes/s |
| Outage | Start time, end time, and total duration |
| Queue | Type, capacity, unit, peak utilization |
| Retry | Config, start/end timestamps, failure count |
| Backend | Write rate, latency, rejections, and Ready timestamp |
| Recovery | Queue drain duration, catch-up write throughput |
| Data integrity | Generated, unique stored, missing, and duplicate counts |
| Runtime | Restarts, OOM, disk/PV usage, and error logs |
| Conclusion | Conditions causing data loss and measured limits |

## 11. Tuning Queues, Retries, and Recovery Capacity

Once baseline and matrix tests finish, tune based on evidence:

### 11.1. Sizing Capacity for Target Outages

Calculate queue capacity in the exporter's actual unit and apply a safety factor for load variance. Verify RAM or disk can hold the queue at peak. When queuing by batch, larger batch sizes increase bytes in the queue even if item counts stay fixed.

### 11.2. Choosing the Retry Window

`max_elapsed_time` should match the outage duration the system aims to tolerate. Too short drops data before backend recovery; too long holds queues open, consumes resources, and delays recovery. Derive bounds from SLOs, capacity, and backend recovery times.

### 11.3. Selecting Persistent Storage

When resilience across restarts is required, use a persistent queue supported by the component mounted on a durable volume. Monitor volume space, inodes, I/O errors, permissions, and reattachment across rescheduling. Alert well before volumes fill.

### 11.4. Increasing Drain Throughput

Upon backend recovery, capacity must handle both backlog and fresh data. Inspect write throughput limits, shards/partitions, batching, concurrency, connection pools, and CPU/I/O. Unbounded concurrency can re-overload a recovering backend; tune incrementally while watching latency and rejections.

### 11.5. Handling Backpressure

When queues approach capacity, reduce upstream span emission, shed non-essential load, or scale the backend. Sampling is an observability quality decision and must be designed explicitly; never silently lower sampling to mask data loss. If relying on backpressure, confirm whether SDKs and receivers can retry or block safely within bounds.

## 12. Lab Exit Criteria

A test round is complete only when:

- The backend is restored with normal read/write health.
- The queue returns to baseline or remaining backlog is accounted for.
- Retries are no longer failing continuously.
- The Trace ID ledger has been reconciled against queried data.
- Missing and duplicate counts are calculated and root causes classified.
- Restart tests clearly distinguish RAM queues from persistent queues.
- No experimental NetworkPolicies or fault rules remain active.
- Dashboards and logs suffice to reconstruct outage and recovery timelines.
- Results document exact versions, settings, and limits of the tested exporter.

## 13. Operational Takeaways

Queues and retries improve tolerance for transient faults, yet they do not guarantee zero data loss. Actual behavior depends on queue placement, capacity, measurement units, retry windows, durable persistence, and backend semantics. RAM queues can vanish on process stops; persistent queues depend on volumes; expired retries or full queues still drop spans; retries after ambiguous ACKs can produce duplicates.

With Jaeger v2, identify explicitly which queue protects which hop along the OTLP and storage pipelines. A sound test demonstrates not only that the backend came back up, but also whether each test trace was stored, queryable, and unique. Use those measurements to size capacity, retry windows, persistent storage, alerts, and SLOs matching the outage duration your system must endure.