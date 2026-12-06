# Handling Late, Duplicate, and Out-of-Order Events

In event streaming systems, the time an event occurs can differ from when Kafka receives it and when a consumer processes it. Slow networks, retries, concurrent producers, consumer rebalances, or temporary downstream outages can cause events to arrive late, be redelivered, or finish out of business order. Without distinguishing these scenarios, an application might miscalculate time windows, double-credit balances, or let older state overwrite newer state.

This lesson establishes how to handle three situations in Kafka and Java/Spring Kafka: late events by event time, duplicates by `eventId`, and out-of-order events by entity sequence. The Kafka Streams section covers watermarks/stream-time and grace periods for event-time windows. The consumer section covers idempotency, sequence validation, retry/DLT, and options when ordering must be preserved.

## 1. Distinguishing event time, ingestion time, and processing time

A record can carry multiple distinct timestamps:

| Timestamp | Meaning | Example |
|---|---|---|
| Event time | Time when the business event actually occurred, recorded by the event source | Order paid at 10:00:00 |
| Ingestion/record time | Time when the record was appended to Kafka's log; depends on topic/broker timestamp type | Broker received record at 10:00:08 |
| Processing time | Time when a consumer or stream processor executes its logic | Application processed record at 10:00:12 |

If an offline device replays an event 20 minutes later, event time might be 10:00 while ingestion time is 10:20. If the application uses processing time to aggregate hourly revenue, that revenue is added to the 10:20 hour instead of 10:00. Therefore, events should carry an explicit business timestamp, typically a UTC `Instant`.

Kafka records have their own timestamp. With `CreateTime`, the producer supplies the timestamp and the broker stores it; with `LogAppendTime`, the broker overwrites it with the append time. The record timestamp does not automatically replace the business timestamp inside the payload. Keep both `occurredAt` in the event and the record timestamp if reconciliation is needed.

```mermaid
flowchart LR
    A[Business event occurs<br/>event time 10:00] --> B[Producer buffers / retries]
    B --> C[Kafka append<br/>record time 10:08]
    C --> D[Consumer handles<br/>processing time 10:12]
```

## 2. Designing a verifiable event envelope

An event should contain enough metadata to detect duplicates, determine order, and analyze latency:

```java
package com.example.events;

import java.math.BigDecimal;
import java.time.Instant;

public record PaymentCapturedEvent(
        String eventId,
        String paymentId,
        String orderId,
        long sequence,
        String eventType,
        Instant occurredAt,
        Instant producedAt,
        BigDecimal amount,
        String currency
) {
}
```

Field meanings:

- `eventId`: unique ID of a business event. Used to detect repeated delivery or processing of the same event.
- `paymentId`/`orderId`: entity identifiers. Choose a stable key matching the aggregate whose order the application needs to preserve.
- `sequence`: monotonically increasing sequence number per entity, assigned at an authoritative source.
- `occurredAt`: time when the business event occurred, used for event-time processing.
- `producedAt`: time when the producer prepared to emit the event, useful for measuring pre-append latency.
- `eventType`, `amount`, `currency`: business data with a clear schema.

Do not generate `sequence` from a machine clock or an unsynchronized global counter across producers. Sequences must be meaningful per entity and assigned consistently, such as within the same database transaction that updates the aggregate.

## 3. What is a late event?

A late event is an event whose event time is older than the time progress the processing system has already passed. For example, the system is aggregating transactions for the 10:00–10:05 window but receives an event with `occurredAt=10:03` at processing time 10:09.

Late events are not necessarily errors. Sources commonly send late events due to:

- Offline devices or applications re-syncing.
- Producer retries after timeouts or network disconnects.
- Batch imports of historical data.
- Different network latencies across multiple sources.
- A low-traffic partition causing a stream task's event-time progress to differ from active partitions.

Late and out-of-order are two distinct properties. An event can arrive late according to `occurredAt` yet still carry the newest sequence; conversely, an event with a recent timestamp can carry an older sequence if a producer or source emitted out of order. Measure event lateness and sequence gaps with two separate checks.

The application must define how long late events are accepted, whether previously emitted results are updated, and where overly old events are stored. Never silently drop an event merely because it arrived after an arbitrary processing-time threshold.

## 4. Watermark, stream-time, and grace period

