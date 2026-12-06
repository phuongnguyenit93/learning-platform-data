# Suppress, Caching, and When Aggregation Results Are Emitted

Kafka Streams typically emits an update whenever a `KTable` changes. In an aggregation, a single key can be updated hundreds of times within a time window. Downstream systems receiving all those changes can incur heavy network, I/O, and processing costs, whereas some use cases only need the final result of a window or want to rate-limit updates.

Kafka Streams has two related mechanisms that solve different purposes:

- **KTable cache** buffers and coalesces updates to reduce writes/forwards. This is primarily a performance optimization.
- **Suppression** is a DSL operator with explicit semantics controlling when records are emitted. It can hold updates until a window closes or rate-limit emissions per key.

Choosing the right mechanism requires understanding stream-time, window end, grace periods, late events, and buffer limits. Suppression is not a wall-clock timer; its emission timing is tied to time progression inside the stream.

## 1. How Does `KTable` Emit Updates?

A `KTable` represents the latest state per key. When an aggregation receives a new record, the state store updates and the `KTable` can emit a changelog record containing the new value.

Example counting orders per customer:

~~~text
Input events:
customer-7 order-1
customer-7 order-2
customer-7 order-3
customer-7 order-4

KTable updates:
customer-7 -> 1
customer-7 -> 2
customer-7 -> 3
customer-7 -> 4
~~~

Each line represents a new state for the same key. If downstream only needs the final count after 5 minutes, emitting all four updates may be unnecessary.

`KTable` update streams have upsert semantics:

- Record with key and non-null value: creates or updates the key's state.
- Record with key and `null` value: tombstone, representing deletion of the key's state.
- Downstream `KTable`s retain the latest value received for each key.

### 1.1. A `KTable` Is Not an Immutable Snapshot

A `KTable` is a stream of state changes. An aggregation like `count()` can update continuously:

~~~java
KTable<String, Long> counts =
    events
        .groupByKey()
        .count();
~~~

If four events for `customer-7` arrive sequentially, the `KTable` can produce four updates as shown above. Consumers of the output topic may receive multiple values for the same key and must interpret them as state updates.

If downstream writes to a database via upsert, receiving multiple updates may remain correct yet increase write load. If downstream sends user notifications, emitting every intermediate value can cause spam.

## 2. `KTable` Cache: Coalescing Updates to Reduce I/O

Kafka Streams provides caching for state stores. When caching is enabled, updates for the same key can be coalesced before flushing to the state store or forwarding to downstream processors.

Example during a cache flush interval:

~~~text
Updates from aggregation:
customer-7 -> 1
customer-7 -> 2
customer-7 -> 3
customer-7 -> 4

Value held in cache:
customer-7 -> 4

After flush:
customer-7 -> 4
~~~

Caching can reduce RocksDB writes and update traffic across the topology. It is a performance optimization, not a guarantee to emit only a single final result.

### 2.1. When Is the Cache Flushed?

The cache can be flushed when:

- The buffer reaches its capacity limit.
- Kafka Streams performs a periodic commit.
- Internal state store conditions require a flush.
- The application closes or transitions states per lifecycle.

`commit.interval.ms` influences the commit and flush cadence. However, do not treat it as an exact wall-clock emission schedule. The cache can also flush early when full.

If the cache flushes after each batch of updates, downstream can still receive multiple updates before the window closes.

### 2.2. Configuring the State Store Cache

In modern Kafka Streams versions, state store cache size is configured via `statestore.cache.max.bytes`. Example:

~~~java
Properties props = new Properties();

props.put(
    StreamsConfig.APPLICATION_ID_CONFIG,
    "customer-analytics"
);
props.put(
    StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
    "localhost:9092"
);
props.put(
    StreamsConfig.STATESTORE_CACHE_MAX_BYTES_CONFIG,
    64L * 1024 * 1024
);
props.put(
    StreamsConfig.COMMIT_INTERVAL_MS_CONFIG,
    1_000
);
~~~

The cache property limits state store buffer capacity as configured in Kafka Streams. Check the documentation for your exact version, as older releases used `cache.max.bytes.buffering`, which has been replaced/deprecated in newer versions.

