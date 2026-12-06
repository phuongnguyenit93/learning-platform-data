# Relationship Between Destination, Subscription, and Message Retention Lifecycle

> **Chapter:** Broker Architecture  
> **Scope:** Apache ActiveMQ Classic and Apache ActiveMQ Artemis in asynchronous messaging. This lesson traces from “where is a message sent?” to “who is actually entitled to receive it?” and “until when must the broker keep the message?”, connecting them with JMS, acknowledgments, transactions, redelivery, DLQ, configuration, and operations.

## 1. Objectives and Running Scenario

By the end of this lesson, you will be able to:

1. Distinguish **destination**, **subscription**, **consumer**, **queue**, and **address**, especially when migrating from ActiveMQ Classic to Artemis.
2. Explain why one message on a topic can be received by multiple services, whereas two consumers on one queue normally share the work.
3. Predict which messages remain stored when a consumer has not connected yet, disconnects, the broker restarts, a message expires, or a subscription is deleted.
4. Distinguish **durable subscription**, **durable queue**, **persistent delivery**, and **time-to-live (TTL)**.
5. Design a message lifecycle incorporating acknowledgments, transactions, retries, dead-letter queues (DLQs), expiry, and cleanup of stale subscriptions.
6. Run Java JMS examples and understand how to map a Classic topic to multicast addresses/queues in Artemis.

Imagine an ordering system publishing `OrderCreated(orderId=O-1001)`. **Billing** must issue an invoice, **Email** must send a message, and the **FraudCheck** group needs one worker to inspect each order. Three questions arise:

- If Billing is down for 15 minutes, will events sent during that time still wait for it?
- If Billing has three instances, does each instance receive a copy or do all three receive the same one?
- If Billing saved the invoice in its database but died before acknowledging the message, what happens?

The answers come from **destination + subscription + message lifecycle policies**, not just from picking “queue or topic.”

## 2. Five Concepts That Must Be Kept Distinct

| Concept | Question it answers | Example |
|---|---|---|
| **Destination** | Which logical address does the producer send to? | JMS queue `orders.work`, JMS topic `orders.created` |
| **Subscription** | Which consumer group subscribes to messages from a topic? | `billing-orders`, `email-orders` |
| **Queue** | For which group are messages waiting, delivered but unacked, or completed? | Work queue `orders.work`; subscription queue `billing.orders.created` in Artemis |
| **Consumer** | Which process/connection session is actively pulling messages? | Billing worker 1, 2, 3 |
| **Retention / storage lifecycle** | Until when does a message exist, in memory or on disk, and how does it leave the stream? | ACKed, TTL expired, moved to DLQ, purged, or destination deleted |

**A destination is a logical communication name; a subscription is a recipient's entitlement over time.** In some implementations, a subscription maps to a physical queue; in others, the broker manages it as internal topic state. Never assume “creating a consumer” always equals “creating a durable retention store.”

**Consumer and subscription are not identical.** A durable subscription can exist with zero connected consumers. Multiple consumers can share a single shared subscription; however, if each consumer creates its own subscription, each subscription maintains independent consumption progress.

### 2.1. Reading a Diagram in Three Layers

~~~mermaid
flowchart LR
    P["Producer: Order Service"] --> D["Logical destination: orders.created"]
    D --> S1["Subscription: Billing"]
    D --> S2["Subscription: Email"]
    S1 --> Q1["Billing's backlog"]
    S2 --> Q2["Email's backlog"]
    Q1 --> C1["Billing worker A"]
    Q1 --> C2["Billing worker B"]
    Q2 --> C3["Email worker"]
~~~

Key takeaway: **fan-out occurs across subscriptions**; **competing consumption occurs among consumers within the same receiving group**. Billing and Email can each receive a copy of the same event; Billing workers A and B do not necessarily both receive the same copy.

## 3. Queue Destination: Where Messages Live per Work Group

Queues are used for commands or jobs requiring one of many workers to process. For JMS queue `orders.work`:

1. Producer sends a message to the queue.
2. Broker places the message in the backlog, unless rules dictate rejection, expiration, or alternate routing.
3. When an eligible consumer is available, the broker **dispatches** the message to it.
4. A dispatched message that is **not yet ACKed/committed** remains a tracked responsibility; it cannot yet be considered business-complete.
5. After a valid ACK/commit, the broker removes the message from the queue's backlog and reclaims storage when appropriate.

~~~mermaid
stateDiagram-v2
    [*] --> Accepted: Producer send accepted by broker
    Accepted --> Ready: Enqueue
    Ready --> InFlight: Dispatch to consumer
    InFlight --> Removed: ACK or commit
    InFlight --> Ready: Rollback / recover / connection lost
    Ready --> Expired: TTL expired
    InFlight --> Expired: Expired per broker handling
    Ready --> DeadLetter: Error policy / retry limit
    InFlight --> DeadLetter: Redelivery threshold exceeded
    Removed --> [*]
    Expired --> [*]
    DeadLetter --> [*]
~~~

This diagram shows **logical states**. Exact timing of expiration checks, producer responses, disk flushing, and redelivery mechanics varies by broker, protocol, version, and configuration.

