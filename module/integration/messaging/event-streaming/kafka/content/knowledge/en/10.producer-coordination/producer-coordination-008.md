# max.in.flight.requests.per.connection and reordering risks

A Kafka producer can send multiple Produce requests to the same broker before receiving responses for earlier requests. This overlapping send style utilizes the network well and increases throughput, especially when latency between producer and broker is noticeable. The `max.in.flight.requests.per.connection` setting limits the number of unacknowledged requests per broker connection on the producer.

This limit directly affects request pipelining and how the producer handles retries. If the producer allows multiple requests in flight simultaneously, an older request that fails and must be retried may finish after a newer request. When idempotence is not enabled, that can cause records to be written in a different order than the producer originally sent them. With a properly configured idempotent producer, Kafka maintains per-partition ordering during retries and allows up to five in-flight requests per connection.

This lesson belongs to the send coordination section of the KAFKA module. You will learn the in-flight request limit, how retries create reordering risks, idempotence guarantees, performance trade-offs, and how to configure them in Java/Spring Kafka.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain what max.in.flight.requests.per.connection limits and at what scope it applies.
- Distinguish in-flight requests, record batches, and partition counts.
- Describe a scenario where a retry causes an older batch to be written after a newer batch.
- Explain how the idempotent producer uses producer ID, epoch, and sequence numbers to prevent duplicate writes and preserve ordering on retries.
- Choose a max in-flight value suited to idempotence, latency, and throughput.
- Configure the producer in Java and Spring Boot.
- Distinguish per-partition ordering guarantees from topic-wide ordering or business ordering across multiple producers.
- Build ways to verify ordering and diagnose when the producer hits timeouts or retriable errors.

## 2. What is max.in.flight.requests.per.connection?

The Kafka producer does not have to wait for the current request's response before sending the next request. It can send a request to a broker, continue sending other requests over the same connection, and process responses as they return. This technique is called pipelining.

max.in.flight.requests.per.connection sets the limit on requests the producer has sent without yet receiving responses on a single broker connection. Once the limit is reached, the producer must wait for a request to complete before sending another request on that connection.

Distinguish three concepts:

| Concept | Meaning |
|---|---|
| Record | An application event or entry sent by the producer |
| Batch | Group of records for one partition bundled for more efficient sending |
| In-flight request | A protocol request sent over a broker connection awaiting a response |

One Produce request can carry batches for multiple partitions served by that broker. Therefore, max.in.flight.requests.per.connection is not the maximum number of records, not the maximum number of batches per partition, and not the number of partitions the producer can handle.

This setting is scoped **per broker connection**. A producer typically maintains connections to multiple brokers, so the producer's total pending requests across the whole cluster can exceed the configured value. For example, a limit of 5 allows up to five uncompleted requests on the connection to Broker A and simultaneously up to five requests on the connection to Broker B.

~~~mermaid
flowchart TB
    P["Kafka Producer"]
    subgraph A["Connection to Broker A"]
        A1["Request 1<br/>in flight"]
        A2["Request 2<br/>in flight"]
        A3["Request 3<br/>in flight"]
        A4["Request 4<br/>in flight"]
        A5["Request 5<br/>in flight"]
    end
    subgraph B["Connection to Broker B"]
        B1["Request 1<br/>in flight"]
        B2["Request 2<br/>in flight"]
    end
    P --> A
    P --> B
~~~

The diagram illustrates a configuration allowing up to five pending requests per connection. Broker A is using its full limit, while Broker B currently has two requests. The producer can continue sending on another connection if that connection still has capacity.

### 2.1. Why does the producer need overlapping requests?

Suppose a request takes 10 ms to reach the broker and receive a response. If the producer allowed only one pending request, it might wait nearly a full network round trip before sending the next request on that connection. Under heavy load with a fast broker, network wait time can reduce bandwidth utilization and throughput.

Allowing multiple in-flight requests lets the producer hide part of the round-trip time. While an earlier request is being processed by the broker or its response is in transit, the producer can send the next request.

This mechanism is especially helpful when:

- Brokers are distant from the producer or network latency is high.
- The producer has a continuous stream of batches to send.
- The broker can process multiple requests in parallel.
- The application prioritizes throughput while still bounding outstanding requests.

