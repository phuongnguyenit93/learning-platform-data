# Windowed Joins and Unmatched Data Within Time Windows

## Combining Two Event Streams by Key and Time

In event streaming, two events can only be combined if they relate to the same entity and occur within a business-acceptable time span. Examples:

- A payment is matched with an order within 10 minutes.
- A card swipe is matched with a device authentication event within 30 seconds.
- A delivery event is matched with its corresponding packing event within 2 hours.

Kafka Streams provides **KStream-KStream windowed joins** to pair two event streams by record key and timestamp. A join emits a result when two records share the same key and their timestamps fall within the join window. Unmatched data can be ignored with an inner join, emitted with a missing counterpart in left/outer joins, or dropped if arriving past the grace period.

To handle this properly, distinguish three concepts:

- **Join window:** the maximum time difference allowed between two records to be paired.
- **Grace period:** the tolerance window for accepting records arriving out of chronological order.
- **Unmatched record:** a record that finds no counterpart within the window by the time the window becomes eligible to close.

Unmatched records and late records are not the same. A record lacking a counterpart when a window closes can be emitted by a left/outer join; a record arriving after grace expires may be discarded from the join operation.

## 1. What Is a KStream-KStream Join?

### 1.1 Joins by Key and Timestamp

A KStream-KStream join combines two event streams. Every record on both sides needs:

- A key to determine whether two records relate to each other.
- A timestamp to determine whether they fall inside the join window.
- A value containing business data passed into the `ValueJoiner`.

Example across two topics:

| Topic | Key | Timestamp | Value |
|---|---|---|---|
| payments | order-42 | 10:00:00 | PaymentAuthorized |
| shipments | order-42 | 10:04:00 | ShipmentCreated |
| payments | order-99 | 10:20:00 | PaymentAuthorized |
| shipments | order-99 | 10:40:00 | ShipmentCreated |

If the join window allows up to 10 minutes of difference, the two records for `order-42` can join; the two records for `order-99` do not match because they are 20 minutes apart.

### 1.2 One Record Can Match Multiple Records

Windowed joins are not one-to-one by default. If one payment has two shipment events with the same key inside the window, the join can produce two outputs. Likewise, one record on the right side can pair with multiple records on the left.

Example:

```text
payments:
  order-42, 10:00, PaymentAuthorized

shipments:
  order-42, 10:02, ShipmentLabelCreated
  order-42, 10:05, ShipmentDispatched

join output:
  PaymentAuthorized + ShipmentLabelCreated
  PaymentAuthorized + ShipmentDispatched
```

If business logic requires exactly one output, add sub-keys, event types, sequence numbers, or filtering logic to pick the right record. Never rely on a window join to imply one-to-one cardinality.

### 1.3 Co-Partitioning Remains Mandatory

Both input streams must be co-partitioned by the join key:

- Same partition count.
- Same keys must route to matching partition numbers in both topics.
- Key serialization and partitioning strategies must be compatible.

Kafka Streams executes joins per task/partition. If `order-42` lands in partition 1 of `payments` yet partition 3 of `shipments`, the task handling one side cannot find the counterpart record in its local state.

If the current key is not the join key, use `selectKey()` and repartition prior to joining. Inspect the topology and internal repartition topics after changing keys.

## 2. Join Windows and Grace Periods

### 2.1 Join Windows Define the Pairing Span

For a record with timestamp `t`, the join window looks for same-key records on the opposite side within a time span around `t`. For example, using a symmetric 5-minute difference window:

\[
|t_{left} - t_{right}| \leq 5\text{ minutes}
\]

If a payment has timestamp 10:00, a shipment at 09:56 or 10:04 can match; a shipment at 10:08 lies outside the window.

The window should reflect business rules rather than being picked arbitrarily just to shrink state. Overly wide windows increase retained records and match combinations; overly narrow windows miss valid delayed events.

### 2.2 Grace Period for Late Data

In distributed systems, an earlier-timestamped record can reach Kafka Streams after a later-timestamped record due to:

- Network or broker delays.
- Connectors reading source logs slowly.
- Producer retries or batch buffering.
- Two source systems emitting at different speeds.
- Consumers/tasks pausing and resuming.

The grace period allows out-of-order records to still participate in joins for a tolerance interval after the window closes in stream time.

