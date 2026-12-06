# Distinguishing JMS/Jakarta Messaging, Wire Protocols, and Broker Products

> **Chapter:** ActiveMQ Overview  
> **Scope:** Apache ActiveMQ Classic, Apache ActiveMQ Artemis, and Java applications exchanging asynchronous messages.

When starting with ActiveMQ, learners often run into three kinds of questions:

- “Does my application use **JMS** or **Jakarta Messaging**?”
- “Do the two systems communicate over **OpenWire, AMQP, STOMP, MQTT**, or another protocol?”
- “Is the server receiving and storing messages **ActiveMQ Classic** or **ActiveMQ Artemis**?”

These three questions belong to **three different layers**. JMS/Jakarta Messaging is a **Java API and programming specification**; OpenWire, AMQP, STOMP, MQTT, and Artemis Core are **wire protocols for data exchange on the network**; ActiveMQ Classic and Artemis are **broker software products** implementing message ingestion, routing, storage, and delivery. Identifying the right layer helps you choose clients, configure connections, design queues/topics, and troubleshoot without mixing up responsibilities.

## 1. The Big Picture: API, Protocol, and Broker

Consider an ordering system: the Order service emits an event when an order is created; the Inventory service receives it and deducts stock. Both services must continue running independently, so Order sends messages to a broker instead of calling Inventory synchronously.

```mermaid
flowchart LR
    A["Order Service (Java)"] --> B["JMS/Jakarta Messaging API"]
    B --> C["Provider client library"]
    C -- "Artemis Core over TCP; TLS if configured" --> D["ActiveMQ Artemis broker"]
    D --> E["Queue: orders"]
    E -- "Artemis Core" --> F["Inventory Consumer (Java)"]
    G["App in another language"] -- "AMQP 1.0 or STOMP, if configured" --> D
```

| Layer | Answers the Question | Examples | Who Defines It? |
|---|---|---|---|
| **API / programming model** | How does Java code send, receive, acknowledge, and transact messages? | `jakarta.jms.ConnectionFactory`, `JMSContext`, `JMSProducer`, `Queue`, `Topic` | JMS/Jakarta Messaging specification; implemented by provider |
| **Wire protocol** | How do client and broker encode frames, open sessions, and acknowledge over the network? | Artemis Core, OpenWire, AMQP 1.0, STOMP, MQTT | Each protocol's own specification |
| **Broker product** | Which process holds connections, manages addresses/queues, stores data, dispatches to consumers, and recovers from errors? | Apache ActiveMQ Classic, Apache ActiveMQ Artemis | Broker software and operational configuration |
| **Transport / link security** | Through which physical channel does data travel and how is it protected? | TCP, TLS, WebSocket | Transport and security layer |

A program can be **written against the Jakarta Messaging API**, while its client **speaks the Artemis Core protocol** to an **Artemis broker** over **TLS-protected TCP**. There is no contradiction: each term describes a separate layer.

**Core rule:** seeing `import jakarta.jms.*` only tells you which API the program compiles against; it does **not** by itself reveal the wire protocol on the network or the broker product behind it.

## 2. What Are JMS and Jakarta Messaging Really?

**JMS (Java Message Service)** is an API specification for Java applications exchanging messages through a *messaging provider*. The API standardizes concepts like connections, destinations, messages, producers, consumers, acknowledgments, selectors, and session transactions. The application calls API interfaces; the client library supplied by the provider performs the real operations.

After Java EE transitioned to the Jakarta EE ecosystem, the specification was renamed **Jakarta Messaging**. Renaming the specification and changing the Java package namespace happened at two separate milestones:

| Specification Line | Common Namespace | Key Point |
|---|---|---|
| JMS 1.1 | `javax.jms.*` | Classic API using `Connection`, `Session`, `MessageProducer`, `MessageConsumer` |
| JMS 2.0 | `javax.jms.*` | Adds simplified APIs like `JMSContext`, `JMSProducer`, and shared subscription support |
| Jakarta Messaging 2.0 (Jakarta EE 8) | `javax.jms.*` | Specification name moved to Jakarta while package remained `javax.jms` |
| Jakarta Messaging 3.0+ (from Jakarta EE 9) | `jakarta.jms.*` | Namespace moved to `jakarta.jms`; requires compatible client libraries |

