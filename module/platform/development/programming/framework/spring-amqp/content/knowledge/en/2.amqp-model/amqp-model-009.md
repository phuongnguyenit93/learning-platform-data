# Distinguishing AMQP 0.9.1, AMQP 1.0, and the RabbitMQ Stream Protocol

## 1. Context: One RabbitMQ, Three Ways to Exchange Messages

In the **AMQP Model** chapter of the **Spring AMQP** track, it is important to distinguish between **the protocol a client uses to connect to the broker** and **the data structure the broker uses to store messages**. RabbitMQ supports multiple protocols; a Java application must choose the corresponding client library before implementing routing, delivery confirmation, retries, dead-lettering, transactions, or monitoring.

Three common choices are:

- **AMQP 0-9-1 (also written 0.9.1):** the protocol featuring the familiar exchange, queue, and binding model; this is the protocol used by Spring AMQP's standard `RabbitTemplate` and listener containers.
- **AMQP 1.0:** a newer messaging protocol standardized by OASIS/ISO, modeled around connections, sessions, links, transfers, and settlements. It is **not wire-compatible** with AMQP 0-9-1. RabbitMQ supports AMQP 1.0 as a core protocol starting in RabbitMQ 4.0.
- **RabbitMQ Stream protocol:** a dedicated binary protocol provided by RabbitMQ to publish to and read from **RabbitMQ streams** with high performance, offsets, replay, and stream-specific capabilities.

All three can operate on **the same RabbitMQ cluster**, yet **same broker does not mean same protocol, client API, or processing model**.

> **Foundational rule:** AMQP 0-9-1/AMQP 1.0/Stream protocol are *protocols*; classic queue, quorum queue, and stream are *message storage types*. Do not conflate these two lists.

## 2. Quick Comparison Table

| Criterion | AMQP 0-9-1 | AMQP 1.0 | RabbitMQ Stream protocol |
| --- | --- | --- | --- |
| Nature | Messaging protocol with exchanges, queues, and bindings in the protocol model | Messaging protocol based on connection/session/link and source/target addresses | RabbitMQ protocol optimized for stream logs |
| Standard/scope | AMQP 0-9-1 plus RabbitMQ extensions | OASIS standard, ISO/IEC 19464; interoperable with AMQP 1.0 brokers | Protocol tied to the RabbitMQ Streams ecosystem |
| Sending model | Publish to exchange + routing key | Send via sender link to target address; RabbitMQ maps addresses to broker topology | Producer appends to a stream or super stream |
| Receiving model | Consume from queue; consumer ack/nack | Receiver link receives deliveries; receiver settlement/disposition | Consumer reads log by offset; can replay data within retention |
| Flow control | Channels, prefetch/QoS, and broker-side flow control mechanisms | Link credit and per-link flow control | Credit/batching and stream client offset handling |
| Data storage | Typically classic/quorum queues; RabbitMQ also allows accessing stream queues | RabbitMQ supports accessing various queue/stream types depending on features and address | Streams and super streams; not used to directly read classic/quorum queues |
| Default TCP port | `5672` (TLS typically `5671`) | `5672` (TLS typically `5671`) | `5552` (TLS typically `5551`) |
| Typical Java client | RabbitMQ Java client; Spring AMQP `RabbitTemplate` | RabbitMQ AMQP 1.0 Java client or compatible AMQP 1.0 client | RabbitMQ Stream Java client; Spring `RabbitStreamTemplate` |
| Best suited for | Spring apps using exchanges/queues/acks and asynchronous business workflows | New apps wanting AMQP 1.0, fine-grained flow control, and standard interoperability | Large event logs, high throughput, multiple independent reader groups, replay |
| RabbitMQ requirement | Supported historically | Supported natively from RabbitMQ 4.0 | Stream storage is built into the broker; **stream protocol** is provided by the `rabbitmq_stream` plugin |

