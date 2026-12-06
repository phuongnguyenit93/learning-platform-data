# Topics and the One-Copy-Per-Subscription Model

> **Chapter:** Queues and Topics  
> **Context:** ActiveMQ Classic, ActiveMQ Artemis, and Java applications using JMS.  
> **Focus:** When a message is published to a topic, how the broker distributes it to **each eligible subscription**, how each subscription maintains independent backlog and ACKs, and when a subscriber does not receive a message.

## 1. One Event, Multiple Independent Consumer Groups

Suppose `order-service` publishes an `OrderPaid` event to the topic `orders.events`. Three groups are interested:

- **Notification:** sends an email to the customer.
- **Analytics:** updates revenue reports.
- **Fraud detection:** evaluates suspicious transactions.

The goal is for **every group to see the event**, rather than the three groups competing to grab a single message. Notification processing and ACKing the event must not cause Analytics to lose its copy before receiving it.

```mermaid
flowchart LR
    P["order-service<br/>publish OrderPaid E42"] --> T["Topic<br/>orders.events"]
    T -->|"logical copy"| N["Subscription: notification"]
    T -->|"logical copy"| A["Subscription: analytics"]
    T -->|"logical copy"| F["Subscription: fraud"]
    N --> C1["Email worker"]
    A --> C2["Analytics worker"]
    F --> C3["Fraud worker"]
```

**Foundational rule:** On a valid publish to a topic, the broker routes the message to **each existing and eligible subscription**. From there, each subscription has its own delivery lifecycle.

The key phrase is **“each subscription”**, not “each consumer process” and not “every subscriber that ever existed in the past”.

## 2. What Does “One Copy Per Subscription” Actually Mean?

We need to separate three concepts:

| Concept | Example | Role |
|---|---|---|
| **Topic** | `orders.events` | Destination to which a producer publishes an event |
| **Subscription** | `notification`, `analytics` | Registration to receive messages; determines an independent delivery stream, selector, and receipt state |
| **Consumer** | `notification-worker-1` | Process/object pulling messages from a subscription for processing |

The model can be stated as:

> If there are \(N\) subscriptions that are **in effect** and **match the routing/filter criteria** at publish time, each subscription receives one **logical copy** of the message. The broker does not necessarily create \(N\) full physical copies of the entire payload on disk.

At the broker level, a "copy" may be a message reference inside each subscription's queue, sharing physical payload storage depending on implementation. What matters to the application is:

- Subscription A ACKing its message **does not** automatically ACK subscription B's message.
- If A is slow, A's backlog can accumulate while B continues processing.
- If A rolls back, it can trigger redelivery within A without forcing B to receive the message again.
- Selectors and subscription lifecycles determine whether a message is placed into A at all.
- Logical copies can **expire** or move to a **DLQ** according to each queue's policies; therefore, "receiving a copy" does not guarantee business processing succeeded.

### 2.1. Concrete Walkthrough with Two Subscriptions

Suppose `S_email` and `S_analytics` are two pre-registered **durable subscriptions**. Both are temporarily offline. The producer publishes `E1` and `E2`, then Analytics connects first.

| Time | Action | `S_email` | `S_analytics` |
|---|---|---|---|
| \(t_0\) | Create two durable subscriptions, then disconnect consumers | No backlog | No backlog |
| \(t_1\) | Publish `E1`, `E2` | Pending `E1`, `E2` | Pending `E1`, `E2` |
| \(t_2\) | Analytics receives `E1` and commits | Pending `E1`, `E2` | `E2` remaining |
| \(t_3\) | Analytics receives `E2` and commits | Pending `E1`, `E2` | Empty |
| \(t_4\) | Email connects, receives `E1` | `E1` delivering, `E2` pending | Empty |
| \(t_5\) | Email commits `E1` then `E2` | Empty | Empty |

**Takeaway from the table:** Both subscriptions received **the same two event IDs** but with different processing times, backlogs, and ACK timings. The broker does not wait for every subscription to ACK before allowing one subscriber to proceed.

### 2.2. ACKs Belong to the Copy Within a Subscription

