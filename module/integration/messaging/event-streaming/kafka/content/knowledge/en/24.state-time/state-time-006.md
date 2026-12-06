# Tumbling Windows, Hopping Windows, Sliding Windows, and Session Windows

Kafka Streams processes events continuously, yet many business problems require aggregating data over a time range: orders per 5-minute interval, revenue over 10-minute intervals updated every minute, action counts over the last 30 minutes, or a user activity session that ends after a period of inactivity.

Windowing splits an event stream into time windows so Kafka Streams can group, count, sum, join, or store state by key and time interval. The four common window types are tumbling, hopping, sliding, and session. They differ in how boundaries are defined, whether they overlap, and how they handle late-arriving events.

## 1. What Problem Does Windowing Solve?

Suppose topic `orders.events` contains order creation events. Calling `count()` directly on a `KGroupedStream` produces the total event count per key across the entire lifetime of the state store. To get order counts per 5-minute interval, events must be grouped by key and time window.

Example output:

| Window | Order Count |
|---|---:|
| 10:00–10:05 | 42 |
| 10:05–10:10 | 57 |
| 10:10–10:15 | 39 |

A window is not just a time filter. It is part of the state key: an aggregate result is identified by both the business key and the window boundaries. A single key can have multiple results corresponding to multiple windows.

Common use cases:

- Counting orders, payments, or requests per minute/hour.
- Computing revenue, quantities, or averages over a time interval.
- Detecting traffic bursts and anomalous behavior.
- Grouping nearby actions into a user/device session.
- Joining two event streams with close timestamps.
- Producing continuously updated reports or emitting results only when windows close.

## 2. Event Time, Processing Time, and Stream Time

Before selecting a window, distinguish three time concepts.

| Concept | Meaning | Example |
|---|---|---|
| Event time | When the business event actually occurred, usually inside the payload | User placed an order at 10:03 |
| Processing time | When the application processes the record | Kafka Streams processed record at 10:07 |
| Stream time | Time progression based on record timestamps observed by a task | Task has processed an event with max timestamp 10:07 |

Kafka Streams windowing normally relies on the record's timestamp—meaning event time if the producer/extractor supplies the true business timestamp. It does not automatically use the server's clock at processing time.

Example model used in the sections below:

~~~java
public record OrderEvent(
    String eventId,
    String orderId,
    String customerId,
    long amount,
    Instant occurredAt
) {}
~~~

An event occurring at 10:03 that reaches Kafka at 10:07 still has an event-time timestamp of 10:03. It can still be counted into window 10:00–10:05 if the window has not closed according to stream time and the grace period.

### Where Do Kafka Record Timestamps Come From?

Every Kafka record has a timestamp. Depending on topic/broker configuration, the timestamp can be:

- `CreateTime`: timestamp attached to the record by the producer; commonly used as event time.
- `LogAppendTime`: timestamp attached by the broker upon appending the record; closer to when the broker received the record.

Kafka Streams uses `TimestampExtractor` to obtain the timestamp for each record. By default, the extractor uses the Kafka record timestamp. To use the `occurredAt` field in the payload, configure a custom `TimestampExtractor`.

~~~java
public class OrderEventTimestampExtractor implements TimestampExtractor {

    @Override
    public long extract(
            ConsumerRecord<Object, Object> record,
            long partitionTime) {

        OrderEvent event = (OrderEvent) record.value();
        if (event == null || event.occurredAt() == null) {
            return -1L;
        }

        return event.occurredAt().toEpochMilli();
    }
}
~~~

This example assumes `OrderEvent` has an `Instant` field named `occurredAt`. Negative or invalid timestamps must be handled per Kafka Streams' invalid timestamp policy; never silently replace them with current time as that breaks event-time semantics.

Configuring the extractor:

~~~properties
default.timestamp.extractor=com.example.streams.OrderEventTimestampExtractor
~~~

If using `WallclockTimestampExtractor`, timestamps are based on processing time rather than business time. This may suit certain processing-time workloads, but late-arriving events are bucketed by processing time and window results may differ from reports based on actual occurrence time.

### Stream Time Is Not Wall Clock

Stream time advances as a task processes records with newer timestamps. A task will not advance stream time if no new records arrive, even though the system clock continues running. Conversely, a single record with an abnormally far-future timestamp can jump stream time ahead and close older windows prematurely.