**About version naming:** in RabbitMQ documentation, "AMQP 0.9.1" and "AMQP 0-9-1" refer to the exact same protocol; the `0-9-1` spelling is common in official docs. AMQP 1.0 is **not** simply "AMQP 0.9.1 with extra features": they differ in frame structure, connection model, and client API surface.

**About version recommendations:** current RabbitMQ 4.x documentation recommends AMQP 1.0 when building new applications with suitable clients and features; AMQP 0-9-1 remains supported and continues to be essential across the traditional Spring AMQP ecosystem. Choose based on client capabilities, feature needs, and existing architecture rather than version numbers alone.

## 3. AMQP 0-9-1: Exchange, Queue, Binding, Routing Key

### 3.1. Routing Model

AMQP 0-9-1 defines the model Spring AMQP typically uses:

```mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] -->|"basic.publish<br/>exchange + routing key"| E["Exchange"]
    E -->|"matching binding"| Q1["Queue: email.q"]
    E -->|"matching binding"| Q2["Queue: audit.q"]
    Q1 -->|"basic.deliver"| C1["Email consumer"]
    Q2 -->|"basic.deliver"| C2["Audit consumer"]
```

1. Producer publishes a message to an **exchange** with a routing key.
2. The exchange uses its type and **bindings** to select one or more destination queues.
3. The broker stores the message in the queue according to queue/message properties and pushes deliveries to consumers.
4. Consumer processes the delivery, then confirms with `basic.ack` or rejects with `basic.reject`/`basic.nack` depending on strategy.

Direct, topic, fanout, and headers are common exchange types. The **default exchange** is a special case that enables publishing by queue name (routing key equals queue name); it does not remove the role of exchanges in the protocol.

### 3.2. Connection and Channel

An AMQP 0-9-1 client opens a **connection** to the broker, then uses multiple logical **channels** over that connection. Topology declaration, publishing, consuming, and delivery acknowledgement all occur on channels.

Key concepts for reliability:

- **Consumer acknowledgement:** indicates a delivery has been confirmed by the consumer; if the consumer disconnects before acking, the broker can redeliver unacknowledged messages.
- **Publisher confirm:** a RabbitMQ extension letting the publisher know the broker confirmed a publish; this mechanism is completely separate from consumer acks.
- **Publisher return:** together with the `mandatory` flag, detects messages that could not be routed to any queue.
- **Requeue and dead-letter:** the broker supports rejecting messages and routing them to a dead-letter exchange as configured; retries must be bounded to avoid loops.
- **Channel transactions:** AMQP 0-9-1 has `tx.select`/`tx.commit`/`tx.rollback`, though their cost and limits differ from database transactions. Do not assume they form a distributed transaction tying RabbitMQ and a DB together.

Spring AMQP example sending an order event:

```java
@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        rabbitTemplate.convertAndSend(
            "orders.exchange",  // exchange
            "orders.created",   // routing key
            orderId             // payload
        );
    }
}
```

For this example to work, the broker must have the `orders.exchange` exchange and at least one bound queue, or the application must declare the topology with `Queue`/`Exchange`/`Binding` and `RabbitAdmin`. Calling `convertAndSend` does not mean the consumer has finished processing the message.

A typical consumer:

```java
@RabbitListener(queues = "orders.email.q")
public void handleOrder(String orderId) {
    sendEmail(orderId);
}
```

This is `@RabbitListener` with a listener container speaking **AMQP 0-9-1**, not AMQP 1.0. In Spring listener container's `AUTO` acknowledge mode, the framework acks when the listener succeeds; processing errors trigger behavior depending on container, retry, requeue, and error handler settings.

### 3.3. When Should You Use It?

AMQP 0-9-1 fits when an application already uses Spring AMQP, `RabbitTemplate`, traditional queues, exchange routing, dead-letter exchanges, and standard confirmation setups. Connecting from Spring Boot is typically straightforward thanks to `spring-boot-starter-amqp`.

