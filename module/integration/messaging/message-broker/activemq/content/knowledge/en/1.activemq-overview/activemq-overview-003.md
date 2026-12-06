# Relationships Between Producer, Broker, Destination, Consumer, and Subscription

> **Chapter:** ActiveMQ Overview  
> **Scope:** Apache ActiveMQ Classic, ActiveMQ Artemis, and asynchronous communication models over JMS.

When building an asynchronous system, the core question is not just “how do I send a message?” but also “where is the message stored, who is allowed to receive it, how many parties receive it, and what happens when a recipient temporarily disconnects?”. The five concepts **producer**, **broker**, **destination**, **consumer**, and **subscription** together answer those questions. Understanding their relationships helps you choose the right **queue** or **topic**, and explains acknowledgment, redelivery, and dead-letter queue (DLQ) behavior.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish the roles of producer, broker, destination, consumer, and subscription in a message flow.
- Explain why multiple consumers on a queue usually **share work**, whereas multiple subscriptions on a topic can **receive separate copies** of the same event.
- Distinguish a currently connected consumer from a broker-managed subscription; understand non-durable, durable, and shared subscriptions.
- Relate how queues/topics are represented in JMS to ActiveMQ Artemis's **address – routing type – queue** model.
- Trace a message from send through acknowledgment, redelivery, or DLQ routing; recognize common false assumptions during deployment.

## 2. Where Do the Five Components Sit in the Architecture?

```mermaid
flowchart LR
    P1["Producer A<br/>Order Service"] -->|"send()"| B["ActiveMQ broker"]
    P2["Producer B<br/>Payment Service"] -->|"send()"| B
    B --> Q["Queue<br/>orders.work"]
    Q -->|"one message to one consumer"| C1["Consumer / Worker 1"]
    Q --> C2["Consumer / Worker 2"]
    B --> T["Topic<br/>orders.events"]
    T --> S1["Subscription: audit"]
    T --> S2["Subscription: notification"]
    S1 --> C3["Audit Consumer"]
    S2 --> C4["Notification Consumer"]
```

| Component | Role | Key Distinction |
|---|---|---|
| **Producer** | Application/component that creates and sends messages to a destination. | The producer does not need to know which consumers are running, but must know how to connect to the broker and target the right destination. |
| **Broker** | Ingests, routes, stores when needed, distributes messages, and tracks delivery state. | The broker is the coordinating intermediary; it is not synonymous with a queue or topic. |
| **Destination** | Logical target that producers send to and consumers subscribe/receive from, typically a **queue** or **topic** in JMS. | Both destination name and destination type matter; matching strings do not make a queue and a topic the same entity. |
| **Consumer** | Receiving endpoint actively processing messages via API calls or a listener. | A consumer is an active receiving session; disconnecting ends that consumer session. |
| **Subscription** | Registration relationship on a **topic**; the broker uses it to determine which event copies belong to whom. | A subscription can be short-lived or durable, and may even persist when no consumer is connected. |

One producer can send to many destinations; many producers can send to the same destination. One destination can have many consumers. Specifically for topics, the **subscription** concept is needed because “how many consumers are connected?” and “how many independent event streams are there?” are two different questions.

### What Steps Does a Message Pass Through?

1. The producer constructs a message with **body**, **headers**, and **properties** (such as `JMSMessageID`, `JMSCorrelationID`, `eventType`).
2. The producer sends the message to the destination over a connection/session created by the JMS client. API-level send success does not mean the consumer's business logic has completed.
3. The broker resolves the target, applies routing rules, access permissions, time-to-live (TTL), persistence, and related policies.
4. The broker places the message into the appropriate queue or routes deliveries to topic subscriptions.
5. The consumer receives the message, runs business logic, and confirms via acknowledgment mode or transaction.
6. Upon valid acknowledgment, the broker can clear the message's pending state; on failure, the message may be redelivered or eventually moved to a DLQ depending on configuration.

Several steps happen asynchronously and may involve prefetch/buffering. Never equate “producer just sent”, “consumer received”, and “business processing succeeded”.

## 3. Queue: Multiple Consumers Competing for the Same Work Pool

A **queue** fits when each message represents a unit of work to be successfully processed by **one** worker. Example: `orders.work` holding requests to charge an order.

```text
Producer A ─┐
            ├──> Queue: orders.work ──┬──> Worker 1
Producer B ─┘                         └──> Worker 2

Message M1 is delivered to one worker at a time;
M2 may be delivered to the other worker.
```