Therefore:

- Timestamp extractors must be consistent across producers.
- Avoid future timestamps or wrong timezones.
- Standardize event times, typically in UTC.
- Monitor timestamp skew and out-of-order events.
- Do not use grace periods to mask producer timestamp bugs.

## 3. Overview of the Four Window Types

~~~mermaid
flowchart TD
    A[Event stream] --> B{Choose window}
    B --> C[Tumbling]
    B --> D[Hopping]
    B --> E[Sliding]
    B --> F[Session]
    C --> G[Fixed intervals, non-overlapping]
    D --> H[Fixed intervals, can overlap]
    E --> I[Sliding windows based on record timestamps]
    F --> J[Group activity by inactivity gap]
~~~

| Type | How Boundaries Are Defined | Overlaps? | Suitable Example |
|---|---|---|---|
| Tumbling | Fixed size, advance equals size | No | Revenue every 5 minutes |
| Hopping | Fixed size, advance smaller than or equal to size | Possible | Total requests over 10 minutes, updated every minute |
| Sliding | Based on timestamp difference between records | Yes | Detect two actions within 5 minutes of each other |
| Session | Ends when the same key has no events within an inactivity gap | Not on a fixed grid; sessions can merge | User/device activity sessions |

Tumbling and hopping are time windows with fixed boundaries on the timeline. Sliding windows create overlapping windows driven by event timestamps. Session windows have dynamic boundaries depending on each key's activity.

## 4. Tumbling Windows: Fixed Non-Overlapping Intervals

Tumbling windows divide the timeline into equal-sized intervals that do not overlap. Example 5-minute window:

Each time window can be viewed as a half-open interval (closed at start, open at end): a timestamp equal to start belongs to the window; a timestamp equal to end belongs to the next window.

~~~text
10:00 ├──────── 10:05
10:05 ├──────── 10:10
10:10 ├──────── 10:15
10:15 ├──────── 10:20
~~~

An event belongs to exactly one tumbling window based on its timestamp. With a 5-minute window:

- An event at 10:02 belongs to window 10:00–10:05.
- An event at 10:04:59 belongs to window 10:00–10:05.
- An event at 10:05:00 belongs to the next window 10:05–10:10.

Time windows are aligned to the Unix epoch timeline and configured size/advance—they do not restart based on when the application was deployed.

### When to Use Tumbling?

- Total orders every 5 minutes.
- Total revenue per hour.
- Error counts per minute.
- Reports grouped into non-overlapping time buckets.

### Kafka Streams Example

~~~java
KGroupedStream<String, OrderEvent> ordersByCustomer =
    orders.groupBy(
        (orderId, event) -> event.customerId(),
        Grouped.with(Serdes.String(), orderEventSerde)
    );

KTable<Windowed<String>, Long> orderCountByFiveMinutes =
    ordersByCustomer
        .windowedBy(
            TimeWindows.ofSizeAndGrace(
                Duration.ofMinutes(5),
                Duration.ofMinutes(1)
            )
        )
        .count(
            Materialized.as("orders-count-tumbling-5m")
        );
~~~

This example groups by `customerId` and counts events per 5-minute window. A 1-minute grace period permits late-arriving events while the window has not closed. The resulting `KTable` updates whenever the aggregate changes.

If the input key is already `customerId`, you can use `groupByKey()` instead of `groupBy()`. If `groupBy()` changes the key, Kafka Streams may require a repartition topic to route records with the same key to the same task.

## 5. Hopping Windows: Fixed Intervals with an Advance Step

Hopping windows also have a fixed size, but shift forward by an advance step. When the advance is smaller than the window size, windows overlap.

Example window size 10 minutes, advance 5 minutes:

~~~text
10:00 ├────────────────── 10:10
             10:05 ├────────────────── 10:15
                          10:10 ├────────────────── 10:20
                                       10:15 ├────────────────── 10:25
~~~

An event at 10:07 can belong to both window 10:00–10:10 and window 10:05–10:15. With a 10-minute size and 5-minute advance, an event typically falls into two windows. In general, the number of windows an event participates in depends on the ratio of window size to advance.

If advance equals window size, hopping does not overlap and behaves identically to tumbling. If advance exceeds window size, gaps exist that belong to no window; evaluate carefully because some events may not be aggregated at all.

### When to Use Hopping?

