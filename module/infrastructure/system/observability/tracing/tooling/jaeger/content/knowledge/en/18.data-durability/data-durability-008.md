# Sender-Side and Ingester-Side Retry Budgets by Deployment Model

## Objectives

When Jaeger or storage is temporarily unavailable, traces are preserved only if each hop along the path has a way to retain data, retry, and report errors at the right moment. A retry setting that is too short can drop data during routine outages; infinite retries without durable buffering can exhaust process memory or stall the entire pipeline. Retries in clients, Collectors, Kafka producers, and Ingesters also carry different responsibilities.

A **retry budget** is the duration, attempt count, or volume of data a component can hold while the destination has not yet recovered. Effective budgets do not live solely in `max_elapsed_time`: they also depend on request timeouts, queue capacity, queue type (in-memory vs. persistent), Kafka retention, ingestion rate, and post-outage backlog drain capacity.

In Jaeger v2, two common models exhibit distinct characteristics:

- **Direct ingest:** applications send OTLP directly to the Jaeger Collector; the Collector writes to storage. When storage fails, Jaeger returns retryable errors to the client so the SDK/agent retries within the sender's budget.
- **Kafka buffering:** the Collector writes traces to Kafka; the Ingester reads Kafka and writes to storage. Kafka retains records while the Ingester or storage experiences issues; the Ingester must hold offsets and retry until writes succeed or records are handled under a poison-pill policy.

After this lesson, you will be able to:

- Define retry budgets per stage in direct and Kafka deployments.
- Distinguish retry timeouts from queue capacity and data retention windows.
- Configure direct ingest so storage errors return to the client.
- Configure a Kafka Ingester for at-least-once delivery.
- Choose bounded retries, unbounded retries, drops, or dead-letter handling by error type.
- Estimate the outage duration a queue or Kafka can absorb.
- Diagnose data loss caused by expired retries, queue overflows, premature offset commits, or retention expiry.

## What Makes Up a Retry Budget?

A telemetry transmission stage typically has four independent limits:

1. **Request/export timeout:** how long a single export call is permitted to run before the caller cancels.
2. **Retry elapsed time:** total duration the exporter continues retrying after transient errors.
3. **Queue capacity:** how many batches/bytes can wait while retrying or waiting for destination recovery.
4. **Persistence/retention:** whether data survives process restarts or remains intact while consumers are unable to process.

The effective budget is constrained by whichever limit expires first. For instance, if an exporter sets a 10-minute retry window yet the caller cancels requests after 30 seconds, that export attempt cannot run for the full 10 minutes. Similarly, unbounded retries do not mean infinite data retention if queues fill, pods get deleted, or Kafka expires records by retention.

### Distinguishing Timeouts, Retries, and Queues

| Mechanism | Question answered | When limit is reached |
|---|---|---|
| Request timeout | How long can a single call wait? | Call fails or is canceled |
| `retry_on_failure.max_elapsed_time` | After an error, how long does the exporter keep retrying? | Batch may be dropped and error returned to caller |
| Sending queue | How many pending batches can wait? | Queue full: reject or block per configuration |
| Persistent queue/WAL | Does data survive restarts? | Out-of-space or disk failures can still lose data |
| Kafka retention | How long do records stay in the log? | Older records can be deleted even if unconsumed |

Exponential backoff with jitter prevents many clients from retrying simultaneously after an outage. However, backoff does not create extra capacity. When arrival rates exceed send/write rates, backlogs keep growing even while every request retries properly.

## Model 1: Applications Send OTLP Directly to Jaeger

In the direct model, the Jaeger Collector receives OTLP and writes straight to storage. There is no Kafka in between. When storage writes fail, the pipeline must return errors to the OTLP receiver so clients know batches were not stored.

```mermaid
flowchart LR
    A[Application / OTel SDK] -->|OTLP| B[Jaeger Collector]
    B --> C[jaeger_storage_exporter]
    C --> D[(Storage)]
    D -. write error .-> C
    C -. propagated error .-> B
    B -. 503 / Unavailable .-> A
    A -. retry per SDK budget .-> B
```