Example 5-minute join window, 2-minute grace. If the left record has timestamp 10:00, a right record at 10:04 still lies within the window. If the right record arrives after other records, grace lets the task wait longer so the delayed record still has a chance to pair.

Grace does not expand the allowed business gap between two timestamps. It extends how long the system waits for late data before closing the window.

### 2.3 Stream Time Is Not Wall-Clock Time

Kafka Streams uses record timestamps to advance **stream time** inside a task. Stream time is driven by observed timestamps, not simply the host's current clock.

A record is deemed too late once the corresponding window has closed per stream time and the grace period. Therefore:

- Without new records, wall clock may pass while stream time does not necessarily advance.
- An older-timestamped record can be discarded once stream time moves past it.
- Anomalous timestamps or clock skew can jump stream time ahead and make other records appear late.

Never use `Thread.sleep()` or wall clock to reason about exact join window closure timing. Understand your topology's timestamp extractor, stream time, and grace.

### 2.4 Modern `JoinWindows` Configuration

In Kafka Streams versions supporting the newer API, symmetric windows and grace can be constructed as:

```java
JoinWindows windows = JoinWindows.ofTimeDifferenceAndGrace(
        Duration.ofMinutes(5),
        Duration.ofMinutes(2)
);
```

This example allows two same-key records separated by up to 5 minutes while accepting out-of-order data within a 2-minute grace period.

If using an older Kafka Streams version, the `JoinWindows` factory methods may differ. Check Javadocs for your exact dependency; do not mechanically mix deprecated APIs with modern ones.

## 3. Inner Join: Emitting Only Matched Pairs

### 3.1 Semantics

`join()` between two `KStream`s is an inner join. Output is produced only when:

1. Two records have the same key.
2. Their timestamps fall within the join window.
3. Both records are accepted under stream-time/grace rules.

Records that find no counterpart produce no inner-join output.

```mermaid
flowchart LR
    P[payments KStream] --> J[Inner windowed join]
    S[shipments KStream] --> J
    J --> O[matched-payment-shipment]
```

### 3.2 Java DSL Example

Suppose both topics use `orderId` as the Kafka record key:

```java
KStream<String, PaymentEvent> payments = builder.stream(
        "payments",
        Consumed.with(Serdes.String(), paymentSerde)
);

KStream<String, ShipmentEvent> shipments = builder.stream(
        "shipments",
        Consumed.with(Serdes.String(), shipmentSerde)
);

JoinWindows windows = JoinWindows.ofTimeDifferenceAndGrace(
        Duration.ofMinutes(10),
        Duration.ofMinutes(2)
);

KStream<String, PaymentShipment> matched = payments.join(
        shipments,
        (payment, shipment) -> new PaymentShipment(
                payment.orderId(),
                payment.paymentId(),
                shipment.shipmentId()
        ),
        windows,
        StreamJoined.with(
                Serdes.String(),
                paymentSerde,
                shipmentSerde
        )
);

matched.to(
        "payment-shipment-matched",
        Produced.with(Serdes.String(), paymentShipmentSerde)
);
```

`StreamJoined` declares Serdes for the key and both value types. The output key is the join key—here, `orderId`.

### 3.3 When to Use an Inner Join?

Use an inner join when only complete pairs are meaningful:

- Pairing clicks with impressions within a time span.
- Pairing requests with responses when both exist.
- Pairing payments with shipments when only fully paired orders matter.

If you need to count or track unmatched records, inner join will not emit them automatically. Use a left/outer join or build a separate monitoring stream.

## 4. Left Join: Preserving Unmatched Left-Side Records

### 4.1 Semantics

`leftJoin()` emits results for matched pairs just like an inner join. Additionally, for any left-side record that lacks a right-side counterpart within the window when the window closes, the joiner is invoked with a `null` right-side value.

Unmatched results are not emitted immediately upon reading the left record, since a right record may still arrive later within the window or grace period. Kafka Streams must wait for sufficient stream-time progression to conclude no valid matching record will arrive.

```mermaid
flowchart TD
    L[Left stream record] --> W{Right record with same key in window?}
    W -->|Yes| M[Joiner with both values]
    W -->|No, window closed| U[Joiner with right = null]
    M --> O[Output stream]
    U --> O
```

### 4.2 Java DSL Example