## 4. AMQP 1.0: Session, Link, Credit, Settlement

### 4.1. A Protocol Different in Structure and Semantics

AMQP 1.0 models message transfer between peers using **links**. A connection contains sessions; a session contains sender or receiver links.

```mermaid
flowchart LR
    A["AMQP 1.0 client"] -->|"TCP/TLS + SASL"| B["RabbitMQ"]
    subgraph S["One AMQP connection"]
      S1["Session"] --> L1["Sender link<br/>target address"]
      S1 --> L2["Receiver link<br/>source address"]
    end
    A -.-> S
```

Core terminology:

| Component | Role |
| --- | --- |
| **Connection** | Network connection and frame exchange between client and broker. |
| **Session** | Logical context inside a connection for multiplexing transfers. |
| **Sender/receiver link** | Unidirectional role-specific channel to transfer messages to a target or receive from a source. |
| **Source/target address** | Address used by the client; how it maps to queues/exchanges depends on the broker. |
| **Link credit** | Permission to send deliveries up to the quota granted by the receiver; supports backpressure. |
| **Disposition/settlement** | Mechanism for communicating delivery outcomes and settling delivery state. |

Unlike AMQP 0-9-1, **the AMQP 1.0 standard does not require a broker to have exchanges and bindings**. However, **RabbitMQ still has exchanges/queues/bindings internally**, so an AMQP 1.0 client connecting to RabbitMQ can still target those objects via **RabbitMQ addressing rules**. Do not apply another broker's AMQP 1.0 address syntax verbatim to RabbitMQ.

Conceptual example, not specific API syntax:

```text
AMQP 0-9-1:
  publish(exchange="orders.exchange", routingKey="orders.created")

AMQP 1.0:
  sender link -> target address
  send(message)
  RabbitMQ broker resolves target address -> exchange/routing
```

RabbitMQ's AMQP 1.0 addresses have their own format and changed between RabbitMQ 3.x and 4.x. When implementing, use the **v2 address format** recommended in current RabbitMQ documentation instead of inventing a URI from an exchange name.

### 4.2. How Does RabbitMQ Support AMQP 1.0?

Starting in RabbitMQ **4.0**, AMQP 1.0 is supported **natively**, without needing to enable a separate AMQP 1.0 plugin. Under default configuration, RabbitMQ can accept both AMQP 0-9-1 and AMQP 1.0 on port `5672`; the client sends a protocol header so the broker identifies the protocol. This is **same TCP port, different wire protocol**.

RabbitMQ requires **SASL** for AMQP 1.0 connections. Beyond username/password, authentication options depend on RabbitMQ configuration and client capabilities.

Two concepts particularly useful for reliable processing:

- **Link credit:** the consumer can control how many deliveries it receives; very useful for actively capping load per link.
- **Settlement/outcome:** receiver and sender negotiate delivery outcomes via corresponding states; do not equate all of these responses with AMQP 0-9-1's `basic.ack` API.

**Warning about transactions:** the AMQP 1.0 specification and RabbitMQ's specific level of support are not the same thing. RabbitMQ 4.x documentation notes limitations/lack of support for AMQP 1.0 transactions, whereas AMQP 0-9-1 has limited channel transactions. Always verify broker version and client support if transactions are a hard requirement.

### 4.3. Which Java Client Should You Choose?

Spring AMQP's `RabbitTemplate` uses the RabbitMQ Java client speaking **AMQP 0-9-1**. Upgrading the broker to RabbitMQ 4.x **does not automatically turn** `RabbitTemplate.convertAndSend(...)` calls into AMQP 1.0.

To use AMQP 1.0 in Java, choose a client supporting that protocol, such as the **RabbitMQ AMQP 1.0 Java client**, and implement sender/receiver links, addressing, flow control, and settlement per the client's API docs. You can use Spring to manage AMQP 1.0 client beans, yet do not confuse those beans with AMQP 0-9-1 `RabbitTemplate`/listener containers.

