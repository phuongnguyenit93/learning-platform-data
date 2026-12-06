# TopologyTestDriver for Kafka Streams Logic

`TopologyTestDriver` is a testing tool for Kafka Streams topologies in the `kafka-streams-test-utils` library. It lets you feed records into source topics, run the processors in your topology, and read records from sink topics or query state stores directly inside a test. Processing runs synchronously in memory without starting a Kafka broker, ZooKeeper, or a KRaft controller.

This tool is suited for testing processing logic: filter, map, branch, join, aggregation, windowing, timestamps, Serdes, state stores, and custom Processor API logic. It helps catch topology bugs quickly in unit tests. However, it does not fully simulate networking, brokers, consumer group coordinators, rebalances, replication, the transaction protocol, or external connectors. Therefore, a topology that passes `TopologyTestDriver` still needs integration tests with a real Kafka cluster before going to production.

## 1. Where Does TopologyTestDriver Fit in a Testing Strategy?

A Kafka Streams application typically has three layers to test:

| Layer | Components | Appropriate Testing Approach |
|---|---|---|
| Topology logic | Processors, transformations, joins, windows, state stores | `TopologyTestDriver` |
| Kafka integration | Brokers, topics, partitions, serialization on the wire, transactions, ACLs, rebalances | Integration tests with a Kafka broker |
| Complete application | Spring context, external databases/APIs, deployment, observability | Component tests, integration tests, and end-to-end tests |

Topology processing flow:

```mermaid
flowchart LR
    A[TestInputTopic] --> B[Source node]
    B --> C[Filter / Map / Join / Aggregate]
    C --> D[State Store]
    C --> E[Sink node]
    E --> F[TestOutputTopic]
    D --> G[Query state in test]
```

`TopologyTestDriver` creates an execution environment for the topology inside the test process. The test can control input records, timestamps, and wall-clock time, then verify outputs or state without waiting for a broker to process network requests.

## 2. Adding Dependencies

You need the Kafka Streams library in main scope and `kafka-streams-test-utils` in test scope. Both artifacts should use the same Kafka version to avoid API or classpath mismatches.

### Maven

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.kafka</groupId>
        <artifactId>kafka-streams</artifactId>
        <version>4.x.y</version>
    </dependency>

    <dependency>
        <groupId>org.apache.kafka</groupId>
        <artifactId>kafka-streams-test-utils</artifactId>
        <version>4.x.y</version>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.x.y</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Replace the version placeholders with the versions managed by your project. If the Spring Boot BOM or dependency management already manages the Kafka version, let the BOM decide the version instead of declaring a separate version for the test utility.

### Gradle Kotlin DSL

```kotlin
dependencies {
    implementation("org.apache.kafka:kafka-streams:$kafkaVersion")
    testImplementation("org.apache.kafka:kafka-streams-test-utils:$kafkaVersion")
    testImplementation("org.junit.jupiter:junit-jupiter:$junitVersion")
}

tasks.test {
    useJUnitPlatform()
}
```

Do not include `kafka-streams-test-utils` in the production runtime if the application only needs it for tests.

## 3. Basic Test Structure

A test using `TopologyTestDriver` typically follows these steps:

1. Build the topology using the same factory/builder that the production application uses.
2. Create `Properties` for the test, containing at minimum `application.id` and `bootstrap.servers`.
3. Instantiate `TopologyTestDriver`.
4. Create a `TestInputTopic` for the source topic with serializers.
5. Create a `TestOutputTopic` for the sink topic with deserializers.
6. Feed records using `pipeInput`.
7. Read outputs or query state stores and assert the results.
8. Close the driver to release state stores and resources.

`bootstrap.servers` must still be present in the Streams configuration so the topology initializes properly, but `TopologyTestDriver` does not open a connection to that broker address. A dummy address such as `dummy:9092` can be used.

Test skeleton example:

```java
Properties props = new Properties();
props.put(StreamsConfig.APPLICATION_ID_CONFIG, "orders-topology-test");
props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "dummy:9092");

try (TopologyTestDriver driver =
         new TopologyTestDriver(topology, props)) {
    // Create input/output topics, pipe records, and verify results.
}
```

Creating a new driver per test keeps tests independent and prevents state stores, stream time, or output queues from an earlier test from affecting subsequent ones.