- Total requests over the last 10 minutes, updated every minute.
- Revenue over 30 minutes, updated every 5 minutes.
- Monitoring system load with overlapping buckets so dashboards refresh frequently.
- Detecting short-term trends without waiting for a large bucket to finish.

### Kafka Streams Example

~~~java
KTable<Windowed<String>, Long> ordersPerTenMinutesEveryFive =
    ordersByCustomer
        .windowedBy(
            TimeWindows.ofSizeAndGrace(
                Duration.ofMinutes(10),
                Duration.ofMinutes(2)
            ).advanceBy(Duration.ofMinutes(5))
        )
        .count(
            Materialized.as("orders-count-hop-10m-5m")
        );
~~~

The `advanceBy()` API defines the hopping window's advance interval. Modern APIs use `TimeWindows.ofSizeAndGrace()`; check your project's Kafka Streams version as older window APIs may be deprecated.

### Hopping Can Multiply Output Volume

Because a single record belongs to multiple windows, aggregates may update across multiple window keys. When writing output to a topic, the number of update records can exceed the input record count. Account for state store, changelog, and downstream throughput costs.

Do not sum hopping window results as though they were independent non-overlapping buckets; the same event can appear across multiple buckets.

## 6. Sliding Windows: Windows Sliding by Record Timestamps

Sliding windows are defined by the timestamp difference between records rather than a fixed bucket grid like tumbling/hopping. When a new record arrives, Kafka Streams creates or updates windows containing that record and nearby records within the configured time difference.

Example 5-minute time difference:

~~~text
Event A: 10:00
Event B: 10:03
Event C: 10:09

A and B can fall in the same sliding window because the difference is 3 minutes.
C is 6 minutes after B, so it does not belong in the same 5-minute window with B.
~~~

A record can belong to multiple sliding windows when neighboring records exist. Windows do not start at fixed marks like 10:00, 10:05, 10:10 as in hopping; boundaries emerge from record timestamps.

### When to Use Sliding?

- Detecting two logins/actions occurring close together.
- Counting activity for a key within a timestamp difference.
- Analyzing events happening near each other without fixed buckets.
- Windowed joins pairing records with close timestamps.

### Kafka Streams Example

~~~java
KTable<Windowed<String>, Long> slidingOrderCounts =
    ordersByCustomer
        .windowedBy(
            SlidingWindows.ofTimeDifferenceAndGrace(
                Duration.ofMinutes(5),
                Duration.ofMinutes(1)
            )
        )
        .count(
            Materialized.as("orders-count-sliding-5m")
        );
~~~

`ofTimeDifferenceAndGrace()` accepts a time difference and grace period. Time difference is the maximum span for records to be grouped into the same sliding window; it is not an advance interval like hopping.

### Sliding vs. Hopping

| Criterion | Hopping | Sliding |
|---|---|---|
| Boundaries | Fixed marks by size/advance | Generated from record timestamps |
| Step | Configured advance interval | No fixed advance interval |
| Event in multiple windows | Based on position in fixed buckets | Based on timestamp relationship with other records |
| Output | Potentially overlapping buckets | Dynamic potentially overlapping windows |
| Use case | Bucketed dashboards updating regularly | Analyzing temporally close events |

Do not replace hopping with sliding merely because both overlap. Choose based on the business definition of the window.

## 7. Session Windows: Grouping Activity by Inactivity Gaps

Session windows do not slice the timeline into fixed-length buckets. They group records with the same key into a session as long as gaps between activities do not exceed an inactivity gap.

Example 30-minute inactivity gap:

~~~text
User A:
09:00 09:10 09:25                  10:20 10:35
|------ Session 1 ------|          |-- Session 2 --|
                         gap > 30m
~~~

Events at 09:00, 09:10, and 09:25 belong to the same session because gaps between activities do not exceed 30 minutes. When the next event arrives at 10:20, a new session starts because the inactivity gap since 09:25 exceeded 30 minutes.

### Sessions Can Be Extended or Merged

Suppose the same user has two temporary sessions:

- Session A has its last event at 10:00.
- Session B has its first event at 10:50.
- Inactivity gap is 30 minutes.

A new event at 10:25 can bridge both sessions because it is 25 minutes after A's end and 25 minutes before B's start. Kafka Streams can merge the sessions into one longer window.

