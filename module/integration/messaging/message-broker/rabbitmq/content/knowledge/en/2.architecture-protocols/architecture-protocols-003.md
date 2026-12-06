# Distinguishing AMQP 0-9-1, AMQP 1.0, and RabbitMQ Stream Protocol

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **communication protocols** from **storage resource types** (queues/streams) and client libraries when working with RabbitMQ.
- Explain the exchange/queue/binding model of AMQP 0-9-1, the connection/session/link model of AMQP 1.0, and the log/offset model of RabbitMQ Stream Protocol.
- Choose the appropriate protocol when integrating Java/Spring services, building task queues, communicating across platforms, or replaying event streams.
- Precisely identify the scope of publisher confirms, consumer acknowledgements, AMQP 1.0 settlement, and offset tracking.

## 1. Why Does RabbitMQ Have Multiple Protocols?

RabbitMQ is a **message broker**: it receives messages from producing applications (*publishers/producers*), routes or stores them, and delivers them to receiving applications (*consumers*). A broker can allow multiple client types to connect depending on which protocols both client and broker support.

Three names commonly seen in the RabbitMQ ecosystem are:

1. **AMQP 0-9-1:** a message-oriented protocol with familiar operations like declaring exchanges, queues, and bindings, publishing, and consuming. This is the protocol behind most RabbitMQ Java Client and Spring AMQP examples.
2. **AMQP 1.0:** an AMQP standard with a different communication model built on connections, sessions, and links. It targets interoperability across systems supporting AMQP 1.0.
3. **RabbitMQ Stream Protocol:** RabbitMQ's native protocol optimized for writing to and reading from a **stream** by position (*offset*) inside a retention-bounded log.

**Core point:** AMQP 0-9-1 and AMQP 1.0 are **two different wire protocols**, not “the same API with a bumped version number”. RabbitMQ Stream Protocol is a third protocol altogether, not another name for AMQP 1.0.

### Distinguishing Three Conceptual Layers

| Layer | Question It Answers | Examples |
|---|---|---|
| **Protocol** | What frames/commands do client and broker exchange, and by what rules? | AMQP 0-9-1, AMQP 1.0, RabbitMQ Stream Protocol |
| **Storage resource** | By what model are messages stored and served to consumers? | Classic queue, quorum queue, stream |
| **Application library/API** | Which methods does the developer call? | RabbitMQ Java Client, Spring AMQP, AMQP 1.0 client, RabbitMQ Java Stream Client |

For instance, a **quorum queue** is a queue type with specific replication and durability properties; it is **not a fourth protocol**. Similarly, “stream” can refer to RabbitMQ's **storage resource type**, while “Stream Protocol” refers to **how the client communicates** with the broker. Depending on versions and supported features, some resource types can be accessed over multiple protocols; therefore, do not infer the resource type solely from the protocol name.

## 2. AMQP 0-9-1: Exchanges, Bindings, and Queues

### 2.1. Communication Model

In a typical AMQP 0-9-1 flow, producers **publish to an exchange**, not directly to a consumer. The exchange evaluates the **routing key** and **bindings** to decide which queues receive the message; consumers read messages from queues.

```mermaid
flowchart LR
    P[Publisher] -->|basic.publish + routing key| E{Exchange}
    E -->|binding A| Q1[(Queue A)]
    E -->|binding B| Q2[(Queue B)]
    Q1 --> C1[Consumer A]
    Q2 --> C2[Consumer B]
```

- **Connection:** a network connection between client and broker.
- **Channel:** a logical channel running inside a connection; AMQP 0-9-1 operations execute on a channel.
- **Exchange:** the component receiving messages for routing. Common types are `direct`, `topic`, `fanout`, and `headers`.
- **Queue:** where messages wait to be consumed; storage semantics depend on queue type and configuration.
- **Binding:** a rule linking an exchange to a queue.
- **Routing key:** a string accompanying a publish; the exchange applies it according to exchange-type rules.

Representative AMQP 0-9-1 operations:

| Purpose | Typical Operation |
|---|---|
| Declare topology | `exchange.declare`, `queue.declare`, `queue.bind` |
| Send a message | `basic.publish` |
| Subscribe to receive | `basic.consume` |
| Acknowledge processing | `basic.ack`, or reject with `basic.nack` / `basic.reject` |
| Limit unacknowledged messages | `basic.qos` (prefetch) |
| Request broker publish confirms | Enable publisher confirm mode with `confirm.select` |

Example: the `topic` exchange `orders.events` receives an event with routing key `order.created`. Queue `billing.orders` has binding `order.created`; queue `analytics.orders` has binding `order.*`. **Both queues** are routed matching messages, and each group consumes at its own pace.

### 2.2. Publisher Example with RabbitMQ Java Client

The minimal example below assumes RabbitMQ is running on `localhost`, permits client connections, and the project includes the `com.rabbitmq:amqp-client` dependency:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class Amqp091Publisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare("orders.events", "topic", true);
            channel.queueDeclare("billing.orders", true, false, false, null);
            channel.queueBind("billing.orders", "orders.events", "order.created");

            channel.confirmSelect();
            byte[] body = "order-123".getBytes(StandardCharsets.UTF_8);
            channel.basicPublish(
                    "orders.events",
                    "order.created",
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    body);
            channel.waitForConfirmsOrDie(5_000);
        }
    }
}
```

Here:

- `queueDeclare(..., true, ...)` declares a durable queue; `MessageProperties.PERSISTENT_TEXT_PLAIN` requests persistent message storage.
- `confirmSelect` and `waitForConfirmsOrDie` tell the publisher that the broker confirmed the relevant publishes.
- **A publisher confirm does not mean a consumer processed the message.** Nor does it **automatically guarantee the message routed to the intended queue**. For unroutable cases, handle `mandatory` and `basic.return`, or design an alternate exchange where appropriate.
- For consumers using manual acknowledgement, call `basicAck(deliveryTag, false)` only after business work succeeds. A consumer may receive the same message again if a failure occurs before acking; business logic must guard against duplicate processing.

**Spring AMQP** and Spring Boot typically wrap this model with `RabbitTemplate`, `@RabbitListener`, and `Exchange`/`Queue`/`Binding` beans. Even though the Spring API is more concise, underlying behavior still depends on the protocol and RabbitMQ configuration beneath it.

### 2.3. When Is AMQP 0-9-1 Appropriate?

AMQP 0-9-1 is the natural fit when you need **work queues**, routing by routing key, fanout event distribution across multiple queues, or Java/Spring integration with RabbitMQ using the exchange/queue/binding model. It has a rich library ecosystem, documentation, and built-in support for retries, dead-lettering, and publisher confirms familiar to RabbitMQ.

However, standard queue consumption **is not designed as an arbitrarily replayable event log**: once a message finishes its consume/ack lifecycle, it does not remain as a historical record for new consumers to re-read from the start.

## 3. AMQP 1.0: Standard Built on Sessions and Links

### 3.1. AMQP 1.0 Is Not a “Minor Upgrade” to AMQP 0-9-1

AMQP 1.0 is a distinct protocol standard with a different model and frame format from AMQP 0-9-1. Both sides **must speak a compatible protocol** to communicate. You cannot rename `amqp-client` to “1.0”, keep calling `exchangeDeclare`, `queueBind`, and `basicPublish`, and expect it to work.

Core AMQP 1.0 concepts:

- **Connection:** a connection between two AMQP entities.
- **Session:** an exchange context; multiple sessions can be multiplexed over one connection.
- **Link:** a **unidirectional** message transfer path *attached* to a session, taking either a **sender** or **receiver** role.
- **Source / Target:** the origin/destination ends of a link, usually identified by an **address** or terminus description.
- **Delivery / Settlement / Outcome:** per-transfer state and result. Common outcomes include *accepted*, *rejected*, *released*, and *modified*.
- **Link credit:** the receiver grants capacity/permission to receive more deliveries; the sender cannot transfer arbitrarily beyond granted credit.

```mermaid
flowchart LR
    S[Sending application] -->|Sender link| B((AMQP 1.0 endpoint))
    B -->|Receiver link| R[Receiving application]
    A[Connection] --- SS[Session]
    SS --- L[Sender / Receiver links]
