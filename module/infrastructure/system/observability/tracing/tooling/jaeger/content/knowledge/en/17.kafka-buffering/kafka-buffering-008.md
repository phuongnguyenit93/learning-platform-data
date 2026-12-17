# Retry Policies on Storage Failures and Preventing Bad Spans from Blocking an Entire Partition

In the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, this lesson covers how to handle trace storage write failures when Kafka acts as a buffer layer between telemetry ingestion and storage. Jaeger v2 ingests traces via OpenTelemetry/OTLP and processes data in a Collector pipeline. In a Kafka-backed architecture, data is serialized into messages, temporarily stored in topics, and read by consumers to write into the backend. Kafka absorbs load spikes and decouples producers from storage, yet a failure processing one message can halt a partition's progress if the retry policy is poorly designed.

The objective is to classify storage failures, design bounded retries, commit offsets only after durable processing, and prevent an unprocessable span or message from stalling trailing messages. Distinguish transient failures like timeouts or backend overload from permanent data failures like malformed payloads or invalid mappings. Transient errors recover with backoff; permanent errors must be isolated, fixed, or routed to a dead-letter queue (DLQ).

## 1. Where the Kafka Buffer Sits in the Trace Path

In a Kafka architecture, producers write messages to topics; storage-handling consumer groups read messages and forward spans to the backend. Jaeger v2 can be deployed alongside OpenTelemetry Collector receivers, exporters, or Kafka components depending on distribution and configuration. Do not assume every Jaeger v2 build includes the exact same Kafka storage adapter or message schema.

Logical flow:

~~~text
Application
   |
   | OTLP
   v
Jaeger v2 / Collector pipeline
   |
   | Kafka producer
   v
Kafka topic: traces
   |
   | Consumer group
   v
Storage writer
   |
   v
Trace backend
   |
   v
Jaeger Query / UI
~~~

Kafka retains messages until retention expires or topic policies delete them. Consumer groups track progress via per-partition offsets. An offset indicates the next position a consumer will read; it does not by itself prove data was saved to storage.

A key principle is committing offsets only after the write satisfies the system's durability conditions. Committing offsets before storage acknowledgment risks losing data on failures or restarts. Succeeding at storage writes while failing to commit offsets can cause messages to be re-read and duplicated. This is the classic trade-off of at-least-once processing.

## 2. Distinguishing Transient and Permanent Errors

Not every error should be retried. Infinitely retrying a message with an invalid payload wastes resources and keeps the partition frozen.

| Error Class | Examples | Handling Approach |
|---|---|---|
| Transient network | Timeouts, connection resets, brief DNS errors | Retry with backoff |
| Backend overload | HTTP 429, full write queues, throttling | Slow down, back off, and retry |
| Backend outage | HTTP 5xx, node restarts, failovers | Bounded retry, monitor recovery time |
| Auth/config | 401, 403, wrong endpoint or certificate | Fail fast on retries, alert, and fix config |
| Invalid data | Malformed JSON/protobuf, missing required fields | Isolate message; do not retry as-is |
| Mapping/schema | Incompatible field types, broken index templates | Fix mapping or route to DLQ for handling |
| Size limit exceeded | Oversized document or request | Split batch if possible; isolate unprocessable document |
| Software bug | Conversion bug or wrong schema assumption | Cap retries, route to DLQ, and patch writer |

Some HTTP codes may be mapped differently by proxies or storage adapters. Read response bodies, error types, and backend logs rather than relying solely on status codes. For example, 429 usually signals throttling; 400 may indicate mapping or data errors; 401/403 usually require configuration fixes rather than waiting on retries.

Also distinguish failures of an entire Kafka record from failures of individual spans inside a record. One record can hold a batch of many spans. If the backend rejects only one span for a bad attribute type, retrying the whole record can re-write already-succeeded spans while failing repeatedly on the same bad span.

## 3. Offsets and Data Confirmation Conditions

Kafka guarantees read order within a partition, yet consumers must manage offsets and processing confirmations. For simple sequential processing, a consumer can write to storage and then commit the record's offset.

~~~text
poll record at offset N
        |
        v
write record to storage
        |
   +----+----+
   |         |
success    failure
   |         |
   v         v
commit N   do not commit N
   |         |
read next   retry / pause / route to DLQ
~~~

If the consumer commits offset N before storage succeeds, a restart can skip record N. If storage succeeds yet the consumer crashes before committing, Kafka replays record N. Consequently, consumers usually accept at-least-once and design idempotent writes or duplicate detection.

