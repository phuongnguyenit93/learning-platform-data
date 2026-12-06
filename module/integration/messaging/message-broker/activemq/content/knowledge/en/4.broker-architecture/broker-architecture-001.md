# Components for Receiving Connections, Routing, Storing, and Delivering Messages

> **Chapter:** Broker Architecture  
> **Scope:** Apache ActiveMQ Classic and Apache ActiveMQ Artemis when integrating Java applications with JMS, from accepting connections to message acknowledgment, redelivery, or moving to the dead-letter queue.

A broker is not merely a “queue between two applications.” It is a system with multiple coordinated layers: **receiving connections and controlling access**, **interpreting destinations and routing**, **retaining messages according to storage policies**, **selecting consumers for delivery**, and **recording ack/commit outcomes or handling errors**. Understanding these layers helps answer common questions: why a producer sends successfully yet the consumer has not received the message, why a broker runs out of memory, why a message appears twice, and why adding another broker does not automatically make messages safer.

## 1. Objectives and Overall Model

After this lesson, learners can:

1. Point out the entry points for producers/consumers, the roles of listeners/acceptors, protocols, authentication, and authorization.
2. Distinguish **destination** in the JMS API from **address/queue** in Artemis and **queue/topic** in ActiveMQ Classic; explain anycast, multicast, and competing consumers rules.
3. Describe the lifecycle of a message from **send → route → store → dispatch → ack/commit**, including rollback, timeout, expiration, or moving to a DLQ.
4. Identify which parts hold durable state and which are merely buffers; explain the relationship between persistent delivery, durable subscription, journal, paging, and HA.
5. Use practical metrics to identify whether a bottleneck occurs at connection handling, routing, storage, or the consumer.

### 1.1. Layer Diagram

~~~mermaid
flowchart LR
    P["Java/JMS Producer"] --> T["Transport / acceptor<br/>TCP, TLS, protocol"]
    C["Java/JMS Consumer"] <-->|Connection, credit, ack| T
    T --> S["Authentication / authorization<br/>connection, send, consume"]
    S --> R["Routing<br/>destination → address / queue"]
    R --> Q["Queue / subscription<br/>pending messages"]
    Q <--> M["Persistence / journal<br/>paging when needed"]
    Q --> D["Dispatch<br/>consumer, credit, prefetch"]
    D --> T
    D --> A["Ack / commit / rollback"]
    A --> Q
    A --> E["Redelivery / DLQ / expiry"]
~~~

Arrows in the diagram represent **logical responsibilities**, not a rigid execution order of individual threads. A broker may handle networking, routing, storage, and dispatching to consumers concurrently. A message may also need to be written to storage before the producer receives a result, or only be held temporarily depending on **delivery mode**, transactions, and broker configuration.

### 1.2. Two Data Flows to Track

**Outbound flow:** producer creates a message → client serializes it into protocol frames → broker receives it, checks permissions and destination → routes to queue/subscription → stores or buffers it → dispatches to consumer.

**Feedback flow:** consumer executes business logic → acks or commits, or rolls back/loses connection → broker updates message state → removes from pending state, redelivers, or moves to DLQ/expiry according to policy.

A **successful send** only speaks about the work between the producer and the broker at that moment; it **does not confirm** that the consumer has finished updating a database or calling an external API.

## 2. Connection Layer: Sockets, Acceptors, and Protocols

### 2.1. Java Applications Do Not “Speak JMS” Directly Over the Network

JMS (also called Jakarta Messaging in newer ecosystems) is a **programming API** providing Connection/Session, Queue/Topic, Message, Producer, and Consumer. Data travels over the network via the **client library and actual wire protocol**, such as ActiveMQ Core, OpenWire, or AMQP. A JMS client is not automatically compatible with every broker port.

At the deployment level:

- **ActiveMQ Classic:** typically uses a **transport connector** to open an endpoint; OpenWire is a representative protocol for Classic Java clients. Other connectors can be configured for AMQP, STOMP, MQTT, etc.
- **ActiveMQ Artemis:** uses an **acceptor** to receive connections. An acceptor can allow one or more enabled protocols; Artemis supports Core, AMQP, and several other protocols depending on version, modules, and configuration.
- **Client-side or cluster connector:** used to **connect outward**. In Artemis, distinguish an acceptor that receives connections from a connector used for client/cluster connections; do not treat every connector as a listening port.
- **TLS:** protects the transport channel and can verify certificates; whereas **authorization** decides which identity may send/receive/create queues at which destination.

Abbreviated configuration examples by product:

**ActiveMQ Classic — an illustrative transport connector:**

~~~xml
<transportConnectors>
    <transportConnector
        name="openwire"
        uri="tcp://127.0.0.1:61616"/>
</transportConnectors>
~~~

**ActiveMQ Artemis — an illustrative acceptor:**

~~~xml
<acceptors>
    <acceptor name="artemis">
        tcp://127.0.0.1:61616?protocols=CORE,AMQP
    </acceptor>
</acceptors>
~~~