**A message does not turn into “processed” when the broker writes it to a socket.** If the consumer crashes before ACK, the message may be redelivered. If ACK is sent before database commit, the broker may drop the message even though business state is not durable.

### 3.1. Three Consumers on the Same Queue

Suppose FraudCheck has three workers reading `orders.work`. Each message is delivered successfully to **one worker** in the group—not copied three times for all three to process. Distribution order does not guarantee strict A–B–C round-robin because of prefetch, processing speed, message groups, selectors, priorities, and redeliveries.

If all consumers stop, messages **can remain in the queue**. Whether they survive a broker restart depends on delivery mode, persistence settings, transactions, and deletion/expiration policies; a queue does not mean “kept forever unconditionally.”

## 4. Topic Destination: Subscriptions Decide Who Has a Backlog

Topics fit broadcasting events to multiple functional groups. A producer sends an `OrderCreated` message to JMS topic `orders.created`; the broker evaluates which subscriptions qualify at send time.

### 4.1. Non-Durable Subscription

A **non-durable topic subscription** has a lifecycle tied to an active consumer under JMS semantics:

- While active, it can receive messages matching its filters.
- Once closed/lost, the broker has **no obligation** to store subsequently published messages for replay to that subscription.
- When reconnecting with a new non-durable subscriber, it **does not catch up** on events published while no subscription existed.

Example: an operations dashboard receiving live display events; if the user closes the page, replaying past events is not necessarily required.

**Design exception:** a consumer reading from a **pre-declared durable queue** in Artemis can retain a backlog while the consumer is offline, even when that queue sits on a multicast address. Distinguish this case from creating a short-lived **JMS non-durable topic subscription**.

### 4.2. Durable Subscription

A **durable subscription** has a stable subscription identity managed by the broker across consumer disconnects. In JMS 1.1, the traditional identity typically combines **client ID + subscription name**; newer JMS APIs also provide shared durable subscriptions per their contract.

Example:

- Billing registers a durable topic subscription named `billing-orders` with client ID `billing-service`.
- Billing stops running.
- Producers keep sending events.
- The broker retains backlog for the existing subscription, subject to TTL, message persistence, resources, and broker policies.
- When Billing reconnects with the **same subscription identity**, it resumes reading remaining valid messages.

**Durable does not mean “fetch history from before registration.”** If message `O-1001` was published before `billing-orders` was first created, the subscription does not automatically get a historical copy of that message.

Durable also does not mean a message is kept forever: it can be ACKed, expire, be deleted by an administrator, hit resource limits, or the subscription can be unsubscribed.

### 4.3. Shared Subscriptions and Multiple Consumers

JMS 2.0 introduced shared subscriptions, including shared durable subscriptions where supported by the provider. Multiple consumers can pull from **one subscription**; each message for that subscription is processed by one consumer in the group. This differs from giving each instance a **different subscription name**, which accidentally gives every instance its own copy.

In Classic 5.x or clients using older JMS 1.1 APIs, do not assume the same shared-subscription APIs and semantics as an Artemis Jakarta JMS client. Check exact **broker version + API version + client library** instead of inferring from the word “durable.”

## 5. Mapping Classic and Artemis: Same Business Goal, Different Structure

### 5.1. ActiveMQ Classic: Queue/Topic Is the Prominent Communication Model

Classic manages destinations and subscriptions in the traditional JMS model:

- A JMS queue has its own backlog; multiple consumers compete.
- A JMS topic delivers to subscriptions.
- A durable topic subscription maintains its own delivery state even when the subscriber temporarily disconnects.
- Classic provides **Virtual Topics** so producers publish like a topic while each consumer group reads through its own dedicated queue per configuration convention.

Common Classic Virtual Topics example:

~~~text
Producer sends to:
  topic  = VirtualTopic.OrderCreated

Consumer groups read:
  queue  = Consumer.Billing.VirtualTopic.OrderCreated
  queue  = Consumer.Email.VirtualTopic.OrderCreated

Each queue has its own backlog and multiple competing consumers.
~~~

The `Consumer.<group>.VirtualTopic.<name>` convention is common in Classic, though destination creation, matching, and Virtual Topic options must be verified on the actual broker. Do not assume creating a queue **after** an event was published will reconstruct prior history.

### 5.2. Artemis: Address Receives Messages, Queue Holds Messages

Artemis uses two core concepts:

- **Address**: where producers route messages to.
- **Queue**: where messages are stored and consumers pull from.
- **Routing type**: determines how messages are sent to queues belonging to an address.

With **anycast**, the broker selects one matching anycast queue to receive the message. With **multicast**, the broker routes the message to **every matching multicast queue** on the address. Thus, each subscription queue has an independent backlog and consumers.

~~~mermaid
flowchart TB
    P["JMS Topic producer"] --> A["Artemis address: orders.created"]
    A -->|multicast| QB["Durable queue: billing.orders.created"]
    A -->|multicast| QE["Durable queue: email.orders.created"]
    QB --> B1["Billing worker 1"]
    QB --> B2["Billing worker 2"]
    QE --> E["Email worker"]
~~~

