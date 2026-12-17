# Data Replay, Duplicate Spans, and Backend Idempotency

Kafka is commonly placed between the telemetry-receiving Collector and the service writing traces into Jaeger. This buffer layer absorbs bursts, decouples application send rates from storage write rates, and preserves messages while the backend experiences temporary outages. However, when a consumer restarts, offsets are rewound, or batches are re-sent after timeouts, the same span can be processed multiple times. If the backend cannot write repeatedly in a safe manner, replay can create duplicate data, skew query results, or inflate storage costs.

In Jaeger v2, traces pass through an OpenTelemetry Collector pipeline and are written to storage via an appropriate exporter or storage component. Kafka is a transport buffer layer; it does not automatically guarantee that writes into OpenSearch, Elasticsearch, or another backend occur exactly once. You must explicitly design offset semantics, retries, durable write acknowledgments, and span identification. This article explains how to replay Kafka data, identify duplicate spans, and build idempotent workflows so replay does not corrupt trace data.

## 1. Kafka Buffering Flow and Where Duplicates Arise

A reference architecture uses an upstream Collector writing OTLP spans to Kafka, after which a consumer reads the topic and forwards data to Jaeger v2:

```mermaid
flowchart LR
    A["Application / OTLP"] --> B["Telemetry-receiving Collector"]
    B --> C["Kafka exporter"]
    C --> D["Kafka topic"]
    D --> E["Kafka receiver / consumer"]
    E --> F["Jaeger v2 pipeline"]
    F --> G["Storage exporter"]
    G --> H["Jaeger storage"]
    H --> I["Jaeger Query / UI"]
```

Kafka retains messages by partition and offset. Consumer groups track committed offsets per partition. Duplicates can arise when producers re-send messages after timeouts, consumers succeed in writing to storage but crash before committing offsets, consumers commit before durable storage writes, operators rewind offsets, a dedicated replay consumer group re-reads the topic, or upstream layers retry batches after partial success.

Distinguish duplicate Kafka messages from duplicate spans. One message can hold many spans; two messages at different offsets can carry the same trace ID and span ID. Conversely, a single trace legitimately contains many spans sharing the same service and operation yet having distinct span IDs. Duplicates cannot be detected purely by operation name, close timestamps, or trace ID alone.

## 2. Identifying a Span vs. a Kafka Message

A span belongs to a trace. The standard identifier used to recognize the same span is the pair:

```text
(trace_id, span_id)
```

In multi-tenant systems or shared storage namespaces, include the tenant scope if the backend partitions data by tenant:

```text
(tenant_id, trace_id, span_id)
```

The following attributes are not reliable span identity keys on their own:
- `service.name`: one service produces huge numbers of spans.
- `span.name` or operation: many requests share the same operation name.
- `start_time`: multiple spans can start simultaneously or share timestamp resolution limits.
- `parent_span_id`: multiple child spans can share one parent.
- Kafka offset: identifies a message's position in a partition, not span identity.

It is normal for one trace to have multiple spans with the same service and operation. Two spans with the same trace ID but different span IDs are also normal. Only when both trace ID and span ID collide within the same data scope is there a basis to treat them as a re-sent span.

If the same identifier appears with different payloads, do not overwrite automatically without investigating. The application may have regenerated span IDs improperly, instrumentation may have mutated data after initial export, or a transform layer may have altered attributes. Compare start/end times, parent span ID, kind, status, attributes, and events to determine whether this is a replay of the same payload or a data conflict.

## 3. What Kafka Guarantees and What It Does Not

Kafka stores messages by partition with monotonically increasing offsets. Consumer groups track committed offsets per partition. Three semantics are commonly discussed:

| Semantics | Operation Order | Primary Risk |
|---|---|---|
| At-most-once | Commit offset before processing or writing storage | Messages can be lost if the process stops before writing |
| At-least-once | Write storage first, then commit offset | Messages can be re-read and create duplicates |
| Exactly-once within Kafka | Coordinated read/write transactions across Kafka topics where supported | Does not automatically cover writes to external storage outside Kafka |

For traces, at-least-once is usually easier to manage when data loss is unacceptable. In exchange, the storage sink must tolerate a span being re-sent. Committing offsets before storage acknowledgment risks losing spans. Acknowledging storage before committing risks replaying spans after failures. Sink idempotency turns re-writes into safe operations.

Producer idempotence also has a narrow scope. Configuring an idempotent producer handles certain producer retries within the same session/sequence without creating duplicates in the Kafka log per broker semantics. It does not eliminate duplicates caused by applications generating new messages, consumers replaying old offsets, or repeated storage writes.

Kafka transactions can ensure a group of Kafka read and write operations execute transactionally. However, when a consumer writes to OpenSearch, Elasticsearch, or Jaeger storage, that external operation does not join Kafka's transaction. Achieving cross-system exactly-once requires a coordination protocol supported by both systems; in practice, idempotent sinks are simpler and more reliable.

## 4. Offsets, Partitions, and Consumer Groups During Replay

An offset is a message's position within one partition. Topics span multiple partitions, so no single offset represents the entire topic. When replaying, specify the partitions and offset ranges to read.

Consumer groups keep separate offsets per partition. Rewinding offsets makes the group re-read messages from that position. If live consumers are active, pause or stop the group properly before altering offsets so other consumers do not keep committing new positions and overwrite replay targets.

A dedicated replay consumer group can re-read data without altering the live group's offsets. However, the replay group and live group may both write into the same storage. When they do, the same span can be written twice. Separating consumer groups only isolates read progress; it does not prevent backend duplicates.

Before replaying, determine topic, partitions, start and end offsets, consumer group, live consumer state, target backend, idempotency policy, message/span verification methods, and how to halt replay. Record committed offsets before taking action.