Two workers consuming from the **same queue** form the *competing consumers* pattern. The broker decides which worker receives each message based on connection state, credit/prefetch, load, and dispatch logic. Never assume strict 1–2–1–2 round-robin distribution.

For a single message:

- The broker typically keeps the message until delivery completes under the active acknowledgment mode, or until it expires/is removed per policy.
- If a worker receives the message and crashes before acknowledging, the broker can **redeliver** it to another worker or on reconnect.
- Because redelivery can occur, “each message delivered exactly once in all circumstances” is not a default guarantee. Design **idempotent** business logic to handle duplicates safely.
- Having two consumers does not make the broker duplicate messages so both process independently. To have two independent systems receive the same event, use a topic with two subscriptions.

**Example:** An `invoice.generate` queue receives 1,000 invoice requests. Three workers connect to share the load; business-wise each request should create only one invoice. If one worker fails, the message can return for processing. The system must block duplicate invoice creation using a request ID or database unique constraint.

## 4. Topic: One Event, Multiple Independent Receiving Streams

A **topic** fits events that multiple systems care about, such as `orders.events` publishing `OrderCreated`. The producer sends **one** message to the topic, and the broker routes it according to existing subscriptions and their retention policies.

```mermaid
flowchart TD
    P["Order Service (producer)"] -->|"OrderCreated #42"| T["Topic: orders.events"]
    T -->|"copy for A"| A["Subscription A: audit"]
    T -->|"copy for B"| N["Subscription B: notification"]
    A --> AC["Audit consumer"]
    N --> NC["Notification consumer"]
```

In this example, **Audit Service** and **Notification Service** process the same event for two distinct purposes. One side acknowledging its message does not mean the other side has acknowledged. Each subscription maintains its own delivery position and storage policy.

Key points:

- **Topic** is the event-publishing address at the API layer; **subscription** defines one interested party's receiving stream; **consumer** is the process/object connecting to read from that stream.
- A consumer only receives messages matching its subscription and selector (if any).
- With a **non-durable subscription**, if no consumer is active at publish time, messages sent during that gap are generally not retained specifically for it.
- With a registered **durable subscription**, the broker can retain matching messages while the consumer is temporarily disconnected. Retention remains subject to TTL, storage limits, and broker policy.
- A standard topic is not an *event log* where arbitrary historical messages can be replayed from any offset like some streaming platforms. A durable subscription only maintains the stream from valid registration onward, subject to configured conditions.

### 4.1. Consumer and Subscription Are Not the Same Object

Think of a **subscription** as a “mailbox” receiving event copies, and a **consumer** as the person opening that mailbox to read:

```text
Topic orders.events
    ├── Subscription audit-durable   ─── Consumer audit-1 (online)
    └── Subscription billing-durable ─── (no consumer online)
                                    can still hold messages for billing
```

This mental model is especially tangible in Artemis, where a topic subscription is commonly backed by a queue bound to a multicast address. Classic manages subscriptions with its own mechanisms; do not assume the physical structures of both brokers are identical.

### 4.2. Common Subscription Types

| Type | When Consumer Disconnects | Who Receives Each Message in the Subscription? | Use Case |
|---|---|---|---|
| **Non-durable** | Typically does not retain a private backlog while offline. | The consumer attached to the subscription. | Live dashboards, ephemeral notifications. |
| **Durable, non-shared** | Broker retains matching backlog after subscription creation, per policy. | Typically one active consumer for that subscription identity at a time. | Auditing, event sync that must tolerate disconnects. |
| **Shared non-durable** | Does not provide durable offline backlog guarantees. | Multiple consumers share messages from **one** subscription. | Multiple instances processing in parallel while online. |
| **Shared durable** | Retains the subscription's backlog while offline, per policy. | Multiple consumers compete for messages **within the same subscription**. | Horizontally scaled instances performing the same function. |

Shared subscriptions belong to JMS 2.0+ APIs, and actual support depends on client/broker/version. Two consumers on **two separate subscriptions** each receive a copy; two consumers on the **same shared subscription** split a single message stream. That is why consumer count cannot substitute for subscription count when predicting fan-out.

In traditional JMS, a durable subscription identity is tied to the connection's **client ID** and the **subscription name**. Closing a consumer connection does not automatically delete the durable subscription; calling `unsubscribe` explicitly requests removing the registration and associated state when permitted. Never arbitrarily rename client IDs or subscription names across deployments if you need to resume an existing backlog.