The cache budget is configured at the Kafka Streams client level and shared among the instance's stream threads; do not misread 64 MB in the example as 64 MB per individual state store. When running multiple instances, each instance has its own cache budget.

Setting cache size to `0` disables caching. Disabling caching causes updates to forward more frequently, increasing write amplification and downstream traffic. Only disable it when every update must be observed or after measuring the impact.

### 2.3. The Cache Does Not Know When a Window Ends

The cache only coalesces updates while they remain in the buffer. It has no awareness that business logic expects waiting until the end of a 5-minute window.

Example:

~~~text
10:00:10  customer-7 -> 1
10:00:20  customer-7 -> 2
10:00:30  cache flush -> customer-7 -> 2
10:01:00  customer-7 -> 3
10:01:30  cache flush -> customer-7 -> 3
10:05:00  window end
~~~

Downstream can still receive updates at 10:00:30 and 10:01:30 prior to window end. Caching cannot substitute for final-result semantics.

## 3. What Is Suppression?

Suppression is an operator on `KTable`, configured via `suppress()` and `Suppressed`. It holds updates in a buffer and emits them only according to the chosen time policy.

Two common policies:

- `untilWindowCloses(...)`: holds windowed aggregation results until the window closes, including its grace period.
- `untilTimeLimit(...)`: rate-limits updates per key over a stream-time interval.

Suppression changes when downstream observes updates. Therefore, it is part of topology semantics rather than merely a cache optimization.

### 3.1. Comparing Cache and Suppression

| Criterion | KTable Cache | Suppression |
|---|---|---|
| Purpose | Reduce state-store writes and update traffic | Control when results are emitted |
| Aware of window end | No | Yes, with `untilWindowCloses` |
| Rate-limits per key | No clear guarantee | Yes, with `untilTimeLimit` |
| Guarantees final result | No | Yes, with `untilWindowCloses` if buffer is strict |
| Can flush early | Yes, when cache fills/commits | Depends on `BufferConfig` |
| Configuration | State store cache and commit | `Suppressed.BufferConfig` |
| Effect | Performance optimization | Changes output timing/semantics |

Both mechanisms can coexist. Caching reduces the volume of updates sent into suppression; suppression continues holding results until the designated emission point.

## 4. Stream-Time, Event-Time, and Wall-Clock Time

To understand suppression, distinguish three time concepts.

- **Event timestamp:** timestamp attached to a record, usually extracted from the event or Kafka metadata.
- **Stream-time:** time progression inside a task driven by timestamps of processed records.
- **Wall-clock time:** real time on the machine running the application.

Kafka Streams uses a timestamp extractor to obtain record timestamps. Stream-time advances as the task processes records with newer timestamps. It is not simply the machine's current clock.

Example:

~~~text
Machine clock: 10:10:00

Processed records:
10:00:00
10:00:05
10:00:12

Stream-time approximates max observed timestamp:
10:00:12
~~~

Without new records, stream-time may not advance even as wall-clock keeps running.

### 4.1. Suppression Is Not a Wall-Clock Timer

Suppose a window ends at 10:05 with a 1-minute grace period. If no new records are processed to push stream-time past the window closure threshold, the final result may not be emitted even though the host clock reads 10:10.

Once a new record with a sufficiently high timestamp is processed, stream-time advances and eligible closed windows are emitted.

This matters for low-traffic topics or idle partitions. Never design SLAs promising "output guaranteed exactly 5 minutes after the first record" when relying on stream-time suppression.

### 4.2. `TimestampExtractor` Defines Stream Time

Kafka Streams can obtain timestamps from:
- Timestamps written by producers into Kafka records.
- Timestamp fields in payloads via a custom `TimestampExtractor`.
- `WallclockTimestampExtractor`, if the application intentionally chooses those semantics.

Using business timestamps produces event-time windows. Using the wall-clock extractor makes record timestamps reflect processing time, yet stream-time still advances only as records are processed; suppression does not turn into an independent scheduler running when there is no input.

If timestamps are malformed, far in the future, or non-monotonic relative to actual data, window closure and suppression timing can behave unexpectedly.

## 5. Window End and Grace Period

Windowed aggregations partition records into time windows. Example 5-minute tumbling windows:

~~~text
Window A: [10:00, 10:05)
Window B: [10:05, 10:10)
Window C: [10:10, 10:15)
~~~

Windows are typically represented as half-open intervals: start inclusive, end exclusive. A record with timestamp exactly 10:05 belongs to the next window.

The grace period is the interval after window end during which late-arriving records are still accepted into the older window.

Example:

- Window: 10:00 up to before 10:05.
- Grace: 1 minute.
- Record timestamp 10:04:50 still belongs to the window.
- Record timestamp 10:05:30 can be accepted into the old window if arriving before stream-time exceeds the grace threshold.
- Once stream-time passes window end plus grace, the window becomes eligible to close and suppression can emit the final result.

Grace period is not a wait duration measured from when the first record arrives. It is tied to the window's end time.

### 5.1. Configuring a Window with Grace

Example 5-minute tumbling window with 1-minute grace:

~~~java
TimeWindows windows =
    TimeWindows.ofSizeAndGrace(
        Duration.ofMinutes(5),
        Duration.ofMinutes(1)
    );
~~~

Windowed aggregation:

~~~java
KTable<Windowed<String>, Long> counts =
    events
        .selectKey(
            (orderId, event) -> event.customerId()
        )
        .groupByKey(
            Grouped.with(
                Serdes.String(),
                orderEventSerde
            )
        )
        .windowedBy(windows)
        .count(
            Materialized.as("customer-order-window-counts")
        );
~~~

`selectKey()` changes the key from `orderId` to `customerId`. `groupByKey()` triggers the repartitioning needed so events for the same customer execute on the same partition before aggregation.

### 5.2. Longer Grace Means Later Final Output

Longer grace accepts late events for longer, yet also extends state and suppression buffer retention.

| Grace Period | Benefit | Cost |
|---|---|---|
| 0 | Final results can emit sooner | Late events easily dropped |
| 30 seconds | Tolerates short delays | Holds state/buffer 30 seconds longer |
| 5 minutes | Fits higher-latency sources | Final output delayed, larger buffer |
| 1 hour | Tolerates very late data | Increases state, storage, and recovery time |

Choose grace from real source delay distributions, not simply to make outputs appear early.

## 6. `untilWindowCloses`: Emitting Only the Final Window Result

For a windowed `KTable`, `untilWindowCloses()` holds updates until stream-time passes window end plus grace. At that point, it emits the final value for each key-window.

Example:

~~~java
KTable<Windowed<String>, Long> finalCounts =
    counts.suppress(
        Suppressed.untilWindowCloses(
            Suppressed.BufferConfig
                .maxBytes(64L * 1024 * 1024)
                .shutDownWhenFull()
        )
    );
~~~

This is a strict buffer: if the buffer fills up, the application shuts down rather than prematurely emitting an intermediate value. Thus, the "emit only after window closes" semantics are preserved.

Output:

~~~java
finalCounts
    .toStream()
    .to(
        "customer-order-final-counts",
        Produced.with(
            WindowedSerdes.timeWindowedSerdeFrom(String.class),
            Serdes.Long()
        )
    );
~~~

The output key is `Windowed<String>`, containing `customerId` and window metadata. Downstream can use this key to distinguish `customer-7`'s results across individual windows.

### 6.1. Progression Example

Window 10:00–10:05, 1-minute grace:

~~~text
Event timestamp 10:00:10 -> count 1
Event timestamp 10:01:00 -> count 2
Event timestamp 10:03:20 -> count 3
Event timestamp 10:04:50 -> count 4

Intermediate KTable:
customer-7@[10:00,10:05) -> 1
customer-7@[10:00,10:05) -> 2
customer-7@[10:00,10:05) -> 3
customer-7@[10:00,10:05) -> 4

When stream-time passes 10:06:
customer-7@[10:00,10:05) -> 4
~~~

Downstream receives only one final result per key-window. Intermediate updates are not emitted through the suppression operator.

### 6.2. `untilWindowCloses` Applies Only to Windowed Tables

You cannot use `untilWindowCloses()` on a non-windowed `KTable`. To rate-limit emissions from a regular `KTable`, see `untilTimeLimit()`.