Do not use `latest` when recovering historical data; `latest` starts from the newest position per consumer semantics. Do not blindly use `earliest` either, as it can re-read everything left in retention, generating huge duplicate volumes and backend load.

## 5. When Is Data Replay Needed?

Replay is typically required when backend storage has been down longer than exporter retry budgets; mappings or permissions were fixed; consumers experienced processing errors; data needs verification after pipeline changes; data is migrated from an old topic to a new topic; or a trace range must be reloaded after index loss.

Before replaying, confirm messages still exist within Kafka retention. If data expired past retention or a compacted topic removed older messages, rewinding offsets cannot recover spans missing from the log. If storage accepted part of a batch before an incident, replaying the whole batch re-sends spans that already succeeded.

Do not replay an entire topic simply because one trace is missing in Jaeger. First verify whether the fault lies in consumers, exporters, or storage; the trace may have been sampled out, filtered, searched in the wrong time range, or broken by context propagation. Replaying stored data cannot recreate spans that were never exported.

## 6. Why Does Replay Create Duplicate Spans?

A common scenario:

1. Consumer reads message at partition 2, offset 850.
2. Consumer sends spans to Jaeger storage.
3. Backend writes the documents successfully.
4. Consumer stops before committing offset 851.
5. Consumer group restarts and re-reads offset 850.
6. The same spans are sent to storage a second time.

This is the failure window between storage writes and offset commits. It cannot be eliminated merely by reordering commits. Committing before storage risks data loss; committing after storage creates repeat-write potential. The standard solution is accepting at-least-once and making sink writes idempotent.

Another scenario is an operator running an independent replay consumer group. The live group already wrote offset 850, while the replay group also reads offset 850 and pushes the same spans into the backend. Both consumers operate faithfully on their respective offsets; duplicates appear because the same data was processed twice.

Additionally, producers can publish the same payload twice under two different Kafka offsets. Hence, offsets cannot replace trace ID/span ID when detecting duplicates in storage.

## 7. Designing Idempotency at the Storage Sink

An idempotent write yields the same end state whether executed once or multiple times with identical data. For immutable spans, a common pattern derives a deterministic document identifier from trace ID and span ID, then writes using controlled upsert or overwrite semantics.

Key concept:

```text
document_key = tenant_id + ":" + trace_id + ":" + span_id
```

If the same span arrives again with the same payload, the backend can update the existing document instead of creating a new one, provided the storage integration supports deterministic document IDs. Without multi-tenancy, the key scope must match how Jaeger organizes indexes and data partitions.

Do not manually alter document IDs in Jaeger-managed indexes. The Jaeger storage plugin dictates schemas, indexes, IDs, and how Query loads traces. Writing directly into OpenSearch/Elasticsearch with custom IDs risks creating incompatible documents unreadable by Jaeger Query. Use supported storage plugins/APIs or an intermediate sink with an explicit contract.

Verify against your exact backend and Jaeger version: whether the storage plugin uses deterministic or random IDs for spans; whether writes use create, index, update, or bulk; whether re-sending the same span overwrites, conflicts, or creates a new document; how partial bulk failures are reported and retried; whether Query exposes duplicates; and whether supported APIs exist to inspect or clean duplicates.

Do not assume OpenSearch/Elasticsearch automatically deduplicates by trace ID. Two documents with the same trace ID are normally valid because one trace contains many spans. Deduplication must rely on span identity and explicit write semantics.

## 8. Handling Identical Span IDs with Different Payloads

If the same `(trace_id, span_id)` pair appears with differing payloads, define a conflict policy. You can compare fingerprints computed from immutable fields like start time, end time, parent span ID, span kind, and normalized attributes/events.

Handling options:
- **Identical payload:** treat as a retry/replay of the same span and write idempotently.
- **Differs only in non-critical fields:** determine which layer normalizes or enriches metadata; do not blindly pick the newest copy without a rule.
- **Differs in timing or parent:** treat as a data conflict requiring investigation; identical IDs with different structures corrupt traces.
- **Different tenants:** never merge records if tenant is part of the identity scope.
- **Different schema versions:** perform explicit migration/normalization before replay.

Do not use Kafka receive timestamps or replay time to decide which copy wins. Replay can run hours after span creation. Use the span's original timestamp and schema version metadata for investigation. If both copies must be kept for analysis, store conflicting copies in a DLQ or quarantine store rather than silently overwriting primary data.

## 9. Order of Storage Writes and Offset Commits

Consumers must coordinate sink writes with offset commits. Under at-least-once, the typical sequence is:

```mermaid
sequenceDiagram
    participant K as Kafka
    participant C as Consumer
    participant S as Jaeger storage
    K->>C: Read message at offset N
    C->>S: Write span / batch
    S-->>C: Confirm durable write
    C->>K: Commit offset N+1
    Note over C,S: If crash occurs before commit, message may be re-read
```

If a crash happens after storage confirms but before commit, the message replays. An idempotent sink ensures the repeat write creates no extra records. If the offset commits before storage confirms, a crash or write failure loses data because Kafka considers the message handled.

"Storage confirms" must be interpreted per backend semantics. Receiving an HTTP response does not necessarily mean every item in a bulk request succeeded. Consumers should only commit when the exporter confirms batch success per component contract, including partial failure handling. If the exporter returns only an aggregate error, know whether it reflects the entire batch or a subset.

Not every Kafka receiver/Collector exporter exposes span-level offset commit hooks. Some components manage offsets internally after batch processing. Check semantics for your receiver and sink versions; do not apply the sequence above literally if your component lacks the corresponding hooks.

## 10. Partition Keys and Span Ordering