Therefore, **JMS 2.0 does not mean `jakarta.jms`**, and “using Jakarta Messaging” alone is not enough to infer the namespace without knowing the version. An application importing `javax.jms.ConnectionFactory` cannot directly assign an object implementing only `jakarta.jms.ConnectionFactory`: they are distinct Java types. When migrating an application, align the **API dependency, client library, framework, and runtime**.

### 2.1. Important API Components

| Component | Meaning |
|---|---|
| `ConnectionFactory` | Creates connections/contexts to a messaging provider; standard interface, though instantiation, URLs, and protocol selection are usually client-specific |
| `JMSContext` | Simplified API introduced in JMS 2.0, combining connection/session roles and supporting `AutoCloseable` |
| `Queue` | Point-to-point destination: each message is processed by one consumer among competing consumers, upon successful delivery |
| `Topic` | Publish/subscribe destination: matching subscriptions can each receive events |
| `Message`, `TextMessage`, `BytesMessage` | Message and payload types; properties and headers carry metadata |
| `JMSProducer`, `JMSConsumer` | Send and receive messages via the simplified API |
| `JMSMessageID`, `JMSCorrelationID` | Headers supporting message identification and correlating messages within an exchange flow |
| `Message Selector` | Filter expression over headers/properties, such as `eventType = 'OrderCreated'` |

For example, Java code can depend on the `ConnectionFactory` interface without knowing the specific broker across most business logic. Yet creating the factory, configuring retries/failover, destinations, and administrative features remain **provider-dependent**. A “standard API” does not make every configuration, extension, or broker behavior identical.

### 2.2. Queue and Topic Are Distribution Models, Not Protocol Names

With a **queue**, two consumers `C1` and `C2` reading `orders` normally split the work: one message copy goes to **one** consumer that processes it successfully. If a consumer errors before acknowledgment, the broker may redeliver per policy.

With a **topic**, an `OrderCreated` event can be forwarded to both Inventory and Analytics subscriptions. A *non-durable* subscription usually receives only messages published while active; a **durable subscription** retains matching messages while the subscriber is temporarily disconnected, subject to broker configuration and retention limits. JMS 2.0 also has shared subscriptions, so topics cannot be simplified to “every consumer process always gets its own copy” under every setup.

```mermaid
flowchart TB
    P["Producer"] --> Q["JMS Queue: orders"]
    Q --> C1["Consumer A"]
    Q --> C2["Consumer B"]
    P2["Producer"] --> T["JMS Topic: order.events"]
    T --> S1["Subscription Inventory"]
    T --> S2["Subscription Analytics"]
```

In Artemis, broker structure is typically described using **address**, **queue**, and **routing type**:

- **Anycast:** messages are routed to one eligible queue; multiple consumers on that queue compete for work.
- **Multicast:** messages are routed to matching subscription queues; each subscription can receive a copy.

JMS `Queue` usually corresponds to anycast distribution and JMS `Topic` to multicast in an appropriate Artemis setup. This is a **mapping between the JMS model and Artemis's internal routing model**, not a definition of two new protocols. Calling `context.createQueue("orders")` creates a Java-side destination object and **does not guarantee** the queue already exists on the broker: the broker may require pre-provisioning or allow auto-creation per config.

## 3. Wire Protocols: How Does Data Travel Over the Network?

A **wire protocol** specifies how client and broker exchange frames/packets, metadata, connections, acknowledgments, and control signals. Two clients both exposing the JMS API can use **two different protocols**. Conversely, a non-Java application can still publish to the broker if it has a client for a protocol the broker supports.

| Protocol | Key Characteristics | Relationship to ActiveMQ and JMS | Common Use Cases |
|---|---|---|---|
| **OpenWire** | Binary protocol associated with ActiveMQ Classic | Native protocol of ActiveMQ Classic clients; Artemis can enable OpenWire compatibility, though that does not imply 100% parity with every Classic feature | Existing Java systems on ActiveMQ Classic or needing Classic clients |
| **Artemis Core** | Native binary protocol of ActiveMQ Artemis | Commonly used by Artemis JMS/Jakarta Messaging clients; an implementation protocol, not a JMS version | Java applications connecting directly to Artemis |
| **AMQP 1.0** | Open messaging protocol standard with links, transfers, and settlements | Artemis can accept AMQP 1.0; a JMS-over-AMQP client (e.g., an appropriate version of Apache Qpid JMS) can expose the JMS/Jakarta Messaging API over this protocol | Polyglot integration or ecosystems with AMQP 1.0 clients |
| **STOMP** | Simple text-frame protocol | Supported by Artemis and Classic if connector/acceptor enabled; STOMP itself does not provide the full JMS API | Scripts, simple apps, STOMP clients |
| **MQTT** | Lightweight publish/subscribe protocol with QoS and its own topics | Supported by Artemis; MQTT QoS does not map one-to-one to JMS acknowledgments or transactions | Devices, telemetry, IoT |