These two XML snippets are **illustrative configuration fragments**, not complete broker configuration files. Port **61616** is a common value in sample environments, not a mandatory rule. Loopback addresses are only for local practice; in deployment, you must plan appropriate bind addresses, TLS, firewalls, certificates, and credentials.

### 2.2. An Accepted Connection Does Not Mean Every Operation Is Valid

At connection time, the broker and client must agree on the protocol, relevant version/features, authentication mechanism, and session. Afterward, each operation on a destination may require separate permissions:

| Client request | Related component | Failure example |
|---|---|---|
| Open TCP/TLS | Listener, network, trust store | Firewall blocks port; certificate hostname mismatch |
| Log in | Authentication | Invalid username/password or certificate |
| Send to queue/topic | Authorization + routing | Has connect permission but lacks send permission |
| Create queue/subscription | Broker configuration + create permission | API creates handle successfully, but server disallows queue creation |
| Register consumer | Authorization + subscription/queue | Consumer lacks consume permission |
| Maintain connection | Heartbeat/keepalive, timeout, reconnect | Network loss invalidates the session |

**Note:** Calling **JMSContext.createQueue("orders.commands")** creates a **client-side Queue object**. The real queue on the server only exists if it has been declared, or if the broker is configured with auto-create under the right conditions. To be sure, check the topology and destination-creation permissions on the server.

### 2.3. Connection, Session, and Transaction

A connection can carry multiple send/receive interactions. A Session/JMSContext is where message reception context, acknowledgment mode, and transactions are bound. The broker must track which consumers are registered, how many unacknowledged messages each consumer has, and which transactions are open.

With JMS:

- **AUTO_ACKNOWLEDGE:** the provider acknowledges according to the receive mode or callback rules; do not infer that all business updates outside the broker have been committed.
- **CLIENT_ACKNOWLEDGE:** the application calls acknowledge; acknowledging one message may acknowledge **all consumed but unacknowledged messages in the same session**.
- **SESSION_TRANSACTED:** send/receive operations in a JMS session are concluded by **commit** or **rollback**. A standard JMS transaction **does not automatically span** transactions of a database or another HTTP service.
- In Java, you must use a **client library compatible with the application's** **javax.jms** or **jakarta.jms** namespace. Do not mix both namespaces in the same compiled codebase.

## 3. Routing Layer: From Destination to Queue/Subscription

Routing answers the question: **after a message is accepted, where does it go, and which consumer groups can receive it?**

### 3.1. Queue: Distributing Work to One Consumer in a Group

Suppose a producer sends a payment command to **payment.commands**. Two workers subscribe to this queue:

~~~mermaid
flowchart LR
    O["Order Service"] --> Q[("Queue payment.commands")]
    Q --> W1["Payment Worker 1"]
    Q --> W2["Payment Worker 2"]
~~~

Under normal conditions, **each delivery of a message from a queue goes to only one consumer** in the competing group. The broker may distribute multiple messages across different workers, but that **does not** guarantee each message has exactly-once **business processing**. When a worker disconnects, rolls back, or fails to ack, the message may be redelivered to another worker.

A queue is suitable for **command/job processing**: payments, report generation jobs, billing calculations, document updates. Increasing the number of consumers can increase throughput if tasks are independent and downstream systems can handle the load.

### 3.2. Topic: One Event to Multiple Subscriptions

Suppose an order creation must notify both inventory and the email service:

~~~mermaid
flowchart LR
    O["Order Service"] --> T[("Topic orders.events")]
    T --> S1["Subscription inventory"]
    T --> S2["Subscription notification"]
    S1 --> C1["Inventory Consumer"]
    S2 --> C2["Notification Consumer"]
~~~

A message on a topic can be delivered to **multiple matching subscriptions**. Each subscription has its own consumption progress and retention policy.

- **Non-durable subscription** typically receives messages only while the subscriber is active; messages published while offline are not retained by default.
- **Durable subscription** has an identity and persistent state per JMS/provider mechanisms, allowing matching messages to be retained while the subscriber is offline if the broker and message meet the relevant conditions.
- **Shared subscription** (when supported by API/provider) lets multiple consumers share a single subscription. Distinguish “multiple consumers of the **same** subscription” from “multiple subscriptions where **each group needs a copy**.”
- **Message selector** can restrict which messages a subscription/consumer cares about based on properties. Check filtering semantics and actual cost on the broker in use.

### 3.3. Key Difference: Classic vs. Artemis

**ActiveMQ Classic** typically exposes JMS **queue** and **topic** destinations directly, along with dispatch, storage, redelivery, and dead-letter policies per destination.

**ActiveMQ Artemis** builds its model on two objects:

1. **Address**: the logical name that receives messages from producers.
2. **Queue bound to an address**: where messages wait and are received by consumers.

Two main routing types in Artemis:

| Routing type | Message entering address | Commonly used for |
|---|---|---|
| **ANYCAST** | Routed to **one matching queue** on the address | Work distribution; multiple consumers on the same queue compete |
| **MULTICAST** | Routed to **each matching queue** on the address | Pub/sub; each queue/subscription receives its own logical copy |