In event-time processing, a watermark estimates the time progress beyond which the system assumes most events with earlier timestamps have arrived. A watermark does not strictly prove no older events remain; events older than the watermark can still appear.

Kafka Streams uses *stream-time* to track a task's event-time progress. Stream-time advances according to the timestamps of processed records; it is not a wall-clock timer advancing continuously when no data arrives. With a windowed operation having a grace period, records remain accepted during the grace interval after the window closes according to stream-time. Once stream-time passes `windowEnd + grace`, records arriving late for that window are considered late and no longer update the closed window.

Example 5-minute window with a 2-minute grace period:

| Record event time | Observed stream-time | Result |
|---|---|---|
| 10:03 | 10:04 | Included in window 10:00–10:05 |
| 10:03 | 10:06 | Window within grace; still accepted |
| 10:03 | 10:08 | Stream-time exceeded 10:07; record is too late and no longer updates the window |

The timestamps in this example are illustrative; window closing depends on the task's actual stream-time, not directly on machine wall-clock time. Stream-time advances with the timestamps of processed records. When a task reads multiple input partitions, uneven data arrival can affect cross-partition processing order; `max.task.idle.ms` lets a task wait briefly for a temporarily empty partition to reduce processing records from another partition too early. This setting does not create a wall-clock watermark and must be balanced against latency.

The grace period is a business policy: a longer grace accepts more late events but delays final results and keeps window state around longer. A shorter grace reduces wait time and state size, but drops more late events from windows.

## 5. Configuring event-time in Kafka Streams

Example using the business timestamp from the payload. In real applications, you can use a `TimestampExtractor` to read `occurredAt` after deserializing the event; if the value is a JSON string, a suitable parser is needed or the value must be deserialized into an object before entering the topology.

```java
import com.example.events.PaymentCapturedEvent;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.streams.processor.TimestampExtractor;

public class EventTimeExtractor implements TimestampExtractor {
    @Override
    public long extract(ConsumerRecord<Object, Object> record,
                        long partitionTime) {
        if (record.value() instanceof PaymentCapturedEvent event) {
            return event.occurredAt().toEpochMilli();
        }
        return record.timestamp();
    }
}
```

Configuring the extractor for Kafka Streams:

```java
Properties properties = new Properties();
properties.put(StreamsConfig.APPLICATION_ID_CONFIG, "payment-window-aggregator");
properties.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
properties.put(StreamsConfig.DEFAULT_TIMESTAMP_EXTRACTOR_CLASS_CONFIG,
        EventTimeExtractor.class.getName());
```

If events are deserialized via `Consumed.with(...)`, ensure the extractor receives the deserialized value type actually used by the topology. With JSON strings, the extractor must parse the string or the producer should map the business timestamp onto the Kafka record timestamp. Never return invalid future or negative timestamps; validate and quarantine events with bad timestamps.

Creating a 5-minute window allowing 2 additional minutes for late events:

```java
Duration windowSize = Duration.ofMinutes(5);
Duration gracePeriod = Duration.ofMinutes(2);

TimeWindows windows = TimeWindows.ofSizeAndGrace(windowSize, gracePeriod);

KTable<Windowed<String>, Long> paymentCounts = builder
        .stream("payments.captured", Consumed.with(Serdes.String(), paymentSerde))
        .selectKey((key, event) -> event.orderId())
        .groupByKey(Grouped.with(Serdes.String(), paymentSerde))
        .windowedBy(windows)
        .count(Materialized.as("payment-counts-by-order-window"));
```

The snippet above illustrates modern Kafka Streams APIs; add imports and `Serde` instances matching your project. `count()` counts records, so if a producer emits duplicates, duplicates are still counted. Event-time windowing does not automatically deduplicate.

If you want to emit only the final result after the window closes, you can use suppression:

```java
KTable<Windowed<String>, Long> finalCounts = paymentCounts.suppress(
        Suppressed.untilWindowCloses(Suppressed.BufferConfig.unbounded()));
```

Suppression buffers must be evaluated carefully because `unbounded()` can consume significant memory when key/window cardinality is high. In production, choose a bounded buffer and a buffer-full policy aligned with business needs, while monitoring state stores and changelogs.

## 6. Choosing a policy for late events

No single late-event policy fits all data types. Choose based on result requirements:

| Policy | When suitable | Trade-off |
|---|---|---|
| Accept within grace | Dashboards/aggregates tolerating late updates within a fixed window | Final result is delayed until grace expires |
| Recompute/backfill | Financial reports or historical data needing accuracy after source sync | Requires recomputation capability and result versioning |
| Late-event side output | All events past grace must be retained for investigation or batch handling | Requires a separate topology/application to route and operate late topics |
| Drop with audit metric | Expired events hold no business value and rules permit discarding | Potential information loss; requires clear metrics and audits |
| Update materialized state | Results can be corrected when older events arrive later | Downstream consumers must accept updates/retractions |

The Kafka Streams window API discards records past grace for closed windows; if business logic needs to keep them, design a lateness check branch and write to a quarantine/late-events topic before information is dropped from the aggregate stream. Do not assume `grace` automatically creates a topic containing late records.

## 7. Detecting duplicates with eventId

Duplicates can arise at multiple layers:

- Producer resending the same event at the application layer after a timeout.
- Producer retrying a request; an idempotent producer handles protocol duplicates within its supported session scope.
- Consumer completing side effects but crashing before committing the offset.
- Consumer retries or retry topics redelivering the same event.
- Upstream re-emitting events due to a replay/backfill job.

`enable.idempotence=true` on the producer does not solve duplicates caused by consumer replays. `eventId` must remain stable across every retry and replay of the same business event. Do not generate a new UUID on each resend of the same event, or consumers will not recognize them as the same event.

For data requiring deduplication, persist processed event IDs in a durable store. PostgreSQL example:

```sql
CREATE TABLE processed_events (
    event_id       VARCHAR(100) PRIMARY KEY,
    aggregate_id   VARCHAR(100) NOT NULL,
    processed_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Insert the event ID and update business data in the same database transaction:

```sql
INSERT INTO processed_events(event_id, aggregate_id)
VALUES (:event_id, :aggregate_id)
ON CONFLICT (event_id) DO NOTHING;
```

If the insert creates a new row, execute the business side effect inside the same transaction. If no row is inserted because the event ID already exists, skip the side effect and treat the record as processed. Commit the Kafka offset only after the database transaction commits successfully. Never split the inbox insert and business update into two independent transactions.

Service example using Spring `TransactionTemplate`:

```java
@Service
public class PaymentEventHandler {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate transactionTemplate;

    public PaymentEventHandler(
            JdbcTemplate jdbc,
            TransactionTemplate transactionTemplate) {
        this.jdbc = jdbc;
        this.transactionTemplate = transactionTemplate;
    }

    public void handle(PaymentCapturedEvent event) {
        transactionTemplate.executeWithoutResult(status -> {
            int inserted = jdbc.update("""
                    INSERT INTO processed_events(event_id, aggregate_id)
                    VALUES (?, ?)
                    ON CONFLICT (event_id) DO NOTHING
                    """, event.eventId(), event.orderId());

            if (inserted == 0) {
                return; // Event already applied earlier.
            }

            int updated = jdbc.update("""
                    UPDATE orders
                    SET paid_amount = paid_amount + ?, updated_at = CURRENT_TIMESTAMP
                    WHERE order_id = ?
                    """, event.amount(), event.orderId());
            if (updated != 1) {
                throw new IllegalStateException("Order was not updated; roll back inbox insert");
            }
        });
    }
}
```

Required imports include `JdbcTemplate`, `TransactionTemplate`, `Service`, and the event type. The `processed_events` table and `orders` table must share the same datasource/transaction manager. For events updating state rather than accumulating, add a sequence check in the update step.

## 8. Preserving order with keys and sequences

Kafka guarantees ordering only within a single partition. If per-order ordering is required, the producer must use `orderId` as the record key so events of the same order route to the same partition under a stable partitioner.

```java
String eventJson = mapper.writeValueAsString(event);
ProducerRecord<String, String> record =
        new ProducerRecord<>("payments.captured", event.orderId(), eventJson);