```java
KStream<String, PaymentShipment> result = payments.leftJoin(
        shipments,
        (payment, shipment) -> {
            if (shipment == null) {
                return new PaymentShipment(
                        payment.orderId(),
                        payment.paymentId(),
                        null,
                        "WAITING_FOR_SHIPMENT"
                );
            }

            return new PaymentShipment(
                    payment.orderId(),
                    payment.paymentId(),
                    shipment.shipmentId(),
                    "MATCHED"
            );
        },
        windows,
        StreamJoined.with(
                Serdes.String(),
                paymentSerde,
                shipmentSerde
        )
);
```

Unmatched results are emitted after the window closes, not immediately when `PaymentEvent` is read. Downstream consumers must accommodate this delay.

### 4.3 Left Join Does Not Mean "Never Had a Right Record"

If a left record currently lacks a match while a right record might still arrive within the window/grace, Kafka Streams cannot yet declare it unmatched. Only once the window closes per stream time and grace has expired is the null-side output emitted.

If the system needs an immediate "no shipment yet" response, emit a pending status from a separate business workflow; do not confuse it with a window join's final unmatched emission.

## 5. Outer Join: Preserving Unmatched Records from Both Sides

### 5.1 Semantics

`outerJoin()` preserves both left and right records:

- Two matching records: joiner receives both values.
- Unmatched left record: joiner receives `(left, null)` upon window closure.
- Unmatched right record: joiner receives `(null, right)` upon window closure.

Outer joins are useful when classifying both kinds of missing data—for example, payments without shipments and shipments without payments.

### 5.2 Java DSL Example

```java
KStream<String, PaymentShipmentAudit> audit = payments.outerJoin(
        shipments,
        (payment, shipment) -> {
            if (payment == null) {
                return PaymentShipmentAudit.unmatchedShipment(shipment);
            }
            if (shipment == null) {
                return PaymentShipmentAudit.unmatchedPayment(payment);
            }
            return PaymentShipmentAudit.matched(payment, shipment);
        },
        windows,
        StreamJoined.with(
                Serdes.String(),
                paymentSerde,
                shipmentSerde
        )
);
```

`ValueJoiner` must handle `null` on both sides. Accessing `payment.orderId()` without a null check will throw an error on unmatched right-side records.

### 5.3 Choosing the Join Type

| Join type | Matched pairs | Unmatched left | Unmatched right |
|---|---|---|---|
| `join()` | Emits output | No output | No output |
| `leftJoin()` | Emits output | Output with right null | No output |
| `outerJoin()` | Emits output | Output with right null | Output with left null |

Choose the join type based on business rules and unmatched handling policy, not simply to maximize output volume.

## 6. Timestamps and Event Time

### 6.1 Event Time vs. Processing Time

A record's timestamp can represent:

- **Event time:** when the event actually occurred in the source system.
- **Ingestion time:** when the broker recorded the record.
- **Processing time:** when the Streams application processed the record.

Windowed joins rely on the record timestamps observed by Kafka Streams. If producers do not supply timestamps or the timestamp extractor is wrong, windows may reflect ingestion time rather than business time.

For instance, a payment happens at 10:00 yet a connector publishes it at 10:15. Using ingestion time can prevent pairing it with a 10:05 shipment event even though the two business events occurred only 5 minutes apart.

### 6.2 Using a Payload-Based Timestamp Extractor

If event payloads include `occurredAt`, create a `TimestampExtractor`:

```java
public final class PaymentTimestampExtractor implements TimestampExtractor {
    @Override
    public long extract(ConsumerRecord<Object, Object> record,
                        long partitionTime) {
        PaymentEvent event = (PaymentEvent) record.value();
        return event.occurredAt().toEpochMilli();
    }
}
```

Attach the extractor when defining the source:

```java
Consumed<String, PaymentEvent> paymentConsumed = Consumed
        .with(Serdes.String(), paymentSerde)
        .withTimestampExtractor(new PaymentTimestampExtractor());

KStream<String, PaymentEvent> payments =
        builder.stream("payments", paymentConsumed);
```

This snippet assumes the payload deserializes to `PaymentEvent` and `occurredAt` is always valid. Production code must explicitly handle null values, negative timestamps, malformed values, and timestamps far in the future.

### 6.3 Clock Skew and Timestamp Quality

If two source systems run unsynchronized clocks, event times can drift apart. For example, if the payment service clock runs 3 minutes ahead of the shipment service, a 2-minute join window could miss valid business pairs.