This is a critical distinction: session boundaries can change as new records arrive. Custom aggregations require a merger function to combine state from two sessions when bridged.

### When to Use Session?

- User web/app browsing sessions.
- IoT device activity sessions.
- Grouping account actions until there is no activity for N minutes.
- Detecting per-key event bursts with flexible idle periods.

### Kafka Streams Example

~~~java
KTable<Windowed<String>, Long> userSessions =
    userEvents
        .groupByKey(Grouped.with(Serdes.String(), userEventSerde))
        .windowedBy(
            SessionWindows.ofInactivityGapAndGrace(
                Duration.ofMinutes(30),
                Duration.ofMinutes(5)
            )
        )
        .count(
            Materialized.as("user-session-counts")
        );
~~~

A 30-minute inactivity gap defines the idle period closing a session; a 5-minute grace period permits late events per stream-time policy. A late record can extend or merge sessions if the window remains within the acceptance period.

### Session Aggregations Need a Merger

With `count()`, Kafka Streams automatically sums counts when sessions merge. For custom `aggregate()`, you must define:

- Initializer: creates initial state.
- Aggregator: updates state with a new record.
- Merger: merges state of two sessions when a record bridges them.

~~~java
KTable<Windowed<String>, SessionSummary> summaries =
    userEvents
        .groupByKey(Grouped.with(Serdes.String(), userEventSerde))
        .windowedBy(
            SessionWindows.ofInactivityGapAndGrace(
                Duration.ofMinutes(30),
                Duration.ofMinutes(5)
            )
        )
        .aggregate(
            SessionSummary::empty,
            (key, event, summary) -> summary.add(event),
            (key, left, right) -> left.merge(right),
            Materialized.as("user-session-summary")
        );
~~~

`SessionSummary` is an application-defined data type. `merge()` must properly combine event counts, total amounts, earliest/latest timestamps, and any other fields—never arbitrarily pick only one state.

## 8. Comparing the Four Window Types on One Problem

Suppose we need to analyze each customer's activity:

| Requirement | Window to Consider | Reason |
|---|---|---|
| Count orders per 5-minute interval, no overlapping buckets | Tumbling | Each event belongs to a single fixed interval |
| Calculate orders over the last 15 minutes, updated every minute | Hopping | 15-minute bucket advancing by 1-minute steps |
| Identify actions within 2 minutes of each other | Sliding | Boundaries driven by record timestamp differences |
| Identify shopping sessions ending after 30 minutes of inactivity | Session | Gap depends on each customer's event sequence |

| Characteristic | Tumbling | Hopping | Sliding | Session |
|---|---|---|---|---|
| Length | Fixed | Fixed | Fixed time difference | Dynamic |
| Advance step | Equals window size | Configured advance | No fixed step | Event-driven |
| Overlap | No | Yes if advance < size | Yes | Same-key sessions can merge |
| Key dependency | Keyed aggregation | Keyed aggregation | Keyed aggregation | Crucial; gap computed per key |
| Window closure | By boundaries and grace | By boundaries and grace | By window end and grace | By inactivity gap and grace |
| State cost | Usually lower for same size | Scales with overlapping windows | Can grow with dynamic windows | Depends on session count and key activity |

## 9. Grace Periods and Late-Arriving Events

In distributed systems, events can arrive out of timestamp order. For example, an event occurs at 10:02, yet due to network issues or retries, reaches Kafka Streams after an event at 10:07.

The grace period is the extra time during which late-arriving records can update a window after the event-time window end has passed in stream-time. Once stream time exceeds `windowEnd + grace`, the window is considered closed; overly late records no longer update that window's aggregate.

Example 10:00–10:05 tumbling window, 2-minute grace:

~~~text
Window end:       10:05
Grace period:     10:05 -> 10:07
Window closes:    after stream-time passes end + grace

Event timestamp 10:04, arriving when stream-time is 10:06:
  Can be accepted within grace.

Event timestamp 10:04, arriving when stream-time has passed 10:07:
  Too late; does not update closed window.
~~~

Grace is not a wait duration measured from when the first record arrives. It is tied to window boundaries and stream-time. Nor does it mean Kafka Streams holds windows open by wall clock when no new records arrive.

### Choosing a Grace Period

Grace should reflect actual source lateness:

- Network delays and producer retries.
- Broker queueing time.
- Processing latency and rebalances.
- Out-of-order skew across source partitions.
- Report accuracy requirements.