## 4. Example Topology Under Test

Suppose an application receives events from the `orders` topic and forwards only paid orders to `paid-orders`. Input payloads have the format:

- `PAID:1200`: paid order, amount 1200.
- `PENDING:500`: order awaiting payment.
- `CANCELLED:300`: cancelled order.

The topology keeps only events with status `PAID` and strips the prefix from the value.

### Production Topology

```java
package com.example.orders;

import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.StreamsBuilder;
import org.apache.kafka.streams.Topology;
import org.apache.kafka.streams.kstream.Consumed;
import org.apache.kafka.streams.kstream.Produced;

public final class PaidOrdersTopology {

    private PaidOrdersTopology() {
    }

    public static Topology build() {
        StreamsBuilder builder = new StreamsBuilder();

        builder.stream(
                "orders",
                Consumed.with(Serdes.String(), Serdes.String()))
            .filter((orderId, payload) ->
                payload != null && payload.startsWith("PAID:"))
            .mapValues(payload -> payload.substring("PAID:".length()))
            .to(
                "paid-orders",
                Produced.with(Serdes.String(), Serdes.String()));

        return builder.build();
    }
}
```

The key point is that production code returns a `Topology` from a factory method. The test calls this exact factory so the test and the application use the same processing structure. Avoid writing a separate topology just for testing because it may miss bugs in the production topology.

## 5. Writing a Filter/Map Test with JUnit 5

```java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Properties;

import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.StreamsConfig;
import org.apache.kafka.streams.TopologyTestDriver;
import org.apache.kafka.streams.test.TestInputTopic;
import org.apache.kafka.streams.test.TestOutputTopic;
import org.apache.kafka.streams.KeyValue;
import org.junit.jupiter.api.Test;

class PaidOrdersTopologyTest {

    @Test
    void forwardsOnlyPaidOrders() {
        Properties props = new Properties();
        props.put(StreamsConfig.APPLICATION_ID_CONFIG,
            "paid-orders-test");
        props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
            "dummy:9092");

        try (TopologyTestDriver driver =
                 new TopologyTestDriver(PaidOrdersTopology.build(), props)) {

            TestInputTopic<String, String> input =
                driver.createInputTopic(
                    "orders",
                    Serdes.String().serializer(),
                    Serdes.String().serializer());

            TestOutputTopic<String, String> output =
                driver.createOutputTopic(
                    "paid-orders",
                    Serdes.String().deserializer(),
                    Serdes.String().deserializer());

            input.pipeInput("order-1", "PAID:1200");
            input.pipeInput("order-2", "PENDING:500");
            input.pipeInput("order-3", "PAID:800");
            input.pipeInput("order-4", "CANCELLED:300");

            List<KeyValue<String, String>> actual =
                output.readKeyValuesToList();

            assertEquals(2, actual.size());
            assertEquals("order-1", actual.get(0).key);
            assertEquals("1200", actual.get(0).value);
            assertEquals("order-3", actual.get(1).key);
            assertEquals("800", actual.get(1).value);
            assertTrue(output.isEmpty());
        }
    }
}
```

Points verified:

- The two `PAID` events are forwarded.
- The `PENDING` and `CANCELLED` events do not appear in the output.
- The order ID key is preserved.
- The value is transformed correctly.
- The output queue has been drained completely.

`readKeyValuesToList()` reads all pending key/value pairs from the output topic. If the test needs to check timestamps or headers, use `readRecord()` to obtain a `TestRecord` instead of only a `KeyValue`.

## 6. Creating Input and Output Topics with the Right Serdes

`createInputTopic` and `createOutputTopic` let you specify explicit serializers and deserializers:

```java
TestInputTopic<String, Long> input =
    driver.createInputTopic(
        "payments",
        Serdes.String().serializer(),
        Serdes.Long().serializer());

TestOutputTopic<String, Long> output =
    driver.createOutputTopic(
        "payment-results",
        Serdes.String().deserializer(),
        Serdes.Long().deserializer());
```

There are two Serde layers to watch:

- The Serde configured on the topology's source/sink nodes.
- The serializer/deserializer used by the test topic to feed data in and read data out.

If the two sides are incompatible, tests can fail during serialization/deserialization or read corrupted data. Use the exact data types and Serdes used in production.

### Testing Custom Serdes

