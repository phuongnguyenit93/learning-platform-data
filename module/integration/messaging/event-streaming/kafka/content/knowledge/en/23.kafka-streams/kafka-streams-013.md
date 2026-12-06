# processing.guarantee and the Scope of exactly_once_v2

Kafka Streams reads records from Kafka, processes them through a topology, and writes results back to Kafka. One application may update a state store, write to an output topic, and save input read progress simultaneously. If a process stops mid-way through these steps, the system must know what was committed to avoid data loss or duplicate results.

The `processing.guarantee` property determines Kafka Streams' processing guarantee level. The two key choices are `at_least_once` and `exactly_once_v2`. With `exactly_once_v2`, Kafka Streams uses Kafka transactions to coordinate output records, input consumption progress, and state store changelog updates within the same commit boundary.

This guarantee is scoped to Kafka. It does not automatically cover databases, HTTP APIs, email, filesystems, or side effects outside the topology.

## 1. Why Are Processing Guarantees Needed?

Suppose a topology reads events from topic `orders`, computes loyalty points, and writes results to `customer-scores`.

One processing cycle may involve:

1. Reading a record from an input partition.
2. Updating a state store.
3. Sending output records to an output topic.
4. Writing a changelog to recover the state store.
5. Committing the input offset.

If the application crashes after step 3 but before step 5, the next startup may re-read the input. Earlier output may already have been written, causing duplicate results.

If offsets are committed before outputs are written, the application could skip records upon restart. Processing guarantees govern how Kafka Streams coordinates these steps.

## 2. at_least_once

`at_least_once` is the default processing guarantee in Kafka Streams. The application processes records and writes outputs, then commits offsets periodically. These operations are not grouped into a single Kafka transaction.

If a process crashes after writing output yet before committing input offsets, records can be re-read and outputs can appear again.

~~~mermaid
sequenceDiagram
    participant S as Kafka Streams
    participant I as Input topic
    participant O as Output topic
    participant G as Consumer group offsets

    S->>I: Read record at offset 100
    S->>O: Write transformed output
    Note over S,O: Output already written
    S-xG: Crash before committing offset
    S->>I: Restart and re-read offset 100
    S->>O: Write output again
    S->>G: Commit offset after processing
~~~

Characteristics:

- Simpler and typically carries lower overhead than transactional processing.
- Can emit duplicate outputs when a process restarts or fails between output emission and offset commit.
- Downstream consumers should be idempotent if duplicates impact business logic.
- State stores and changelogs are still managed by Kafka Streams, though without atomic commits shared with input offsets and outputs like EOS.

At-least-once can be a reasonable choice if duplicates are acceptable or downstream already implements deduplication. Do not interpret at-least-once as guaranteeing zero data loss under every configuration; durability also depends on producers, brokers, replication, and application error handling.

## 3. What Is exactly_once_v2?

`exactly_once_v2` is Kafka Streams' second-generation exactly-once semantics mode. The framework uses Kafka transactions to commit related Kafka outcomes for a unit of processing together.

Within one transaction, Kafka Streams coordinates:

- Output records written to destination topics.
- Records written to repartition topics if the topology requires repartitioning.
- Changelog records for state stores.
- Input offsets representing processed progress.

When the transaction commits, outputs and offsets commit together. When a transaction aborts, transactional outputs are invisible to `read_committed` consumers and the transaction's input offsets do not advance.

~~~mermaid
sequenceDiagram
    participant S as Kafka Streams
    participant I as Input topic
    participant T as Transaction coordinator
    participant O as Output topic
    participant C as State changelog
    participant G as Group coordinator

    S->>I: Read input records
    S->>T: Begin transaction
    S->>O: Produce output records
    S->>C: Produce state changelog records
    S->>G: Add consumed offsets to transaction
    S->>T: Commit transaction
    T-->>S: Transaction committed
    Note over O,G: Output, changelog, and offsets committed together
~~~

If the process crashes before commit completes, the transaction aborts or is cleaned up by the coordinator per transaction timeout/recovery. Uncommitted input offsets allow reprocessing. Consumers using `read_committed` observe only outputs belonging to committed transactions.

### 3.1. How Does v2 Differ Operationally?

EOS v2 simplifies how Kafka Streams coordinates transactions compared to the first-generation exactly-once mechanism, lowering per-task producer and transaction management overhead. Applications do not manually manage transactional producers per record; Kafka Streams orchestrates producers, transactions, and offsets.

