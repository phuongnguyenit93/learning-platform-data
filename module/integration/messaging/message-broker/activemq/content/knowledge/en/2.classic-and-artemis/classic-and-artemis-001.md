# Distinguishing ActiveMQ Classic and Artemis in Architecture, Configuration, and Ecosystem

> **Chapter:** Classic and Artemis  
> **Scope:** Apache ActiveMQ Classic and Apache ActiveMQ Artemis in asynchronous messaging systems using queues, topics, and JMS. The lesson focuses on understanding differences in broker architecture, how message destinations are declared, configuration, protocols, management tools, and the implications for deployment, operations, or migration.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why ActiveMQ Classic and ActiveMQ Artemis are two distinct brokers within the same Apache ActiveMQ ecosystem, rather than merely two modes of a single piece of software.
2. Describe the message flow through the **destination** model in Classic and the **address → queue** model in Artemis.
3. Distinguish **queue**, **topic**, **anycast**, **multicast**, and **subscription**, and choose the appropriate routing approach for a real-world scenario.
4. Identify common configuration files, connection protocols, persistence mechanisms, HA options, and management tools for each broker.
5. Write a Java producer/consumer using JMS and identify what needs to be checked when changing brokers or library versions.
6. Plan tests for acknowledgment, transactions, redelivery, dead-letter queues (DLQ), security, and migration.

## 2. Background: Two Branches, One Messaging Problem

A message broker receives messages from a **producer**, stores or routes them, and delivers them to a **consumer**. As a result, an order creation service does not have to wait synchronously for the email, invoicing, or inventory update services.

**Apache ActiveMQ Classic** (often referred to as ActiveMQ 5.x or Classic) is a long-standing broker closely tied to the **JMS destination** model and the Java/JMS application ecosystem, especially applications using OpenWire, Spring, and XML configurations that have been running for many years.

**Apache ActiveMQ Artemis** is a different broker, with technical origins in HornetQ and developed around a core **address/queue/routing type** model. Artemis provides JMS for Java applications while also supporting multiple other messaging protocols. The name "Artemis" does not mean a binary drop-in upgrade that is fully compatible with every configuration and behavior of Classic.

In both cases, **JMS is the Java application-side API**: application code uses `ConnectionFactory`, `Session` or `JMSContext`, `MessageProducer`, and `MessageConsumer`. The broker is responsible for handling messages, but a shared API does not guarantee that every vendor extension on each broker will behave identically.

For example, an e-commerce system receives an `OrderCreated` request. A queue is appropriate when only one worker needs to process it once; a topic is appropriate when the email, analytics, and inventory services all need to receive their own copy of the event. Both brokers can satisfy this, but their internal configuration differs.

## 3. Quick Comparison Before Diving Deeper

| Aspect | ActiveMQ Classic | ActiveMQ Artemis |
|---|---|---|
| Central model | JMS **queue/topic destination**; the broker implements destination regions and broker processing chains | **Address**, **queue**, and **routing type** at the core; JMS is a layer mapped onto that model |
| Fan-out approach | Topics distribute to subscriptions; **Virtual Topics** combine a topic with per-consumer-group queues | A **multicast** address routes a message to matching subscription queues |
| Competing work distribution | Multiple consumers on one queue | An **anycast** address selects a target queue; multiple consumers on the same queue compete for messages |
| Main broker configuration file | Typically `conf/activemq.xml` using Spring/XBean along with auxiliary files | Typically `etc/broker.xml` in a **broker instance**, along with users/roles and bootstrap files |
| Common persistence | KahaDB; some deployments use JDBC persistence | Artemis's own journal, with file I/O implementations; paging and large-message storage |
| Typical protocols | OpenWire is the traditional protocol; transport connectors for AMQP, STOMP, MQTT, etc., depending on config/version | CORE, AMQP 1.0, OpenWire, STOMP, MQTT, etc., via corresponding acceptors |
| Scaling / broker linking | Network of Brokers, master/slave modes, and store/lock mechanisms depending on version | Clustering, redistribution, grouping, and primary/backup HA via shared store or replication |
| Administration | JMX, Web Console, and Classic CLI/scripts | Management API/JMX, Web Console, Artemis CLI, and built-in metrics |
| Common use cases | Existing JMS/OpenWire applications relying on Virtual Topics or specific destination policies | New deployments needing address–queue separation, multiple protocols, and Artemis-designed HA/clustering |

**Do not infer performance solely from the broker name.** Throughput, latency, RAM/disk usage, and behavior under slow consumers depend on message size, durability, consumer count, acknowledgment, transactions, storage, networking, and load-testing methodology. A fair comparison requires benchmarking the exact same workload and data-durability guarantees.