If the application uses JSON, Avro, Protobuf, or custom Serdes, you can pass the actual serializer/deserializer to the test topics. This validates the serialization boundary at the record level. However, it does not test Schema Registry, compatibility rules, authentication, or network calls to the registry if production Serdes depend on an external service.

Split the tests:

1. Unit tests for the serializer/deserializer.
2. `TopologyTestDriver` tests for record flow with real Serdes.
3. Integration tests with Schema Registry or a schema service if the application uses one.

## 7. Checking Output Metadata: Timestamps and Headers

Outputs are more than just keys and values. In event processing, timestamps and headers can affect windows, routing, tracing, or downstream processing.

Use `pipeInput` with an `Instant` to set a deterministic timestamp:

```java
import java.time.Instant;

import org.apache.kafka.streams.test.TestRecord;

Instant eventTime = Instant.parse("2026-11-20T10:15:30Z");

input.pipeInput("order-1", "PAID:1200", eventTime);

TestRecord<String, String> outputRecord =
    output.readRecord();

assertEquals(
    eventTime.toEpochMilli(),
    outputRecord.timestamp());
```

`TestRecord` also lets you inspect headers when the topology preserves or transforms them. When testing headers, clarify whether the topology intentionally preserves, adds, or drops headers. Do not assume every transformation preserves metadata the way the application expects.

If timestamps are altered by a `TimestampExtractor`, `selectKey`, join, or custom Processor, assert the final timestamp at the sink rather than only asserting the input timestamp.

## 8. Testing State Stores Directly

Topologies with aggregations or joins usually maintain state stores. `TopologyTestDriver` lets you access stores to verify results without reading an output topic.

Example counting orders per customer:

```java
package com.example.orders;

import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.StreamsBuilder;
import org.apache.kafka.streams.Topology;
import org.apache.kafka.streams.kstream.Consumed;
import org.apache.kafka.streams.kstream.Grouped;
import org.apache.kafka.streams.kstream.Materialized;

public final class CustomerOrderCountTopology {

    private CustomerOrderCountTopology() {
    }

    public static Topology build() {
        StreamsBuilder builder = new StreamsBuilder();

        builder.stream(
                "orders",
                Consumed.with(Serdes.String(), Serdes.String()))
            .groupByKey(
                Grouped.with(Serdes.String(), Serdes.String()))
            .count(
                Materialized.as("customer-order-counts"));

        return builder.build();
    }
}
```

State store test:

```java
@Test
void countsOrdersPerCustomer() {
    Properties props = new Properties();
    props.put(StreamsConfig.APPLICATION_ID_CONFIG,
        "customer-count-test");
    props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
        "dummy:9092");

    try (TopologyTestDriver driver =
             new TopologyTestDriver(
                 CustomerOrderCountTopology.build(), props)) {

        TestInputTopic<String, String> input =
            driver.createInputTopic(
                "orders",
                Serdes.String().serializer(),
                Serdes.String().serializer());

        input.pipeInput("customer-1", "order-1");
        input.pipeInput("customer-1", "order-2");
        input.pipeInput("customer-2", "order-3");

        KeyValueStore<String, Long> counts =
            driver.getKeyValueStore("customer-order-counts");

        assertEquals(Long.valueOf(2L), counts.get("customer-1"));
        assertEquals(Long.valueOf(1L), counts.get("customer-2"));
        assertNull(counts.get("customer-missing"));
    }
}
```

The store name passed to `Materialized.as(...)` must match the name used in `getKeyValueStore(...)`. If the store does not exist, has the wrong type, or the topology did not materialize the store as expected, the driver throws an error on access.

Import `org.apache.kafka.streams.state.KeyValueStore` and `assertNull` in the test class. State stores are updated synchronously as the driver processes inputs, so they can be queried right after `pipeInput`.

### Types of State Stores You Can Inspect

| Store | Testing Purpose |
|---|---|
| Key-value store | Aggregation, deduplication, lookup by key |
| Window store | Values by key and time window |
| Session store | Session boundaries and session aggregations |
| Timestamped store | Values along with state update timestamps |
| Versioned store | Queries by timestamp/version if supported by the topology and Kafka version |

Use the query API for the exact store type and Kafka Streams version. Do not cast a store to another type just to share a test helper.

## 9. Testing Event-Time and Stream-Time