Producers can select partitions via keys. For traces, using trace ID as the key routes messages of the same trace to the same partition, keeping per-partition message order and supporting trace-level routing to one consumer within a consumer group.

However, arrival order does not equal span chronological order. Child spans can be exported before parent spans; batching, retries, and async work decouple message order from start/end times. Jaeger reconstructs traces from trace ID, span ID, parent relationships, and timestamps; do not depend on message order to build the span tree.

Note:
- If each message holds multiple traces, keys must align with actual payload structure or partitioning strategy.
- Increasing partition counts changes key hash outcomes for new messages; spans of an in-flight trace risk routing to different partitions if topology changes mid-trace.
- A partition is handled by one consumer in a group at a time, yet another consumer group can re-read the same messages.
- Kafka guarantees order within a partition, not across the entire topic.
- Do not use compacted topics keyed solely by trace ID when retaining all spans; compaction can drop earlier messages sharing the same key.

For immutable span topics, time-based retention with `cleanup.policy=delete` is generally better than trace-ID compaction. If a separate state topic requires compaction, explicitly define which state entity each key represents—never apply it blindly to span streams needing every message kept.

## 11. Illustrative Producer and Consumer Configurations

Producers should use write acknowledgments matching Kafka durability and idempotence to curb producer-layer retry duplicates. Conceptual example:

```properties
acks=all
enable.idempotence=true
retries=2147483647
max.in.flight.requests.per.connection=5
compression.type=zstd
```

Specific values must match Kafka version, client library, and latency requirements. `acks=all` only matters alongside topic/broker replication and `min.insync.replicas`; if ISR is insufficient, producers receive errors rather than achieving desired durability. Idempotent producers do not prevent consumer-side replay duplicates.

Consumers should commit offsets after sinks confirm batch success when at-least-once is desired. Commit mechanics, auto-commit, and rebalance handling depend on the receiver/client. Do not enable auto-commit blindly when Jaeger storage writes can take longer than the commit interval.

Example consumer properties to evaluate:

```properties
enable.auto.commit=false
isolation.level=read_committed
max.poll.records=500
```

`read_committed` is only needed when producers use Kafka transactions and consumers must skip uncommitted or aborted transactions. It does not make OpenSearch/Elasticsearch writes exactly-once. `max.poll.records` and processing time must fit within `max.poll.interval.ms`; if storage writes drag too long, consumers look inactive, partitions rebalance, and messages get reprocessed.

These snippets show Kafka client properties, not complete Jaeger v2 configurations. Exact field names and config wiring depend on the Kafka receiver/exporter packaged in your Collector distribution.

## 12. Safe Replay Procedure in Production

Before replaying, bound the scope and prevent two consumers from processing data unexpectedly at the same time.

1. **Confirm root cause:** know why data needs replay and verify the backend is ready.
2. **Snapshot offset state:** record committed offsets per partition and consumer group.
3. **Define replay range:** select partitions, start offsets, and end offsets; avoid rewinding the whole topic if only a small window failed.
4. **Check retention:** verify messages still exist and compaction has not pruned them.
5. **Check live consumers:** pause or isolate groups appropriately to avoid races during offset edits.
6. **Choose replay method:** use a separate replay group or dedicated replay topic; recognize a separate group can still create sink duplicates.
7. **Verify idempotency:** confirm how storage handles duplicate trace ID/span ID writes.
8. **Run a small test:** replay one partition or a short offset window, checking span counts and trace IDs.
9. **Monitor backend:** watch bulk rejections, indexing latency, disk, queues, and search latency.
10. **Scale up carefully:** raise replay speed only if the backend stays healthy and duplicates stay controlled.
11. **Reconcile results:** look up sample trace IDs in Jaeger and confirm spans are not duplicated unexpectedly.
12. **Restore live state:** return consumer groups and offsets to operational steady state; log all actions.

Never reset offsets directly on an active live consumer group without verifying partition ownership. Resets can be overwritten by fresh commits or cause concurrent duplicate processing. If replaying a slice while live traffic continues, prefer a rate-limited controlled replay flow into an idempotent sink.

## 13. Rate-Limiting Replay and Protecting Live Traffic

Replay can trigger massive bursts because historical data reads much faster than original ingestion rates. Dumping everything back into Jaeger at once can spike indexing pressure, bulk rejections, heap, and disk I/O. Live spans then suffer latency or loss even though replay aimed to recover data.

Safeguards:
- Cap consumer concurrency and records per poll.
- Throttle export rates or batch sizes.
- Use dedicated quotas or pipelines for replay where supported.
- Prioritize live traffic when storage nears saturation.
- Track consumer lag, queue age, bulk rejections, and Query latency.
- Ramp replay speed incrementally after the backend stabilizes.
- Halt replay if error rates or queues breach predefined thresholds.

Do not raise consumer count, batch size, and bulk concurrency simultaneously without measuring impact. Replay can warm caches or create many small segments; backends need time to merge and stabilize after heavy writes. Schedule replays off-peak if workloads cannot be isolated.

If Kafka retention is nearing expiration, balance the risk of losing messages from the topic against overloading storage. You can copy an affected range to a separate replay topic or durable archive before retention expires, preserving trace ID/span ID, timestamps, headers, and schema version.

## 14. Inspecting Duplicates in Jaeger and the Backend

When suspecting duplicate spans, do not just count trace IDs. Since a trace holds many spans, seeing the same trace ID repeatedly is normal. Inspect `(trace_id, span_id)` pairs within the tenant/index scope and compare payloads.