With async or concurrent per-partition processing, you cannot commit the highest completed offset if lower offsets are still unfinished. For example, if offset 102 finishes before 101, committing 102 risks skipping 101 after a restart. Consumers require contiguous completion tracking and may only commit up to the highest offset where all preceding records succeeded or were durably handed off per policy.

Kafka consumer APIs, frameworks, and connectors differ in commit mechanics. Verify your component's semantics; do not assume enabling auto-commit is safe for storage-writing pipelines.

## 4. Bounded Retries with Exponential Backoff

For transient errors, retries bridge short outages without manual intervention. However, tight retry loops without pauses worsen backend overload and bloat queues.

Exponential backoff increases wait time after each failure:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Where \(d_0\) is the initial delay, \(n\) is the retry attempt count, and \(d_{\max}\) is the upper cap. Add random jitter so multiple consumers do not retry in lockstep when the backend recovers.

Illustrative example:

~~~text
attempt 1: wait about 250 ms + jitter
attempt 2: wait about 500 ms + jitter
attempt 3: wait about 1 s + jitter
attempt 4: wait about 2 s + jitter
stop after retry budget is exhausted
~~~

These values are illustrative. Size retry budgets according to target latency, expected storage outage duration, and Kafka retention. Cap both attempt count and total retry duration. If backend maintenance is planned for 30 minutes, a few seconds of retry budget may be too short; conversely, holding a failing record for hours can stall the entire partition.

Do not apply one policy to all errors. Timeouts and 429s can retry; auth failures should alert immediately; permanent mapping errors belong on an isolation path. When overload drives failures, lowering concurrency and send rates matters as much as increasing backoff.

## 5. Why One Failing Record Can Block an Entire Partition

Kafka preserves record order within a partition. Consumers typically read sequentially by offset. If the record at offset N keeps failing and the consumer cannot advance past it, valid trailing records N+1, N+2, and onward in that partition may go unprocessed.

~~~text
Partition 3:

offset 40   span batch A   --> stored
offset 41   poison record  --> fails repeatedly
offset 42   span batch C   --> waits
offset 43   span batch D   --> waits
offset 44   span batch E   --> waits
~~~

This is head-of-line blocking. One record with a permanent failure builds backlogs, inflates consumer lag, and delays valid trailing data. Other partitions in the topic can keep advancing, yet skewed loads or multiple bad records erode overall capacity.

Determine how much ordering actually matters. For trace telemetry, spans are assembled using Trace ID, Span ID, and Parent Span ID; they do not strictly require writing in exact Kafka arrival order. Still, if downstream systems rely on key ordering or stateful processors, diverting records to a retry flow can alter observed order. Document ordering requirements before selecting an error-isolation design.

## 6. Do Not Stall a Partition Forever Retrying a Poison Message

A poison message is a record that always fails due to fixed content or conditions, such as unparseable payloads, oversized documents, broken mappings, or invalid attribute types. Retrying the exact same payload without changing root conditions will not make it succeed.

Signs:

- The same offset fails across repeated attempts.
- The same error type and message repeat continuously.
- The backend processes other records normally.
- Retries alter neither the payload nor write conditions.
- That partition's consumer lag grows while other partitions progress.

For permanent errors, set a small retry threshold or classify immediately as non-retryable. After exhausting the retry budget, move the record and error metadata to a DLQ before safely acknowledging the source offset. Never drop records by committing offsets before DLQ writes succeed.

A DLQ should retain enough detail for investigation and controlled replay:

- Original topic, partition, and offset.
- Key and essential headers.
- Original payload or encrypted version per data policy.
- Receive time, failure time, and attempt count.
- Error class, sanitized error message, and writer version.
- Trace ID or correlation identifier if available and permitted.

Keep credentials, tokens, and unnecessary personal data out of DLQs. DLQs also require retention, access controls, alerts, and handling workflows; they are not unowned dumping grounds.

## 7. Retry Topics and DLQs: Separating Failures from the Main Flow

A common pattern uses tiered retry topics with delay tiers before moving unprocessable messages to a DLQ:

~~~text
traces
  |
  v
storage consumer
  |
  +---- success ----------------------> commit source offset
  |
  +---- transient failure
  |         |
  |         v
  |     retry-short
  |         |
  |         v
  |     retry-medium
  |         |
  |         v
  |     retry-long
  |         |
  |         +---- success -----------> complete
  |         |
  |         +---- exhausted --------> dead-letter topic
  |
  +---- permanent failure -----------> dead-letter topic
                                      |
                                      v
                               inspect / repair / replay
~~~