To reduce risk:

- Synchronize source host clocks via NTP/PTP per infrastructure standards.
- Designate authoritative timestamp sources per event.
- Set sensible bounds for future/past timestamps.
- Monitor event-time lag distributions and record lateness.
- Avoid silently rewriting timestamps with consumer wall clock without business rules.

## 7. Unmatched Records and Late Records Are Different Cases

### 7.1 Unmatched: Window Closes with No Valid Match

A payment may have no same-key shipment within the join span. In a left join, once the window closes, Kafka Streams emits a result with a `null` shipment. This is a valid unmatched outcome per window policy.

### 7.2 Late: Record Arrives After Grace

A shipment may carry a timestamp matching a payment yet arrive after stream time has passed `windowEnd + grace`. That record is too late for the current join and will not revive the closed window.

Example:

```text
Join window: 5 minutes
Grace:       2 minutes

Payment timestamp:       10:00
Shipment timestamp:      10:04
Shipment arrival:        after stream-time has closed the window

Result:
- If shipment arrives before grace ends: can join.
- If shipment arrives after grace: treated as late and does not pair in the closed window.
```

If a left join already emitted an unmatched result for the payment, the overly late shipment record does not automatically revise the prior output. Handling post-grace late data requires a separate correction/reconciliation stream or increasing grace to match real SLAs.

### 7.3 Why Is Infinite Grace Not a Solution?

Longer grace allows more delayed data, but:

- State stores retain records longer.
- Join outputs and unmatched results are delayed.
- Disk usage, changelog volume, and restore times increase.
- Timestamp bugs can pin state indefinitely.

Pick grace from real lateness distributions—such as p99/p99.9—plus operational margin. Measure in production and adjust via controlled topology/version plans.

## 8. How Should Unmatched Data Be Handled?

### 8.1 Classifying Root Causes

Not every unmatched record is an error:

| Cause | Example | Handling |
|---|---|---|
| Counterpart hasn't happened yet | Payment authorized, shipment not created | Emit pending status or wait on business flow |
| Counterpart does not exist | Record missing from source system | Record unmatched and alert per SLA |
| Key mismatch | `order-42` vs. `42` | Normalize keys before publishing/joining |
| Timestamp outside window | Two events separated by too much time | Adjust window if appropriate or treat as unmatched |
| Record arrived past grace | Connector lag or outage | Controlled correction/replay |
| Record filtered out | One side dropped by a predicate | Inspect topology/filter logic |
| Null key | Producer omitted key | Fix producer; null-keyed records cannot join by key |
| Wrong Serde/schema | Key/value deserialization mismatch | Fix contract and handle bad records |

### 8.2 Separating Matched and Unmatched Outputs

You can construct an output object carrying join status and branch it:

```java
KStream<String, PaymentShipment> joined = payments.leftJoin(
        shipments,
        (payment, shipment) -> shipment == null
                ? PaymentShipment.unmatched(payment)
                : PaymentShipment.matched(payment, shipment),
        windows,
        StreamJoined.with(
                Serdes.String(),
                paymentSerde,
                shipmentSerde
        )
);

KStream<String, PaymentShipment>[] branches = joined.branch(
        (key, value) -> value.status().equals("MATCHED"),
        (key, value) -> value.status().equals("UNMATCHED")
);

branches[0].to("payment-shipment-matched");
branches[1].to("payment-shipment-unmatched");
```

`branch()` evaluates predicates in order; each record routes to the first matching branch. Configure output Serdes and define retention/replay policies for the unmatched topic.

### 8.3 An Unmatched Topic Is Not a DLT

Unmatched output is a business outcome: two records did not pair within the window. A DLT holds records that failed technical processing after retries. Do not merge both concepts into a single topic if downstream needs to distinguish technical failures from valid unmatched results.

## 9. State Stores and the Cost of Windowed Joins

### 9.1 Why Must Joins Hold State?

When a record from one side arrives first, Kafka Streams must store it while waiting for a same-key record from the other side. Window stores retain records still eligible to participate in joins; once the window and grace pass, state can be purged per retention.

```mermaid
flowchart TD
    A[Record from stream A] --> S[Window state store]
    B[Record from stream B] --> S
    S --> C{Same key and timestamp within window?}
    C -->|Yes| J[Emit joined result]
    C -->|No match yet| W[Wait until window closes]
    W --> U[Inner: ignore / Left-Outer: emit null-side]
```

