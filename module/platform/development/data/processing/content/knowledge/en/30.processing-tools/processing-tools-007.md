# Role of Apache Kafka and Accompanying Event Processing Tools

## 1. Problem: How Does a Pipeline Operate When Data Arrives Continuously?

In the **DATA_PROCESSING** module, we design pipelines for **normalization, filtering, transformation, joining, grouping, and aggregation** using Java Collections and the Stream API, while distinguishing **batch**, **streaming**, and **distributed** processing along with **state, time windows, load throttling, error handling, and result verification**.

Suppose an e-commerce platform receives thousands of order events per second. The system wants to:

1. Ingest events from multiple services without forcing senders to wait for every consumer to finish processing.
2. Allow independent groups to process events: fraud detection, revenue reporting, notifications.
3. Compute revenue by region, update statistics across 5-minute windows, and join events with reference data.
4. Recover from failures, handle late events, and prevent data loss or uncontrolled double counting.

**Apache Kafka** solves the core problem of **writing, storing, and distributing streams of event records**. To perform stateful operations such as **windows, joins, and aggregations**, Kafka is commonly paired with **Kafka Streams, Apache Flink, Spark Structured Streaming**, or other stream processing engines. **Kafka Connect** helps move data between Kafka and external systems.

> Kafka is an event streaming platform for storing and distributing events in partitioned logs. Kafka does not automatically execute `groupingBy`, joins, or window calculations merely because events were written to a topic.

## 2. What Is Kafka and What Part Does It Own?

Kafka is commonly described as an **event streaming** platform. Core concepts to understand:

| Concept | Role | Example |
| --- | --- | --- |
| **Event / record** | Record containing key, value, timestamp, and metadata | `key=order-101`, value holding order details |
| **Producer** | Sends records to a topic | Order service emits `OrderCreated` |
| **Topic** | Named stream of records grouped by purpose | `orders.created` |
| **Partition** | Ordered log segment with its own offsets | Topic with 6 partitions |
| **Broker** | Kafka server receiving, storing, and serving records | One Kafka node in a cluster |
| **Consumer** | Reads records by offset | Analytics service |
| **Consumer group** | Lets multiple consumers share work within the same group | `revenue-reporting` group |
| **Offset** | Position of a record within **a single partition** | Partition 2, offset 143 |
| **Replication** | Stores partition replicas across brokers per configuration | Replicas for higher availability |
| **Retention / compaction** | Policy retaining records by time/size or keeping latest value per key | Raw events retained 7 days, state topic configured as compacted |

A producer **does not send directly to each consumer**. The producer writes once to a topic; independent consumer groups can read those same events at their own pace, provided records remain within retention.

```mermaid
flowchart LR
    P["Order service - Producer"] --> K["Kafka topic: orders.created"]
    K --> G1["Group: fraud-check"]
    K --> G2["Group: revenue"]
    K --> G3["Group: notification"]
    G1 --> F["Fraud check"]
    G2 --> R["Normalize / aggregate"]
    G3 --> N["Send notification"]
```

### 2.1. Record Keys, Partitions, and Ordering

Kafka guarantees **record order within the same partition** according to log order. Kafka does not guarantee a global order across all partitions of a multi-partition topic. With standard producer configuration, records sharing the same key are routed to the same partition, preserving relative order for an entity like `orderId`, though this behavior also depends on the partitioner and configuration changes.

Examples:

- Use `key=orderId` when all updates for **one order** must be read in relative order within the same partition.
- Use `key=customerId` when grouping and preserving event order per **customer**.
- Using `key=region` can group by region, but if one region dominates traffic, that key's partition risks becoming a **hot spot (data skew)**.

When changing partition counts or partitioning rules, never assume old and new events for a key always reside on the exact same partition forever; review ordering contracts and migration steps.

### 2.2. A Consumer Group Is Not Internal Broadcast

Consumers **within the same group** split partition reads: at any time, each partition is typically assigned to one consumer in that group. If consumer count exceeds partition count, excess consumers stay idle. **Different groups** can read the same records independently.

