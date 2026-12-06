# Processor API and Cases Where the DSL Falls Short

## Objectives

The Kafka Streams DSL provides high-level transformations such as **map**, **filter**, **groupBy**, **aggregate**, **join**, **windowedBy**, and **toTable**. For most event streaming pipelines, the DSL keeps code concise and readable while letting the framework manage topologies, state stores, repartitions, and tasks.

However, some processing requires low-level control over record flow: accessing record metadata, reading/writing state stores with custom logic, forwarding records to multiple branches, scheduling punctuation, or implementing state machines that standard DSL operators cannot express cleanly. In those cases, the Processor API lets you write custom logic and wire it directly into the topology.

This lesson covers the boundary between the DSL and the Processor API, how to build processors with the modern API, manage state stores, forward records, schedule time-based processing, and test topologies.

After this lesson, you will be able to:

- Choose between the DSL and Processor API based on processing complexity.
- Distinguish the modern Processor API from the legacy API.
- Build a topology with sources, processors, state stores, and sinks.
- Access record key/value/timestamp/headers and forward records.
- Use state stores and punctuation for custom stateful processing.
- Test processors using TopologyTestDriver.
- Understand impacts of tasks, partitions, changelogs, rebalances, and exactly-once.

## 1. DSL and Processor API Address Two Abstraction Levels

The Kafka Streams DSL is a declarative API. You describe the desired transformations; the framework builds the underlying processor topology and manages most execution details.

The Processor API is a lower-level API. You define processor nodes, inputs/outputs, state stores, and how records forward between nodes. It provides finer control while placing more responsibility on the application for data flow, state, ordering, and lifecycle.

| Criterion | Streams DSL | Processor API |
|---|---|---|
| Abstraction level | High-level transformations | Low-level record processing nodes |
| Code | Usually concise and declarative | More lifecycle and wiring boilerplate |
| Join/aggregate/window | Dedicated built-in operators | Manually build state and logic if needed |
| State | Managed via table/aggregate APIs | Direct access to state stores |
| Forward/routing | Follows DSL constructs like branch/merge | Explicitly forward from processor to downstream nodes |
| Timestamp/punctuation | Uses DSL/window semantics | Can schedule callbacks by stream time or wall-clock time |
| Record metadata | May require extra APIs or custom processor | Direct access to Record and ProcessorContext |
| Maintainability | Easy to read for standard pipelines | Flexible but easy to obscure if overused |

Practical rule: start with the DSL for standard filtering, mapping, joining, aggregating, and windowing. Introduce the Processor API only where low-level control is needed; a single topology can mix DSL and custom processors.

## 2. When Does the DSL Fall Short?

Cases where the Processor API can fit better:

| Need | Why Processor API Helps |
|---|---|
| Multi-state state machines | Explicitly define state transitions, timeouts, and actions on incoming events |
| Specialized state store logic | Direct access to key-value/window/session stores and multi-step operations in one call |
| Punctuation | Run periodic logic on stream time or wall-clock time |
| Custom routing | Forward records conditionally at runtime to chosen downstream nodes |
| Record metadata | Read timestamps, headers, and source metadata within the same processor |
| Complex custom aggregations | Update multiple stores or multiple state types from a single event |
| Custom protocols/envelopes | Inspect headers, versions, event types, and construct output records directly |
| Wrapping existing processors | Package custom logic as reusable processor nodes |

Do not switch to the Processor API merely because the DSL looks less powerful. The DSL already provides optimized operators expressing standard tasks cleanly. If you re-implement joins/windows/aggregations using manual state stores, you must handle all edge semantics the DSL already solves.

### 2.1. Example Choosing the API

For a pipeline that:

1. Reads the orders topic.
2. Drops invalid records.
3. Normalizes currencies.
4. Aggregates revenue over 5-minute windows.
5. Writes results to the revenue-5m topic.

The DSL is usually the better choice because filter, map, groupBy, window, and aggregate map directly to clean operators.

If requirements add:

- Maintaining a per-order state machine.
- Emitting a timeout event when an order receives no update within 30 minutes.
- Inspecting eventType and schemaVersion headers.
- Reading state from multiple stores and forwarding the same record to multiple downstream nodes.

The Processor API can express this logic more clearly, especially when time-driven callbacks and state transitions sit at the center of the domain.

## 3. Modern Processor API

Kafka Streams provides the modern Processor API in package **org.apache.kafka.streams.processor.api**. This API works with **Record<K,V>** and generic types representing input and output keys/values.