## 5. Same Five Concepts, Two Broker Models for Organizing Targets

Apache ActiveMQ has two product lines to distinguish:

- **ActiveMQ Classic**: In JMS, applications typically work directly with `Queue` and `Topic`. The broker maintains queues, topics, and corresponding subscription metadata. *Virtual topics* are a Classic-specific configurable feature, not a default property of every JMS topic.
- **ActiveMQ Artemis**: At the core layer, the broker routes via **address**, **routing type**, and **queue**. Routing type is typically `ANYCAST` or `MULTICAST`. JMS queues/topics map onto these constructs to provide familiar behavior to applications.

| Perspective | ActiveMQ Classic | ActiveMQ Artemis |
|---|---|---|
| JMS queue API | Producer sends to `Queue`; queue consumers compete to receive. | Usually maps to an **ANYCAST** address/queue: a message is routed to one suitable target queue. |
| JMS topic API | Producer sends to `Topic`; broker broadcasts to matching subscriptions. | Usually maps to a **MULTICAST** address: a message is routed to each matching subscription queue bound to the address. |
| Durable subscription | Broker manages durable subscription identity and backlog. | Typically backed by a durable queue representing the subscription, which can remain while consumers are offline. |
| Multiple consumers | Same queue shares load; on a topic, check which subscriptions are used. | Same queue shares load; distinct queues on the same multicast address receive independent copies. |

```mermaid
flowchart LR
    P["Producer"] --> A["Artemis address: orders.events"]
    A -->|"MULTICAST"| QA["Queue subscription: audit"]
    A -->|"MULTICAST"| QN["Queue subscription: notification"]
    QA --> CA["Audit consumer"]
    QN --> CN["Notification consumer"]
```

**Artemis routing note:** `ANYCAST` selects one suitable queue for the message among anycast queues bound to the address; `MULTICAST` routes copies to matching multicast queues. Consumers then compete **inside each individual queue**. An address can be configured with multiple routing types, so combined usage must be intentionally designed; do not infer from an address name that every consumer automatically gets a copy. Auto-creating addresses/queues/subscriptions depends on broker auto-create configuration and permissions.

Consequently, when troubleshooting on Artemis, ask all three questions: **which address is the producer sending to?**, **which queue(s) and routing type is the message routed to?**, and **which queue is the consumer reading from?** Checking only the topic name is not enough.

## 6. Business Example: Ordering with Commands and Events

Suppose there are four services:

1. **Order Service** accepts orders.
2. **Payment Worker** executes payment requests.
3. **Audit Service** records order creation trails.
4. **Notification Service** sends notifications.

One design approach:

```mermaid
sequenceDiagram
    participant O as Order Service / Producer
    participant B as ActiveMQ broker
    participant Q as Queue orders.payment
    participant W as Payment Worker
    participant T as Topic orders.events
    participant A as Subscription audit
    participant N as Subscription notification
    O->>B: Send PaymentRequested(orderId=42)
    B->>Q: Enqueue command
    Q->>W: Deliver command
    W-->>B: Ack / commit after successful processing
    O->>B: Send OrderCreated(orderId=42)
    B->>T: Publish event
    T->>A: Copy of OrderCreated
    T->>N: Copy of OrderCreated
    Note over A,N: Two independent subscription streams
```

The **command** “process payment” is work for one worker: use a queue. The **event** “order was created” can be observed by multiple functions: use a topic. If you deploy multiple Payment Workers, they share the queue. If you deploy multiple Audit Workers and want load sharing **within one audit stream**, use a shared subscription or an appropriate queue model; creating multiple independent durable subscriptions causes each subscription to receive a copy and risk duplicate audit writes.

The two sends in the diagram are **two separate messages**. The broker does not automatically copy messages from `orders.payment` to `orders.events` unless explicitly configured or implemented. Sharing `orderId=42` is merely a correlation key. If you must guarantee that database changes and event emission do not diverge after a crash, consider a **transactional outbox**; a single JMS transaction does not automatically provide atomicity with an external database.

## 7. Hands-On JMS with ActiveMQ Classic

The following example demonstrates three roles:

- `send`: producer sends a command to a queue and an event to a topic.
- `worker`: consumer processes one message from the queue and acknowledges after processing.
- `audit`: durable subscriber reading events from the topic; reuses subscription identity across runs.

