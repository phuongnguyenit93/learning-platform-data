# Rising Kafka Lag, Stalled Partitions, and Repeated Span Errors

When Jaeger v2 ingests traces via Kafka, Kafka acts as a buffer between the ingest tier and storage writes. Collectors or gateways publish trace records into a topic; ingesters in a consumer group read partitions and write spans into Jaeger storage. This pattern absorbs bursts and decouples telemetry intake rates from backend write rates, yet also introduces potential bottlenecks: producers, brokers, partition assignment, consumers, retries, offset commits, and storage.

Three symptoms frequently appear together: rising consumer lag, one or more partitions failing to advance offsets, and certain spans or batches repeatedly raising errors. They can be related without being identical. Rising lag shows consumers are falling behind log end offsets; a stalled partition shows consumers are making no progress on that partition; repeated span errors can stem from transient faults, permanent data errors, or a poison pill blocking processing.

Investigations must separate producer rates from consumer rates, pinpoint stalled partitions, locate failing records/traces, and inspect storage write and offset commit boundaries. Never reset offsets or delete topics before knowing which records remain unprocessed and whether replay is still possible.

## Kafka-Based Ingest Architecture

A common topology:

~~~mermaid
flowchart LR
    A["Application / OTel SDK"] --> B["OTLP Collector gateway"]
    B -->|"Kafka exporter"| K[("Kafka topic: traces")]
    K --> P0["Partition 0"]
    K --> P1["Partition 1"]
    K --> P2["Partition 2"]
    P0 --> I1["Ingester A"]
    P1 --> I2["Ingester B"]
    P2 --> I3["Ingester C"]
    I1 --> S[("Jaeger storage")]
    I2 --> S
    I3 --> S
    S --> Q["Jaeger Query"]
~~~

Roles:

- **Producer/gateway** receives OTLP, runs processors, and publishes records to the topic.
- **Kafka brokers** store records per partition and replication policy.
- **Consumer group** distributes partitions across ingesters.
- **Ingester** decodes records, forwards spans to storage exporters, and commits offsets.
- **Storage backend** stores traces for Jaeger Query searches.

Jaeger v2 is based on the OpenTelemetry Collector. Kafka receivers/exporters belong to Collector Contrib and are not necessarily bundled in every Jaeger v2 binary. Verify the component catalog of your running image. A common pattern uses a dedicated Collector Contrib deployment as the Kafka ingester forwarding OTLP to Jaeger v2 or writing via a supported storage component.

Kafka is a buffer, not a trace database. Jaeger Query normally reads from the storage backend rather than directly from Kafka. Consequently, consumer lag dropping to zero does not prove traces are queryable; confirm storage writes and the Query backend.

## Distinguish Producer Throughput and Consumer Lag

### Producer Throughput

Producer throughput is the rate data is published to the topic. Monitor at minimum:

- Records in per second.
- Bytes in per second.
- Record and batch sizes.
- Send errors, retries, and request latency.
- Record distribution across partitions.

One Kafka record can hold a batch of many spans. Thus, records/second does not equal spans/second. If batch size shifts, a steady record rate can still accompany a surge in byte rate and span rate.

### Consumer Throughput

Consumer throughput is the rate consumers read and process records. For Jaeger ingesters, distinguish:

1. Records fetched from Kafka.
2. Records decoded into OTLP data.
3. Spans passed through processors.
4. Storage exporter completing data writes.
5. Offsets committed.

A consumer can fetch fast while writing slowly to storage. Watching only fetch rates can give the impression consumers are keeping up while offset commits stay frozen.

### Consumer Lag

Lag is typically measured in records:

\[
\text{lag}_{p} = \text{log end offset}_{p} - \text{committed offset}_{p}
\]

Where `p` is the partition. Some tools display the next offset to read while others show the last processed offset; verify your tool's convention before comparing numbers.

Lag is the count of trailing records, not lost spans. Continuously rising lag indicates ingest rates exceed processing throughput or consumers are stuck. High but falling lag may simply indicate a backlog draining after a burst.

### Compare Inbound and Outbound Rates