For a 6-partition topic, a single consumer group normally cannot increase partition parallelism by adding 30 consumers to that same group. Scalability also depends on read speed, processing work, and how data is partitioned.

### 2.3. Offsets and Data Retention

An offset represents the **read/committed position**, not a guarantee that downstream external business logic succeeded. Kafka retains records after consumers read them; consumers can re-read by resetting offsets while records remain within retention.

Retention should not be treated as permanent storage: records expire per configuration. **Log-compacted** topics retain the latest value per key rather than full history. Policies must match event replay and state recovery requirements.

## 3. Where Do Kafka, Kafka Connect, and Other Processing Tools Fit?

```mermaid
flowchart LR
    DB[("Database / CDC")] --> C1["Kafka Connect Source"]
    API["Event-emitting app"] --> P["Kafka Producer"]
    C1 --> T1["Kafka: raw events topic"]
    P --> T1
    T1 --> S1["Kafka Streams / Flink / Spark"]
    S1 --> T2["Kafka: processed topic"]
    T2 --> C2["Kafka Connect Sink"]
    C2 --> DW[("Data warehouse / search")]
    T2 --> APP["Result-consuming app"]
```

Layer roles:

- **Kafka broker / cluster:** ingests and stores event streams, serves producers/consumers, partitions and replicates data.
- **Kafka Connect:** framework running **source connectors** to bring external data into Kafka and **sink connectors** to push Kafka data outward. Supports simple record transformations (*Single Message Transforms*), but should not replace a computation engine for complex joins or windows.
- **Kafka Streams:** stream processing library embedded directly inside a **Java** application, offering `KStream`, `KTable`, aggregations, joins, windows, and managed state stores. Deployed and scaled by running multiple instances of our application.
- **Apache Flink:** standalone stream processing engine focused on stateful processing, event time, watermarks, windows, checkpoints, and cluster coordination; Kafka can act as source/sink.
- **Spark Structured Streaming:** streaming API built on the DataFrame/Dataset model using the Spark engine; suitable when Spark and SQL/analytics pipelines are already in place, with its own trigger, state, and checkpoint rules.
- **ksqlDB (if deployed):** SQL interface to build filters, transformations, joins, and aggregations over Kafka streams; built on Kafka Streams. Support and operations depend on the platform version in use.

Never equate Kafka brokers with Kafka Streams: **Kafka Streams is a processing library** using Kafka as event transport and state/changelog storage, not an automatic server feature turned on whenever a topic is created.

## 4. Comparison by Use Case

| Criterion | Kafka Brokers | Kafka Connect | Kafka Streams | Apache Flink | Spark Structured Streaming |
| --- | --- | --- | --- | --- | --- |
| Primary purpose | Write, retain, and distribute events | Integrate data systems | Event processing inside Java apps | Stateful stream processing engine | Streaming engine via DataFrame/SQL |
| Per-record filter/transform | Handled by consumers or other tools | Simple SMTs | Yes | Yes | Yes |
| Complex group/join/window | Not directly | Not its primary goal | Yes | Yes | Yes, depending on operation/mode |
| Processing state management | Not business computation state | Separate connector/offset state | State stores/changelogs | State backends/checkpoints | State stores/checkpoints |
| Deployment model | Kafka cluster | Connect workers/connectors | Java application instances | Jobs on Flink cluster | Streaming queries on Spark |
| Sources/sinks | Kafka producers/consumers | Broad connector ecosystem | Kafka topics as central model | Kafka and many sources/sinks | Kafka and many sources/sinks |
| Typical use case | Event backbone, replay within retention | CDC, syncing to search/warehouses | Real-time Java microservice aggregations | Stateful streaming, joins, event time | Streaming analytics alongside Spark |

This table outlines **roles**, not a speed ranking. Selection depends on latency targets, event volume, state needs, language, operational capability, sources/sinks, and processing guarantees.

## 5. Event Modeling and Data Contracts Before Processing

Suppose topic `orders.raw` receives:

```text
key:   A001
value: A001,HN,120000

key:   A002
value: A002,HCM,80000

key:   A003
value: A003,HN,250000
```

With these three events, a **cumulative revenue** aggregation by region yields:

| Region | Order Count | Revenue (VND) |
| --- | ---: | ---: |
| HN | 2 | 370.000 |
| HCM | 1 | 80.000 |
| **Total** | **3** | **450.000** |

The example intentionally uses a simple three-column CSV to illustrate Kafka Streams. Production systems require explicit schemas (JSON Schema, Avro, Protobuf, or equivalent), unique **`eventId`**, schema versioning, event timestamps, stable keys, and rules for missing/malformed data. The example CSV **does not** support quoted fields containing commas.

### Event Time vs. Processing Time

- **Event time**: when the event actually occurred, e.g., an order placed at 10:01.
- **Processing time**: when the worker processes the event, possibly 10:04 due to network delay or pipeline downtime.
- **Ingestion time**: when the system received the event, which may differ from event time.

Kafka records carry timestamps; their meaning depends on producer/broker configuration and assignment. If business logic uses **event time**, ensure producers attach accurate timestamps or processors extract timestamps from the payload properly. Never infer business time solely from when a consumer receives a record.

## 6. Kafka Streams Example: Grouping and Summing Revenue by Region

**Kafka Streams** runs directly inside a Java application. Each instance owns tasks corresponding to input partitions and processing topologies. Adding instances can scale processing up to partition, CPU, and infrastructure limits.

The snippet below illustrates a **Java 11+** program using the Kafka Streams API. Add the `org.apache.kafka:kafka-streams` dependency matching your Kafka environment. Before running, ensure an accessible Kafka cluster and properly configured `orders.raw` and `orders.revenue-by-region` topics. It does not run with the pure JDK alone.

```java
import java.util.Locale;
import java.util.Properties;

import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.KafkaStreams;
import org.apache.kafka.streams.StreamsBuilder;
import org.apache.kafka.streams.StreamsConfig;
import org.apache.kafka.streams.kstream.Consumed;
import org.apache.kafka.streams.kstream.Grouped;
import org.apache.kafka.streams.kstream.KStream;
import org.apache.kafka.streams.kstream.KTable;
import org.apache.kafka.streams.kstream.Materialized;
import org.apache.kafka.streams.kstream.Produced;

public final class RevenueByRegion {
    private static String normalize(String csv) {
        String[] fields = csv.split(",", -1);
        if (fields.length != 3
                || fields[0].trim().isEmpty()
                || fields[1].trim().isEmpty()) {
            throw new IllegalArgumentException("Invalid event: " + csv);
        }
        String region = fields[1].trim().toUpperCase(Locale.ROOT);
        long amount = Long.parseLong(fields[2].trim());
        return region + "," + amount;
    }

    private static String regionOf(String normalized) {
        return normalized.substring(0, normalized.indexOf(','));
    }

    private static long amountOf(String normalized) {
        return Long.parseLong(
                normalized.substring(normalized.indexOf(',') + 1));
    }

    public static void main(String[] args) {
        Properties config = new Properties();
        config.put(StreamsConfig.APPLICATION_ID_CONFIG,
                "revenue-by-region-demo-v1");
        config.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
                "localhost:9092");

        StreamsBuilder builder = new StreamsBuilder();
        KStream<String, String> events = builder.stream(
                "orders.raw",
                Consumed.with(Serdes.String(), Serdes.String()));

        KStream<String, String> normalized = events
                .filter((key, value) -> value != null && !value.isBlank())
                .mapValues(RevenueByRegion::normalize);

        KTable<String, Long> revenue = normalized
                .groupBy(
                        (orderId, value) -> regionOf(value),
                        Grouped.with(Serdes.String(), Serdes.String()))
                .aggregate(
                        () -> 0L,
                        (region, value, current) ->
                                Math.addExact(current, amountOf(value)),
                        Materialized.with(Serdes.String(), Serdes.Long()));

        revenue.toStream().to(
                "orders.revenue-by-region",
                Produced.with(Serdes.String(), Serdes.Long()));

        KafkaStreams streams = new KafkaStreams(builder.build(), config);
        Runtime.getRuntime().addShutdownHook(
                new Thread(streams::close));
        streams.start();
    }
}
```

