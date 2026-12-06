# Verifying Performance Concurrently with Ordering and Processing Semantics

A Kafka benchmark can reach hundreds of thousands of records per second and still fail production requirements if records are lost, duplicated, events with the same key complete out of order, or offsets are committed before work actually completes. Performance verification must therefore measure **throughput, latency, stability, and processing correctness** simultaneously.

The goal is not maximizing records/second at all costs. The goal is finding a configuration meeting target load while preserving business invariants: zero data loss beyond policy, controlled side-effect duplication, preserved per-key ordering where required, and committed state accurately reflecting completed work.

## 1. Performance and Semantics Must Be Measured Together

A Kafka pipeline spans multiple milestones:

1. Application generates an event.
2. Producer sends request and receives broker acknowledgement.
3. Record is fetched by consumer.
4. Application processes the record.
5. Side effect is written to a database or target service.
6. Consumer commits offset or transaction commits.

Never rely on one metric to represent the whole pipeline:

| Metric | Where Measured | What It Proves |
|---|---|---|
| Producer send rate | Producer client | How many records the application is submitting |
| Producer acknowledged rate | Producer callback/ack | How many records received acknowledgement per producer config |
| Broker ingress rate | Broker | Bytes/records/requests accepted by broker |
| Consumer fetch rate | Consumer client | How many records were fetched |
| Processing completion rate | Consumer application | How many records finished business logic |
| Durable side-effect rate | Target database/service | How many results were durably persisted |
| Committed offset progress | Consumer group | Which offsets were confirmed complete |

High producer send rate does not mean consumers finished processing. High consumer fetch rate does not mean side effects committed. Benchmarks must track each milestone separately and compare only metrics sharing the same definition.

## 2. Define Business Invariants Before Benchmarking

Before ramping load, document what must always remain true. Common invariants:

- **No loss:** every in-scope test event must eventually be processed or routed to a defined error/DLQ state.
- **Duplicate policy:** at-least-once redelivery may happen, yet side effects must be idempotent or deduplicated by event ID.
- **Per-key ordering:** events for the same entity must apply in monotonically increasing sequence order.
- **Commit correctness:** offsets commit only up to the point where all prior records in the partition completed per application semantics.
- **Transaction visibility:** `read_committed` consumers never observe records from aborted transactions.
- **Bounded lag:** consumers and downstream systems catch up within target time once load stops.
- **Failure recovery:** on producer, consumer, or broker failures, the system recovers according to chosen semantics.

Not every workload needs every invariant. Independent telemetry events may not need per-key ordering; account-balance workflows usually need strict ordering per account ID. Select invariants per business needs rather than applying one uniform standard to all topics.

## 3. Designing Test Data to Catch Loss, Duplicates, and Reordering

Each benchmark record should carry enough metadata to reconcile inputs and outputs. A simple test schema:

```json
{
  "runId": "perf-2026-11-20-a",
  "eventId": "perf-2026-11-20-a:account-42:00000125",
  "key": "account-42",
  "sequence": 125,
  "createdAtEpochMs": 1795178165000,
  "payloadHash": "sha256:...",
  "payload": {"amount": 2500}
}
```

Field meanings:

- `runId` isolates data from one run, preventing cross-benchmark contamination.
- `eventId` is globally unique to detect duplicates and reconcile records.
- `key` is the partitioned entity, e.g., account/order/customer ID.
- `sequence` increments per key to verify business order.
- `createdAtEpochMs` supports end-to-end latency measurement when machine clocks are synchronized.
- `payloadHash` detects corrupted or altered payloads.

Sequences must be generated in true business order. If multiple producer threads emit events for the same key, serialize sequence generation or enforce synchronization; otherwise, the generator itself can emit out-of-order sequences and falsely blame Kafka for reordering.

If the pipeline includes filters, SMTs, retries, or DLTs, the verifier must account for events permitted to be transformed, skipped, or routed to error streams. Not every input/output count mismatch implies data loss if pipeline contracts permit filtering.

## 4. Verification Formulas

Suppose a test run has input event set $I$, completed output set $O$, and each event carries a unique `eventId`.

**Duplicate count** is the number of occurrences of an event ID beyond its first appearance:

\[
Duplicates = \sum_{id} \max(0, count_O(id)-1)
\]

**Missing count** is the number of input events absent from results after the pipeline drains and the wait period expires:

\[
Missing = |I - unique(O)|
\]

**Unexpected count** is the number of output events not belonging to the current run's inputs. This catches stale records or data leaking from another run.

**Order violation** occurs when an applied sequence for a key is less than or equal to a previously applied sequence for that key:

\[
Violation(k,i) = 1 \quad \text{if } seq_{k,i} \le seq_{k,i-1}
\]

If sequence gaps are forbidden, also check `seq_current > seq_previous + 1`. Duplicates, gaps, and out-of-order events are three distinct error classes; do not collapse them into one counter.

Declare missing events only after consumers catch up, all tasks finish, transaction visibility settles, and drain waits expire. While the benchmark runs, absent output events may simply still be sitting in the backlog.

## 5. Scope of Ordering Guarantees in Kafka

Kafka maintains record order within a partition by offset. Kafka provides no global ordering across partitions of the same topic.

To route events of the same entity into the same partition, producers typically use the entity ID as the key:

```java
new ProducerRecord<>("account-events", accountId, event);
```

When keys and partitioners are stable, records with identical keys land in the same partition. However, note:

- Null keys provide no per-entity ordering guarantee.
- Multiple producers sending the same key concurrently: log order reflects broker append order, not necessarily the business order intended by threads invoking `send()`.
- Async processing at consumers can complete side effects out of order even when records were fetched in offset order.
- Retry topics or DLTs can process newer events ahead of older retrying events.
- Changing partition count remaps key hashes to different partitions; old and new events for one key can span two partitions during transition.

If ordering is a core requirement, define its exact scope: topic-wide, per-partition, or per-entity key. In most event systems, per-key ordering is the practical choice because global ordering restricts parallelism.

## 6. Checking Producer Ordering

Producers can send asynchronously for high throughput. The Kafka producer preserves partition append order across requests and retries, provided the application configures it properly and avoids business-layer race conditions.

Configs to verify:

| Config | Role | Benchmark Notes |
|---|---|---|
| `enable.idempotence` | Prevents duplicates from producer retries within the same session | Enable whenever retry-duplicate protection is needed |
| `acks` | Acknowledgement level | `all` waits for current ISR replicas; `1` waits only for leader; `0` waits for no broker response |
| `retries` | Retry attempts for retriable errors | Read together with `delivery.timeout.ms` and idempotence |
| `max.in.flight.requests.per.connection` | Unresolved requests per connection | With idempotence enabled, Kafka supports up to 5; stay within limits to preserve retry order |
| `linger.ms` | Wait time for batch accumulation | Boosts batching/throughput while adding latency |
| `batch.size` | Batch size per partition | Requires sufficient per-partition traffic to fill batches |
| `compression.type` | Record batch compression codec | Measure CPU, network bytes, and latency together |

Example producer config prioritizing durability and idempotence:

```java
Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        EventSerializer.class.getName());
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.MAX_IN_FLIGHT_REQUESTS_PER_CONNECTION, 5);
props.put(ProducerConfig.LINGER_MS_CONFIG, 5);
props.put(ProducerConfig.BATCH_SIZE_CONFIG, 64 * 1024);
props.put(ProducerConfig.COMPRESSION_TYPE_CONFIG, "lz4");
```

These `linger.ms`, `batch.size`, and codec values are experimental starting points, not universally optimal settings. Run multi-level matrices and measure p95/p99 latency.

With `acks=all`, `min.insync.replicas` enforces minimum ISR required for broker writes. For example, replication factor 3 and `min.insync.replicas=2`: if only one replica remains in ISR, `acks=all` writes are rejected instead of succeeding at lower durability. `acks=1` can offer higher throughput/latency yet the leader may acknowledge before followers replicate; if the leader fails then, acknowledged records can still be lost. `acks=0` is unsuitable for measuring acknowledged throughput or verifying durability since clients receive no broker confirmation.

With idempotence enabled, `max.in.flight.requests.per.connection` must not exceed 5. With idempotence disabled, combining retries with multiple in-flight requests can let a later batch succeed before an earlier retrying batch, breaking order; test real ordering instead of assuming every producer config preserves order.

### Measure Acknowledgements Instead of Counting `send()` Calls

`send()` typically returns before broker confirmation. Throughput counters should increment acknowledged counts inside callbacks:

```java
long startedAt = System.nanoTime();

producer.send(record, (metadata, exception) -> {
    if (exception == null) {
        acknowledged.increment();
        ackLatency.record(System.nanoTime() - startedAt);
    } else {
        sendFailures.increment();
    }
});
```

Measure `System.nanoTime()` within the same process to time from send to callback; never compare a producer host's monotonic clock directly against a consumer host. For multi-host end-to-end latency, use NTP/PTP-synchronized wall-clock timestamps and record clock skew.

An idempotent producer prevents protocol-level retry duplicates. It does not remove duplicates if the application re-submits the same event as a brand-new `send()` after a timeout or restart; `eventId` and consumer-side deduplication remain necessary if business rules demand them.

## 7. Checking Consumer Ordering and Commits

In traditional consumer groups, a partition is assigned to at most one consumer member at a time. Processing sequentially on the consumer thread and committing after processing completes preserves partition order.

Risk arises when consumers dispatch records to an executor:

```text
Partition 0: offset 100 -> worker A (takes 800 ms)
             offset 101 -> worker B (takes 100 ms)
             offset 102 -> worker C (takes 200 ms)

Completion order: 101 -> 102 -> 100
```

Log offset order remains intact, yet side effects finished out of order. If offset 100 is `AccountCreated` and offset 101 is `AccountClosed`, target state can corrupt.

An even worse bug is committing next offset `103` after polling up to offset `102` while offset `100` is still unfinished. A committed offset marks the next position to read upon recovery; committing past incomplete records can skip offset `100` after a restart.

Safeguards:

- Process sequentially per partition when ordering is critical.
- If parallelizing by key, allow at most one in-flight event per key and enforce a per-key sequencer.
- Track a per-partition completion map; commit only the highest offset forming a contiguous range of completed records.
- On partition revocation, stop accepting new work, wait for or cancel in-flight tasks per policy, and commit the safe watermark.
- Never call `KafkaConsumer` APIs from worker threads since consumers are not thread-safe; the owning consumer thread executes `poll`, `pause`/`resume`, and `commit`.

Example sequential processing and post-completion commit:

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "account-projector");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        EventDeserializer.class.getName());
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");