When an address has multiple **ANYCAST** queues, the broker selects one matching queue according to routing policy; when multiple consumers attach to **one queue**, the dispatcher decides which consumer receives the message. These are **two distinct decisions**. If an address allows both ANYCAST and MULTICAST, the outcome depends on the message's routing type, protocol, JMS mapping, and configuration; do not guess based on destination name.

Example Artemis model:

~~~text
Address: payment.commands        ANYCAST
  └── Queue: payment.commands
         ├── Payment Worker A
         └── Payment Worker B

Address: orders.events           MULTICAST
  ├── Queue: inventory.sub       → Inventory Service
  └── Queue: notification.sub    → Notification Service
~~~

**Static queues bound to a multicast address** express fan-out at the broker layer. Do not equate declaring static queues as above with every lifecycle detail of a **JMS durable subscription**: subscriptions created by a JMS client also have their own naming, identity, sharing, and deletion rules.

### 3.4. Example Address and Queue Declaration on Artemis

The following belongs to the **addresses** section of Artemis configuration, clearly showing one ANYCAST queue and two MULTICAST queues:

~~~xml
<addresses>
    <address name="payment.commands">
        <anycast>
            <queue name="payment.commands" durable="true"/>
        </anycast>
    </address>

    <address name="orders.events">
        <multicast>
            <queue name="inventory.sub" durable="true"/>
            <queue name="notification.sub" durable="true"/>
        </multicast>
    </address>
</addresses>
~~~

When workers consume from **payment.commands**, messages are shared via competition. When an event is sent to **orders.events** with routing type MULTICAST, each matching queue can retain a copy for its corresponding consumer group.

The configuration above is only for **Artemis** and cannot be copied into **ActiveMQ Classic**. When relying on auto-created queues, routing types, durability, or address names via broker defaults, always inspect the actual configuration rather than assuming defaults are identical across versions.

### 3.5. Routing Also Involves Filtering and Redirection

Brokers may support filters, selectors, routing policies, virtual topics, composite destinations, or diverts/bridges depending on the product. For example:

- The inventory consumer only receives events with property **eventType=OrderCreated**.
- An audit path receives an additional copy of messages through an appropriate configuration mechanism.
- The system forwards certain messages to another processing zone or another broker.

These mechanisms affect copy count, storage cost, and access permissions. Do not use the term **routing** as a guarantee that “every message reaches every consumer.”

## 4. Storage Layer: What Is Kept and Where?

A queue/subscription is a **logical unit**, while the broker must also manage metadata, unacknowledged messages, transaction state, on-disk journals, and buffers for fast communication.

### 4.1. Persistent Does Not Mean the Whole System Never Loses Data

In JMS, a producer can specify **DeliveryMode.PERSISTENT** or **NON_PERSISTENT**. When using persistent delivery with a durable destination and a broker configured with appropriate persistence, the provider must fulfill the corresponding storage guarantees under the JMS contract. However:

- **Calling send** does not mean a transaction has **committed** if the session is transacted.
- A **persistent message** does not automatically create a durable topic subscription; a non-durable subscriber can still miss messages published while offline.
- **Persistent storage** does not automatically provide a standby host, off-machine backups, or a recovery plan if an entire disk is lost.
- **NON_PERSISTENT** lets the broker optimize for speed and can lose unprocessed messages when the broker fails.
- Success, error, or timeout of a send during network loss may leave the application uncertain whether the broker committed. The producer must have a retry policy with **eventId/idempotency** if business logic requires deduplication.

### 4.2. Four Common State Components

| Component | Function | Why it matters |
|---|---|---|
| **Message store / journal** | Stores persistent data and state-change events needed for recovery | Affects durability, I/O, and restart time |
| **Metadata/bindings** | Records configuration/relationships of addresses, queues, subscriptions, and relevant transactions | Losing metadata can prevent consumers from finding destinations even if data exists |
| **Buffers / cursors / in-flight** | Holds references or message copies ready for dispatch; tracks messages sent but not yet acked | Affects memory, fairness, and consumer performance |
| **Paging / memory-limit mechanism** | Manages large backlogs when messages exceed the memory budget according to policy | Cannot replace disk capacity limits and backlog monitoring |

In **ActiveMQ Classic**, the architecture typically uses **KahaDB** as the persistent message store and **message cursors** to manage messages awaiting dispatch. The broker also tracks memory/store/temp usage limits and can apply **producer flow control** when resources run low.

In **ActiveMQ Artemis**, the architecture uses the **journal** and areas related to bindings, the page store, and large-message handling. Artemis provides **address-full-policy** options such as **PAGE**, **BLOCK**, **FAIL**, or other values depending on version; the chosen policy determines what the broker does when an address exceeds its configured limit.

**Paging is neither a backup nor a DLQ.** Paging helps handle large backlogs using storage and policy. When disk space is exhausted or the page store fails, the broker can still stop accepting messages or fail to continue processing as expected.