Core components:

| Component | Role |
|---|---|
| Processor<KIn,VIn,KOut,VOut> | Interface implementing record processing logic |
| ProcessorSupplier<KIn,VIn,KOut,VOut> | Factory creating processor instances per task |
| ProcessorContext<KOut,VOut> | Context for accessing state stores, forwarding records, scheduling punctuation, and runtime metadata |
| Record<K,V> | Record containing key, value, timestamp, and headers |
| StateStore | State storage bound to a task/partition |
| Topology | Graph of sources, processors, state stores, and sinks |

For new code, prefer package **processor.api** and API signatures matching your Kafka Streams version. Older examples may use **org.apache.kafka.streams.processor.Processor**, **ProcessorContext**, or **transform()** with different signatures; do not mix the two API generations in the same processor.

### 3.1. Processor Lifecycle

A processor typically has three lifecycle methods:

- **init(context):** receives context, retrieves state stores, and schedules punctuation.
- **process(record):** processes each record delivered by the task.
- **close():** releases custom resources created by the processor.

Kafka Streams instantiates processors per task. **ProcessorSupplier** must return a fresh instance; never share a single processor object across multiple tasks or threads.

Processors must not retain shared static or singleton mutable state. Recoverable state belongs inside state stores managed by Kafka Streams.

## 4. Record and ProcessorContext

**Record<K,V>** carries:

- **key:** identifier used for partitioning or per-entity processing.
- **value:** event payload.
- **timestamp:** timestamp used by Kafka Streams in stream-time processing.
- **headers:** metadata attached to the Kafka record.

Records in the modern API are immutable objects: methods like **withKey**, **withValue**, and **withTimestamp** return a new record. This prevents silently mutating input records.

Example creating a new output record:

~~~java
Record<String, Long> output = input.withValue(input.value() * 2);
context.forward(output);
~~~

**ProcessorContext** provides:

- **forward(record):** sends records to downstream child nodes.
- **getStateStore(name):** retrieves a state store attached to the processor.
- **schedule(...):** registers punctuation on stream time or wall-clock time.
- **taskId()** and **applicationId():** identifies the running task/application.
- **currentStreamTimeMs()** and **currentSystemTimeMs():** reads corresponding runtime clocks.
- **recordMetadata():** reads metadata of the current record when available.

Do not assume **recordMetadata()** is always present in every callback. For example, punctuation is not tied to a specific input record, so current record metadata may be empty.

## 5. Example: Processor Computing a Running Total per Key

Suppose the orders topic has orderId as key and transaction amount as value. The processor accumulates totals per key and emits current totals to the order-totals topic.

### 5.1. Writing the Processor

~~~java
import org.apache.kafka.streams.processor.api.Processor;
import org.apache.kafka.streams.processor.api.ProcessorContext;
import org.apache.kafka.streams.processor.api.Record;
import org.apache.kafka.streams.state.KeyValueStore;

public class RunningTotalProcessor
        implements Processor<String, Long, String, Long> {

    private ProcessorContext<String, Long> context;
    private KeyValueStore<String, Long> totals;

    @Override
    public void init(ProcessorContext<String, Long> context) {
        this.context = context;
        this.totals = context.getStateStore("running-total-store");
    }

    @Override
    public void process(Record<String, Long> record) {
        if (record.key() == null || record.value() == null) {
            return;
        }

        Long current = totals.get(record.key());
        long next = (current == null ? 0L : current) + record.value();

        totals.put(record.key(), next);
        context.forward(record.withValue(next));
    }

    @Override
    public void close() {
        // Kafka Streams manages the lifecycle of state stores.
        // Close here only custom resources created by the processor.
    }
}
~~~

The processor retrieves the previous total from the store, adds the new value, updates the store, and forwards a record with the new value. Key, timestamp, and headers are preserved from the input record via **withValue**.

Example:

| Input key | Input value | Previous stored total | Output |
|---|---:|---:|---:|
| order-1 | 100 | 0 | 100 |
| order-2 | 50 | 0 | 50 |
| order-1 | 25 | 100 | 125 |

This only illustrates per-key state. If business logic needs total revenue per customer, the input key must be customer ID or the topology must repartition by customer beforehand. A task's local state store will not aggregate the same key if records for that key sit on different partitions.

### 5.2. Declaring the Topology