### Jaeger Side: Returning Storage Errors to the Client

Jaeger v2.23 recommends the following characteristics for direct ingest:

- Storage must return write results synchronously and honestly.
- `jaeger_storage_exporter` uses a queue with `wait_for_result: true` if batching/queuing is needed; the exporter returns success only after storage writes complete.
- Do not place the Batch Processor in the traces pipeline because it can acknowledge batches before export finishes.
- Do not enable `retry_on_failure` on the Jaeger storage exporter for direct ingest. Clients already own retry responsibility; retrying inside the Collector keeps client requests open throughout the wait and can double budgets.
- A full queue should return errors to the client rather than blocking indefinitely; `block_on_overflow` defaulting to false matches direct ingest backpressure.

When storage fails, the Jaeger OTLP receiver returns gRPC `Unavailable` or HTTP `503`. These are retryable OTLP error codes. The client SDK or agent decides how long to hold batches and how many times to retry. Thus, Jaeger accurately signals that writes failed, while actual outage survival time is governed by the sender's budget.

Example configuration excerpt for the traces pipeline and storage exporter:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [jaeger_storage_exporter]

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
    queue:
      wait_for_result: true
      sizer: bytes
      num_consumers: 4
      queue_size: 104857600
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304
```

This is a structural excerpt; declare the `primary` storage extension and actual receivers. Because the queue sets `wait_for_result`, upstream requests are acknowledged only once storage finishes writing. Removing the queue entirely causes the exporter to write synchronously once per incoming batch; this still preserves error reporting, yet does not coalesce requests into larger storage batches.

With Elasticsearch/OpenSearch, configure `write_mode: sync` so storage returns write errors to the exporter. Async mode can return success before bulk flushing finishes; when a subsequent flush fails, the error cannot propagate back to the OTLP client. For Cassandra and ClickHouse, Jaeger storage implementations write synchronously and return errors per Jaeger's durability documentation.

### Application Side: Finite Budgets

The application holds batches in SDK processor/exporter buffers. When Jaeger returns `Unavailable` or `503`, the SDK retries with backoff until one of these limits expires:

- Export timeout / caller deadline.
- OTLP exporter retry elapsed time.
- SDK processor buffer capacity.
- Process or host lifecycle.

Budgets depend on SDK language and version. Jaeger v2.23 cites Go as an example: the Batch Span Processor grants 30 seconds per export call and the OTLP exporter has a one-minute retry budget. Caller deadlines can cap actual total duration; never treat a Go SDK figure as the default for Java, .NET, Python, or all versions.

Conceptual example for an OTLP exporter in an OpenTelemetry Collector acting as a sender to Jaeger:

```yaml
exporters:
  otlp/jaeger:
    endpoint: jaeger-collector:4317
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m
    sending_queue:
      enabled: true
      queue_size: 5000
```

This illustrates an intermediate Collector, not Jaeger's storage exporter config. Tune retry/queue values based on exporter version, request timeouts, batches/second, and memory/disk capacity. If using a persistent queue, configure `file_storage` and a durable volume; in-memory queues do not survive restarts.

### When Is Direct Ingest Suitable?

Direct ingest is simple and offers low latency when storage is healthy, client SDKs have adequate buffers, and outages are brief. It fits when:

- The system tolerates finite SDK retry budgets.
- Client count is modest or storage has ample capacity.
- Errors can be returned to applications/agents when storage is temporarily unable to accept data.
- An independent durable log is not required to absorb long outages.

If a storage outage lasts longer than the SDK budget, unexported batches can be dropped when SDK retries expire or processes exit. Increasing retry times without enlarging buffers simply shifts risk into memory pressure.

## Model 2: Application → Collector → Kafka → Ingester → Storage

Kafka establishes a durable boundary between the Collector and storage. The Collector can acknowledge data once Kafka accepts the record; the Ingester can stop or retry storage while records remain safely in Kafka.

```mermaid
flowchart LR
    A[Application / SDK] -->|OTLP + sender retry| C[Jaeger Collector]
    C -->|Kafka producer retry| K[(Kafka topic)]
    K -->|consumer offset| I[Jaeger Ingester]
    I -->|storage retry| S[(Storage)]
    S -. write error .-> I
    I -. hold offset / retry .-> K