producer.send(record);
```

The send snippet above uses `StringSerializer` for both key and value as in the earlier producer example. If sending objects directly, configure the corresponding JSON serializer/Serde on the producer.

This still requires application-level control:

- If multiple threads send events for one order, `send()` call order may not match the sequence order assigned in the database.
- If multiple producer instances emit events for one order, Kafka writes records in arrival order at the partition leader; per-producer idempotence does not establish global sequence ordering across producers. Use an outbox/dispatcher ordered per aggregate or a sequence guard on the consumer.
- If the partition count increases, the default partition mapping for keys can change for new events.
- If the consumer hands records off to a worker pool, side effects may finish out of offset order.
- Retry topics can allow later events to reach the main topic before older events waiting for retry.

Therefore, in addition to keys, an incrementing per-aggregate sequence is required. Consumers check the sequence before applying:

| Received sequence | Stored sequence | Action |
|---:|---:|---|
| 8 | 7 | Apply event 8 |
| 8 | 8 | Same eventId: duplicate; different eventId: sequence collision requiring audit |
| 7 | 8 | Older event arriving late; skip or audit per policy |
| 10 | 8 | Missing sequence 9; hold/retry or flag gap to wait for missing event |

Not every event with a sequence lower than current is a duplicate of the same event. It might be a valid historical event arriving late. Use `eventId` to identify duplicates accurately and use sequence to protect aggregate state from stale events.

For business logic requiring exact step-by-step application, use a sequence condition in the update statement:

```sql
UPDATE orders
SET paid_amount = paid_amount + :amount,
    last_sequence = :sequence
WHERE order_id = :order_id
  AND last_sequence = :sequence - 1;
```

If 1 row is updated, the next sequence was applied. If 0 rows are updated, read the current state to classify: sequence already processed (duplicate), older sequence (stale), or a gap exists. On a gap, roll back the transaction so the `eventId` insert is also undone, then retry/reconcile per policy; if you commit the inbox without applying business logic, subsequent redeliveries will be mistaken for already-completed duplicates. For stale events that are acceptable to skip, you can commit the inbox together with the skip decision in one transaction. Execute this statement in the same database transaction as the `eventId` insert so the two mechanisms never diverge.

## 9. Handling out-of-order events: reject, buffer, or reconcile?

When a sequence does not match expectations, the application must decide based on business semantics:

1. **Skip stale events:** suitable for snapshot/state updates where newer sequences completely supersede older state.
2. **Buffer gapped events:** suitable when full state transition chains are needed; hold event 10 waiting for event 9 up to a bounded timeout.
3. **Retry or re-fetch source:** suitable when missing events can be replayed from upstream.
4. **Reconcile:** reload authoritative state from the database/source of truth and continue applying newer events.
5. **Quarantine/DLT:** suitable when an event cannot be processed after allowed attempts or data is invalid.

Buffers must be bounded by event count, size, and time. Without bounds, a persistent sequence gap can grow memory indefinitely. Upon timeout, emit an alert and escalate to reconciliation or quarantine rather than stalling the partition forever.

## 10. Retries and Dead Letter Topics

Retries can alter observed order. For example, a partition holds sequences 1, 2, 3. The consumer hits an error processing sequence 1 and sends it to a retry topic; the consumer proceeds to process 2 and 3. When sequence 1 eventually succeeds on retry, downstream has seen 2, 3, 1.

| Strategy | Ordering | When to use |
|---|---|---|
| Blocking retry at consumer | Holds partition waiting for failing record; lowers partition throughput | Strict ordering needed and errors are usually brief |
| Delayed retry topic | Allows later events to precede retried events | Eventual ordering acceptable or consumer has a sequence guard |
| DLT | Failing events isolated for investigation | Non-retryable errors or retry budget exhausted |
| Per-key reorder buffer | Can restore order if sequence gaps fill within timeout | Bounded late events with business ordering requirements |

When routing an event to retry/DLT, preserve the original `eventId`, key, sequence, event time, and headers. Add metadata such as `original-topic`, `original-partition`, `original-offset`, `delivery-attempt`, `failure-class`, and `failed-at`. Do not generate a new eventId on each retry.

Spring Kafka example using retry topics:

```java
@RetryableTopic(
        attempts = "4",
        backoff = @Backoff(delay = 1000, multiplier = 2.0),
        autoCreateTopics = "false",
        dltTopicSuffix = ".DLT")
@KafkaListener(topics = "payments.captured", groupId = "payment-service")
public void onPaymentCaptured(PaymentCapturedEvent event) {
    paymentEventHandler.handle(event);
}

