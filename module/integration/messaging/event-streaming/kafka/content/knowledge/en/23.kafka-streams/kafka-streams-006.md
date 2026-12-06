# Branching, Merging Streams, and Writing to Target Topics

Kafka Streams provides a DSL for building data processing topologies directly inside Java applications. A topology typically reads records from one or more input topics, filters or transforms data, routes records conditionally, combines multiple streams, and writes results to output topics. Three key operations in this pattern are branch, merge, and sink.

Branch splits one stream into multiple branches based on predicates. Merge combines multiple KStreams of matching key/value types into a single KStream. Sink writes the current stream to a Kafka topic. Understanding each operation's exact semantics helps avoid bugs such as records entering unintended branches, confusing merge with join, assuming global ordering, or writing output with incompatible Serdes.

## 1. Role of Branch, Merge, and Sink in a Topology

An order routing pipeline can read the orders.events topic, classify events by type, merge event types needing shared processing, and write to orders.lifecycle:

~~~mermaid
flowchart LR
    A[(orders.events)] --> B[Source KStream]
    B --> C{Branch by event type}
    C -->|CREATED| D[Created stream]
    C -->|CANCELLED| E[Cancelled stream]
    C -->|Other| F[Other stream]
    D --> G[Merge]
    E --> G
    G --> H[Normalize / enrich]
    H --> I[Sink: orders.lifecycle]
    F --> J[Sink: orders.unhandled]
~~~

| Operation | Input | Output | Purpose |
|---|---|---|---|
| branch/split | One KStream | Multiple KStreams | Route records by predicate |
| filter/filterNot | One KStream | One child KStream | Keep records matching condition |
| merge | Two or more KStreams | One KStream | Combine records into a single stream |
| to | One KStream | Kafka topic | Write records to a target topic |

These operations belong to the Kafka Streams DSL. They describe the processing topology; at runtime, Kafka Streams creates the corresponding source, processor, repartition, and sink nodes.

## 2. Creating an Input KStream

KStream is the abstraction for a stream of key/value records. Each record is an event or an update, unlike KTable which represents the latest state by key.

Example event definition:

~~~java
public record OrderEvent(
    String eventId,
    String orderId,
    String customerId,
    String type,
    long amount,
    String currency
) {}
~~~

Create the stream from an input topic:

~~~java
StreamsBuilder builder = new StreamsBuilder();

KStream<String, OrderEvent> orders = builder.stream(
    "orders.events",
    Consumed.with(Serdes.String(), orderEventSerde)
);
~~~

The key is typically orderId or aggregate ID so events for the same order route to the same partition under the current partitioning strategy. The value is the deserialized OrderEvent. If events use Avro or Protobuf, use matching Serdes and ensure schema contracts are compatible with producers.

Input topics should already exist or be provisioned through platform processes. Do not rely on auto topic creation in production because partition counts, replication factors, and retention must be explicitly decided.

## 3. Branch: Routing Records Conditionally

Branch splits an input stream into sub-streams. With the modern Kafka Streams DSL API, use split() combined with branch() and defaultBranch(). Predicates are evaluated in declaration order; a record goes to the first branch whose predicate returns true. Once matched, the record is not tested against later branches.

Example:

~~~java
Map<String, KStream<String, OrderEvent>> branches = orders
    .split(Named.as("orders-"))
    .branch(
        (key, event) -> event != null
            && "CREATED".equals(event.type()),
        Branched.as("created")
    )
    .branch(
        (key, event) -> event != null
            && "CANCELLED".equals(event.type()),
        Branched.as("cancelled")
    )
    .defaultBranch(Branched.as("other"));
~~~

With prefix orders- and branch labels created, cancelled, and other, the resulting map contains streams named orders-created, orders-cancelled, and orders-other respectively.

Write each branch to its own topic:

~~~java
branches.get("orders-created").to(
    "orders.created",
    Produced.with(Serdes.String(), orderEventSerde)
);

branches.get("orders-cancelled").to(
    "orders.cancelled",
    Produced.with(Serdes.String(), orderEventSerde)
);