Verification steps:
1. Pick a trace ID showing anomalies.
2. Load trace details and record span IDs, parent span IDs, and start/end times.
3. Identify which span IDs repeat in raw data or query results.
4. Compare payloads of records sharing the same identity.
5. Check Kafka topics for duplicate messages at different offsets or overlapping replay ranges.
6. Check consumer groups, committed offsets, retries, and rebalance timestamps.
7. Check storage document IDs and plugin write operations.
8. Verify whether duplicates distort span counts or merely reflect send-attempt metrics/logs.

If the Jaeger UI hides duplicates, that does not prove the backend lacks duplicate documents; Query or storage plugins may group or deduplicate during reads. Conversely, higher span counts do not always mean duplicates if instrumentation added new spans. Use supported storage APIs and tools for your backend rather than editing Jaeger indexes directly without understanding schemas and consistency.

## 15. Incident Example: Consumer Crash After Storage Write

A Kafka consumer reads a 100-message batch, converts them to spans, and sends them to Jaeger storage. The backend writes all 100 spans successfully. Immediately afterward, the process restarts before committing offsets. When the consumer group resumes, the batch is re-read and re-sent.

If storage assigns random document IDs, extra documents appear for those spans. If storage uses deterministic IDs with upsert/index semantics, re-writes overwrite the same documents. If the backend uses strict `create` operations, the second write may return conflicts. Exact outcomes depend on the storage plugin and backend; test rather than assume.

Handling workflow:
1. Identify the batch's partition/offsets and committed offsets before/after restart.
2. Inspect exporter logs to see whether the backend confirmed full or partial success.
3. Sample several trace IDs/span IDs from the batch and inspect storage.
4. Determine whether writes are idempotent.
5. If duplicates exist, evaluate cleanup via supported APIs or migration tools.
6. Resume consumers only once storage is healthy and retry policies are clear.
7. Add crash-window tests to staging suites to verify future behavior.

The takeaway is that "written but uncommitted" windows cannot be eliminated via offset mechanics alone. You need idempotent sinks or cross-system transaction protocols supported by both sides. For storage outside Kafka, idempotent writes are the practical choice.

## 16. Monitoring and Alerting During Replay

Replay requires visibility across Kafka, Collectors, and Jaeger storage:

| Layer | Metrics | Signals to Watch |
|---|---|---|
| Kafka producer | Send errors, retries, record errors | Producer retrying constantly or broker failing acks |
| Kafka topic | Bytes/messages in, partition skew, retention | One partition surging or data nearing retention expiry |
| Consumer | Lag, committed offsets, rebalances, processing time | Lag stalled or partitions changing owners repeatedly |
| Collector | Accepted/refused spans, queue size, export failures | Spans rejected or queues growing |
| Storage exporter | Bulk success/failure, retries, timeouts | Write failures or partial success |
| OpenSearch/Elasticsearch | Indexing rejections, heap, disk, shard health | Backend failing to keep up with replay |
| Jaeger Query | Trace lookup success, query latency | Traces unqueryable after writes |

Specific metrics vary by version and component. Use live telemetry emitted by your Kafka client, Collector, and backend; never assume metric names from another distribution. Build a dedicated replay dashboard to distinguish recovery load from live ingestion.

Define replay circuit-breaker thresholds beforehand—such as storage queue saturation, rising bulk rejections, uncontrolled lag growth, or live ingestion refusing spans. When halting, record the last processed offset and in-flight batch state so replay can resume accurately.

## 17. Dead-Letter Topics and Replaying Failed Messages

When a message fails past configured retry limits, route it to a dead-letter topic to isolate it from the main stream. The DLQ should retain the original payload, source topic/partition/offset, trace ID, span ID, failure timestamp, error type, and retry count. This metadata reveals whether rejection happened at the receiver, processor, or storage exporter and correlates with backend logs.

Never auto-replay DLQ messages endlessly back into the same pipeline without fixing root causes. If the failure stems from mapping conflicts, expired credentials, or schema mismatches, replay repeats the error and bloats the DLQ. Classify errors first, fix configuration or normalize payloads, test one message in staging, and only then replay in small batches.

When replaying from a DLQ, preserve original trace ID, span ID, timestamps, and Resource attributes. Use a separate consumer group or replay topic to track progress, keeping in mind that separate groups do not prevent storage duplicates. Sinks still require idempotency; DLQs also require proper retention, access controls, and encryption because trace payloads can carry sensitive data.

## 18. Safe Replay Checklist

- Know the exact topic, partitions, and offsets to replay.
- Saved initial committed offsets for every partition.
- Confirmed data still exists within retention and has not been compacted away.
- Identified live consumers and how to prevent unintended overlapping processing.
- Understood at-least-once semantics, offset commits, and retries.
- Did not confuse producer idempotence or Kafka transactions with exactly-once writes to external storage.
- Used `(trace_id, span_id)` and proper tenant scope to identify spans.
- Verified whether the Jaeger storage plugin performs idempotent writes.
- Avoided writing directly to Jaeger indexes with custom schemas.
- Tested replay on a small range and inspected partial success handling.
- Rate-limited replay to protect live traffic and storage.
- Monitored consumer lag, retries, duplicates, bulk rejections, and query latency.
- Prepared procedures to pause, resume, and roll back offset changes.
- Inspected sample trace IDs post-replay to confirm no unintended duplication.

Kafka helps buffer and replay telemetry, yet replay can send the same span to Jaeger multiple times. Under at-least-once semantics, crash windows between storage writes and offset commits must be anticipated. Using stable span identifiers, verifying Jaeger storage plugin write semantics, controlling offsets, and throttling replay makes re-delivery safe. Where idempotency cannot be guaranteed, isolate data, measure duplicates, and replay in small increments to avoid corrupting traces or overloading backends.
# Data Replay, Duplicate Spans, and Backend Idempotency