## 4. The Most Important Difference: Destination vs. Address/Queue

### 4.1. Classic Views Messages Through Destinations

In Classic, a producer sends to a **queue** or a **topic**:

- **Queue:** each message is delivered to one consumer among the competing consumers on that queue; if a consumer fails before acknowledging, the message may be redelivered.
- **Topic:** each eligible subscription receives a copy; a **non-durable subscription** typically receives messages only while connected, whereas a **durable subscription** retains the right to receive messages while the subscriber is absent, subject to the subscription contract and configured limits.
- **Virtual Topic:** a Classic-specific mechanism commonly using a topic named like `VirtualTopic.Orders` and queues named like `Consumer.Billing.VirtualTopic.Orders`, `Consumer.Email.VirtualTopic.Orders` so each group has its own backlog and competing consumers.

Illustrative diagram:

```mermaid
flowchart LR
    P["Producer"] --> T["Classic: topic Orders"]
    T --> B["Subscription: Billing"]
    T --> E["Subscription: Email"]
    B --> B1["Billing consumer"]
    E --> E1["Email consumer"]
    QP["Job producer"] --> Q["Classic: queue Jobs"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
```

Two workers reading from queue `Jobs` are not guaranteed an even 50/50 split. Distribution is affected by prefetch, processing speed, priority, selectors, and dispatch policies.

### 4.2. Artemis Separates Address from Queue

In Artemis, **a producer sends to an address**. The broker applies a **routing type** to route the message to the appropriate queue(s). Consumers **read from a queue**, either directly or through JMS mapping:

- **Anycast:** a message is routed to **one** matching anycast queue on the address. If there is only one queue, this behaves like a familiar work queue. If there are multiple anycast queues on the same address, this is not a broadcast.
- **Multicast:** a message is routed to **every** matching multicast queue on the address; each queue can serve a subscription or consumer group.
- An address can have both anycast and multicast queues, but sharing a name and routing mechanism must be explicitly controlled, especially when multiple protocols send to the same address.
- Artemis supports **Fully Qualified Queue Names (FQQN)** in the form `address::queue` in supported protocols and contexts to target a specific queue; do not assume every JMS client or protocol shares the same syntax and behavior.

```mermaid
flowchart LR
    P1["Producer: OrderCreated"] --> A["Artemis address: orders.events"]
    A -->|multicast| QE["Queue: email.sub"]
    A -->|multicast| QB["Queue: billing.sub"]
    QE --> E["Email consumer"]
    QB --> B["Billing consumer"]
    P2["Producer: ship order"] --> A2["Artemis address: orders.work"]
    A2 -->|anycast| Q["Queue: orders.work"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
```

**Common point of confusion:** "anycast" in Artemis describes how **a message is routed from an address to a queue**; "competing consumers" describes how **consumers receive from the same queue**. These operate at two different layers.

### 4.3. Business Requirements Mapping Table

| Requirement | Classic | Artemis | What Must Be Tested |
|---|---|---|---|
| One job processed by one worker | Queue `orders.work` | Address `orders.work`, one anycast queue `orders.work` | Retries, processing order, duplicates |
| Each service receives a copy of an event | Topic `orders.events` and subscriptions | Multicast address `orders.events`, each subscription is a queue | Durable subscriptions, offline consumers |
| Each service has a pool of workers | Virtual Topic and `Consumer.<group>.*` queues; or topic subscriptions by design | Multicast address, one durable queue per group, multiple consumers per group | Queue naming, consumer groups, backlog |
| Route failed messages to a separate area | Classic redelivery policy and DLQ | `address-settings`, `dead-letter-address`, and DLQ queue | Retry threshold, failure metadata, access permissions |
| Multiple client types connecting | Enable required transport connectors/protocols | Enable required acceptors and protocols | Client libraries, wire protocols, security |

## 5. Internal Architecture and Storage

### 5.1. Classic: Broker, Destination, Transport, Persistence

A typical Classic broker consists of these blocks:

1. **Transport connector** accepts client connections: OpenWire is traditionally used for Java clients; other connectors can serve AMQP, MQTT, STOMP, etc.
2. **Broker service and broker/interceptor layers** handle destination coordination, authentication, policies, and message processing.
3. **Queue/topic dispatch** selects the consumer or subscription to receive a message. Policies such as prefetch, memory limits, and producer flow control directly affect behavior under high load.
4. **Persistence adapter** stores persistent messages. KahaDB uses a journal and index; JDBC solutions may also appear in legacy systems.
5. **Management** exposes state, operations, and metrics via JMX/Web Console.