branches.get("orders-other").to(
    "orders.unhandled",
    Produced.with(Serdes.String(), orderEventSerde)
);
~~~

### Predicate Order Affects Results

Suppose there are two predicates:

1. Event has type CREATED.
2. Event has amount greater than 1,000,000.

A CREATED event with amount 2,000,000 enters the CREATED branch if that predicate comes first. It does not also enter the high-amount branch. If business logic requires a record to go to multiple independent outputs, use separate filter/branch paths or explicit fan-out rather than relying on split semantics.

### defaultBranch and Unmatched Records

If defaultBranch is omitted, records matching no predicate do not appear in any generated branch. This may be intentional, or it may silently drop data out of the topology without observability.

In critical pipelines, include a default branch to write unrecognized events to a quarantine/unhandled topic or emit metrics. Do not automatically treat unknown events as bad data; they may be new event types currently rolling out.

### Predicates Must Be Safe and Deterministic

- Check for null before reading fields if topics may contain tombstones or null values.
- Do not call databases/HTTP services inside predicates.
- Do not trigger side effects inside predicates.
- Do not use current wall-clock time or random values for routing if reproducibility is needed.
- Keep conditions simple and unit-test boundary values and unknown enums.

Branching is topology routing, not a mechanism for calling external services.

## 4. How split/branch Differs from filter

Filter retains records satisfying a predicate in a single stream. Split/branch creates multiple sub-streams evaluated in predicate order.

~~~java
KStream<String, OrderEvent> highValueOrders =
    orders.filter((key, event) ->
        event != null && event.amount() >= 1_000_000);

KStream<String, OrderEvent> regularOrders =
    orders.filter((key, event) ->
        event != null && event.amount() < 1_000_000);
~~~

The example above creates two separate topology paths. The same input stream can be referenced multiple times; Kafka Streams builds the appropriate processing graph. Filter fits when you only need a subset. Split fits when classifying into mutually exclusive branches and managing them as a map.

In Kafka Streams 2.8 and later, the split/Branched API provides clean branch naming. The older branch() method on KStream is deprecated in modern versions; when writing new topologies, prefer split().branch().defaultBranch() and check your project's library version.

## 5. Merge: Combining Multiple KStreams

Merge combines records from two KStreams into one KStream. For instance, if the created-orders stream and cancelled-orders stream share the same key/value types, they can be merged for shared downstream processing:

~~~java
KStream<String, OrderEvent> created =
    builder.stream(
        "orders.created",
        Consumed.with(Serdes.String(), orderEventSerde)
    );

KStream<String, OrderEvent> cancelled =
    builder.stream(
        "orders.cancelled",
        Consumed.with(Serdes.String(), orderEventSerde)
    );

KStream<String, OrderEvent> lifecycle =
    created.merge(cancelled);

lifecycle.to(
    "orders.lifecycle",
    Produced.with(Serdes.String(), orderEventSerde)
);
~~~

Merge preserves record keys/values and feeds records from the input streams into the same downstream path. It does not join two records with the same key, deduplicate records, or sort records by timestamp.

### Merge Is Not a Join

| Characteristic | merge | join |
|---|---|---|
| Purpose | Combines records into one stream | Combines related data from two streams/tables |
| Needs matching keys? | Streams need compatible key types; key values do not have to match | Typically requires keys to pair records |
| Waits for other input? | No | May require windows or state depending on join type |
| Output creation | Each input record continues through the merged stream | Output is created from paired/matched records per join semantics |
| Deduplication | No | Does not automatically deduplicate by business ID |

If you need to combine customer details with orders by customerId, consider KStream-KStream, KStream-KTable, or KTable-KTable joins. Merge is only appropriate when two streams are sources of records sharing downstream schema/processing meaning.

## 6. Merge Does Not Create Global Ordering

Kafka guarantees order within a single partition. Merge does not establish overall ordering across input topics or partitions.

Example:

- Topic orders.created has record A at 10:00.
- Topic orders.cancelled has record B at 10:01.
- The two topics have different partitions and consumer tasks.