However, a higher in-flight limit also means more unacknowledged outcomes at once. When network or broker errors occur, the producer must manage multiple pending requests, retries, and responses. This is where ordering risk arises if idempotence is disabled.

## 3. Reordering risk during retries

The Kafka producer groups records by partition and sends Produce requests to the partition's leader broker. If the first request encounters a retriable error while a subsequent request has already been sent and succeeded, the write order on the broker can differ from the order the producer originally sent.

Suppose the same partition receives two batches:

- Batch A contains event sequence=100.
- Batch B contains event sequence=101.
- Producer sends A first, then sends B.
- The request containing A encounters a transient error and must retry.
- The request containing B completes before A's retry is accepted by the broker.

In that case, the broker can write B before A if the producer does not use a suitable ordering-preservation mechanism.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker leader
    P->>B: Request A (sequence 100)
    P->>B: Request B (sequence 101)
    B--xP: A hits retriable error / failed response
    B-->>P: B is acknowledged
    P->>B: Retry A
    B-->>P: A is acknowledged
    Note over B: Without idempotence and with multiple in-flight requests,<br/>append order may become B then A
~~~

This scenario illustrates the risk, not something that happens on every retry. Whether reordering happens depends on error type, response timing, how the producer sends batches, and whether the broker already appended the data.

### 3.1. What happens when max in-flight equals 1?

If max.in.flight.requests.per.connection=1, the producer sends one request and waits for it to complete before sending the next request on that connection.

If request A hits a retriable error, the producer handles retrying A first. Only after A completes with a final result does the producer proceed to send request B. This prevents B from overtaking A on that connection in that send sequence.

A limit of 1 is a simple way to protect order even when idempotence is disabled, but it can reduce throughput because overlapping requests can no longer hide round-trip time.

### 3.2. Why does this risk relate to per-partition ordering?

Kafka only guarantees record order within a single partition. If two batches belong to two different partitions, there is no global order between them for max in-flight to preserve.

The risk discussed here concerns consecutive batches for the same partition sent over the connection to the broker serving that partition. When a retry causes an older batch to complete after a newer batch, record order in the partition can differ from the producer's intended order.

If business logic requires events for the same order, account, or device to stay ordered, ensure related events go to the same partition using a stable key. Then configure the producer so retries do not break partition order.

## 4. How does the idempotent producer protect ordering?

Kafka provides the idempotent producer to handle retries more safely. The producer is assigned a producer ID; each partition the producer sends to has sequence numbers identifying batch order. The broker tracks sequence numbers and producer epoch to detect duplicate or out-of-order batches.

When the producer sends a batch and receives no response, it can resend it. If the broker already appended the batch earlier, the sequence number lets the broker recognize the retry as a duplicate send and avoid appending the records a second time. If a newer batch was sent while an earlier batch retried, the broker uses sequence state to validate proper ordering.

Conceptually:

- **Producer ID (PID):** identifies the producer in the Kafka protocol.
- **Producer epoch:** the producer's generation number, helping the broker distinguish active sessions and fence old producers when applicable.
- **Sequence number:** batch sequence number per topic-partition, helping the broker recognize new batches, duplicates, or out-of-order batches.
- **Idempotence:** ensures producer retries do not create duplicate writes within the producer session mechanism and preserves per-partition write order under compatible configuration conditions.

~~~mermaid
flowchart LR
    P["Idempotent producer<br/>PID + epoch + sequence"]
    R["Produce request<br/>Partition P0, sequence N"]
    B["Broker leader"]
    C{"Valid sequence?"}
    W["Append batch to log"]
    D["Recognize retry<br/>already appended"]
    E["Return ACK / result"]

    P --> R --> B --> C
    C -->|New batch in order| W --> E
    C -->|Duplicate already processed| D --> E
~~~

This diagram simplifies how the broker processes sequences. Protocol details include per-partition producer state, epochs, and specific sequence validation rules.

### 4.1. Configuration requirements for idempotence

To enable idempotence, the key requirements for the Kafka producer are:

- acks must be all.
- retries must be greater than 0.
- max.in.flight.requests.per.connection must be less than or equal to 5.