**Key takeaway:** choosing KahaDB does not by itself provide high availability. You must additionally design how another broker recovers data, acquires store ownership, and fails clients over to the active broker.

### 5.2. Artemis: Remoting, Address Manager, Queues, Journal

A typical Artemis broker consists of these blocks:

1. **Acceptor** accepts connections over one or more configured protocols.
2. **Routing** receives messages by address and routing type to select target queues.
3. **Queue** maintains messages awaiting delivery and delivery/acknowledgment state.
4. **Journal** stores persistent data and transactions; depending on platform and configuration, different I/O mechanisms are used, such as NIO or Linux AIO.
5. **Paging** writes messages to disk when an address exceeds its configured memory limit; **large-message storage** handles large payloads.
6. **Cluster/HA/management** handles multi-node coordination, primary/backup failover, and operations.

**Paging is not the same as a DLQ:** paging is a storage management mechanism when many messages accumulate; a DLQ is for messages that cannot be processed after exhausting the redelivery policy.

**A journal does not mean "always fsync every message."** Durability depends on the durable/persistent flag, transactions, write-sync configuration, broker acknowledgments, and storage subsystem characteristics.

## 6. Configuration: Same Business Requirement, Different Expression

The examples below illustrate **relevant configuration snippets**, not complete runnable files. When deploying, place them in the proper location within the configuration skeleton shipped with your **actual broker version** and validate against the schema. Port `61616` is used as an example; two brokers cannot bind to the same port on the same host.

### 6.1. Classic: `conf/activemq.xml`

Classic typically uses XBean/Spring XML. A configuration snippet inside the **`broker` element** might look like this:

```xml
<persistenceAdapter>
  <kahaDB directory="data/kahadb"/>
</persistenceAdapter>

<destinationPolicy>
  <policyMap>
    <policyEntries>
      <policyEntry queue=">"
                   producerFlowControl="true"
                   memoryLimit="64mb"/>
    </policyEntries>
  </policyMap>
</destinationPolicy>

<transportConnectors>
  <transportConnector name="openwire"
                      uri="tcp://0.0.0.0:61616"/>
</transportConnectors>
```

Meaning:

- `kahaDB`: persistence adapter for durable messages; `data/kahadb` is an example path and should be verified relative to the instance working directory.
- `policyEntry queue=">"`: policy matching queues using Classic's destination wildcard syntax; does not apply to topics by default.
- `producerFlowControl`: can apply backpressure when a destination reaches its limit instead of accepting messages indefinitely.
- `transportConnector`: network entry point. `0.0.0.0` means listening on all interfaces; use only when appropriate network/TLS/auth protections are in place.

Classic **redelivery** policies can live on the client side (for example, ActiveMQ Java client configuration), and DLQ behavior also involves `deadLetterStrategy` on the broker side. Do not simply look for a broker parameter named "max-delivery-attempts" and assume it works like Artemis.

### 6.2. Artemis: `etc/broker.xml`

Artemis separates the **broker installation** from the **broker instance**; operational configuration typically lives in the instance, for example `broker-instance/etc/broker.xml`. A snippet inside the `core` element illustrates two distinct paths:

```xml
<acceptors>
  <acceptor name="messaging">
    tcp://0.0.0.0:61616?protocols=CORE,AMQP,OPENWIRE
  </acceptor>
</acceptors>

<addresses>
  <address name="orders.work">
    <anycast>
      <queue name="orders.work" durable="true"/>
    </anycast>
  </address>
  <address name="orders.events">
    <multicast/>
  </address>
  <address name="DLQ">
    <anycast>
      <queue name="DLQ" durable="true"/>
    </anycast>
  </address>
</addresses>

<address-settings>
  <address-setting match="orders.work">
    <dead-letter-address>DLQ</dead-letter-address>
    <max-delivery-attempts>5</max-delivery-attempts>
    <redelivery-delay>2000</redelivery-delay>
  </address-setting>
</address-settings>
```

Meaning:

- `acceptor` exposes the endpoint and list of accepted protocols; actual support depends on version, configuration, and client library.
- Address `orders.work` has **one anycast queue** with the same name, so a JMS queue `orders.work` maps intuitively.
- Address `orders.events` uses **multicast**; declaring the address alone does not pre-create a durable subscription for each application. Subscriptions must be established with appropriate names/identifiers.
- `DLQ` is declared as an address with a queue so operational consumers have a place to read failed messages.
- `max-delivery-attempts=5` applies to messages matching the `address-setting`; after exceeding the redelivery policy, the broker can route the message to the dead-letter address. The delay is specified in milliseconds.