KStream.merge() does not promise output ordered by timestamp A then B. Observed order depends on poll schedules, partition assignment, task scheduling, and processing speeds. Do not use merge to build a global timeline.

If business logic needs ordering per orderId:

- Use orderId as the key on all related sources.
- Ensure compatible partitioning strategies.
- Use a business sequence/version to detect stale or missing events.
- If events arrive from multiple topics, design downstream to handle events by version rather than arrival timestamp.

If transactional or global event-time ordering is required, design buffering/watermarking or a single event source serialized per aggregate. Plain merge does not provide that.

## 7. Keys, Partitions, and Repartitioning After Merge

Merge does not alter keys and does not guarantee that records with the same key from two streams land on the same partition. If two input topics were created with different partition counts or partitioners, records with identical keys may reside on different partition indices.

This matters especially when merge is followed by stateful operations such as groupByKey, aggregate, count, or join. Kafka Streams needs records with the same key to be processed by the same task/store partition. Some key-based operations automatically generate internal repartition topics; applications can also request repartitioning explicitly.

Example changing key to customerId then grouping by customer:

~~~java
KStream<String, OrderEvent> byCustomer = lifecycle
    .selectKey((orderId, event) -> event.customerId())
    .repartition(
        Repartitioned.with(
            Serdes.String(),
            orderEventSerde
        ).withName("orders-by-customer")
    );
~~~

This snippet assumes OrderEvent has customerId. Repartition writes records through an internal topic to redistribute by the new key. This consumes network, disk, and serialization resources; only do it when downstream semantics need the new key or the DSL requires repartitioning for stateful operations.

### When Is Repartitioning Needed?

| Scenario | Consider Repartitioning? |
|---|---|
| Merge then sink directly without changing keys | Usually not needed |
| Merge streams with identical key semantics and partitioning | Can process directly; still inspect topology |
| selectKey/groupBy on a new key | Repartition needed before stateful aggregation/join if key distribution is not guaranteed |
| Source topic partition count changed | Re-evaluate key-to-partition mapping and ordering |
| Two sources use different partitioners | Check before key-based stateful operations |

Do not treat increasing partition counts or changing partitioners as a harmless tuning tweak. Changes can route new records for the same key to different partitions, affecting ordering and state.

## 8. Writing a Stream to an Output Topic with to()

to() is a sink operation in the KStream DSL. It writes the stream's keys/values to a target topic using serializers specified via Produced or default configuration.

~~~java
lifecycle.to(
    "orders.lifecycle",
    Produced.with(
        Serdes.String(),
        orderEventSerde
    )
);
~~~

One stream can be written to multiple topics by attaching multiple sink paths. If different transformations are needed per output, create separate paths via filter/map/branch and call to() on each path.

~~~java
KStream<String, OrderEvent> normalized =
    lifecycle.mapValues(this::normalize);

normalized.to(
    "orders.lifecycle",
    Produced.with(Serdes.String(), orderEventSerde)
);

normalized.filter((key, event) -> event.amount() > 0)
    .to(
        "orders.validated",
        Produced.with(Serdes.String(), orderEventSerde)
    );
~~~

In this example, two sinks receive intentional paths. A record can be written to both outputs because the topology has two branches consuming the same normalized stream.

### Choosing Key and Value Serdes

A Serde pairs a serializer and deserializer. Output Serdes must be compatible with the format expected by target consumers:

- String keys use Serdes.String().
- JSON can use a custom JSON Serde or matching serializer.
- Avro/Protobuf use Serdes integrated with Schema Registry as configured.
- Byte arrays use Serdes.ByteArray() when payloads are already encoded as bytes.

If output key/value Serdes are wrong, failures can occur when serializing records at the sink. Test with a real consumer or TopologyTestDriver using exact Serdes.

### Target Topics and Partition Counts

Output topics should be pre-created with:

- Partition counts suited to throughput and downstream parallelism.
- Replication factors suited to durability.
- Cleanup policies matching usage: delete for event history or compact for latest state per key.
- Defined retention, ACLs, and schema compatibility.