try (KafkaConsumer<String, AccountEvent> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("account-events"));

    while (!Thread.currentThread().isInterrupted()) {
        ConsumerRecords<String, AccountEvent> records =
                consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, AccountEvent> record : records) {
            applyIdempotently(record.key(), record.value(), record.offset());
        }

        consumer.commitSync();
    }
}
```

`applyIdempotently()` must durably complete side effects before the loop commits. This illustrates at-least-once when database side effects sit outside a Kafka transaction: crashing after database commit but before Kafka offset commit causes redelivery. Databases require unique event IDs, inbox tables, or upsert/version checks to prevent duplicate application.

## 8. Distinguishing At-Most-Once, At-Least-Once, and Exactly-Once

| Semantics | Commit Order | Main Risk | Verification |
|---|---|---|---|
| At-most-once | Commit before processing | Records may be lost on crash after commit | Reconcile inputs against results; confirm whether loss is acceptable |
| At-least-once | Process first, then commit | Redelivery possible on crash before commit | Count duplicate event IDs and verify idempotent side effects |
| Exactly-once in Kafka pipelines | Consume-process-produce and offsets share one Kafka transaction | Transaction aborts/retries, transaction cost, and LSO visibility | Use `read_committed` consumer; reconcile committed outputs against inputs |

Kafka transactions atomically commit output records alongside consumer offsets in a Kafka-to-Kafka pipeline. Kafka Streams `processing.guarantee=exactly_once_v2` provides exactly-once processing and Kafka writes within framework-supported boundaries.

Kafka transactions do not create distributed transactions across external databases, HTTP APIs, or third-party systems. Writing to a database then committing Kafka offsets still leaves a duplicate window on crashes between steps. Inbox/outbox tables, unique constraints, idempotent APIs, or coordination protocols remain necessary.

With transactions enabled, `isolation.level=read_committed` consumers read only committed transaction records. Aborted transaction records are filtered out; consumers can be bounded by the Last Stable Offset (LSO) while transactions remain open. Transaction benchmarks must therefore compare committed-visible throughput rather than raw appended log bytes.

## 9. Retries, DLTs, and Per-Key Ordering

Retries are where many architectures inadvertently break order:

1. Sequence 10 hits a transient error and moves to a retry topic.
2. Consumer moves on and processes sequence 11 from the main topic.
3. Sequence 11 finishes before sequence 10.
4. A retry worker later processes sequence 10.

Throughput stays high by not blocking the partition, yet per-key side effects applied out of order.

When ordering must be preserved:

- Use bounded blocking retries per partition/key when errors must block later events.
- Or retry per key using a sequencer, allowing the next sequence to run only after the prior one completes.
- Persist retry state and deadlines so partitions are not stalled indefinitely.
- Route unrecoverable errors to a DLT recording event ID, key, sequence, error class, and original topic/partition/offset.
- When replaying DLTs, determine whether replaying old events can overwrite newer entity states.

No single retry strategy simultaneously maximizes throughput, enforces strict ordering, and avoids head-of-line blocking. This trade-off must be measured and decided by business needs.

## 10. Consumer Concurrency and Partition Count

In traditional consumer groups, active consumers processing in parallel are bounded by subscribed partition count. Scaling consumers past partition count yields no extra topic throughput; excess consumers sit idle.

However, adding partitions has costs:

- More partitions increase cross-key parallelism.
- More partitions increase metadata, log segments, replication, and operational overhead.
- At fixed total traffic, each partition gets fewer records, shrinking batches and hurting compression.
- Increasing partition count changes key-to-partition mappings, affecting ordering during transition.

Kafka Share Groups allow multiple share consumers to receive different records within the same partition, scaling parallelism past partition count. In exchange, records in the same partition can go to different consumers and finish out of order. When strict per-key ordering is required, enforce application-level serialization/sequencing or use traditional consumer groups with ordered processing.

## 11. Benchmark Matrix to Execute

Do not change multiple configs at once. Start from a baseline and change one dimension or run controlled experiments.

| Group | Variables to Test | What to Hold Constant / Measure Extra |
|---|---|---|
| Partitioning | Partition count, key distribution, hot-key ratio | Per-partition throughput, key order violations, batch size |
| Producer concurrency | Producer count, threads, in-flight requests | Producer CPU, buffer wait, ack latency, retries |
| Producer batching | `linger.ms`, `batch.size` | p95/p99 latency, `batch-size-avg`, request rate |
| Compression | none, gzip, snappy, lz4, zstd | CPU, bytes in/out, compression ratio, latency |
| Durability | `acks=1` vs. `acks=all`, RF, `min.insync.replicas` | ISR, error rate, leader failover, data loss |
| Consumer concurrency | Consumer count, `max.poll.records`, serial vs. parallel | Active consumers, lag, completion order, commit watermark |
| Processing cost | CPU-only, database writes, HTTP calls, state stores | Downstream saturation, retries, side-effect duplicates |
| Delivery semantics | at-most-once, at-least-once, Kafka EOS | Missing, duplicates, transaction aborts, visible output |
| Failures | Consumer kill, producer restart, broker failover, network delay | Recovery time, redelivery, ordering, backlog drain |

Payloads need varied sizes and realistic distributions. Testing only tiny records optimizes request overhead yet fails to represent workloads with large JSON, schema headers, or compressed payloads.

## 12. Repeatable Benchmark Workflow

Each run should follow these phases:

1. **Preparation:** create a dedicated run topic, verify partitions/replication/ISR, configure a fresh consumer group, and snapshot all client/broker configs.
2. **Warm-up:** send low traffic to initialize connections, metadata, JIT, page cache, and state stores.
3. **Ramp-up:** step producer rate or concurrency up through planned increments.
4. **Steady state:** hold load flat long enough for queues/lag and latency to stabilize; record metrics periodically.
5. **Overload test:** push past target capacity to observe backpressure, errors, retries, and queue growth.
6. **Drain:** stop producers, wait for consumers to clear the backlog and transactions to finish.
7. **Correctness audit:** reconcile inputs/outputs by run ID, event ID, sequence, and payload hash.
8. **Repeat:** run multiple repetitions and compare median/p95 across runs rather than picking one best run.

For long runs, add soak tests to detect memory leaks, disk growth, RocksDB compaction, connection leaks, and throughput degradation over time.

Load generators themselves can bottleneck. Monitor CPU, network, GC, queues, and producer buffers on generator hosts. If a generator hits 100% CPU or network saturation, results measure only generator limits. For high throughput, distribute generators across hosts and aggregate by `runId`.

## 13. Benchmark Tools and Their Limits

Kafka provides CLI benchmark scripts such as:

```bash
bin/kafka-producer-perf-test.sh \
  --topic perf-input \
  --num-records 10000000 \
  --record-size 1024 \
  --throughput -1 \
  --producer-props bootstrap.servers=localhost:9092 acks=all linger.ms=5