Kafka Streams processes event-time based on record timestamps. Tests should specify explicit timestamps rather than depending on the test runner's clock.

```java
Instant firstEvent = Instant.parse("2026-11-20T10:00:00Z");
Instant secondEvent = Instant.parse("2026-11-20T10:00:30Z");

input.pipeInput("customer-1", "order-1", firstEvent);
input.pipeInput("customer-1", "order-2", secondEvent);
```

For windowed aggregations, records with different timestamps may fall into different windows. Create test cases for:

- A record right before a window boundary.
- A record right on the boundary.
- A record right after the boundary.
- A late record still within the grace period.
- A late record past the grace period.
- A record with an earlier timestamp than a previously processed record.
- A record lacking a valid timestamp or having its timestamp modified by a custom extractor.

### Distinguishing Stream-Time and Wall-Clock Time

- **Stream-time** advances based on the timestamps of processed records.
- **Wall-clock time** advances according to real/system clock time.

A topology using stream-time punctuation should not be tested by only advancing wall-clock time. Conversely, wall-clock punctuation must be triggered using the driver's wall-clock advance API.

## 10. Testing Windows and Late Events

With a 1-minute tumbling window and a 10-second grace period, tests must specify timestamps and record feeding order clearly.

Example topology:

```java
builder.stream(
        "payments",
        Consumed.with(Serdes.String(), Serdes.Long()))
    .groupByKey(Grouped.with(Serdes.String(), Serdes.Long()))
    .windowedBy(
        TimeWindows.ofSizeAndGrace(
            Duration.ofMinutes(1),
            Duration.ofSeconds(10)))
    .sum(
        Materialized.as("payment-window-sum"));
```

Timestamps:

| Event Time | What to Test |
|---|---|
| 10:00:00 | Start of the 10:00–10:01 window |
| 10:00:59 | Last record in the window by boundary |
| 10:01:00 | Start of the next window |
| 10:01:05 | Late record for the previous window, still within grace if stream-time has not passed the close boundary |
| After close boundary + grace | Record too late, typically dropped from the window aggregation |

To test late events, do not just look at the late record's timestamp. The outcome also depends on current stream-time. Feed a record with a higher timestamp into the topology to advance stream-time past the window/grace period before feeding the older record and checking the result.

For windowed stores, query using `WindowStore` and `WindowStoreIterator` with the appropriate time range. Close the iterator after use to avoid resource leaks.

## 11. Testing Wall-Clock Punctuation

If a processor registers `PunctuationType.WALL_CLOCK_TIME`, `TopologyTestDriver` provides `advanceWallClockTime(Duration)` to advance the test clock and trigger due callbacks.

Conceptual example:

```java
driver.advanceWallClockTime(Duration.ofSeconds(5));
```

Tests should:

1. Build the topology containing a wall-clock punctuator with a known interval.
2. Initialize the driver.
3. Verify no output exists before the deadline.
4. Advance wall-clock time to just before the deadline and verify still no output exists.
5. Advance past the deadline and verify the punctuator emitted output.
6. Advance again to verify subsequent runs.

Do not use `Thread.sleep()` in `TopologyTestDriver` tests to wait for punctuation. The driver has a controllable clock, so tests can run quickly and deterministically.

For stream-time punctuation, feed records with advancing timestamps to increase stream-time. Advancing wall-clock time is not a substitute for piping records into the topology.

## 12. Testing Joins and Data Across Two Source Topics

Joins are common sources of bugs involving keys, timestamps, windows, and Serdes. `TopologyTestDriver` lets you create multiple input topics within the same driver.

For an inner join test, prepare:

- `orders`: key is `customerId`, value is the order event.
- `customers`: key is `customerId`, value is the customer profile.
- The join window or table semantics declared in the topology.

Tests should cover:

- Two records with the same key join properly.
- Two records with different keys do not join.
- Records outside the join window produce no result.
- Duplicate keys/updates in a KTable change the result per semantics.
- Timestamps and Serdes of both sources are valid.
- Out-of-order records are handled according to the topology contract.

For KStream-KStream joins, pipe records from both sources with explicit timestamps to test the window. For KStream-KTable joins, test table updates before and after stream records to verify the value looked up at processing time.

Do not assume the input arrival order across two topics always matches the order producers send in production; tests should proactively simulate different arrival orders.

