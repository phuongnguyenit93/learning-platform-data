# Simulating Backend Outages, Queue Saturation, and Export Recovery

In a Java/Spring Boot system, telemetry typically passes through multiple tiers: instrumentation creates spans, metrics, and log records; the OpenTelemetry SDK batches and exports data; the OpenTelemetry Collector receives and processes it; and the exporter sends it to a backend. If the backend stops accepting data, the Collector can retry and hold batches in its sending queue. When an outage drags on, queues fill up, memory or disk usage rises, receivers begin refusing data, and telemetry may be dropped.

This hands-on lab simulates a telemetry backend outage while the application and Collector remain running. You will observe queues and retries, apply bounded load, restore the backend, and verify backlog draining. Afterward, you will separately simulate a Collector outage to distinguish Collector queues from Java SDK queues. The goal is to understand exactly where data resides, which tier is responsible for retries, and under what conditions data gets dropped.

> Perform this only in an isolated lab or staging environment with dedicated backends and Collectors. Never stop backends, saturate queues, or generate test load in production. Use synthetic requests, time-box the exercise, and ensure a recovery path before starting.

## 1. Expected Outcomes

After this lab, you can:

- Trace the path of traces, metrics, and logs from Spring Boot to the backend through the Collector.
- Distinguish the Java SDK queue, Collector exporter queue, and backend ingestion.
- Create a controlled backend outage without stopping the application or Collector.
- Recognize retries, queue backlogs, memory pressure, enqueue failures, and receiver refusals.
- Explain the acknowledgement boundary: when the SDK has handed data off to the Collector and when the Collector remains responsible for export.
- Restore the backend, measure drain rate, and verify test data arrives at the destination.
- Distinguish a backend outage from a Collector outage.
- Evaluate the impact of finite queues, retry policies, and persistent storage.
- Write a short runbook for slow or unreachable backend incidents.

## 2. Lab Model

The lab consists of three primary components:

1. **Spring Boot app** generates requests and telemetry. The app sends OTLP to the Collector; in the lab, configure the sampler to retain traces for easy cross-checking.
2. **OpenTelemetry Collector** receives OTLP, runs the memory limiter and batch processor, and sends to the backend via an exporter with queuing and retries.
3. **Telemetry backend** receives traces/metrics/logs. The backend can be stopped and started independently without affecting the app or Collector.

```mermaid
flowchart LR
    A[Spring Boot app] -->|OTLP| B[Collector receiver]
    B --> C[Memory limiter + batch]
    C --> D[Exporter sending queue]
    D -->|Retry / send| E[Telemetry backend]
    E --> F[Trace / metrics / logs UI]
```

When the backend stops, the Collector still receives OTLP from the application. The exporter fails to send batches and retries; the queue grows. Once the queue is full, the exporter cannot enqueue more data. Subsequent behavior depends on the queue implementation, receiver, and Collector version: requests may be rejected or upstream may receive errors. Do not assume a full queue produces the exact same HTTP/gRPC status in every configuration.

### Distinguishing the Two Outage Types

| Scenario | Components Still Running | Queue Pressured First |
|---|---|---|
| Backend outage | App and Collector keep running | Collector exporter sending queue |
| Collector outage | Backend runs, but Collector is unreachable | Java SDK exporter/`BatchSpanProcessor` queue and retries |

Both scenarios behave differently. During a backend outage, the Collector receives batches and may acknowledge OTLP requests before downstream export fails. During a Collector outage, the SDK cannot hand batches over to the Collector; SDK exporter retries or in-app queues may grow and drop data upon filling or timing out.

## 3. Prerequisites

Prepare a lab environment with:

- A Java/Spring Boot app with the OpenTelemetry Java agent or SDK/starter.
- A route that can be called repeatedly, such as `GET /test/telemetry` or `POST /orders`.
- Collector OTLP receivers, typically gRPC `4317` and/or HTTP `4318`.
- Collector pipelines for traces, metrics, and logs, each exporting to the lab backend.
- Exporter queues with bounded capacity and retries enabled.
- Collector internal telemetry or logs sufficient to observe queues, memory, retries, and refused data.
- Permission to stop and start the lab backend without impacting shared environments.