```

The link/terminus model enables AMQP 1.0 to be implemented across diverse messaging products. **The AMQP 1.0 standard does not require every broker to expose the same exchange/queue/binding declaration API as AMQP 0-9-1.** When connecting to RabbitMQ, sender/receiver addresses must follow the **address mapping rules supported by the RabbitMQ version and AMQP 1.0 client in use**.

### 3.2. Conceptual Flow Example

Below is **pseudocode** illustrating AMQP 1.0 thinking, not the API of a specific Java library:

```text
connect to AMQP 1.0 endpoint
  └─ open session
       ├─ attach sender link -> target address
       │    └─ transfer message, await outcome (e.g., accepted)
       └─ attach receiver link <- source address
            ├─ grant link credit
            ├─ receive delivery
            ├─ process business logic
            └─ settle/accept delivery per application policy
```

Java integrations may use a compatible **AMQP 1.0 client** (some JMS APIs can be backed by an AMQP 1.0 implementation). Note: **JMS is a Java-side API, not the name of a wire protocol**; an application using JMS does not automatically prove its network connection is AMQP 1.0.

AMQP 1.0 supports confirming transfer status via disposition/outcome. However, *accepted* from the broker only reflects the outcome at **that transfer boundary**; you cannot infer that downstream business logic finished or that a database transaction committed. Exact guarantees and settlement timing should be verified against your specific client/broker.

### 3.3. Role of AMQP 1.0 in RabbitMQ

RabbitMQ can support AMQP 1.0, but **support level, activation steps, and address syntax depend on the broker and client versions**. In production systems, verify the deployed broker version, enabled listeners/protocols, permissions, address mapping, and topology features supported by the client.

Choose AMQP 1.0 when you must **interoperate with systems standardized on AMQP 1.0**, or when you need an AMQP 1.0 client library across multiple platforms. Do not choose it just because “1.0” looks newer than “0-9-1”: its value lies in **protocol interoperability needs and integration model**, not the version number.

## 4. RabbitMQ Stream Protocol: Writing and Reading Offset-Based Logs

### 4.1. How the Stream Model Differs from Normal Task Queues

A RabbitMQ **stream** is a resource storing data as an **append-only log**: new records are appended to the end of the log. Consumers read by **offset** (position in the stream) and can read from older positions as long as the data at that offset remains within retention.

```mermaid
flowchart LR
    P[Producer] --> L["Stream log: [0] [1] [2] [3] [4] [5]"]
    L --> A["Consumer A: currently at offset 5"]
    L --> B["Consumer B: currently at offset 2"]
    L --> C["New consumer: replays from offset 0 if data still exists"]
```

Key differences from task queues:

1. **Reading does not remove records from the log:** Consumer A reading a record does not prevent Consumer B from reading the same record.
2. **Independent read positions:** consumer groups advance along their own offsets, letting multiple applications process the same event history.
3. **Policy-based retention:** streams retain data according to configured/supported time, size, or policy limits; data **does not necessarily remain forever**.
4. **Replay:** a consumer can start from a known position, a stored offset, the beginning, or another client-supported marker; only records **not yet evicted by retention** can be replayed.

**RabbitMQ Stream Protocol** is RabbitMQ's native protocol for this workload. It supports stream-oriented operations such as efficient publishing, publish confirmations, offset-based consumption, and offset storage/recovery capabilities. RabbitMQ Java Stream Client is a standard option in Java; when enabled with default configuration, the non-TLS stream listener port is commonly **5552**.

### 4.2. Illustration with RabbitMQ Java Stream Client

Assume RabbitMQ streams support is enabled, the stream `orders.stream` exists, and the RabbitMQ Java Stream Client dependency is added. The snippet below shows the typical API shape; specific client versions may provide additional options:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import com.rabbitmq.stream.Producer;
import java.nio.charset.StandardCharsets;

// Create a native Stream Protocol connection.
Environment environment = Environment.builder()
        .host("localhost")
        .port(5552)
        .build();

// Stream "orders.stream" is already created.
Producer producer = environment.producerBuilder()
        .stream("orders.stream")
        .build();

producer.send(
        producer.messageBuilder()
                .addData("order-123".getBytes(StandardCharsets.UTF_8))
                .build(),
        confirmation -> {
            if (!confirmation.isConfirmed()) {
                // Log and handle resend according to policy.
            }
        });

Consumer consumer = environment.consumerBuilder()
        .stream("orders.stream")
        .offset(OffsetSpecification.first())
        .messageHandler((context, message) -> {
            // Process record; track offset/ID if deduplication is needed.
        })
        .build();

// In a long-running application, keep these objects active.
// On shutdown: close consumer, producer, and environment.
```