```mermaid
stateDiagram-v2
    state "S_email" as Email {
        [*] --> PendingE1
        PendingE1 --> DeliveringE1: dispatch E1
        DeliveringE1 --> AckedE1: ACK/commit
        DeliveringE1 --> PendingE1: rollback/recover
    }
    state "S_analytics" as Analytics {
        [*] --> PendingE1b
        PendingE1b --> DeliveringE1b: dispatch E1
        DeliveringE1b --> AckedE1b: ACK/commit
        DeliveringE1b --> PendingE1b: rollback/recover
    }
```

In this example, an ACK in `S_analytics` does not delete the pending copy in `S_email`. This also holds true when two subscriptions share the same topic name and the same filter, as long as they are **two independent subscription identities**.

## 3. Why Don't All Subscribers Receive Every Message?

The phrase "every subscriber receives a copy" is often overgeneralized. In practice, you must check **registration timing**, **subscription type**, and **filter conditions**.

### 3.1. Non-Durable Subscription: Exists Only While Active

For a standard non-durable subscriber:

1. A consumer connects and subscribes to the topic.
2. The broker begins delivering matching messages while the subscription is active.
3. The consumer closes and the subscription ends.
4. Messages published while that subscription does not exist **are not retained** for a newly created non-durable consumer to catch up on.

Example:

```text
10:00:00  email-service OFFLINE
10:00:01  Producer publishes E1
10:00:02  email-service creates non-durable subscriber
10:00:03  Producer publishes E2

Typical outcome:
  email-service does not receive E1;
  email-service receives E2 if connection and delivery are working.
```

This is not a broker message-loss bug. It is the semantics of a **non-durable topic subscription**. Nor does a topic automatically retain an infinite history of every event to replay for future subscribers.

### 3.2. Durable Subscription: Retains Backlog While Subscriber Is Offline

For a durable subscription:

1. The application **registers the durable subscription beforehand**.
2. The consumer may close/disconnect while the subscription remains on the broker.
3. Matching messages published after the subscription is established can be retained for the subscriber to receive upon returning.
4. ACKed messages are removed from that subscription's backlog.
5. Upon **unsubscribing** a durable subscription, its backlog and subscription identity can be deleted.

**Durable** describes the lifetime of the **subscription**, not that every message lives forever. TTL/expiry, storage policies, destination addresses, resource deletion, and broker health still affect recoverability. `DeliveryMode.PERSISTENT` is typically required when messages must survive a broker restart; configure persistence and test in practice.

In the classic JMS API, an unshared durable subscription is normally identified by the **pair** `clientID` and `subscriptionName`. Another client with a different `clientID` can create an independent subscription even with the same `subscriptionName`. Two concurrent active connections normally cannot claim the same `clientID`.

### 3.3. Selectors: Only Matching Subscriptions Receive the Message

Suppose an event has properties:

```java
TextMessage event = session.createTextMessage("OrderPaid");
event.setStringProperty("region", "HCM");
event.setStringProperty("tier", "VIP");
producer.send(event);
```

And two subscriptions:

- `S_hcm` uses selector `region = 'HCM'`.
- `S_hn` uses selector `region = 'HN'`.

This event can be routed to `S_hcm`, **not** to `S_hn` because the filter does not match. Therefore, the number of logical copies can be smaller than the total number of registered subscriptions.

In JMS, selectors evaluate **message properties/headers** using selector syntax; they do not directly search strings inside a `TextMessage` body. If a subscriber is recreated with a different selector on reconnect, check the broker/provider's subscription update rules; in some cases it may unsubscribe and re-register, altering the backlog.

### 3.4. No-Local and Permissions Also Affect Delivery

A JMS `TopicSubscriber` can specify `noLocal=true` to avoid receiving messages published by **the same connection**, depending on provider semantics and support. Additionally, missing create/consume permissions on the destination or subscription can cause registration to fail.

Therefore, before concluding "the topic dropped a copy", verify that the subscription actually exists, has a matching filter, and has permission to receive.