Too small a grace drops many delayed events. Too large a grace retains state longer, increases storage, and delays final result emission.

Do not set infinite grace to avoid losing events. If events arrive hours or days late, consider a late-event topic, correction stream, or separate backfill job.

## 10. Stream Time and Window Closure

Windows close based on the task's stream time, not simply the machine's real-world time. As a task processes records with newer timestamps, stream time advances; older windows pass `end + grace` and close.

Consequences:

- If input stops completely, stream time may stall and windows will not close even as wall clock passes.
- A record with a far-future timestamp can jump stream time forward and close older windows.
- Partitions within the same task can affect stream-time progression and observation of late records.
- When joining multiple inputs, understand how tasks synchronize partitions/inputs and stream time.

Timestamp extractors must check timezones, clock skew, and anomalous timestamps. For event-time analytics, do not arbitrarily substitute missing timestamps with `System.currentTimeMillis()`.

## 11. Window Retention and State Stores

Kafka Streams persists aggregates by key and window in state stores. State stores can use RocksDB or other implementations, backed by changelog topics to recover state when tasks move instances or applications restart.

Retention determines how long window state is kept. It differs from the grace period:

| Configuration | Role |
|---|---|
| Window size / time difference | Defines the time span of the window |
| Inactivity gap | Defines the idle span closing a session |
| Grace period | Defines accepted lateness before window closure |
| Retention | Defines how long the state store keeps window data |

For time windows, retention must at least cover window size plus grace period. For session windows, retention must cover inactivity gap and grace per store/DSL requirements. Longer retention may be needed if the application must re-query older state or serve interactive queries.

Example materializing a store:

~~~java
Materialized<String, Long, WindowStore<Bytes, byte[]>> store =
    Materialized.<String, Long, WindowStore<Bytes, byte[]>>as(
        "orders-count-store"
    )
    .withKeySerde(Serdes.String())
    .withValueSerde(Serdes.Long())
    .withRetention(Duration.ofDays(1));
~~~

This snippet illustrates configuring a store for windowed aggregation. One-day retention is just an example value; it must exceed the minimum required by window/grace and fit disk capacity. Never set retention smaller than `window + grace`.

### Changelog and Recovery

When the state store changes, Kafka Streams can write to a changelog topic to recreate state. If a task moves to another instance, the new instance restores the store from the changelog and resumes from the corresponding offset.

Do not delete changelog/repartition topics while the application ID is still active. These internal topics are part of state recovery. Changing the application ID creates a new set of internal resources and starts a fresh state lifecycle.

## 12. Aggregations and Continuous Updates

Windowed aggregations typically return `KTable<Windowed<K>, V>`. A `KTable` emits aggregate changes as new records arrive; it does not inherently emit only a single result upon window closure.

Count example:

~~~java
KTable<Windowed<String>, Long> counts =
    ordersByCustomer
        .windowedBy(
            TimeWindows.ofSizeAndGrace(
                Duration.ofMinutes(5),
                Duration.ofMinutes(1)
            )
        )
        .count();

counts.toStream().foreach((windowedKey, count) -> {
    System.out.printf(
        "customer=%s window=%s..%s count=%d%n",
        windowedKey.key(),
        Instant.ofEpochMilli(windowedKey.window().startTime()),
        Instant.ofEpochMilli(windowedKey.window().endTime()),
        count
    );
});
~~~

Each time the aggregate changes, the `KTable` can emit an update for the same windowed key. Downstream consumers must treat this as an update to the window's current state, not a delta event to be added again.

If writing a `KTable` changelog-style stream to a Kafka topic, specify key/window Serdes and upsert semantics. If downstream needs the history of every individual update, design a separate output event with an event ID/version.

## 13. Emitting Only Final Results When a Window Closes

Some use cases want results only after the grace period finishes rather than receiving intermediate updates. Kafka Streams provides `Suppressed.untilWindowCloses()` to buffer updates and emit only the final result once the window closes.

~~~java
KTable<Windowed<String>, Long> finalCounts =
    ordersByCustomer
        .windowedBy(
            TimeWindows.ofSizeAndGrace(
                Duration.ofMinutes(5),
                Duration.ofMinutes(1)
            )
        )
        .count()
        .suppress(
            Suppressed.untilWindowCloses(
                Suppressed.BufferConfig.unbounded()
            )
        );