Record the Java agent/SDK version, Collector distribution/version, backend version, protocol, and queue configuration. Component or metric names can change between releases; use settings and metric names matching the exact binary you are running.

### Application Configuration for the Lab

Example environment variables:

```bash
OTEL_SERVICE_NAME=checkout-lab
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=always_on
OTEL_BSP_MAX_QUEUE_SIZE=2048
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=256
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=10000
```

These values are for lab use only. `always_on` keeps test traces easy to inspect; do not use arbitrarily high sampling rates in production. Larger SDK queues increase heap usage, so bound requests and monitor memory. If using the Java agent, verify environment variables are supported by that agent version; if configuring the SDK manually, ensure autoconfiguration reads the corresponding properties.

## 4. Test Collector Configuration

Abbreviated lab configuration with an OTLP receiver, memory limiter, batch processor, and an exporter queue backed by persistent storage:

```yaml
extensions:
  file_storage/queue:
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
    limit_mib: 512
    spike_limit_mib: 128
  batch:
    timeout: 2s
    send_batch_size: 128
    send_batch_max_size: 256

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true
    sending_queue:
      enabled: true
      storage: file_storage/queue
      queue_size: 200
      num_consumers: 2
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 10s

service:
  extensions: [file_storage/queue]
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

This is a drill configuration, not a production configuration to copy verbatim. Replace `telemetry-backend:4317` with your lab backend; `tls.insecure: true` fits only controlled test networks. Memory limits must match the container/host. `queue_size` typically counts queued requests/batches rather than bytes; large and small batches each occupy one slot while consuming different amounts of memory or disk.

`file_storage` needs a persistent volume mounted at `/var/lib/otelcol/queue`; if the directory lives only in ephemeral container storage, the queue can be lost when the container is removed. Queue, retry, storage, and batch-limit fields depend on Collector version and distribution. Validate configuration with the exact binary before running the lab. To compare with an in-memory queue, remove `storage` from `sending_queue` and omit the extension declaration when nothing else references it.

In this exercise, set a small queue capacity so saturation is easy to observe yet large enough for a test batch. Never lower the memory limit so far that the Collector OOMs before the memory limiter can react.

## 5. Setting Up Observation Before Injecting Faults

Keep four monitoring views open:

| Group | What to Monitor | Meaning |
|---|---|---|
| Application | Request rate, HTTP status, latency, SDK export errors | Is the app still handling requests and exporting OTLP? |
| Collector queue | Queue size, capacity, enqueue failures | How many batches are waiting and is space left? |
| Collector process | Memory/RSS, CPU, GC/runtime, disk volume | Do the process and persistent queue have enough resources? |
| Export/backend | Send failures, retries, accepted/refused data, backend ingestion lag | Is the backend receiving data and is the backlog draining? |

Common Collector internal metric names include `otelcol_exporter_queue_size`, `otelcol_exporter_queue_capacity`, exporter send/enqueue failure metrics, receiver accepted/refused metrics, and processor refused metrics. Names, suffixes, and labels vary by release or exporter helper. Check the internal telemetry endpoint of your running Collector; do not treat example names as an immutable contract.

Record a baseline for at least a few minutes:

- Queue size near 0 or fluctuating stably.
- Send failures and enqueue failures not increasing.
- Receiver `accepted` climbing with app telemetry sent.
- Memory/CPU at normal levels.
- Test traces, metrics, and logs appearing in the backend.
- Business requests not noticeably slowed down by telemetry export.

If the baseline is unstable, stop here and fix the lab first. A broken pipeline cannot serve as an outage comparison baseline.

## 6. Generating Verifiable Test Data

Each request needs a unique marker to check whether records reached the backend. You can use request headers or span/log attributes such as `lab.run_id` and `lab.sequence`. Do not place dynamic markers in metric labels, as that creates high cardinality.

PowerShell example sending sequential requests:

```powershell
$runId = "backend-outage-lab-01"
1..100 | ForEach-Object {
    $sequence = $_
    Invoke-WebRequest `
        -Uri "http://localhost:8080/test/telemetry" `
        -Headers @{ "X-Lab-Run" = $runId; "X-Lab-Sequence" = "$sequence" } `
        -UseBasicParsing | Out-Null
}
```

The lab route should read both headers and record them in permitted span/log attributes. If you prefer not to modify the app, call an existing test operation and filter by timestamp, service, and trace ID. Do not use these markers as metric dimensions.

Record the count of successful requests on the app side. Note that request count does not necessarily equal backend trace/record count: sampling, multiple spans per request, varying logs, and exporter batching change the numbers. In this lab, `always_on` reduces sampling effects, though you must still verify the actual configuration.

## 7. Step A — Verifying Normal Export Flow

1. Start the backend, Collector, and Spring Boot app.
2. Verify the app connects to the OTLP receiver.
3. Send 20–100 marked test requests.
4. Open the backend and locate several markers or corresponding traces.
5. Confirm traces include the server span and expected downstream spans.
6. Confirm metrics have fresh data points and logs carry Trace ID/Span ID when emitted inside active spans.
7. Record queue size, send failures, memory, and backend ingestion latency.

**Expected result:** data reaches the backend within normal latency; exporter queue drains quickly; no enqueue failures or refused data occur. Save this baseline for comparison in later steps.

## 8. Step B — Stopping the Backend While Keeping the App and Collector Running

This is the main scenario. Stop only the lab backend, not the Collector:

```powershell
docker compose stop telemetry-backend
```

If the backend is managed outside Compose, use the corresponding lab stop command. Confirm the app and Collector remain healthy; do not stop the entire stack.

Once the backend stops:

1. Send a small batch of requests, such as 50 requests.
2. Watch Collector exporter send failures and retry logs.
3. Watch exporter queue size and capacity.
4. Watch Collector memory and disk usage.
5. Confirm the OTLP receiver continues accepting data from the app while queue space remains.
6. Check the backend health check to confirm the fault lies at the backend rather than Collector DNS, TLS, or networking.

**Expected result:** send failures or retries rise; exporter queue begins growing; the app continues serving requests because the Collector still accepts data. The Collector can acknowledge OTLP batches after receiving and enqueuing them, even though downstream export is retrying. Consequently, the SDK may not realize the backend is down.

Do not conclude "zero data loss" simply because the app returned HTTP 200. Check queue state, retry behavior, and final records in the backend.

## 9. Step C — Applying Bounded Load to Observe Queue Growth

Continue while the backend remains stopped and the queue is rising. Increase requests in small batches—for instance 50, then 100—observing between batches. Stop generating load once the queue nears capacity, memory/disk approaches lab limits, or refused/enqueue failures begin appearing.

There is no need to exhaust all memory to demonstrate a full queue. The goal is observing queue saturation safely.

Record observations:

| Timestamp | Requests Sent | Queue Size | Queue Capacity | Memory | Send Failures | Enqueue/Refused |
|---|---:|---:|---:|---:|---:|---:|
| T0 baseline |  |  |  |  |  |  |
| T1 backend down |  |  |  |  |  |  |
| T2 after load batch 1 |  |  |  |  |  |  |
| T3 near queue full |  |  |  |  |  |  |

Queue utilization is calculated as:

\[
\text{Utilization} = \frac{\text{Queue size}}{\text{Queue capacity}} \times 100\%
\]

For example, a queue size of 160 out of capacity 200 equals 80%. Also record the queue growth rate; 80% while draining differs from 80% while climbing steadily.

When the queue fills up, behavior depends on the exporter queue, storage, and Collector version. Enqueue failures, receiver refusals, or OTLP errors returned upstream may occur. If the SDK receives a retryable error, the SDK may retry; if the batch was already received and acknowledged by the Collector, the SDK no longer holds that batch to retry against the backend. Read logs and metrics at both receiver and exporter to establish the actual boundary.

## 10. Step D — Calculating Backlog and Drain Rate

Record the arrival rate to the Collector and the successful export rate using the same unit (batches/minute, requests/minute, or bytes/second). When arrival rate exceeds service rate, backlog grows:

\[
\text{Backlog growth} = \text{Arrival rate} - \text{Service rate}
\]

When the backend recovers and the exporter sends faster than new data arrives, backlog shrinks:

\[
\text{Drain rate} = \text{Service rate} - \text{Arrival rate}
\]

Estimated drain time:

\[
\text{Drain time} \approx \frac{\text{Current backlog}}{\text{Drain rate}}
\]

Suppose a queue holds 12,000 batches, the exporter sends 2,000 batches/minute, and new ingest is 500 batches/minute. The drain rate is 1,500 batches/minute, giving an ideal drain time of roughly 8 minutes. In practice it may take longer due to retry backoff, varying batch sizes, backend throttling, or queue storage I/O.

Do not divide app request counts directly by queue batches without unit conversion. One batch can contain varying numbers of spans or log records. Where possible, also track bytes and record counts to avoid drawing wrong conclusions from batch counts alone.

## 11. Step E — Restoring the Backend and Observing Queue Drain

Restart the lab backend:

```powershell
docker compose start telemetry-backend
```

Then:

1. Confirm the backend health check succeeds.
2. Confirm Collector exporter retries begin succeeding.
3. Monitor queue size dropping over intervals.
4. Monitor send failures returning to baseline.
5. Confirm the queue does not climb back up as new traffic continues.
6. Monitor backend ingestion latency and rate to prevent overwhelming the backend with backlog.
7. Search for test markers in the backend and reconcile against the list of requests sent by the app.

**Expected result:** the queue steadily drains; send failures stop climbing; both old and new data appear according to retry/retention policies. If the backend recovers yet the queue does not drain, arrival rate may still equal or exceed service rate, exporter workers may be too few, the backend may be throttling, or retry windows may have expired.

Do not blindly increase `num_consumers` or queue capacity. Adding workers can overload the backend further; enlarging the queue only prolongs backlog retention and consumes more resources.

## 12. Step F — Distinguishing Backend Outage from Collector Outage

After the backend stabilizes and the queue drains to baseline, drill a Collector outage separately. Stop the lab Collector while keeping the app and backend running:

```powershell
docker compose stop otel-collector
```

Send a small batch of requests and observe:

- The app/SDK cannot connect to the OTLP endpoint.
- The SDK exporter may retry according to timeout/backoff.
- The `BatchSpanProcessor` queue may grow; when full, new spans may be dropped.
- The Collector exporter queue does not grow because the Collector receives no requests.
- Metrics/logs behave according to their own SDK pipelines/processors.

Start the Collector:

```powershell
docker compose start otel-collector
```

Confirm SDK export errors drop and batches remaining in the SDK queue are sent once the Collector resumes. Do not expect 100% data recovery: the SDK queue has finite capacity, exporter retries have timeouts, and process restarts discard in-memory queues.

| Observation | Backend Outage | Collector Outage |
|---|---|---|
| OTLP receiver | Still accepts while queue has space | Unreachable |
| Collector exporter send failures | Increases | No new data to export |
| Collector sending queue | Increases | Does not increase since requests do not reach Collector |
| Java SDK export errors | May not increase once Collector acknowledges | Typically increases when unable to send to Collector |
| Java SDK queue | May stay stable if Collector receives steadily | May increase and drop when full |

## 13. Step G — Testing Persistent Queue Across a Collector Restart (Optional)

Perform this step only if the lab configured `file_storage` with a directory mounted to a persistent volume. Do not run `docker compose down -v`, as that deletes the volume holding the queue.

1. Stop the backend so the queue holds pending data.
2. Send a small batch of requests and confirm queue size is greater than 0.
3. Record queue size, disk path, and volume mount.
4. Perform a controlled restart of the Collector alone.
5. Confirm the Collector restarts and opens the storage directory.
6. Start the backend if stopped.
7. Watch the queue recover/drain and check markers in the backend.

Persistent queues help survive certain restarts, though they are not an absolute guarantee. Data can still be lost if volumes are deleted/corrupted, queues fill up, retries expire, storage is mis-mounted, or records are rejected before enqueuing. In-memory queues do not survive process restarts.

## 14. Step H — Observing Memory Limiter and Resource Limits

During a backend outage, queuing and retries can increase memory and disk usage. The memory limiter is a process protection layer, not a mechanism that adds capacity or enforces per-tenant quotas.

Inspect:

- Collector RSS/heap/runtime memory compared to container limits.
- `memory_limiter` refusal counters or refusal log messages.
- Disk usage of the persistent queue volume.
- Queue utilization and batch payload sizes.
- CPU/GC and exporter retry workers.

If the memory limiter begins refusing telemetry, verify whether the receiver returns errors upstream and whether upstream retries. If upstream does not retry or retries expire, some telemetry will be lost. If the disk queue nears full, stop test load before exhausting the filesystem.

Do not raise `limit_mib` above the container memory limit. Leave headroom for runtime, networking, processors, and exporters. Do not increase queue capacity without calculating required memory/disk per batch.

## 15. Verifying Data After Recovery

Once the queue drains, cross-check data by test marker:

### Traces

- Search for traces belonging to `service.name=checkout-lab` and `lab.run_id`.
- Verify Trace ID, Span ID, parent relationships, and timestamps.
- Confirm spans generated during the outage appear after backend recovery if retained by queue/retry policies.
- Do not equate span counts with request counts; one request can produce multiple spans.

### Metrics

- Check the test request counter and duration histogram.
- Check timestamps, temporality, and aggregation.
- Do not put `lab.sequence` or request IDs into metric labels.
- Check for gaps in metric time series; metric aggregation can merge multiple observations into a single data point.

### Logs

- Search for run/sequence markers in log attributes or sanitized bodies.
- Check Trace ID/Span ID if logs were emitted inside active spans.
- Detect duplicate records caused by retries/replays or dual ingestion.
- Do not assume log count equals request count.

### Classifying Results

| Outcome | Meaning | Action |
|---|---|---|
| All expected markers present, queue drained | Lab survived outage within configured limits | Save metrics and configs as baseline |
| Some markers missing, enqueue/refused rose | Likely dropped on full queue or rejected | Identify drop tier and retry policy |
| Duplicate markers | Likely retry/replay or dual ingest paths | Compare IDs, sources, timestamps, and pipeline topology |
| Queue fails to drain | Backend still slow, arrival ≥ service rate, or exporter error | Check backend capacity, retries, and consumer throughput |
| Traces missing while logs remain | Sampling or trace export differs from log pipeline | Check samplers and per-signal queues |

## 16. Failure Matrix and Evidence to Collect

| Incident | Minimum Evidence | Conclusion Required |
|---|---|---|
| Backend unavailable | Backend health, exporter send failures, queue size | Did the Collector receive batches; are retries still active? |
| Exporter queue full | Queue size/capacity, enqueue failures, receiver responses | Which tier rejects batches and how does upstream react? |
| Collector memory pressure | Memory, limiter refusals, container events | Did the memory limiter react before OOM? |
| Persistent volume full | Disk usage, storage errors, queue status | Can the queue still read and write? |
| Collector unavailable | App exporter errors, SDK queue/drop signals | How much data did the SDK retain and how long did it retry? |
| Backend recovery | Queue drain rate, send successes, ingestion lag | Is there enough spare capacity for both new traffic and backlog? |

Record outage start/end times, peak queue time, backend healthy time, queue return-to-baseline time, missing/duplicate record counts, and any config changes. Do not declare success merely because the backend health check turned green.

## 17. Recovery Runbook for Telemetry Backend Outages

A short runbook can follow this sequence:

1. Confirm backend outage via health/API checks and exporter send failures.
2. Verify the Collector still receives OTLP and check receiver accepted/refused.
3. Monitor queue size/capacity, memory, disk, and retry windows.
4. Throttle or pause non-essential telemetry sources if queues approach limits; protect business requests per SLO.
5. Restore the backend or fail over to an approved standby endpoint.
6. Confirm exporter sends succeed and the queue begins draining.
7. Calculate drain rate; scale backend/Collectors only when downstream tiers have capacity.
8. Inspect dropped/refused/enqueue failures and spot-check sample markers/records.
9. Confirm queues return to normal levels and alerts clear.
10. Document telemetry loss duration, missing/duplicate data, and root cause.

Never delete queues or persistent storage to "clean" state without confirming no queued data needs recovery. Never mass-restart Collectors holding queued data without understanding storage/persistence behavior.

## 18. Lab Completion Criteria

Mark PASS when all applicable conditions are met:

- [ ] Baseline delivers traces, metrics, and logs to the backend.
- [ ] Backend can be stopped independently while app and Collector keep running.
- [ ] Exporter send failures/retries are observed during the backend outage.
- [ ] Queue size/capacity and memory/disk are recorded over time.
- [ ] Behavior near/at full queue and the rejecting/failing tier are identified.
- [ ] Backend is restored and queue drain is measurable.
- [ ] Test markers are reconciled in the backend; missing/duplicate records are classified.
- [ ] Backend outage is clearly distinguished from Collector outage.
- [ ] If persistent queue is enabled, volume and restart behavior are verified.
- [ ] Runbook, retry window, queue capacity, and lab limits are documented.
- [ ] The app incurred no unintended errors outside test scope and all lab components are healthy again.

## 19. Extension Exercises

### Exercise 1 — Varying Batch Size

Re-run the backend outage with lower and higher `send_batch_size`. Compare queued request counts, payload sizes, export throughput, and memory. Explain why a batch-counted queue cannot directly equate to retained span counts.

### Exercise 2 — Varying Exporter Consumers

Incrementally increase `num_consumers` while the backend is healthy and a backlog exists. Observe backend latency, throttling, queue drain rate, and CPU. Identify the point where adding workers stops improving throughput.

### Exercise 3 — Retry Window

Compare an outage shorter than the retry window against one longer than the retry window. Check whether the queue/persistent storage retains records and whether the exporter keeps retrying. Document the default retry duration of your running Collector version; do not assume all versions share the same default.

### Exercise 4 — Persistent vs. In-Memory Queue

Run the same scenario with both configurations. Restart the Collector while the queue holds data and compare surviving records. Identify the roles of volume mounts, storage extensions, queue capacity, and retry policies.

### Exercise 5 — Separating Signal Pipelines

Generate heavy log load while traces/metrics stay normal. Observe whether the `logs` pipeline impacts memory/CPU/queues of other signals inside the same Collector process. Propose when Collector pools should be split.

## 20. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Stopping Collector too when testing backend outage | Cannot observe exporter queue | Stop only the backend; keep Collector running |
| Looking only at app HTTP 200 | Unsure if backend received telemetry | Inspect Collector queue/retries and query backend |
| Assuming SDK always retries when backend is down | Misses acknowledgement boundary | Determine whether Collector already accepted/enqueued batches |
| Generating unbounded load | Exhausts lab memory/disk and causes unintended outages | Increase load in batches with explicit stop conditions |
| Raising queue size indefinitely | Backlog consumes resources and drags out recovery | Use bounded queues, capacity plans, and alerts |
| Running `docker compose down -v` in persistent queue test | Deletes queue volume | Restart only the service/container; protect volumes |
| Queue fails to drain after backend recovery | Arrival rate ≥ service rate or backend still throttling | Compute drain rate and inspect downstream capacity |
| Equating span count with request count | Misleading counts since one request emits multiple spans | Match markers and Trace IDs; do not assume 1:1 |
| Treating metric points as individual requests | Metric aggregation merges observations | Check temporality, aggregation, and histogram counts |
| Checking only traces | Misses logs/metrics with separate queues and exporters | Verify all three signals |

## 21. Lab Result Worksheet

After completing the exercise, record the following details in your lab report:

| Field | Value to Record |
|---|---|
| Java agent/SDK version | Actual version |
| Collector version/distribution | Actual version |
| Backend version/endpoint | Lab environment |
| Queue type | In-memory or persistent storage |
| Queue capacity | Configured request/batch count |
| Retry policy | Initial/max interval and actual retry duration |
| Backend outage duration | How long backend was stopped |
| Peak queue utilization | Highest percentage |
| Peak memory/disk | Peak usage and limit |
| Queue drain time | Time to return to baseline |
| Missing/duplicate records | Counts and causal tier |
| Recovery action | Actions taken |
| Lessons learned | Changes needed before production |

Do not fill in estimates in place of observations. If a metric is absent in your Collector version, explicitly note "not exposed" and use corresponding logs/diagnostics rather than inventing numbers.

Drilling a backend outage demonstrates that Collector queues and retries can absorb brief disruptions without creating infinite capacity. Once a queue fills, the acknowledgement boundary dictates which tier still holds data; once the backend recovers, service rate must exceed ingest rate for the backlog to shrink. Clearly distinguishing backend outages from Collector outages, monitoring memory/disk alongside queues, and verifying traces, metrics, and logs at the destination tests the entire export path rather than merely checking individual process health.