Kafka Streams should not be relied upon to design all topic policies itself. Provisioning topics via Kafka Admin/CI/CD maintains configuration control. Auto topic creation can create topics with unsuitable default partitions/replication.

## 9. Complete Example: Branch, Merge, and Sink

Example routing CREATED and CANCELLED to separate topics, then merging those two branches to write a lifecycle topic. Other events go to an unhandled topic:

~~~java
public class OrderRoutingTopology {

    public static Topology build(
            Serde<OrderEvent> orderEventSerde) {

        StreamsBuilder builder = new StreamsBuilder();

        KStream<String, OrderEvent> source = builder.stream(
            "orders.events",
            Consumed.with(Serdes.String(), orderEventSerde)
        );

        Map<String, KStream<String, OrderEvent>> branches =
            source.split(Named.as("orders-"))
                .branch(
                    (key, event) -> event != null
                        && "CREATED".equals(event.type()),
                    Branched.as("created")
                )
                .branch(
                    (key, event) -> event != null
                        && "CANCELLED".equals(event.type()),
                    Branched.as("cancelled")
                )
                .defaultBranch(Branched.as("other"));

        KStream<String, OrderEvent> created =
            branches.get("orders-created");
        KStream<String, OrderEvent> cancelled =
            branches.get("orders-cancelled");
        KStream<String, OrderEvent> other =
            branches.get("orders-other");

        created.to(
            "orders.created",
            Produced.with(Serdes.String(), orderEventSerde)
        );

        cancelled.to(
            "orders.cancelled",
            Produced.with(Serdes.String(), orderEventSerde)
        );

        other.to(
            "orders.unhandled",
            Produced.with(Serdes.String(), orderEventSerde)
        );

        created.merge(cancelled)
            .to(
                "orders.lifecycle",
                Produced.with(Serdes.String(), orderEventSerde)
            );

        return builder.build();
    }
}
~~~

This topology writes to four sink topics:

| Output Topic | Content |
|---|---|
| orders.created | CREATED events |
| orders.cancelled | CANCELLED events |
| orders.unhandled | Events matching neither predicate |
| orders.lifecycle | Merged CREATED and CANCELLED |

A CREATED event is written to both orders.created and orders.lifecycle. This is intentional fan-out: branch streams can connect to multiple downstream nodes. It is not a retry duplicate.

## 10. Naming Topology Nodes and Observing Processors

Named.as() and Branched.as() make topologies easier to read and reduce cryptic auto-generated node names. Sinks can be named with Produced.withName() if supported by your API version.

~~~java
created.to(
    "orders.created",
    Produced.with(
        Serdes.String(),
        orderEventSerde
    ).withName("orders-created-sink")
);
~~~

After building the topology, print its description:

~~~java
Topology topology = OrderRoutingTopology.build(orderEventSerde);
System.out.println(topology.describe());
~~~

The topology description lets you inspect source, processor, repartition, and sink nodes. In production, store or log the topology description at startup to aid comparison across code changes.

## 11. Spring Boot Integration with Kafka Streams

Spring Kafka supports Kafka Streams via StreamsBuilderFactoryBean and the @EnableKafkaStreams annotation. Spring Boot can configure bootstrap servers and application ID via properties.

Example:

~~~yaml
spring:
  kafka:
    bootstrap-servers: kafka-1:9092,kafka-2:9092
    streams:
      application-id: order-routing-service
      properties:
        processing.guarantee: exactly_once_v2
        default.key.serde: org.apache.kafka.common.serialization.Serdes$StringSerde
~~~

Declaring a topology bean:

~~~java
@Configuration
@EnableKafkaStreams
public class OrderStreamsConfiguration {