AMQP 1.0 is useful when new applications need fine-grained flow control or want a standard protocol across multiple messaging systems, while accepting differences in client APIs and RabbitMQ-supported features.

## 5. RabbitMQ Stream Protocol: Reading Logs by Offset

### 5.1. How Does a Stream Differ from a Regular Work Queue?

A **RabbitMQ stream** is a durable, replicable *append-only log*. Producers append messages to the log; consumers read starting from a chosen position (**offset**). A consumer reading/finishing processing **does not immediately delete the message** from the log. Data is kept according to a retention policy such as age or size, allowing multiple consumers to read independently and replay data within retention.

Simple comparison:

```text
Regular work queue
  [m1][m2][m3] -> Consumer -> ack -> message is deleted from queue

RabbitMQ Stream
  offset:   0    1    2    3
  log:     [m1] [m2] [m3] [m4] ...
             ^             ^
        Consumer A      Consumer B
  Both consumers pick their own read positions without erasing each other's data.
  Old data is evicted by retention, regardless of whether A/B finished reading.
```

This addresses needs such as:

- **Replay** after fixing consumer code or rebuilding reports.
- **Multiple consumer groups** reading the same event log without duplicating queues per group.
- **High throughput and large backlogs** stored as an append-only log.
- **Super streams** partitioning data for scale; ordering is preserved within each partition, not as a single global order by default.

### 5.2. Protocol and Queue Type Are Not the Same

RabbitMQ has a **stream queue type** (e.g., declared with `x-queue-type=stream`) inside the broker. Meanwhile, the **RabbitMQ Stream protocol** is a **dedicated connection protocol** for streams, typically exposed via the `rabbitmq_stream` plugin on TCP port `5552`.

Stream data in RabbitMQ can be accessed using:

1. **AMQP 0-9-1**, with conditions/limitations when treating a stream as a queue type.
2. **AMQP 1.0**, according to RabbitMQ's supported features and addressing rules.
3. **RabbitMQ Stream protocol**, usually the best choice to take full advantage of offset tracking, throughput, and stream-native features.

Therefore, **"using a stream queue" does not prove "the client is using the Stream protocol."** Conversely, opening a connection to port `5552` with a RabbitMQ Stream client is connecting via the Stream protocol.

```mermaid
flowchart TB
    subgraph Clients["Java Application"]
      A["RabbitTemplate<br/>AMQP 0-9-1"]
      B["AMQP 1.0 Java client"]
      C["RabbitStreamTemplate<br/>Stream protocol"]
    end
    subgraph Broker["RabbitMQ broker"]
      X["Exchange / routing"]
      Q["Classic / Quorum queues"]
      ST["Stream queue (append-only log)"]
    end
    A -->|"5672"| X
    B -->|"5672 / AMQP 1.0 address"| X
    X --> Q
    X --> ST
    C -->|"5552 / rabbitmq_stream plugin"| ST
```

The diagram illustrates common flows, not every possible path; in particular, AMQP 1.0 sending/receiving depends on addressing, and converting messages across protocols has limitations.

### 5.3. Offset, Retention, and Confirmation

Three mechanisms not to confuse:

| Mechanism | Practical Meaning |
| --- | --- |
| **Offset** | Position in the log where a consumer starts or resumes reading. Can start from beginning, end, a specific offset, or a timestamp depending on client features. |
| **Offset tracking** | Persisting consumer progress so it knows where to resume on reconnect; you must decide when to store it relative to business processing. |
| **Retention** | Pruning old data by time/size; read messages remain until retention expires. |

With streams, error-handling patterns based on **classic queue dead-letter exchanges, TTL, or priorities** cannot be applied mechanically: stream queues have a different feature set, and RabbitMQ does not support dead-letter exchanges on streams in the traditional queue sense. If a record is corrupted, the consumer needs a skip/quarantine strategy, separate error event logging, appropriate offset storage, or a compensating flow.