Kafka is commonly placed between the telemetry-receiving Collector and the service writing traces into Jaeger. This buffer layer absorbs bursts, decouples application send rates from storage write rates, and preserves messages while the backend experiences temporary outages. However, when a consumer restarts, offsets are rewound, or batches are re-sent after timeouts, the same span can be processed multiple times. If the backend cannot write repeatedly in a safe manner, replay can create duplicate data, skew query results, or inflate storage costs.

In Jaeger v2, traces pass through an OpenTelemetry Collector pipeline and are written to storage via an appropriate exporter or storage component. Kafka is a transport buffer layer; it does not automatically guarantee that writes into OpenSearch, Elasticsearch, or another backend occur exactly once. You must explicitly design offset semantics, retries, durable write acknowledgments, and span identification. This article explains how to replay Kafka data, identify duplicate spans, and build idempotent workflows so replay does not corrupt trace data.

## 1. Kafka Buffering Flow and Where Duplicates Arise

A reference architecture uses an upstream Collector writing OTLP spans to Kafka, after which a consumer reads the topic and forwards data to Jaeger v2:

```mermaid
flowchart LR
    A["Application / OTLP"] --> B["Telemetry-receiving Collector"]
    B --> C["Kafka exporter"]
    C --> D["Kafka topic"]
    D --> E["Kafka receiver / consumer"]
    E --> F["Jaeger v2 pipeline"]
    F --> G["Storage exporter"]
    G --> H["Jaeger storage"]
    H --> I["Jaeger Query / UI"]
```

Kafka retains messages by partition and offset. Consumer groups track committed offsets per partition. Duplicates can arise when producers re-send messages after timeouts, consumers succeed in writing to storage but crash before committing offsets, consumers commit before durable storage writes, operators rewind offsets, a dedicated replay consumer group re-reads the topic, or upstream layers retry batches after partial success.

Distinguish duplicate Kafka messages from duplicate spans. One message can hold many spans; two messages at different offsets can carry the same trace ID and span ID. Conversely, a single trace legitimately contains many spans sharing the same service and operation yet having distinct span IDs. Duplicates cannot be detected purely by operation name, close timestamps, or trace ID alone.

## 2. Identifying a Span vs. a Kafka Message

A span belongs to a trace. The standard identifier used to recognize the same span is the pair:

```text
(trace_id, span_id)
```

In multi-tenant systems or shared storage namespaces, include the tenant scope if the backend partitions data by tenant:

```text
(tenant_id, trace_id, span_id)
```

The following attributes are not reliable span identity keys on their own:

- `service.name`: one service produces huge numbers of spans.
- `span.name` or operation: many requests share the same operation name.
- `start_time`: multiple spans can start simultaneously or share timestamp resolution limits.
- `parent_span_id`: multiple child spans can share one parent.
- Kafka offset: identifies a message's position in a partition, not span identity.

It is normal for one trace to have multiple spans with the same service and operation. Two spans with the same trace ID but different span IDs are also normal. Only when both trace ID and span ID collide within the same data scope is there a basis to treat them as a re-sent span.

If the same identifier appears with different payloads, do not overwrite automatically without investigating. The application may have regenerated span IDs improperly, instrumentation may have mutated data after initial export, or a transform layer may have altered attributes. Compare start/end times, parent span ID, kind, status, attributes, and events to determine whether this is a replay of the same payload or a data conflict.

## 3. What Kafka Guarantees and What It Does Not

Kafka stores messages by partition with monotonically increasing offsets. Consumer groups track committed offsets per partition. Three semantics are commonly discussed:

| Semantics | Operation Order | Primary Risk |
|---|---|---|
| At-most-once | Commit offset before processing or writing storage | Messages can be lost if the process stops before writing |
| At-least-once | Write storage first, then commit offset | Messages can be re-read and create duplicates |
| Exactly-once within Kafka | Coordinated read/write transactions across Kafka topics where supported | Does not automatically cover writes to external storage outside Kafka |

For traces, at-least-once is usually easier to manage when data loss is unacceptable. In exchange, the storage sink must tolerate a span being re-sent. Committing offsets before storage acknowledgment risks losing spans. Acknowledging storage before committing risks replaying spans after failures. Sink idempotency turns re-writes into safe operations.

Producer idempotence also has a narrow scope. Configuring an idempotent producer handles certain producer retries within the same session/sequence without creating duplicates in the Kafka log per broker semantics. It does not eliminate duplicates caused by applications generating new messages, consumers replaying old offsets, or repeated storage writes.

Kafka transactions can ensure a group of Kafka read and write operations execute transactionally. However, when a consumer writes to OpenSearch, Elasticsearch, or Jaeger storage, that external operation does not join Kafka's transaction. Achieving cross-system exactly-once requires a coordination protocol supported by both systems; in practice, idempotent sinks are simpler and more reliable.

## 4. Offsets, Partitions, and Consumer Groups During Replay

An offset is a message's position within one partition. Topics span multiple partitions, so no single offset represents the entire topic. When replaying, specify the partitions and offset ranges to read.

Consumer groups keep separate offsets per partition. Rewinding offsets makes the group re-read messages from that position. If live consumers are active, pause or stop the group properly before altering offsets so other consumers do not keep committing new positions and overwrite replay targets.

A dedicated replay consumer group can re-read data without altering the live group's offsets. However, the replay group and live group may both write into the same storage. When they do, the same span can be written twice. Separating consumer groups only isolates read progress; it does not prevent backend duplicates.

Before replaying, determine:

1. Topic and partitions containing data to replay.
2. Start offset and end offset for each partition.
3. Consumer group used for replay.
4. Whether live consumers continue processing the same range.
5. Target backend and idempotency policy.
6. How to verify messages read, spans written, and errors.
7. How to halt replay and restore live operation.