    @Bean
    KStream<String, OrderEvent> orderRoutingStream(
            StreamsBuilder builder,
            Serde<OrderEvent> orderEventSerde) {

        KStream<String, OrderEvent> orders = builder.stream(
            "orders.events",
            Consumed.with(Serdes.String(), orderEventSerde)
        );

        Map<String, KStream<String, OrderEvent>> branches =
            orders.split(Named.as("orders-"))
                .branch(
                    (key, event) -> event != null
                        && "CREATED".equals(event.type()),
                    Branched.as("created")
                )
                .branch(
                    (key, event) -> event != null
                        && "CANCELLED".equals(event.type()),
                    Branched.as("cancelled")
                )
                .defaultBranch(Branched.as("other"));

        branches.get("orders-created").merge(
            branches.get("orders-cancelled")
        ).to(
            "orders.lifecycle",
            Produced.with(Serdes.String(), orderEventSerde)
        );

        branches.get("orders-other").to(
            "orders.unhandled",
            Produced.with(Serdes.String(), orderEventSerde)
        );

        return orders;
    }
}
~~~

This configuration example focuses on topology declaration; bean return types and stream exposure can vary by application structure. Do not declare two overlapping topologies under the same application ID. When using Spring Boot, verify compatible kafka-streams and spring-kafka versions.

A Kafka Streams application ID acts as both the application identifier, consumer group ID, and prefix for internal resources. Each independent logical topology needs its own application ID; instances of the same topology share an application ID to split tasks.

## 12. Processing Guarantees and Output Writes

Branch, merge, and sink can all run under default at-least-once or exactly-once processing guarantees depending on Kafka Streams configuration.

~~~properties
processing.guarantee=exactly_once_v2
~~~

Exactly-once v2 uses Kafka transactions to combine output records, state store changelogs, and input offsets within Kafka Streams' scope. It does not automatically protect databases or HTTP APIs called from custom processors. Avoid external side effects inside predicates/mappers/processors unless separate idempotency or outbox boundaries exist.

For exactly-once to work, the cluster needs suitable replication and transaction settings, including replication factor for internal topics. Check broker version, min.insync.replicas, and transactional write capability. If a transaction aborts, downstream consumers using read_committed see only committed outputs.

Branch/merge do not create exactly-once themselves. The guarantee comes from Kafka Streams processing configuration and how the application handles side effects.

## 13. Handling Deserialization Errors and Invalid Records

Branch only runs after records have been deserialized into keys/values. If the deserializer fails, predicates never receive the event to classify. Configure an appropriate DeserializationExceptionHandler and a quarantine/DLQ strategy per your Kafka Streams version.

Cases to separate:

| Case | How to Handle |
|---|---|
| Unparseable payload | Deserialization exception handler or raw-byte ingress topic |
| Parseable event missing required fields | Validation branch or side output/quarantine |
| Unknown event type | Default branch and metrics/schema rollout |
| Business rule violation | Reject/quarantine branch with reason code |
| Transient downstream failure | Retry/backoff or pause/backpressure per topology design |

Do not dump all unrecognized events into one branch and ignore them. Record reasons, source topic/partition/offset, event ID, and schema version if present for investigation.

If LogAndContinueExceptionHandler is configured, records failing deserialization may be skipped from the topology after logging; this option can lose processing for bad records. Use it only when malformed data is acceptable to skip or raw payloads are already captured separately. For critical data, consider handlers routing errors to a recovery stream or ingesting raw bytes before parsing.

## 14. Branching with Tombstones and Null Values

With compacted topics, records having a key and a null value may be tombstones. If a predicate calls event.type() without null checks, the topology can throw a NullPointerException.

~~~java
KStream<String, OrderEvent> nonNullEvents =
    orders.filter((key, event) -> event != null);

KStream<String, OrderEvent> nullValues =
    orders.filter((key, event) -> event == null);
~~~

If tombstones represent state deletions, do not filter them out before state processing. For example, KTable materialization has dedicated semantics for null values; in KStream, tombstones are simply null-value records and logic must decide explicitly.

If routing nulls to quarantine, make sure output Serdes accept null values and keys remain preserved so downstream knows which entity was deleted.

## 15. Partitioning and Output Topics

Sink topics have their own partition counts. Kafka Streams producers write records using keys and the output topic's partitioner. If the key is non-null, the partition is typically determined from serialized key bytes and partition count; if the key is null, the partitioner selects a partition by another mechanism.

To preserve per-aggregate ordering:

- Keep keys stable from source to sink if the key is an aggregate ID.
- When changing keys, understand that repartitioning may change partitions.
- Do not expect merge to preserve global order.
- Pre-create output topics with suitable partition counts aligned with downstream.
- If multiple input topics share an entity with differing keys/partitioning, normalize before stateful operations.

Increasing partition count can change key-to-partition mapping for new records. This can place older and newer events for the same key in different partitions. Plan a migration if key-based ordering is a business invariant.

## 16. Topic Names and ACLs for Kafka Streams

Kafka Streams needs permissions to read input topics, write output topics, and manage internal topics scoped by application ID. Internal topics can include repartition topics and changelog topics for state stores.

| Resource | Typically Required Permissions |
|---|---|
| Input topic | READ and DESCRIBE |
| Output topic | WRITE and DESCRIBE |
| Consumer group by application.id | READ |
| Internal repartition topic | READ/WRITE and DESCRIBE |
| Internal changelog topic | READ/WRITE and DESCRIBE |
| Cluster | Required metadata/transaction permissions per configuration and version |

Do not grant cluster-wide admin rights to a Streams application just to write to sink topics. Use ACLs prefixed by application ID for internal topics and specific permissions for input/output topics.

If using exactly_once_v2, transactional producers need matching transactional ID permissions and cluster-level idempotent write permissions per your Kafka version's ACL policy. Check authorization errors in broker logs to grant exact resource/operation rights.

## 17. Testing Branch, Merge, and Sink with TopologyTestDriver

TopologyTestDriver lets you test the DSL without a real broker. Tests can create input topics, pipe records, read output topics, and verify routing.

~~~java
Properties props = new Properties();
props.put(StreamsConfig.APPLICATION_ID_CONFIG, "orders-routing-test");
props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "dummy:9092");

Topology topology = OrderRoutingTopology.build(orderEventSerde);

try (TopologyTestDriver driver =
         new TopologyTestDriver(topology, props)) {

    TestInputTopic<String, OrderEvent> input =
        driver.createInputTopic(
            "orders.events",
            Serdes.String().serializer(),
            orderEventSerde.serializer()
        );

    TestOutputTopic<String, OrderEvent> created =
        driver.createOutputTopic(
            "orders.created",
            Serdes.String().deserializer(),
            orderEventSerde.deserializer()
        );

    input.pipeInput(
        "order-1",
        new OrderEvent(
            "evt-1", "order-1", "customer-1", "CREATED", 100_000, "VND")
    );

    assertEquals("order-1", created.readKeyValue().key);
}
~~~

This example assumes orderEventSerde and JUnit are configured. You should test:

- Each event type enters only the first matching branch.
- Unmatched events enter the default branch.
- Nulls/tombstones are handled properly.
- Merge forwards records from both inputs to output.
- Merge neither drops nor deduplicates records.
- Output keys/values serialize properly.
- Repartitioning after key changes yields accurate aggregations.
- Unknown event types are observed or quarantined.

TopologyTestDriver verifies topology logic in-process. Integration tests with a Kafka broker are still needed to verify ACLs, topic configs, Serde/schema registry, transactions, and real rebalances.

## 18. Monitoring and Troubleshooting

Key signals:

| Signal | What to Observe |
|---|---|
| Input records per topic/partition | Whether sources emit data evenly |
| Branch count per branch | Whether predicates classify properly and if default branch spikes unexpectedly |
| Unhandled/quarantine rate | Whether unknown event types/schemas or bad data are increasing |
| Output throughput | Whether sinks write expected volume |
| Consumer lag / application lag | Whether the Streams application is falling behind |
| Repartition topic traffic | Whether key changes cause heavy network/disk overhead |
| Serialization errors | Whether Serdes match input/output schemas |
| Task/stream thread state | Whether any thread or task has died |
| Transaction abort rate | Whether exactly-once transactions fail or time out |
| Output partition skew | Whether one key/partition creates a hot spot |

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No records in output | Predicate mismatch, missing default branch, or wrong sink topic | Check branch counts and topology description |
| Event routed to unexpected branch | Broad predicate precedes specific predicate | Reorder predicates and add overlap tests |
| Same event appears in multiple topics | Multiple sink paths / fan-out | Confirm whether intentional or misconfigured |
| Merged output not ordered by timestamp | Merge does not guarantee global order | Use sequence/event-time strategy if needed |
| State aggregation wrong after merge | Inconsistent keys/partitioning | Re-key/repartition and inspect topology |
| Sink serialization failure | Output Serde or schema incompatible | Check Produced Serde and registry |
| Tasks restarting repeatedly | Deserialization, processor exception, broker or transaction error | Check Streams logs, handlers, and broker authorization |
| Default branch spiking | Producer emitting new event type or schema rollout | Check producer version and contract |