EOS v2 was introduced in Kafka 2.5. You need a Kafka Streams client supporting `exactly_once_v2` and brokers supporting the corresponding protocol (Kafka 2.5 or newer as the baseline). When using mixed distributions or versions, consult the compatibility matrix before enabling this mode.

Use the configuration constants provided by Kafka Streams instead of risking typos:

~~~java
props.put(
    StreamsConfig.PROCESSING_GUARANTEE_CONFIG,
    StreamsConfig.EXACTLY_ONCE_V2
);
~~~

Do not confuse `exactly_once_v2` with simple Kafka producer idempotence. Producer idempotence prevents duplicates from producer-layer retries within a producer session/sequence; EOS v2 additionally coordinates outputs, state changelogs, and input offsets.

## 4. Comparing at_least_once and exactly_once_v2

| Criterion | at_least_once | exactly_once_v2 |
|---|---|---|
| Output and input offset atomicity | No | Yes, inside a Kafka transaction |
| Duplicate output after crash at commit boundary | Possible | Not visible as committed output to `read_committed` consumers |
| State changelog and input offset in same transaction | No | Yes |
| Transaction coordinator | Not needed per processing commit | Required |
| Latency/throughput overhead | Typically lower | Adds transaction overhead |
| Configuration | Default or set explicitly | Set `processing.guarantee` |
| Side effects outside Kafka | Not covered | Not covered |
| Downstream consumers | Can use `read_uncommitted` if transaction isolation isn't needed | Require `read_committed` to see only committed outputs |

Exactly-once does not mean business code runs strictly once in memory. After a crash, Kafka Streams may re-execute processing steps. What is guaranteed is that committed Kafka outputs and progress do not produce two committed outcomes for the same input processing within the topology's scope.

## 5. What Does the Scope of exactly_once_v2 Cover?

### 5.1. Covered Inside a Kafka Streams Topology

For a topology configured with EOS v2, transactions cover Kafka operations managed by the framework, notably:

- Consuming offsets from input topics.
- Producing records to output topics.
- Producing records to repartition topics.
- Producing changelog records for state stores.
- Committing input offsets together with output transactions.

State stores can use RocksDB or in-memory stores. For logged persistent state stores, Kafka Streams uses changelogs to restore state after tasks move workers or processes restart. EOS ensures changelog updates commit together with corresponding input progress and outputs.

### 5.2. Does Not Cover Side Effects Outside Kafka

Kafka transactions do not automatically cover:

- Writing to PostgreSQL, MySQL, or SQL Server.
- Calling REST/gRPC services.
- Sending emails or SMS.
- Writing files or object storage.
- Calling payment gateways.
- Writing to caches or external systems not participating in Kafka transactions.

Example:

~~~java
stream.mapValues(order -> {
    paymentClient.charge(order); // HTTP side effect
    return calculateResult(order);
}).to("payment-results");
~~~

If the payment API succeeds in charging yet the Kafka transaction aborts, Kafka Streams can reprocess the input and invoke the payment API a second time. Exactly-once v2 cannot roll back that charge.

For external side effects, design idempotency keys, inbox/outbox patterns, transactional integrations, or appropriate saga/compensation flows.

## 6. Consumers Need isolation.level=read_committed

Transactional outputs can exist in uncommitted or aborted states. Consumers using `read_uncommitted` can observe transactional records before transaction completion, including records from transactions that later abort.

Downstream consumers that must read only committed data should configure:

~~~properties
isolation.level=read_committed
~~~

Kafka Streams configures appropriate isolation automatically for internal consumers under EOS. For external Kafka consumers reading the topology's output topics, set `isolation.level=read_committed` explicitly.

Java example:

~~~java
Properties consumerProps = new Properties();
consumerProps.put(
    ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
    "localhost:9092"
);
consumerProps.put(
    ConsumerConfig.GROUP_ID_CONFIG,
    "score-reporting"
);
consumerProps.put(
    ConsumerConfig.ISOLATION_LEVEL_CONFIG,
    "read_committed"
);
~~~

`read_committed` returns only records from committed transactions and non-transactional records. It may have to wait for the Last Stable Offset (LSO) if an open transaction sits ahead. Therefore, transactions left open too long can stall downstream consumer visibility even after records were produced.

## 7. Configuring exactly_once_v2 in Java

Example Kafka Streams configuration:

~~~java
import java.util.Properties;