## 4. How Does One Copy Per Subscription Differ from Multiple Consumers on One Subscription?

This is a critical boundary when scaling out workers.

### 4.1. Two Different Subscriptions: Fan-Out

```text
Topic orders.events
  |
  +--> Subscription A --> Consumer A   (receives E1)
  |
  +--> Subscription B --> Consumer B   (receives E1)
```

**E1 goes to both A and B** if both subscriptions are valid, exist, and match the selector.

### 4.2. Two Consumers on One Shared Subscription: Load Sharing

When the JMS provider supports **shared subscriptions** (JMS 2.0 or corresponding API):

```text
Topic orders.events
  |
  +--> Shared subscription Billing
          |
          +--> Billing worker 1
          +--> Billing worker 2

One publish of E1 -> one logical copy in Billing
                  -> only one worker handles a given delivery of E1
```

Do not assume that running two processes on the shared subscription `Billing` means `E1` must go to both processes. They are **two consumers of the same subscription**, so they share the load from one backlog stream.

| Pattern | Logical subscriptions | How is a matching message delivered? | Use case |
|---|---:|---|---|
| Two independent online non-durable subscribers | 2 | One copy per subscriber | Two services needing the same live events while running |
| Two durable subscriptions with distinct names/identities | 2 | One copy per subscription, separate backlogs | Independent Email and Analytics, receiving even across offline periods |
| Two consumers on the same shared subscription | 1 | One copy in the subscription, one consumer receives per delivery | Scaling out one processing group |
| One JMS queue with two competing consumers | 1 queue | One message delivered to one consumer per delivery | Distributing work |
| Two subscriptions with different selectors | 2, though not both match | Only matching subscriptions receive | Routing by event type |

**Version note:** `Session.createSharedDurableConsumer(...)` belongs to the JMS 2.0 API. Projects using `javax.jms` JMS 1.1 and `activemq-client` 5.x cannot assume this method exists or that the broker supports it. When using shared subscriptions, verify the exact API/client/broker and deployed versions.

### 4.3. When One Consumer in a Shared Subscription Fails

A message `E1` delivered to worker 1 but not yet ACKed can be redelivered to worker 2 per policy. This is still **redelivery of one subscription's single copy**, not the broker fanning out an extra copy for worker 2. Thus, idempotency is still required even when workers share one subscription.

## 5. Mechanics in ActiveMQ Classic and Artemis

### 5.1. ActiveMQ Classic: Topics and Subscription Objects

In the JMS API, the producer creates a `Topic` and publishes. ActiveMQ Classic manages topic subscribers and durable subscriptions; each eligible subscription maintains its own dispatch/ACK state.

```java
Topic topic = session.createTopic("orders.events");
MessageProducer producer = session.createProducer(topic);
producer.send(session.createTextMessage("OrderPaid: O-42"));
```

**Do not equate** every Classic subscription with a physical queue named by a single universal formula. The API operates on JMS Topics and durable subscribers; how the broker organizes storage, prefetch, and subscription state is Classic-specific.

### 5.2. ActiveMQ Artemis: Multicast Addresses and Subscription Queues

Artemis uses an **address – queue – routing type** model. For a JMS topic, Artemis normally maps the destination to a **multicast address**. The broker creates or uses **a queue representing each subscription**.

```mermaid
flowchart TB
    P["Java Producer<br/>Topic orders.events"] --> A["Artemis address: orders.events<br/>MULTICAST"]
    A --> Q1["Subscription queue:<br/>notification"]
    A --> Q2["Subscription queue:<br/>analytics"]
    A --> Q3["Subscription queue:<br/>fraud"]
    Q1 --> C1["Consumer notification"]
    Q2 --> C2["Consumer analytics"]
    Q3 --> C3["Consumer fraud"]
```

A snippet inside `<addresses>` of `etc/broker.xml`:

```xml
<addresses>
  <address name="orders.events">
    <multicast/>
  </address>
</addresses>
```