The Kafka client checks compatibility conditions when initializing the producer. If idempotence is enabled but the configuration does not satisfy the requirements, the producer can reject the configuration instead of running with an invalid guarantee.

In modern Kafka producers, idempotence has been enabled by default since Kafka 3.0. However, do not rely solely on defaults if your application needs an explicit ordering contract across multiple client versions. Configure it explicitly and check the exact `kafka-clients` version your application uses.

A max in-flight value of 5 is the maximum supported alongside idempotence. Values greater than 5 are incompatible with the Kafka client's idempotent producer mechanism. Smaller values, such as 1 or 2, remain valid but reduce pipelining.

### 4.2. Idempotence is not end-to-end exactly-once for the entire business process

The idempotent producer protects producer writes in Kafka against duplicate retries within the producer session mechanism. It does not automatically guarantee every business operation happens strictly once.

Example:

1. Order Service sends OrderCreated to Kafka successfully.
2. The application receives the ACK.
3. A business bug causes the application to invoke the send operation again as a new send call.
4. The producer may emit another record even though the payload matches the earlier record.

These are two application-level sends, not a duplicate retry with the same batch sequence. If business deduplication is required, use a unique eventId and design an idempotent consumer or database inbox/deduplication.

Similarly, if a consumer reads a record, calls an external payment API, and fails before committing offsets, Kafka may redeliver the record. An idempotent producer does not make that payment API idempotent.

### 4.3. What guarantees do Kafka transactions add?

Producer transactions support atomic writes of multiple records, potentially across multiple partitions and topics, within a Kafka transaction. Consumers using `isolation.level=read_committed` only see records from committed transactions.

Transactional producers also use idempotence. When configuring `transactional.id`, the Kafka producer automatically enables the required mechanisms and coordinates with the transaction coordinator. However, transactions do not create a global order across partitions; ordering is still understood per partition.

If a consume-process-produce workflow needs input offsets and output records committed consistently inside Kafka, transactions can be used appropriately. If the workflow calls databases or external services, design outbox, inbox, idempotency, or dedicated coordination mechanisms.

## 5. Choosing max in-flight by objective

In most modern deployments, a sensible starting choice is to enable idempotence and keep max.in.flight.requests.per.connection at 5, then measure throughput and latency under realistic load.

| Configuration | Idempotence | Reordering risk on retry | Trade-off |
|---|---|---|---|
| max in-flight = 1 | Disabled or enabled | Prevents later request from overtaking earlier request on the same connection | Simple ordering, but low pipelining and potentially lower throughput |
| max in-flight from 2 to 5 | Enabled | Kafka preserves per-partition ordering within the idempotent mechanism | Balances throughput and retry guarantees |
| max in-flight from 2 to 5 | Disabled | Can occur when an earlier request retries while a later request succeeds | Throughput may be high, but ordering risk must be accepted |
| max in-flight greater than 5 | Enabled | Incompatible with producer idempotence constraints | Producer may reject the configuration |
| max in-flight greater than 5 | Disabled | Reordering risk on retry requires even greater consideration | Can increase pipelining but increases outstanding requests |

This table assumes related batches are sent to the same partition over the same producer connection. It does not imply that requests to different partitions share a common order.

### 5.1. When strict ordering is the priority

If a legacy application cannot yet enable idempotence or has compatibility constraints, setting max in-flight to 1 can be a conservative choice. However, first check whether idempotence can be enabled, as it typically preserves better throughput while still protecting ordering during retries.

When business ordering matters, beyond producer config you must also verify:

- Events for the same entity share the same key.
- Partition count and partitioning algorithm remain stable.
- Multiple independent producers are not concurrently writing for the same entity without business serialization rules.
- The application is not already emitting events out of order before Kafka receives them.
- Consumers process and commit offsets in a manner that preserves required ordering.

### 5.2. When throughput is the priority

Under high load and significant network latency, multiple in-flight requests help the producer keep the network pipe full. Enabling idempotence with the maximum limit of 5 is a common starting point.

Do not raise the limit above 5 in search of throughput if idempotence is still needed; the client does not support that combination. Instead, measure batch size, linger, compression, partition count, broker count, network, and consumer capacity.

### 5.3. When the system does not need ordering