### Execution Flow

1. `builder.stream("orders.raw", ...)` consumes the input event stream. `filter` and `mapValues` describe filtering and normalization.
2. `groupBy((orderId, value) -> regionOf(value), ...)` changes the **grouping key** from order ID to region. Changing keys can cause Kafka Streams to create an **internal repartition topic** to co-locate records by region.
3. `aggregate(...)` updates per-key totals using a **state store** managed by Kafka Streams. `Math.addExact` detects `long` overflow.
4. `KTable<String, Long>` represents the **current revenue value** per region, updating over time. When converted via `toStream()`, the application can emit updates like `HN=120000` followed by `HN=370000`, rather than a single final batch result.
5. The output topic carries per-key updates. Downstream systems must interpret them as **new total values**, not increments to add again.

Starting with empty state and ingesting the three sample events exactly once yields final state `HN=370000`, `HCM=80000`. **Replaying the same events into an application retaining prior state will double-count revenue.** Business-level event deduplication requires identifying keys/idempotency or an appropriate update model; Kafka's *exactly once* processing option does not automatically deduplicate duplicate business events sent by producers.

### Intentional Limitations of the Example

- When `normalize` throws on a malformed record, the app may halt instead of routing to a dead-letter topic. Production systems must choose an explicit policy: fail, skip with metrics, or route bad events to a separate stream.
- The example does not handle updates or cancellations of previously recorded orders. Cumulative sums are only valid when inputs are **valid additive amounts**. For order value changes, a delta, upsert, or recomputation model is needed.
- `amount` is represented as `long` in VND; decimal currencies and rounding rules require appropriate numeric types.
- `APPLICATION_ID_CONFIG` defines the Streams application identity and ties to state and consumer groups; never change `application.id` arbitrarily when intending to resume a running application.

## 7. Time Windows and State: Why Not Just Use Java Stream API?

`java.util.stream.Stream` suits bounded datasets or single-pass sequences within one JVM. It does not natively provide **persistent state across invocations, state recovery, event-time windows, checkpoints**, or recovery for a continuous streaming application.

Kafka Streams provides windowed grouping. For example, counting orders by region in **5-minute tumbling windows** with a **1-minute grace period**, reusing `normalized` from above:

```java
// Add import java.time.Duration;
// Add import org.apache.kafka.streams.kstream.TimeWindows;
// Kafka Streams API provides TimeWindows.ofSizeAndGrace(...).
var ordersPerRegionWindow = normalized
        .groupBy(
                (orderId, value) -> regionOf(value),
                Grouped.with(Serdes.String(), Serdes.String()))
        .windowedBy(TimeWindows.ofSizeAndGrace(
                Duration.ofMinutes(5), Duration.ofMinutes(1)))
        .count();
```

This is a **record count**, not a revenue sum. To sum revenue per window, replace `count()` with an appropriate `aggregate`. Because windows rely on timestamps, results depend on the timestamp extractor, late-event handling, and how stream time advances.

**Grace** defines the allowed lateness interval for a window before rejecting overly late records based on Kafka Streams' *stream-time*. It does not mean workers wait one wall-clock minute before emitting every result. If you need **a single final result per window**, evaluate suppression mechanisms, state retention costs, and window-closing conditions.

### Differences Across Event Processing Tools

- **Kafka Streams:** uses record timestamps and *stream-time* to drive window and grace operations; manages state via state stores and changelogs.
- **Apache Flink:** supports watermarks, event-time timers, and state checkpoints; well suited for complex late-event, join, and state control.
- **Spark Structured Streaming:** uses a query/DataFrame model, watermarks, and stateful operators; requires checkpoint configuration and understanding execution modes to meet SLAs.

No tool automatically decides business questions like *"Should an event arriving 20 minutes late still count toward the previous hour's revenue?"* That must be specified in the processing contract.

## 8. Kafka Connect and CDC: When to Use Them?

Suppose a database holds an orders table and we want to sync changes to a Kafka topic. A **source connector** can ingest records from a source system into Kafka; specialized connectors tracking **Change Data Capture (CDC)** can read database change streams directly.