The example uses the **`javax.jms`** API common with ActiveMQ Classic 5.x. If using Jakarta Messaging (`jakarta.jms`) or Artemis, select the matching dependency and `ConnectionFactory`, keeping the namespace consistent across the entire codebase; never mix `javax.jms` and `jakarta.jms` in the same code.

Sample Maven dependency for Classic 5.x:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.18.4</version>
</dependency>
```

The sample assumes a broker listening on `tcp://localhost:61616`, with appropriate destinations and connection permissions under the current configuration. In environments with authentication/TLS, configure the connection properly instead of relying on defaults.

```java
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import javax.jms.Topic;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class MessageRelationsDemo {
    private static final String URL = "tcp://localhost:61616";

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: send | worker | audit");
        }
        ConnectionFactory factory = new ActiveMQConnectionFactory(URL);
        switch (args[0]) {
            case "send":
                send(factory);
                break;
            case "worker":
                consumeQueue(factory);
                break;
            case "audit":
                consumeDurableTopic(factory);
                break;
            default:
                throw new IllegalArgumentException("Invalid role");
        }
    }

    private static void send(ConnectionFactory factory) throws JMSException {
        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                false, Session.AUTO_ACKNOWLEDGE);

            Queue queue = session.createQueue("orders.payment");
            MessageProducer commandProducer = session.createProducer(queue);
            commandProducer.setDeliveryMode(DeliveryMode.PERSISTENT);
            TextMessage command = session.createTextMessage(
                "PaymentRequested: orderId=42");
            command.setStringProperty("kind", "PaymentRequested");
            commandProducer.send(command);

            Topic topic = session.createTopic("orders.events");
            MessageProducer eventProducer = session.createProducer(topic);
            eventProducer.setDeliveryMode(DeliveryMode.PERSISTENT);
            TextMessage event = session.createTextMessage(
                "OrderCreated: orderId=42");
            event.setStringProperty("kind", "OrderCreated");
            eventProducer.send(event);

            System.out.println("Sent separate command and event.");
            commandProducer.close();
            eventProducer.close();
            session.close();
        } finally {
            connection.close();
        }
    }

    private static void consumeQueue(ConnectionFactory factory)
            throws JMSException {
        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                false, Session.CLIENT_ACKNOWLEDGE);
            MessageConsumer consumer = session.createConsumer(
                session.createQueue("orders.payment"));
            connection.start();

            Message message = consumer.receive(15000);
            if (message instanceof TextMessage) {
                String command = ((TextMessage) message).getText();
                System.out.println("Payment Worker processed: " + command);
                // In production: acknowledge only after business processing succeeds.
                message.acknowledge();
            } else {
                System.out.println("No TextMessage within 15 seconds.");
            }
            consumer.close();
            session.close();
        } finally {
            connection.close();
        }
    }

    private static void consumeDurableTopic(ConnectionFactory factory)
            throws JMSException {
        Connection connection = factory.createConnection();
        try {
            // Must be set before start; keep stable across runs.
            connection.setClientID("audit-service-demo");
            Session session = connection.createSession(
                false, Session.CLIENT_ACKNOWLEDGE);
            Topic topic = session.createTopic("orders.events");
            MessageConsumer consumer = session.createDurableSubscriber(
                topic, "orders-audit-v1");
            connection.start();

            Message message = consumer.receive(15000);
            if (message instanceof TextMessage) {
                System.out.println("Audit received: "
                    + ((TextMessage) message).getText());
                message.acknowledge();
            } else {
                System.out.println("No event within 15 seconds.");
            }
            consumer.close();
            session.close();
            // Do not unsubscribe: subscription remains after closing.
        } finally {
            connection.close();
        }
    }
}
```

### Verification Sequence

1. Start the configured Classic broker and run the `audit` role **once** to create the durable subscription `audit-service-demo / orders-audit-v1`. If 15 seconds pass with no message, the program exits while the subscription stays registered.
2. While `audit` is offline, run `send`. One command goes to `orders.payment`; one event goes to `orders.events`. Sending the two messages in this example is not a single shared transaction.
3. Run `worker`: receives the command from the queue and acknowledges after printing simulated processing.
4. Run `audit` again with the **same** client ID and subscription name: it can receive the event published while offline, as long as the message has not expired and the broker retains the backlog per policy.
5. Run another `worker` when the queue is empty: no new message is received. Create **a different durable subscription** (different identity) before the next event publish to observe two independent subscriptions receiving separate copies.