```

This model separates multiple budgets:

1. Applications or agents retry when unable to reach the Collector.
2. The Collector retries when Kafka brokers have not yet accepted records.
3. Kafka holds records within retention while the Ingester or storage experiences issues.
4. The Ingester retries storage writes and commits offsets only after records are durably processed.

These budgets protect distinct failure domains. Application retries do not replace Kafka retention; Kafka retention does not replace Ingester retries; infinite Ingester retries cannot save records if Kafka expires them before consumption.

### Sender-Side Budget to Collector

The application → Collector hop still relies on the SDK or agent retry budget. If the Collector is unavailable, clients must buffer batches and retry. If applications send to a local agent/sidecar, local networking may be more reliable, yet agent restarts or full disks remain failure modes to account for.

If an OpenTelemetry Collector gateway sits in between, the exporter from agent to gateway can use a sending queue and retries. A persistent queue backed by `file_storage` helps data survive restarts, though disk usage and queue capacity must be monitored. When full, the exporter may block or reject depending on configuration.

### Collector → Kafka Budget

The Kafka exporter acts as the sender on this hop. It needs retries when brokers are temporarily unavailable and a properly sized queue to absorb bursts. The Jaeger Kafka exporter builds on OpenTelemetry Collector Contrib; exporter docs recommend a Batch Processor and queued retries for throughput and resilience.

```yaml
processors:
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  kafka:
    brokers: [kafka-1:9092, kafka-2:9092, kafka-3:9092]
    sending_queue:
      enabled: true
      queue_size: 5000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 10m
    traces:
      topic: jaeger-spans
      encoding: otlp_proto

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [kafka]
```

Illustrative example; verify the Kafka exporter schema for the exact Contrib version built into Jaeger. If the Collector's retry budget or sending queue exhausts before the broker recovers, the exporter can return errors and data may be lost if no upstream buffer remains. Configure Kafka producer acknowledgements, replication factor, and min in-sync replicas so write confirmation matches desired durability.

Broker success does not mean data replicated to every replica if the producer uses weak acknowledgements. For stronger durability, evaluate `required_acks=all`, replication factor, `min.insync.replicas`, leader election, and ISR health per your Kafka version.

### Kafka Retention Budget

Kafka is a durable buffer, yet record retention is finite. To calculate how long an Ingester outage can be tolerated:

```text
Backlog volume (bytes) = ingress_rate (bytes/s) × outage_duration (s)

Approx buffer time = available Kafka capacity / ingress_rate

Backlog drain condition: ingest_rate_ingester > ingress_rate_collector
```

If the Ingester stops for 6 hours, the topic needs enough capacity and retention to hold accumulated data plus recovery and drain time. If retention is only 4 hours, older records can be deleted before the Ingester returns even though offsets have not advanced. Leave headroom for bursts, replication overhead, and actual record sizes.

Both time-based and size-based retention must be factored in. When using per-partition `retention.bytes`, total usable capacity depends on partition count; when using `retention.ms`, records can still be deleted upon aging out even while consumer lag remains high.

## Ingester → Storage Budget

This is what determines at-least-once delivery in a Kafka deployment. Because the Kafka receiver sits behind a durable log, on storage write failures the Ingester can leave offsets uncommitted so records are redelivered.

Jaeger v2.23 requires coordinating receiver and exporter:

- Kafka receiver: `message_marking.after: true` to mark offsets after pipeline processing; `on_error: false` so failed records are not skipped.
- Storage exporter: `retry_on_failure.max_elapsed_time: 0` so retries do not time out.
- Exporter queue: `wait_for_result: true` to wait on storage writes; `block_on_overflow: true` so a full queue waits rather than rejecting already-delivered Kafka records.
- Ingester pipeline: omit the Batch Processor, as it can acknowledge before storage writes finish.
- Storage: return errors on write failures; Elasticsearch/OpenSearch requires `write_mode: sync`.

Core configuration example:

```yaml
receivers:
  kafka:
    brokers: [kafka-1:9092, kafka-2:9092, kafka-3:9092]
    traces:
      topics: [jaeger-spans]
      encoding: otlp_proto
      initial_offset: earliest
    message_marking:
      after: true
      on_error: false

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
    retry_on_failure:
      enabled: true
      max_elapsed_time: 0
    queue:
      wait_for_result: true
      block_on_overflow: true
      sizer: bytes
      num_consumers: 1
      queue_size: 104857600
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304