If producers emit 8,000 records/sec while the consumer group processes 6,000 records/sec, the backlog grows by roughly 2,000 records/sec under simple conditions. If processing rate merely equals producer rate, the existing backlog will not shrink.

For backlogs to drain, post-recovery processing throughput must exceed ingest rates over a sustained window. Measure records/s, bytes/s, and spans/s because payloads are non-uniform.

| Observation | Possible interpretation |
| --- | --- |
| Producer rate rises, consumer rate flat | New traffic exceeds processing capacity |
| Producer rate flat, consumer rate drops | Slow storage, rebalances, decode errors, or retries |
| High fetch rate while committed offset stalls | Post-fetch processing or commit is blocked |
| Lag grows on a single partition | Hot partition, poison pill, or owner consumer stuck |
| Lag grows evenly across all partitions | Storage backend or whole consumer group lacks capacity |
| Lag falls yet traces do not appear | Check storage writes, routing, tenants, and Query |

## Partition Assignment and Consumer Groups

Within a consumer group, a partition is normally assigned to at most one consumer at a time. One consumer can own multiple partitions. Useful parallel consumer count is capped by active partition count.

Example topic with 6 partitions:

~~~mermaid
flowchart TD
    T["Topic traces: 6 partitions"] --> P0["P0"]
    T --> P1["P1"]
    T --> P2["P2"]
    T --> P3["P3"]
    T --> P4["P4"]
    T --> P5["P5"]
    subgraph G["Consumer group: jaeger-ingesters"]
      A["Ingester A: P0, P1"]
      B["Ingester B: P2, P3"]
      C["Ingester C: P4, P5"]
    end
    P0 --> A
    P1 --> A
    P2 --> B
    P3 --> B
    P4 --> C
    P5 --> C
~~~

Scaling to 8 ingesters on a 6-partition topic leaves at least 2 consumers idle with no partitions. With only 2 partitions, adding more consumers adds no parallelism to the group.

### Inspect Assignment

When a partition stalls, determine:

- Which consumer owns the partition?
- Is that consumer still sending heartbeats and polling Kafka?
- Did the process restart, get `OOMKilled`, or lose network connectivity?
- Is the consumer stuck processing an unusually slow record?
- Are rebalances occurring continuously?
- Do fetched, processed, and committed offsets differ?

A live consumer does not mean its partitions are advancing. It may be stuck inside a storage call, retry loop, deserialization, or a bad record it cannot clear.

### Rebalances and Partition Stalls

Rebalances occur when consumers join or leave a group, heartbeat timeouts fire, partition counts change, or membership destabilizes. During a rebalance, partitions are revoked and reassigned; processing can pause.

Common causes:

- Pod restarts or `OOMKilled` events.
- Rollouts taking multiple ingesters out of the group at once.
- Batch processing taking longer than the poll interval.
- Consumers blocked by storage timeouts or retries.
- Flaky networking between consumers and brokers.
- GC pauses or CPU throttling delaying heartbeats/polls.

Repeated rebalances cut into productive processing time and can cause record replays if writes succeeded before offset commits. Inspect group state, rebalance counts/durations, logs, and per-batch processing times.

Do not blindly raise timeouts. First determine whether consumers are slow due to CPU, GC, storage, or a permanent bad record.

## Poison Pills: Records Blocking Partition Progress

A poison pill is a record that consumers repeatedly fail to process. In trace pipelines, causes can include:

- Encoding mismatch, such as producer writing OTLP protobuf while consumer expects JSON.
- Truncated, corrupted, or invalid protobuf payloads.
- Schema or envelope changes unsupported by the consumer.
- Oversized records exceeding consumer/broker or decode limits.
- Attributes/values with types invalid for processors or exporters.
- A batch holding data rejected by storage mappings.
- Incompatible producer and consumer versions.

If consumers commit offsets only after successful processing, one bad record can cause the partition to re-read that exact offset repeatedly. Subsequent records in that partition cannot bypass the blocking record when processing offsets sequentially.

### Signs of a Poison Pill

- The same partition repeats the exact same offset in logs.
- The exact same decode or storage error recurs on each retry cycle.
- Consumers fetch records yet processed/committed offsets do not advance.
- Other partitions keep advancing normally.
- Restarting ingesters does not help; errors resume when the consumer returns to that offset.