**Do not equate AMQP 1.0 with AMQP 0-9-1.** They are different protocol versions and are not wire-compatible with each other. For example, RabbitMQ is widely known for AMQP 0-9-1, whereas connecting to Artemis over AMQP 1.0 requires a client speaking **AMQP 1.0**. Saying “AMQP” alone is insufficient to verify compatibility.

Similarly, **TCP** is the transport channel, **TLS** secures the channel, and **WebSocket** can carry an application protocol. They are not substitutes for JMS, OpenWire, or AMQP. A URL like `tcp://broker:61616` describes only the endpoint and transport; it **cannot confirm** which protocol a port speaks, because a broker acceptor can be configured for one or several protocols.

### 3.1. A Protocol Does Not Determine All Business Behavior

Suppose Order sends `OrderCreated` over AMQP 1.0 and Inventory uses JMS over Artemis Core to receive it. The broker **can** bridge these two connections if protocol, address, routing, content format, message type, and metadata mapping align. Still, verify in testing:

1. Do destination names or addresses map to the exact same address/queue?
2. Are content type, encoding, and body type understood properly by the consumer?
3. Are headers, properties, selectors, expiration, priority, transactions, and acknowledgments translated consistently?
4. Do subscriptions, durable storage, and retries work as required?

Broker “support for AMQP and JMS” **does not** guarantee lossless conversion of every message type, property, and extension.

## 4. ActiveMQ Classic and ActiveMQ Artemis: Two Broker Products

**Apache ActiveMQ Classic** and **Apache ActiveMQ Artemis** both belong to the Apache ActiveMQ ecosystem, yet they are **two broker lines with distinct architectures, configuration, and native clients**. Never treat “Artemis = renamed or newer version of Classic”.

| Criterion | ActiveMQ Classic | ActiveMQ Artemis |
|---|---|---|
| Nature | Long-established broker in the ActiveMQ Classic line | Broker with its own architecture in the Artemis line |
| Typical native protocol | OpenWire | Artemis Core |
| Other protocol support | Supports transports/protocols depending on config and version, such as AMQP, STOMP, MQTT | Supports Artemis Core, AMQP 1.0, STOMP, MQTT, and OpenWire via matching acceptors |
| Destination modeling | ActiveMQ Classic queue/topic concepts and associated policies | Addresses, queues, anycast/multicast routing types; provides JMS queue/topic mapping |
| Typical Java client libraries | Clients provided by ActiveMQ Classic, with API namespace per version/artifact | Artemis clients for `javax.jms` or `jakarta.jms` depending on artifact/version |
| System migration | Must verify URIs, protocols, security, persistence, destinations, policies, plugins, and used features | Can accept OpenWire connections for compatibility, yet real behavior and operations must still be tested |

Common Java package names also differ:

```text
ActiveMQ Classic: org.apache.activemq.ActiveMQConnectionFactory
ActiveMQ Artemis: org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory
```

Both classes share the simple name `ActiveMQConnectionFactory` while residing in **different packages**. Beyond identifying which product a class belongs to, verify whether your artifact version implements `javax.jms.ConnectionFactory` or `jakarta.jms.ConnectionFactory`.

A broker runs as its own process and handles many responsibilities **outside** the JMS API specification: storage file management, quotas, addresses, permissions, retry/redelivery, dead-letter queues (DLQ), clustering, high availability, monitoring, upgrades, and backups. JMS defines how applications interact with the provider; configuring all those features depends on the broker product and version.

## 5. Java Example: Jakarta Messaging API on ActiveMQ Artemis

This example highlights **three layers in one program**: importing `jakarta.jms` (API), instantiating Artemis's `ActiveMQConnectionFactory` (client provider), and sending/receiving through a running Artemis broker (typically speaking Artemis Core over a configured TCP endpoint).