This snippet is an **application-context illustration**, not a complete `main` class; in a real deployment you must manage lifecycle, stream initialization, and proper offset tracking/recovery. `OffsetSpecification.first()` starts from the beginning of the history **currently retained**, and does not guarantee reading data whose retention has expired.

### 4.3. When Is Stream Protocol Appropriate?

- Producing and consuming **large volumes of events** in order within a stream or partition, where throughput, retention, or replay is a primary requirement.
- Multiple consumer groups needing to read the same message history **independently**.
- Analytics, event-driven data synchronization, or applications needing replay after fixing processing logic.
- Workloads suited to streams where native clients can leverage optimizations such as batching, offset management, or **super streams** (partitioning data for scale, with global ordering trade-offs).

Streams have their own operational, retention, replication, and scaling model. Do not replace every work queue with a stream: when a task needs “one worker takes one job and finishes it”, a regular queue usually models the domain better and has simpler lifecycle management.

**Note:** RabbitMQ may allow accessing streams over other protocols in supported versions/configurations. That **does not turn AMQP 0-9-1 or AMQP 1.0 into RabbitMQ Stream Protocol**; differences in API, features, and performance still need to be checked.

## 5. Comparison Table of the Three Protocols

| Criterion | AMQP 0-9-1 | AMQP 1.0 | RabbitMQ Stream Protocol |
|---|---|---|---|
| Nature | AMQP 0-9-1 generation protocol standard | AMQP 1.0 standard, different wire protocol from 0-9-1 | RabbitMQ's native protocol for streams |
| Client model | Connection → channel → publish/consume | Connection → session → sender/receiver link | Producer/consumer interacting with streams and offsets |
| Prominent routing concepts | Exchange, binding, routing key, queue | Source/target, address, link; mapping defined by broker | Append to stream; read from offset in stream |
| Familiar distribution | Competing queue consumers or multi-queue fanout | Depends on endpoint, address, and broker implementation | Log retained by policy; consumers track independent positions |
| Send feedback | Publisher confirms when enabled | Delivery outcome/settlement | Stream client publisher confirmation |
| Receive feedback | `basic.ack`/`basic.nack` and prefetch | Disposition/settlement and link credit | Read progress/offset tracking; no “ack to delete record” |
| History replay | Not the primary mechanism of regular queues | Depends on source type and broker | Well suited while history remains within retention |
| Typical Java/Spring | RabbitMQ Java Client, Spring AMQP | AMQP 1.0 client or API backed by AMQP 1.0 | RabbitMQ Java Stream Client |
| Choose when | Task queues, routing, microservice event fanout | Cross-system AMQP 1.0 interoperability required | High throughput, offsets, and replay needed |
| What to check | Exchange/binding, prefetch, ack/confirm, queue type | Client, address, settlement, broker compatibility | Stream listener, retention, offset, replay, partitions |

**No protocol guarantees end-to-end exactly-once delivery on its own.** Across all three models, a business operation can complete while the confirmation signal is lost, causing the producer to resend or the consumer to reprocess. Design idempotency using message ID/event ID and business state.

## 6. Three Protocol Selection Scenarios

### Scenario A: Sending Emails After Order Placement

An Order application emits `email.send` commands; multiple workers read from a queue to send emails. Each command should be executed by only one worker, transient failures need retries, and persistent failures need dead-lettering.