The Stream protocol also supports **publisher-side deduplication** when using a producer name with monotonically increasing publishing IDs. This is useful when resending after a disconnect, yet it does not by itself guarantee every consumer side effect (sending email, writing DB, calling APIs) runs only once.

### 5.4. Spring AMQP Has Dedicated APIs for RabbitMQ Streams

In Spring AMQP, the `spring-rabbit-stream` module provides APIs such as:

- `RabbitStreamTemplate` for publishing with the RabbitMQ Stream client.
- `StreamListenerContainer` and `StreamRabbitListenerContainerFactory` for consuming streams.
- `StreamAdmin` or matching topology declaration mechanisms to create streams.

Conceptual bean example (assuming `spring-rabbit-stream` is added, the stream client's `Environment` is configured/initialized, the `orders.events.stream` stream already exists, and the Stream plugin is enabled):

```java
@Configuration
public class OrderStreamConfig {

    @Bean
    RabbitStreamTemplate orderStreamTemplate(
            com.rabbitmq.stream.Environment streamEnvironment) {
        return new RabbitStreamTemplate(
            streamEnvironment, "orders.events.stream");
    }

    @Bean
    RabbitListenerContainerFactory<StreamListenerContainer>
    orderStreamListenerFactory(
            com.rabbitmq.stream.Environment streamEnvironment) {
        StreamRabbitListenerContainerFactory factory =
            new StreamRabbitListenerContainerFactory(streamEnvironment);
        return factory;
    }
}
```

Publisher and listener:

```java
@Service
class OrderStreamPublisher {
    private final RabbitStreamTemplate template;

    OrderStreamPublisher(RabbitStreamTemplate template) {
        this.template = template;
    }

    public CompletableFuture<Boolean> publish(String orderId) {
        return template.convertAndSend(orderId);
    }
}

@Component
class OrderStreamListener {
    @RabbitListener(
        queues = "orders.events.stream",
        containerFactory = "orderStreamListenerFactory"
    )
    void onEvent(String orderId) {
        System.out.println("Processed from stream: " + orderId);
    }
}
```

**Implementation note:** this code is abbreviated to highlight **API differences**, omitting imports, `Environment` setup, stream declaration, and offset configuration. For a stream listener, you must configure an appropriate consumer customizer and offset/progress strategy; the method uses `@RabbitListener` yet runs on a **stream listener factory**, so it does not behave like a regular queue listener.

Example declaring a stream queue via Spring AMQP:

```java
@Bean
Queue orderEventsStream() {
    return QueueBuilder.durable("orders.events.stream")
            .stream()
            .build();
}
```

This bean only **describes** the stream queue. To declare it successfully, `RabbitAdmin` must be triggered on an AMQP connection, or you must use `StreamAdmin`/admin tools. If an application uses **only** the Stream protocol, do not assume `RabbitAdmin` runs automatically without an AMQP connection.

## 6. How Far Can Protocols Interoperate?

RabbitMQ can allow one application to **publish over one protocol** and another application to **consume over a different protocol**, within what each queue type supports. However, the broker must **convert message representations** between formats when needed.

Example:

```text
Service A
  RabbitTemplate --(AMQP 0-9-1)--> RabbitMQ exchange
                                      |
                                      v
                               stream queue
                                      |
Service B                             |
  RabbitMQ Stream client <------------+
  (reads by offset)
```

Here two clients communicate using **two different protocols** yet read data converted/stored by the broker. This is helpful when migrating gradually from queues to event logs, but you must thoroughly test message bodies, content types, complex headers, data types, and metadata. Not every message property is preserved identically across protocol conversion.

Key technical boundaries to keep in mind:

- **Same TCP port does not mean same protocol:** AMQP 0-9-1 and AMQP 1.0 can both use `5672` via version negotiation, yet their client libraries remain different.
- **Same queue type does not mean same protocol:** a stream queue can be accessed from AMQP clients within supported limits, though the Stream protocol exposes full native stream capabilities.
- **Same message body does not guarantee same message properties:** verify encoding, headers, routing metadata, and schema requirements.
- **Consumer ack differs from storing an offset:** acks apply to queue deliveries, whereas storing an offset in a stream tracks read position. Each mechanism has its own confirmation timing and failure modes.
- **No protocol alone guarantees "exactly once" for the entire application:** you still need idempotency, replay controls, DB/outbox transactions, or appropriate mechanisms.

## 7. Choosing a Protocol for Real-World Problems

Suppose a sales system emits an `OrderCreated` event and has three processing scenarios.

| Problem | Viable Choice | Primary Reason |
| --- | --- | --- |
| Send emails asynchronously; each order must be handled by one worker in a pool | AMQP 0-9-1 + quorum/classic queue + Spring AMQP | Familiar exchange routing, ack, retry, and DLQ; fits work queues |
| Build a new Java app on RabbitMQ 4.x needing per-link credit control and AMQP 1.0 standard | AMQP 1.0 client | Modern sender/receiver link, settlement, and flow control model |
| Retain order events long-term for multiple independent reader groups with replay | RabbitMQ stream + Stream protocol | Append-only log, retention, offsets, throughput, and replay |
| Keep existing Spring AMQP producer while downstream needs event replay | AMQP 0-9-1 publish to stream queue; native Stream protocol consumer | Enables staged migration; requires testing metadata conversion |
| Fan out to a small set of services needing independent event receipt | Topic/fanout exchange and separate queues over AMQP 0-9-1 | Simpler topology without needing streams |
| Partition high-throughput events with ordering within each partition | Stream protocol + super stream | Partitioning scales load at the cost of designing routing and ordering |

Do not choose streams merely because they "sound faster." Determine whether you actually need **replay**, **retention**, **multiple independent readers**, and **large backlogs**. Conversely, you do not need to rewrite every existing Spring AMQP application just because RabbitMQ 4.x added AMQP 1.0: switching client protocols impacts topology, confirmation APIs, error handling, and operations.

## 8. Lab Exercise to Distinguish the Three Connection Modes

A short lab can use the same RabbitMQ 4.x instance and three Java apps/snippets, running **separate experiments**.

### Part A — AMQP 0-9-1: Routing Through an Exchange

1. Declare direct exchange `orders.exchange`, queue `orders.email.q`, and binding key `orders.created`.
2. Call `RabbitTemplate.convertAndSend("orders.exchange", "orders.created", "order-101")`.
3. Use `@RabbitListener(queues = "orders.email.q")` and observe message receipt.
4. Intentionally change to a wrong routing key: verify the message has no matching binding, enabling publisher returns/mandatory to detect it.
5. Throw an exception in the listener; observe requeue/ack behavior and queue retry/DLQ settings.

**What to recognize:** the publisher talks to an exchange, the consumer talks to a queue, and `RabbitTemplate` operates over AMQP 0-9-1.

### Part B — AMQP 1.0: Looking at Links and Settlement

1. Use the RabbitMQ AMQP 1.0 Java client compatible with your RabbitMQ version.
2. Establish an AMQP 1.0 connection to `5672` with SASL.
3. Configure sender link target address and receiver link source address using **RabbitMQ AMQP 1.0 address v2**.
4. Publish/receive messages and observe settlement outcomes; experiment with adjusting link credit.
5. Compare the operation code against the `RabbitTemplate` app in Part A.

**What to recognize:** there is no `basic.publish`/`basic.ack` in the AMQP 1.0 API; you work with link, transfer, outcome, and settlement semantics. Not seeing the word "exchange" in the client API does not mean RabbitMQ dropped exchanges on the broker side.

### Part C — Stream Protocol: Replaying Events

1. Enable the `rabbitmq_stream` plugin if not already enabled; allow port `5552` from the application.
2. Declare stream queue `orders.events.stream` with a controlled retention policy.
3. Use the Stream Java client or `RabbitStreamTemplate` to publish three events: `order-101`, `order-102`, `order-103`.
4. Start a consumer from the beginning of the log; record the offsets and contents read.
5. Stop the consumer and start another consumer from the beginning of the log to replay events still within retention.
6. Test an offset-storage strategy, restart, and verify the resume position; simulate a processing error to verify idempotency.

**What to recognize:** reading an event from a stream does not remove it from the log; processing progress is tracked via offsets/consumer state, while old data is pruned by retention.

During the lab, you can inspect connections, consumers, queue/stream metrics, and publishes/confirms in the RabbitMQ Management UI (when the management plugin is enabled), alongside logs in the Spring application.

## 9. Frequently Confused Questions

**Is AMQP 1.0 "faster by default" than AMQP 0-9-1?** You cannot conclude that from version numbers. Throughput/latency depends on queue type, workload, client, credit/prefetch, batching, message size, and broker configuration. Benchmark under realistic application conditions.

**Does changing `spring.rabbitmq.port` to `5552` switch to the Stream protocol?** No. `RabbitTemplate` still speaks AMQP 0-9-1, so changing only the port causes protocol incompatibility. You need the Stream protocol client/plugin and APIs.

**Does declaring `QueueBuilder.stream()` turn a normal `@RabbitListener` into a native stream consumer?** No. That declares the **queue type**; to use the **Stream protocol**, use `StreamListenerContainer`/`StreamRabbitListenerContainerFactory`.

**Do streams have dead-letter exchanges and TTL like classic queues?** No. Streams use **retention** and do not support those mechanisms with classic queue semantics. Designing retries and poison-message handling requires a different approach.

**Does RabbitMQ 4.x require installing an AMQP 1.0 plugin?** No; starting in RabbitMQ 4.0, AMQP 1.0 is native. Conversely, connecting over the **RabbitMQ Stream protocol** requires the stream plugin.

**Does Spring AMQP support AMQP 1.0 through `RabbitTemplate`?** Standard `RabbitTemplate` uses AMQP 0-9-1. Using AMQP 1.0 requires a client supporting that protocol; Spring AMQP has a separate module supporting the RabbitMQ Stream client, which is a third protocol.

## 10. Key Takeaways as You Continue Learning Spring AMQP

Whenever you encounter an API or property in documentation, identify where it belongs:

- **`RabbitTemplate`, standard `@RabbitListener`, `Exchange`, `Binding`, `basic.ack`, `publisher confirms`:** AMQP 0-9-1 context and RabbitMQ's extensions.
- **`sender/receiver link`, `link credit`, `source/target address`, `disposition/settlement`:** AMQP 1.0 context.
- **`RabbitStreamTemplate`, `StreamListenerContainer`, `offset`, `retention`, `producer deduplication`, `super stream`:** RabbitMQ Streams context, especially when using the Stream protocol.

Whichever option you choose, the operational questions remain: when is a publish considered successful, when is processing marked complete, how are malformed messages handled, how are duplicate side effects prevented, and how are failures observed. The protocol defines **how the client talks to the broker**; business design defines **the reliability level of the entire system**.

### Official Documentation

- [RabbitMQ — Supported Protocols](https://www.rabbitmq.com/docs/protocols)
- [RabbitMQ — AMQP 1.0, version negotiation, address and feature comparison](https://www.rabbitmq.com/docs/amqp)
- [RabbitMQ — AMQP 0-9-1 specification](https://www.rabbitmq.com/amqp-0-9-1-protocol)
- [RabbitMQ — Streams and Super Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Networking and Protocol Ports](https://www.rabbitmq.com/docs/networking)
- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html)