Also distinguish final for a single window from final for an entity across its entire lifetime. One customer can have final results across many distinct windows.

### 6.3. Final Means Final Under the Grace Policy

Once a window closes, events arriving past the grace threshold are not added to that window's final result under windowed aggregation semantics. If business logic requires amending results afterward, you need a separate correction/reconciliation workflow, or a sufficiently long grace period from the start.

Do not use suppression to hide late data. Measure late-record drops and determine whether backfill is needed.

## 7. `untilTimeLimit`: Rate-Limiting Updates per Key

`untilTimeLimit()` fits non-windowed `KTable`s or use cases needing to cap update emissions within a stream-time span.

Example:

~~~java
KTable<String, Long> throttledCounts =
    counts.suppress(
        Suppressed.untilTimeLimit(
            Duration.ofSeconds(30),
            Suppressed.BufferConfig
                .maxBytes(16L * 1024 * 1024)
                .emitEarlyWhenFull()
        )
    );
~~~

For each key, suppression holds updates for the time limit and then emits the latest value. Subsequent updates arriving during the wait replace the buffered value; they do not necessarily reset the current cycle's timer.

After an update is emitted, new updates can start the next suppression cycle.

### 7.1. `untilTimeLimit` Is Not a Final Window Result

Suppose `customer-7` updates continuously:

~~~text
Stream-time 10:00:00 -> customer-7 = 10
Stream-time 10:00:05 -> customer-7 = 11
Stream-time 10:00:10 -> customer-7 = 12
Stream-time 10:00:30 -> emits customer-7 = 12
Stream-time 10:00:35 -> customer-7 = 13
Stream-time 10:01:00 -> emits customer-7 = 13
~~~

This is per-key rate limiting/debouncing. The emitted value is the latest snapshot when suppression permits emission, not the final result of a business window.

If you need a single result when a window finishes, use `untilWindowCloses()`.

### 7.2. `untilTimeLimit` Timing Also Relies on Stream-Time

If stream-time does not advance because no new records arrive, buffered updates may remain held even after 30 wall-clock seconds pass.

If business logic must send notifications on exact wall-clock schedules even when topics are idle, use a separate scheduler/punctuation or orchestration system. Never assume `untilTimeLimit()` is a cron timer.

## 8. `BufferConfig` and Behavior When the Buffer Fills

Suppression needs a buffer to hold unemitted updates. The buffer can grow when:
- Many keys/windows are open.
- Grace period is long.
- Input throughput is high.
- Stream-time stalls.
- Downstream or tasks fall behind.
- Many overlapping windows exist, such as hopping windows.

Choose buffer limits based on capacity, cardinality, and hold duration.

### 8.1. Unbounded Buffer

Example:

~~~java
Suppressed.untilWindowCloses(
    Suppressed.BufferConfig.unbounded()
);
~~~

Unbounded places no limit on the buffer. It prevents a full buffer from altering semantics, yet can cause uncontrolled resource growth when key/window counts are large or stream-time stalls.

Do not use `unbounded` in production without capacity estimates, monitoring, and appropriate infrastructure limits.

### 8.2. Strict Buffer: Shut Down When Full

Example:

~~~java
Suppressed.BufferConfig strictBuffer =
    Suppressed.BufferConfig
        .maxBytes(64L * 1024 * 1024)
        .shutDownWhenFull();
~~~

Upon hitting the limit, a strict buffer raises an error and Kafka Streams stops processing per stream-thread/application shutdown policies rather than emitting records early. This preserves final-only guarantees, yet halts topology progress until the root cause is resolved or capacity is adjusted.

You can also bound by record count:

~~~java
Suppressed.BufferConfig strictByCount =
    Suppressed.BufferConfig
        .maxRecords(500_000L)
        .shutDownWhenFull();
~~~

Choosing `maxBytes` usually reflects memory consumption better when record sizes vary widely. `maxRecords` is intuitive, yet 500,000 tiny records and 500,000 large records have very different costs.

### 8.3. Eager Buffer: Emit Early When Full

For use cases accepting early updates, configure:

~~~java
Suppressed.BufferConfig eagerBuffer =
    Suppressed.BufferConfig
        .maxBytes(16L * 1024 * 1024)
        .emitEarlyWhenFull();