service:
  pipelines:
    traces:
      receivers: [kafka]
      exporters: [jaeger_storage_exporter]
```

This example shows only the retry/durability portion; declare the storage extension and `primary` backend. `max_elapsed_time: 0` means the exporter does not discard batches after a finite retry window. This suits scenarios where Kafka retains records and offsets remain uncommitted. It does not mean the system can retry endlessly without capacity, retention, or poison-pill handling.

### Exporter Retry vs. Receiver `error_backoff`

The Kafka receiver provides `error_backoff` to retry failed records directly at the receiver. Jaeger documents this as an alternative to `retry_on_failure` on the storage exporter:

- Exporter retries keep retrying close to the failing component and can resend already-coalesced storage batches.
- Receiver `error_backoff` retries records in place; once its budget exhausts, it rewinds the partition to the failing record instead of pausing the partition.

Pick one strategy per the running version's guidance. Avoid enabling multiple unbounded retry layers arbitrarily, which prolongs processing times, obscures timeout behavior, and masks root causes.

If using exporter retries, Jaeger v2.23 notes that the Kafka receiver by default can pause partitions when the pipeline returns an error; a consumer group rebalance is then required to reassign partitions. With a single ingester replica, no rebalance occurs to restart the partition, making unbounded exporter retries necessary to prevent permanently wedged partitions.

## Poison Pills: Errors Retries Cannot Solve

Not all storage errors are transient. Documents permanently rejected due to mappings, invalid payloads, or backend limits fail on every attempt. This is a poison pill.

If the Ingester retries infinitely without a poison-pill policy, one bad record can pin a partition's offset forever. Two handling approaches exist:

1. **Drop:** configure storage `poison_pill_handling: drop` when policy permits discarding unwritable spans. Monitor dropped span counts and reasons.
2. **Dead-letter pipeline:** forward storage-rejected spans to a separate Kafka topic or sink for inspection, repair, and later replay.

With Elasticsearch/OpenSearch, Jaeger needs `write_mode: sync` to detect write failures. A dead-letter pipeline can set `poison_pill_handling: fail` so the exporter reports errors to the connector; the connector routes rejected spans to a separate pipeline. The dead-letter sink must confirm synchronously; the sink's sending queue must be disabled so the connector acknowledges only once the sink truly receives the data.

Never treat `max_elapsed_time: 0` as a blanket policy for every error. It suits transient failures; permanent errors require controlled drops or dead-lettering.

## Budgets Differ Across Deployment Models

| Model | Sender side | Intermediate layer | Storage/Ingester side | Primary outage buffer |
|---|---|---|---|---|
| App → Jaeger → Storage | Finite SDK/agent retries | Jaeger returns 503/Unavailable; storage exporter does not retry | Synchronous writes, `wait_for_result` | SDK buffer/retry budget |
| App → OTel Agent → Jaeger → Storage | SDK retries to agent; agent exporter retries/queues to Jaeger | Jaeger returns errors on storage write failure | Synchronous writes | Agent queue/WAL and SDK buffer |
| App → Jaeger Collector → Kafka → Ingester → Storage | SDK retries to Collector | Kafka exporter queue/retries and Kafka durability/retention | Unbounded Ingester retries, offset held until processed | Kafka retention and ingester retries |
| App → OTel Gateway → Jaeger Collector → Kafka → Ingester | SDK/agent and gateway exporters have separate budgets | Kafka producer retries | Ingester retries + Kafka retention | Per-hop persistent queues and Kafka |

Every hop needs a documented owner and budget. Do not simply sum timeouts into an end-to-end figure: hops operate concurrently, buffer in different units, and exhibit different failure modes. During a storage outage in Kafka mode, the Collector can still publish to Kafka so sender-side retries need not wait for storage recovery; outage tolerance depends primarily on Kafka retention and Ingester/storage recovery.

## Calculating Budgets Based on Traffic

### In-Memory or Disk Queues

If a queue has capacity `Q` bytes and arrival rate `R` bytes/second, outage absorption time is roughly:

```text
T_queue = Q / R
```

For example, a 20 GiB queue at 2 MiB/s ingestion holds roughly 2.9 hours ignoring overhead and assuming an empty queue at start. If the queue starts 50% full, remaining runway halves. For request/batch-counted queues, use batches/second instead of bytes/second.

### Kafka Retention

For Kafka, calculate physical capacity accounting for replication:

```text
Physical storage ≈ ingress_bytes_per_second
                   × retention_seconds
                   × replication_factor
                   + headroom