import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.KafkaStreams;
import org.apache.kafka.streams.StreamsConfig;
import org.apache.kafka.streams.StreamsBuilder;
import org.apache.kafka.streams.kstream.Consumed;
import org.apache.kafka.streams.kstream.Produced;

Properties props = new Properties();

props.put(
    StreamsConfig.APPLICATION_ID_CONFIG,
    "order-enrichment-v1"
);
props.put(
    StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
    "localhost:9092"
);
props.put(
    StreamsConfig.DEFAULT_KEY_SERDE_CLASS_CONFIG,
    Serdes.String().getClass().getName()
);
props.put(
    StreamsConfig.DEFAULT_VALUE_SERDE_CLASS_CONFIG,
    Serdes.String().getClass().getName()
);
props.put(
    StreamsConfig.PROCESSING_GUARANTEE_CONFIG,
    StreamsConfig.EXACTLY_ONCE_V2
);
props.put(StreamsConfig.REPLICATION_FACTOR_CONFIG, 3);
props.put(StreamsConfig.COMMIT_INTERVAL_MS_CONFIG, 100);
props.put(
    StreamsConfig.producerPrefix(ProducerConfig.TRANSACTION_TIMEOUT_CONFIG),
    60000
);

StreamsBuilder builder = new StreamsBuilder();

builder.stream(
        "orders",
        Consumed.with(Serdes.String(), Serdes.String())
    )
    .filter((key, value) -> value != null)
    .mapValues(value -> value.toUpperCase())
    .to(
        "orders-normalized",
        Produced.with(Serdes.String(), Serdes.String())
    );

KafkaStreams streams = new KafkaStreams(builder.build(), props);

Runtime.getRuntime().addShutdownHook(
    new Thread(streams::close)
);

streams.start();
~~~

Notable settings:

- `application.id` identifies the logical Kafka Streams application and contributes to consumer group and internal topic names.
- `processing.guarantee` selects the processing guarantee level.
- `replication.factor` sets the replication factor for internal topics created by Streams.
- `commit.interval.ms` controls the commit/checkpoint interval; under EOS v2, transaction commits normally tie to this interval.
- `producer.transaction.timeout.ms` configures internal producer transaction timeout using Streams' prefix convention.

Timeout and commit interval values here are for lab use. Tune them according to processing times, throughput, and broker settings.

### 7.1. Configuring with Spring Boot

With Spring Boot Kafka Streams, equivalent properties can be declared:

~~~properties
spring.kafka.streams.application-id=order-enrichment-v1
spring.kafka.bootstrap-servers=localhost:9092
spring.kafka.streams.properties.processing.guarantee=exactly_once_v2
spring.kafka.streams.properties.replication.factor=3
spring.kafka.streams.properties.commit.interval.ms=100
spring.kafka.streams.properties.producer.transaction.timeout.ms=60000
~~~

Property names and binding may depend on Spring Boot/Spring Kafka versions. Verify the actual values bound into StreamsConfig, especially properties carrying the `producer.` prefix.

Do not manually set `transactional.id` for producers inside Kafka Streams as you would with standalone KafkaProducers. The framework manages producer/transaction lifecycles for the topology.

## 8. application.id and Application Lifecycle

`application.id` must remain stable across restarts of the same logical application. Kafka Streams uses this ID to name the consumer group and internal topics.

Example:

~~~properties
application.id=order-enrichment-v1
~~~

Principles:

- Instances of the same Kafka Streams application must share the same `application.id`.
- A separate logical application needs its own `application.id`.
- Changing `application.id` creates a new consumer group/internal topics and generally begins a separate processing lifecycle.
- Do not change `application.id` merely to restart or deploy a new code version if you want to retain existing progress and state.
- When resetting/replaying, follow a controlled reset procedure rather than arbitrarily changing the ID.

If two unrelated applications accidentally share an `application.id`, they can share the same consumer group and internal topic namespace unintentionally.

## 9. Internal Topics and Replication Factor

Kafka Streams can create internal topics for:

- Repartitioning between topology steps.
- State store changelogs.
- Internal data streams required by the topology.

For production, internal topics need an appropriate replication factor, such as 3 when the cluster has enough brokers:

~~~java
props.put(StreamsConfig.REPLICATION_FACTOR_CONFIG, 3);
~~~

Also check:

- Brokers have enough nodes to satisfy the replication factor.
- `min.insync.replicas` matches durability requirements.
- Producer transactions can commit when ISR satisfies policy.
- Internal topics have retention/cleanup policies appropriate to topic type.
- Application principal ACLs allow creating/reading/writing internal topics.