~~~java
import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.Topology;
import org.apache.kafka.streams.state.KeyValueStore;
import org.apache.kafka.streams.state.StoreBuilder;
import org.apache.kafka.streams.state.Stores;

StoreBuilder<KeyValueStore<String, Long>> totalsStore =
        Stores.keyValueStoreBuilder(
                Stores.persistentKeyValueStore("running-total-store"),
                Serdes.String(),
                Serdes.Long());

Topology topology = new Topology();

topology.addSource(
        "orders-source",
        Serdes.String().deserializer(),
        Serdes.Long().deserializer(),
        "orders");

topology.addProcessor(
        "running-total",
        RunningTotalProcessor::new,
        "orders-source");

topology.addStateStore(totalsStore, "running-total");

topology.addSink(
        "totals-sink",
        "order-totals",
        Serdes.String().serializer(),
        Serdes.Long().serializer(),
        "running-total");
~~~

Topology structure:

1. **orders-source** reads keys/values from the orders topic.
2. **running-total** processes records and accesses the state store.
3. **running-total-store** stores totals per key.
4. **totals-sink** writes outputs to the order-totals topic.

The state store is connected to the processor via **addStateStore**. The store name must match the name passed to **context.getStateStore**.

### 5.3. Starting KafkaStreams

~~~java
import java.util.Properties;
import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.KafkaStreams;
import org.apache.kafka.streams.StreamsConfig;

Properties props = new Properties();
props.put(StreamsConfig.APPLICATION_ID_CONFIG, "running-total-app");
props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(
        StreamsConfig.DEFAULT_KEY_SERDE_CLASS_CONFIG,
        Serdes.String().getClass().getName());
props.put(
        StreamsConfig.DEFAULT_VALUE_SERDE_CLASS_CONFIG,
        Serdes.Long().getClass().getName());

KafkaStreams streams = new KafkaStreams(topology, props);
streams.start();

Runtime.getRuntime().addShutdownHook(
        new Thread(streams::close));
~~~

This example uses explicit serializers/deserializers on the source and sink, so default Serdes do not govern those nodes; the defaults remain useful for operators or stores needing default Serdes in an expanded topology.

In real applications, register **setUncaughtExceptionHandler**, **setStateListener**, and **setGlobalStateRestoreListener** to observe runtime failures, lifecycle states, and state restoration. Choose proper exception handling rather than blindly ignoring all errors.

## 6. State Stores in the Processor API

State stores let processors keep state across records. Common types:

| Store | Purpose |
|---|---|
| Key-value store | Stores current value by key |
| Window store | Stores data by key and time window |
| Session store | Stores sessions by key and activity span |
| Versioned key-value store | Stores multiple timestamped versions for time-based lookups, depending on version and configuration |

Persistent stores typically use RocksDB and are backed by changelog topics for recovery after tasks move to other instances. In-memory stores can be faster, though without proper logging state is lost when the process stops.

### 6.1. Stores Are Bound to Tasks and Partitions

Kafka Streams splits topologies into tasks based on input partitions. Each task processes a subset of partitions and owns matching state stores. Therefore:

- State for a key is managed inside the task receiving the partition holding that key.
- Identical keys must be consistently routed by partitioners for accurate state lookups.
- Increasing partition counts can alter key-to-task mapping.
- Never share a store instance manually across processors/tasks.

If a processor must aggregate by a key different from the source topic's key, repartition first. For instance, if the source is partitioned by orderId yet you want to aggregate by customerId, re-key/repartition by customer ID before updating the store so all events for the same customer hit the same task.

### 6.2. Changelogs and State Restoration

With logging enabled on a state store, Kafka Streams writes store mutations to a changelog topic. When a task moves to another worker or local state is lost, the framework restores the store from the changelog.

Related settings:

- **num.standby.replicas:** number of standby task replicas to cut state restore time when tasks migrate.
- **state.dir:** local directory storing state stores.
- **replication.factor:** replication factor for internal topics like changelogs/repartitions, per app and broker config.
- State store caching settings matching your Streams version.

Never delete changelog topics or state directories while the application is running unless executing a planned state reset/rebuild. Losing changelogs can prevent restoring accurate historical state.

### 6.3. Logging and Caching

State store builders can enable/disable changelog logging and caching. Disabling logging lowers write traffic in certain cases but removes changelog-based state recovery; only do this when state can be safely rebuilt from sources and consequences are understood.