A common flow:

```text
Database transaction
    -> CDC/source connector
    -> order change topic
    -> Kafka Streams / Flink (filter, normalize, join, aggregate)
    -> processed data topic
    -> sink connector
    -> data warehouse / search index
```

**Kafka Connect helps move data**, configure connectors, track progress, and execute integration tasks per connector mechanics. With CDC, distinguish whether an event is an **insert, update, delete, or snapshot record**; never assume every event is a "new order" and add its amount blindly.

For instance, if `order-101` changes revenue from 120,000 to 150,000, a proper aggregation must apply **+30,000** (or recompute via table semantics), rather than adding the entire 150,000 as a new order. Choosing between an **event log (change events)** and an **upsert/changelog stream (latest state)** shapes the aggregation design.

If the source already has an API and event volume is small, a custom producer can be simpler than operating a Connect cluster. Conversely, Connect shines when proven connectors exist and long-term operational data integration is required.

## 9. Event Delivery Does Not Guarantee Exactly-Once Business Processing

To understand **delivery semantics**, separate multiple boundaries:

| Boundary | Potential Issue | Mechanisms to Consider |
| --- | --- | --- |
| Producer → Kafka | Retried sends, lost acks, broker errors | Idempotent producer, `acks`, retries, and transactions for multi-record atomicity |
| Kafka → Consumer | Consumer finishes processing before committing offset; re-reads on restart | Offset commit management and idempotent operations |
| Processor → Kafka | Writing outputs and committing input positions together | Kafka transactions and supported processing guarantees |
| Processor → DB / HTTP | Write succeeds but app crashes before recording progress; retry causes duplicate writes | Idempotency keys, upserts, unique constraints, outbox, or appropriate transactions |
| Window/state | Worker failure or late arrivals | State stores, changelogs, checkpoints, timeouts, and late-event policies |

### At-Most-Once, At-Least-Once, Exactly-Once

- **At-most-once:** events may be lost but are not intentionally reprocessed after premature progress commits.
- **At-least-once:** prioritizes not dropping durably stored data under recovery assumptions; events may be reprocessed after failures, requiring deduplication.
- **Exactly-once:** always ask **within what scope**. Kafka Streams offers `processing.guarantee=exactly_once_v2` to atomically coordinate writes to Kafka topics, state updates, and offset commits within supported boundaries when infrastructure requirements are met.

**Never infer** from enabling `exactly_once_v2` that external HTTP calls, email sends, external DB writes, or business-duplicate producer events automatically become exactly-once. Side effects outside Kafka transactions require dedicated idempotency and reconciliation.

## 10. Partitions, Consumer Lag, and Load Throttling

A streaming pipeline must balance **incoming event rate** against **processing capacity**.

Suppose producers send 10,000 records/sec while consumers process 6,000 records/sec. Queued records accumulate, typically observed as **consumer lag** (the gap between latest log offsets and committed/processed offsets). If the imbalance persists longer than retention, data risks expiring before consumption.

Primary levers:

1. **Scale consumers/tasks** when partitions and workload permit.
2. **Optimize processing:** filter early, batch sensibly, avoid per-record DB queries when batching or safe caching works.
3. **Bound external I/O:** connection pools, semaphores, and rate limits; adding consumers does not mean a database can absorb matching concurrency.
4. **Adjust partition counts** carefully, evaluating impacts on keys, ordering, load balance, and migrations.
5. **Monitor state and shuffles/repartitioning:** high-cardinality aggregations/windows or joins can grow RAM, disk, and changelogs.
6. **Apply backpressure or pause/resume** at the consumer/processing layer; never maintain unbounded in-memory queues.

Lag alone is insufficient: an app can have low lag while writing wrong results, or experience temporary acceptable lag spikes during traffic bursts. Measure **throughput, p95/p99 processing latency, error counts, rejected counts, state size, rebalances, and result accuracy**.

### Data Partitioning and Hot Keys