Record committed offsets before taking action. Do not use `latest` when recovering historical data; `latest` starts from the newest position per consumer semantics. Do not blindly use `earliest` either, as it can re-read everything left in retention, generating huge duplicate volumes and backend load.

## 5. When Is Data Replay Needed?

Replay is typically required when backend storage has been down longer than exporter retry budgets; mappings or permissions were fixed; consumers experienced processing errors; data needs verification after pipeline changes; data is migrated from an old topic to a new topic; or a trace range must be reloaded after index loss.

Before replaying, confirm messages still exist within Kafka retention. If data expired past retention or a compacted topic removed older messages, rewinding offsets cannot recover spans missing from the log. If storage accepted part of a batch before an incident, replaying the whole batch re-sends spans that already succeeded.

Do not replay an entire topic simply because one trace is missing in Jaeger. First verify whether the fault lies in consumers, exporters, or storage; the trace may have been sampled out, filtered, searched in the wrong time range, or broken by context propagation. Replaying stored data cannot recreate spans that were never exported.

## 6. Why Does Replay Create Duplicate Spans?

A common scenario:

1. Consumer reads message at partition 2, offset 850.
2. Consumer sends spans to Jaeger storage.
3. Backend writes the documents successfully.
4. Consumer stops before committing offset 851.
5. Consumer group restarts and re-reads offset 850.
6. The same spans are sent to storage a second time.

This is the failure window between storage writes and offset commits. It cannot be eliminated merely by reordering commits. Committing before storage risks data loss; committing after storage creates repeat-write potential. The standard solution is accepting at-least-once and making sink writes idempotent.

Another scenario is an operator running an independent replay consumer group. The live group already wrote offset 850, while the replay group also reads offset 850 and pushes the same spans into the backend. Both consumers operate faithfully on their respective offsets; duplicates appear because the same data was processed twice.

Additionally, producers can publish the same payload twice under two different Kafka offsets. Hence, offsets cannot replace trace ID/span ID when detecting duplicates in storage.

## 7. Designing Idempotency at the Storage Sink

An idempotent write yields the same end state whether executed once or multiple times with identical data. For immutable spans, a common pattern derives a deterministic document identifier from trace ID and span ID, then writes using controlled upsert or overwrite semantics.

Key concept:

```text
document_key = tenant_id + ":" + trace_id + ":" + span_id
```

If the same span arrives again with the same payload, the backend can update the existing document instead of creating a new one, provided the storage integration supports deterministic document IDs. Without multi-tenancy, the key scope must match how Jaeger organizes indexes and data partitions.

Do not manually alter document IDs in Jaeger-managed indexes. The Jaeger storage plugin dictates schemas, indexes, IDs, and how Query loads traces. Writing directly into OpenSearch/Elasticsearch with custom IDs risks creating incompatible documents unreadable by Jaeger Query. Use supported storage plugins/APIs or an intermediate sink with an explicit contract.

Verify against your exact backend and Jaeger version: whether the storage plugin uses deterministic or random IDs for spans; whether writes use create, index, update, or bulk; whether re-sending the same span overwrites, conflicts, or creates a new document; how partial bulk failures are reported and retried; whether Query exposes duplicates; and whether supported APIs exist to inspect or clean duplicates.

Do not assume OpenSearch/Elasticsearch automatically deduplicates by trace ID. Two documents with the same trace ID are normally valid because one trace contains many spans. Deduplication must rely on span identity and explicit write semantics.

## 8. Handling Identical Span IDs with Different Payloads

If the same `(trace_id, span_id)` pair appears with differing payloads, define a conflict policy. You can compare fingerprints computed from immutable fields like start time, end time, parent span ID, span kind, and normalized attributes/events.

Handling options:

- **Identical payload:** treat as a retry/replay of the same span and write idempotently.
- **Differs only in non-critical fields:** determine which layer normalizes or enriches metadata; do not blindly pick the newest copy without a rule.
- **Differs in timing or parent:** treat as a data conflict requiring investigation; identical IDs with different structures corrupt traces.
- **Different tenants:** never merge records if tenant is part of the identity scope.
- **Different schema versions:** perform explicit migration/normalization before replay.

Do not use Kafka receive timestamps or replay time to decide which copy wins. Replay can run hours after span creation. Use the span's original timestamp and schema version metadata for investigation. If both copies must be kept for analysis, store conflicting copies in a DLQ or quarantine store rather than silently overwriting primary data.

## 9. Order of Storage Writes and Offset Commits

Consumers must coordinate sink writes with offset commits. Under at-least-once, the typical sequence is:

```mermaid
sequenceDiagram
    participant K as Kafka
    participant C as Consumer
    participant S as Jaeger storage
    K->>C: Read message at offset N
    C->>S: Write span / batch
    S-->>C: Confirm durable write
    C->>K: Commit offset N+1
    Note over C,S: If crash occurs before commit, message may be re-read
```

If a crash happens after storage confirms but before commit, the message replays. An idempotent sink ensures the repeat write creates no extra records. If the offset commits before storage confirms, a crash or write failure loses data because Kafka considers the message handled.

"Storage confirms" must be interpreted per backend semantics. Receiving an HTTP response does not necessarily mean every item in a bulk request succeeded. Consumers should only commit when the exporter confirms batch success per component contract, including partial failure handling. If the exporter returns only an aggregate error, know whether it reflects the entire batch or a subset.

Not every Kafka receiver/Collector exporter exposes span-level offset commit hooks. Some components manage offsets internally after batch processing. Check semantics for your receiver and sink versions; do not apply the sequence above literally if your component lacks the corresponding hooks.

