# Windowed Aggregation Streams Application with Late Data

In an e-commerce system, an analytics team may need to know how many transactions each customer made and how much revenue they generated in every five-minute interval. Purchase events often do not arrive at Kafka in exact business chronological order: a transaction occurring at 10:03 may be sent after a transaction at 10:06 due to network delays, retries, or parallel outbox publishers.

If the application relies solely on record arrival time, late transactions get counted into the wrong window. Kafka Streams supports event-time processing, grouping records into windows and accepting late data within a configured grace period. Once the grace period expires, the window is considered closed according to stream-time and overly late records no longer update that window's result.

This hands-on lab builds a Java/Spring Kafka Streams topology to compute transaction counts and total revenue per customer over five-minute tumbling windows. You will produce data whose timestamps differ from arrival order, observe late events arriving within the grace period, and then send an event after the window has closed.

After this lesson, you will be able to:

- Distinguish event time, processing time, record timestamp, and stream-time.
- Configure a `TimestampExtractor` so Kafka Streams uses the business timestamp inside the payload.
- Build windowed aggregations using `TimeWindows.ofSizeAndGrace`.
- Explain grace periods, window retention, and behavior for overly late events.
- Build a Spring Kafka Streams topology with a state store and output topic.
- Test on-time data, out-of-order data, data arriving within grace, and data arriving after grace.

## 1. Scenario and Lab Architecture

The application consumes `PurchaseEvent` records from the `purchases` topic. Each event carries an event ID, customer ID, business timestamp, and amount in cents (the smallest currency unit). The topology groups by `customerId`, aggregates events into five-minute windows, and computes:

- `purchaseCount`: number of transactions in the window.
- `revenueCents`: total transaction amount in the window.

Results are written to the `purchase-window-results` topic. The result key contains the customer ID along with the window start and end timestamps, ensuring updates to the same window share the same key.

```mermaid
flowchart LR
    A[Producer / Outbox] --> B[(purchases)]
    B --> C[TimestampExtractor]
    C --> D[Group by customerId]
    D --> E[5-minute window + 2-minute grace]
    E --> F[State store: count and revenue]
    F --> G[(purchase-window-results)]
    G --> H[Dashboard / Query consumer]
```

In this lab, topics use a small number of partitions and replication factor 1 to run on a single broker. Production environments need replication factor, `min.insync.replicas`, ACLs, quotas, and state store configurations suited to the actual cluster.

## 2. Distinguishing Types of Time

Accurate window design starts with identifying which timestamp represents the event.

| Concept | Meaning | Example |
|---|---|---|
| Event time | When the business event actually occurred, recorded by the source in the event. | Customer paid at 10:03. |
| Processing time | When the application processes the record. | Consumer processes at 10:06. |
| Kafka record timestamp | Timestamp attached to the record in Kafka, typically supplied by the producer (`CreateTime`) or broker (`LogAppendTime`). | Broker receives record at 10:06. |
| Stream-time | Time progression driven by records processed by a Kafka Streams task; essentially the highest timestamp observed by that task. | Task has processed a record with event time 10:06. |

If windows were computed by processing time, an event occurring at 10:03 but arriving at 10:06 would be counted in the 10:05–10:10 interval. With event time, it still belongs to the 10:00–10:05 window, provided that window's grace period has not expired.

Kafka Streams uses a timestamp extractor to retrieve a record's timestamp. In this lab, the timestamp lives in the `occurredAtEpochMs` field of the payload. This makes results independent of network latency or when the broker appended the record.

**Stream-time is not wall-clock time.** A task advances stream-time when it processes a record with a higher timestamp than previous records. A window can be considered closed once stream-time passes the window end plus the grace period. Because stream-time is data-driven, a low-traffic task may not close a window even after many wall-clock minutes have passed. Conversely, a record with an anomalously far-future timestamp can jump stream-time ahead and cause subsequent older records to be treated as too late.

## 3. Prepare the Project and Event Contract

Create a Spring Boot application with Spring for Apache Kafka and Kafka Streams dependencies. Enable Kafka Streams with `@EnableKafkaStreams`. Choose Spring Kafka/Kafka Streams versions compatible with your project's Spring Boot version; do not directly mix incompatible Kafka client versions.

Input data model:

```java
public record PurchaseEvent(
    String eventId,
    String customerId,
    long occurredAtEpochMs,
    long amountCents
) {}
```

`eventId` aids tracing and can be used for deduplication in a separate step. `occurredAtEpochMs` is Unix epoch milliseconds in UTC. `amountCents` is an integer to avoid floating-point rounding errors when summing money; for currencies without two decimal places, define the corresponding smallest unit in the contract.

Window result type:

```java
public record WindowTotals(long purchaseCount, long revenueCents) {
    public static WindowTotals empty() {
        return new WindowTotals(0L, 0L);
    }

    public WindowTotals add(PurchaseEvent event) {
        return new WindowTotals(
            Math.addExact(purchaseCount, 1L),
            Math.addExact(revenueCents, event.amountCents())
        );
    }
}
```

`Math.addExact` causes the application to fail loudly if the count or revenue sum overflows `long`, rather than silently wrapping around. For systems with huge cumulative totals, choose numeric types and business bounds accordingly.

## 4. Configure the Timestamp Extractor

Create an extractor that reads the timestamp from `PurchaseEvent`:

```java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.streams.processor.TimestampExtractor;

public class PurchaseTimestampExtractor implements TimestampExtractor {
    @Override
    public long extract(ConsumerRecord<Object, Object> record,
                        long partitionTime) {
        Object value = record.value();
        if (!(value instanceof PurchaseEvent event)) {
            return -1L;
        }

        long timestamp = event.occurredAtEpochMs();
        return timestamp > 0L ? timestamp : -1L;
    }
}
```

A negative timestamp instructs Kafka Streams to skip the record because it lacks a valid timestamp. In real applications, emit structured logs or metrics for skipped records; never silently replace an invalid timestamp with `System.currentTimeMillis()`, as that mixes event time with processing time and corrupts analytics results.

Configure Spring Kafka Streams:

```java
import java.nio.file.Paths;
import java.util.HashMap;
import java.util.Map;

import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.StreamsConfig;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.annotation.EnableKafkaStreams;
import org.springframework.kafka.config.KafkaStreamsConfiguration;
import org.springframework.kafka.config.KafkaStreamsDefaultConfiguration;

@Configuration
@EnableKafkaStreams
public class PurchaseStreamsConfig {
    @Bean(name = KafkaStreamsDefaultConfiguration.DEFAULT_STREAMS_CONFIG_BEAN_NAME)
    KafkaStreamsConfiguration kafkaStreamsConfiguration() {
        Map<String, Object> props = new HashMap<>();
        props.put(StreamsConfig.APPLICATION_ID_CONFIG,
                  "purchase-window-aggregation-v1");
        props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
                  "localhost:9092");
        props.put(StreamsConfig.DEFAULT_KEY_SERDE_CLASS_CONFIG,
                  Serdes.String().getClass());
        props.put(StreamsConfig.DEFAULT_VALUE_SERDE_CLASS_CONFIG,
                  Serdes.String().getClass());
        props.put(StreamsConfig.DEFAULT_TIMESTAMP_EXTRACTOR_CLASS_CONFIG,
                  PurchaseTimestampExtractor.class);
        props.put(StreamsConfig.STATE_DIR_CONFIG,
                  Paths.get(System.getProperty("java.io.tmpdir"),
                      "kafka-streams", "purchase-window-aggregation-v1")
                      .toString());
        return new KafkaStreamsConfiguration(props);
    }
}
```

`application.id` identifies the Kafka Streams application, its consumer group, and internal topic names. Each independent topology needs its own ID; instances running the same topology must share the same ID to divide tasks. `state.dir` is the instance's local state directory, so in production place it on a volume with adequate capacity and permissions. Kafka Streams can restore state stores from changelog topics after an instance restarts.

In the topology below, serdes are declared explicitly for each source, grouping, and state store. Spring Kafka's `JsonSerde` must be configured compatibly with the JSON producer; if the producer uses a different format or different type headers, configure the deserializer accordingly.

## 5. Build the Windowed Aggregation Topology

The topology groups events by customer, creates five-minute tumbling windows, and accepts late events for an additional two minutes:

```java
import java.time.Duration;

import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.common.utils.Bytes;
import org.apache.kafka.streams.KeyValue;
import org.apache.kafka.streams.kstream.Consumed;
import org.apache.kafka.streams.kstream.Grouped;
import org.apache.kafka.streams.kstream.KStream;
import org.apache.kafka.streams.kstream.KTable;
import org.apache.kafka.streams.kstream.Materialized;
import org.apache.kafka.streams.kstream.Produced;
import org.apache.kafka.streams.kstream.TimeWindows;
import org.apache.kafka.streams.kstream.Windowed;
import org.apache.kafka.streams.state.WindowStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.support.serializer.JsonSerde;
import org.apache.kafka.streams.StreamsBuilder;

@Configuration
public class PurchaseWindowTopology {
    @Bean
    KTable<Windowed<String>, WindowTotals> purchaseWindowTotals(
            StreamsBuilder builder) {
        JsonSerde<PurchaseEvent> eventSerde =
            new JsonSerde<>(PurchaseEvent.class);
        JsonSerde<WindowTotals> totalsSerde =
            new JsonSerde<>(WindowTotals.class);

        KStream<String, PurchaseEvent> purchases = builder.stream(
            "purchases",
            Consumed.with(Serdes.String(), eventSerde)
        );

        KTable<Windowed<String>, WindowTotals> totals = purchases
            .filter((key, event) -> event != null
                && event.customerId() != null
                && !event.customerId().isBlank()
                && event.amountCents() >= 0L)
            .selectKey((key, event) -> event.customerId())
            .groupByKey(Grouped.with(Serdes.String(), eventSerde))
            .windowedBy(TimeWindows.ofSizeAndGrace(
                Duration.ofMinutes(5),
                Duration.ofMinutes(2)
            ))
            .aggregate(
                WindowTotals::empty,
                (customerId, event, current) -> current.add(event),
                Materialized.<String, WindowTotals,
                    WindowStore<Bytes, byte[]>>as("purchase-window-store")
                    .withKeySerde(Serdes.String())
                    .withValueSerde(totalsSerde)
                    .withRetention(Duration.ofMinutes(15))
            );

        totals.toStream()
            .map((windowedCustomer, value) -> KeyValue.pair(
                windowedCustomer.key() + "|"
                    + windowedCustomer.window().start() + "|"
                    + windowedCustomer.window().end(),
                value
            ))
            .to("purchase-window-results",
                Produced.with(Serdes.String(), totalsSerde));

        return totals;
    }
}
```

Key details:

- `selectKey` sets `customerId` as the key so transactions for the same customer are grouped together.
- `TimeWindows.ofSizeAndGrace(size, grace)` creates fixed-size time windows. Five-minute windows start at epoch-aligned boundaries, such as 10:00–10:05 and 10:05–10:10 UTC.
- `aggregate` initializes with `WindowTotals.empty()` and adds transaction count and amount for each accepted event.
- `Materialized` names the state store and declares serdes. The 15-minute retention exceeds the window size plus grace (5 + 2 minutes); the store must retain data at least long enough to cover window and grace requirements.
- `toStream()` emits KTable updates. The key is mapped to a string `customerId|windowStart|windowEnd` so the output topic does not require a windowed-key serde.

The output topic receives an update record each time an aggregate changes. The same window can appear multiple times with the same key and newer values. Downstream consumers wanting only the latest state can upsert by key; if you only want to emit a single final result when the window closes, see the Suppression section below.

## 6. Grace Period and Late Data

With a `[10:00, 10:05)` window and two-minute grace period, Kafka Streams continues accepting events for that window as long as stream-time has not crossed the close cutoff around 10:07. Once stream-time advances past window end plus grace, events whose timestamps fall into the old window are considered too late and no longer update the aggregation.

The grace period is not a sleep duration or a delay holding back all event processing. On-time events are still processed immediately; grace only defines how long out-of-order arrivals are accepted after window end. It is also not a wall-clock watermark. Stream-time advances according to record timestamps observed by the task.

Example sequence:

| Arrival order | Event time | Transaction | Outcome |
|---:|---|---|---|
| 1 | 10:01 | `p-001`, customer `customer-7`, 120,000 | Belongs to window 10:00–10:05. |
| 2 | 10:04 | `p-002`, customer `customer-7`, 80,000 | Belongs to window 10:00–10:05. |
| 3 | 10:06 | `p-003`, customer `customer-7`, 250,000 | Advances stream-time to 10:06; belongs to window 10:05–10:10. |
| 4 | 10:03 | `p-004`, customer `customer-7`, 50,000 | Arrives after 10:06 event, but still within grace of 10:00–10:05 window; accepted. |
| 5 | 10:08 | `p-005`, customer `customer-7`, 40,000 | Advances stream-time past first window's grace; belongs to window 10:05–10:10. |
| 6 | 10:02 | `p-006`, customer `customer-7`, 70,000 | Arrives after 10:00–10:05 window has closed; dropped for that window. |

Expected results after processing all data:

| Customer | UTC Window | Purchase count | Total revenue |
|---|---|---:|---:|
| `customer-7` | 10:00–10:05 | 3 | 250,000 |
| `customer-7` | 10:05–10:10 | 2 | 290,000 |

The 10:03 event is accepted despite arriving after the 10:06 event because it falls within the grace period. The final 10:02 event is not added because stream-time had already crossed the first window's close cutoff. Exact boundary behavior depends on window timestamp comparison conditions; when writing tests, use timestamps comfortably away from exact boundary milliseconds.

**Note on task stream-time:** if records with different keys sit on different partitions, they may be processed by different tasks that advance stream-time independently. In this lab, send the same key `customer-7` so records land on the same partition and test results are reproducible. A future-timestamped record for another key on the same task can also advance stream-time and cause older data to be dropped.

## 7. Prepare Kafka Topics and Run Tests

With a single local broker, create the input and output topics:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic purchases --partitions 3 --replication-factor 1

kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic purchase-window-results \
  --partitions 3 --replication-factor 1
```

On Windows, use the corresponding `.bat` scripts in Kafka's `bin\windows` directory. If the topics already exist, verify partition counts and configs instead of recreating them.

Start the Spring Boot Streams application. Open another terminal to read the results:

```bash
kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic purchase-window-results --from-beginning \
  --property print.key=true --property key.separator=" : "
```

Open a producer using `customerId` as the key. Explicitly sending the key ensures all events for the same customer go to the same partition in this lab:

```bash
kafka-console-producer.sh --bootstrap-server localhost:9092 \
  --topic purchases \
  --property parse.key=true --property key.separator=:
```

Enter the following lines one by one. `occurredAtEpochMs` values are in UTC epoch milliseconds:

```text
customer-7:{"eventId":"p-001","customerId":"customer-7","occurredAtEpochMs":1795168860000,"amountCents":120000}
customer-7:{"eventId":"p-002","customerId":"customer-7","occurredAtEpochMs":1795169040000,"amountCents":80000}
customer-7:{"eventId":"p-003","customerId":"customer-7","occurredAtEpochMs":1795169160000,"amountCents":250000}
customer-7:{"eventId":"p-004","customerId":"customer-7","occurredAtEpochMs":1795168980000,"amountCents":50000}
customer-7:{"eventId":"p-005","customerId":"customer-7","occurredAtEpochMs":1795169280000,"amountCents":40000}
customer-7:{"eventId":"p-006","customerId":"customer-7","occurredAtEpochMs":1795168920000,"amountCents":70000}
```

These timestamps correspond to 10:01, 10:04, 10:06, 10:03, 10:08, and 10:02 UTC on the same example day. Watch the results topic and compare against the expected results table above. Because the current topology emits an update after every accepted event, the console consumer may show multiple versions for the same key; take the latest value per key when verifying the final state.

## 8. Emitting Only the Final Result When a Window Closes

In real-time dashboards, intermediate updates are often helpful. For reports requiring only a single final result, you can use `suppress` to buffer KTable changes until the window closes:

```java
KTable<Windowed<String>, WindowTotals> finalTotals = totals.suppress(
    Suppressed.untilWindowCloses(
        Suppressed.BufferConfig.maxBytes(50_000_000L).shutDownWhenFull()
    )
);

finalTotals.toStream()
    .map((windowedCustomer, value) -> KeyValue.pair(
        windowedCustomer.key() + "|"
            + windowedCustomer.window().start() + "|"
            + windowedCustomer.window().end(),
        value
    ))
    .to("purchase-window-final-results",
        Produced.with(Serdes.String(), totalsSerde));