If records are independent and order has no business meaning, the application can evaluate idempotence and max in-flight based on throughput needs, while still keeping safe retries and duplicate handling. You should not trade away data durability just because ordering is unnecessary.

Not needing ordering does not mean records cannot be duplicated or lost as observed by the application. Distinguish ordering, delivery semantics, and durability.

## 6. Java producer configuration example

The example below enables idempotence, ISR write acknowledgement, and up to five unacknowledged requests per broker connection.

~~~java
import java.util.Properties;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.common.serialization.StringSerializer;

public class OrderProducerConfig {

    public static KafkaProducer<String, String> createProducer() {
        Properties props = new Properties();

        props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
                "kafka-1:9092,kafka-2:9092,kafka-3:9092");
        props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());
        props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());

        props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
        props.put(ProducerConfig.ACKS_CONFIG, "all");
        props.put(ProducerConfig.RETRIES_CONFIG, Integer.MAX_VALUE);
        props.put(
                ProducerConfig.MAX_IN_FLIGHT_REQUESTS_PER_CONNECTION,
                5
        );

        return new KafkaProducer<>(props);
    }
}
~~~

The configuration above demonstrates the core constraints. In a real application, manage producer lifecycle, close the producer properly, and configure security, timeouts, serializers, metrics, and callback/future handling. retries is the allowed retry count, while delivery.timeout.ms bounds the total time the producer attempts to deliver a record; do not interpret a huge retries value as unlimited retry duration.

If you want the simplest conservative ordering setup, you can set max in-flight to 1. With idempotence already enabled, 1 remains valid, though usually unnecessary unless workload evidence requires limiting pipelining that strictly.

## 7. Configuring in Spring Boot and Spring Kafka

Spring Kafka uses the Kafka producer client underneath. Spring Boot producer configuration is passed to the Kafka client through `ProducerFactory`.

`application.yml` example:

~~~yaml
spring:
  kafka:
    bootstrap-servers:
      - kafka-1:9092
      - kafka-2:9092
      - kafka-3:9092
    producer:
      acks: all
      retries: 2147483647
      properties:
        "[enable.idempotence]": true
        "[max.in.flight.requests.per.connection]": 5
        "[delivery.timeout.ms]": 120000
        "[request.timeout.ms]": 30000
~~~

Square brackets tell Spring Boot to preserve dotted Kafka property names inside the properties map. Verify that properties bind properly in your Spring Boot version and are not overridden elsewhere in Java Config.

If using Java configuration to build a `ProducerFactory`, declare the corresponding properties in the map:

~~~java
Map<String, Object> props = new HashMap<>();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
props.put(ProducerConfig.RETRIES_CONFIG, Integer.MAX_VALUE);
props.put(
    ProducerConfig.MAX_IN_FLIGHT_REQUESTS_PER_CONNECTION,
    5
);

ProducerFactory<String, String> producerFactory =
    new DefaultKafkaProducerFactory<>(props);

KafkaTemplate<String, String> kafkaTemplate =
    new KafkaTemplate<>(producerFactory);
~~~

In a Spring application, do not manually create a new `KafkaProducer` for every send. `ProducerFactory` and `KafkaTemplate` manage creating and reusing producers per configuration. Creating too many independent producers increases connections, buffers, producer IDs, and resource overhead.

### 7.1. Configuring keys to preserve per-entity ordering

Example sending events keyed by `orderId`:

~~~java
kafkaTemplate.send(
    "orders",
    orderId,
    orderCreatedEvent
);
~~~

When using `orderId` as the key, the default partitioner maps the same key to the same partition as long as partition count and partitioning rules remain unchanged. Events for the same order can preserve ordering within that partition.

Do not send a null key if ordering by `orderId` is required. Also be careful when increasing partition count: key-to-partition mapping can change, sending new events for the same key to a different partition than earlier events. If ordering across the entire entity lifecycle is mandatory, plan partitioning and migration carefully.

## 8. Other factors affecting ordering

max.in.flight is only one piece of ordering design. Other causes can make the application observe out-of-order events.

### 8.1. Multiple producers writing to the same partition

Two independent producers do not share sequence numbers or a common send order. The broker writes in the order requests are processed and appended. If two services concurrently write events for one order, Kafka does not infer which event should come first.