~~~

`BufferConfig.unbounded()` illustrates final-only semantics, yet an unbounded buffer can consume heavy memory when many keys/windows are open or stream time stalls. Production deployments should configure buffer limits, monitor buffer pressure, and explicitly decide full-buffer behavior. Configuring emit-early when full shifts semantics from final-only to potentially emitting early updates.

Suppression does not replace retention or grace. Windows still need state and waiting time for late records as configured. If stream time does not advance, windows may remain open and final results will not yet be emitted.

## 14. Writing Windowed Results to a Topic

A windowed key consists of a business key and window metadata. Writing it to Kafka requires a Serde that understands `Windowed<K>`.

For time windows:

~~~java
finalCounts.toStream().to(
    "orders.counts.final",
    Produced.with(
        WindowedSerdes.timeWindowedSerdeFrom(String.class),
        Serdes.Long()
    )
);
~~~

For session windows, use the corresponding session window Serde:

~~~java
userSessions.toStream().to(
    "user.sessions.counts",
    Produced.with(
        WindowedSerdes.sessionWindowedSerdeFrom(String.class),
        Serdes.Long()
    )
);
~~~

Consumers must decode the windowed key to extract the original key and window boundaries. An alternative is mapping `Windowed<K>` into a business key and value envelope containing `windowStart`, `windowEnd`, and `aggregate`, though you must then design an explicit output schema and consider compaction keys.

Do not use `Serdes.String()` directly for `Windowed<String>`; the serialized key contains window metadata and requires the proper Serde format.

## 15. Spring Boot Kafka Streams Configuration

Spring Boot configuration example:

~~~yaml
spring:
  kafka:
    bootstrap-servers: kafka-1:9092,kafka-2:9092
    streams:
      application-id: order-window-analytics
      properties:
        processing.guarantee: exactly_once_v2
        default.timestamp.extractor: com.example.streams.OrderEventTimestampExtractor
        state.dir: /var/lib/order-window-analytics
~~~

`application-id` identifies the logical Kafka Streams application and serves for the consumer group and internal resources. All instances of the same application must share the same `application-id`; independent topologies require distinct IDs.

When running multiple instances, `state.dir` must be an appropriate local directory per process with sufficient disk and write permissions. Never share a single RocksDB directory across multiple instances.

### Building a Windowed Topology with Spring Kafka Streams

~~~java
@Configuration
@EnableKafkaStreams
public class OrderWindowConfiguration {

    @Bean
    KStream<String, OrderEvent> orderWindowTopology(
            StreamsBuilder builder,
            Serde<OrderEvent> orderEventSerde) {

        KStream<String, OrderEvent> orders = builder.stream(
            "orders.events",
            Consumed.with(Serdes.String(), orderEventSerde)
        );

        KGroupedStream<String, OrderEvent> byCustomer =
            orders.groupBy(
                (orderId, event) -> event.customerId(),
                Grouped.with(Serdes.String(), orderEventSerde)
            );

        KTable<Windowed<String>, Long> counts =
            byCustomer
                .windowedBy(
                    TimeWindows.ofSizeAndGrace(
                        Duration.ofMinutes(5),
                        Duration.ofMinutes(1)
                    )
                )
                .count(
                    Materialized.as("orders-count-5m")
                );

        counts.toStream().to(
            "orders.counts.5m",
            Produced.with(
                WindowedSerdes.timeWindowedSerdeFrom(String.class),
                Serdes.Long()
            )
        );

        return orders;
    }
}
~~~

This example demonstrates a tumbling count per customer. You must declare a `Serde` bean matching your event schema and use a `kafka-streams` dependency compatible with your Spring Kafka version.

## 16. Windowed Joins and Time Requirements

Windowing is also used for stream-stream joins. When joining two `KStream`s, Kafka Streams must determine whether two records have close enough timestamps to pair. `SlidingWindows` can define the time difference for joins; different join types have distinct semantics regarding unmatched records and grace.

Do not confuse aggregate windows with join windows:

- Windowed aggregations group records by key and time window to calculate count/sum/aggregates.
- `KStream-KStream` joins pair records from two streams by key and time.
- Session windows can be used in joins to pair events belonging to the same activity session.