@DltHandler
public void onDlt(PaymentCapturedEvent event) {
    // Log audit/alert; replay must keep original eventId, key, and sequence.
}
```

This declaration requires importing `RetryableTopic`, `DltHandler`, and `KafkaListener` from Spring Kafka, plus `Backoff` from Spring Retry; `PaymentEventHandler` is injected into the listener bean. `autoCreateTopics=false` requires retry/DLT topics to be pre-created with an appropriate partition count. Non-blocking retry topics improve throughput for other records at the cost of potentially breaking ordering; if strict ordering is required, choose blocking retry or design a sequence guard/reorder buffer. Check your Spring Kafka version because retry topic options and defaults can vary.

## 11. Kafka Streams deduplication and state stores

In stream processing, deduplication can be implemented using a state store holding seen `eventId` values. Each incoming event is checked before updating an aggregate; if the ID already exists within the retention window, skip it. State stores need changelogs for recovery across restarts and retention/expiry policies so storage does not grow unboundedly.

Design considerations:

- Choose deduplication scope: full history, within a time window, or within an aggregate lifecycle.
- If an event replays past the state store retention period, duplicates may be accepted again.
- State store keys should be partitioned appropriately for the topology and task count.
- If Kafka-to-Kafka atomicity is needed, enable exactly-once v2 processing guarantee and let Kafka Streams manage transactions/state changelogs/outputs.
- For database/HTTP side effects, target-side idempotency is still required.

Do not use simple in-memory caches as production dedup stores: restarts lose the ID list and multiple instances do not share state.

## 12. Exactly-once does not mean all side effects run only once

Kafka has multiple layers of semantics:

| Mechanism | Protects |
|---|---|
| Producer idempotence | Producer protocol retries do not append duplicates within the supported producer session |
| Consumer manual commit | Controls group acknowledged position; committing after processing typically provides at-least-once |
| Database inbox/idempotency | Database side effects are not applied twice when records replay |
| Kafka transaction | Atomic consume-transform-produce and committing input offsets alongside Kafka outputs |
| Kafka Streams EOS | Atomicity among input offsets, state stores/changelogs, and Kafka outputs per processing guarantee |

Kafka transactions do not automatically include database transactions or REST APIs. If an application updates a database and then commits a Kafka offset, a crash window still exists between the two systems. An inbox/outbox or coordinated transaction mechanism is needed to bridge this gap.

## 13. Controlling invalid timestamps and clock skew

Event time is trustworthy only when timestamp generation follows clear rules. Common pitfalls:

- Device clocks running fast or slow relative to UTC.
- Timezone-less timestamps interpreted as local time.
- Producers sending future timestamps due to misconfiguration.
- Replayed events using ingestion timestamps instead of original business timestamps.
- Missing or unparseable timestamps.

Recommendations:

- Use ISO-8601 with timezone or epoch milliseconds using UTC convention.
- Record `occurredAt` and `producedAt` separately.
- Validate timestamps fall within an acceptable range relative to receipt time; never silently replace business timestamps with processing time.
- Route events with invalid timestamps to a quarantine topic with source metadata and reason.
- Track `ingestionTime - eventTime` skew by percentiles and by source.

## 14. Metrics and observability

To distinguish late, duplicate, and out-of-order events, emit separate metrics:

| Metric | Interpretation |
|---|---|
| Event lateness | `processingTime - eventTime` or `ingestionTime - eventTime` per a consistent definition |
| Late event count | Number of events falling outside grace/window policies |
| Duplicate event count | Number of times an already-seen eventId was received again |
| Sequence gap count | Number of times a sequence higher than the next expected sequence arrived |
| Stale event count | Number of events with a sequence lower than the already-applied state |
| Retry attempt count | Number of deliveries routed through retry paths by error type |
| DLT count | Number of events quarantined |
| Reorder buffer size/age | Number of events waiting on gaps and age of the oldest waiting event |
| Window update/finalization delay | Delay from window end until final results are emitted |
| Consumer lag | Processing distance behind log end offset; does not replace event lateness |

Low consumer lag does not mean events are not late: historical events may have just been written to Kafka, so lag is 0 while event time is hours old. Conversely, high consumer lag does not always mean old event times if a producer just emitted a burst of current events.

## 15. Lab: generating late, duplicate, and out-of-order events

The goal of this lab is to produce three clearly identifiable event groups and observe processing policies.

### Step 1: create topic

```bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --topic payments.captured \
  --partitions 3 \
  --replication-factor 1