In Artemis, a JMS topic normally maps to a **multicast address**, and subscriptions are represented as queues. An **explicit durable queue** under a multicast address can exist before any consumer ever connects, because the queue is pre-configured. By contrast, dynamically created JMS topic subscriptions have lifecycles governed by subscription rules and auto-create/auto-delete settings.

**FQQN** (Fully Qualified Queue Name) is commonly written `address::queue` to identify a specific queue under an address, e.g., `orders.created::billing.orders.created`. This is an Artemis extension syntax; do not treat it as standard JMS syntax across all providers.

### 5.3. How Do Queue, Topic, and Subscription Map?

| Need | Classic | Artemis | Who owns the backlog? |
|---|---|---|---|
| One worker group processing jobs | JMS queue `orders.work` | Address `orders.work` + anycast queue | Work queue |
| Billing and Email both receive events | JMS topic + two subscriptions | Multicast address + two subscription queues | Each subscription / queue |
| Two workers in the same Billing group | Appropriate shared subscription or Virtual Topic queue with competing consumers | Two consumers on the same Billing durable queue | Billing's single shared backlog |
| Billing still needs messages while disconnected | Registered durable topic subscription; or pre-existing Virtual Topic queue | Pre-existing durable queue/subscription | Survives consumer offline periods if messages have not expired/been deleted |
| Permanently remove Billing's right to receive | Unsubscribe durable subscription / properly delete Virtual Topic queue | Unsubscribe or delete the corresponding queue | Unacked backlog may be discarded |

The main thing to remember during migration is that **a topic name alone does not describe all groups holding backlogs**. Inventory every durable subscription or consumer-group queue.

## 6. Four “Durable” and “Retention” Axes Often Confused

In practice, a message can be described along four independent axes simultaneously:

| Axis | Where is it configured? | What does it guarantee or affect? | What does it NOT guarantee? |
|---|---|---|---|
| **Durable subscription** | Subscription/topic consumer registration | Subscription identity and backlog survive disconnects | Does not automatically retain events prior to subscription creation |
| **Durable queue** | Queue definition in the broker | Queue resource persists across appropriate operational cycles | Does not turn NON_PERSISTENT messages into guaranteed post-crash survivors |
| **PERSISTENT delivery** | Producer/JMS delivery mode | Broker uses durable storage policy for accepted messages | Does not guarantee the business transaction in the database succeeded |
| **TTL/expiration** | Producer or broker policy | Determines when a message expires and stops normal delivery | Not a redelivery mechanism, and TTL of 0 does not mean “safe forever” |

### 6.1. Persistent vs. Non-Persistent

JMS has two primary delivery modes:

- `DeliveryMode.PERSISTENT`: producer asks the broker to handle the message with JMS durable-storage semantics. Given proper broker setup and successful confirmation, this is the standard choice for business data that must survive broker failures.
- `DeliveryMode.NON_PERSISTENT`: optimizes cases where losing messages on broker failure is acceptable; do not expect the backlog to survive a restart.

In practice, journal mechanics, transaction commits, sync-to-disk, replication, and filesystems affect durability boundaries. **Never interpret PERSISTENT as “the downstream database definitely processed it exactly once.”**

### 6.2. TTL/Expiration

Producers can set a TTL; JMS computes expiration time from send time and TTL per the API contract. A TTL of `0` typically indicates **no producer-set expiration limit**.

An expired message may:

- be removed from the queue/subscription by expiry processing;
- be routed to a dedicated **expiry address** if supported and configured on the broker;
- cease to be delivered as a valid message.

If `OrderCreated` has a 30-minute TTL and Billing is down for 45 minutes, a durable subscription **does not force the broker to deliver an expired message**. This shows that “durable subscriber” and “retain long enough for business recovery” are two separate requirements.

Expiration via **TTL** differs from failure via **poison message**: repeatedly failing messages typically go to a DLQ; expired messages may go to an expiry queue or be discarded per policy. Do not mix those two investigation paths.

### 6.3. Retention Per Recipient, Not Per Producer

If a message is published to three valid durable subscriptions, three independent logical delivery entitlements/backlog entries can exist. Billing ACKing does not mean Email and Analytics have ACKed. Each subscription advances at its own pace.

One very slow subscription can inflate disk usage even while other subscriptions keep up. Therefore, retention must be monitored **per queue/subscription**, not just by overall topic publish rate.

## 7. Timeline: Kept or Lost?

Suppose topic `orders.created` sees a publisher send four messages:

~~~text
10:00   Publish M1
10:02   Billing registers durable subscription for the first time
10:05   Publish M2, Billing is online
10:07   Billing disconnects normally
10:10   Publish M3
10:20   Publish M4
10:30   Billing reconnects with the same client ID + subscription name
~~~

Assuming M1–M4 are all `PERSISTENT`, TTL is sufficiently long, the broker has enough resources, no purge/unsubscribe occurred, and no selector filters them out:

- **M1:** durable subscription did not exist at publish time ⇒ does not automatically receive M1.
- **M2:** if Billing already received and ACKed/committed ⇒ no longer pending; if unacked ⇒ may be redelivered.
- **M3, M4:** subscription already existed while Billing was offline ⇒ normally retained for delivery when Billing returns.
- If Billing reconnects under a **different subscription name**, the broker treats it as a different subscription and does not read the old subscription's backlog.

### 7.1. Behavior Matrix

| Scenario at publish time | Standard queue | Non-durable topic subscription | Pre-existing durable topic subscription |
|---|---|---|---|
| Consumer online | Message can dispatch; requires ACK/commit | Received while subscription is active and matching | Received while active and matching |
| No consumer online | Queue retains valid messages per policy | No backlog accumulated for inactive subscription | Can retain messages for later delivery |
| Producer sends **before** subscription exists | Existing queue can hold message | No subscription to receive it | No automatic historical replay |
| Broker restarts with pending messages | Depends on persistence/transactions/store/expiry | Do not expect old subscriber to persist just because it was once online | Subscription persists per durable semantics; messages still depend on persistence/expiry |
| ACK/commit succeeds | Message leaves queue backlog | Message considered consumed by active subscription | Message leaves that subscription's backlog |
| Message TTL expires | No longer delivered normally | Same | Same, even if durable |
| Subscription unsubscribed / queue deleted | Deleting queue can lose backlog | Subscription was already transient | Deleting durable subscription can lose entire unconsumed backlog |

**Note:** for Artemis, a pre-declared durable multicast queue can retain messages from the moment the queue is created, even before any JMS durable subscriber connects. The table describes **JMS topic subscriptions** to clarify API semantics.

### 7.2. Properly Testing a Broker Restart

To verify retention, do not just run producer and consumer simultaneously. You must:

1. Create the subscription/queue **before** sending.
2. Send PERSISTENT messages and ensure send/transaction commits complete.
3. Take the consumer offline and verify the backlog.
4. Restart the broker using the recommended procedure with properly configured durable storage.
5. Reconnect with the exact subscription identity and consume the messages.
6. Repeat with NON_PERSISTENT, short TTL, and unsubscribe to observe the different boundaries.

In real testing, abruptly killing a broker or losing a disk creates a different scenario from a clean restart. Record the exact scenario carefully.

## 8. Subscription Resource Lifecycle Differs from Message Lifecycle

Two clocks run concurrently:

**First clock — resource:** when is a destination/queue/subscription created? Who owns it? Does it auto-delete when the last consumer disconnects? Can admins delete it?

**Second clock — message:** when does a message enter the backlog, when is it ACKed, when does TTL expire, and when does it move to DLQ/expiry?

The example below shows the two clocks do not always tick together:

~~~text
09:00  Billing queue created                           [resource exists]
09:10  Publish M1; Billing offline                     [M1 pending]
09:15  Publish M2; Billing offline                     [M1,M2 pending]
09:20  Billing consumer connects, receives & ACKs M1   [M2 pending]
09:25  Billing consumer disconnects                    [queue still exists]
10:00  M2 TTL expires; broker expires M2               [queue empty]
10:30  Billing queue still exists                      [resource exists]
11:00  Admin deletes Billing queue                     [resource removed]
~~~

A durable subscription/queue can be **empty yet still exist**. Conversely, messages may be mid-dispatch when a consumer session disappears; messages still need recovery even though the connection resource vanished.

### 8.1. Does Closing a Consumer Delete the Subscription?

- Closing a **non-durable JMS consumer** normally ends that short-lived subscription.
- Closing the consumer of a **durable subscription** does not automatically delete the subscription; it can still receive future messages while the consumer is offline.
- Calling `Session.unsubscribe(subscriptionName)`, when API/provider conditions are met, destroys the durable subscription, usually discarding any unreceived backlog.
- Deleting a queue via console/management can wipe its entire backlog; this is a data-administration action, not equivalent to ACKing individual messages.

In Artemis, know whether a queue is **statically declared** or **auto-created**. Auto-delete queue/address settings can cause auto-created resources to be cleaned up once no consumers remain, after a delay or upon meeting specific conditions. Never rely on the word “durable” to skip checking auto-delete and lifecycle policies.

### 8.2. “Orphaned” Subscribers

A service renames itself from `billing-v1` to `billing-v2` and forgets to remove the old durable subscription. The broker may keep accumulating backlog for `billing-v1` even though no consumer will ever return, increasing disk usage and queue lag.

Operational safeguards:

- Name subscriptions after **stable business roles**, never random process IDs on each startup.
- Maintain an inventory: owner, topic/address, queue, client ID, selector, active status, and retention policy.
- When retiring a stream, verify the owner, drain/replay or archive if needed, and only then delete the old subscription/queue.
- Alert on durable queues with rising backlogs while consumer count is 0.

## 9. Artemis Configuration: Giving Two Subscriptions Independent Backlogs

Example XML elements inside `<core>` of `etc/broker.xml`, assuming the Artemis version in use accepts these elements and syntax:

~~~xml
<addresses>
  <!-- Business topic: sends one copy to each created multicast queue -->
  <address name="orders.created">
    <multicast>
      <queue name="billing.orders.created" durable="true"/>
      <queue name="email.orders.created" durable="true"/>
    </multicast>
  </address>

  <!-- Jobs: one anycast queue, multiple competing workers -->
  <address name="orders.work">
    <anycast>
      <queue name="orders.work" durable="true"/>
    </anycast>
  </address>

  <!-- Error and expiry destinations declared separately -->
  <address name="orders.DLQ">
    <anycast>
      <queue name="orders.DLQ" durable="true"/>
    </anycast>
  </address>
  <address name="orders.Expiry">
    <anycast>
      <queue name="orders.Expiry" durable="true"/>
    </anycast>
  </address>
</addresses>

<address-settings>
  <address-setting match="orders.created">
    <dead-letter-address>orders.DLQ</dead-letter-address>
    <expiry-address>orders.Expiry</expiry-address>
    <max-delivery-attempts>4</max-delivery-attempts>
    <redelivery-delay>2000</redelivery-delay>
  </address-setting>
</address-settings>
~~~

Meaning:

1. Producer sends to multicast address `orders.created`. **Both queues already exist**, so Billing and Email each have somewhere to hold messages while consumers are offline.
2. Billing can run multiple consumers on the same `billing.orders.created` queue without duplicating every message per worker.
3. `orders.work` is an anycast queue for competing jobs; it does not use multicast.
4. Messages exceeding the redelivery policy can move to `orders.DLQ`; expired messages can move to `orders.Expiry`. Verify move, deletion, and metadata rules for your version.
5. The example only sets `address-setting` for `orders.created`. If you want dedicated policies for `orders.work` or other destinations, declare matching settings explicitly.
6. TTL is set by the producer in the Java example below; a durable queue **does not override TTL**.

**Watch out when using auto-create:** if an app accidentally types `order.created` instead of `orders.created`, the broker may auto-create an unintended resource if auto-create is enabled. Production should explicitly decide whether to allow auto-creation or require pre-declaration, backed by appropriate permissions.

### 9.1. Why Does Multicast Need Queues Before Send Time?

At 10:00 if only the Billing queue exists, multicast messages route to Billing. If the Email queue is created at 10:05, Email does not automatically receive older messages from 10:00. A durable queue is **a mailbox from the time it exists onward**, not an immutable event store for late-joining subscribers.

If the business needs historical replay across days or months, design an external event log, archive, or managed replay mechanism. Standard message broker queues/topics **are not an event-sourcing store capable of replaying all history**.

### 9.2. Auto-Created Artemis JMS Subscriptions vs. Static Queues

When an app calls JMS `createDurableConsumer(topic, subscriptionName)`, Artemis can create an internal queue with its own naming and routing mapping. In this example we **explicitly configure** two multicast queues and have the consumer use **FQQN** to read the target queue. Both approaches achieve group fan-out, but manage lifecycles differently. Pick one clear approach to avoid accidentally creating a third subscription alongside the two static queues.

## 10. Java Example: Publishing to an Artemis Topic and Reading a Subscription Queue

This example uses the Jakarta JMS API (`jakarta.jms`) and the Artemis Jakarta client, e.g., Maven dependency `org.apache.activemq:artemis-jakarta-client` in a **version compatible** with your broker/JDK. Run after starting a broker with Section 9's configuration and granting user `app` permissions to send to the address and consume from the queue.

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import jakarta.jms.Topic;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ArtemisSubscriptionsDemo {
    public static void main(String[] args) throws Exception {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(
                        "tcp://localhost:61616",
                        "app", "lab-secret"); // Use dummy secret only in lab

        // Send persistent event to multicast address orders.created.
        try (JMSContext producerContext =
                     factory.createContext(JMSContext.AUTO_ACKNOWLEDGE)) {
            Topic events = producerContext.createTopic("orders.created");

            producerContext.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setTimeToLive(10 * 60_000L) // 10 minutes
                    .send(events, "orderId=O-1001");
        }

        // Read from Billing's queue using Artemis-supported FQQN.
        try (JMSContext consumerContext =
                     factory.createContext(JMSContext.CLIENT_ACKNOWLEDGE)) {
            Queue billingQueue = consumerContext.createQueue(
                    "orders.created::billing.orders.created");
            JMSConsumer consumer = consumerContext.createConsumer(billingQueue);

            Message message = consumer.receive(5_000L);
            if (message == null) {
                System.out.println("No message received yet");
                return;
            }

            if (!(message instanceof TextMessage)) {
                throw new IllegalStateException("Unexpected message type");
            }

            String payload = ((TextMessage) message).getText();
            persistInvoiceIdempotently(payload); // Acknowledge only after work completes
            message.acknowledge();
            System.out.println("Billing ACKed: " + payload);
        }
    }

    private static void persistInvoiceIdempotently(String payload) {
        // Illustrative example: production writes to DB with unique eventId/orderId.
        System.out.println("Billing processing: " + payload);
    }
}
~~~

Observations:

- Email queue `email.orders.created` also retains a copy if it existed at send time, even though this program only consumes Billing's queue.
- `JMSContext.CLIENT_ACKNOWLEDGE` acknowledges **all messages received in the same session/context since the previous ACK** per JMS; do not treat `message.acknowledge()` as an independent per-message ACK in a multi-receive session.
- If saving the invoice succeeds and the process crashes before ACK, the message may redeliver; `persistInvoiceIdempotently` must genuinely prevent duplicate processing in real systems.
- If the consumer starts more than 10 minutes later, the message may have expired and moved to expiry; a durable queue does not rescue expired messages.
- `address::queue` is Artemis syntax; multi-provider applications should isolate bindings in configuration rather than hardcoding them throughout application code.
- In long-running apps, frameworks manage connection/context pools, concurrency, and exception handling. The demo creates short-lived contexts purely to make send and consume boundaries clear.

## 11. Java Example: JMS Durable Topic Subscription on Classic

This standalone example illustrates the traditional JMS 1.1 model using `javax.jms` and Classic `org.apache.activemq:activemq-client` of an appropriate version line. **Do not mix `javax.jms` with `jakarta.jms`** in the same example. Ensure matching Classic broker and client versions, with lab user permissions configured.

### 11.1. Registering and Consuming a Durable Subscription