~~~

When full, suppression can emit some records early to free space. This breaks the "emit only final results" expectation if used for window-close suppression.

`untilWindowCloses()` requires a strict buffer config so finality is not weakened. Never use an eager policy when final-only output is required.

### 8.4. Sizing Capacity by Open Key-Windows

Rough initial estimate:

\[
BufferBytes \approx ActiveKeyWindows \times AverageBufferedRecordBytes
\]

Example:
- 200,000 open key-windows.
- Each buffered record averages 300 bytes.
- Buffer payload is approximately 60 MB, before store/index/serialization overhead.

This is only a starting estimate. Measure on real data and leave headroom for peak traffic, skew, and late events.

## 9. Suppression Buffers and Recovery

Suppression is a stateful operation. Its buffer holds unemitted updates, so you must account for:
- Buffer size.
- Changelog/restore behavior per store config and version.
- Recovery duration after restart.
- Disk and network during restoration.
- Standby replicas if used by the application.
- Window/grace state at the moment of restart.

Do not treat the buffer as a free invisible queue. Inspect the associated state stores and internal topics in your actual topology, especially with many key-windows or long grace.

After restarts, the application must recover state and resume so final results are neither lost nor duplicated outside designed semantics. Test crash/restart scenarios while the buffer holds many updates before going to production.

## 10. Combining Caching and Suppression

Caching and suppression can be used together:

~~~text
Input events
    |
    v
Windowed aggregation
    |
    v
State store cache
    |  coalesces nearby updates
    v
Suppression buffer
    |  holds until window closes + grace
    v
Final result
    |
    v
Kafka output topic
~~~

Caching reduces intermediate updates forwarded to suppression. Suppression ensures downstream receives results only per the selected policy.

Do not disable caching merely because suppression is used. Conversely, do not assume enabled caching removes the need for suppression. Choose based on throughput, write amplification, latency, and output semantics.

### 10.1. Combined Configuration

~~~java
Properties props = new Properties();

props.put(
    StreamsConfig.APPLICATION_ID_CONFIG,
    "customer-window-analytics"
);
props.put(
    StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
    "localhost:9092"
);
props.put(
    StreamsConfig.STATESTORE_CACHE_MAX_BYTES_CONFIG,
    64L * 1024 * 1024
);
props.put(
    StreamsConfig.COMMIT_INTERVAL_MS_CONFIG,
    1_000
);

StreamsBuilder builder = new StreamsBuilder();

KStream<String, OrderEvent> orders =
    builder.stream(
        "orders",
        Consumed.with(Serdes.String(), orderEventSerde)
    );

KTable<Windowed<String>, Long> counts =
    orders
        .selectKey(
            (orderId, event) -> event.customerId()
        )
        .groupByKey(
            Grouped.with(
                Serdes.String(),
                orderEventSerde
            )
        )
        .windowedBy(
            TimeWindows.ofSizeAndGrace(
                Duration.ofMinutes(5),
                Duration.ofMinutes(1)
            )
        )
        .count(
            Materialized.as("customer-order-counts")
        );

KTable<Windowed<String>, Long> finalCounts =
    counts.suppress(
        Suppressed.untilWindowCloses(
            Suppressed.BufferConfig
                .maxBytes(64L * 1024 * 1024)
                .shutDownWhenFull()
        )
    );

finalCounts
    .toStream()
    .to(
        "customer-order-final-counts",
        Produced.with(
            WindowedSerdes.timeWindowedSerdeFrom(String.class),
            Serdes.Long()
        )
    );

KafkaStreams streams =
    new KafkaStreams(builder.build(), props);
~~~

This snippet illustrates a complete topology. Add `OrderEvent` model, Serdes, imports, start/close lifecycle, and broker configurations appropriate for your project. `selectKey()` rekeys to `customerId`; `groupByKey()` introduces repartitioning before windowed aggregation; `suppress()` emits results only after the window closes per stream-time and grace.

## 11. Impact on Latency and Downstream

Suppression trades latency to reduce downstream update volume.