## 13. Testing Branch, Merge, and Routing

Topologies with `branch`, `split`, `merge`, or multiple sinks must test both routing and dropped records.

Routing test example:

| Input | Expected Output Topic |
|---|---|
| `PAID` | `paid-orders` |
| `PENDING` | `pending-orders` |
| `CANCELLED` | `cancelled-orders` |
| Unknown status | No output or routed to `invalid-orders` per policy |

For each test case, verify:

- The record appears only in the expected output topic.
- No duplicates across outputs.
- Keys/values and metadata are correct.
- Unknown/null/invalid inputs are handled per contract.
- Branch ordering does not cause records to be matched by a broad condition before a specific one.

Use `isEmpty()` after reading outputs to confirm no unexpected records remain.

## 14. Testing Custom Processor API and Exceptions

`TopologyTestDriver` supports topologies built with the Processor API. You can test custom processors performing validation, enrichment, state lookups, or record forwarding.

Write dedicated tests for:

- Valid records are forwarded.
- Invalid records are dropped or routed to an invalid stream.
- State stores are read/written properly.
- Punctuations are registered properly.
- Headers/timestamps are preserved or modified per contract.
- Exceptions are thrown appropriately when input violates invariants.

If `pipeInput` causes a processor to throw an exception, the test can assert that exception synchronously right at that call. This is useful for verifying validation and error logic in processors.

However, synchronous exceptions in the driver do not simulate retries, task restarts, uncaught exception handlers, or stream thread failure behavior in a real Kafka Streams runtime. Those require integration tests with a running application.

## 15. Inspecting Topology Description

`Topology.describe()` returns a description of source, processor, state store, and sink nodes. It can assist with topology diagnostics:

```java
Topology topology = PaidOrdersTopology.build();

String description = topology.describe().toString();

assertTrue(description.contains("orders"));
assertTrue(description.contains("paid-orders"));
```

Do not write tests tightly coupled to the entire description string if formatting or internal naming may change across Kafka versions. Use the description for diagnostics or checking key nodes/topics; behavior tests via inputs and outputs remain the primary evidence.

## 16. Testing Serdes and Schema Boundaries

`TopologyTestDriver` uses the input topic's serializer to produce bytes and the source node's deserializer to read the record. On output, the sink Serde serializes the record and the output topic's deserializer reads it back. Therefore, when configured properly, tests can catch many mapping and Serde bugs.

Include cases for:

- Valid values.
- Null keys if allowed by the topic/topology.
- Tombstones/null values.
- Payloads missing required fields.
- Malformed enums/numbers/dates.
- Old and new schema versions.
- Headers affecting custom deserializers.
- Large records or boundary fields.

However, the driver does not provide a Schema Registry. If a serializer calls Schema Registry over the network, tests may depend on an external service or require custom mocks/configuration. Do not call a live schema service in pure unit tests when the goal is only topology logic; mock the Serde boundary or run an integration test with Schema Registry.

## 17. Testing Tombstones and Null Values

Kafka Streams frequently uses `null` values to represent tombstones in KTable/changelog semantics. The topology must define whether null means deleting a key, dropping a record, or an error.

Example piping a null value:

```java
input.pipeInput("customer-1", null);
```

Create dedicated tests to verify:

- KTable deletes the corresponding key when receiving a tombstone.
- Aggregations handle null according to desired semantics.
- `filter`/`mapValues` do not accidentally dereference null.
- Sink topics emit tombstones when the topology needs to delete downstream state.
- State stores no longer retain old values after a tombstone.

Do not conflate null values with null keys. Null keys and tombstone values have different semantics; some operations require non-null keys.

## 18. Testing with Spring Kafka Streams

If the application uses Spring Boot/Spring Kafka, separate the topology factory from the stream runtime lifecycle.

One way to organize this:

- `PaidOrdersTopology`: creates the `Topology` or configures `StreamsBuilder`.
- `KafkaStreamsConfiguration`: configures the production runtime.
- `StreamsBuilderFactoryBean`/Spring lifecycle: manages the KafkaStreams instance.
- Test class: calls the topology factory and creates `TopologyTestDriver`.

Avoid initializing `StreamsBuilderFactoryBean` in a way that automatically starts KafkaStreams in `TopologyTestDriver` unit tests. The purpose of these tests is to run the topology inside the driver, not open consumers/producers connecting to a broker.