Solutions can include a single owner producer for the entity, a serialized command stream, partitioning by owner, or a business version/sequence mechanism so consumers detect late-arriving events.

### 8.2. Producer calling send concurrently from multiple threads

`KafkaProducer` is thread-safe, yet multiple application threads can call `send` concurrently. Order is determined by how records enter the accumulator and are sent, which does not necessarily match the business-time order intended by the threads.

If business ordering is required, serialize event creation/sending by key or attach a version/sequence from the source data. Do not rely on when two threads start calling `send` to guarantee desired ordering.

### 8.3. Partition count changes

The default partitioner typically hashes keys against the current partition count. When the partition count increases, the same key may map to a different partition. Kafka cannot establish a cross-partition order between old records in the old partition and new records in the new partition.

Before increasing partitions on a topic with key-ordering requirements, evaluate the impact and transition plan. One option is a custom partitioner or designing a new topic/version to manage migration.

### 8.4. Consumers processing in parallel or committing out of order

Even when the broker stores records in exact order, a consumer can break observed business order if it dispatches records to multiple asynchronous workers and persists results out of sequence.

For example, the consumer reads sequence 10 then 11, but the worker handling 11 finishes before 10. If the system updates state immediately as each worker finishes, the final state can reflect the wrong order.

When ordering is required, consumers must process sequentially per partition or per key, or enforce sequence/version checks at the business layer. Offset commits must also accurately reflect completed records in the required order.

## 9. Retries, timeouts, and record delivery limits

The producer has several settings related to retries and delivery duration:

| Configuration | Role |
|---|---|
| retries | Number of times the producer can retry a failed request on retriable errors |
| request.timeout.ms | How long the client waits for a response to one request before timing out |
| delivery.timeout.ms | Total maximum time for the producer to deliver a record, including batch wait, requests, and retries |
| retry.backoff.ms | Wait time between retries |
| max.in.flight.requests.per.connection | Maximum unacknowledged requests per broker connection |

`delivery.timeout.ms` must be sufficiently larger than request timeout, linger, and expected retry time. In the Kafka client, delivery timeout config must satisfy compatibility constraints with request timeout and linger. Check documentation for your exact client version when changing these limits.

When a request times out, the producer may not know whether the broker already appended the record. Idempotence ensures retrying the same batch does not create duplicates within the producer session mechanism. However, if `delivery.timeout.ms` expires, the callback/future can report an error to the application; the application must decide whether to replay at the business layer with a new event ID or reconcile.

Do not set extremely large timeouts to mask overloaded brokers. Monitor request latency, retry rate, buffer exhaustion, and time records spend in the accumulator.

## 10. Measuring performance when changing max in-flight

To evaluate the impact of max in-flight, do not compare a single throughput number alone. Measure both performance and correctness.

Metrics to collect:

- Producer record-send rate and byte rate.
- Record error rate, retry rate, and request timeouts.
- Average and high-percentile request latency (p95, p99).
- Buffer pool wait time and record queue time.
- Average batch size, compression rate, and request size.
- Broker request handler idle, network processor idle, and replication lag.
- Observed sequence order within each partition.

A test plan can compare:

| Scenario | Idempotence | Max in-flight | Goal |
|---|---|---:|---|
| A | Disabled | 1 | Baseline with one pending request |
| B | Disabled | 5 | Observe throughput and retry reordering risk |
| C | Enabled | 5 | Measure pipelining alongside idempotent guarantees |
| D | Enabled | 1 | Compare safety against pipelining limit |

To verify ordering, each record should carry a key and monotonically increasing business sequence. The consumer checks sequences per partition, recording gaps or out-of-order arrivals. To observe retry risk, induce controlled retriable errors, such as brief network disruptions between producer and broker in a test environment. Reordering can depend on fault timing, so a single run is insufficient to prove a configuration safe.

Do not perform fault injection in production just to reproduce the issue. Use a recoverable test environment with limited blast radius.

## 11. Practical selection guidelines

Use these guidelines when designing a producer:

1. **Prefer idempotence by default.** With modern producers, explicitly enable `enable.idempotence=true` when the application needs safe retries.
2. **Keep max in-flight at or below 5 when using idempotence.** This is the compatibility limit of the producer mechanism.
3. **Do not drop to 1 reflexively.** Only do so when pipelining must be restricted, for legacy compatibility, or when workload evidence demands it.
4. **If idempotence is disabled and retries are enabled, consider max in-flight = 1 when ordering matters.** If set higher than 1, you must accept and handle reordering risk.
5. **Choose keys according to business ordering scope.** Kafka guarantees order within a partition, so related records must share a partition.
6. **Align timeouts with SLAs and recovery needs.** `delivery.timeout.ms`, `request.timeout.ms`, and retry backoff must be consistent.
7. **Measure under faults and realistic load.** Compare throughput, p99 latency, retries, and ordering under imperfect broker/network conditions.
8. **Design idempotent consumers.** Producer idempotence does not replace business-layer duplicate control or external side effects outside Kafka.

## 12. Comprehensive scenario

Order Service emits events for the same `orderId=ORD-900`:

~~~text
sequence 41: OrderCreated
sequence 42: PaymentAuthorized
sequence 43: OrderPacked
sequence 44: OrderShipped
~~~

The `orders` topic has multiple partitions and the producer uses `orderId` as the key. Records for `ORD-900` map to the same partition P2.

### Case A: Idempotence disabled, max in-flight = 5

The producer sends a batch containing sequence 41 first and a batch containing sequence 42 second. The first request hits a retriable error. The second request may be processed successfully by the broker before the first request's retry arrives. If the later batch is appended first, partition order can become 42 then 41. Consumers read data in written log order and cannot automatically know the intended business order.

### Case B: Idempotence enabled, max in-flight = 5

The producer uses PID and sequence numbers per batch. The broker checks sequences per partition. When the producer retries the earlier batch, the broker identifies whether the batch was already processed or validates sequence ordering, avoiding duplicates and maintaining order under the idempotent mechanism. Multiple requests can still be in flight, so the producer does not need to drop down to 1 by default just to protect retry order.

### Case C: Idempotence disabled, max in-flight = 1

The producer has at most one uncompleted request per connection. If batch 41 needs to retry, batch 42 is not sent ahead of it on that connection. This preserves send order within the request chain at the cost of reduced pipelining.

Regardless of which case you pick, if another producer also sends events for `ORD-900`, or if partition count changes and remaps the key to another partition, these settings do not establish a unified business order. Proper ownership, keys, versioning, and consumer design are still required.

## 13. Self-check

**Q1.** What does `max.in.flight.requests.per.connection` limit?

**Answer:** The number of requests sent without a response yet on each producer connection to a broker. It does not limit record count or partition count.

**Q2.** Why can multiple in-flight requests cause reordering when idempotence is disabled?

**Answer:** An earlier request can fail and require a retry while a newer request has already been sent and succeeded on the broker. The retry of the earlier request may then be appended after the newer request.

**Q3.** What is the effect of setting max in-flight to 1?

**Answer:** The producer waits for the current request to complete before sending the next request on that connection, preventing later requests from overtaking earlier ones during retries; in return, pipelining and throughput can drop.

**Q4.** When idempotence is enabled, what is the maximum supported max in-flight?

**Answer:** 5. Idempotence configuration also requires `acks=all` and `retries` greater than 0.

**Q5.** How do Producer ID and sequence numbers help?

**Answer:** They allow the broker to identify the producer and per-partition batch order, detecting duplicate retries or invalid sequences, thereby preventing duplicate appends on retry and preserving order within idempotence guarantees.

**Q6.** Does an idempotent producer guarantee a business event is sent strictly once in every situation?

**Answer:** No. It protects batch retries within a producer session. Applications still need event IDs, idempotent consumers, or deduplication for new sends at the business layer.

**Q7.** If a producer uses `orderId` as the key, does Kafka guarantee order for that order across the entire topic?

**Answer:** No. Ordering is only guaranteed within a partition. Keys route records of the same order to the same partition as long as partitioning is stable, but do not create global ordering across partitions or multiple independent producers.

---

`max.in.flight.requests.per.connection` is a tuning knob balancing pipelining against ordering safety during retries. With modern Kafka producers, idempotence paired with up to five requests per connection typically delivers strong throughput while protecting per-partition ordering. When designing, combine this setting with keys, partitioning, retries, timeouts, and consumer handling to preserve end-to-end business order.