| Mechanism | Output Latency | Update Count | Best Suited For |
|---|---|---|---|
| No cache, no suppression | Low | Many | Reacting to every update |
| Cache | Depends on flush | Can be reduced | Reducing write amplification |
| `untilTimeLimit` | Per stream-time limit | Bounded per key | Dashboards, rate-limited notifications |
| `untilWindowCloses` | After window end + grace | One result/key-window | End-of-period reporting, settlement |
| Cache + `untilWindowCloses` | After window end + grace | One result/key-window | High throughput requiring final results |

If downstream needs near real-time updates, `untilWindowCloses()` may be too slow. You can emit two streams:
- An early-update stream for displaying provisional status.
- A final-only stream for reconciliation or settlement.

Do not share a single output contract for both provisional and final results if downstream must clearly distinguish them.

## 12. Late Events and Correction Strategies

A late event is a record whose event timestamp belongs to an older window yet arrives after the stream has moved ahead.

Example:
- Window ends at 10:05.
- Grace runs to 10:06.
- Stream-time passed 10:06 and the final result was emitted.
- An event timestamped 10:04 arrives afterward.

This event is too late relative to grace. Windowed aggregation will not update the closed final result under that policy.

Strategies:
1. Pick a grace period large enough based on event lateness distributions.
2. Record late-record drop metrics.
3. Persist raw events for backfilling.
4. Emit correction events or use an adjustment topic.
5. Recompute affected windows in a separate workflow.
6. Use versions/correction markers so downstream distinguishes amended results.

Do not extend suppression buffers infinitely just to wait for every possible event. If sources have unbounded lateness, adopt a correction model instead of waiting forever.

## 13. Window Types and Final Output

Window types close differently:

- **Tumbling window:** fixed, non-overlapping intervals.
- **Hopping window:** potentially overlapping intervals; one event can belong to multiple windows.
- **Sliding window:** sliding windows driven by timestamp differences between records.
- **Session window:** grouped by activity and gaps; sessions can extend when new events arrive.

`untilWindowCloses()` emits final results per window key according to the corresponding window semantics. With hopping windows, a single event can update multiple key-windows, and suppression holds each result separately.

With session windows, window end can shift as sessions extend. Verify exact window APIs and grace behavior in your Kafka Streams version.

## 14. Testing Suppression with `TopologyTestDriver`

`TopologyTestDriver` allows sending records with deterministic timestamps and checking outputs before and after stream-time passes window closure thresholds.

Conceptual test example:

~~~java
@Test
void shouldEmitOnlyFinalWindowCount() {
    StreamsBuilder builder = new StreamsBuilder();

    KStream<String, OrderEvent> orders =
        builder.stream(
            "orders",
            Consumed.with(Serdes.String(), orderEventSerde)
        );

    KTable<Windowed<String>, Long> counts =
        orders
            .selectKey(
                (orderId, event) -> event.customerId()
            )
            .groupByKey(
                Grouped.with(
                    Serdes.String(),
                    orderEventSerde
                )
            )
            .windowedBy(
                TimeWindows.ofSizeAndGrace(
                    Duration.ofMinutes(5),
                    Duration.ofMinutes(1)
                )
            )
            .count();

    counts
        .suppress(
            Suppressed.untilWindowCloses(
                Suppressed.BufferConfig
                    .maxBytes(10L * 1024 * 1024)
                    .shutDownWhenFull()
            )
        )
        .toStream()
        .to(
            "final-counts",
            Produced.with(
                WindowedSerdes.timeWindowedSerdeFrom(String.class),
                Serdes.Long()
            )
        );

    Properties props = new Properties();
    props.put(
        StreamsConfig.APPLICATION_ID_CONFIG,
        "suppression-test"
    );
    props.put(
        StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
        "dummy:9092"
    );

    try (TopologyTestDriver driver =
             new TopologyTestDriver(builder.build(), props)) {

        TestInputTopic<String, OrderEvent> input =
            driver.createInputTopic(
                "orders",
                new StringSerializer(),
                orderEventSerde.serializer()
            );

        TestOutputTopic<Windowed<String>, Long> output =
            driver.createOutputTopic(
                "final-counts",
                WindowedSerdes.timeWindowedSerdeFrom(String.class).deserializer(),
                new LongDeserializer()
            );

        Instant start = Instant.parse("2026-01-01T10:00:00Z");

        input.pipeInput(
            "order-1",
            new OrderEvent("order-1", "customer-7", 100L),
            start.plusSeconds(10)
        );
        input.pipeInput(
            "order-2",
            new OrderEvent("order-2", "customer-7", 200L),
            start.plusSeconds(30)
        );

        assertThat(output.isEmpty()).isTrue();

        // Advance stream-time past window end 10:05 + 1-minute grace.
        input.pipeInput(
            "order-3",
            new OrderEvent("order-3", "customer-8", 50L),
            start.plusSeconds(7 * 60L)
        );

        List<KeyValue<Windowed<String>, Long>> results =
            output.readKeyValuesToList();

        assertThat(results)
            .anySatisfy(result -> {
                assertThat(result.key.key()).isEqualTo("customer-7");
                assertThat(result.value).isEqualTo(2L);
            });
    }
}
~~~