In production, consider explicitly declaring addresses/queues and restricting automatic destination creation. **Auto-create addresses/queues** is convenient in a lab, but it can hide typos such as `order.work` and `orders.work` becoming two separate destinations.

### 6.3. Do Not Translate XML by Renaming Tags

| Configuration Task | Classic | Artemis |
|---|---|---|
| Define network entry point | `transportConnector` | `acceptor` |
| Fan-out routing | Topic/subscription or Virtual Topic | Multicast address + subscription queues |
| Backlog and memory limits | `destinationPolicy` and `systemUsage` | `address-settings`, `address-full-policy`, `max-size-bytes`, paging |
| Retry/DLQ | Client redelivery policy + `deadLetterStrategy`/destination policy | `max-delivery-attempts`, `redelivery-delay`, `dead-letter-address` |
| Authentication and authorization | Plugins/security config, JAAS depending on deployment | Security settings + users/roles/JAAS per instance |
| Cluster/HA | Network connectors and Classic master/slave mechanisms | Cluster connections and primary/backup HA policies |

In particular, a **Network of Brokers in Classic** and an **Artemis cluster** are not interchangeable names for the same algorithm. You must re-evaluate message movement, backlog handling, duplicates, HA, and selectors.

## 7. Protocols, Java Libraries, and Ecosystem

### 7.1. Distinguishing the JMS API from the Wire Protocol

JMS defines how a **Java application** creates messages, sends, receives, acknowledges, and executes transactions. A specific client library translates JMS calls into a network protocol. Therefore:

- `javax.jms.*` and `jakarta.jms.*` are **two different API namespaces** and must be chosen based on dependency and framework versions. Do not mix imports from both families in the same example.
- **OpenWire** is the familiar protocol of ActiveMQ Classic. Artemis supports OpenWire, but you must not assume every extension, destination selection rule, client failover option, or serialization detail is 100% compatible.
- **AMQP 1.0** is an interoperable protocol used by many non-Java clients. Using AMQP does not mean every JMS-specific API feature has an equivalent.
- **CORE** is Artemis's native protocol; **STOMP** and **MQTT** serve other client/system types. Protocol support in the product does not mean the listener is enabled or permissions are granted.

| Client Need | Approach |
|---|---|
| Long-running Java JMS app using Classic client | Keep a compatible Classic client version and test OpenWire if attempting to connect to Artemis |
| New Java app with Artemis | Choose the Artemis JMS client matching the Jakarta/Javax namespace and compatible broker version |
| Multi-language AMQP clients | Use AMQP 1.0 with configured addresses/routing and security |
| IoT or minimal clients | Evaluate MQTT/STOMP based on desired semantics; do not infer JMS behavior |
| Spring, Jakarta EE, or Camel | Check the framework version's BOM, adapters, resource lifecycle, pooling, and transaction manager |

**Wire protocol compatibility ≠ configuration compatibility ≠ business compatibility.** A successful TCP connection does not prove Virtual Topics, selectors, durable subscriptions, or redelivery behave as before.

### 7.2. Java Producer and Consumer with Artemis, Jakarta JMS

This example uses the **Artemis Jakarta JMS client** with `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory` and the `jakarta.jms` API. In Maven, select `org.apache.activemq:artemis-jakarta-client` with a **specific version compatible with your broker and JDK**. Assume `orders.work` has been created per Section 6.2 and account `app` has send/consume permissions.

```java
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ArtemisOrderDemo {
    private static final String URL = "tcp://localhost:61616";
    private static final String USER = "app";
    private static final String PASSWORD = "secret"; // For lab environment only

    public static void main(String[] args) throws Exception {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(URL, USER, PASSWORD);

        // Producer: send a message to the configured queue.
        try (JMSContext context =
                     factory.createContext(JMSContext.AUTO_ACKNOWLEDGE)) {
            Queue queue = context.createQueue("orders.work");
            context.createProducer()
                   .setProperty("eventType", "OrderCreated")
                   .send(queue, "orderId=O-1001");
            System.out.println("Sent O-1001");
        }

        // Consumer: acknowledge only after business processing succeeds.
        try (JMSContext context =
                     factory.createContext(JMSContext.CLIENT_ACKNOWLEDGE)) {
            Queue queue = context.createQueue("orders.work");
            Message message = context.createConsumer(queue).receive(5000);

            if (message == null) {
                System.out.println("No message within 5 seconds");
                return;
            }
            if (!(message instanceof TextMessage)) {
                throw new IllegalStateException("Unexpected message type");
            }

            String payload = ((TextMessage) message).getText();
            processOrder(payload); // May throw an exception if processing fails
            message.acknowledge();
            System.out.println("Acknowledged " + payload);
        }
    }

    private static void processOrder(String payload) {
        // Example: persist the order using the message's idempotency key.
        System.out.println("Processed " + payload);
    }
}
```