If the topology relies on beans calling external services, inject dependencies or extract pure transformations to test independently. Mock external collaborators only when the topology genuinely invokes them; do not mock the Kafka Streams DSL because then the test no longer verifies the topology.

## 19. Managing Test Fixtures and Independence

A good test should be readable, have small inputs, and make clear assertions.

Recommendations:

- Use topic name constants or test fixtures to avoid typos.
- Use fixed timestamps; do not use `Instant.now()` for window tests.
- Create a fresh driver per test.
- Close the driver with try-with-resources.
- Do not share mutable state stores across tests.
- Use helpers only for repetitive initialization; keep inputs and expected values close to assertions.
- Name tests to describe behavior, e.g., `dropsPendingOrders()` or `countsOrdersPerCustomer()`.
- Focus each test on one primary behavior.
- Assert both output count and content to detect extra records.
- Test negative and boundary cases, not just the happy path.

Avoid creating one long test method with hundreds of records and many different behaviors. Splitting tests by transformation or contract helps pinpoint failures faster.

## 20. Testing Multiple Inputs with pipeInputList

When you need to feed many records into a source topic, `TestInputTopic` provides convenient APIs such as `pipeInputList` and `pipeKeyValueList` depending on the Kafka version.

Example sending a list of key/value pairs:

```java
List<KeyValue<String, String>> records = List.of(
    KeyValue.pair("order-1", "PAID:100"),
    KeyValue.pair("order-2", "PENDING:50"),
    KeyValue.pair("order-3", "PAID:200")
);

input.pipeKeyValueList(records);
```

If a test depends on per-record timestamps, construct input records with explicit timestamps or call `pipeInput` sequentially. Check the API of your Kafka version because list and record overloads may vary across releases.

Avoid oversized batch fixtures unless necessary; small tests make failure output much easier to read.

## 21. Checking the Output Queue Properly

`TestOutputTopic` provides different ways to read output:

| API | When to Use |
|---|---|
| `readKeyValue()` | Read the next single key/value pair |
| `readKeyValuesToList()` | Read all remaining key/value pairs |
| `readValue()` | Read only the value |
| `readValuesToList()` | Read all values |
| `readRecord()` | Read a record including key/value/timestamp/headers |
| `readRecordsToList()` | Read all records |
| `isEmpty()` | Check if the queue is empty |
| `getQueueSize()` | Check the number of pending records |

When testing output order, read the list and assert each element. If a topology has multiple sources/partitions or semantics that do not guarantee global ordering, assert only the ordering actually guaranteed by the contract, typically per key/partition.

Do not assert global order across topics as if Kafka had a single global ordering.

## 22. What TopologyTestDriver Does Not Test

These are important limitations when designing a test strategy:

| Not Fully Tested | Why Integration Tests Are Needed |
|---|---|
| Broker/network | The driver runs in-process and sends no requests to a Kafka broker |
| Real partition assignment | The driver simulates source topics in tests without broker partition metadata |
| Consumer group rebalance | No group coordinator or multiple live runtime members |
| Replication/ISR | No leader/follower replicas or controller quorum |
| ACL/TLS/SASL | No real broker authentication |
| Transaction protocol | Does not verify the transaction coordinator, fencing, or broker `read_committed` |
| Task retry/restart | Does not fully simulate stream thread failures, task migration, or restarts |
| Kafka Connect/Schema Registry | Does not run connector or registry services automatically |
| Disk/state restoration | State store tests do not prove changelog restoration from the broker after node failure |
| Production throughput | Does not reflect network, disk, broker contention, or production concurrency |

`TopologyTestDriver` can verify that topology logic produces expected outputs/errors for given inputs, but it does not replace testing how the Kafka runtime operates that logic in a cluster.

## 23. When to Use TopologyTestDriver vs. a Real Broker?

| Scenario | TopologyTestDriver | Integration Test |
|---|---:|---:|
| Testing filter/map/branch | Very suitable | Can supplement |
| Testing join/window/aggregation | Very suitable | Recommended for critical paths |
| Testing state store queries | Very suitable | Needs restore tests if required |
| Testing pure custom Serdes | Suitable | Real Schema Registry needs integration |
| Testing consumer rebalance | Not suitable | Requires runtime/broker |
| Testing exactly-once transactions | Not sufficient | Requires broker and transaction coordinator |
| Testing ACL/TLS | Not suitable | Requires secured cluster |
| Testing throughput/latency | Not suitable | Requires equivalent benchmark environment |
| Testing broker restart/replication | Not suitable | Requires cluster tests |