This is an illustrative example; provide the corresponding model, Serde, JUnit, and AssertJ dependencies. The test injects a record timestamped 7 minutes ahead to push stream-time past the window close mark. Depending on tasks/input partitions and Kafka Streams version, design test inputs so timestamps actually advance on the task owning the suppression buffer.

### 14.1. What `TopologyTestDriver` Does Not Prove

`TopologyTestDriver` is helpful for logic and output semantics, yet it does not fully simulate:
- Broker replication and ISR.
- Network delays and consumer lag.
- ACLs on internal topics.
- Failover between instances.
- State restoration after process crashes.
- Capacity behavior under real peak traffic.

Integration tests against a real broker are required for restarts, restoration, buffer pressure, and deployments.

## 15. Monitoring Suppression and Caching

Monitor state stores, stream-time, and outputs together:

- Count of retained keys/windows.
- Buffer size/bytes and buffer-full events.
- Suppression rate and emitted record counts.
- Late-record drop counts.
- Window closure delay.
- State store size and changelog size.
- Restore duration after restarts.
- Commit/flush latency.
- Cache hit/coalescing behavior where metrics exist.
- Downstream output rates and consumer lag.

Exact metric names depend on the Kafka Streams version and metrics reporter. Do not hard-code metric names before verifying JMX/Micrometer metrics on your running client.

### 15.1. Critical Alerts

- Suppression buffer nearing limit.
- Application halted due to strict buffer full.
- Stream-time stalled while input backlog grows.
- Window final output delayed past SLA.
- Unusual spikes in late-record drops.
- Prolonged state restoration after restarts.
- Continuous cache flushes due to small buffer size.
- Output rate dropping unexpectedly to zero.

A quiet output topic can be normal behavior if windows have not closed yet. Correlate stream-time, grace, and input progress before concluding a topology is hung.

## 16. Runbook When Final Output Does Not Appear

1. Check whether new records are arriving on input topics.
2. Check consumer lag and task assignment.
3. Check the timestamp extractor and actual record timestamps.
4. Determine whether the task's stream-time is advancing.
5. Calculate window end and grace thresholds.
6. Check whether records are being dropped for arriving too late.
7. Inspect suppression buffer and state store metrics.
8. Check task errors, buffer-full exceptions, and application logs.
9. Verify changelog/internal topics and ACL permissions.
10. Check output topics and downstream consumers.
11. If restarted, monitor state restoration and final outputs post-restore.

Do not raise `commit.interval.ms` or disable suppression just to "make output appear" before identifying the root cause. Those changes alter latency or semantics.

## 17. Common Anti-Patterns

- **Using caching instead of suppression:** cache can flush before window end.
- **Using `untilTimeLimit` to produce final window results:** a time limit is not window closure.
- **Confusing stream-time with wall-clock:** idle topics may not emit final results by wall-clock time.
- **Using an eager buffer for final-only outputs:** a full buffer can emit intermediate updates early.
- **Using an unbounded buffer without sizing:** large key/window counts can spike state and storage usage.
- **Setting grace too long:** delays final outputs and holds state/buffers longer.
- **Setting grace too short:** drops late events and leaves final results incomplete.
- **Ignoring null keys:** keyless records may not participate in aggregations as intended.
- **Assuming suppression sorts records:** suppression holds updates; it does not sort by business timestamp.
- **Skipping restart tests:** buffer/state restoration can affect emission timing.
- **Sharing one output for both provisional and final results:** downstream cannot distinguish temporary state from closed results.