Record topic, partition, offset, timestamp, consumer group, error class, and record size. Never log full span payloads if they may contain sensitive data.

## Deserialization and Schema Errors

Producers and consumers must agree on record encoding and structure. For OTLP protobuf, both sides must use matching `otlp_proto` encoding or the equivalent supported by the component. If producers emit JSON or custom envelopes, consumers must know how to decode them.

### Check Mismatches

1. Identify producer/exporter component and version.
2. Identify consumer/receiver component and version.
3. Verify topic and configured encoding on both ends.
4. Check record headers or envelopes if producers attach them.
5. Confirm producers publish valid OTLP payloads.
6. Compare a failing record against a good record in a test environment.

Do not inspect protobuf payloads with `kafka-console-consumer` and conclude bytes are corrupt merely because output is unreadable text. Console tools dump raw bytes without decoding OTLP protobuf unless given an appropriate formatter/schema.

### Schema Errors and Version Compatibility

If using a schema registry or custom envelopes, check subjects/versions, serializers, and compatibility policies. Without a schema registry, maintain explicit versioning for record formats and compatible producer/consumer rollout procedures.

Avoid changing encodings or envelopes on a topic holding an active backlog unless older consumers can read existing records. You may need a new topic and phased traffic migration.

## Retry Loops and Partition Impact

Retries must separate transient errors from permanent errors:

| Error class | Examples | Appropriate behavior |
| --- | --- | --- |
| Transient | Storage timeout, flaky broker/network | Retry with backoff and jitter |
| Overload | HTTP 429, bulk rejection, full queue | Backpressure, rate reduction, bounded retries |
| Record-permanent | Decode error, unsupported schema | Quarantine record, DLQ, or fix data |
| Configuration | Wrong endpoint, bad credentials | Fix configuration; avoid infinite retries |
| Payload/storage mapping | An attribute triggers mapping error | Inspect record, transform, or update mapping policy |

Retrying a permanently failing record indefinitely pins the partition at that offset. Synchronous retries in the main processing loop also stall good records queued behind it.

### Exponential Backoff and Jitter

For transient errors, use bounded exponential backoff with jitter so consumers do not retry in lockstep upon backend recovery. Cap attempt count or total retry duration per record. Once exceeded, route records to quarantine/DLQ if supported by your workflow.

Do not retry every error as if transient. Decode errors will not vanish after a few seconds; relentless retries only burn logs, CPU, and grow lag.

## Offset Commits and Acknowledgement Boundaries

One of the ingester's most critical choices is when to commit offsets. Distinguish Kafka producer acknowledgements, Kafka consumer acknowledgements, and Jaeger storage write outcomes.

### Producer Acknowledgements

Producers send records to Kafka and receive acks per `acks`, replication, and ISR configs. `acks=all` waits for in-sync replicas per broker/topic policy. That confirms Kafka accepted the record under its durability policy; it does not mean Jaeger storage wrote the spans.

### Consumer Offset Commits

An offset commit records where the consumer group will resume reading. It does not prove records were written successfully to storage. Consumers must choose a write/commit order matching their failure model.

| Order | Crash scenario | Outcome |
| --- | --- | --- |
| Commit offset first, then write storage | Crash after commit before write | Records can be skipped: risk of span loss |
| Write storage first, then commit offset | Crash after write before commit | Records can be re-read: risk of duplicates |

Many pipelines write to storage before committing offsets to prioritize avoiding data loss. This yields at-least-once semantics since Kafka and storage do not share a distributed transaction.

Kafka transactions do not automatically encompass Elasticsearch/OpenSearch or Jaeger backend writes. Never claim end-to-end exactly-once without cross-system transactional or idempotent mechanisms.

### Auto-Commit

Auto-commit commits offsets periodically independent of storage write completion. If a consumer enables auto-commit while processing asynchronously or batching over long durations, offsets can advance before data is persisted. Verify exact Kafka client/receiver semantics and enable auto-commit only when the component enforces safe boundaries.

When committing manually, commit only the highest contiguous offset processed cleanly in each partition. Never commit past a failing record without an explicit decision on how that record is handled.

## Backpressure and Queue Saturation