EOS v2 does not replace replication and durability. If an internal topic has only one replica on one broker and that broker loses data, transaction semantics cannot recover lost data. Replication, ISR, and storage configuration are part of reliability design.

## 10. Transaction Timeout and Commit Interval

A Kafka transaction must finish within the timeout limit allowed by brokers. If a transaction stays open too long, the coordinator can abort it.

Distinguish:

| Setting | Meaning |
|---|---|
| `commit.interval.ms` | Interval at which Streams commits progress/transactions under processing rules |
| `producer.transaction.timeout.ms` | Transaction timeout for internal producers |
| Broker `transaction.max.timeout.ms` | Maximum transaction timeout accepted by the broker |
| `max.poll.interval.ms` | Maximum time allowed between consumer polls |
| `request.timeout.ms` | Timeout waiting for a network request |

The transaction timeout must exceed the actual time the topology needs to process and commit, without being raised unboundedly. If the transaction timeout exceeds the broker's maximum limit, producers can be rejected when initializing transactions.

Low commit intervals cut output visibility latency, yet increase transaction count and coordinator overhead. Higher commit intervals improve batching, yet increase visibility latency and the volume of work that may be reprocessed on a crash before commit.

Default commit intervals can differ between at-least-once and EOS v2 as well as across versions. Check the defaults of your exact Kafka Streams release rather than assuming values from another version.

## 11. Performance Trade-Offs of exactly_once_v2

EOS v2 adds transaction overhead, though throughput reduction is not a fixed percentage across workloads. Outcomes depend on:

- Number of input/output partitions.
- Task and stream thread counts.
- Records per transaction.
- Output and changelog sizes.
- Broker load and transaction coordinator capacity.
- Commit interval.
- Network latency and replication factor.
- Per-record processing duration.

Optimization techniques:

1. Measure throughput and p95/p99 latency before enabling EOS.
2. Tune commit interval around latency targets and transaction overhead.
3. Avoid long blocking operations inside processors.
4. Choose appropriate partition counts and stream threads.
5. Ensure internal topics have sensible replication factors.
6. Track transaction aborts, timeouts, and coordinator errors.
7. Do not raise threads/tasks based purely on CPU; check partition parallelism.

Do not disable EOS solely because transactions add overhead. First establish correctness requirements, profile bottlenecks, and optimize topology/batching.

## 12. Exactly-Once Does Not Guarantee Global Ordering

Kafka guarantees order within each partition. EOS v2 does not establish overall ordering across multiple partitions or multiple topics.

If a topology reads multiple partitions and writes outputs, processing order across partitions can vary. To preserve per-entity ordering:

- Use stable keys such as orderId or accountId.
- Ensure events for the same entity route to the same partition.
- Avoid casually expanding partitions if depending on key-to-partition mapping.
- Use sequences or aggregate versions to detect out-of-order events.
- Do not rely on timestamps as sole proof of ordering.

Exactly-once describes atomicity of committed outcomes, not that all events execute in global business order.

## 13. Side Effects Outside Kafka: Use Idempotency or Outbox

If a topology must update a database, several patterns exist:

### 13.1. Write Kafka Output Then Use a Sink Consumer

Kafka Streams writes results to an output topic inside an EOS transaction. A separate consumer reads the output and updates the database using an inbox/idempotency pattern.

~~~mermaid
flowchart LR
    I["Kafka input"] --> S["Kafka Streams<br/>exactly_once_v2"]
    S --> O["Kafka output topic"]
    O --> C["Database sink consumer"]
    C --> D["Database transaction<br/>inbox + side effect"]
~~~

This decouples Kafka EOS from database transactions. The sink consumer still needs to handle duplicates and commit offsets after the database transaction finishes.

### 13.2. Use Idempotency Keys

When calling external APIs, pass event ID as an idempotency key if the API supports it:

~~~java
paymentClient.capture(
    payment.getId(),
    event.eventId()
);
~~~

The target API must store the key and return the same result on retried requests. If the API does not support idempotency, design request state tracking, reconciliation, or compensation.

### 13.3. Outbox in the Database-Owning Service

If a service must update a database and emit events, use a transactional outbox: update data and insert an event inside the same DB transaction; CDC forwards the event to Kafka. Kafka Streams can consume that event and continue processing within the EOS scope.

Never use Kafka Streams EOS to claim an HTTP call or database write executed strictly once.