If 80% of orders belong to region `HN`, grouping by `region` can overload the task holding that key's state compared to others. Adding partitions does not spread **a single key** across multiple tasks during a key-based aggregation. Consider **pre-aggregation, temporary key salting followed by re-aggregation**, or suitable load-splitting strategies while verifying associativity of the combine function.

## 11. Designing Joins and Handling Late Data

A pipeline may join order events with pricing tables, customer profiles, or region lists:

- **Stream–table join:** left-side events are enriched with the current right-side table value by key. Results depend on table state at processing time and engine-specific semantics.
- **Stream–stream join:** two event streams may arrive at different times; typically requires a **join time window**, state stores, and late-event rules.
- **Table–table join:** outputs update whenever either table changes; unlike processing append-only events.

Before writing join code, specify **join keys**, missing-partner rules, state retention duration, update ordering, late data, and cancellation/correction requirements. You cannot apply the exact same `join` call across fundamentally different data interpretations.

## 12. Verifying an Event Processing Pipeline

To prove a pipeline is correct, verify both **final values** and **progression over time**.

### Minimal Test Set

Starting from empty topics and fresh application state:

| Sequence | Input Record | HN Total After Processing | HCM Total After Processing |
| --- | --- | ---: | ---: |
| 1 | `A001,HN,120000` | 120.000 | None yet |
| 2 | `A002,HCM,80000` | 120.000 | 80.000 |
| 3 | `A003,HN,250000` | 370.000 | 80.000 |

With multiple partitions, **do not assume** updates across different regions emit in a global chronological order. Verify per-key state and final totals after the entire test dataset is processed.

Critical test cases:

- **Normalization:** do `hn`, ` HN `, and `HN` merge properly?
- **Schema:** missing fields, invalid money strings, `null`, malformed records, and schema evolution.
- **Duplicates:** re-sending the same `eventId`, restarting between processing and commit; does deduplication hold?
- **Late events:** how is an event with an event time in a closed window handled after the grace period?
- **Worker/broker failures:** on restart or rebalance, how is state restored, and are outputs duplicated?
- **Traffic bursts:** do consumer lag, queues, state, and throughput stabilize after a burst?
- **Batch reconciliation:** recompute totals from a fixed input event set and compare against streaming results; distinguish insert/update/delete events and filtered records.

In repeatable test environments, control **topics, `application.id`, offsets, and state directories**. Only wipe/reset state intentionally in test environments; never delete offsets or state in production to "try re-running" without a recovery plan.

## 13. When to Choose Which Tool?

| Situation | Reasonable Direction |
| --- | --- |
| Store and distribute events to multiple independent reader groups | Kafka topics + producers/consumers |
| CDC or syncing data to data warehouses/search | Kafka Connect with appropriate source/sink connectors |
| Java service needing filtering, normalization, aggregation, joins, and windows from Kafka | Kafka Streams |
| Complex stateful streaming with event time, watermarks, multiple joins, and large topologies | Consider Apache Flink |
| Existing Spark ecosystem needing DataFrame/SQL streaming analytics | Spark Structured Streaming |
| Small bounded batch where data fits in one JVM's RAM | Java Collections and Stream API can be simpler |
| Continuous data stream needing state/window/retry tracking | A streaming engine or infrastructure explicitly designed for those needs |

Before choosing a technology, answer:

1. **Is the data immutable events or state updates?** Are there inserts/updates/deletes, tombstones, or snapshots?
2. **What are the rate and data size?** Partition count, distinct keys, hot keys, and source/sink limits?
3. **What are the time requirements?** Latency budget, event time, late-event handling, windows, and state retention?
4. **What failure guarantees are needed?** At-least-once or Kafka transactions; are there external side effects?
5. **How will it be verified?** Lag metrics, success/error counts, aggregate reconciliation, restart recovery?
6. **Who operates it?** Cluster deployment capacity, schema management, monitoring, version upgrades, and incident response?

**Remember:** Kafka provides **event streams retained and replayable within retention limits**; Kafka Connect handles **data movement**; Kafka Streams, Flink, and Spark Structured Streaming execute **stateful transformations and computations**. A reliable DATA_PROCESSING pipeline pairs the right tool with key design, time semantics, load limits, error handling, and result reconciliation.