Caching batches state/output updates before flushing, reducing write amplification and changelog record volume. In exchange, output emission timing may be delayed and not every store update immediately produces a downstream record.

## 7. Forwarding Records and Routing

In the Processor API, **context.forward(record)** sends records to child nodes wired downstream in the topology. If a processor has multiple children, records can be forwarded to specific branches according to topology structure.

Example of a processor classifying events:

~~~java
// OrderResult is a common output type representing both valid events
// and diagnostic records; ProcessorContext is declared with this output type.
@Override
public void process(Record<String, OrderEvent> record) {
    OrderEvent event = record.value();

    if (event == null) {
        return;
    }

    if (event.isValid()) {
        context.forward(new Record<String, OrderResult>(
                record.key(),
                OrderResult.valid(event),
                record.timestamp(),
                record.headers()));
    } else {
        Record<String, OrderResult> invalid =
                new Record<>(
                        record.key(),
                        OrderResult.invalid(InvalidOrder.from(event)),
                        record.timestamp(),
                        record.headers());
        context.forward(invalid, "invalid-sink");
    }
}
~~~

This snippet is illustrative; the processor class must implement matching output generics, such as Processor<String, OrderEvent, String, OrderResult>, and ProcessorContext<String, OrderResult>. The topology must declare a child node named invalid-sink. Both valid and invalid branches share the OrderResult output type; each sink can serialize the envelope per its own contract.

A topology can wire two downstream sink nodes with different names, such as valid-sink and invalid-sink, letting the processor route conditionally. Ensure all possible forward targets are wired properly; otherwise records may not reach desired outputs.

### 7.1. Preserving Metadata on Output

When replacing payloads, use **record.withValue(...)** to preserve key, timestamp, and headers. If keys or timestamps must change, use the corresponding `with...` methods instead of constructing a brand-new record and accidentally dropping metadata.

Headers can carry correlation IDs, trace contexts, content types, or schema metadata. Do not strip original headers if downstream consumers need them. Also avoid placing sensitive payloads or large stack traces inside headers.

## 8. Punctuation: Stream-Time and Wall-Clock Time Processing

Punctuation lets a processor invoke a callback on a time schedule without waiting for a specific record to arrive. Examples:

- Emit timeout events for orders waiting too long.
- Evict stale state per business retention rules.
- Emit periodic snapshots or heartbeats.
- Close custom processing windows as time advances.

There are two time types:

| Type | Meaning | Characteristics |
|---|---|---|
| STREAM_TIME | Time advancing by record timestamps observed by the task | Advances only when new records arrive; suits event-time logic |
| WALL_CLOCK_TIME | System clock of the host running the task | Runs even without records; depends on scheduling and runtime |

### 8.1. Scheduling Punctuation

~~~java
import java.time.Duration;
import org.apache.kafka.streams.processor.PunctuationType;

@Override
public void init(ProcessorContext<String, Long> context) {
    this.context = context;
    this.totals = context.getStateStore("running-total-store");

    context.schedule(
            Duration.ofMinutes(1),
            PunctuationType.STREAM_TIME,
            timestamp -> emitPeriodicSnapshot(timestamp));
}

private void emitPeriodicSnapshot(long timestamp) {
    try (var iterator = totals.all()) {
        while (iterator.hasNext()) {
            var entry = iterator.next();
            context.forward(new Record<>(
                    entry.key,
                    entry.value,
                    timestamp));
        }
    }
}
~~~

This example demonstrates scanning an entire key-value store and forwarding snapshot records. In production, avoid scanning large stores every minute if the cost exceeds task capacity; use appropriate indices/state, pagination if available, or emit snapshots in bounded batches.

### 8.2. Choosing Stream Time vs. Wall-Clock Time

**STREAM_TIME** fits when decisions depend on event timestamps. If a partition receives no new records, stream time does not advance and punctuation will not trigger by wall-clock schedule.

**WALL_CLOCK_TIME** fits periodic tasks independent of event time, yet system clocks can be affected by pauses, scheduling delays, clock skew, or restarts. Do not use wall-clock punctuation to conclude an event is business-late if event timestamps and timezones are not standardized.

Punctuation is not a second-accurate cron job. Kafka Streams triggers callbacks when the task gets a scheduled processing turn; actual invocation times can lag behind the requested interval.

## 9. Event-Time Processing and State Machines

The Processor API excels when each aggregate has explicit state transitions. For example, an order lifecycle:

~~~text
CREATED -> PAID -> FULFILLED
    |         |
    +-------> CANCELLED
~~~

The processor can read current state from the store, validate transitions, update versions, and forward output events.

Example logic:

~~~java
OrderState current = stateStore.get(event.orderId());

if (current == null && event.type() == CREATED) {
    stateStore.put(event.orderId(), OrderState.created(event.version()));
    context.forward(record);
    return;
}

if (current != null && event.version() == current.version() + 1) {
    OrderState next = current.apply(event);
    stateStore.put(event.orderId(), next);
    context.forward(record.withValue(toOutput(next)));
    return;
}

// Duplicate version, missing version, or invalid transition:
// route to error/quarantine branch per topology.
~~~

This is pseudocode: enums, state transitions, and output types must be defined per domain. In production, distinguish duplicate event IDs, stale versions, version gaps, and invalid business transitions; do not lump them all into one generic error.

### 9.1. Late Events

Event-time processing must define how to handle records whose timestamps precede current stream time:

- Accept and update state if business rules permit.
- Drop or route to a late-event topic if past limits.
- Store in state for reconciliation if late arrivals are expected.
- Use grace periods if windowed logic needs to wait for late data.

The Processor API lets you build custom policies, though you become responsible for retention, state cleanup, ordering, and replay. If standard windowed aggregations with grace periods suffice, the DSL is usually less error-prone.

## 10. Integrating the Processor API with the DSL

You do not have to write an entire topology using the Processor API when only one step needs custom logic. Most of the pipeline can use the DSL, inserting a custom processor at the exact boundary needed.

Architecture example:

~~~mermaid
flowchart LR
    A[builder.stream orders] --> B[DSL filter]
    B --> C[DSL selectKey / repartition]
    C --> D[Custom Processor]
    D --> E[State store]
    D --> F[DSL downstream / sink]
~~~

Modern Kafka Streams versions provide operators embedding the Processor API into the DSL, such as **process** and **processValues**. Processor API suppliers used with process can define output key/value types; processValues uses fixed-key processors that preserve keys while processing values. Generic signatures, overloads, and output wiring vary by Kafka Streams version, so verify the API reference for your exact dependency before implementing.

If explicit multi-child wiring, explicit sources/sinks, or full topology control is required, use **Topology** directly as shown earlier. Do not create two independent topologies reading the same topic merely to combine outputs; design DSL/processor boundaries within one application topology.

## 11. Topology, Tasks, and Parallelism

A processor node does not run as a single global thread. Kafka Streams creates tasks from source topic partitions and executes topology nodes inside each task.

Example:

- Input topic has 12 partitions.
- Topology has one source and one stateful processor.
- Application runs 3 stream threads.
- Up to 12 tasks can be created from source partitions; tasks are distributed across threads/instances.

Raising **num.stream.threads** does not create extra input partitions. If partitions are few, parallel tasks remain bounded. If there are more tasks than threads, a thread executes multiple tasks.

### 11.1. Never Share Processor Instances

Register a supplier:

~~~java
topology.addProcessor(
        "running-total",
        RunningTotalProcessor::new,
        "orders-source");
~~~

Do not write:

~~~java
RunningTotalProcessor singleton = new RunningTotalProcessor();
topology.addProcessor(
        "running-total",
        () -> singleton,
        "orders-source");
~~~

A singleton processor can be invoked across multiple tasks, causing race conditions, mixed contexts, and cross-partition state corruption.

### 11.2. Rebalances and State Restoration

When an instance leaves the application group or partition assignments change, tasks can migrate to another instance. Kafka Streams restores state stores from local state/changelogs via its framework mechanism.

Processors must keep durable state in state stores, never solely in Java fields. Processor fields may cache references to the context/store, not act as the sole repository for state expected to survive rebalances.

## 12. Exactly-Once and External Side Effects

Kafka Streams can be configured with a processing guarantee:

~~~java
props.put(
        StreamsConfig.PROCESSING_GUARANTEE_CONFIG,
        StreamsConfig.EXACTLY_ONCE_V2);
~~~

With exactly-once v2, Kafka Streams coordinates output Kafka records, state-store changelogs, and input offsets inside transactions per framework semantics. This prevents duplicate outputs or state/offset skew across supported retry cases.

This guarantee covers Kafka Streams-managed processing. If a processor directly calls databases, REST APIs, sends emails, or creates external side effects outside Kafka, those actions are not automatically wrapped in the Kafka transaction. Outbox/inbox patterns, idempotency keys, or separate transactional mechanisms are needed on the target system.