An effective CI pipeline typically runs `TopologyTestDriver` during the unit-test stage because it is fast; Kafka integration tests run in a separate stage or nightly depending on cost.

## 24. Common Test-Writing Mistakes

| Error | Cause | Resolution |
|---|---|---|
| Cannot create driver | Missing `application.id`, wrong Serde config, or invalid topology | Check Properties and source/sink configs |
| `NoSuchElementException` when reading output | No record forwarded or test reads too many times | Check filter/branch conditions and output queue |
| Wrong output value | Wrong serializer/deserializer or mapping | Check Serdes at input, source, sink, and output |
| Store does not exist | Wrong store name or topology did not materialize store | Match `Materialized.as` with the getter |
| Window test emits no results | Stream-time has not advanced, window not closed, or caching | Use explicit timestamps and understand emission/cache semantics |
| Late event still accepted | Stream-time has not exceeded grace boundary | Pipe an event with a higher timestamp first to advance stream-time |
| Punctuation does not run | Advanced wrong clock type or insufficient interval | Use record timestamps for stream-time; advance wall-clock for wall-clock |
| Test depends on real clock | Used `Instant.now()` or `Thread.sleep()` | Use fixed timestamps and driver clock |
| Flaky results across runs | Shared driver/store or non-deterministic time | Fresh driver per test, deterministic fixtures |
| Tests pass but production fails | Broker/protocol/rebalance/transactions were not tested | Add integration tests against real Kafka |

### Note on Caching and Emission

Some KTable aggregations buffer or collapse updates due to state store caching and commit intervals. If a test expects every intermediate update, understand the topology's cache/flush semantics and configure the test accordingly. Do not disable caching by default in every test because doing so can make tests behave differently from production; only disable it when the test's goal is to observe individual updates and document why.

## 25. Workflow for Building a Topology Test Suite

1. List source topics, sink topics, Serdes, and state stores.
2. Describe the input/output contract for each transformation.
3. Create a topology factory shared between production and tests.
4. Write happy-path tests for each branch.
5. Write negative tests for invalid/null/tombstone inputs.
6. Write boundary tests for keys, timestamps, windows, and grace periods.
7. Verify state stores after processing records.
8. Verify headers/timestamps if downstream depends on metadata.
9. Test real Serdes and schema boundaries.
10. Add integration tests for brokers, rebalances, transactions, and security.
11. Run tests in CI and keep fixtures deterministic.
12. Re-evaluate coverage whenever the topology changes.

A good test suite protects important business rules. You do not need to assert every internal DSL node; focus on the observable behavior the application guarantees.

## 26. Takeaways

`TopologyTestDriver` lets you run Kafka Streams topologies synchronously in memory without a broker. Use `TestInputTopic` to feed records, `TestOutputTopic` to read outputs, and `getKeyValueStore`/the corresponding store API to inspect state. Timestamps can be controlled directly; stream-time advances with record timestamps, while wall-clock punctuation is controlled with `advanceWallClockTime`.

Use the exact production topology factory in tests, create a fresh driver for each test, use the right Serdes, and use fixed timestamps. Test happy paths, invalid/null/tombstone cases, joins/windows, state stores, timestamps/headers, and punctuation. `TopologyTestDriver` is the unit-testing layer for processing logic; a real broker is still required to test rebalances, replication, transactions, ACLs, TLS, state restoration, and performance.

## References

- [Apache Kafka Streams – Testing](https://kafka.apache.org/documentation/streams/developer-guide/testing/)
- [Apache Kafka Streams – Developer Guide](https://kafka.apache.org/documentation/streams/developer-guide/)
- [Apache Kafka Streams – API Javadocs](https://kafka.apache.org/40/javadoc/org/apache/kafka/streams/TopologyTestDriver.html)
- [Apache Kafka – kafka-streams-test-utils](https://mvnrepository.com/artifact/org.apache.kafka/kafka-streams-test-utils)
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/)