This snippet illustrates a multicast address. Subscription queues can be dynamically created by Artemis when JMS clients subscribe, if address configuration, auto-create, and permissions allow. Declaring an address this way does not cause the broker to automatically create the three subscriptions `notification`, `analytics`, and `fraud` just because they are drawn in the diagram; applications still have to subscribe, or an administrator must configure the corresponding queues.

**Distinguishing anycast vs. multicast:**

- With **multicast**, each queue bound to the address that satisfies routing/filter rules can receive a reference to the message.
- With **anycast**, a message is routed to one matching queue according to routing policy, for load sharing.
- **Consumer count on a queue** does not increase the number of copies routed to that queue.

When the same address supports both anycast and multicast, check which routing type the client actually requests; do not infer it from the destination name alone.

### 5.3. Independent ACKs Do Not Mean Complete Resource Isolation

Multiple subscriptions on one topic can:

- have **different backlogs**, and ACKing in one queue does not complete messages in another;
- share the same broker, memory, disk, network, and paging resources;
- create **storage pressure** if a durable subscription stays offline for too long;
- be subject to queue/address policies, expiry, and resource limits that affect one another.

A lagging subscriber can increase overall broker storage usage even if other subscribers process fast. Independence of **delivery outcomes** does not guarantee complete isolation of performance and resources.

## 6. Hands-On Java JMS: Two Durable Subscriptions Receiving the Same Two Events

Experiment objectives:

1. Register two durable subscriptions **before publishing**.
2. Close both consumers to prove backlogs are retained while offline.
3. Publish two messages to a topic using a producer transaction.
4. Connect subscriber A, read, and commit both messages.
5. Connect subscriber B **after A has ACKed** and verify B still reads both events.

The experiment uses the **ActiveMQ Classic OpenWire JMS client** and `javax.jms`; it can be tested against ActiveMQ Classic or Artemis with OpenWire enabled, configured with multicast/topics, persistence, and permissions to create durable subscriptions.