### 4.3. What Do Writing to the Journal and Committing Mean?

A simplified timeline for a persistent message on a queue in a transacted JMS session:

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant J as Journal / Storage
    participant Q as Queue
    P->>B: send(message)
    B->>B: Authenticate, check destination, route
    P->>B: commit JMS session
    B->>J: Persist transaction / message changes
    J-->>B: Complete per storage policy
    B-->>P: Commit result
    B->>Q: Message eligible for dispatch
~~~

This is a **conceptual sequence**. The exact timing of journal writes, batching, flushing, indexing, dispatch, and returning results depends on the implementation, version, and storage sync policy. Do not deduce that each step corresponds to exactly one disk write or one network round trip.

For receiving operations in a transacted session, **commit** acknowledges the receives belonging to that transaction under JMS semantics; **rollback** makes unacknowledged messages eligible for redelivery. The broker uses metadata and logs to recover valid state after a crash.

### 4.4. Expiration (Expiry) Differs from Dead-Letter (DLQ)

A message can stop being processed for two different groups of reasons:

- **Expiration/TTL:** the message has passed its useful lifetime; depending on the broker and configuration, it is discarded or moved to an **expiry address/queue**.
- **Failed redelivery:** the consumer rolls back repeatedly and cannot process the message; per policy, the broker may move it to a **dead-letter address/queue**.

Do not assume every expired message goes to the DLQ, and do not assume the DLQ automatically holds the full failure history. To investigate, record eventId, JMSMessageID/correlationId, timestamp, error type, and delivery/redelivery attempt counts in appropriate monitoring data.

## 5. Dispatch Layer: How Does the Broker Choose a Consumer?

Once a message enters a queue, the broker must decide **when** and **to whom** to deliver it.

### 5.1. Four Factors Affecting Dispatch

1. **Where the consumer is registered:** the consumer must attach to the right queue or subscription; merely connecting to the broker is not enough.
2. **Whether the consumer can accept more:** credit, window, or prefetch mechanisms limit how many messages are sent before being acked/consumed.
3. **Whether the queue uses groups/selectors/filters:** a message may only match a subset of consumers; grouping may try to keep related messages on the same consumer.
4. **Whether the broker and consumer have available resources:** memory, network, disk, CPU, backlog, and downstream processing speed determine actual latency.

In **Classic**, you often encounter **prefetch**: the broker allows pushing a number of messages ahead to the consumer. In **Artemis**, there is a **consumer window/credit** mechanism to control the amount of data in transit. Both mechanisms share a similar flow-control purpose but **differ in parameters, units, and implementation details**.

### 5.2. Queue Depth Does Not Equal Total Messages Being Processed

Suppose there are 100 messages and two consumers. The broker may have already dispatched some to consumers while still awaiting acks. Depending on the broker/metrics, **pending**, **delivering/in-flight**, **scheduled/redelivery**, and **acknowledged** counts may be reported separately.

Looking only at “queue depth decreasing” can mislead you into concluding business work is done. For example, a worker might buffer 30 messages locally while taking several minutes per API call; backlog shown on one metric may drop even as end-to-end latency climbs.

Observe **queue count + delivering/in-flight + message age + consumer count + ack/dequeue rate** together.

### 5.3. Ordering and Load Sharing

With one queue and one sequential consumer, ordering is easier to control. When there are multiple consumers, redeliveries, selectors, or inter-broker routing, **business processing completion order** does not inherently match send order.

If updates for the same order must be processed in sequence, you can:

- Design messages with **orderId**, **eventVersion**, and rules to detect late-arriving events.
- Use **message grouping** (for example, the **JMSXGroupID** property when supported by the provider and appropriately configured).
- Partition by business key or use a single worker processing sequentially for a specific key.
- Accept that ordering guarantees can limit parallelism; measure on real workloads.

### 5.4. Backpressure: How the Broker Protects the System from Overloading Itself

When producers send faster than consumers process, the queue grows. The broker may begin paging, blocking producers, returning errors, or applying another policy. On the client side, producer flow control and timeouts affect the send experience.

For example, **Order Service** emits 5,000 messages/minute while Payment Service only processes 2,000 messages/minute. After 10 minutes, the backlog tends to grow by roughly **30,000 messages** if there is no expiry, drop, purge, retry, or rate change. This is an average-rate illustration, not a fixed formula for a specific counter.

To address this: first measure the consumer and downstream. Adding workers helps when parallel processing still has headroom; if the database is already saturated, adding workers can make things worse. Set backlog limits, quotas, alerts, and define how the application reacts when the broker stops accepting more messages.

## 6. Concrete Lifecycle of a Message

Consider the **ChargeOrder** command sent to the **payment.commands** queue:

| Stage | Logical state | Where is it observable? | Typical risks/errors |
|---|---|---|---|
| **1. Connect** | Producer has a valid connection session | Connection/session metrics, auth logs | Wrong protocol, TLS, credentials |
| **2. Send** | Message reaches broker or transaction is open | Producer result, broker ingress counters | Network timeout, missing send permission |
| **3. Route** | Broker identifies matching destination/queue | Address/queue bindings, routing metrics | Wrong queue name/routing type; queue does not exist |
| **4. Enqueue/store** | Message waits or is durably stored per policy | Message count, store/journal/paging | Disk full, size limit, misconfigured persistence |
| **5. Dispatch** | Broker delivers message to consumer | Delivering/in-flight count, consumer count | Slow consumer, large prefetch, lack of credit |
| **6. Process** | Consumer updates business state | App logs, tracing, database | DB timeout, HTTP 503, invalid data |
| **7. Ack/commit** | Broker completes delivery state | Ack/dequeue metrics, message count | Connection lost before ack; transaction rollback |
| **8. Recover** | Message may be redelivered or moved to DLQ/expiry | Redelivery, DLQ, expiry metrics | Poison message, infinite retries, duplicate replay |

A message does not necessarily go through durable storage if sent as NON_PERSISTENT, and a delivery attempt may end in redelivery rather than completion. In pub/sub, **each subscription** has its own delivery state, so one group acknowledging does not mean another group has processed it.

### 6.1. Notable Failure Seam: Database Processed, Not Yet Acknowledged

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant DB as Database
    B->>C: Dispatch eventId=evt-42
    C->>DB: Write order result
    DB-->>C: Commit succeeded
    Note over C,B: Connection lost before ack
    B->>C: Redelivery eventId=evt-42
    C->>DB: Check if evt-42 already processed?
    DB-->>C: Already exists
    C->>B: Ack or commit JMS
~~~

During redelivery, the application must recognize that **eventId was already processed** and not charge a second time. A **unique constraint** on an inbox/processed_events table, written in the **same database transaction** as the business update, is a common approach:

~~~sql
-- PostgreSQL illustration, executed in the same business transaction.
INSERT INTO processed_events (event_id)
VALUES ('evt-42')
ON CONFLICT (event_id) DO NOTHING;

-- Only when INSERT actually inserts a new row:
-- perform the business state update / ledger entry.
-- Ack JMS only after the database COMMIT succeeds.
~~~

This SQL is an outline for an idempotency flow: the program must check the **number of inserted rows**, place a unique index on event_id, and wrap the full transaction properly. The broker cannot know on its own that an external database transaction has committed.

## 7. Java/JMS Practice: Receiving, Committing, and Rolling Back Through an Artemis Broker

The example uses the **JMS 2.x API with the javax.jms namespace** and a compatible **ActiveMQ Artemis JMS client**. If your project uses Jakarta Messaging, substitute the appropriate **jakarta.jms** dependency/client API rather than mixing libraries.

Prerequisites before running:

- A local Artemis broker with persistence enabled and a client-compatible acceptor.
- An **ANYCAST address + payment.commands queue** declared, or auto-create configured as needed.
- A user granted connect/send/consume permissions for this queue.
- Environment variables **MQ_URL**, **MQ_USER**, **MQ_PASSWORD**, for example MQ_URL as **tcp://localhost:61616** when the local port is configured that way.
- The Java dependency **org.apache.activemq:artemis-jms-client** in a version compatible with your Java, broker, and javax.jms. Choose the exact version based on your environment's library set; the example does not assume a single version for every system.

The following program both creates a persistent message and processes it using a transacted JMS session:

~~~java
import java.util.UUID;
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSConsumer;
import javax.jms.JMSContext;
import javax.jms.Message;
import javax.jms.Queue;
import javax.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class BrokerPipelineLab {
    private static final String QUEUE = "payment.commands";

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Use: send | receive | fail");
        }

        String url = requiredEnv("MQ_URL");
        String user = requiredEnv("MQ_USER");
        String pass = requiredEnv("MQ_PASSWORD");
        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        switch (args[0]) {
            case "send":
                send(factory, user, pass);
                break;
            case "receive":
                receive(factory, user, pass, false);
                break;
            case "fail":
                receive(factory, user, pass, true);
                break;
            default:
                throw new IllegalArgumentException("Unknown command: " + args[0]);
        }
    }

    private static void send(ConnectionFactory factory,
                             String user, String pass) throws Exception {
        try (JMSContext ctx = factory.createContext(
                 user, pass, JMSContext.SESSION_TRANSACTED)) {
            Queue destination = ctx.createQueue(QUEUE);

            TextMessage msg = ctx.createTextMessage(
                "{\"type\":\"ChargeOrder\",\"orderId\":\"OD-1001\"}");
            String eventId = UUID.randomUUID().toString();
            msg.setStringProperty("eventId", eventId);
            msg.setJMSCorrelationID("OD-1001");

            ctx.createProducer()
               .setDeliveryMode(DeliveryMode.PERSISTENT)
               .setTimeToLive(300_000)
               .send(destination, msg);

            ctx.commit(); // The JMS send transaction is completed.
            System.out.println("Committed send; eventId=" + eventId);
        }
    }

    private static void receive(ConnectionFactory factory,
                                String user, String pass,
                                boolean injectFailure) throws Exception {
        try (JMSContext ctx = factory.createContext(
                 user, pass, JMSContext.SESSION_TRANSACTED)) {
            Queue destination = ctx.createQueue(QUEUE);
            JMSConsumer consumer = ctx.createConsumer(destination);
            Message message = consumer.receive(5000);

            if (message == null) {
                System.out.println("No message available");
                return;
            }

            try {
                String id = message.getStringProperty("eventId");
                System.out.println("Received id=" + id
                    + ", redelivered=" + message.getJMSRedelivered());

                if (!(message instanceof TextMessage)) {
                    throw new IllegalArgumentException("Unexpected message type");
                }
                String body = ((TextMessage) message).getText();
                System.out.println("Payload=" + body);

                if (injectFailure) {
                    throw new IllegalStateException("Injected processing failure");
                }

                // Real application: execute an idempotent database transaction.
                // Only after the business changes have committed successfully:
                ctx.commit(); // Confirm the receive in the JMS transaction.
                System.out.println("Committed receive");
            } catch (Exception e) {
                ctx.rollback(); // Message may be redelivered per policy.
                throw e;
            }
        }
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isEmpty()) {
            throw new IllegalArgumentException("Missing env: " + key);
        }
        return value;
    }
}
~~~