Avoid synchronous external API calls inside process() whenever possible. Slow network calls block task threads, raise processing latency, and can trigger rebalances when poll/processing timeouts expire. If external integration is unavoidable, design dedicated retries, timeouts, concurrency, ordering, and idempotency.

## 13. Testing Processor API with TopologyTestDriver

**TopologyTestDriver** runs topologies in tests without a real broker. It is suited for deterministically testing processor logic, state stores, routing, and output records.

JUnit example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.StreamsConfig;
import org.apache.kafka.streams.TestInputTopic;
import org.apache.kafka.streams.TestOutputTopic;
import org.apache.kafka.streams.TopologyTestDriver;
import org.junit.jupiter.api.Test;

class RunningTotalProcessorTest {

    @Test
    void shouldAccumulateValuesPerKey() {
        Properties props = new Properties();
        props.put(StreamsConfig.APPLICATION_ID_CONFIG, "running-total-test");
        props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "dummy:9092");

        try (TopologyTestDriver driver =
                     new TopologyTestDriver(buildTopology(), props)) {

            TestInputTopic<String, Long> input =
                    driver.createInputTopic(
                            "orders",
                            Serdes.String().serializer(),
                            Serdes.Long().serializer());

            TestOutputTopic<String, Long> output =
                    driver.createOutputTopic(
                            "order-totals",
                            Serdes.String().deserializer(),
                            Serdes.Long().deserializer());

            Instant t1 = Instant.parse("2026-11-20T10:00:00Z");
            input.pipeInput("order-1", 100L, t1);
            input.pipeInput("order-2", 50L, t1.plusSeconds(1));
            input.pipeInput("order-1", 25L, t1.plusSeconds(2));

            List<Long> values = output.readValuesToList();
            assertThat(values).containsExactly(100L, 50L, 125L);
        }
    }
}
~~~

In this example, **buildTopology()** returns the topology declaring source, processor, store, and sink as in Section 5. The test uses explicit serializers/deserializers to avoid relying on default Serdes.

### 13.1. What Scenarios Should Be Tested?

- Valid records update state and produce expected outputs.
- Null key/value records are handled per policy.
- Multiple keys do not cross-contaminate state.
- Duplicate/stale-version events do not cause invalid side effects.
- Headers/timestamps are preserved or modified properly.
- Punctuation executes accurately with stream-time or wall-clock driver advancement.
- State stores restore/reopen properly in test scenarios.
- Records route to the right sinks/branches.

TopologyTestDriver does not simulate broker replication, network failures, group rebalances, transaction coordinators, or database CDC. Supplement with integration tests using real Kafka/Testcontainers for those behaviors.

## 14. Observing and Debugging Topologies

Print the topology description:

~~~java
System.out.println(topology.describe());
~~~

Verify:

- Source topics and deserializers.
- Processor node ordering.
- Which state stores attach to which processors.
- Whether repartition topics are created as expected.
- Sink topics and serializers.
- Whether branches wire to the right downstream nodes.

Monitoring should include:

| Group | Metrics to Watch |
|---|---|
| Stream threads | Thread state, uncaught exceptions, thread replacements |
| Tasks | Active/standby tasks, task migrations, restoration duration |
| Processing | Records consumed/produced, process latency, skipped records |
| State stores | Restore rate, changelog lag, store size, cache hit/write behavior |
| Punctuation | Callback duration, callback failures, lag relative to schedule |
| Kafka | Consumer lag, producer errors, repartition/changelog topic health |
| Application | Business validation failures, late events, version gaps, duplicate counts |

Do not watch consumer lag alone. A processor can consume records quickly while performing heavy CPU work, growing state unboundedly, or emitting outputs slowly. Measure throughput, process latency, and state restoration together.