When storage runs slower than ingest rates, Collector/ingester queues fill. Once full, pipelines may block, retry, refuse, or drop data depending on config.

~~~mermaid
flowchart LR
    P["Kafka producer"] --> K[("Kafka topic")]
    K --> C["Kafka consumer"]
    C --> Q["Batch / sending queue"]
    Q --> W["Storage writer"]
    W --> S[("Jaeger storage")]
    S -. "slow or rejects writes" .-> W
    W -. "backpressure" .-> Q
    Q -. "consumer slows down" .-> C
    C -. "lag rises" .-> K
~~~

Indicators:

- Queue utilization near 100%.
- Increasing exporter send latency.
- Storage returning `429`, `5xx`, timeouts, or bulk rejections.
- Consumer processed rate lower than fetch rate.
- Kafka lag rising alongside storage latency.
- Memory/RSS climbing as batches or queues hold more spans.
- Refused/dropped spans rising when memory limiters or queues hit caps.

Backpressure is a protective signal, not something to remove by expanding queues endlessly. Larger queues only delay saturation while consuming more memory/disk.

### Pinpoint Storage Bottlenecks

Inspect the backend:

- Indexing/write throughput and bulk latency.
- Rejected requests, thread pool queues, and retries.
- Shard/partition health, disk watermarks, and compactions.
- Mapping errors or field type conflicts.
- Connection pools and network latency.
- CPU, heap, GC, and disk I/O.

If storage rejects spans due to fixed mapping conflicts, adding ingesters will not help. Fix mappings or transform rules before replaying.

## Ingester and Storage Rejections

Ingesters can read valid Kafka records while the storage exporter still fails—for example due to backend overload, read-only indexes, mapping conflicts, expired credentials, or oversized payloads.

Distinguish:

1. Kafka fetch succeeded.
2. Deserialization succeeded.
3. Processors accepted spans.
4. Storage exporter sent the request.
5. Storage backend accepted individual items or bulk requests.
6. Ingester committed the offset.

An HTTP 200 from a bulk endpoint does not prove every item in the bulk succeeded; inspect item-level errors. If an exporter merely logs an error and commits the offset anyway, failing spans are lost. If it refuses to commit on item errors, the same record/batch will be redelivered.

Check detailed logs while avoiding sensitive payloads. Retain trace ID/span ID, topic/partition/offset, error codes, backend indexes, and request correlation IDs sufficient for debugging.

## Repeated Span Errors and Duplicates

One span can appear multiple times in logs when a consumer retries the same record, without necessarily meaning Jaeger storage holds multiple copies. Conversely, one record can hold many spans and the whole batch gets retried.

### Recognizing Duplicates

Compare:

- Trace ID and span ID.
- Topic, partition, and offset.
- How many times the exporter resent the record/batch.
- Storage document ID or write key if used by the backend exporter.
- Ingest timestamps and write counts.

If identical trace ID/span ID pairs repeat from the same offset, replay/retry is likely. If span IDs differ, the application may be generating fresh spans per business retry rather than Kafka duplicating records.

### Idempotency

Duplicate reduction depends on the storage exporter:

- Preserve original trace IDs and span IDs during replays.
- Use deterministic document IDs when supported by the exporter/backend.
- Check whether the backend overwrites identical IDs or inserts new records.
- Never mint new trace/span IDs merely when replaying old records.
- Monitor duplicate rates and retry counts.

Do not assume every Jaeger storage backend or exporter is idempotent. Check exact implementation and write semantics for your running version.

## Metrics, Logs, and Signals to Correlate

### Kafka Brokers and Topics

Monitor:

- Bytes in/out and records in/out per topic.
- Log end offsets per partition.
- Under-replicated partitions and ISR changes.
- Request latency, produce/fetch errors.
- Disk usage, segment retention, and broker availability.
- Partition leader changes and offline partitions.

### Consumer Groups and Ingesters

Monitor:

- Lag per group and partition.
- Committed offsets and log end offsets.
- Records consumed/processed per second.
- Consumer assignments and partitions per consumer.
- Rebalance count/duration.
- Decode failures, processing failures, and retries.
- Storage write latency, failures, and item-level rejections.
- Queue utilization and dropped/refused spans.