If the two input streams do not share key partitioning, repartitioning is required so records with the same key reach the same task. Windows do not automatically fix partitioning mismatches.

## 17. Late Events and Correction Strategies

Grace periods only handle late records within the chosen bound. If events arrive after the window closes, several approaches exist:

1. Log/route late events to a separate topic for investigation.
2. Emit correction events for downstream reports.
3. Run batch backfills from long-term storage.
4. Build a state-rebuilding topology with a new application ID.
5. Adjust grace for future windows after understanding the root cause of delays.

Do not silently drop important late records. Track late-arrival drop counts and compare against data SLOs.

Increasing grace requires evaluating state retention, final result emission delay, and store size. Reducing grace requires accepting dropped late events or establishing a correction path.

## 18. How Keys and Partitions Affect Windows

Kafka Streams performs windowed aggregations by key. All records aggregated under the same key must be processed on the same task/state partition.

Examples:

- Counting by `customerId`: the key must be `customerId` prior to aggregation.
- Counting by `deviceId`: the key must be `deviceId`.
- User sessions: the key must be `userId` so the inactivity gap applies per user.

If the source key is `orderId` while aggregating by `customerId`, use `groupBy()` to rekey. This operation can create a repartition topic. Repartitioning distributes records under the new key, but adds network, disk, and serialization costs.

Do not use timestamps as keys just to create windows. Timestamps belong to window metadata; business keys identify the entity being aggregated.

Partition count determines parallelism. Increasing partitions can alter key-to-partition mappings for new records; in stateful applications, evaluate impacts on ordering, task assignment, and state restoration.

## 19. Monitoring Windowed Applications

| Signal | Meaning |
|---|---|
| Input throughput per partition | Whether traffic is balanced or skewed toward hot partitions |
| Stream time and record timestamp lag | How far behind real time a task's event time is running |
| Late record/drop count | Whether the grace period accommodates source delays |
| Window update/final emit rate | Whether aggregates update and close windows as expected |
| State store size/disk | Whether retention and key/window counts exceed capacity |
| Changelog/repartition throughput | Cost of state recovery and redistribution |
| Suppression buffer size | Whether final-only buffers are growing too rapidly |
| Task/stream thread state | Whether tasks are failing or threads have died |
| Consumer lag | Whether the application is keeping up with input topics |
| Timestamp skew | Whether producers emit future or overly stale timestamps |

Late-event and timestamp-skew metrics are especially important. Low consumer lag does not prove windows are accurate if producer timestamps are wrong or events are dropped by grace.

## 20. Testing Windows with `TopologyTestDriver`

`TopologyTestDriver` allows feeding records with deterministic timestamps into a topology and reading outputs without a real broker. This verifies window boundaries, late records, and grace periods.

Example test skeleton:

~~~java
Properties props = new Properties();
props.put(StreamsConfig.APPLICATION_ID_CONFIG, "window-test");
props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "dummy:9092");

StreamsBuilder builder = new StreamsBuilder();
KStream<String, OrderEvent> source = builder.stream(
    "orders.events",
    Consumed.with(Serdes.String(), orderEventSerde)
);
KTable<Windowed<String>, Long> counts = source
    .groupBy(
        (orderId, event) -> event.customerId(),
        Grouped.with(Serdes.String(), orderEventSerde)
    )
    .windowedBy(
        TimeWindows.ofSizeAndGrace(
            Duration.ofMinutes(5),
            Duration.ofMinutes(1)
        )
    )
    .count();
counts.toStream().to(
    "orders.counts",
    Produced.with(
        WindowedSerdes.timeWindowedSerdeFrom(String.class),
        Serdes.Long()
    )
);

Topology topology = builder.build();

try (TopologyTestDriver driver =
         new TopologyTestDriver(topology, props)) {

    TestInputTopic<String, OrderEvent> input =
        driver.createInputTopic(
            "orders.events",
            Serdes.String().serializer(),
            orderEventSerde.serializer()
        );

    input.pipeInput(
        "order-1",
        orderEvent,
        Instant.parse("2026-11-20T10:02:00Z").toEpochMilli()
    );

    // Read output topic and assert Windowed key / aggregate.
}
~~~

Tests should cover:

- Records just before, exactly on, and just after window boundaries.
- Tumbling windows not overlapping.
- Hopping windows where one record appears in the expected number of windows.
- Sliding windows with close records and records separated by more than the time difference.
- Session windows extending and merging when a bridging record arrives.
- Late records within grace accepted.
- Late records past grace dropped per policy.
- Anomalous timestamps and null/tombstone records.
- Windowed key Serde and output schema.
- State recovery after restart via broker integration tests.

`TopologyTestDriver` tests in-process logic; integration tests are still needed to verify brokers, changelog topics, transactions, ACLs, rebalances, and disk-backed state stores.

## 21. Hands-On Exercise: Comparing the Four Window Types

Create topic `orders.events` keyed by `orderId` with events containing `customerId`, `amount`, and `occurredAt`. Build a topology aggregating by `customerId`.

1. Create a 5-minute tumbling window counting orders per customer.
2. Send events at 10:00:01, 10:04:59, and 10:05:00 to verify boundaries.
3. Create a hopping window of size 10 minutes, advance 5 minutes; send an event at 10:07 and verify it updates overlapping buckets.
4. Create a sliding window with a 5-minute time difference; send events 3 minutes apart, then 7 minutes apart, to compare grouping.
5. Create a session window with a 30-minute gap; send multiple events for the same user and observe session extension.
6. Send an event between two sessions to test session merging.
7. Add a 1-minute grace period and send late events inside and outside grace.
8. Configure a custom `TimestampExtractor` using `occurredAt`; compare against broker-assigned timestamps.
9. Materialize the state store and inspect changelog/retention.
10. Use `Suppressed.untilWindowCloses()` to compare continuous updates against final results.
11. Restart the Streams application and verify state recovers.
12. Monitor late records, stream time, state store size, and consumer lag.

Perform this only in a lab environment. Never change timestamp extractors or retention on a production topology without re-evaluating historical results.

## 22. Checklist for Choosing and Deploying Windows

- Determine whether business logic requires fixed buckets or dynamic sessions.
- Choose tumbling when buckets must not overlap.
- Choose hopping when overlapping buckets and fixed update steps are needed.
- Choose sliding when relationships are defined by timestamp differences between records.
- Choose session when per-key inactivity gaps define boundaries.
- Select a timestamp extractor reflecting true event time.
- Standardize timezones and validate future/overly old timestamps.
- Set grace based on real delays and out-of-order skew.
- Set retention at least large enough for window/gap plus grace.
- Keep keys consistent prior to aggregation and repartition when rekeying.
- Understand that `KTable` emits continuous updates; use suppression if only final results are needed.
- Bound suppression buffers and monitor state stores/disk.
- Use the appropriate `Windowed` Serde for time/session windows when writing output.
- Test boundaries, late records, session merges, and recovery.
- Monitor late events, stream time, lag, state size, and final emissions.

## 23. Common Misconceptions

- **Tumbling and hopping are the same:** tumbling does not overlap; hopping with advance smaller than size places a single event into multiple windows.
- **Sliding is just hopping with a tiny advance:** sliding windows are defined by timestamp differences between records, not a fixed advance grid.
- **Sessions have fixed length:** sessions end via inactivity gaps and can extend/merge when new events arrive.
- **Windows close by server wall clock:** Kafka Streams uses stream time for event-time window lifecycles.
- **Grace is state retention duration:** grace governs late arrivals; retention governs how long the state store retains data.
- **Events arriving after wall-clock end are always dropped:** events can still be accepted within grace if stream time has not passed the closure mark.
- **Increasing grace is free:** large grace increases state size and delays final results.
- **`KTable` emits only one final result:** aggregations normally emit continuous updates; suppression restricts output until window closure.
- **Merging sessions only adds counts:** custom aggregations require a merger combining business state properly.
- **Windows automatically fix wrong keys:** records for the same entity must be grouped/repartitioned by the appropriate key.
- **Exactly-once eliminates late events:** processing guarantees do not replace timestamps, grace, or correction policies.
- **Low consumer lag means accurate windows:** bad timestamps or late-event drops can still corrupt results.

Tumbling, hopping, sliding, and session windows solve four distinct ways of slicing time. Tumbling fits fixed non-overlapping buckets; hopping fits fixed buckets updating in steps; sliding fits temporally close events; session fits activity sequences separated by idle gaps. To achieve accurate results, define event time clearly, understand stream time and grace, keep keys/partitions consistent, set appropriate retention, and test both on-time and late-arriving events.