**How to test in sequence:**

1. Run **send**. Observe that the message is routed to **payment.commands**; if no consumer is running yet, it stays pending. Verify that the JMS transaction committed before the program exits.
2. Run **receive**. Observe the payload and **Committed receive**; the queue has no remaining pending messages if this was the only message and no other retries exist.
3. Run **send**, followed by **fail**. The program intentionally rolls back and exits with an exception. Then run **receive** and observe the message redelivered according to the redelivery policy. Redelivery timing is not fixed; it depends on the broker.
4. Send another persistent message, stop the broker **gracefully**, restart it, and then run receive. Verify recovery of the pending message; ensure the instance reuses the same persistent storage.
5. Run two consumers reading the queue concurrently and send multiple messages. Compare **message count**, **delivering count**, ack rate, and processing logs to observe competing delivery.

**Lab boundary:** this code is meant for observing JMS routing, storage, dispatch, and commit. Printing the payload is **not** real payment processing. When replacing it with a database, you must use an idempotency key and a business transaction; a standalone JMS transaction does not turn the entire operation into a distributed transaction.

### 7.1. An Extension Step to See Queue/Topic Differences

On the same broker, add a MULTICAST address **orders.events** with two queues **inventory.sub** and **notification.sub** as shown in Section 3.4. Send an event with routing type MULTICAST, then attach consumers to each queue.

Expected result: each queue receives its corresponding copy; acknowledging on **inventory.sub** does not remove the pending copy on **notification.sub**. This clearly demonstrates the difference between the **routing layer** and the **dispatch layer**. If implementing via a JMS Topic and durable subscriptions instead of the core queue API, create and identify subscriptions according to the JMS semantics of the version in use.

## 8. Where Do Redelivery, Expiry, and DLQ Fit in the Architecture?

When a consumer cannot finish processing, the broker must decide whether **the message goes back to the queue to try again** or **gets quarantined**. This decision involves the session, dispatch, and policies; it is not handled by having the producer resend every time a consumer fails.

~~~mermaid
flowchart TD
    Q["Message is in queue"] --> D["Dispatch to consumer"]
    D --> P{"Processing succeeded?"}
    P -->|Yes| A["JMS Ack / commit"]
    P -->|No| R["Rollback / session lost"]
    R --> L{"Below retry limit?"}
    L -->|Yes| W["Redelivery after delay"] --> Q
    L -->|No| X["DLQ / dead-letter address"]
    Q --> TTL{"Message TTL expired?"}
    TTL -->|Yes| E["Expiry queue or discard per policy"]
    TTL -->|No| D
~~~

The diagram shows logical possibilities; it does not assert that a broker always checks TTL in the exact order of the boxes. Messages can also be moved, discarded, or rejected depending on configuration.

Example **Artemis address-settings**:

~~~xml
<address-settings>
    <address-setting match="payment.#">
        <dead-letter-address>DLQ</dead-letter-address>
        <expiry-address>EXPIRY</expiry-address>
        <max-delivery-attempts>5</max-delivery-attempts>
        <redelivery-delay>2000</redelivery-delay>
    </address-setting>
</address-settings>
~~~

The example illustrates five delivery attempts under the delivery policy and a **2,000 ms** redelivery delay. You must **provision** the DLQ and EXPIRY addresses/queues or enable appropriate auto-create, and verify wildcard matching and policies against the broker version in use.

**ActiveMQ Classic** has its own **redelivery policy** and **dead-letter strategy** configuration, which can use a shared DLQ or per-destination DLQs. Do not copy Artemis **address-settings** XML directly into Classic.

Key points to watch:

- **Transient errors** (database timeouts) should be retried with delay/backoff and a cap.
- **Malformed/invalid-schema messages** should be quarantined early enough; infinite retries only keep the queue busy.
- Expired messages can go to expiry per policy; a message does not necessarily pass through the DLQ.
- A DLQ needs an owner, alerts, and a runbook to inspect the root cause, fix data, and perform **controlled replay**.
- A replayed message can cause duplicate effects if the consumer lacks idempotency.

## 9. When Multiple Brokers Exist, How Do Layer Responsibilities Change?

With a single broker, connection acceptance, routing tables, queues, and storage typically reside in the same process/host. When expanding the topology, distinguish three goals:

| Goal | Main components | What is not automatically guaranteed |
|---|---|---|
| **HA / failover** | Active/backup, replication or shared storage, reconnect and fencing mechanisms | Adding a backup does not automatically increase throughput |
| **Load sharing / inter-broker routing** | Artemis cluster, or Classic Network of Brokers by design | Messages are not automatically replicated durably to every broker |
| **Cross-domain / cross-site exchange** | Bridge/federation and selected routing policies | Does not automatically guarantee an exactly-once business effect |

With an **Artemis cluster**, messages can be forwarded based on cluster bindings, routing, and consumer state. This differs from **replication** intended for HA. With a **Classic Network of Brokers**, a network connector can forward messages based on demand/subscriptions and configuration; it cannot be treated as an Artemis active/backup pair.

Incident example: a producer sends to Broker A, and a consumer connects to Broker B. Merely having “both brokers online” does not guarantee the consumer will receive messages; you must check **queue bindings, cluster/network paths, protocols, permissions, forwarding policies**, and link state.

Client reconnection after failover also cannot determine whether a **commit completed right before the network drop**. The application needs deduplication/idempotency to handle ambiguous commit outcomes and redeliveries.

## 10. Observing Layers Through Metrics and Symptoms

A broker can be “alive” while messages are not being processed on time. Diagnosis should follow the message journey:

| Symptom | Layer to inspect first | Distinguishing signs |
|---|---|---|
| Cannot connect | **Transport / authentication** | Port, protocol handshake, TLS, auth logs |
| Connects, but send is rejected | **Authorization / routing** | Send permission, nonexistent queue/address, mismatched routing type |
| Send slows down progressively when consumer stops | **Storage / backpressure** | Queue backlog, disk I/O, journal latency, paging, producer blocked |
| Backlog exists, but consumer receives nothing | **Routing / dispatch** | Consumer count, queue binding, selector/filter, consumer credit |
| Messages leave queue, but business processing is slow | **Consumer / in-flight** | Delivering count, database latency, processing time |
| Same message processed again | **Ack / transaction / redelivery** | Rollback, reconnect, JMSRedelivered, delivery count |
| DLQ grows | **Retry policy / consumer logic** | Attempt count, parse/schema errors, downstream timeout |
| Messages lost after restart | **Durability / subscription / storage** | DeliveryMode, transaction commit, broker persistence, durable subscription |
| Adding consumers does not increase throughput | **Downstream backpressure** | DB/API saturated, lock contention, queue age not decreasing |

### 10.1. A Minimal Metric Checklist

- **Connection/session/consumer count:** Are producers and consumers actually connected to the right broker/queue?
- **Enqueue, dispatch, ack/dequeue rate:** Are input, delivery, and completion balanced?
- **Message count, delivering/in-flight, scheduled/redelivery:** What state are messages in?
- **Oldest-message age, end-to-end processing latency:** Are SLOs met, even when queue depth is small?
- **Store/journal disk usage, free disk, paging, memory, CPU:** Is there a resource bottleneck?
- **DLQ, expiry, authentication/authorization failures:** Are there errors needing immediate attention?
- **HA/cluster link health:** With multiple brokers, are nodes still in the right roles and able to see each other?

Metric names, counters, and the exact moment a message is counted vary between **Classic** and **Artemis**. Do not add/subtract counters with different definitions to infer “lost messages” without verifying their semantics.

### 10.2. Security Mapped to Each Layer

| Layer | Appropriate controls |
|---|---|
| **Connection handling** | Bind required interfaces, firewall, TLS, restrict protocols/acceptors |
| **Login and operations** | Authentication; RBAC/authorization by address/queue/destination; principle of least privilege |
| **Routing** | Destination creation, send/consume permissions; prevent accidental subscriptions or bridges from leaking messages |
| **Storage** | File/volume permissions, encryption and backups as required, bounded data retention |
| **Delivery and observability** | Do not log credentials/sensitive payloads; restrict access to dashboards, DLQs, and replay tools |
| **Multi-broker** | Inter-node encryption/authentication, secret management, and endpoint verification during role transitions |

Do not automatically grant producer accounts administrative rights or read access to all queues. A broker with TLS enabled but misconfigured ACLs can still leak messages.

## 11. Architecture Analysis Lab Through Incidents

Run these on a learning broker with at least one queue **payment.commands** and two simulated consumers.

### Scenario A — Consumer Is Offline