## 15. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| getStateStore returns null or throws error | Store not added or name mismatch | Attach store via addStateStore and verify exact name |
| Key state fragmented | Input not repartitioned by aggregation key | selectKey/repartition before processor or align topic key |
| State lost after restart | State kept only in Java fields or changelog disabled/lost | Use logged state stores and protect changelogs |
| Task errors during rebalance | Supplier returns singleton or processor holds mutable global state | Return new instance from supplier; keep business state in stores |
| No output observed | Missing forward call, missing sink/child, or unwired branch | Check topology and routing logic |
| Punctuation never runs on idle topic | Using STREAM_TIME while stream time does not advance | Switch to wall-clock if logic truly relies on wall time |
| Delayed punctuation | Expensive callbacks or busy task | Reduce batch work, optimize store scans and callbacks |
| Output records lose headers/timestamps | Creating new Record without copying metadata | Use withValue or explicitly pass key/timestamp/headers |
| Adding threads does not raise throughput | Too few input partitions/tasks or source/connector bottleneck | Inspect partition counts, task counts, and bottlenecks |
| Tests pass but production fails | Missing broker/rebalance/transaction/network tests | Add integration and failure tests |

## 16. Checklist: Choosing DSL vs. Processor API

Before choosing the Processor API, answer:

1. Can standard DSL operators express this logic?
2. Is direct access to record metadata/headers or custom forwarding required?
3. Are specialized state stores or multi-step state transitions needed?
4. Is punctuation needed on stream time or wall-clock time?
5. How will per-key and per-partition ordering be preserved?
6. Can state restore from changelogs after a rebalance?
7. Does the processor trigger external side effects; if so, how is idempotency handled?
8. Can logic be tested via TopologyTestDriver and failures tested against real brokers?

Choose the DSL when the pipeline mostly uses standard transformations/aggregations/joins. Choose the Processor API when low-level control over records/state is required. Combine both APIs when only specific steps need custom processors.

## 17. Practice Exercises and Self-Check

### Practice A — Building a Stateful Processor

1. Create an orders topic keyed by customerId with amount values.
2. Build RunningTotalProcessor using a KeyValueStore.
3. Repartition by customerId if the input lacks that key.
4. Forward running totals to customer-totals.
5. Send multiple records for the same customer and verify state accumulates.
6. Send records for another customer and confirm independent state.

### Practice B — Punctuation and Timeouts

1. Build a store saving the last event timestamp per order.
2. Schedule punctuation using STREAM_TIME.
3. Create an order with no further events and observe timeout behavior.
4. Leave the topic idle to verify stream time stops advancing.
5. Switch to WALL_CLOCK_TIME in the lab and compare.
6. Define late-event and duplicate policies before emitting timeout events.

### Practice C — Testing Topologies

1. Use TopologyTestDriver to create input/output topics.
2. Verify state updates, output keys/values, and timestamps.
3. Test routing of valid and invalid records.
4. Test punctuation and event-time edge cases.
5. Run integration tests with Kafka to verify state restoration, changelogs, and rebalances.

### Self-Check Questions

1. How do the DSL and Processor API differ in abstraction level?
2. When should you use the DSL instead of writing a custom processor?
3. What role does ProcessorSupplier play?
4. Why must you never share a singleton processor across multiple tasks?
5. Which metadata does Record.withValue() preserve?
6. What does ProcessorContext.forward() do?
7. How are state stores bound to tasks and partitions?
8. How do changelog topics support state recovery?
9. How does STREAM_TIME differ from WALL_CLOCK_TIME?
10. Why might stream-time punctuation fail to run when input partitions are idle?
11. Why can changing keys or expanding partitions affect ordering/state locality?
12. Does Kafka Streams exactly-once v2 cover REST API or database side effects?
13. What can TopologyTestDriver test, and which test types can it not replace?

## Conclusion

The Kafka Streams DSL should be the first choice for standard filters, maps, joins, windows, and aggregations. The Processor API fits when low-level control over records, metadata, state stores, routing, or punctuation is needed. When implementing it, use the modern Processor API, create separate processor instances per task, keep business state inside logged stores, control keys/partitions to preserve ordering, and test topologies with TopologyTestDriver. For side effects outside Kafka, separate transactions or idempotency mechanisms remain essential; Kafka Streams exactly-once does not automatically extend to external databases or APIs.

## References

- [Apache Kafka 4.1 — Processor API](https://kafka.apache.org/41/streams/developer-guide/processor-api/)
- [Apache Kafka 4.1 — DSL API](https://kafka.apache.org/41/streams/developer-guide/dsl-api/)
- [Apache Kafka 4.1 — State Stores](https://kafka.apache.org/41/streams/developer-guide/processor-api/#state-stores)
- [Apache Kafka 4.1 — Testing Kafka Streams](https://kafka.apache.org/41/streams/developer-guide/testing/)
- [Apache Kafka 4.1 — Streams Configuration](https://kafka.apache.org/41/streams/developer-guide/config-streams/)