```

This is a rough estimate; compression, segment overhead, partition distribution, and retention policies alter actual disk usage. Size using actual broker-written bytes and replication factors.

### Post-Outage Drain Time

If backlog is `B` bytes, Ingester writes storage at `C` bytes/second, and Collector continues producing at `I` bytes/second:

```text
T_drain = B / (C - I), where C > I
```

If `C <= I`, the backlog never shrinks. During draining, Kafka retention must remain long enough so older records do not expire before being read. Storage must have capacity above normal ingestion rates to absorb both new arrivals and backlog draining.

## Monitoring Retry Budgets in Production

Retries cannot be managed solely by reading error logs. Monitor each layer:

| Layer | Signals to monitor | Signs budget is nearly exhausted |
|---|---|---|
| SDK/agent | Export failures, retry attempts, dropped spans, queue occupancy | Buffer near full, rising export timeouts or dropped spans |
| OTel Collector | `otelcol_exporter_queue_size`, `otelcol_exporter_queue_capacity`, send failures, enqueue failures | Queue near capacity, prolonged retries, enqueue failures |
| Kafka producer/broker | Produce errors, request latency, under-replicated partitions, disk usage | Rising producer retries, missing ISR, broker disk near full |
| Kafka consumer/Ingester | Consumer-group lag, offset progress, receiver errors, paused partitions | Steadily rising lag or stalled offsets |
| Storage exporter | Queue occupancy, write latency, retry errors, dead-letter/drop counts | Queue full, continuous retries, rising poison pills |
| Storage backend | Bulk rejections, write errors, disk watermarks, shard health | Backend rejecting writes or out of capacity |

Metric names vary across components and versions; check the internal telemetry enabled in your deployment. Also inspect topic/partition/offset logs when an Ingester stalls. Consumer lag directly from Kafka brokers is a crucial signal—do not rely solely on receiver metrics.

## Procedure for Choosing Retry Budgets

1. Identify which outage must be survived: client-to-collector, collector-to-Kafka, or ingester-to-storage.
2. Select target outage duration based on SLOs and incident history.
3. Measure ingestion rate in bytes/second and p95 batch size.
4. Compute required queue/Kafka capacity with headroom for bursts and draining.
5. Choose request timeouts and retry elapsed times leaving callers time to handle failures.
6. Choose persistent queues if data must survive restarts; verify durable volumes/disks.
7. For Kafka Ingesters, configure offset marking, exporter wait/retry, and poison-pill policy together.
8. Test storage outages and recovery in staging.
9. Verify zero trace loss, understand duplicate semantics, and measure drain time.
10. Set alerts before queues or retention approach dangerous thresholds.

## Hands-On Exercises: Comparing Direct Ingest and Kafka Buffering

### Exercise 1: Direct Ingest Under Storage Outage

1. Run the Jaeger Collector with an OTLP receiver and storage exporter configured with `wait_for_result: true`.
2. Ensure no Batch Processor exists in the traces pipeline and storage returns synchronous errors.
3. Send traces from an SDK with a known retry budget.
4. Temporarily make storage reject writes in the test environment.
5. Observe Jaeger returning `Unavailable`/`503` and the SDK retrying.
6. Restore storage before the SDK budget expires.
7. Verify traces are written; repeat with an outage longer than the budget to observe drops/export failures.

### Exercise 2: Kafka Ingester Under Storage Outage

1. Run the Collector publishing to a Kafka topic.
2. Run the Ingester with `message_marking.after: true`, `on_error: false`, `wait_for_result: true`, `block_on_overflow: true`, and unbounded retries.
3. Temporarily make storage reject writes.
4. Observe Kafka consumer lag growing while offsets do not advance past unwritten records.
5. Restore storage before Kafka retention expires.
6. Verify the Ingester retries, writes traces, and drains the backlog.
7. Compare tolerated outage duration against direct ingest.

### Exercise 3: Testing Poison Pills

1. In a test environment, craft a span/document permanently rejected by the backend.
2. Run with `poison_pill_handling: fail` and observe the partition stalling.
3. Switch to drop or dead-letter per policy.
4. Confirm the partition resumes and rejected records are counted/stored separately.
5. Confirm valid subsequent traces are not stuck.

Never stop storage, alter offsets, or inject poison pills in production as an exercise.

## Configuration Review Checklist

- [ ] Clearly diagrammed all hops: SDK, agent/gateway, Jaeger Collector, Kafka, Ingester, and storage.
- [ ] Each hop has an explicit retry budget, timeout, and queue capacity.
- [ ] Direct ingest returns storage failures to OTLP clients.
- [ ] Direct ingest does not retry on the storage exporter and hold requests open too long.
- [ ] Direct ingest uses synchronous storage writes without early-acknowledging Batch Processors.
- [ ] Client retry budget fits target outages and SDK buffers.
- [ ] Critical queues use persistent storage if restart survival is needed.
- [ ] Kafka producer retries, acknowledgements, replication, and retention are sized.
- [ ] Ingester commits offsets only after pipeline/storage processing succeeds.
- [ ] Ingester exporter uses `wait_for_result` and appropriate retries.
- [ ] Ingester queue overflow applies backpressure.
- [ ] No Batch Processor sits in the Ingester pipeline under at-least-once configuration.
- [ ] Storage reports true errors; Elasticsearch/OpenSearch uses `write_mode: sync`.
- [ ] Poison pills have an explicit drop or dead-letter policy.
- [ ] Alerts exist for consumer lag, queue occupancy, retry errors, and storage rejections.
- [ ] Tested outages both longer and shorter than retry budgets in staging.
- [ ] Measured drain time and verified Kafka retention is long enough.

## Principles to Remember

In direct ingest, Jaeger returns `Unavailable`/`503` on storage write errors and lets SDKs/agents retry within the sender's finite budget; the storage exporter does not retry at the Jaeger layer. In Kafka deployments, the Collector retries to brokers, Kafka holds records per retention, and the Ingester retries storage until success while committing offsets only after pipeline completion. Unbounded retries require durable buffers and a poison-pill policy; bounded retries require queues sized for target outages. Design budgets per hop, measure data rates, and test outages/restores rather than simply bumping retry counts.

## References

- [Jaeger v2 Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/) — direct OTLP retries, storage acknowledgements, Kafka Ingester offsets, retries, and dead-lettering.
- [Jaeger v2 Kafka Storage](https://www.jaegertracing.io/docs/2.23/storage/kafka/) — Collector/Kafka/Ingester, at-least-once delivery, partitions, and retention.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — storage exporter queues, `wait_for_result`, and pipeline configuration.
- [OpenTelemetry Collector Resiliency](https://opentelemetry.io/docs/collector/resiliency/) — sending queues, retries, persistent queues, and data loss scenarios.
- [OpenTelemetry Collector Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/) — exporter queues, retries, and diagnosing data loss.
- [OTLP Exporter Specification](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) — transient errors and exponential backoff retries.