Kafka does not natively provide per-record delay timers on standard topics. Naming a topic "retry-5m" does not make records wait 5 minutes. You need a delay mechanism, such as a dedicated consumer enforcing replay schedules, a retry scheduler, or timed retry-topic tiers with reliable scheduling.

Avoid sleeping inside a consumer thread per record. That destroys throughput and can exceed max poll interval, triggering rebalances. Likewise, avoid tight immediate re-poll loops that spark retry storms.

When publishing to a retry topic or DLQ, ensure the new record is durably acknowledged by the broker before committing the source offset. If the consumer dies after publishing but before committing, the source record may be re-read and re-published to retry. Design for duplicates and include metadata/idempotency to track attempt history.

## 8. Preserving Metadata and Ordering Trade-Offs

When moving records across retry topics, preserve metadata needed for diagnosis and replay:

| Metadata | Purpose |
|---|---|
| Original topic | Identifies source stream |
| Original partition/offset | Correlates original record position |
| Original key | Preserves partitioning rules or correlation |
| Attempt count | Bounds retries and aids failure analysis |
| First-seen / last-failed time | Tracks how long the message waited |
| Error category | Separates transient from permanent |
| Trace ID / batch identifier | Links to traces if payload contains it |
| Schema/writer version | Reproduces conversion or mapping errors |

Keeping the Kafka key can route records with the same key to the same partition of a retry topic if partitioning aligns. However, partition counts, partitioners, and producer selection may differ. Never assume keeping keys strictly preserves ordering relative to the original topic.

Offloading a failing record to a retry topic lets the source partition advance, meaning later records may hit storage before the retried record. This trades strict ordering for progress. For trace telemetry, late-arriving spans are usually acceptable because query backends assemble by ID; workflows needing business ordering require stricter partitioning and retry designs.

If strict per-key ordering is mandatory, you may have to pause trailing records with the same key or use a stateful sequencer. That cuts parallelism and reintroduces key-scoped head-of-line blocking. No strategy simultaneously skips bad records, keeps absolute order, and preserves unbounded throughput.

## 9. Handling Partial Failures in Multi-Span Records

One Kafka record can carry a single span or a batch of spans depending on producer and serialization. When storage rejects part of a batch, determine whether the adapter reports results per record or per span/document.

Example record containing three spans:

~~~text
Kafka record offset 71
  span A --> storage success
  span B --> mapping error
  span C --> storage success
~~~

If the writer succeeds on A and C yet fails on B, retrying the entire record re-writes A and C. Without stable document IDs or idempotent writes, replays create duplicates. Committing the offset loses span B. Writers need a clear strategy:

1. Split batches into independent items and capture per-item results when possible.
2. Track successful items separately from failed items.
3. Retry transient failures; route permanently failing items to a DLQ.
4. Acknowledge the Kafka record only after every item is saved or durably handed off per policy.
5. If the integration only handles whole records, verify retry semantics and storage idempotency before enabling retries.

Never split binary payloads or edit serialized messages via string manipulation. Use version-matched decoders/encoders and schemas. When splitting batches, preserve Trace ID, Span ID, resource attributes, and span relationships.

## 10. Idempotency and Duplicate Write Risk

Kafka consumers typically run at-least-once when offsets commit after storage acknowledgment. This protects against data loss during process crashes but can replay records. Storage writers must account for duplicate writes.

Ways to reduce risk:

- Use deterministic span identifiers derived from Trace ID and Span ID if schema/backend supports them.
- Use index/upsert operations with defined semantics rather than appending fresh documents on every retry.
- Verify the writer does not mint new IDs when re-serializing the same span.
- Ensure retries do not unintentionally mutate content or timestamps.
- Monitor duplicate counts and replayed records.

Do not assume concatenating Trace ID and Span ID as a document ID works for every schema; follow your storage integration's conventions. A trace may be written across streams or versions, and backends differ in storage layouts.

Kafka transactions can provide exactly-once across configured Kafka read-write topic operations. However, Kafka transactions do not span external writes to OpenSearch, Elasticsearch, or other storage. Avoiding both loss and duplicates across the Kafka-to-storage boundary requires idempotent sinks, deduplication, or a dedicated coordination protocol. Never claim end-to-end exactly-once solely because a transactional producer is enabled.

## 11. Bounding Retries, Queues, and Consumer Concurrency

Retries need finite budgets to protect partitions and storage. Parameters to manage:

- Max attempts: maximum retry count per record or item.
- Max retry age: total time a record may remain in retry paths.
- Backoff base/max: initial wait and upper bound.
- Max in-flight records: records actively being processed concurrently.
- Queue capacity: memory ceiling for queued records.
- Consumer concurrency: parallel workers and partitions processed.
- DLQ publish timeout: wait limit for confirming failed-record handoff.

Excessive concurrency overloads storage and spikes 429s; overly low concurrency inflates consumer lag. Tune using actual throughput, p95/p99 write latency, and storage headroom.

When processing concurrently within a partition, track contiguous completion as noted earlier. Never commit past a record awaiting retry. If using retry topics to unblock a source partition, commit source offsets only after retry/DLQ publishes are acknowledged.

When queues fill, enforce backpressure: pause partitions or throttle polls/dispatches instead of buffering unboundedly in memory. Watch rebalances and max poll interval; consumers blocked too long lose partition ownership and trigger duplicate processing.

## 12. Observing Retries and DLQs

A retry policy is only operable with metrics and alerts. Signals to watch:

| Signal | Meaning |
|---|---|
| Per-partition consumer lag | Distance trailing producers |
| Oldest message age | How long the oldest record has waited |
| Storage write latency | Backend response speed |
| Retry attempts/rate | Frequency of record retries |
| Retry topic depth | Records awaiting replay |
| DLQ rate/depth | Permanent failures or exhausted retries |
| Offset commit failures | Risk of re-reading or lost progress |
| Rebalance count | Consumer group instability |
| Storage 429/5xx/timeouts | Overload or outage signals |
| Dropped spans | Data discarded after exhausting handling policy |

Alert on both count and message age. Sudden DLQ spikes can expose a new writer release emitting incompatible schemas. Consumer lag climbing on one partition while others remain healthy often signals a poison message or key skew.

Logs should include original topic/partition/offset, attempt count, error category, and trace identifiers where allowed. Never log full payloads containing sensitive data. Build dashboards so on-call operators can see whether records sit in the main topic, retry tiers, or DLQ.

## 13. Procedure for Investigating a Stuck Partition

When consumer lag rises or a partition stops advancing offsets, proceed in order:

1. Identify the affected consumer group, topic, and partition.
2. Record committed offset, log end offset, and oldest unprocessed record age.
3. Identify the failing offset and retry count.
4. Read error category and storage response; classify as transient or permanent.
5. Check whether trailing offsets are queued behind it in the same partition.
6. Inspect storage health, write queues, network, authentication, and mappings.
7. If transient, throttle rates and retry with backoff inside the retry budget.
8. If permanent, move the failing record or item to the DLQ after capturing required metadata.
9. Commit the source offset only after storage succeeds or retry/DLQ handoff is durably confirmed.
10. Monitor consumer lag, oldest message age, and DLQ to confirm the partition resumes advancing.

Never advance offsets manually just to clear lag without knowing which records will be skipped. Offset resets can drop unwritten traces. If replay is needed, record offset bounds, verify storage idempotency, and assess load impact beforehand.

## 14. Retry and Anti-Poison-Message Policy Checklist

- [ ] Identified where Kafka sits in the Jaeger v2 pipeline and which component owns the consumer.
- [ ] Storage errors are classified as transient or permanent.
- [ ] Retries are bounded by attempt count and total duration.
- [ ] Exponential backoff includes jitter to prevent retry storms.
- [ ] 429s and 5xxs are treated as transient per appropriate policy.
- [ ] Auth, mapping, and permanent payload errors are not retried infinitely.
- [ ] Offsets commit only after storage succeeds or durable DLQ/retry handoff.
- [ ] Concurrent processing never commits past unfinished lower offsets.
- [ ] Poison messages are isolated so they do not block entire partitions.
- [ ] Retry topics use real delay mechanisms rather than assuming Kafka delays records natively.
- [ ] Original metadata and attempt counts persist across retry/DLQ hops.
- [ ] Partial batch failures are handled at item level when supported by integration.
- [ ] Storage writes employ idempotency or deduplication for replayed records.
- [ ] Queues, concurrency, poll intervals, and backpressure are bounded.
- [ ] Metrics/alerts cover consumer lag, oldest message age, retry rate, DLQ, and dropped spans.
- [ ] Replay and offset-reset procedures are documented and controlled.

Retries bridge transient errors; DLQs and isolation handle permanent errors without freezing partitions. Commit offsets only after durable writes or handoffs, accept and manage duplicates under at-least-once semantics, and track lag alongside message age. For Kafka-backed Jaeger v2 pipelines, this policy helps storage recover gracefully and stops one bad span from delaying every trailing trace in the same partition.