~~~java
import javax.jms.Connection;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Session;
import javax.jms.TextMessage;
import javax.jms.Topic;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ClassicDurableBilling {
    public static void main(String[] args) throws Exception {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://localhost:61616");

        Connection connection =
                factory.createConnection("app", "lab-secret");
        try {
            // Client ID must be stable and unique across concurrent connections.
            connection.setClientID("billing-service");

            Session session =
                    connection.createSession(false, Session.CLIENT_ACKNOWLEDGE);
            try {
                Topic topic = session.createTopic("orders.created");

                // Stable subscription name across reconnections.
                MessageConsumer consumer =
                        session.createDurableSubscriber(
                                topic, "billing-orders");
                try {
                    connection.start();
                    Message message = consumer.receive(5_000L);
                    if (message instanceof TextMessage) {
                        String payload = ((TextMessage) message).getText();
                        handleInvoiceIdempotently(payload);
                        message.acknowledge();
                    }
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void handleInvoiceIdempotently(String payload) {
        System.out.println("Billing processing: " + payload);
    }
}
~~~

**Lifecycle to verify manually:** run the program once to create the subscription; stop it; send a message while no consumer is running; run again with the **same** client ID `billing-service` and subscription name `billing-orders` to receive the pending message.

Closing `MessageConsumer` at the end of the run **does not** delete the durable subscription. To actually destroy it, close the consumer first and invoke the unsubscribe API per JMS/provider rules, such as `session.unsubscribe("billing-orders")` on the corresponding client ID. This normally drops the backlog, so never treat it as a “temporary disconnect.”

### 11.2. Classic Producer Sending PERSISTENT Messages With TTL

~~~java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.MessageProducer;
import javax.jms.Session;
import javax.jms.Topic;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ClassicEventPublisher {
    public static void main(String[] args) throws Exception {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://localhost:61616");

        Connection connection =
                factory.createConnection("app", "lab-secret");
        try {
            Session session =
                    connection.createSession(true, Session.SESSION_TRANSACTED);
            try {
                Topic topic = session.createTopic("orders.created");
                MessageProducer producer = session.createProducer(topic);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                    producer.setTimeToLive(15 * 60_000L);

                    producer.send(
                            session.createTextMessage("orderId=O-1002"));
                    session.commit(); // Send transaction completes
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
~~~

In a transacted JMS session, `commit()` is the completion boundary for the broker's send transaction. Producer send success does not mean the consumer has processed it. If the publisher fails between `send` and `commit`, you cannot assume the message is in the subscription. If the connection drops right at commit and the client does not know the result, use idempotency/event IDs to handle duplicate sends from application-level retries.

### 11.3. Three Experiments With the Classic Code

1. **Publish before creating subscription:** run the publisher before the first run of `ClassicDurableBilling`. Billing does not automatically receive that past event.
2. **Publish while subscription is offline:** create the subscription by running the consumer once; stop the consumer; run the publisher; start the consumer again before the 15-minute TTL expires. Valid messages are delivered.
3. **Change identity:** change `billing-orders` to `billing-orders-v2` and run the consumer. Backlog under the old name does not automatically transfer to the new name.

If both brokers run on the same host, use different ports or run only one broker at a time to avoid connecting to the wrong one.

## 12. How Do Acknowledgments and Transactions Change Retention?

### 12.1. ACK Timing Is a Critical Boundary

Consider a worker:

~~~text
Receive M1 -> Write invoice DB -> ACK M1
~~~

Four common outcomes exist:

| Scenario | Broker state | Business consequence |
|---|---|---|
| Failure before DB write and before ACK | Message can normally be redelivered | Opportunity to retry processing |
| DB commit succeeds, crash before ACK | Broker may still consider M1 incomplete | Risk of creating duplicate invoices |
| ACK succeeds, then DB write fails | Broker may have already removed M1 | Risk of losing work |
| DB commit succeeds and ACK succeeds | Message completed in subscription/queue | Normal flow, though not proof of exactly-once across all failures |

A transacted JMS session can group send/receive operations within the **same JMS transaction**; `commit()` confirms the corresponding receives and publishes, while `rollback()` enables redelivery of messages consumed in the transaction. **A local JMS transaction does not automatically include a database transaction**. When database–messaging consistency is needed, use an idempotent consumer, transactional outbox/inbox, or controlled supported distributed transactions.

### 12.2. Prefetch, In-Flight, and Queue Depth

A broker/client can transfer multiple messages ahead into the consumer buffer (prefetch). When that happens:

- Queue metric `messages ready` can drop even though the application has not finished processing.
- Some brokers/consoles count **delivering/in-flight/unacknowledged** separately.
- When a consumer disconnects, unacked in-flight messages can return to ready state and be redelivered.
- Large prefetch can let one consumer hoard many messages while another starves, hurting fairness and ordering.

Never use a ready queue depth of 0 alone to conclude “all events are processed”; monitor unacknowledged counts, ACK rate, message age, and downstream health.

### 12.3. Redelivery, Poison Messages, and DLQ

If Billing always fails to parse a message, infinite rollbacks grow the backlog and waste load. The broker/client can apply:

- **Redelivery delay/backoff:** interval between attempts.
- **Maximum delivery attempts:** cap on deliveries before special error handling.
- **DLQ:** destination for messages exceeding error thresholds or marked as poison per policy.

In Classic, redelivery policy can live in the **ActiveMQ client** alongside the broker's dead-letter policy; in Artemis, `address-settings` typically governs `max-delivery-attempts`, `redelivery-delay`, and `dead-letter-address`. Verify this configuration difference when migrating.

**DLQ does not fix business errors by itself:** operators must inspect root causes, fix data/code, check what was partially processed, and replay with idempotency keys. Never bulk-replay into the main queue without duplicate controls.

## 13. How Do Expiry, DLQ, Paging, and Purge Differ?

| Mechanism | Trigger | Where does the message go / what remains? | Purpose |
|---|---|---|---|
| **ACK/commit** | Consumer finishes per JMS | Leaves the ACKed queue/subscription backlog | End message delivery responsibility |
| **Expiration/expiry** | TTL/expiration reached | May be discarded or moved to expiry address/queue | Remove stale/expired messages |
| **DLQ** | Retries exceed limit or poison policy | Moved to error-handling destination if configured | Investigate and replay failed messages |
| **Paging** | Address/queue memory pressure per policy | Message stored via paging; not yet consumed | Control RAM and handle large backlogs |
| **Purge** | Admin action / deletion policy | Pending messages deleted from destination | Clean up per operational request |
| **Unsubscribe/delete queue** | Subscription/resource destroyed | May delete all unreceived backlog | Permanently end receiving entitlement |
| **External retention/archive** | Business data policy | History stored independently of the broker | Auditing, long-term historical replay |

**Paging is not a time-based retention policy**: it helps the broker manage large backlogs using disk. **DLQ is not a standard history archive**: it holds only failed messages per policy. **Purge is not ACK**: purging can lose unprocessed business work.

In Classic, the persistent store typically uses KahaDB; Artemis has its own journal and paging store. Buffers, indexes, checkpointing/compaction, and storage file reclamation can happen later than logical ACK. Thus “message ACKed” does not force disk files to shrink right away.

## 14. Tricky Scenarios Requiring Sound Reasoning

### 14.1. Two Subscriptions on the Same Topic With Different Selectors

For instance, Billing only wants `eventType='OrderCreated'`, while Analytics takes both `OrderCreated` and `OrderCancelled`. Two subscriptions can retain two different message sets because of **selectors/filters**.

When changing a durable subscription's selector, do not assume prior backlog is preserved or re-filtered uniformly across providers. In traditional JMS, reusing the same subscription identity while changing topic/selector may replace or require deleting and recreating the subscription depending on API/provider rules. Read and test exact version semantics before changing in production.

### 14.2. Consumer Reconnects With a Different Client ID

In traditional JMS durable subscriptions, `clientID` is part of identity, not just a log label. Changing `billing-service` to `billing-service-7` can create a brand-new subscription. Setting client ID to a random UUID on every boot causes the broker to accumulate “orphaned” durable subscriptions.

### 14.3. Event Published When Only Two of Three Services Are Subscribed

If Email and Billing already have durable subscriptions and Analytics has not subscribed yet, published events only create backlogs for eligible subscriptions. When Analytics subscribes tomorrow, standard broker queues/topics do not retroactively pull yesterday's events.

### 14.4. One Very Slow Subscriber

If producers emit 300 events/sec and Billing ACKs 250 events/sec, Billing's backlog grows by roughly 50 messages/sec under steady load. Email can still keep up because backlogs are separate. However, shared broker disk can fill up due to Billing, impacting publishers and other streams. Design must check **address-full policy, flow control, disk limits, paging, and backlog-age alerts**.

### 14.5. Per-Order Event Ordering

Consumers can receive and finish out of global order due to competition, prefetch, rollbacks, priorities, selectors, and failover. If business rules require `OrderCreated` before `OrderPaid` for the same `orderId`, design message grouping/partitioning or application-level sequencing, and test under redelivery.

### 14.6. Broker Stops While Messages Are In-Flight

If broker/client lose connection while exchanging ACKs or commits, both sides may temporarily be **uncertain of the final outcome**. Systems must assume processing can repeat; event identity and idempotency matter more than expecting “the broker always processes exactly once.”

## 15. Lifecycle Testing: Controlled Execution and Observation

The exercises below work on Classic or Artemis, provided matching destinations/subscriptions are prepared. Log all milestones: send, commit, receive, business commit, ACK, expiry/DLQ.

### Exercise A — Queue With No Consumer

1. Create a work queue and stop all consumers.
2. Send three PERSISTENT messages with a long enough TTL and wait for sender confirmation.
3. Check queue depth. Start a consumer, ACK two messages, and stop before the remaining one.
4. Restart the broker, then open a consumer; verify the unacked message still exists.

**Observations to record:** which messages are pending, which are in-flight, when ACK is recorded, and the difference between a clean restart and an abrupt connection drop.

### Exercise B — Durable vs. Non-Durable Topic

1. Create durable subscription `billing-orders` with a stable identity, then take the consumer offline.
2. Do not create (or close) the dashboard's non-durable subscription.
3. Publish two PERSISTENT events during the offline period.
4. Reconnect durable Billing; recreate the non-durable dashboard subscription.
5. Verify Billing has the backlog while the dashboard does not automatically receive events from before it connected.

**Conditions:** TTL has not expired, durable subscription was actually created before publish, subscription was not deleted, and client connects to the right broker.

### Exercise C — Adding a Subscription After Publish

1. Declare a multicast address with only the Billing queue.
2. Publish `M1`.
3. Add the Email durable queue under the same address.
4. Publish `M2`.
5. Verify Billing receives `M1` and `M2`, while Email normally receives only `M2`.

**Lesson:** an existing destination does not mean future subscriptions receive historical messages.

### Exercise D — TTL, Expiry, and DLQ

1. With a durable subscription, send a message with a very short TTL while the consumer is offline.
2. Wait past the TTL, then connect; verify the message is not processed as a valid event and check the expiry queue if configured.
3. Send another message with a long enough TTL; make the consumer intentionally roll back repeatedly.
4. Observe redelivery count, delay, and movement to the DLQ per policy.

**Lesson:** expired messages and poison messages have distinct terminal lifecycles.

### Exercise E — Lost ACK and Preventing Duplicate Processing

1. Consumer receives `OrderCreated(eventId=E-1001)` and writes an invoice record with unique key `E-1001`.
2. Intentionally crash after DB commit but before ACK.
3. Restart the consumer and observe redelivery.
4. Verify the unique key prevents inserting a second invoice; then ACK to finish the message at the broker.

**Lesson:** broker retention/redelivery must be paired with business-level idempotency.

## 16. Design and Operations Checklist

When reviewing an ActiveMQ-based flow, document every decision below:

| Question | Reason |
|---|---|
| Which destination/address name and protocol does the producer send to? | Avoid confusing logical destinations with concrete queues |
| Is the flow queue/anycast or topic/multicast? | Determines one-of-many vs. fan-out |
| Does each business group have its own subscription/queue? | Creates independent backlogs per group |
| Is the subscription durable, shared durable, or non-durable? | Determines offline behavior and concurrency |
| Are subscriptions/queues created before publishing? | Prevents dropping events for new groups |
| Are client ID, subscription name, and queue name stable? | Prevents orphaned subscriptions and fragmented backlogs |
| Is delivery mode PERSISTENT or NON_PERSISTENT? | Defines survival requirements across broker failure |
| What are the TTL, expiry address, and dead-letter address? | Defines paths on expiration or processing failure |
| Does ACK/commit occur before or after the business transaction? | Evaluates work loss and redelivery risk |
| Is there an event ID/idempotency key? | Prevents duplicates on retry/failover |
| What are the auto-create/auto-delete policies and queue deletion permissions? | Preserves proper resource lifecycles |
| Are pending, delivering, ACK, expiry, DLQ, disk, and lag tracked per subscription? | Detects slow or dead subscribers |
| Are safe runbooks in place for draining, replaying, unsubscribing, and deleting queues? | Prevents accidentally purging unprocessed data |
| Have broker restart, consumer crash, reconnect, and network partitions been tested? | Validates the system's actual guarantees |

## 17. Architectural Summary

**Destination routes where a message enters. Subscription determines which group is entitled to a copy. Consumer is the process pulling messages from the corresponding backlog. Retention is the set of rules deciding whether a message stays waiting, persists durably, expires, or enters error handling.**

In ActiveMQ Classic, you typically think in terms of **JMS queues/topics and durable subscriptions**, or **Virtual Topics with per-group queues**. In Artemis, you see more explicitly the **address → routing type → queue** model, where each multicast queue maintains an independent backlog and consumers read only from target queues.

A reliable design must answer both questions: **“Who must receive it?”** and **“Until when must the broker keep it?”** Simply picking queue/topic without deciding subscription identity, queue creation timing, persistence, TTL, ACK, DLQ, and idempotency still leaves the system vulnerable to lost events or duplicate processing even when the broker operates normally.