### 6.1. Maven Dependency

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>5.18.5</version>
</dependency>
```

The version is an illustrative example. Choose a version supported by your project and tested for compatibility with your actual broker and Java runtime. This client uses the `javax.jms` API.

### 6.2. Complete Program

Create `TopicSubscriptionCopiesDemo.java`:

```java
import java.util.UUID;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Session;
import javax.jms.TextMessage;
import javax.jms.Topic;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class TopicSubscriptionCopiesDemo {

    private static final String SUBSCRIPTION = "orders";

    public static void main(String[] args) throws JMSException {
        String url = args.length > 0
                ? args[0]
                : "tcp://localhost:61616";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        String suffix = UUID.randomUUID().toString();
        String topicName = "demo.orders.events." + suffix;
        String notificationId = "notification-" + suffix;
        String analyticsId = "analytics-" + suffix;

        // Step 1: create two independent subscriptions and close consumers.
        registerDurable(factory, notificationId, topicName);
        registerDurable(factory, analyticsId, topicName);

        // Step 2: publish while both consumers are offline.
        publishTwo(factory, topicName);

        // Step 3: A receives and commits. B is not connected yet.
        consumeTwo(factory, notificationId, topicName);

        // Step 4: B still receives the same two events.
        consumeTwo(factory, analyticsId, topicName);
    }

    private static Connection openConnection(
            ActiveMQConnectionFactory factory) throws JMSException {
        String username = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        if (username != null && !username.isEmpty()) {
            return factory.createConnection(username, password);
        }
        return factory.createConnection();
    }

    private static void registerDurable(
            ActiveMQConnectionFactory factory,
            String clientId,
            String topicName) throws JMSException {

        Connection connection = openConnection(factory);
        try {
            // Client ID must be set before using the connection.
            connection.setClientID(clientId);
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Topic topic = session.createTopic(topicName);
                MessageConsumer subscriber =
                        session.createDurableSubscriber(topic, SUBSCRIPTION);
                subscriber.close();

                System.out.println("Created durable subscription: " + clientId);
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void publishTwo(
            ActiveMQConnectionFactory factory,
            String topicName) throws JMSException {

        Connection connection = openConnection(factory);
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Topic topic = session.createTopic(topicName);
                MessageProducer producer = session.createProducer(topic);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    sendEvent(session, producer, "E1", "OrderPaid");
                    sendEvent(session, producer, "E2", "OrderShipped");

                    session.commit();
                    System.out.println("Producer COMMIT E1 and E2.");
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

    private static void sendEvent(
            Session session,
            MessageProducer producer,
            String eventId,
            String eventType) throws JMSException {

        TextMessage message = session.createTextMessage(eventType);
        message.setStringProperty("eventId", eventId);
        producer.send(message);
    }

    private static void consumeTwo(
            ActiveMQConnectionFactory factory,
            String clientId,
            String topicName) throws JMSException {

        Connection connection = openConnection(factory);
        try {
            connection.setClientID(clientId);
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Topic topic = session.createTopic(topicName);
                MessageConsumer subscriber =
                        session.createDurableSubscriber(topic, SUBSCRIPTION);
                try {
                    connection.start();

                    for (int i = 0; i < 2; i++) {
                        Message received = subscriber.receive(10_000L);
                        if (!(received instanceof TextMessage)) {
                            session.rollback();
                            throw new IllegalStateException(
                                    clientId + " did not receive enough messages");
                        }

                        String eventId =
                                received.getStringProperty("eventId");
                        String body =
                                ((TextMessage) received).getText();

                        System.out.printf("%s received %s: %s%n",
                                clientId, eventId, body);

                        // ACK belongs to this subscription's receive transaction.
                        session.commit();
                    }
                } finally {
                    subscriber.close();
                }

                // Clean up only the durable subscription for the active client.
                session.unsubscribe(SUBSCRIPTION);
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

**Explanation of key details:**

- `notificationId` and `analyticsId` are **different**, so the pair `(clientID, subscriptionName)` creates two distinct durable subscriptions.
- Both subscriptions are created **before** the producer sends events. Subscribing for the first time after publishing does not materialize past events.
- The producer uses a transaction and `PERSISTENT`. This keeps the experiment closer to real backlog retention than an uncommitted send.
- Each subscriber receives two messages and calls `session.commit()` independently. A committing does not cause B to lose `E1` or `E2`.
- `session.unsubscribe(SUBSCRIPTION)` cleans up the subscription of the currently connected `clientID` after reading. Do not include this step in production if you need to preserve the subscription and backlog long-term.
- The topic name and client IDs include a UUID suffix so consecutive runs do not collide with old durable subscriptions.
- A connection with a given `clientID` is closed before opening the next connection with that same ID. Do not open two concurrent connections with the same client ID.

Typical console output:

```text
Created durable subscription: notification-...
Created durable subscription: analytics-...
Producer COMMIT E1 and E2.
notification-... received E1: OrderPaid
notification-... received E2: OrderShipped
analytics-... received E1: OrderPaid
analytics-... received E2: OrderShipped
```

The order of the two events in this simple example usually matches the producer's send order within the same session, absent priority/expiry or concurrency. In systems with multiple producers, parallel consumers, retries, priority, or clustering, **do not assume global ordering** across all subscriptions.

### 6.3. Broker Preparation and Common Failure Cases

The program uses a topic name with a UUID suffix. To run on Artemis, the test environment must **allow auto-creation of addresses and subscription queues** along with appropriate permissions. If you want an explicit address declaration, replace the Java `topicName` line with a fixed name `"demo.orders.events"` and configure a multicast address of the same name:

```xml
<addresses>
  <address name="demo.orders.events">
    <multicast/>
  </address>
</addresses>
```

When using a fixed name, you still need distinct `clientID`/subscription values to avoid colliding with leftovers from previous runs. The name in `<address name="...">` is **one specific address**, not a wildcard template that auto-creates sub-addresses. Ensure the OpenWire acceptor and security allow connecting, publishing, and creating/consuming durable subscriptions; otherwise subscribe or publish operations may be rejected.

With ActiveMQ Classic, an OpenWire connector typically listens on `tcp://localhost:61616` in development environments. With Artemis, you need an acceptor supporting `OPENWIRE`. The demo does not require switching the code to the Artemis Core client.

**This experiment does not cover** broker crashes, TTL, repeated rollbacks, selectors, distributed transactions, or HA topologies. It is a targeted test: **one event having independent backlogs and acknowledgments across two durable subscriptions**.

## 7. Copy Count and Storage Size: Do Not Multiply Mistakenly

Suppose a topic has four subscriptions:

| Subscription | Selector | Receives event `E7` with `region=HCM`, `tier=VIP`? |
|---|---|---|
| `S_all` | None | Yes |
| `S_hcm` | `region = 'HCM'` | Yes |
| `S_vip` | `tier = 'VIP'` | Yes |
| `S_hn` | `region = 'HN'` | No |

When `E7` is published, **three subscriptions** qualify. The model creates three **logical copies / delivery references**. If `S_hcm` has five consumers in the same shared subscription, the number of logical copies for `S_hcm` is still **one**.

Subscription count is not an exact formula for predicting disk usage. Artemis can share payload data across multiple queue references; Classic has its own store and topic subscription policies. For capacity planning, measure empirically:

- number of existing durable subscriptions, including offline ones;
- publish rate;
- message payload and metadata sizes;
- selector match ratio per subscription;
- ACK rate, retention, TTL, DLQ, and paging;
- persistence/replication/HA configuration.

The key takeaway is that **backlogs belong to individual subscriptions**, while total storage consumption depends on broker implementation and operational parameters.

## 8. Business Bugs Often Misattributed to Fan-Out Mechanics

### 8.1. “Notification Received It, Analytics Didn't”

Check in order:

1. Did `Analytics` create its subscription **before publish time**?
2. Is the subscription durable or non-durable? If non-durable, was the consumer online at publish time?
3. Are both using the exact same topic/address? On Artemis, is the routing type multicast?
4. Did a selector or `noLocal` filter out the event?
5. Was the message ACKed before business processing, or did another consumer on the same shared subscription receive it?
6. Did the message expire, move to DLQ, get deleted by unsubscribe, or get rejected by permissions?

Do not conclude that a topic delivers to only one subscriber without distinguishing **separate subscriptions** from **multiple consumers on the same subscription**.

### 8.2. “Analytics Rolling Back Caused Notification to Receive Duplicates”

In the pure model with two independent subscriptions, a rollback in Analytics only affects deliveries within Analytics. If Notification also receives duplicates, investigate other causes:

- The producer republished the same `eventId`.
- Notification had not ACKed yet and received a redelivery after a reconnect/crash.
- Two publish paths or a bridge/replication setup caused duplication.
- The two subscriptions or clients are not actually independent as designed.

Do not rely solely on `JMSMessageID` to decide whether two business events are distinct; define a stable `eventId` at the producer and implement idempotency around that key.

### 8.3. “Durable Subscription Is Enough for Exactly-Once”

It is not enough. A durable subscription preserves backlog while the consumer is offline; it does not make side effects outside JMS atomic.

Example:

```text
S_email receives E42
  -> Sends email successfully
  -> Process crashes before JMS commit
  -> Broker redelivers E42
  -> Risk of sending the email a second time
```

Handlers must implement idempotency keyed by `eventId`, delivery state, and retry policies. Especially for email/payment APIs, verify the downstream system's idempotency mechanism; adding only an in-memory local counter does not prevent duplicates across crashes.

### 8.4. “Topics Don't Need DLQ Monitoring”

One subscription can fail processing repeatedly while another subscription ACKs normally. Moving a failing copy from a subscription queue to a DLQ is governed by broker policy. Monitor **pending messages per subscription and the corresponding DLQs**, not just an aggregate topic queue metric.

## 9. Verifiable Fan-Out Testing

Run in a test environment with one topic, three subscriptions, and events with unique IDs.

| Test case | Setup | Expected outcome |
|---|---|---|
| Two online subscriptions | `S1`, `S2` independent, no filter | One matching event is delivered to both `S1` and `S2` |
| Independent ACK | `S1` receives and commits, `S2` has not received yet | `S2` still holds the message; not ACKed on its behalf |
| Offline durable | Register durable `S1`, disconnect, publish `E1` | `S1` reconnects and receives `E1` (if not expired/removed) |
| Late non-durable | Publish `E1`, then subscribe non-durable | Does not receive historical `E1` under normal semantics |
| Selector | `S_HCM` filters `region='HCM'`, `S_HN` filters `region='HN'` | Only the matching subscription receives the event |
| Shared subscription | Two workers on one shared sub | An event is not broadcast separately to both workers in the same sub |
| One-sided rollback | `S1` rolls back `E1`, `S2` commits `E1` | `S1` may redeliver; `S2` is not forced to redeliver |
| Slow subscriber | `S_slow` does not ACK, `S_fast` commits steadily | `S_slow` backlog grows independently; monitor broker resource pressure |
| Expiry / DLQ | Configure TTL or retry limit | Messages may leave a subscription per policy without business ACK |

### 9.1. Observing on Artemis

In Artemis, the one-queue-per-subscription model makes verification straightforward via the queues bound under a multicast address. For each subscription queue, track:

- backlog count (*message count*, per version definition);
- messages dispatched but not yet ACKed (*delivering count*);
- total messages added and acknowledged (*messages added/acknowledged*);
- consumer count;
- scheduled/expired/dead-lettered messages;
- consumer lag and oldest message age if exposed.

Do not use **the topic having one publisher** as a reason to collapse all subscriptions into a single ACK metric. A may be finished while B is still waiting.

### 9.2. Observing on Classic

In ActiveMQ Classic, inspect the list of topic subscriptions (durable/non-durable), dispatched/in-flight counts, pending counts, and ACK/dequeue metrics exposed by JMX/Web Console. Exact MBean/metric names and prefetch behavior differ from Artemis; check the **subscription** scope of metrics before comparing.

A helpful operational table:

| Event ID | Subscription | Dispatched | ACK/committed | Business outcome |
|---|---|---|---|---|
| `E42` | Notification | Yes | Yes | Email sent |
| `E42` | Analytics | Yes | No | Processing |
| `E42` | Fraud | No | No | Pending |

This table clearly shows **one event in three different states**. That is far more useful than concluding "E42 was processed" without stating by which subscription.

## 10. Applied Questions

1. A topic has three durable subscriptions, one of which has a non-matching selector. The publisher sends one message. How many logical copies are routed? Why?
2. Should two consumers on the same shared durable subscription both process the `OrderPaid` event? If two departments both need to process it, how must subscription configuration change?
3. A non-durable subscriber connects at 10:05; an event was published at 10:03. Why doesn't the subscriber receive that event?
4. Analytics ACKs `E9`, while Notification has been offline since before `E9` was published. If Notification had previously registered a valid durable subscription, is `E9` still waiting for Notification?
5. If one subscription repeatedly rolls back while other subscriptions process normally, which metrics should you inspect and how should idempotency be implemented?
6. In Artemis, a multicast address has three subscription queues, only one of which has consumers. Which queues can accumulate backlog? What changes if the other two queues were deleted non-durable subscriptions?

## 11. Further Reading

- [Apache ActiveMQ Classic – How do durable queues and topics work?](https://activemq.apache.org/components/classic/documentation/how-do-durable-queues-and-topics-work): durable subscription concepts and subscriber lifecycle.
- [Apache ActiveMQ Artemis – Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): multicast, subscription queues, anycast, and routing.
- [Apache ActiveMQ Artemis – Using JMS or Jakarta Messaging](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html): JMS Topics, durable subscribers, and clients.
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): topic semantics, durable/shared subscriptions, selectors, and acknowledgments.

**Key takeaway:** Topics enable **fan-out to each eligible subscription**, not necessarily to every process. Each subscription has its own backlog, redelivery, and ACK state; with shared subscriptions, multiple consumers **compete to consume from the same logical copy**. To ensure events are not missed while offline, pre-register durable subscriptions and test persistence, expiry, permissions, and duplicate handling.