## 14. Common Transaction Errors and States

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Transaction timeout | Topology takes too long or unsuitable commit interval | Measure processing time, adjust timeout within broker limits |
| Transaction aborted | Process crash, rebalance, fencing, or producer error | Check Streams, broker, and transaction coordinator logs |
| Consumer sees no output | Consumer uses `read_committed` and transaction is uncommitted/aborted | Check transaction state and producer logs |
| Consumer sees aborted records | Consumer is using `read_uncommitted` | Switch to `read_committed` if transactional visibility is needed |
| Streams app fenced | Multiple instances misused application identity or stale instance still alive | Verify `application.id`, lifecycle, and group membership |
| Internal topic cannot be created | Missing ACLs, replication factor exceeds broker count, or broker policy | Check permissions and cluster capacity |
| Sharp throughput drop | Too many small transactions, busy coordinator or broker | Measure commit interval, batch size, and transaction metrics |
| Downstream still has duplicate side effects | Non-Kafka consumer is not idempotent | Use event ID/inbox/idempotency keys |
| Slow state store restore | Large changelog, slow broker/replication | Inspect changelog partitions, restore rate, and local state |

## 15. Testing exactly_once_v2

Useful testing should deliberately trigger crashes at critical boundaries.

| Scenario | How to Test | What to Verify |
|---|---|---|
| Crash before producing output | Stop process while processing input | Input is re-read after restart |
| Crash after produce but before commit | Stop process while transaction is open | Old transaction output does not appear under `read_committed` |
| Transaction abort | Inject exception before commit | Transaction outputs and offsets are not committed |
| Restart after commit | Stop process after successful commit | Input does not generate extra committed outputs from re-reading same offset |
| Consumer using `read_uncommitted` | Read topic while transaction is open | May see uncommitted records; used to demonstrate isolation |
| Consumer using `read_committed` | Read same output topic | Sees only records from committed transactions |
| State store restore | Delete local state or run task on a new worker | State restores from committed changelog |
| Broker/leader failure | Stop a broker in test environment | Verify retries, transaction recovery, and durability |
| External API retry | Let API succeed while forcing Streams transaction abort | Confirm idempotency key prevents duplicate side effects |

Do not simply count output records with a `read_uncommitted` consumer. Test using `read_committed`, and verify committed offsets and state stores after restarts.

## 16. Monitoring for EOS v2

Track these metric groups:

- Transaction commit rate.
- Transaction abort rate.
- Transaction duration.
- Transaction timeouts and fencing errors.
- Producer request latency and errors.
- Consumer lag per input partition.
- Output records per second.
- State store/changelog restore latency.
- Rebalances and task migrations.
- Commit interval and processing latency.

Logs should include `application.id`, task/partition, exception type, and transaction errors. Avoid using high-cardinality labels like event ID or customer ID on metrics.

If transaction aborts spike, identify whether the root cause is timeouts, broker/coordinator issues, fencing, or processing exceptions. Do not blindly increase timeouts for every case.

## 17. Checklist for Deploying processing.guarantee

- [ ] Determine whether duplicate outputs are acceptable.
- [ ] Select `at_least_once` or `exactly_once_v2` per business requirements.
- [ ] Ensure compatible Kafka Streams client and broker support for EOS v2.
- [ ] Configure a stable, unique `application.id` per logical application.
- [ ] Configure external topology consumers with `isolation.level=read_committed`.
- [ ] Set production-grade replication factors on internal topics.
- [ ] Configure suitable broker min ISR and durability policies.
- [ ] Keep transaction timeouts within broker limits and sufficient for processing.
- [ ] Tune commit interval for latency/throughput balance.
- [ ] Do not assume Kafka transactions cover databases/APIs/emails.
- [ ] Back external side effects with inbox, outbox, or idempotency keys.
- [ ] Enforce per-entity ordering using Kafka keys and aggregate versions.
- [ ] Test crashes before commit, aborts, restarts, and state restoration.
- [ ] Monitor transaction commits/aborts, timeouts, lag, and task migrations.
- [ ] Verify outputs using a `read_committed` consumer.

`processing.guarantee` determines how Kafka Streams processes and commits progress. `at_least_once` is simpler yet can emit duplicate outputs if a crash occurs between writing outputs and committing offsets. `exactly_once_v2` uses Kafka transactions to coordinate outputs, state changelogs, and input offsets so only committed results are observed as a consistent unit. This guarantee stops at Kafka's boundary; databases, APIs, and external side effects still require dedicated idempotency or outbox/inbox mechanisms.