### Collector/Jaeger Pipeline

Monitor receiver accepted/refused spans, exporter sent/failed spans, sending queue size/capacity, batch size and request duration, memory/CPU throttling/GC/goroutines, storage extension errors, and post-ingest Query trace availability.

Metric names vary across Kafka clients, Collector distributions, and Jaeger versions. Metrics like consumer records lag, consumed rate, or Collector accepted/sent spans can carry different names. Verify live metrics endpoints and labels before creating alerts.

### Logs to Keep for Investigation

Useful error logs include consumer group ID, topic, partition, and offset, consumer/Pod name, trace ID/span ID if decoded, error class and backend status, retry attempt/backoff, processing duration, and commit success/failure.

Never log full OTLP payloads by default; span attributes can contain personal data or sensitive secrets.

## Diagnosing with Kafka CLI

The commands below use standard Kafka distribution scripts. If your cluster enforces SASL/TLS, pass client properties from protected files—never pass passwords inline on the command line.

### View Topic Partitions and Leaders

~~~bash
kafka-topics.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --topic otel-traces-prod
~~~

Check partition count, leaders, replicas, and ISR. Leaderless partitions or shrinking ISRs can stall or fail producers and consumers.

### View Consumer Group Lag

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --group jaeger-ingesters-prod
~~~

Read each partition line for `CURRENT-OFFSET`, `LOG-END-OFFSET`, and `LAG`. If only one partition has high lag, focus on the consumer owning that partition and the record at the stalled offset.

### View Group State

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --group jaeger-ingesters-prod \
  --state
~~~

Commands and flags may vary by Kafka version. You can use `--members` or `--verbose` if supported by your CLI to view consumer membership and assignments.

### Compare Offsets per Partition

Compare committed offset against log end offset for the stalled partition. Record offsets before remediation. Never reset offsets solely because lag is high.

### Inspect Failing Records

If payloads are binary protobuf, do not read with console consumers and mistake unreadable bytes for corruption. Use a decoder/test consumer matching the exact encoding and read only a copy or in staging. Avoid creating new consumer groups reading from `earliest` on production topics if doing so adds heavy load or exposes sensitive data.

## Safe Handling When a Partition Stalls

### 1. Preserve Evidence Before Making Changes

Record topic, partition, consumer group and current offset, log end offset and lag, consumer owning the partition, error class/stack trace/retry count, trace ID/span ID if decoded, storage health/exporter latency, and remaining topic retention.

Save timestamped logs and metrics so post-fix states can be compared.

### 2. Classify the Fault

- Transient storage/broker error: restore backend or network; retain retries with backoff.
- Poison pill: quarantine record and fix decoder/schema/transform.
- Oversized payload: check producer batches, broker limits, consumer limits, and exporter payload limits.
- Rebalances: fix membership, timeouts, or slow processing causes.
- Storage rejections: fix mappings, quotas, index health, or credentials before replaying.

### 3. Quarantine Poison Pills

Prefer an audited DLQ/quarantine workflow:

1. Identify the exact record by topic/partition/offset.
2. Record metadata and failure reason.
3. Copy the raw payload to a restricted-access quarantine topic if safe to do so.
4. Confirm the record is durably persisted in quarantine.
5. Only then allow the consumer to skip/commit past the bad offset per approved procedure.
6. Fix data or consumer logic, then replay from quarantine.

Never commit past a poison pill before preserving a copy for investigation. Without a DLQ, pause the consumer group and arrange dedicated recovery instead of advancing offsets blindly.

### 4. Restore Consumers and Partition Assignments

Once the root fault is fixed, restart or roll out ingesters in a controlled way; confirm the group stabilizes and partitions are assigned; monitor processed rates and committed offsets; watch retries, queues, and storage write errors; scale consumers only if the topic has spare partitions and storage has capacity.

Restarting does not fix a poison pill; consumers return to the exact offset and repeat the error. Only restart after addressing the root fault.

## Offset Resets and Replays

Resetting offsets is risky because it shifts where the consumer group reads. Before acting, clarify whether the goal is replaying data or skipping records.

### Safety Rules