## 10. Partition Keys and Span Ordering

Producers can select partitions via keys. For traces, using trace ID as the key routes messages of the same trace to the same partition, keeping per-partition message order and supporting trace-level routing to one consumer within a consumer group.

However, arrival order does not equal span chronological order. Child spans can be exported before parent spans; batching, retries, and async work decouple message order from start/end times. Jaeger reconstructs traces from trace ID, span ID, parent relationships, and timestamps; do not depend on message order to build the span tree.

Note:

- If each message holds multiple traces, keys must align with actual payload structure or partitioning strategy.
- Increasing partition counts changes key hash outcomes for new messages; spans of an in-flight trace risk routing to different partitions if topology changes mid-trace.
- A partition is handled by one consumer in a group at a time, yet another consumer group can re-read the same messages.
- Kafka guarantees order within a partition, not across the entire topic.
- Do not use compacted topics keyed solely by trace ID when retaining all spans; compaction can drop earlier messages sharing the same key.

For immutable span topics, time-based retention with `cleanup.policy=delete` is generally better than trace-ID compaction. If a separate state topic requires compaction, explicitly define which state entity each key represents—never apply it blindly to span streams needing every message kept.

## 11. Illustrative Producer and Consumer Configurations

Producers should use write acknowledgments matching Kafka durability and idempotence to curb producer-layer retry duplicates. Conceptual example:

```properties
acks=all
enable.idempotence=true
retries=2147483647
max.in.flight.requests.per.connection=5
compression.type=zstd
```

Specific values must match Kafka version, client library, and latency requirements. `acks=all` only matters alongside topic/broker replication and `min.insync.replicas`; if ISR is insufficient, producers receive errors rather than achieving desired durability. Idempotent producers do not prevent consumer-side replay duplicates.

Consumers should commit offsets after sinks confirm batch success when at-least-once is desired. Commit mechanics, auto-commit, and rebalance handling depend on the receiver/client. Do not enable auto-commit blindly when Jaeger storage writes can take longer than the commit interval.

Example consumer properties to evaluate:

```properties
enable.auto.commit=false
isolation.level=read_committed
max.poll.records=500
```

`read_committed` is only needed when producers use Kafka transactions and consumers must skip uncommitted or aborted transactions. It does not make OpenSearch/Elasticsearch writes exactly-once. `max.poll.records` and processing time must fit within `max.poll.interval.ms`; if storage writes drag too long, consumers look inactive, partitions rebalance, and messages get reprocessed.

These snippets show Kafka client properties, not complete Jaeger v2 configurations. Exact field names and config wiring depend on the Kafka receiver/exporter packaged in your Collector distribution.

## 12. Safe Replay Procedure in Production

Before replaying, bound the scope and prevent two consumers from processing data unexpectedly at the same time.

1. **Confirm root cause:** know why data needs replay and verify the backend is ready.
2. **Snapshot offset state:** record committed offsets per partition and consumer group.
3. **Define replay range:** select partitions, start offsets, and end offsets; avoid rewinding the whole topic if only a small window failed.
4. **Check retention:** verify messages still exist and compaction has not pruned them.
5. **Check live consumers:** pause or isolate groups appropriately to avoid races during offset edits.
6. **Choose replay method:** use a separate replay group or dedicated replay topic; recognize a separate group can still create sink duplicates.
7. **Verify idempotency:** confirm how storage handles duplicate trace ID/span ID writes.
8. **Run a small test:** replay one partition or a short offset window, checking span counts and trace IDs.
9. **Monitor backend:** watch bulk rejections, indexing latency, disk, queues, and search latency.
10. **Scale up carefully:** raise replay speed only if the backend stays healthy and duplicates stay controlled.
11. **Reconcile results:** look up sample trace IDs in Jaeger and confirm spans are not duplicated unexpectedly.
12. **Restore live state:** return consumer groups and offsets to operational steady state; log all actions.

Never reset offsets directly on an active live consumer group without verifying partition ownership. Resets can be overwritten by fresh commits or cause concurrent duplicate processing. If replaying a slice while live traffic continues, prefer a rate-limited controlled replay flow into an idempotent sink.

## 13. Rate-Limiting Replay and Protecting Live Traffic

Replay can trigger massive bursts because historical data reads much faster than original ingestion rates. Dumping everything back into Jaeger at once can spike indexing pressure, bulk rejections, heap, and disk I/O. Live spans then suffer latency or loss even though replay aimed to recover data.

Safeguards:

- Cap consumer concurrency and records per poll.
- Throttle export rates or batch sizes.
- Use dedicated quotas or pipelines for replay where supported.
- Prioritize live traffic when storage nears saturation.
- Track consumer lag, queue age, bulk rejections, and Query latency.
- Ramp replay speed incrementally after the backend stabilizes.
- Halt replay if error rates or queues breach predefined thresholds.

Do not raise consumer count, batch size, and bulk concurrency simultaneously without measuring impact. Replay can warm caches or create many small segments; backends need time to merge and stabilize after heavy writes. Schedule replays off-peak if workloads cannot be isolated.

If Kafka retention is nearing expiration, balance the risk of losing messages from the topic against overloading storage. You can copy an affected range to a separate replay topic or durable archive before retention expires, preserving trace ID/span ID, timestamps, headers, and schema version.

## 14. Inspecting Duplicates in Jaeger and the Backend

When suspecting duplicate spans, do not just count trace IDs. Since a trace holds many spans, seeing the same trace ID repeatedly is normal. Inspect `(trace_id, span_id)` pairs within the tenant/index scope and compare payloads.

Verification steps:

1. Pick a trace ID showing anomalies.
2. Load trace details and record span IDs, parent span IDs, and start/end times.
3. Identify which span IDs repeat in raw data or query results.
4. Compare payloads of records sharing the same identity.
5. Check Kafka topics for duplicate messages at different offsets or overlapping replay ranges.
6. Check consumer groups, committed offsets, retries, and rebalance timestamps.
7. Check storage document IDs and plugin write operations.
8. Verify whether duplicates distort span counts or merely reflect send-attempt metrics/logs.

If the Jaeger UI hides duplicates, that does not prove the backend lacks duplicate documents; Query or storage plugins may group or deduplicate during reads. Conversely, higher span counts do not always mean duplicates if instrumentation added new spans. Use supported storage APIs and tools for your backend rather than editing Jaeger indexes directly without understanding schemas and consistency.

## 15. Incident Example: Consumer Crash After Storage Write

A Kafka consumer reads a 100-message batch, converts them to spans, and sends them to Jaeger storage. The backend writes all 100 spans successfully. Immediately afterward, the process restarts before committing offsets. When the consumer group resumes, the batch is re-read and re-sent.

If storage assigns random document IDs, extra documents appear for those spans. If storage uses deterministic IDs with upsert/index semantics, re-writes overwrite the same documents. If the backend uses strict `create` operations, the second write may return conflicts. Exact outcomes depend on the storage plugin and backend; test rather than assume.

Handling workflow:

1. Identify the batch's partition/offsets and committed offsets before/after restart.
2. Inspect exporter logs to see whether the backend confirmed full or partial success.
3. Sample several trace IDs/span IDs from the batch and inspect storage.
4. Determine whether writes are idempotent.
5. If duplicates exist, evaluate cleanup via supported APIs or migration tools.
6. Resume consumers only once storage is healthy and retry policies are clear.
7. Add crash-window tests to staging suites to verify future behavior.

The takeaway is that "written but uncommitted" windows cannot be eliminated via offset mechanics alone. You need idempotent sinks or cross-system transaction protocols supported by both sides. For storage outside Kafka, idempotent writes are the practical choice.

## 16. Monitoring and Alerting During Replay

Replay requires visibility across Kafka, Collectors, and Jaeger storage:

| Layer | Metrics | Signals to Watch |
|---|---|---|
| Kafka producer | Send errors, retries, record errors | Producer retrying constantly or broker failing acks |
| Kafka topic | Bytes/messages in, partition skew, retention | One partition surging or data nearing retention expiry |
| Consumer | Lag, committed offsets, rebalances, processing time | Lag stalled or partitions changing owners repeatedly |
| Collector | Accepted/refused spans, queue size, export failures | Spans rejected or queues growing |
| Storage exporter | Bulk success/failure, retries, timeouts | Write failures or partial success |
| OpenSearch/Elasticsearch | Indexing rejections, heap, disk, shard health | Backend failing to keep up with replay |
| Jaeger Query | Trace lookup success, query latency | Traces unqueryable after writes |

Specific metrics vary by version and component. Use live telemetry emitted by your Kafka client, Collector, and backend; never assume metric names from another distribution. Build a dedicated replay dashboard to distinguish recovery load from live ingestion.

Define replay circuit-breaker thresholds beforehand—such as storage queue saturation, rising bulk rejections, uncontrolled lag growth, or live ingestion refusing spans. When halting, record the last processed offset and in-flight batch state so replay can resume accurately.

## 17. Dead-Letter Topics and Replaying Failed Messages

When a message fails past configured retry limits, route it to a dead-letter topic to isolate it from the main stream. The DLQ should retain the original payload, source topic/partition/offset, trace ID, span ID, failure timestamp, error type, and retry count. This metadata reveals whether rejection happened at the receiver, processor, or storage exporter and correlates with backend logs.

Never auto-replay DLQ messages endlessly back into the same pipeline without fixing root causes. If the failure stems from mapping conflicts, expired credentials, or schema mismatches, replay repeats the error and bloats the DLQ. Classify errors first, fix configuration or normalize payloads, test one message in staging, and only then replay in small batches.

When replaying from a DLQ, preserve original trace ID, span ID, timestamps, and Resource attributes. Use a separate consumer group or replay topic to track progress, keeping in mind that separate groups do not prevent storage duplicates. Sinks still require idempotency; DLQs also require proper retention, access controls, and encryption because trace payloads can carry sensitive data.

## 18. Safe Replay Checklist

- Know the exact topic, partitions, and offsets to replay.
- Saved initial committed offsets for every partition.
- Confirmed data still exists within retention and has not been compacted away.
- Identified live consumers and how to prevent unintended overlapping processing.
- Understood at-least-once semantics, offset commits, and retries.
- Did not confuse producer idempotence or Kafka transactions with exactly-once writes to external storage.
- Used `(trace_id, span_id)` and proper tenant scope to identify spans.
- Verified whether the Jaeger storage plugin performs idempotent writes.
- Avoided writing directly to Jaeger indexes with custom schemas.
- Tested replay on a small range and inspected partial success handling.
- Rate-limited replay to protect live traffic and storage.
- Monitored consumer lag, retries, duplicates, bulk rejections, and query latency.
- Prepared procedures to pause, resume, and roll back offset changes.
- Inspected sample trace IDs post-replay to confirm no unintended duplication.

Kafka helps buffer and replay telemetry, yet replay can send the same span to Jaeger multiple times. Under at-least-once semantics, crash windows between storage writes and offset commits must be anticipated. Using stable span identifiers, verifying Jaeger storage plugin write semantics, controlling offsets, and throttling replay makes re-delivery safe. Where idempotency cannot be guaranteed, isolate data, measure duplicates, and replay in small increments to avoid corrupting traces or overloading backends.