## 19. Practice Lab: Routing and Merging Order Events

Create three input topics or a single orders.events topic containing CREATED, CANCELLED, and UPDATED event types.

1. Build a topology reading orders.events with String key and OrderEvent value Serdes.
2. Use split/branch to separate CREATED, CANCELLED, and default.
3. Write each branch to its own topic and verify outputs.
4. Merge CREATED and CANCELLED via merge and write orders.lifecycle.
5. Send an UPDATED event and confirm it goes only to the default topic.
6. Reorder predicates so an event matches two conditions; verify the first branch wins.
7. Create two input KStreams of the same type and merge them; check records from both sources.
8. Send two records with the same key from two topics and observe merge neither joins nor sorts by timestamp.
9. selectKey to customerId, repartition, then groupByKey/count; verify per-customer aggregation.
10. Test null values/tombstones and unknown event types.
11. Use TopologyTestDriver to verify output keys/values and the default branch.
12. Run integration tests against a broker to verify ACLs, output partitioning, and processing guarantees.

Experiment only in a lab environment. Do not alter partition counts or ACLs on production topics during the lab.

## 20. Topology Design Checklist

- Identify event types and conditions for each branch.
- Order predicates from specific to general.
- Include a default branch or intentionally drop unmatched records.
- Handle nulls/tombstones before reading fields.
- Keep external side effects out of predicates and mappers.
- Use merge only when streams have compatible key/value semantics.
- Do not confuse merge with join or deduplication.
- Do not assume merge creates global ordering.
- Keep keys aligned with aggregates if ordering is needed.
- Repartition after changing keys before stateful operations unless partitioning is already guaranteed.
- Choose output topics, partition counts, replication, retention, and cleanup policies before deployment.
- Configure Produced Serdes matching the sink schema.
- Grant dedicated ACLs for input, output, and internal topics.
- Choose a suitable processing guarantee and understand transaction boundaries.
- Test branch overlap, default branch, merge, nulls, Serdes, and repartitioning.
- Monitor branch distributions, sink throughput, lag, and transaction errors.

## 21. Common Misconceptions

- **Branch sends a record to all matching branches:** split/branch evaluates in order and puts the record into the first matching branch.
- **Default branch is unnecessary:** unmatched records can disappear from output paths.
- **Merge is a join:** merge only combines streams; it does not pair records by key.
- **Merge automatically deduplicates:** duplicate records from two sources can still appear multiple times.
- **Merge sorts by timestamp:** there is no global ordering across input partitions/topics.
- **Two streams with the same key always share partitions:** partitioners and partition counts may differ.
- **Changing keys has no effect on state:** stateful operations require repartitioning by the new key.
- **to() auto-creates properly configured topics:** topics should be provisioned with suitable partitions/replication/retention.
- **Any output Serde works:** sink serializers must match the format expected downstream.
- **Exactly-once includes HTTP/database side effects:** Kafka Streams guarantees cover Kafka operations within the transaction boundary only.
- **Branch handles deserialization exceptions:** deserialization errors happen before predicates receive typed records.

Branch, merge, and sink are foundational building blocks for routing topologies in Kafka Streams. Branch classifies records using ordered predicates; merge combines multiple streams without joining, deduplicating, or global sorting; to writes records to output topics with chosen key/value Serdes and topic policies. When combining them, preserve key, partition, ordering, null/tombstone, and processing guarantee semantics so pipelines remain testable and operationally stable.