**Action:** stop all consumers, send three persistent messages, inspect message count and storage.  
**Explanation:** the broker accepts and queues messages even though it cannot dispatch them yet. With appropriate durable queue/persistence settings, unacknowledged messages can be recovered after a restart.  
**Success criteria:** identify which layer holds the data and the conditions required to retain messages across a broker restart.

### Scenario B — Worker Fails After Receiving

**Action:** run the **fail** command in the Java program, then run **receive**.  
**Explanation:** the message may have been delivered to the client without being committed; rollback triggers redelivery per broker policy.  
**Success criteria:** do not confuse “dispatched” with “business work completed”; explain duplicate message scenarios.

### Scenario C — No Matching Queue Exists

**Action:** have the producer send to a new name with **auto-create disabled**, and compare with an environment where **auto-create is enabled** with appropriate permissions.  
**Explanation:** a JMS Destination handle does not prove the broker already has the physical queue. Routing errors may raise an exception or behave differently depending on protocol/configuration; verify directly.  
**Success criteria:** distinguish connection errors, permission errors, and provisioning/routing errors.

### Scenario D — One Event for Two Services

**Action:** send an event to the MULTICAST address **orders.events** with two subscription queues; read and ack on each queue independently.  
**Explanation:** routing creates a copy per queue; the dispatcher only distributes to consumers of each individual queue.  
**Success criteria:** recognize that an ack on queue A is not an ack on queue B.

### Scenario E — Producer Faster Than Consumer

**Action:** send a burst of messages while intentionally slowing down the consumer. Record pending count, in-flight count, message age, paging, and throughput.  
**Explanation:** storage and backpressure absorb rate mismatches within resource limits; they do not add downstream processing capacity.  
**Success criteria:** propose limits, alerts, and capacity changes based on metrics rather than queue depth alone.

### Scenario F — TTL and Processing Errors Are Two Different Branches

**Action:** set a short TTL on one message, and create another message that intentionally rolls back repeatedly; observe expiry and DLQ behavior per policy.  
**Explanation:** expiry relates to lifetime, whereas DLQ typically relates to failure/redelivery policy.  
**Success criteria:** trace the exact final destination of each message and avoid replaying without deduplication.

## 12. Common Misconceptions to Avoid

1. **“JMS is ActiveMQ's TCP protocol.”** JMS is an API; transport/protocol are agreed upon by the client and broker.
2. **“Once connected, you can definitely send/receive on every queue.”** Operation permissions and queue bindings are separate checks.
3. **“Address and queue in Artemis are the same thing.”** An address is for routing; a queue holds messages for consumers. One address can have multiple queues.
4. **“A queue with two consumers creates two copies.”** That is competing consumption on one queue; fan-out requires corresponding subscriptions/queues.
5. **“A persistent message always has a receiver after offline periods.”** For topics, you must separately examine durable subscriptions and storage conditions.
6. **“Once the broker dispatches, the message is finished processing.”** Only an appropriate ack/commit completes the messaging layer; database effects must be verified separately.
7. **“Paging proves data cannot be lost.”** Paging manages backlog/resources; it does not replace persistence and backups.
8. **“A cluster automatically replicates every queue to all nodes.”** Inter-node routing and HA replication serve different purposes.
9. **“Multiple consumers preserve overall processing order.”** Concurrent processing and redelivery can alter completion order.
10. **“Low queue depth means there is no problem.”** Messages may already be in-flight, or consumers may be stuck downstream.

## 13. Checklist for Designing a Reliable Pipeline

- [ ] Identify precisely whether you are using **ActiveMQ Classic or Artemis**, its version, client library, **javax.jms/jakarta.jms** namespace, and wire protocol.
- [ ] Document connection endpoints, TLS, authentication, authorization, and auto-create permissions.
- [ ] Map out **destination → address → queue/subscription → consumer** (according to your product's model).
- [ ] Explicitly specify competing queue vs. topic fan-out, selectors, durable subscriptions, and ordering requirements.
- [ ] Choose delivery mode and transactions; test persistence across a suitable broker/host restart.
- [ ] Design **eventId/idempotency** to handle redeliveries and ambiguous commit outcomes.
- [ ] Establish policies for retries, redelivery delay, DLQ, TTL/expiry, replay, and retention.
- [ ] Set thresholds for memory, disk, paging, backlog, and producer backpressure; test slow consumers.
- [ ] Monitor queue count, in-flight, message age, ACK/dequeue rate, DLQ, and storage usage.
- [ ] When scaling to multiple brokers, explicitly document which parts are routing/clustering versus HA/replication, and verify with fault injection.

**Conclusion:** When a message “disappears,” slows down, or shows up again, trace **five verification points**: whether the connection is valid, which queue it routed to, under which policy it was stored, which consumer the dispatcher delivered it to, and whether the ack/commit truly completed. This causal chain is the foundation for building Java producers/consumers and reliably handling transactions, redelivery, DLQs, security, and operations on ActiveMQ Classic or Artemis.