**Prerequisites:**

- A JDK compatible with your chosen Artemis client; project dependency `org.apache.activemq:artemis-jakarta-client` at a matching version.
- A running Artemis broker listening at the endpoint set in `BROKER_URL`; `tcp://localhost:61616` only applies if the broker actually configures that port.
- A user granted send and consume permissions on the `orders` destination. The queue must be pre-created or allowed by the broker's auto-create policy.
- Set `BROKER_USER` and `BROKER_PASSWORD` in the runtime environment; never embed secrets in source code.

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public class OrderMessagingDemo {
    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
                (!"send".equals(args[0]) && !"receive".equals(args[0]))) {
            throw new IllegalArgumentException("Choose send or receive");
        }

        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://localhost:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                    "Need BROKER_USER and BROKER_PASSWORD");
        }

        // Factory belongs to Artemis; variable type is the Jakarta Messaging interface.
        ConnectionFactory factory = new ActiveMQConnectionFactory(brokerUrl);

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
            Queue orders = context.createQueue("orders");

            if ("send".equals(args[0])) {
                TextMessage message = context.createTextMessage(
                        "{\"orderId\":\"O-1001\",\"status\":\"CREATED\"}");
                message.setStringProperty("eventType", "OrderCreated");
                context.createProducer()
                        .setDeliveryMode(DeliveryMode.PERSISTENT)
                        .send(orders, message);
                System.out.println("Sent order O-1001");
            } else {
                // Selector filters by message property, not JSON body.
                JMSConsumer consumer = context.createConsumer(
                        orders, "eventType = 'OrderCreated'");
                Message message = consumer.receive(10_000L);

                if (message instanceof TextMessage) {
                    String body = ((TextMessage) message).getText();
                    System.out.println("Received: " + body);
                } else if (message == null) {
                    System.out.println("Timed out, no message yet");
                } else {
                    System.out.println("Received non-TextMessage");
                }
            }
        }
    }
}
```

Run in `send` mode to produce a message, then run `receive` in another process to consume it. If the queue is empty, `receive(10_000L)` returns `null` after waiting up to 10 seconds. You can run multiple consumers concurrently to observe queue work distribution.

Reading the example by layer:

1. **API:** `ConnectionFactory`, `JMSContext`, `Queue`, `TextMessage`, and `JMSConsumer` all belong to `jakarta.jms`.
2. **Provider/client:** `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory` is the Artemis-supplied implementation.
3. **Protocol/transport:** the Artemis client connects to the broker URL; in typical configurations the native client communicates via **Artemis Core over TCP**. TLS connections require the matching URL/certificates and acceptor.
4. **Broker:** the Artemis process handles authentication, authorization, resolving the `orders` queue, storage, and dispatch.

**Two important limitations:** `DeliveryMode.PERSISTENT` requests durable delivery, yet final data safety depends on persistence, broker configuration, and failure scenarios. `AUTO_ACKNOWLEDGE` works well to illustrate the API; with synchronous `receive()`, acknowledgment may happen once the receive call succeeds **before** downstream business logic finishes. Therefore, do not treat printing to the console in this demo as a full reliable order-processing workflow.

### 5.1. If You Change Broker or Protocol, Where Does Code Change?

If you switch from the native Artemis client to a JMS client speaking AMQP 1.0, the application **can keep** most logic built against `jakarta.jms`, while swapping the **client dependency, factory, and endpoint configuration**. Moving to ActiveMQ Classic likewise requires picking the right client artifact, namespace, and compatible protocol. Even when reusing interfaces, destination behavior, failover, selectors, or policies still need verification and testing.

Conversely, if you keep the Artemis broker and replace the Java app with JavaScript or Python using STOMP/AMQP, the client **does not use** `jakarta.jms` at all. It calls that language library's own API and speaks a protocol supported by both sides.

## 6. Which Layer Do Acknowledgment, Transaction, Redelivery, and DLQ Belong To?

This is the easiest place to get confused when designing reliable systems. The **JMS API** defines acknowledgment and transaction concepts; the **wire protocol** defines matching commands/frames; the **broker** determines state persistence and enforces redelivery, retry, and DLQ policies. The layers cooperate without being identical.

| Mechanism | Part Belonging to JMS/Jakarta Messaging API | What Still Depends on Broker/Client |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | Session/context auto-acknowledges on successful receive per JMS semantics | Internal timing, network-drop recovery, and redelivery policy |
| `CLIENT_ACKNOWLEDGE` | Application calls `message.acknowledge()` | Within a session, this normally acks **all** unacked messages consumed by that session, not inherently one message |
| `DUPS_OK_ACKNOWLEDGE` | Allows deferred acknowledgment, permitting duplicates | Degree of deferral and recovery behavior |
| `SESSION_TRANSACTED` | `commit()` confirms JMS operations in the session transaction; `rollback()` aborts and makes messages eligible for redelivery | Backoff, max redelivery attempts, post-threshold routing, journal/persistence |
| **DLQ** | Not a standardized destination type or behavior defined uniformly by JMS | DLQ name, dead-letter policy, error types, attempt counts, and handling are completely product/config-specific |

For a consumer needing to run business logic before confirming, use a transacted context:

```java
// Illustrates processing flow; factory, user, and password created as above.
try (JMSContext ctx = factory.createContext(
        user, password, JMSContext.SESSION_TRANSACTED)) {
    Queue queue = ctx.createQueue("orders");
    Message message = ctx.createConsumer(queue).receive(10_000L);

    if (message != null) {
        try {
            // Execute business logic with duplicate checking here.
            processOrderIdempotently(message);
            ctx.commit();   // Confirm JMS transaction after processing.
        } catch (Exception ex) {
            ctx.rollback(); // Message may be redelivered per policy.
            throw ex;
        }
    }
}
```

This is a **flow illustration**, where `processOrderIdempotently` is a business method you implement yourself. `ctx.commit()` ensures transactionality **only within the JMS session scope**. If your business logic writes to a separate database, the JMS commit and database commit **do not automatically form an atomic transaction**. Design idempotency using order IDs/business message IDs, or adopt an appropriate transaction/outbox/inbox strategy.

Failure scenario:

1. Consumer reads `O-1001` and writes the result to the database.
2. The process dies **before** committing the JMS transaction.
3. The broker may redeliver `O-1001` to another consumer.
4. Without deduplication, the system could deduct stock twice.

That is why “broker supports persistent delivery” or “MQTT QoS 2” is **not** enough to deduce **exactly-once processing** end-to-end across application and database. In operations, verify retry/redelivery policy, DLQ, message retention lifetime, queue depth monitoring, consumer lag, authentication, TLS, and send/receive permissions on your actual broker.

## 7. Reading Architecture Diagrams and Connection Errors with Precise Terminology

### 7.1. Four Illustrative Architectures

| Architecture | Application API | Typical Wire Protocol | Broker |
|---|---|---|---|
| Java producer/consumer with Classic client | JMS via `javax.jms` or artifact-matching API | OpenWire | ActiveMQ Classic |
| Java producer/consumer with Artemis Jakarta client | Jakarta Messaging via `jakarta.jms` | Artemis Core | ActiveMQ Artemis |
| Java app using an AMQP 1.0–based JMS client | JMS/Jakarta Messaging per client version | AMQP 1.0 | Broker supporting AMQP 1.0, e.g., Artemis |
| A Python/JavaScript service using a STOMP client | STOMP library's own API, **not Java JMS** | STOMP | Broker with STOMP enabled |

Each row is a **valid combination when choosing matching versions and configuration**, not a claim that every broker enables every combination by default.

### 7.2. Troubleshooting by Layer

| Symptom | Which Layer to Check First? | What to Verify |
|---|---|---|
| Compiler error: `javax.jms` does not convert to `jakarta.jms` | **API/dependency** | Source imports, API jar, client artifact, framework version |
| Handshake fails or connection drops immediately | **Protocol/transport** | URL, port, acceptor, enabled protocols, TCP/TLS, certificates, and credentials |
| Producer sends successfully but consumer receives nothing | **Destination/routing** | Queue/topic, Artemis address, anycast/multicast, auto-create, selector, subscription, and permissions |
| Message redelivered after consumer errors | **Acknowledgment/transaction** | Commit/rollback, ack timing, redelivery policy, idempotency |
| Message moved to DLQ | **Broker policy** | Attempt count, consumer error, dead-letter address, delay, and replay mechanism |
| Classic app moved to Artemis behaves differently | **Client + broker semantics** | OpenWire compatibility features, virtual destinations, selectors, persistence, security, and failover |

Examples of precise phrasing in documentation:

- Vague: “The service connects to JMS on port 61616.”
- Clearer: “The Java service uses the Jakarta Messaging API with the Artemis client speaking Artemis Core over a TCP endpoint configured on the Artemis broker.”
- Vague: “Just use AMQP and it's automatically compatible with JMS.”
- Clearer: “The client supports AMQP 1.0 and the broker exposes an AMQP 1.0 acceptor; if the app uses JMS, it needs a JMS client library implementing that API and verified destination/message mapping.”

## 8. Choosing Technology from Real Requirements

Do not start with “JMS or ActiveMQ?” because they are not mutually exclusive choices. Decide step by step:

1. **Which language and API does the app use?** If Java needs standard messaging, choose `jakarta.jms` (or `javax.jms` for legacy systems) and a client supporting that namespace.
2. **Which parties must communicate?** Java-only can use the native client. Polyglot setups may favor open protocols like AMQP 1.0, verifying support on every client and broker.
3. **Which broker fits?** Evaluate Classic vs. Artemis based on existing systems, features actually needed, protocol support, queue/topic model, performance, persistence, HA, management tooling, and migration cost.
4. **What defines successful processing?** Specify when ack/commit happens, whether duplicates are tolerated, timeouts/retries, DLQs, and deduplication strategy.
5. **How will it operate?** Verify authorization, TLS, resource limits, capacity, backlogs, metrics, backup/restore, and failover testing before production.

For the order-processing problem, a solid setup might be **Java + Jakarta Messaging + Artemis client + Artemis Core + ActiveMQ Artemis**, with producers sending persistent messages to queues, consumers using transactions/idempotency, and operators monitoring backlogs and DLQs. If a non-Java service joins, add an AMQP 1.0 acceptor and test mapping instead of forcing that service onto JMS.

## 9. Misconceptions to Avoid

| Misconception | Correct Understanding |
|---|---|
| “JMS is a TCP protocol.” | JMS/Jakarta Messaging is an API specification; the client implements a concrete wire protocol. |
| “`jakarta.jms` is JMS 2.0.” | JMS 2.0 uses `javax.jms`; the `jakarta.jms` namespace arrived in Jakarta Messaging 3.0. |
| “Artemis is just a newer version of ActiveMQ Classic.” | They are two broker lines with different architectures and config models; migration requires testing. |
| “A Queue is the same as an Artemis address.” | JMS Queue is an API destination; Artemis distinguishes addresses, queues, and routing types. |
| “Port 61616 guarantees OpenWire.” | A port is just an endpoint; protocol depends on the acceptor and client library. |
| “AMQP means any AMQP client can talk to any AMQP broker.” | You must match protocol versions, e.g., AMQP 1.0 differs from AMQP 0-9-1. |
| “Persistent messages guarantee zero business loss and zero duplicates.” | Persistence provides broker-level crash durability per config; you still must manage acks, transactions, idempotency, and external durability. |
| “Calling `createQueue` ensures the broker creates the queue.” | The call creates an API destination handle; broker resource creation depends on auto-create/provisioning policies. |

## 10. Checklist When Reading Docs or Designing Integrations

Whenever you encounter a term, identify which question it answers:

- **JMS/Jakarta Messaging:** *Which Java interfaces does the application program against?*
- **OpenWire/Artemis Core/AMQP 1.0/STOMP/MQTT:** *Which frame rules do endpoints exchange?*
- **ActiveMQ Classic/ActiveMQ Artemis:** *Which software process ingests, stores, routes, and delivers messages?*
- **TCP/TLS/WebSocket:** *Over which channel are messages carried and secured?*
- **Queue/topic and anycast/multicast:** *Which consumer groups receive copies or compete for messages?*
- **Ack/commit/redelivery/DLQ:** *How does the system handle success, errors, and redelivery?*

For reliable integration, document **all of the API, client version, protocol, endpoint, broker, topology, and failure policy**. That foundation prepares you for building Java producers/consumers, handling acknowledgments, transactions, redelivery, DLQs, security, and operating ActiveMQ Classic or Artemis in asynchronous systems.