- Stop the consumer group or ensure no active consumers remain per CLI requirements.
- Record current offsets and back up records needing replay.
- Confirm retention has not deleted the data.
- Estimate replay volume and throughput.
- Use `--dry-run` if supported by your Kafka CLI.
- Run `--execute` only after double-checking topic, partition, group, and offset.
- Watch duplicates and storage capacity during replay.

Example previewing a reset to earliest:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1:9092 \
  --group jaeger-ingesters-prod \
  --topic otel-traces-prod \
  --reset-offsets \
  --to-earliest \
  --dry-run
~~~

The command above is a dry-run example only. Resetting an entire topic to earliest can replay huge volumes and introduce duplicates. During incidents, prefer resetting only the exact identified partition/offset rather than resetting the whole group reflexively.

When replaying a specific offset:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1:9092 \
  --group jaeger-ingesters-prod \
  --topic otel-traces-prod:2 \
  --reset-offsets \
  --to-offset 120000 \
  --dry-run
~~~

Verify `--to-offset` syntax and group-stop requirements for your exact Kafka version. Never execute before reviewing dry-run output and confirming the offset sits within existing log start/end bounds.

### Replay via a Separate Consumer Group

In some architectures, you can replay data into an isolated target storage/index using a fresh consumer group. This aids validation and avoids altering production offsets, though you must ensure it never overwrites production data accidentally. Keep groups, topics, storage namespaces, and write permissions strictly separated.

## Capacity, Retention, and Backlog Drain Capability

Kafka retention must outlast storage/ingester outages plus recovery time. If retention expires before backlogs clear, older records are deleted and cannot be replayed.

### Estimate Backlog Size

Simple estimate:

\[
\text{Backlog bytes} \approx \text{producer bytes/s} \times \text{outage seconds}
\]

Topic storage planning must also account for replication factor, segment/index overhead, payload variance, and headroom. For trace data, measure actual byte rates rather than extrapolating from average span counts.

### Backlog Drain Time

If consumers process at \(C\) bytes/s while producers keep writing at \(P\) bytes/s, the backlog drain rate is:

\[
\text{drain rate} = C - P
\]

Only when \(C\) exceeds \(P\) does the backlog shrink. Approximate drain time:

\[
\text{drain time} \approx \frac{\text{backlog bytes}}{C-P}
\]

This is a simplified estimate; real drain times depend on partition skew, record sizes, storage latency, retries, and rebalances.

### Retention Must Exceed the Recovery Window

Size retention for planned/expected outages, detection time, remediation time, backlog drain time, and safety margin. For poison pills or extended storage outages, maintain quarantine/DLQ and archiving plans.

Never increase retention without checking disk capacity and replication. Kafka brokers can run out of disk before retention expires segments.

## Staging Incident Lab

Practice in staging with isolated topics, consumer groups, and storage. Never inject poison pills into production topics.

### Preparation

- Test Kafka cluster with topic `otel-traces-lab`.
- OpenTelemetry Collector Contrib producer configured for OTLP protobuf.
- Dedicated Ingester/Collector Contrib consumer group.
- Jaeger v2 test endpoint and isolated storage namespace.
- Dashboard showing producer rate, consumer lag, per-partition offsets, exporter failures, and storage latency.

### Lab A: Consumer Capacity Below Producer Rate

1. Generate steady trace load.
2. Throttle CPU or reduce ingester count so consumer rate falls below producer rate.
3. Observe lag climbing over time.
4. Scale consumer replicas within the partition count limit.
5. Confirm throughput rises and lag drops while storage has headroom.
6. Restore resources after testing.

The goal is distinguishing insufficient consumer capacity from storage bottlenecks. If storage is already saturated, adding ingesters can worsen backend performance.

### Lab B: Partition Stall from a Poison Pill

1. Use a test producer to inject one record with incompatible encoding/schema into the lab topic.
2. Identify the failing partition and offset.
3. Observe repeating logs, stalled committed offsets, and rising lag on that partition.
4. Confirm other partitions keep advancing.
5. Stop the consumer group per runbook.
6. Back up/quarantine the failing record.
7. Fix encoding or decoder, then start consumers.
8. Confirm the partition advances past the offset and good records behind it process cleanly.