```

```bash
bin/kafka-consumer-perf-test.sh \
  --bootstrap-server localhost:9092 \
  --topic perf-input \
  --messages 10000000 \
  --group perf-consumer
```

These scripts are helpful for baseline broker/client throughput and config comparisons. They do not replace application harnesses with event IDs, sequences, business side effects, retries, transactions, and output auditing. Consumer perf test reading records does not prove production code preserves ordering or commits safe watermarks.

For business validation, build a dedicated harness with a producer generating per-key sequences, a consumer running real processing/commit logic, and an auditor inspecting final outputs. Use CLI perf tools first for broker baselines, then run the harness to validate semantics at target load.

## 14. Measuring Throughput, Latency, and Backlog

Steady-state throughput should be calculated from completed records over the time window, not merely submitted records:

\[
Throughput = \frac{CompletedRecords}{SteadyStateSeconds}
\]

Measure latency via histograms and report p50/p95/p99. Do not rely only on mean because tail latency drives timeouts, retries, and rebalances.

Backlogs should be tracked per partition and by record age:

- Offset-based consumer lag shows how far behind log end offset the consumer position sits.
- Offset lag does not always match exact record counts on compacted topics, transactional topics, or topics with expired retention.
- Event age from `createdAt` catches stale records even when offset lag looks small.
- Per-partition lag exposes hot partitions or key skew hidden by cluster averages.

Once load stops, measure drain time:

\[
DrainTime \approx \frac{BacklogRecords}{SustainableCompletionRate}
\]

This estimates drain when completion rates are steady and no new traffic arrives. Actual time also depends on downstream systems, retries, rebalances, and per-partition backlog skew.

## 15. Metrics to Collect Concurrently

### Producer

- `record-send-rate`, `record-error-rate`, `record-retry-rate`.
- `request-latency-avg`, `request-latency-max`.
- `batch-size-avg`, `compression-rate-avg`.
- `bufferpool-wait-time`, record queue time, and request rate.
- Success/failure callback counts and harness acknowledged-latency histograms.

### Broker

- Bytes in/out, messages in, Produce/Fetch requests per second.
- Request queue/local/remote/response latencies by request type.
- Request handler and network processor idle.
- ISR, under-replicated partitions, replication bytes, and leader changes.
- CPU, disk latency/IOPS, page cache, network throughput, and socket errors.

### Consumer and Application

- `records-consumed-rate`, `records-lag-max`, fetch latency, and commit latency.
- Processing completion rate and processing latency histogram.
- In-flight work count, executor queue depth, per-partition watermarks.
- Duplicate event IDs, missing sequences, order violations, and payload hash mismatches.
- Database/API latencies, errors, retries, transaction commits/rollbacks, and connection pools.

### Kafka Streams

- Process rate/latency, commit latency, task assignments, and rebalances.
- `processing.guarantee`, transaction aborts/errors, and output visibility.
- State store operation latency, restore rate, changelog lag, and RocksDB/disk metrics.

## 16. Testing Under Faults

Happy-path benchmarks alone cannot verify semantics. Inject controlled faults:

| Fault Injection | Expected Outcome to Verify |
|---|---|
| Producer timeout after broker may have appended | Retries do not duplicate events at producer protocol; app resubmits are deduped via event ID |
| Producer process restart | Check events sent without callbacks; confirm application duplicate policy |
| Consumer crash after side effect before offset commit | At-least-once may redeliver; idempotent sink maintains a single side effect |
| Consumer crash after commit before side effect | Committing before processing risks loss; confirm at-most-once trade-off |
| Consumer rebalance with in-flight records | Never commit past contiguous watermark; incomplete records retry or reprocess |
| Broker leader failover | Verify producer retries, ISR, error rates, ordering, and acknowledged data |
| Network delay/packet loss | Measure retries, timeouts, backpressure, and recovery after network stabilizes |
| Transaction abort | `read_committed` receives no aborted output; input offsets in the transaction do not partially commit |
| Slow or unavailable downstream | Lag grows under control, queues remain bounded, retries/DLT honor ordering contract |
| Retry/DLT replay | Old events do not regress entity versions or apply duplicate side effects |

After every fault, do not stop at checking services are `RUNNING`. Wait for drain and audit event IDs/sequences to confirm final data integrity.

## 17. Benchmark Acceptance Criteria

A benchmark passes only when all agreed conditions hold simultaneously:

| Category | Example Criteria |
|---|---|
| Throughput | Completion rate meets target during steady state |
| Latency | p95/p99 stays within SLO |
| Backlog | Lag stays flat when load is at or below capacity; drains within target time |
| Loss | Zero missing records after drain, unless explicitly permitted and documented by policy |
| Duplicates | Zero duplicate side effects; duplicate deliveries stay within policy and are deduped |
| Ordering | Zero order violations within committed key/partition scope |
| Commit | Offsets never advance past incomplete records |
| Transactions | Aborted outputs never appear to `read_committed` consumers |
| Recovery | After faults, services recover and final audit preserves all invariants |
| Resources | CPU, disk, network, heap, and downstream retain operational headroom |

Define exact start/end boundaries for SLO evaluation. For example, measure throughput during steady state, while auditing missing/duplicate/order after full drain. Never compare a fully drained run against one still holding backlog.

## 18. Common Benchmarking Mistakes

- **Measuring only producer send rate:** records may not yet be broker-acknowledged or consumer-processed.
- **Measuring only consumer fetch rate:** the application may not yet have persisted side effects or committed offsets.
- **Using random keys while requiring per-key ordering:** fails to test hot keys and sequence preservation.
- **One producer thread for all workloads:** misrepresents concurrency and may starve capacity.
- **Too many consumers on a low-partition topic:** excess consumers sit idle; process count does not equal useful parallelism.
- **Async processing committing the highest offset:** risks skipping incomplete lower-offset records.
- **Adding partitions between runs:** key mappings shift, invalidating direct ordering comparisons.
- **Enabling retries without auditing event IDs:** masks duplicates and out-of-order completions.
- **Using `read_uncommitted` to measure transactional output:** may count aborted records.
- **Unsynchronized clocks:** clock skew corrupts end-to-end latency.
- **Skipping warm-up or running once:** JIT, caches, compaction, and startup skew results.
- **Saturated load generators:** benchmark measures generator ceiling instead of Kafka.
- **Skipping backlog drain:** prematurely declares missing events or hides recovery times.

## 19. Pre-Sign-Off Verification Checklist

- Define invariants for no-loss, duplicate policy, ordering scope, and delivery semantics.
- Attach `runId`, `eventId`, key, sequence, and payload hash to every record.
- Fix topic, partitions, replication, key distribution, payload sizes, and client configs.
- Measure send, ack, fetch, processing, durable side effects, and committed offsets separately.
- Capture p50/p95/p99 histograms, throughput, lag, and resource metrics.
- Verify producer idempotence, `acks`, retries, in-flight requests, and batching.
- Verify consumer serial/parallel processing, contiguous commit watermarks, and rebalance handling.
- Check whether retry/DLT paths violate per-key ordering.
- Verify transactions with `read_committed` and distinguish Kafka EOS from database side effects.
- Execute warm-up, ramp-up, steady state, overload, drain, audit, and repeated runs.
- Inject controlled producer/consumer/broker/network/downstream failures.
- Approve the configuration only when throughput/latency meet SLOs and correctness audits pass all invariants.

Kafka performance verification must answer both questions: how many events can the system handle within latency limits, and are those events processed with correct semantics. By measuring acknowledged/completed throughput alongside duplicates, missing records, sequences, offset watermarks, and transaction visibility, engineering teams can select configurations with real capacity without silently trading away event stream correctness.

## References

- [Apache Kafka Producer Configs](https://kafka.apache.org/44/documentation/#producerconfigs)
- [Apache Kafka Consumer Configs](https://kafka.apache.org/44/documentation/#consumerconfigs)
- [Apache Kafka Design: Message Delivery Semantics](https://kafka.apache.org/44/design/design/)
- [Kafka Streams Core Concepts and Processing Guarantees](https://kafka.apache.org/44/streams/core-concepts/)
- [Kafka Operations: Basic Kafka Operations and Performance Tools](https://kafka.apache.org/44/operations/basic-kafka-operations/)