## 18. Mechanism Selection Workflow

| Requirement | Mechanism to Consider |
|---|---|
| Reduce state-store writes and update traffic | `KTable` cache |
| Emit only one result after window closes | `untilWindowCloses` with strict buffer |
| Rate-limit updates for non-windowed keys | `untilTimeLimit` |
| Need every update in near real-time | No suppression; consider cache |
| Need both provisional and final outputs | Two output branches with separate contracts |
| Source has substantial late events | Appropriate window grace + `untilWindowCloses` |
| Topic goes idle yet needs wall-clock deadlines | External scheduler/punctuation or separate orchestration |
| Buffer must never emit early | Strict buffer with sufficient capacity |

A sound design sequence:

1. Determine whether downstream needs all updates, latest updates, or final window results.
2. Choose event timestamps and `TimestampExtractor`.
3. Define window size and grace period.
4. Estimate active key-window cardinality.
5. Choose cache size and commit interval.
6. If suppression is needed, pick `untilWindowCloses` or `untilTimeLimit`.
7. Choose buffer `maxBytes`/`maxRecords` and strict/eager policy.
8. Test late events, idle stream-time, full buffers, and restarts.
9. Measure output latency, state size, lag, and restore time.
10. Write runbooks for delayed final outputs or full suppression buffers.

## 19. Production Checklist

| Item | Questions to Verify |
|---|---|
| Output semantics | Does downstream need intermediate, latest, or final results? |
| Cache | How many bytes are configured and under what conditions does it flush? |
| Commit | Does `commit.interval.ms` align with latency/durability? |
| Timestamps | Does `TimestampExtractor` extract accurate event-time? |
| Stream-time | Are task stream-time and idle-input behavior understood? |
| Windows | Do window size/type match business rules? |
| Grace | Does grace reflect real event delays? |
| Suppression | Using `untilWindowCloses` or `untilTimeLimit`? |
| Buffer | Are `maxBytes`/`maxRecords` and capacity estimates defined? |
| Full policy | Should a full buffer shut down or emit early? |
| State | Have stores/changelogs/restores been tested? |
| Late events | Are metrics and correction/backfill strategies in place? |
| Ordering | Does downstream understand event-time and sequencing? |
| Monitoring | Are alerts configured for buffers, stream-time, late drops, output delay, and lag? |
| Testing | Have final outputs, idle streams, late events, restarts, and buffer pressure been tested? |

## 20. Conclusion

`KTable` caching and Suppression both reduce the number of updates downstream receives, yet they carry different semantics. Caching is a state-store optimization that coalesces updates in memory; it does not guarantee emitting only a window's final result. Suppression is an operator controlling emission timing: `untilWindowCloses()` holds results until stream-time passes window end plus grace, while `untilTimeLimit()` rate-limits updates per key.

Suppression timing relies on stream-time, not simply wall-clock time. Consequently, idle topics can prevent final outputs from appearing even as real time passes. Grace periods dictate acceptable event lateness; buffer policies determine what happens when pending data exceeds capacity.

In production, define your output contract first, pick matching timestamps/windows/grace, use strict buffers when final-only semantics are required, size capacity, and test late events, stalled stream-time, full buffers, and state restoration. Monitor output delays and late-record drops to ensure final results truly reflect the data your business expects.

## References

- Apache Kafka Streams DSL: https://kafka.apache.org/44/streams/developer-guide/dsl-api/
- Apache Kafka Streams configuration: https://kafka.apache.org/44/streams/developer-guide/config-streams/
- Apache Kafka Streams Suppressed API: https://kafka.apache.org/44/javadoc/org/apache/kafka/streams/kstream/Suppressed.html
- Apache Kafka Streams KTable API: https://kafka.apache.org/44/javadoc/org/apache/kafka/streams/kstream/KTable.html
- Apache Kafka Streams TimeWindows API: https://kafka.apache.org/44/javadoc/org/apache/kafka/streams/kstream/TimeWindows.html