### Lab C: Storage Rejection and Retries

1. Inject controlled storage errors, such as reducing capacity or pointing to a test index rejecting mappings.
2. Observe exporter failures, retries, and queue utilization.
3. Confirm Kafka lag climbs when consumers cannot complete records.
4. Restore storage/mappings.
5. Monitor exporter sent spans, committed offsets, and Query traces.
6. Check duplicate behavior if a crash occurs after storage write yet before offset commit.

### Lab Completion Criteria

- Identified the lagging partition and owning consumer.
- Distinguished producer rate, fetch rate, processed rate, and commit rate.
- Located the failing record/offset.
- Explained acknowledgement and offset commit boundaries.
- Quarantined or replayed safely without losing evidence.
- Verified storage writes succeeded and traces are queryable.
- Confirmed lag drained once consumer throughput exceeded producer rate.

## Quick Diagnostic Table

| Symptom | Possible cause | Investigation action |
| --- | --- | --- |
| Lag rises evenly across all partitions | Consumer group under-provisioned or slow storage | Compare producer/consumer rates and storage latency |
| Lag rises on only one partition | Hot key, poison pill, or stuck consumer | Identify owner, offset, and repeating error |
| Committed offset stalls while fetch offset rises | Post-fetch processing or commit blocked | Inspect exporter/write/commit logs |
| Same offset fails repeatedly after restart | Poison pill or schema/encoding mismatch | Decode record in an isolated environment |
| Frequent rebalances | Pod restarts, timeouts, or overly slow processing | Check group state, heartbeats, polls, and resources |
| Consumer rate drops as storage latency rises | Backend backpressure | Check rejections, bulk queues, disk, and mappings |
| Queues nearly full, memory climbing | Storage cannot keep up or oversized queues | Recover backend, use bounded queues and backpressure |
| Span errors repeat while offsets advance | Exporter retries or app minting fresh spans | Compare trace/span IDs and Kafka offsets |
| Lag drops yet traces are missing | Premature offset commits, filters/drops, or storage write errors | Check commit boundaries and exporter outcomes |
| Duplicate traces after replay | At-least-once delivery or offset resets | Check idempotency and stable span IDs |
| Unable to replay old offsets | Retention already purged segments | Check log start offsets and archives |

## Best Practices

- Monitor producer throughput, consumer processed rate, and per-partition lag.
- Never mistake fetch rate for storage write success or committed progress.
- Use the same group ID for ingesters sharing load on a topic.
- Ensure partition counts match needed parallelism; do not scale consumers beyond partition count expecting higher throughput.
- Inspect rebalances, consumer ownership, and poll/processing times when partitions stall.
- Separate transient errors from permanent errors; never retry poison pills endlessly.
- Log topic/partition/offset and error class to pinpoint stuck records.
- Standardize encoding/schemas between Kafka producers and receivers.
- Commit offsets only after your chosen processing boundary; understand loss vs. duplicate tradeoffs.
- Never assume Kafka transactions span Jaeger storage.
- Use audited DLQ/quarantine workflows before skipping bad records.
- Keep trace IDs/span IDs stable during replays and verify storage idempotency.
- Monitor storage rejections, queue saturation, memory, and exporter latency.
- Size retention for outages and recovery windows; watch broker disk/replication.
- Reset offsets only after recording state, checking dry-run output, and confirming partitions/offsets.
- Test replays, rebalances, poison pills, and storage outages in staging.
- Verify traces are queryable in Jaeger after lag drains.

## References

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Deployment and configuration](https://www.jaegertracing.io/docs/2.23/deployment/)
- [OpenTelemetry Collector Contrib – Kafka Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/kafkareceiver)
- [OpenTelemetry Collector Contrib – Kafka Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/kafkaexporter)
- [Apache Kafka – Consumer Groups](https://kafka.apache.org/documentation/#intro_consumers)
- [Apache Kafka – Topic configuration](https://kafka.apache.org/documentation/#topicconfigs)
- [Apache Kafka – Consumer configuration](https://kafka.apache.org/documentation/#consumerconfigs)
- [Apache Kafka – Operations](https://kafka.apache.org/documentation/#operations)