```

`untilWindowCloses` emits results once the grace period ends according to stream-time. The example caps the buffer at 50 MB and chooses `shutDownWhenFull()` to avoid emitting mutable intermediate results prematurely; if the buffer fills up, the Streams application shuts down rather than growing memory indefinitely. Size capacity based on key cardinality, state size, and real traffic, and monitor buffer usage. `unbounded()` is suitable only for small tests because it can exhaust heap memory. `emitEarlyWhenFull()` avoids shutting down the application, but may emit results before window close, so downstream consumers must tolerate early updates.

Suppression increases latency for final results. If stream-time does not advance, a window may remain unclosed and emit no final result even though wall-clock time has passed window end. This is a trade-off to weigh when designing SLAs for dashboards and reports.

## 9. Window Retention and State Stores

Grace period and retention are related but distinct:

- **Grace period** defines how late a record can arrive and still be accepted into a window.
- **Retention** defines how long the state store keeps window data to support updates, queries, and recovery.

With a five-minute window and two-minute grace, retention must be at least seven minutes. This lab sets 15 minutes for headroom. If you need longer history for Interactive Queries or operational retention, configure a longer retention accordingly. Longer retention increases local state disk usage and changelog size.

Kafka Streams stores state locally and typically maintains changelog topics to restore state. Internal topics are named using `application.id`; never delete or manually edit them while the application is running without a recovery plan. In multi-broker clusters, configure internal topic replication factors matching desired availability. When making topology changes incompatible with existing state, manage `application.id`, store names, and controlled reset/rebuild procedures carefully.

Never run `kafka-streams-application-reset` casually in production as a cleanup tool. Resetting can delete internal state or rewind offsets, causing data replay and state rebuilding; map out input topics, output topics, internal topics, and downstream consequences beforehand.

## 10. Handling Duplicate and Invalid Data

Windowed aggregation sums every valid record the topology receives. If a producer re-emits the same transaction with the same `eventId`, count and revenue will be added twice. The grace period handles late arrivals; it does not automatically deduplicate.

Common handling approaches:

- Ensure the producer/outbox emits a stable event ID and design publishers idempotently.
- Add an `eventId` deduplication step prior to grouping/windowing, using a state store whose key retention matches replay and late-arrival horizons.
- For financial requirements, reconcile aggregates against the authoritative transaction source and maintain adjustment workflows when duplicates or missing events are detected.

If using a state store for deduplication, define a TTL. A TTL that is too short may let an older replay get double-counted; a TTL that is too long grows the state store. Test both duplicates arriving within the grace period and duplicates replayed after application recovery. Kafka Streams `exactly_once_v2` protects consistency across input offsets, state store changelogs, and output topics within Kafka transactions, but does not automatically eliminate two distinct records carrying the same business meaning or duplicate emissions with the same `eventId`.

Payloads missing customer IDs, carrying invalid timestamps, having negative amounts, or breaking schemas should follow an explicit policy: reject, route to a DLT, or write to a quarantine topic. Never let one bad record crash the entire topology silently without alerting, nor silently discard business-critical transactions.

## 11. Testing with TopologyTestDriver

`TopologyTestDriver` lets you test a topology without a running broker. Verify the following cases:

1. Three events with increasing timestamps in the same window yield count 3 and the right total amount.
2. An event with an earlier timestamp than the most recently processed record, still within grace, is added to the earlier window.
3. A record with a high timestamp advances stream-time past end + grace; a subsequent older event does not alter the closed window's result.
4. Negative timestamps or invalid payloads are filtered/rejected per policy.
5. The same `eventId` sent twice: if the topology includes a dedup state store, it is counted only once.
6. Restart and state restore preserve aggregates persisted in the changelog.

A test harness can construct input and output topics like this (imports and serde setup omitted to focus on test flow):

```java
try (TopologyTestDriver driver = new TopologyTestDriver(topology, props)) {
    TestInputTopic<String, PurchaseEvent> input =
        driver.createInputTopic(
            "purchases",
            Serdes.String().serializer(),
            eventSerde.serializer()
        );

    TestOutputTopic<String, WindowTotals> output =
        driver.createOutputTopic(
            "purchase-window-results",
            Serdes.String().deserializer(),
            totalsSerde.deserializer()
        );

    input.pipeInput("customer-7", eventAt("p-001", "customer-7",
        1795168860000L, 120000L));
    input.pipeInput("customer-7", eventAt("p-002", "customer-7",
        1795169040000L, 80000L));
    input.pipeInput("customer-7", eventAt("p-003", "customer-7",
        1795169160000L, 250000L));
    input.pipeInput("customer-7", eventAt("p-004", "customer-7",
        1795168980000L, 50000L));

    // Read output and verify the first window has count 3, revenue 250000.
}
```

In actual tests, build the `Topology` with the configured timestamp extractor, create output topics matching the topology under test, and read all emitted updates to assert the final value per key. When testing suppression, read results only after advancing stream-time past end + grace; do not simply sleep for wall-clock time expecting windows to close automatically.

## 12. Observability and Troubleshooting

Monitor these metrics and signals:

- Input records and output updates per second.
- Consumer lag on source topics and recovery time after load spikes.
- Dropped records due to invalid timestamps or arriving after grace.
- Latency between event time and processing time, at p95/p99 percentiles.
- State store size, changelog throughput, disk usage, and restore duration.
- Open window count, unique key count, suppression buffer size, and shutdown events if the buffer fills.
- Serde error rates, quarantined/DLT records, and output write errors.

Common symptoms:

| Symptom | Causes to check | Resolution |
|---|---|---|
| 10:03 event lands in 10:05–10:10 window | Using processing/record time instead of event time, or extractor not configured. | Check timestamp extractor and payload timestamp. |
| Late event does not update aggregate | Stream-time already passed end + grace, or anomalous timestamp. | Inspect event time, stream-time, and grace. |
| Window emits no final result | Stream-time has not crossed end + grace, or suppression is holding output. | Inspect input timestamps and suppression buffer. |
| Unusually high revenue totals | Duplicate events, producer retries generating new event IDs, or inconsistent currency units. | Cross-check event IDs and currency contracts; add deduplication/reconciliation. |
| Slow state recovery on restart | Large changelog, slow disk, or internal topic issues. | Inspect broker, changelog lag, disk, and restore settings. |
| Task drops many records | Future timestamps or old data exceeding grace. | Investigate timestamp sources and late-arrival policy. |

Never increase the grace period solely to mask timestamp bugs. A larger grace period retains window state longer, increases memory usage, and delays final results. Measure the real-world latency distribution of your data sources and choose grace according to your SLA.

## 13. Extended Exercises

After completing the baseline topology, try the following exercises:

1. **Change grace:** run with grace of 0, 2, and 10 minutes; send the same event sequence and compare accepted transaction counts.
2. **Hopping window:** switch to a five-minute window advancing every minute using the appropriate advance configuration; explain why one event can belong to multiple windows.
3. **Session window:** group customer activity by inactivity gaps; test how a late event can merge two existing sessions into one.
4. **Suppression:** enable `untilWindowCloses` and compare output record counts against continuous update emission.
5. **Deduplication:** replay an `eventId`; add a state store so it is counted only once.
6. **Bad timestamps:** send a far-future timestamp and a very old timestamp; observe the impact on stream-time and late records.
7. **Recovery:** stop the application, continue producing data, and restart it; verify state stores restore from changelogs.

With hopping windows, total window count and state volume can grow rapidly when the advance interval is small. With session windows, a late event can shift boundaries or merge sessions; test grace and retention specifically for that window type.

## 14. Completion Criteria

The lab is complete when you can demonstrate:

- The topology reads `purchases` with appropriate serdes and extracts event time from the payload.
- Transactions are grouped accurately by `customerId` and five-minute windows.
- Late events arriving within grace correctly update the earlier window.
- Events arriving after grace do not alter closed window results.
- Counts and total revenue match the input data, accounting for duplicates and dropped records.
- State stores have adequate retention and restore when the Streams application restarts.
- The learner can explain the differences between grace, retention, stream-time, and suppression.
- Logs/metrics are sufficient to investigate invalid record timestamps, late records, and state restoration.

In windowed aggregation, output quality depends on event time, late-arrival policies, and state recovery. Kafka Streams provides windowing, grace, and state store primitives; applications must still ensure reliable timestamps, control duplicates, and monitor latency so results remain meaningful to the business.