**Recommendation:** AMQP 0-9-1 with exchange/queue/binding, consumer manual ack, prefetch, retries, and a DLQ. Even though RabbitMQ redelivers when unacknowledged, workers still must prevent sending duplicate emails on redelivery.

### Scenario B: Connecting to an External Platform That Only Accepts AMQP 1.0

A partner system already uses AMQP 1.0, provides an endpoint address, and requires delivery acknowledgement via settlement state. Your Java application must communicate under that contract.

**Recommendation:** a compatible AMQP 1.0 client; verify source/target addresses, outcome handling, link credit, and security. Do not use `com.rabbitmq.client.Channel#basicPublish` directly to speak AMQP 1.0.

### Scenario C: Multiple Applications Replaying Order Events

Analytics, audit, and data synchronization systems all need to read `order.created` and `order.paid` events independently. After fixing an aggregation algorithm, the analytics team wants to reprocess data within a retained time window.

**Recommendation:** RabbitMQ streams and the native Stream Protocol, with sufficiently long retention, an offset management strategy, and a clear replay mechanism. If throughput partitioning is needed, evaluate super streams and per-partition ordering guarantees.

## 7. Reliability: Mechanisms Not to Equate

### 7.1. Confirmation at Three Distinct Points

```mermaid
flowchart LR
    P[Producer] -->|1: send data| B[(RabbitMQ)]
    B -->|2: deliver to consumer| C[Consumer]
    C -->|3: write DB / execute business logic| D[(Database or API)]
```

1. **Broker receives publish:** AMQP 0-9-1 publisher confirms, AMQP 1.0 transfer outcomes, or Stream Protocol publisher confirmations confirm at **their respective boundaries**, not that business processing is finished.
2. **Consumer receives delivery:** each protocol governs how delivery permission is granted and acknowledged. AMQP 0-9-1 uses `basic.ack`; AMQP 1.0 uses settlement; stream consumers advance by offset.
3. **Business work completes:** writing to a DB or calling an API is the application's responsibility. If results are saved but the connection drops before acknowledgement, expect potential duplicate processing.

Idempotency example: each event carries an `eventId`. The consumer inserts `eventId` into a processed-events table with a unique constraint, within the same transaction as the business data change if possible. When an event is redelivered, the application sees it was already processed and skips duplicate side effects.

### 7.2. Durability and Quorum Queues Are Separate from Protocol Choice

**Durable queues**, **persistent messages**, **publisher confirms**, **quorum queues**, **stream replication**, and **retention** solve different dimensions. You cannot conclude “AMQP 1.0 is more durable than AMQP 0-9-1” or “Stream Protocol alone prevents data loss”. You must evaluate the resource type, broker configuration, failure scenarios, replication, retention policy, and actual recovery behavior.

A quorum queue is a RabbitMQ queue type for specific data safety and fault-tolerance needs; it does not imply stream-style replay. A stream retains data per retention policy and allows consumers to replay, but records evicted by retention cannot be replayed from the broker.

### 7.3. Load Throttling by Model

- **AMQP 0-9-1:** use `basic.qos`/prefetch and worker concurrency limits to avoid too many in-flight unacknowledged deliveries.
- **AMQP 1.0:** pace transfers using **link credit**, concurrency controls, and client/broker resource limits.
- **Stream Protocol:** balance publish and read rates, monitor **consumer lag**, retention, disk I/O, storage capacity, and partitions/super streams when needed.

Never treat a queue or stream as an unbounded buffer. When producers persistently send faster than processing or storage capacity, latency and resource usage rise until limits are hit.

## 8. Connection and Operational Checklist

### 8.1. Listeners, Ports, and Libraries

- **AMQP 0-9-1:** RabbitMQ typically listens on TCP **5672** in common setups; TLS connections may use **5671** when enabled and configured.
- **AMQP 1.0:** verify the exact RabbitMQ version, listeners/protocol detection support, connection requirements, and AMQP 1.0 client library. Do not assume the same port implies the same wire protocol.
- **Stream Protocol:** the default stream listener commonly uses TCP **5552** when stream support is enabled; TLS and ports depend on configuration.