The example uses `CLIENT_ACKNOWLEDGE` to make the acknowledgment point explicit. Per JMS, calling `acknowledge()` in this mode can acknowledge **all consumed messages in the same session** up to that point; the demo receives one message per session so behavior is easy to observe. Do not assume each call always acknowledges solely the single current message object.

When running on Artemis, the producer/consumer/subscription ideas remain similar, but the factory and dependencies must match the JMS/Jakarta version provided by the Artemis client. To inspect the actual delivery path, examine addresses, routing types, and subscription queues in the Artemis console or admin tool.

## 8. What States Do Acknowledgment, Transaction, and Redelivery Change?

The producer → broker → destination → consumer model is not enough to conclude “processed successfully”. The broker also needs to know **when a message is considered consumed**.

| Mechanism | Main Behavior | Operational Consequence |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | JMS session auto-acknowledges per successful receive semantics or listener completion. | Simple; understand the ack point before placing failable business logic after it. |
| `CLIENT_ACKNOWLEDGE` | Application calls `message.acknowledge()`; ack applies to messages consumed on the session per JMS rules. | Can defer ack until after processing; be careful when one session receives multiple messages. |
| `DUPS_OK_ACKNOWLEDGE` | Allows delayed batch acknowledgment; can improve efficiency but increases duplicate risk on failure. | Appropriate only when duplicate processing is safe. |
| **Transacted session** | `commit()` confirms receives and completes sends within the session transaction; `rollback()` leads to redelivery of received messages when allowed. | Groups JMS operations; the acknowledgment mode passed to the session does not govern ack when transacted. |

Example in a consumer using a transaction:

```java
Session session = connection.createSession(true, Session.SESSION_TRANSACTED);
MessageConsumer consumer = session.createConsumer(
    session.createQueue("orders.payment"));
connection.start();

Message message = consumer.receive(10000);
if (message != null) {
    try {
        // Record/process business logic here.
        processPayment(message);
        session.commit();    // Confirm receive within the JMS transaction.
    } catch (Exception failure) {
        session.rollback();  // Message may be redelivered.
    }
}
```

`processPayment(message)` is a hypothetical business function omitted to focus on the transaction. If this function writes to a database outside the broker, a separate consistency mechanism is needed; `session.commit()` does not automatically commit an independent database transaction.

A typical failure flow:

```mermaid
flowchart LR
    Q["Queue / subscription backlog"] --> C["Consumer receives message"]
    C --> D{"Processing succeeded?"}
    D -->|Yes| ACK["Ack / commit"]
    D -->|No| R["No ack, rollback, or disconnect"]
    R --> RD["Redelivery per policy"]
    RD --> C
    RD -->|"Exceeds retry / poison policy"| DLQ["Dead-letter queue"]
```

There is no fixed retry count or DLQ name across all setups. Classic and Artemis each have their own **redelivery policy**, **dead-letter strategy/address**, TTL, resource limits, and operational rules. In practice, check client and broker configurations before concluding whether a message will be redelivered or moved to a DLQ.

**A common pitfall:** Redelivered messages can cause side effects to execute twice, even if the producer sent only once (for example, the worker wrote data but crashed before ack). Use `messageId` or a business key such as `orderId + commandType` to guard against duplicates; never rely solely on the broker removing the message after ack.

## 9. Subscription Selectors, Ordering, and Lifecycle

**Message selectors** allow a consumer/subscription to filter on JMS message headers or properties; they do not automatically parse JSON inside the body. Example:

```java
// Receive only events where property kind == "OrderCreated".
MessageConsumer consumer = session.createConsumer(
    session.createTopic("orders.events"),
    "kind = 'OrderCreated'");
```

On a durable subscription, changing the selector or topic bound to an existing subscription can trigger subscription recreation rules and affect backlog, depending on API/version. When changing configuration, plan a migration rather than silently changing names or filters.

Regarding ordering:

- One producer sending sequentially to one destination does not guarantee all consumers in the system finish processing in that exact order, especially with multiple workers, transactions, retries, or selectors.
- Topics have independent subscription streams; Audit Service and Notification Service may process the same event at different times.
- If business logic requires per-`orderId` ordering, design an appropriate serialization/partition/message-group strategy suited to the broker and real load; do not assume it comes free when scaling consumers.