Things you must understand before running in a real application:

- In JMS, `CLIENT_ACKNOWLEDGE` acknowledges **all messages received in the session/context since the previous acknowledgment**, not just an arbitrary single message. For concurrent consumers, create a separate context/session per worker.
- `receive(5000)` returns `null` on timeout; it does not mean the queue is permanently empty.
- If `processOrder` fails before `acknowledge()`, closing the context or recovering the session can cause the message to be redelivered according to broker and client policies. You must handle duplicates.
- The hardcoded password in the example is for illustration only. In production, retrieve secrets from a secrets manager and never commit them to a repository.
- In long-running applications, use pooling/caching and framework-managed lifecycles; do not open a new connection for every message as in the demo program.

### 7.3. A Classic JMS 1.1 Snippet for Existing Systems

For applications using **ActiveMQ Classic 5.x and `activemq-client` in the `javax.jms` family**, the traditional API can be written as follows. This snippet contrasts **transacted sessions** and must not be mixed onto the same classpath as the Jakarta example above:

```java
import javax.jms.Connection;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ClassicOrderProducer {
    public static void main(String[] args) throws Exception {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://localhost:61616");

        Connection connection = factory.createConnection("app", "secret");
        try {
            Session session =
                    connection.createSession(true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("orders.work");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.send(session.createTextMessage("orderId=O-1002"));
                    session.commit();  // Message belongs to the local transaction
                } catch (Exception e) {
                    session.rollback();
                    throw e;
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

The code uses `try/finally` for compatibility with JMS 1.1's `javax.jms.Connection` (this interface does not extend `AutoCloseable`). The Classic code intentionally highlights differences in namespace and lifecycle; newer Classic releases or clients may use different dependencies/APIs, so check documentation for your exact version before upgrading.

## 8. Delivery, Acknowledgment, Transactions, Redelivery, and DLQ

### 8.1. "Sent", "Received", and "Processed" Are Three Different Milestones

Consider the chain:

```text
Producer -> Broker (durable queue) -> Consumer -> Database -> ACK
```

- A producer receiving a response from the broker does not mean the consumer's database has been updated.
- A consumer receiving a message does not mean the work succeeded.
- If the consumer writes to the database successfully and crashes **before ACK**, the broker may redeliver the message. Therefore, **at-least-once delivery** typically implies duplicate processing.
- If the consumer ACKs before writing to the database and then crashes, work can be lost at the business layer even though the message left the queue.

Reliable designs commonly use an **idempotency key**, a unique constraint, an inbox table, or an equivalent mechanism. For example, key `orderId=O-1001` allows skipping a second invoice emission when a message is redelivered.

### 8.2. JMS Acknowledgment Modes

| Mode | Typical Behavior | When to Use |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | Session/context automatically ACKs per JMS rules; with synchronous `receive`, consumers can easily ACK before completing external processing | Simple tasks where those semantics are acceptable |
| `CLIENT_ACKNOWLEDGE` | Application calls `Message.acknowledge()`; ACK is scoped to the session | When post-processing acknowledgment is needed and session scope is understood |
| `DUPS_OK_ACKNOWLEDGE` | Allows deferred ACKs; duplicates are possible | When duplicates are acceptable to reduce overhead |
| Transacted session | `commit()` confirms receives/sends in the JMS transaction; `rollback()` reverts/makes them eligible for redelivery | Processing a batch of messages or atomic publish/consume **within the broker** |

A local JMS transaction **does not automatically include SQL operations in the same transaction**. If atomicity between database writes and event publishing is required, consider transactional outbox/inbox; XA is appropriate only when you thoroughly understand the transaction coordinator, driver support, and operational trade-offs.

### 8.3. Poison Messages and DLQ

A **poison message** is a message that consistently fails in the same consumer (for example, invalid data), causing a receive–fail–redeliver loop. Design steps:

1. Have the consumer distinguish transient errors (network/database) from unprocessable data errors.
2. Configure retry limits and backoff; avoid tight retry loops that overload the system.
3. After exceeding the threshold, move the message to a DLQ with enough metadata for investigation.
4. Provide observability, payload inspection, remediation, and **controlled replay**; replay must preserve idempotency.

In **Classic**, the ActiveMQ Java client can apply a `RedeliveryPolicy`, while the broker configures `deadLetterStrategy` to decide how poison messages are handled. In **Artemis**, the broker typically manages `max-delivery-attempts`, `redelivery-delay`, and `dead-letter-address` through `address-settings`. Default details and DLQ routing conditions depend on version, message, and protocol, so test with a real client.

**Pitfall:** ACK, rollback, `Session.recover()`, `JMSRedelivered`, and delivery count are related but not interchangeable. Delivery counts/headers are only supporting signals; business data still needs deduplication keys.

### 8.4. Message Ordering

A queue does not inherently guarantee "all orders are processed in strict global order" when:

- there are multiple consumers and prefetch;
- a message is rolled back and redelivered;
- priorities, selectors, message grouping, or scheduling are used;
- HA failover and reconnect occur.

If ordering **per aggregate** such as `orderId` is required, design partitions/message groups using a consistent key, verify client/broker support, and measure latency when one group is blocked.

## 9. High Availability, Clustering, and Backpressure

### 9.1. Classic

Classic systems can connect brokers using a **Network of Brokers** to forward messages between brokers based on demand and subscriptions. Some deployments use a master/slave architecture backed by a shared filesystem/store or database lock; actual design and support depend on branch/version. You should not interpret "two brokers with a network connector" as "data is automatically HA-replicated."

With OpenWire clients, failover transport can be configured like `failover:(tcp://broker-a:61616,tcp://broker-b:61616)`. You must test timeouts, reconnects, in-flight sends, replay, and cases where a producer is uncertain whether the broker received the message.

### 9.2. Artemis

Artemis distinguishes:

- **Clustering:** allows nodes to discover each other, distribute/redistribute messages, and scale according to the cluster design.
- **Primary/backup HA:** protects a broker instance via **shared store** or **replication**, with specific activation/failover rules.
- **Client reconnect/failover:** clients must be configured with the proper topology and tested when a node dies mid-transaction or during ACK.

A cluster does not automatically replicate every message into multiple durable copies. You must verify which node owns each queue, HA-pair replication, address-full policies, network partitions, and failback.

### 9.3. Backpressure Is a Mandatory Capability

Suppose producers generate 4,000 messages/second while consumers process only 2,500 messages/second. Backlog grows by roughly 1,500 messages/second while load persists; adding RAM only delays the failure.

Monitor queue depth, enqueue/dequeue rates, message age, consumer lag, journal/paging disk usage, and producer behavior when the broker fills up. Classic has `systemUsage`/flow control; Artemis has `address-full-policy`, `max-size-bytes`, and paging. Choosing **BLOCK**, **PAGE**, **FAIL**, or equivalent policies is a business decision: wait on producers, spill messages to disk, or reject requests.

## 10. Security: Permissions for Producers, Consumers, and Operations

A broker that runs on localhost is not ready for network exposure. For both systems:

1. **Protect transport:** use TLS, restrict interfaces, and configure firewalls; do not expose broker ports or the Web Console publicly without protection.
2. **Authentication:** use users/roles, JAAS, or identity mechanisms supported by your version. Avoid default accounts and hardcoded passwords.
3. **Authorization:** separate permissions for sending, consuming, browsing, creating/deleting destinations, and administration. A producer for `orders.work` does not need permission to delete queues or read the DLQ.
4. **Environment isolation:** separate dev/test/prod or enforce strict address and role conventions.
5. **Sensitive message handling:** review PII, retention periods, DLQ read access, logs, and replay history.
6. **Dependency updates:** track broker, Java runtime, and client versions and security advisories; verify compatibility before upgrading.

In Classic, permissions are typically configured via authentication/authorization plugins and accompanying configuration. In Artemis, ACLs commonly use `security-settings` mapping permissions such as `send`, `consume`, `browse`, `createDurableQueue`, `deleteDurableQueue` to roles; user/role credentials live in the instance's configured login mechanism. Role names and effective permission policies must be verified with both **allow** and **deny** tests.

## 11. Operations: Metrics and Questions to Review Daily

| Category | Metrics / Observations | Operational Questions |
|---|---|---|
| Latency | Time from enqueue to consumer ACK; oldest message age | Are any orders waiting abnormally long? |
| Backlog | Queue depth, enqueue/dequeue rates, paged message count | Are consumers keeping up with producers? |
| Consumers | Consumer count, in-flight count, ACK rate, disconnects | Are workers dead, too slow, or using too large a prefetch? |
| Retry/DLQ | Redelivery count, DLQ depth, failure reasons | Transient errors or corrupt payloads? Is replay safe? |
| Storage | Journal/KahaDB disk usage, write latency, free disk, compaction/checkpointing | Does the broker have enough capacity and I/O? |
| HA/Network | Node state, replication sync, reconnects, network partitions | Could failover cause duplicates or loss of write availability? |
| Security | Auth failures, denied operations, TLS expiry | Are any clients using wrong permissions or expiring certificates? |

Classic is commonly monitored via JMX/Web Console and appropriate exporters. Artemis provides a management API/JMX/console and corresponding metrics mechanisms. Metric names, MBeans, and exporter setup **are not identical**; standardize **business-level indicators** before comparing dashboards.

Create a minimal runbook covering: how to identify a backed-up queue; checking blocked producers; pausing consumers; sampling a message from the DLQ without losing the original; restarting the broker; and verifying system recovery after failover.

## 12. Selection and Migration Strategy

### 12.1. When to Keep Classic

Keeping Classic often makes sense if the system is stable, the operations team is experienced with it, and applications rely heavily on specific behaviors such as Virtual Topics, legacy OpenWire clients, destination policies, network connectors, or existing monitoring. The decision must factor in **support lifecycle and running versions**, security patching costs, and growth needs.

### 12.2. When to Evaluate Artemis

Artemis is worth evaluating for new projects or messaging re-architecture when you need a clear address/queue model, multi-protocol clients, and Artemis's journal/paging/HA and clustering options. However, do not switch brokers just for performance slogans; measure real workloads and operational value.

### 12.3. Process for Migrating from Classic to Artemis

**Step 1 — Inventory current behavior.** List queues/topics, durable subscriptions, Virtual Topics, selectors, message groups, scheduled/delayed delivery, priority, TTL, DLQs, prefetch, transactions, `ObjectMessage` usage, producer/consumer counts, protocols, and failover configuration.

**Step 2 — Redesign routing.** For each destination, decide the Artemis address, routing type, queue name, durable subscription, FQQN (if needed), and auto-create rules. Example translation:

```text
Classic:
  VirtualTopic.Orders
  Consumer.Billing.VirtualTopic.Orders
  Consumer.Email.VirtualTopic.Orders

Artemis, equivalent model by intent:
  address: orders.events [multicast]
  queue:   billing.events [multicast, durable]
  queue:   email.events   [multicast, durable]
```

This is a **conceptual mapping**, not an automatic rename. You must verify filters, subscription lifecycles, and consuming clients.

**Step 3 — Upgrade/configure clients in a controlled manner.** Determine `javax.jms` vs. `jakarta.jms`, the appropriate Artemis or OpenWire client library, connection creation, transactions, reconnects, and security. Do not swap all clients at once if the system uses multiple protocols.

**Step 4 — Run contract tests.** Send sample messages and verify payloads/headers, selectors, offline durable subscriptions, retries, DLQs, TTL, expiry, per-key ordering, transaction rollback, duplicates, and HA failover. Compare **failure-path** behavior, not just the happy path.

**Step 5 — Plan for in-flight/existing data.** Choose backlog draining, idempotent dual publishing, controlled replay, or a verified message migration tool. Do not assume KahaDB files can be copied directly into the Artemis journal.

**Step 6 — Cut over stream by stream.** Migrate producer/consumer groups with metrics, stop conditions, and clear rollback plans; account for in-flight messages and requests with uncertain send outcomes.

**Step 7 — Verify after cutover.** Monitor throughput, queue lag, DLQ, connection errors, end-to-end latency, and exactly-once processing **at the business layer** via idempotency.

## 13. Suggested Hands-On Labs

Use an isolated lab environment. Run only one broker on `localhost:61616` at a time, or put Artemis on `61617` if running both side by side. Provision a lab account with send and consume permissions; configure a persistent store and appropriate addresses.

### Lab A — Queues and Competing Consumers

**Goal:** observe that a queue is a shared work stream.

1. Create queue `orders.work`. For Artemis, configure address `orders.work` and an anycast queue of the same name.
2. Start two independent consumers and send 10 messages with IDs `O-1` through `O-10`.
3. Observe that each message is processed successfully by one consumer, though distribution is not necessarily even; record the actual order.
4. Close one consumer mid-run, send additional messages, and check the remaining consumer.
5. Restart the broker and verify whether unacknowledged persistent messages survive.

**Expected result:** no message is "broadcast" to both workers as two independent subscriptions; the combined list of succeeded IDs covers all 10 IDs, assuming no errors or duplicate sends.

### Lab B — Topic/Multicast and Durable Subscriptions

**Goal:** ensure two independent systems both receive events.

1. In Classic, create topic `orders.events` and two subscriptions with distinct identifiers; in Artemis, create a multicast address and two durable queues/subscriptions.
2. Send `OrderCreated(O-21)` and verify both email and billing receive it.
3. Stop the billing consumer, send three more events, restart it, and observe the durable subscription backlog.
4. Repeat with a non-durable subscription to see the difference for messages sent while the subscriber is absent.

**Expected result:** the two durable subscriptions maintain independent consumption progress; fan-out prevents one service from "stealing" messages from the other.

### Lab C — Rollback, Retry, and DLQ

**Goal:** verify semantics when business logic fails.

1. Configure Artemis with `max-delivery-attempts=3`, `redelivery-delay=1000` for the lab queue, plus a dead-letter address and `DLQ` queue; or configure the corresponding Classic redelivery/DLQ settings.
2. Create a transacted consumer that intentionally calls `rollback()` for payload `orderId=BAD` and `commit()` for normal messages.
3. Send `O-OK` and `BAD`. Log delivery counts, retry timestamps, and DLQ contents.
4. Inspect the message in the DLQ for investigation; after fixing the cause, perform a controlled replay using an idempotency key to prevent duplicate updates.

**Expected result:** the valid message commits; the failing message does not loop infinitely and can be investigated via the DLQ. Actual delivery counts must be measured against your specific configuration/version.

## 14. Common Misconceptions

| Misconception | Correct Fact to Remember |
|---|---|
| "Artemis is just renamed Classic." | They have different codebases and configuration models; compatibility must be tested. |
| "Anycast means send to every consumer." | Anycast selects one target queue; multicast fans out to matching queues. |
| "Enabling clustering gives you HA and data replicas." | Clustering and primary/backup HA solve two different sets of problems. |
| "Same JMS means same wire protocol and features." | JMS only defines the API/contract; vendor extensions, mappings, and client behavior still differ. |
| "Persistent messages guarantee once-only business processing." | You still need proper ACK timing and idempotency/outbox/inbox when using a database. |
| "The DLQ is where all slow messages are stored." | Slow messages accumulate in queues or paging; the DLQ is for failures per dead-letter policy. |
| "Successful message send means successful consumer processing." | Broker acceptance and business processing are two independent milestones. |
| "Migrating Classic to Artemis only requires changing the URL." | Routing, permissions, clients, retries, durable subscriptions, HA, and existing data must all be reconciled. |

## 15. Practical Design Checklist

Before choosing a broker or approving a migration, be able to answer:

- **Flow:** Is the message a **work command** (one group processes it) or an **event** (multiple groups receive it)?
- **Routing:** In Artemis, which address, anycast/multicast setting, queue, and subscription ownership? In Classic, which destination and policy?
- **Delivery:** Which messages are durable, who ACKs, what is the max retry count, where is the DLQ, and who owns replay?
- **Consistency:** What is the idempotency key? What happens if the database commits but ACK fails?
- **Capacity:** Peak producer rate, consumer service time, message size, allowed backlog, RAM/disk limits, and backpressure behavior?
- **Recovery:** If a broker/node dies during a producer send or consumer commit, what is observed and how does it recover?
- **Security:** Who can send/consume/browse/manage, is TLS enabled, and are secrets and DLQ access protected?
- **Observability:** Are dashboards and alerts in place for queue lag, DLQ, disk, reconnects, and HA status?
- **Compatibility:** Has everything been tested on the exact broker version, JDK, JMS namespace, client, and protocol going to production?

## 16. Summary of Core Concepts

**ActiveMQ Classic** fits understanding brokers around **queue/topic destinations**, destination policies, KahaDB, OpenWire, and the long-standing JMS ecosystem. **ActiveMQ Artemis** models messaging around **address → routing → queue**; **anycast** serves a single delivery path, while **multicast** fans out across subscription queues. Both support JMS, but configuration management, protocols, storage, retries, DLQs, HA, and access control must be learned and tested separately.

When building reliable asynchronous communication, the most important decisions do not lie in the broker's name: they lie in **who receives each message, when it persists, when it is acknowledged, how duplicates are handled, and how the system behaves when a component fails**. Understanding those questions lets you choose between Classic and Artemis based on system requirements rather than vague expectations about speed or compatibility.