These port numbers are **common defaults**, not immutable contracts: Docker/Kubernetes, proxies, load balancers, TLS, and network policies may map different ports. Always use actual configured endpoints and enable only the protocols needed.

### 8.2. Security and Observability

Whichever protocol you choose, design authentication, per-vhost/resource permissions where supported, network restrictions, and appropriate TLS. Monitor:

- **AMQP 0-9-1:** ready/unacknowledged message counts, publish/deliver/ack rates, unroutable returns, redeliveries, and retries/DLQ.
- **AMQP 1.0:** connection/session/link health, credit, settlement/outcome errors, throughput, and target resource health.
- **Stream Protocol:** publish confirms, consumer lag/offsets, retention, disk space, replication, and load across nodes.

When running a cluster, verify the fault tolerance of the **specific resource in use** (queue type/stream) and how clients recover connections. A protocol only defines how peers talk; it does not replace HA design, monitoring, and operational procedures.

## 9. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “AMQP 1.0 is a backward-compatible update to AMQP 0-9-1.” | They are two different wire protocols; matching clients and connection methods are required. |
| “AMQP 1.0 is always faster because the version number is higher.” | Performance depends on workload, client, broker, and configuration; measure in practice. |
| “AMQP 1.0 has the same exchange/queue/binding commands as 0-9-1.” | AMQP 1.0 defines links, addresses, and settlement; topology is mapped by each broker implementation. |
| “Stream is the AMQP 1.0 protocol.” | Stream is a resource type; Stream Protocol is a separate native protocol. |
| “RabbitMQ Stream Protocol is just a queue with a longer TTL.” | The key differences are append-only logs, offsets, replay, and independent consumer positions. |
| “Publisher confirm/accepted means the consumer finished processing.” | It is confirmation at the send/ingest boundary, not final business transaction completion. |
| “With ack enabled, duplicates can never occur.” | Connections can drop before the ack reaches the broker; always plan for redelivery/idempotency. |
| “Using a stream lets you replay every message ever sent.” | You can only read data still within the configured retention window. |

## 10. Self-Check Exercises

**Question 1.** A system needs to distribute image-processing commands to 20 workers; each command should be processed by only one worker. Which model is the best starting point?

**Hint:** AMQP 0-9-1 with a work queue, multiple competing consumers, manual ack, prefetch, and a sound error-handling policy.

**Question 2.** A partner provides an AMQP 1.0 endpoint and requires sender links, receiver links, and settlement. Can you substitute Spring AMQP `RabbitTemplate` as-is?

**Hint:** Do not assume so. `RabbitTemplate` normally uses RabbitMQ's AMQP 0-9-1 model; you need an appropriate AMQP 1.0 client and must verify the partner contract.

**Question 3.** Two analytics services want to reprocess events from seven days ago without affecting each other's offsets. Which resource type and protocol are worth evaluating?

**Hint:** RabbitMQ streams and the native Stream Protocol with adequate retention, separate offsets per group, and duplicate-handling safeguards.

**Question 4.** The publisher just received a confirm, but the consumer has not updated the database yet. Can you report “business processing complete”?

**Hint:** No. The confirm only reflects the publish stage; you must track actual business processing outcomes from the consumer.

## 11. Summary and Practical Direction

**AMQP 0-9-1** fits classic RabbitMQ flows: exchanges, queues, bindings, routing, and asynchronous tasks with Spring AMQP/Java Client. **AMQP 1.0** is a distinct protocol based on connections, sessions, links, and settlement, useful when interoperating across systems standardized on it. **RabbitMQ Stream Protocol** is built for offset-based log appending/reading, retention, and message replay via RabbitMQ streams.

When choosing, start from your **integration contract**, **consumption pattern**, **replay needs**, **recovery requirements**, **client compatibility**, and **operational cost**. In upcoming lessons, diving deeper into topology, publisher confirms, consumer acknowledgements, retry/dead-lettering, quorum queues, and load limits will help turn your protocol choice into a safe, operable messaging system.