Regarding lifecycle:

- **Producer disconnects:** messages already accepted by the broker under the corresponding delivery guarantees can continue to be delivered.
- **Queue consumer offline:** unconsumed messages can remain in the queue, subject to persistence/expiry policies.
- **Non-durable topic subscriber offline:** typically misses events published while unregistered.
- **Durable topic subscriber offline:** backlog can accumulate from subscription creation onward, still subject to limits and TTL.
- **Deleting a durable subscription:** discards the resume point and associated backlog; clarify impact before doing so in production.

`DeliveryMode.PERSISTENT` requests durable message persistence under JMS semantics and broker configuration; it does not mean permanent storage, nor does it replace backups, high availability, TTL, or error-handling procedures.

## 10. Troubleshooting Using the Five Components

When the producer says “sent” but the consumer says “not received”, trace the relationships among components:

| Observation | Questions to Check |
|---|---|
| Producer fails to send | Are ConnectionFactory, broker address, `send` permission, TLS/credentials, network errors, and timeouts right? |
| Queue backlog grows with no processing | Is a consumer active on the **exact queue**? Is the consumer paused, out of credits, stuck in business logic, or disconnected? |
| Queue has multiple workers with skewed load | Are prefetch/credit, task duration, transactions, selectors, consumer priority, or message groups affecting distribution? |
| Topic has events but one service receives none | Does that service have its **own subscription**? Did it subscribe before or after publish? Non-durable or durable? Did a selector filter it out? |
| Durable subscriber reconnects with empty backlog | Were client ID/subscription name preserved? Was the subscription created beforehand? Did messages expire, get deleted, move to DLQ, or never route to the subscription? |
| Artemis receives on address but expected queue lacks messages | Do address, `ANYCAST/MULTICAST` routing type, queue binding, auto-create, and consumer permissions match? |
| Message reappears after processing | Did ack/commit actually complete? Was there a crash, rollback, or redelivery? Are side effects idempotent? |
| Failing message missing from main queue | Is a redelivery limit, expiry address, or DLQ/dead-letter address configured? |

When observing metrics, distinguish **message count/backlog**, **delivering/in-flight count**, **consumer count**, **subscription count**, **expired count**, and **DLQ count**. They reflect distinct phases of the message lifecycle; checking only consumer count or seeing “sent” in logs is insufficient.

## 11. Check Your Understanding

**Scenario A:** Two instances of Payment Worker read from `orders.payment`. A producer sends one command; must both receive that command?

**Answer:** No. Both workers compete on one queue; normally one worker receives the message to process. If processing fails before ack, the message may be redelivered.

**Scenario B:** Both Audit and Notification must receive `OrderCreated`, even if Audit temporarily pauses during deployment. What setup makes sense?

**Answer:** Use a topic with **two independent subscriptions**. Audit uses a durable subscription created before offline time; Notification chooses durable or non-durable based on requirements. If both consumers attach to one shared subscription, they split messages rather than guaranteeing each service gets a copy.

**Scenario C:** A durable subscription has three consumers sharing load. The broker publishes one event to the topic. Will there be three executions inside this subscription?

**Answer:** Not by default. If the broker/client supports a **shared durable subscription**, the three consumers compete within that same subscription; a message in the subscription is normally processed successfully by one consumer, barring redeliveries.

**Scenario D:** On Artemis, the producer sends to `orders.events`, yet Audit's subscription queue is empty. Where should you look first?

**Answer:** Verify the `orders.events` address has the right `MULTICAST` routing type, Audit's subscription queue exists and is bound to that address, selectors/permissions match, and then check TTL, expiry, and consumer state.

## 12. Takeaways for Good Design

**Producers send messages to destinations via a broker. The broker distributes messages to consumers based on destination type and subscription state.** With queues, consumers typically compete to process one work stream. With topics, the broker establishes receiving streams per subscription; multiple independent subscriptions receive separate copies, while multiple consumers in one shared subscription split the same stream. Acknowledgments and transactions determine when receipt is confirmed; redelivery, DLQs, and idempotency determine how the system recovers from failure.

When moving between ActiveMQ Classic and Artemis, keep the JMS-level mental model while checking implementation mapping: **Classic uses queues/topics and subscriptions per Classic's broker model; Artemis routes using addresses, ANYCAST/MULTICAST, and queues.** Understanding both layers explains both normal delivery paths and cases of missing, duplicate, or backed-up messages.