### 9.2 Estimating State

State depends on:

- Input record rates per second on both streams.
- Join window size and grace.
- Serialized key/value sizes.
- Duplicate keys occurring inside the window.
- RocksDB, changelog, and caching overhead.

Rough initial estimate:

\[
StateBytes \approx InputRate \times RetentionTime \times AverageStoredRecordBytes
\]

This is only a starting estimate; joins store state for both sides, and real overhead is substantially higher. Benchmark with real traffic and record sizes.

### 9.3 Retention Must Cover Window and Grace

The window store must retain records long enough to join records arriving within the window and grace period. Kafka Streams manages retention based on join/window settings and API version; if customizing materialization/stores, ensure retention is never shorter than required.

Do not shrink retention solely to save disk without confirming the impact on late data. Early state eviction causes the join to miss valid pairs.

### 9.4 Local State and Changelogs

State stores are typically backed by changelog topics to recover across task migrations or process restarts. Monitor:

- State store size and disk usage.
- Changelog throughput/lag.
- Restore duration.
- RocksDB compaction/cache.
- Join processing latency and dropped records.

Do not manually delete window store changelogs or internal repartition topics while the application is active.

## 10. Repartitioning and Key Strategy Before Joins

### 10.1 Join Keys Must Match

Suppose the `payments` topic key is `paymentId`, while the `shipments` topic key is `orderId`. Even if both payloads contain `orderId`, joins compare Kafka record keys by default. Rekey first:

```java
KStream<String, PaymentEvent> paymentsByOrder = payments
        .selectKey((paymentId, payment) -> payment.orderId())
        .repartition(Repartitioned.with(
                Serdes.String(),
                paymentSerde
        ));
```

Then confirm `shipments` also uses `orderId` as its key and both inputs are co-partitioned.

### 10.2 Repartitioning Has Costs

Repartitioning writes records to an internal topic and reads them back under the new partitions. It adds network, disk, serialization, and latency overhead. When joins are central to the pipeline, prefer having producers emit records with the join key from the start where feasible.

### 10.3 Null Keys Cannot Join by Key

Windowed joins are key-based. Records lacking keys cannot join normally. Validate keys at the producer/ingestion layer; if keyless records are business-valid, choose another correlation ID strategy rather than relying on null join keys.

## 11. Testing Windowed Joins

### 11.1 Explicit Timestamp Testing

In Kafka Streams tests, use `TopologyTestDriver` and `TestInputTopic` to supply explicit timestamps. This tests event-time deterministically without depending on test execution clock time:

```java
TestInputTopic<String, PaymentEvent> paymentInput =
        testDriver.createInputTopic(
                "payments",
                stringSerializer,
                paymentSerializer
        );

TestInputTopic<String, ShipmentEvent> shipmentInput =
        testDriver.createInputTopic(
                "shipments",
                stringSerializer,
                shipmentSerializer
        );

paymentInput.pipeInput(
        "order-42",
        payment,
        Instant.parse("2026-11-20T10:00:00Z")
);

shipmentInput.pipeInput(
        "order-42",
        shipment,
        Instant.parse("2026-11-20T10:04:00Z")
);
```

Check test APIs and timestamp overloads against your Kafka Streams version. The test driver verifies topology logic and outputs deterministically without needing a real cluster.

### 11.2 Scenarios to Test

- Two records with the same key and timestamps inside the window: matched output produced.
- Same key yet timestamps outside the window: inner join emits nothing.
- Different keys despite close timestamps: no output.
- Left join without right record: emits unmatched when window closes.
- Outer join without counterparts on both sides: emits respective unmatched results.
- Out-of-order records within grace: still eligible to join.
- Records arriving past grace: excluded from join.
- Multiple records sharing a key inside the window: verify expected match count.
- Null keys/values and deserialization errors: handled per policy.
- Task restart/state restore: active join state is not lost.

### 11.3 Testing Window Closure Requires Advancing Stream Time

Because stream time is driven by record timestamps, testing unmatched output requires piping additional records whose timestamps advance far enough to close windows past grace. Merely waiting on wall-clock time in tests will not advance stream time.

## 12. Monitoring and Operations

Monitor both input lag and time quality:

| Metric/Observation | Meaning |
|---|---|
| Consumer lag per input | One slow side can cause missed pairs or higher latency |
| Event-time lag | Difference between event timestamp and processing time |
| Late/dropped record count | Records no longer accepted by window/grace or dropped elsewhere |
| Join output rate | Number of matched pairs produced |
| Unmatched output rate | Rate of records lacking counterparts after window closure |
| Window store size | Currently retained state |
| Restore time | Time to recover tasks/state |
| Repartition topic lag | Delay introduced by rekeying/repartitioning |
| Processing latency | Join and downstream processing time |

Exact metric names depend on Kafka Streams version and metrics reporters. Use JMX/metrics from your running release, supplemented with business metrics for matched/unmatched counts by event type and source.

Alerts should reflect baselines and SLAs. For example, a spike in unmatched rates may point to a stalled connector, key format change, or broken timestamp extractor; rising late-record rates may indicate source lag exceeding grace.

## 13. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Joining by key only, ignoring timestamps | Pairs temporally unrelated events | Choose window matching business SLA |
| Using ingestion time instead of event time | Valid pairs appear outside the window | Configure proper timestamp extractor |
| Grace too short | Late records dropped | Measure p99 lateness and set suitable grace |
| Grace too long | Increases state, restore time, and unmatched latency | Bound by SLA and resources |
| Assuming unmatched emits immediately | Downstream reacts before window closes | Design pending state or await window closure |
| Confusing late with unmatched | Misses silently dropped data | Track dropped/late separately |
| Using inner join when auditing missing data | Unmatched records are invisible | Use left/outer join or monitoring branch |
| Inputs not co-partitioned | Join misses same-key records | Align partition counts/partitioners |
| Different keys across topics | No pairs formed despite shared payload ID | Normalize keys and repartition |
| Assuming join is one-to-one | Emits unexpected duplicate matches | Define cardinality and business deduplication |
| Failing to advance stream time in tests | Tests fail to emit expected unmatched outputs | Pipe timestamps far enough to close windows |
| Deleting changelogs/window state | Destroys state recoverability | Protect internal topics and test restore |

## 14. Windowed Join Design Process

1. Identify the two event types and business relationship to pair.
2. Choose a stable join key with identical semantics in both topics.
3. Select the authoritative timestamp and configure extractors if needed.
4. Define the join window based on valid temporal separation.
5. Measure real lateness and select a grace period.
6. Choose inner, left, or outer join based on unmatched handling.
7. Verify co-partitioning and determine whether repartitioning is required.
8. Size state stores, retention, and changelogs.
9. Design an output schema distinguishing matched and unmatched records.
10. Test out-of-order, late, missing-key, multi-match, and restart cases.
11. Monitor input lag, event-time lag, late/drop, unmatched, and state size.
12. Build correction/reconciliation for post-grace arrivals if required by the business.

## 15. Production Checklist

- Join keys are stable and both inputs are co-partitioned.
- Timestamps represent accurate event time or chosen semantics.
- Timestamp extractors validate anomalous timestamps.
- Join windows reflect business time spans.
- Grace periods are backed by real lateness and SLAs.
- Correct inner/left/outer semantics selected.
- Unmatched outputs are distinguished from late/dropped records.
- `ValueJoiner` handles nulls on the appropriate sides.
- Cardinality is defined: one-to-one, one-to-many, or many-to-many.
- Window state retention covers window and grace.
- Repartition/changelog topics have proper replication and monitoring.
- Downstream consumers tolerate delayed outputs and potential duplicates.
- Metrics exist for matched, unmatched, late, dropped, lag, and state size.
- Out-of-order, grace expiry, task restarts, and state restores have been tested.
- A reconciliation procedure exists for records arriving past grace.

## Conclusion

Windowed joins in Kafka Streams pair two `KStream`s sharing the same key and timestamps within a permitted time window. Inner joins emit only matched pairs; left joins preserve unmatched left-side records upon window closure; outer joins preserve unmatched records from both sides. Grace periods tolerate out-of-order arrivals, yet records arriving once a window has closed per stream time and grace will not reopen the join.

To handle unmatched data properly, choose accurate event-time timestamps, co-partition inputs, set windows/grace to match SLAs, distinguish unmatched from late records, and monitor state stores. When business logic requires updating outcomes past grace, build separate correction/reconciliation pipelines. Together, these choices let KAFKA pipelines join events with accurate temporal relationships while controlling latency, state, and recoverability.