```

In a multi-broker cluster, increase the replication factor according to cluster capacity. Three partitions let you observe key-based distribution; all events with the same `orderId` should share the same key.

### Step 2: emit a normal event sequence

Emit events for the same `orderId` with sequences 1, 2, 3 and ascending timestamps. Record eventId, partition, and offset from the producer callback.

### Step 3: emit a late event

After emitting sequence 3, send a historical event whose `occurredAt` belongs to an earlier window. Keep business sequencing valid per your source model; if it represents missing sequence 2, send sequence 2 to test reordering/gaps. Observe whether the event is accepted within the grace period or classified as late.

### Step 4: emit a duplicate

Resend the exact payload and `eventId` of sequence 2. The producer may append a new record if this is an independent application send; the consumer must recognize the same eventId and skip the second side effect. Compare offsets to see that log duplicates differ from duplicate processing.

### Step 5: create out-of-order arrivals

Send sequences 1, 3, then 2 for the same key. Observe the consumer detecting a gap upon receiving sequence 3 and choosing to buffer, retry, or quarantine. Verify the database sequence guard prevents older events from overwriting newer state.

### Step 6: test retry topics

Cause sequence 1 to fail transiently so it routes to the retry topic while sequences 2 and 3 proceed on the main topic. Observe downstream ordering and verify whether the sequence guard prevents invalid state updates.

### Step 7: reconcile results

- Group logs by eventId to count duplicate processing.
- Group records by eventId and offset to detect duplicates present in the Kafka log.
- Sort by partition/offset to inspect Kafka log order.
- Sort by orderId/sequence to inspect business order.
- Measure lateness and compare against the grace period.
- Verify whether late, retry, and DLT topics preserve the original key/eventId/sequence.

## 16. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Older event overwrites newer state | No sequence or event-time validation | Use version/sequence guards and stale-event rules |
| Duplicate double-credits balance | Relying solely on producer idempotence | Use eventId and an inbox in the same database transaction |
| Window aggregate ignores late events | Stream-time exceeded window end + grace | Increase grace carefully or route late events for backfill |
| Window results emit too late | Long grace, slow stream-time progression, or wait-until-close suppression | Evaluate grace, partition activity, and latency requirements |
| Retries let later events precede earlier ones | Non-blocking retry topics | Use blocking retry when strict order is needed, or a sequence guard |
| Sequence gaps persist long | Missing event never replayed or upstream data loss | Timeout, alert, reconcile with source of truth, and quarantine |
| Duplicates reappear after restart | Dedup stored only in memory | Use a database inbox or Kafka Streams persistent state store |
| Abnormal lateness metrics | Clock skew or timezone parsing bugs | Normalize to UTC, validate timestamp sources, and quarantine bad data |

## 17. Completion criteria

- Distinguish event time, record/ingestion time, and processing time.
- Explain watermarks/stream-time and grace periods in Kafka Streams.
- Identify late events under window policies and choose accept, backfill, side output, or audited drop.
- Detect duplicates using a stable `eventId` across retries/replays.
- Distinguish producer idempotence from consumer/business idempotency.
- Maintain ordering via keys/partitions and validate sequences per aggregate.
- Handle sequence gaps, stale events, and retry/DLT with clear policies.
- Track lateness, duplicates, sequence gaps, retries, DLTs, and consumer lag with dedicated metrics.

## 18. Takeaways

| Issue | Primary control |
|---|---|
| Late events | Event time, watermark/stream-time, grace, and backfill policies |
| Duplicate events | Stable `eventId`, producer idempotence, and database inbox |
| Out-of-order events | Stable keys, per-aggregate sequences, serialized processing, and stale-event guards |
| Retries breaking order | Blocking retries or sequence-aware processing |
| Incorrect window aggregates | Accurate timestamp extractors, appropriate grace, and pre-aggregate dedup |
| Side effects outside Kafka | Database transactions + inbox/idempotency; Kafka EOS does not cover external systems |

Kafka stores records in offset order within each partition, yet applications must determine event time, detect duplicates, and safeguard business order themselves. Use `eventId` to prevent repeated processing, sequences to spot stale events or gaps, and watermarks/grace to manage event-time windows. Retries, rebalances, and parallel processing must be designed alongside these mechanisms so event streams remain accurate even when data arrives late or out of expected order.
