# Mapping JMS Queues, Topics, and subscriptions to addresses and queues

> **Chapter:** Artemis Routing  
> **Focus:** Apache ActiveMQ Artemis, Java JMS/Jakarta Messaging, `ANYCAST`, `MULTICAST`, subscription queues, `broker.xml` configuration, and testing message paths.  
> **Goal:** From a JMS contract, determine accurately **which address receives the message**, **which queue stores the message**, and **which consumer is permitted to receive it**, even when subscribers are temporarily offline.

## 1. Real-world problem: one topic, multiple receiving groups, multiple instances

An e-commerce application sends two kinds of messages:

- **Processing commands:** `orders.process` must be received by one worker; three workers can compete on the same queue.
- **Broadcast events:** `orders.events` is broadcast to Billing, Analytics, and Notification. Each service needs its own copy; two Billing instances must share **one common backlog**, rather than both processing every event.

In JMS, we typically call these two destinations **Queue** and **Topic**. Inside Artemis, the internal implementation is not just "queue or topic", but consists of **address**, **routing type**, and **queues bound to the address**.

```mermaid
flowchart LR
    P1["JMS Queue producer"] -->|"orders.process"| A["Address: orders.process<br/>ANYCAST"]
    A --> Q["Queue: orders.process"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]

    P2["JMS Topic publisher"] -->|"orders.events"| T["Address: orders.events<br/>MULTICAST"]
    T --> B["Subscription queue: Billing"]
    T --> N["Subscription queue: Notification"]
    T --> L["Subscription queue: Analytics"]
    B --> B1["Billing instance A"]
    B --> B2["Billing instance B"]
    N --> N1["Notification"]
    L --> L1["Analytics"]
```

On the queue branch, messages are stored in **one queue** and workers compete to process them. On the topic branch, the broker routes **one matching copy to each subscription queue**. One or more consumers reading **the same** subscription queue can compete to process that group's backlog, depending on API and subscription mode.

**Foundational rule of this lesson:** In Artemis, **the address receives and routes**, while **the queue stores messages waiting or in delivery**. A `JMS Topic` maps to a *multicast address*, and **each subscription** is implemented via a queue attached to that address.

## 2. Four concepts to distinguish immediately

| Concept | Answers the question | Example | Pitfall to avoid |
|---|---|---|---|
| **JMS Queue** | How does the Java app send/receive point-to-point? | `session.createQueue("orders.process")` | Treating JMS Queue as only an address name and forgetting the broker-side queue |
| **JMS Topic** | How does the publisher broadcast events to subscriptions? | `session.createTopic("orders.events")` | Thinking a topic retains history when no subscription exists |
| **Artemis address** | Where are messages sent and with which routing type? | `orders.events`, `MULTICAST` | Assuming each address has exactly one queue |
| **Artemis queue** | Which message copy is waiting for consumer/ack? | Billing's queue bound to `orders.events` | Thinking every queue is a JMS Queue accessed via `createQueue` |

Two primary routing types:

- **`ANYCAST`:** messages are routed to **one matching queue** of the address; consumers on the same queue compete for messages. When an address has multiple anycast queues, Artemis selects one suitable queue per broker routing; it does **not** send a copy to each anycast queue.
- **`MULTICAST`:** messages are routed to **all matching multicast queues** bound to the address. Each queue has its own backlog, acknowledgment, redelivery, and consumer state.

Consequently, a queue `billing.orders` under multicast address `orders.events` is still a **real broker queue**, even though the application treats it as a "Topic subscription". Conversely, `orders.process` serves as both address name and queue name in the common JMS Queue convention; identical names do **not** mean the address and queue are the same entity.

### 2.1. Routing and delivery are two distinct phases

```text
Phase 1 — routing:
  producer -> address -> anycast/multicast -> queue(s)

Phase 2 — delivery:
  queue -> consumer -> process -> acknowledgment/commit
```

When Billing hits a business error and rolls back, the message in Billing's subscription queue can be redelivered; the message **in Analytics's queue** is not rolled back alongside Billing. This is a crucial independence property of the fan-out model.

### 2.2. Do not use one name for two different contracts

Artemis allows an address to have both `ANYCAST` and `MULTICAST`. However, mixing JMS Queue, JMS Topic, or multiple protocols on **the same name** increases the chance of unexpected routing, especially when clients do not set routing type explicitly.

An operationally clean convention:

```text
orders.commands       -> JMS Queue / ANYCAST
orders.events         -> JMS Topic / MULTICAST
payments.commands     -> JMS Queue / ANYCAST
payments.events       -> JMS Topic / MULTICAST
```

If you genuinely need a mixed address, determine the routing type of every producer/protocol and write explicit tests; never guess from names alone.

## 3. Mapping JMS Queue: ANYCAST address and work queue

Suppose:

```java
Queue queue = session.createQueue("orders.process");
MessageProducer producer = session.createProducer(queue);
```

In the common pattern, Artemis maps JMS Queue `orders.process` to:

```text
JMS Queue "orders.process"
           |
           v
address: orders.process      routing type: ANYCAST
           |
           v
queue:   orders.process      (bound to the address)
           |
      +----+----+
      |         |
   Worker A  Worker B          competing to pull messages
```

When auto-create is enabled appropriately, the broker can create the ANYCAST address and corresponding queue on demand. In production, static explicit configuration helps avoid typos.

### 3.1. Static configuration in `broker.xml`

Place the following **inside the `<addresses>` section** of the Artemis configuration:

```xml
<addresses>
  <address name="orders.process">
    <anycast>
      <queue name="orders.process" durable="true"/>
    </anycast>
  </address>
</addresses>
```

**Reading the configuration layer by layer:**

1. `<address name="orders.process">` is where messages are sent.
2. `<anycast>` specifies competing-style routing.
3. `<queue name="orders.process">` stores messages waiting for consumers.
4. `durable="true"` refers to **durability of the queue definition**; it does not make every message persistent by itself. Producers still need `DeliveryMode.PERSISTENT` along with proper storage/transaction settings.

**This differs from "one copy per worker".** When Worker A and Worker B both read `orders.process`, each pending message is delivered to one consumer at a time; after errors/rollbacks it can be redelivered. It does not promise exactly-once database side effects: consumers must be idempotent.

### 3.2. When queue name differs from address name

In the Core API/management, Artemis permits:

```xml
<address name="orders.process">
  <anycast>
    <queue name="orders.workers"/>
  </anycast>
</address>
```

This is an address with a separately named bound queue. However, Java JMS:

```java
Queue q = session.createQueue("orders.process");
```

should not be assumed to automatically find and read `orders.workers` across all versions/configs. Under standard JMS Queue contracts, use a queue name matching the address; when needing to access a specific differently named queue, consider **Fully Qualified Queue Name (FQQN)** or appropriate API/core config, and test in practice.

## 4. Mapping JMS Topic: MULTICAST address and per-subscription queues

With JMS:

```java
Topic topic = session.createTopic("orders.events");
MessageProducer publisher = session.createProducer(topic);
```

Artemis routes to **multicast address** `orders.events`. The broker does not need a single global queue named `orders.events` to "hold all events"; instead, **each subscription is the entity that owns a queue**.

### 4.1. Registering a subscription creates a broker-side queue

Consider three subscribers:

| Subscriber | Messages subscription needs | Queue holding backlog | State to manage |
|---|---|---|---|
| Billing | All Billing contract events | Queue for Billing subscription, bound to `orders.events` | Pending, delivering, retry/DLQ, durable identity |
| Analytics | All events or custom selector | Queue for Analytics subscription | Pending, selector, throughput, backlog |
| Notification | Only `eventType='OrderCreated'` | Queue for Notification subscription | Filter/selector, expiration, retry |

Each queue receives messages per routing and matching filters. One publisher sending an event can increase **message count on multiple queues**. This is fan-out by **subscription**, rather than the broker delivering a message once and waiting for three services to acknowledge on one shared queue.

Example configuring only the topic address:

```xml
<addresses>
  <address name="orders.events">
    <multicast/>
  </address>
</addresses>
```

The broker has a multicast address, **but no subscription queues yet unless subscribers create them or queues are preconfigured**.

When a publisher emits an event before any matching subscription exists, the message **is normally not retained for later subscribers to read**. To retain events for a service while offline, the service must create a durable subscription before going offline (or have a pre-provisioned multicast queue). Artemis is a message broker and does not natively provide full history replay like a commit log.

### 4.2. Creating static multicast queues for dedicated streams

If a queue must exist from broker startup, declare it explicitly:

```xml
<addresses>
  <address name="orders.events">
    <multicast>
      <queue name="billing.orders.events" durable="true"/>
      <queue name="analytics.orders.events" durable="true"/>
    </multicast>
  </address>
</addresses>
```

Both `billing.orders.events` and `analytics.orders.events` receive **one copy of matching messages** when a producer sends to address `orders.events` with `MULTICAST` routing.

**However:** these two queues are **admin-named multicast queues**, not automatically identical to subscriptions created via JMS `createDurableSubscriber(topic, subscriptionName)`. The JMS provider uses its own identity convention and queue naming for durable subscriptions. Creating a static queue `billing.orders.events` while also calling `createDurableSubscriber` can produce **two separate queues** and unintended duplicate event copies.

Therefore, pick one path clearly:

- **JMS subscription lifecycle:** create durable/shared durable subscriptions via the JMS API; manage via JMS identity.
- **Broker-managed multicast queue:** create queues in the broker and have queue consumers access those exact queues, e.g. via FQQN; manage backlog/ownership via broker config.

Do not mix the two approaches without verifying the actual queues created on the broker.

## 5. Subscription map: non-durable, durable, and shared

A JMS Topic supports multiple subscription types. They differ primarily in **queue lifecycle** and **how many consumers share one subscription**.

| Contract | Typical API | Queue on Artemis | When subscriber is offline | Multiple instances sharing one subscription? |
|---|---|---|---|---|
| Non-durable | `session.createConsumer(topic)` | Temporary non-durable subscription queue | Subscription/queue normally cleaned up on close; does not retain events sent after closing for that subscriber | Each `createConsumer` is normally a separate subscription |
| Non-shared durable | `session.createDurableSubscriber(topic, "orders-v1")` | Durable queue keyed by subscriber identity | Matching backlog can continue to be retained | Cannot open multiple concurrent consumers on the same non-shared durable subscription |
| Shared non-durable (JMS 2.0) | `session.createSharedConsumer(topic, "orders-v1")` | One shared non-durable subscription queue | No persistence guarantee once consumers leave as with durable | Yes, consumers share messages |
| Shared durable (JMS 2.0) | `session.createSharedDurableConsumer(topic, "orders-v1")` | One shared durable subscription queue | Continues retaining matching messages per durable semantics | Yes, consumers in the same shared durable subscription share load |

**Distinguish two meanings of "shared":**

- **Across different subscriptions:** multicast **replicates** events; each group receives a copy.
- **Across consumers within one shared subscription:** on one queue, instances **compete** to consume, rather than each instance getting a copy.

Shared subscriptions require JMS 2.0 or the corresponding Jakarta Messaging API and client/provider support; do not attempt to use these APIs on a JMS 1.1 client.

### 5.1. Durable subscription identity

With traditional JMS creation:

```java
connection.setClientID("billing-service");
Topic topic = session.createTopic("orders.events");
MessageConsumer sub =
        session.createDurableSubscriber(topic, "billing-orders-v1");
```

The subscription is identified by the JMS contract, consisting of `clientID` and **subscription name** per subscription kind. Artemis maps that identity to a durable broker queue. The **actual queue name** is a provider/version detail, so inspect it in the management console/JMX before writing automation or migration mappings.

- Use a **stable** `clientID` across reconnects to resume the same durable backlog.
- Do not generate a random `clientID` on each deployment if the goal is continuing the same subscription.
- Do not assign the same `clientID` to multiple concurrently active non-shared connections; it causes identity errors or fails to scale as intended.
- Changing subscription name, `clientID`, or selector/noLocal can create a different identity or require unsubscribe/recreate; plan how to handle old backlogs.
- Durable subscriptions **cannot** read messages published *before the subscription was first created*, unless the system provides a separate storage/replay mechanism.

### 5.2. The case of two Billing instances

**Wrong expectation:** Each Billing instance creates a durable subscription named `orders-v1` with `clientID` = its own hostname; the team assumes there is one Billing group. In reality those are **two identities**, potentially creating two queues and processing **two copies of every event**.

To make two instances share one backlog:

1. Use a **shared durable subscription** via JMS 2.0/Jakarta APIs, or
2. Provision **one multicast queue** and point queue/FQQN consumers at that same queue, if architecture allows.

Conversely, if you genuinely want every instance to receive every event, use **separate subscriptions** and accept the fan-out and increased storage cost.

### 5.3. Naming and filtering by contract

For topic `orders.events`, name subscriptions after the **service and contract version**:

```text
clientID:          billing-service
subscriptionName: billing-orders-v1
topic:            orders.events
selector:         eventType IN ('OrderCreated', 'OrderCancelled')
```

When schema/selectors change substantially, decide how to handle old backlogs. Do not arbitrarily change `clientID` or `subscriptionName` and leave orphaned durable queues accumulating indefinitely.

## 6. Detailed sequence: one publish and three independent outcomes

Suppose subscriptions already exist before publishing:

- Billing uses a durable subscription with selector `eventType='OrderCreated'`.
- Analytics uses a durable subscription with no selector.
- Notification uses an actively connected non-durable consumer.
- Event has `eventType='OrderCreated'`.

```mermaid
sequenceDiagram
    participant P as Orders producer
    participant A as Artemis MULTICAST address
    participant B as Billing subscription queue
    participant L as Analytics subscription queue
    participant N as Notification subscription queue
    participant BC as Billing consumer
    participant LC as Analytics consumer
    participant NC as Notification consumer

    P->>A: JMS Topic send(OrderCreated)
    A->>B: Copy if selector matches
    A->>L: Copy
    A->>N: Copy (if subscriber active)
    B->>BC: Deliver
    L->>LC: Deliver
    N->>NC: Deliver
    BC-->>B: rollback / redelivery
    LC-->>L: commit / ack
    NC-->>N: commit / ack
    Note over B,L: Billing retry does not roll back Analytics
```

If `Notification` goes offline before publish and its **non-durable subscription closed**, its temporary queue no longer retains the event for replay. If Billing is offline while its durable queue still exists, the broker continues storing messages routed to Billing's queue per delivery/persistence semantics.

**Durability note:** "durable subscription" refers to durability **of the subscription/queue**, whereas a message's survival across a broker crash also depends on `DeliveryMode.PERSISTENT`, transactions, store/journal, and sync-write configuration.

## 7. `broker.xml` configuration aligned with JMS contracts

Example destination set:

- `orders.process`: ANYCAST JMS Queue, statically declared queue.
- `orders.events`: MULTICAST JMS Topic, declared address; subscription queues are created by clients when registering.
- `DLQ`: queue receiving failed messages per operational policy.

### 7.1. Declaring addresses and routing

```xml
<!-- Place inside the <addresses> section of Artemis broker.xml -->
<addresses>
  <address name="orders.process">
    <anycast>
      <queue name="orders.process" durable="true"/>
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
```

In this configuration, **the command queue exists from startup**, whereas **individual JMS topic subscription queues may not exist yet** until subscribers create them.

### 7.2. Auto-create: disable on fixed Queues, allow subscription creation on Topics

In Artemis, `auto-create-addresses` and `auto-create-queues` belong to **address settings**. Do not disable all auto-create and expect JMS clients to still register durable subscriptions dynamically, because each subscription needs a queue.

An illustrative strategy:

```xml
<!-- Place inside the <address-settings> section of broker.xml -->
<address-settings>
  <!-- Fixed queue: do not allow typos to spawn new addresses/queues -->
  <address-setting match="orders.process">
    <auto-create-addresses>false</auto-create-addresses>
    <auto-create-queues>false</auto-create-queues>
  </address-setting>

  <!-- Pre-provisioned topic address; allow creating subscription queues -->
  <address-setting match="orders.events">
    <auto-create-addresses>false</auto-create-addresses>
    <auto-create-queues>true</auto-create-queues>
    <dead-letter-address>DLQ</dead-letter-address>
    <max-delivery-attempts>5</max-delivery-attempts>
    <redelivery-delay>2000</redelivery-delay>
  </address-setting>
</address-settings>
```

**Do not copy this config as a complete security whitelist.** It only has two specific matchers; `orders.proces` (a typo) **does not match** `orders.process`, so it could fall back to `address-setting match="#"` or default policy and still be auto-created. To block unlisted names, combine **authorization, namespace-covering matchers, and testing with application accounts**.

Also remember:

- `auto-create-addresses=false` requires the address to exist before clients use it.
- `auto-create-queues=false` requires the queue to be pre-provisioned; this suits fixed queues but can prevent JMS Topics from creating new subscription queues.
- `auto-delete-queues`, `auto-delete-addresses`, and cleanup conditions must be designed specifically per queue type; never enable generic cleanup that deletes durable backlogs.
- `orders.events` may be configured as MULTICAST, yet a JMS client/provider lacking matching routing type support can still fail or send to the wrong destination type.

### 7.3. Security for subscription queue creation

Granting topic send permission and subscription queue creation permission are **two independent decisions**. A publisher does not need permission to create durable subscriptions, while services reading the topic may need permission to create durable/non-durable queues.

Below is an **illustrative** policy snippet placed in `<security-settings>`; pair it with real authentication, roles, TLS, and admin permissions:

```xml
<security-settings>
  <security-setting match="orders.events">
    <permission type="send" roles="orders-publishers"/>
    <permission type="consume" roles="billing,analytics,notifications"/>
    <permission type="createDurableQueue" roles="billing,analytics"/>
    <permission type="deleteDurableQueue" roles="billing,analytics"/>
    <permission type="createNonDurableQueue"
                roles="billing,analytics,notifications"/>
    <permission type="deleteNonDurableQueue"
                roles="billing,analytics,notifications"/>
    <permission type="createAddress" roles="broker-admins"/>
    <permission type="deleteAddress" roles="broker-admins"/>
  </security-setting>
</security-settings>
```

The roles above are merely examples. The broker may need other permissions for application queues, management, temporary queues, or system destinations. **Test both allowed and denied cases**, especially both initial durable subscription creation and reconnecting after the queue already exists.

### 7.4. Configuring static multicast queues with queue-level filters

If you prefer a broker-managed queue rather than JMS-created subscriptions:

```xml
<addresses>
  <address name="orders.events">
    <multicast>
      <queue name="billing.orders.created" durable="true">
        <filter string="eventType = 'OrderCreated'"/>
      </queue>
      <queue name="analytics.orders.all" durable="true"/>
    </multicast>
  </address>
</addresses>
```

When sending to topic `orders.events`:

- `billing.orders.created` only receives messages with an `eventType` property matching the filter.
- `analytics.orders.all` receives all events matching the routing.
- Queue filters apply **before messages are added to the queue**. Non-matching messages are never placed in that queue's backlog; you cannot "change the selector later and reread" events that were never enqueued.

Do not include both `<address name="orders.events">` configurations at once: examples `7.1` and `7.4` are **two alternative configuration options**.

## 8. FQQN: accessing a specific queue under an address

Artemis supports **Fully Qualified Queue Name (FQQN)** with the syntax:

```text
address::queue
```

Example for a queue configured under `<multicast>`:

```text
orders.events::billing.orders.created
```

This means: "access queue `billing.orders.created` bound to address `orders.events`". It is useful when an address has multiple queues of the same routing type or when a consumer needs **one specific queue**.

A JMS Queue consumer using the Artemis client can reference an FQQN:

```java
Queue billingQueue =
    session.createQueue("orders.events::billing.orders.created");
MessageConsumer consumer = session.createConsumer(billingQueue);
```

When a publisher sends to JMS Topic `orders.events` with MULTICAST routing, queue `billing.orders.created` receives the filter-matching copy; the consumer reads that exact queue.

**Distinguishing FQQN from JMS Topic subscriptions:**

| Access method | Who manages identity? | Data path |
|---|---|---|
| `createDurableSubscriber(topic, name)` | JMS provider manages durable subscription by identity | Topic → provider's subscription queue |
| `createSharedDurableConsumer(topic, name)` | JMS 2.0 shared subscription | Topic → one shared subscription queue |
| `createConsumer(createQueue("address::queue"))` | Application/broker manages the named queue | Address → explicitly named queue via FQQN |

The FQQN path **does not create the same durable subscription identity** as `createDurableSubscriber` and is not standard JMS syntax portable across all vendors. Use it when Artemis coupling is acceptable and queue names, routing, and consume permissions have been verified.

**Warning:** do not construct FQQN strings from unvalidated user input; if the application holds broad permissions, this could allow accessing queues outside the intended scope.

## 9. Java JMS: testing queue and topic routes properly

Examples use `javax.jms` with a JMS 2.0–compatible Artemis client; if your project uses `jakarta.jms`, use the corresponding Jakarta artifact and imports. In these snippets, `ConnectionFactory` is:

```java
import javax.jms.ConnectionFactory;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

// Artemis broker with Core acceptor at illustrative port.
ConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
```

In Maven, select `artemis-jms-client` (`javax.jms` namespace) or the corresponding Jakarta client matching **your exact Artemis version**. Do not copy dependencies from a Classic application after switching to the Artemis Core client. These samples omit pooling frameworks and credentials to focus on routing; production must manage TLS, authentication, and connection lifecycles.

### 9.1. Sending commands via JMS Queue or publishing via JMS Topic

```java
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.Destination;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Session;
import javax.jms.TextMessage;

public final class RoutingProducer {
    public static void send(ConnectionFactory factory, boolean asTopic,
                            String orderId) throws JMSException {
        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Destination destination = asTopic
                        ? session.createTopic("orders.events")
                        : session.createQueue("orders.process");

                MessageProducer producer = session.createProducer(destination);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    TextMessage message = session.createTextMessage(
                            "{\"orderId\":\"" + orderId + "\"}");
                    message.setStringProperty(
                            "eventType", asTopic ? "OrderCreated" : "ProcessOrder");
                    message.setStringProperty("eventId", "order:" + orderId);

                    try {
                        producer.send(message);
                        session.commit();
                    } catch (JMSException | RuntimeException error) {
                        session.rollback();
                        throw error;
                    }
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

The example builds a JSON string for readability; real applications should use a serializer and validate input. When `asTopic=false`, messages go to `orders.process` via JMS Queue/ANYCAST. When `asTopic=true`, messages go to `orders.events` via JMS Topic/MULTICAST.

**Key point:** `session.createQueue(...)` and `session.createTopic(...)` represent **two different JMS destination types**. Do not try to send to a topic by creating a JMS Queue with the same name and expecting Artemis to fan out automatically.

### 9.2. Queue consumer: two workers on the same queue

```java
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

public final class WorkQueueConsumer {
    public static void receiveOne(ConnectionFactory factory)
            throws JMSException {
        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("orders.process");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    connection.start();
                    Message message = consumer.receive(5_000L);

                    if (message == null) {
                        return;
                    }
                    try {
                        if (!(message instanceof TextMessage)) {
                            throw new IllegalArgumentException("Expected text");
                        }
                        String eventId = message.getStringProperty("eventId");

                        // Production: idempotent processing by eventId in DB.
                        System.out.println(eventId + " received by worker");
                        session.commit();
                    } catch (JMSException | RuntimeException error) {
                        session.rollback();
                        throw error;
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
}
```

Run two `WorkQueueConsumer` instances on the same queue. Successful processing count per `eventId` must be once at the business layer, but **delivery can repeat** on rollback/crash. Rely on idempotency when applying side effects.

### 9.3. Creating a durable topic subscription before publishing

```java
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Session;
import javax.jms.Topic;

public final class BillingSubscriber {
    public static void receiveOne(ConnectionFactory factory)
            throws JMSException {
        Connection connection = factory.createConnection();
        try {
            // Fixed identity so it can reconnect to the same backlog.
            connection.setClientID("billing-service");

            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Topic topic = session.createTopic("orders.events");
                MessageConsumer subscriber =
                        session.createDurableSubscriber(
                            topic, "billing-orders-v1");
                try {
                    connection.start();
                    Message message = subscriber.receive(5_000L);
                    if (message == null) {
                        return;
                    }
                    try {
                        System.out.println("Billing received: " +
                                message.getStringProperty("eventId"));

                        // Production: commit idempotent DB logic before JMS commit.
                        session.commit();
                    } catch (JMSException | RuntimeException error) {
                        session.rollback();
                        throw error;
                    }
                } finally {
                    subscriber.close();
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

To prove the durable queue persists while the subscriber is offline:

1. Run `BillingSubscriber` once to create the durable subscription, then close the connection.
2. Use `RoutingProducer.send(factory, true, "ORD-42")` to publish an event while Billing is offline.
3. Reopen `BillingSubscriber` with the **same** `clientID` and subscription name, and observe the message.
4. Check the Artemis management console: the subscription queue bound to `orders.events` holds backlog while the client is offline.

If initial subscription registration happens **after** the publish step, do not expect old events to be replayed automatically.

### 9.4. Load sharing across multiple Billing instances via shared durable subscription

With JMS 2.0:

```java
Topic topic = session.createTopic("orders.events");

// JMS 2.0 API: consumers sharing a subscription split one backlog.
// Use a consistent identity per provider contract.
MessageConsumer shared =
        session.createSharedDurableConsumer(
                topic, "billing-orders-shared-v1");
```

Across two processes, intentionally use **the same subscription identity**, and verify both consumers read **one queue** without creating two queues. Distinguish traditional `createDurableSubscriber` (unshared) from `createSharedDurableConsumer`. With Jakarta Messaging, use the corresponding API/namespace.

Some frameworks automatically manage `clientID`, subscription names, or shared/durable flags via configuration. Inspect **broker outputs** (queue bindings, durable flag, consumers) rather than guessing from Spring bean names or annotations.

## 10. How do selectors, filters, and routing affect backlog?

In JMS, messages can be filtered by properties:

```java
Topic events = session.createTopic("orders.events");

MessageConsumer billing = session.createDurableSubscriber(
        events,
        "billing-created-v1",
        "eventType = 'OrderCreated'",
        false
);
```

With Artemis, a durable subscription uses a corresponding queue; the broker can attach a filter and only store messages matching the selector. **Queue filters** and **consumer selectors** are not always equivalent in where they apply, so verify:

- Queue filter: non-matching messages **are not placed into that queue**.
- Consumer selector on a shared queue: non-matching messages may remain in the queue for other matching consumers to process, depending on how the provider implements selectors.
- JMS Topic subscription selector: tied to the subscription contract, restricting which events the subscriber wants; changing the selector of an existing durable subscription requires lifecycle and backlog management.

**Example:** Billing processes only `eventType='OrderCreated'`, Analytics processes all events. Publish 100 `OrderCreated` and 100 `OrderCancelled` events, and expected routed counts are:

| Queue/subscription | Routed copies received |
|---|---:|
| Billing selector `OrderCreated` only | 100 |
| Analytics no selector | 200 |
| Queue `orders.process` | 0 from **topic publishes** |

Those are **routed** message counts per the assumed config/filters, not counts of successfully processed business transactions. Once all are ACKed, pending queue counts can drop to 0.

### 10.1. Routing and ordering

- Within **one queue**, parallel processing, redelivery, priority, selectors, consumer window, and failover can make completion order **differ from business event order**.
- Two subscription queues have different speeds and completion orders; there is no shared atomic commit between Billing and Analytics just because the publisher sent one event.
- If business logic requires ordering by `orderId`, consider `JMSXGroupID`/message grouping and test group rebalancing during consumer failover.

Do not turn `MULTICAST` into a promise that "every service will process events simultaneously, in the same order, and exactly once".

## 11. Acknowledgment, transactions, retries, and DLQ live on the subscription queue

For a message sent to `orders.events`:

1. Artemis routes copies to matching multicast queues.
2. Each queue's consumer receives and processes independently.
3. `session.commit()` or acknowledgment is recorded by the broker **for that queue's delivery**.
4. If one consumer rolls back, only the copy being processed in that subscriber's queue is redelivered per policy.
5. Upon exceeding max delivery attempts, the message may be sent to the dead-letter address/queue configured for that source.

Previously mentioned `<address-settings>` example:

```xml
<address-setting match="orders.events">
  <dead-letter-address>DLQ</dead-letter-address>
  <max-delivery-attempts>5</max-delivery-attempts>
  <redelivery-delay>2000</redelivery-delay>
</address-setting>
```

This snippet cannot run standalone; it requires proper DLQ address/queue, routing, security, and storage. Depending on Artemis configuration, DLQ/expiry may be further organized by original queue. Preserve origin metadata for investigation and controlled redrive.

**An example:** Billing fails repeatedly, so the event on Billing's queue goes to DLQ; Analytics already processed and committed normally. When redriving Billing, deduplicate by `eventId` because Billing may have partially processed the event (e.g., DB commit succeeded while JMS commit failed).

## 12. Operations: inspect both address and queue together

Artemis's console/management/JMX typically exposes two observation layers:

- **Address:** name, routing types, routing overview, applied policies.
- **Queue:** bound address, routing type (`ANYCAST`/`MULTICAST`), durable flag, filter, message count, delivering count, consumer count, acked/added counts, scheduled/expiry, DLQ.

### 12.1. Investigation checklist when topic publish "succeeds" yet subscriber receives nothing

1. Is the producer creating a **JMS Topic** `orders.events`, or mistakenly a `JMS Queue` with the same name?
2. Does address `orders.events` have `MULTICAST`?
3. Did Billing's subscription queue already exist **before the event was published**?
4. Is the subscription queue bound to the right address with routing type `MULTICAST`?
5. Did a selector on the subscription/queue filter the message out of the queue?
6. Did durable identity (`clientID`, subscription name, shared flag) change across deployments?
7. Is the consumer reading the right queue or creating a new queue?
8. Is the message pending, delivering, scheduled, expired, or moved to DLQ?
9. Was broker queue creation blocked by `auto-create-queues` or security roles?
10. Over which protocol did the producer send, and did it specify the proper routing type?

For example, if Billing's queue shows `messageCount=100` and `consumerCount=0`, the issue may be Billing offline or wrong identity. If the queue **does not exist**, investigate subscription registration/permissions before concluding messages were lost.

### 12.2. Storage cost during fan-out

A 20 KiB event sent to 10 multicast subscription queues can create multiple independent queue references/deliveries. The broker may optimize shared body storage, yet **never assume fan-out resources and costs equal those of a single queue**. As backlog and durable subscriptions grow, metadata, paging, dispatch, storage, and cleanup time also grow.

When sizing, measure actual subscription counts, offline rates, P95/P99 payloads, retries, durable backlogs, and storage limits; avoid blindly multiplying payload size while ignoring broker storage optimizations or overhead.

### 12.3. Cleaning up unused durable subscriptions

When removing a consumer service or renaming a subscription, the old durable queue can continue accumulating messages. You need to:

- Identify the JMS identity and actual bound queue.
- Inventory pending/in-flight/DLQ messages and business history.
- Decide to drain, export, or retire.
- Call `Session.unsubscribe("subscriptionName")` with the matching identity per JMS/provider rules, typically when the subscription is inactive, or use controlled admin operations.
- Confirm old clients do not recreate the queue.

Do not blindly delete a durable queue just because `ConsumerCount=0`. With durable subscriptions, **an offline consumer is an intentional state**.

## 13. Hands-on exercises: proving each mapping

### Exercise A — Anycast JMS Queue and competing consumers

**Setup:** statically declare `orders.process` per Section 7.1, start two workers using `WorkQueueConsumer`.

1. Send 20 commands to JMS Queue `orders.process` with distinct `eventId` values.
2. Let both workers consume until the queue is drained.
3. In the console, verify there is exactly one anycast queue and consumer count is 2 while active.
4. Compare receive counts, acks, and duplicates by `eventId` at the app layer.

**Pass criteria:** no fan-out of one message to every worker; total **business effects** equal 20. Even if redeliveries occur, no duplicate side effects are created.

### Exercise B — JMS Topic fan-out to two durable subscriptions

1. Create two durable subscriptions with **different identities**: Billing and Analytics.
2. Close both consumers while keeping the broker running.
3. Publish 10 `OrderCreated` messages to JMS Topic `orders.events`.
4. Observe two queues under the multicast address, each holding the expected backlog.
5. Restart both subscribers and verify each group processes 10 events.

**Pass criteria:** the broker retains two independent backlogs per subscription; Billing and Analytics do not share a single queue.

### Exercise C — Shared durable subscription: two instances, one queue

1. Create two consumers via `createSharedDurableConsumer` using the same subscription name/identity.
2. Publish 50 events to `orders.events`.
3. Verify there is **one shared subscription queue** with 2 consumers, not two Billing queues.
4. Reconcile 50 unique `eventId` entries in the DB after commit.

**Pass criteria:** each event has one business result for the Billing group, not 50 results per instance. Distribution between the two instances need not be 50/50.

### Exercise D — No subscription at publish time

1. Use a new test topic with no durable subscriptions and no static multicast queues.
2. Publish 10 persistent messages.
3. **Afterwards**, create a durable subscriber.
4. Record received message count, then publish 10 more events while the subscriber is active or registered.
5. Reconnect and compare.

**Pass criteria:** explain why a durable subscription does not replay events published before it was created; durability and message history are two different properties.

### Exercise E — FQQN and manual multicast queue

1. Provision queue `billing.orders.created` under `orders.events` per Section 7.4.
2. Publish 4 `OrderCreated` and 4 `OrderCancelled` events.
3. Use `session.createQueue("orders.events::billing.orders.created")` and `createConsumer`.
4. Verify the queue holds only the 4 filter-matching events.
5. Compare against a separately created JMS durable subscriber to observe two independent queues.

**Pass criteria:** distinguish a broker-managed queue from a subscription created by the JMS provider.

### Exercise F — Permissions, rollback, and DLQ

1. Create a topic consumer using an account with only `consume` permission and without `createDurableQueue`.
2. Attempt first-time registration of a durable subscription on the topic; observe queue-creation denial if policy blocks it.
3. Grant the needed permission, re-register, and confirm the queue appears.
4. Intentionally roll back the same message in Billing until reaching the redelivery threshold.
5. Inspect Billing's queue/DLQ and verify Analytics still processes the corresponding message normally.

**Pass criteria:** the test distinguishes **queue registration permission**, **consume permission**, **routing**, and **retries**; rolling back one subscription does not roll back the other.

### Evidence log table

| Case | Address | Routing | Actual queue | Durable | Consumers | Messages routed/acked | PASS/FAIL |
|---|---|---|---|---|---|---|---|
| Command queue | `orders.process` | ANYCAST | `orders.process` | Yes | 2 | Per 20 commands | |
| Billing topic | `orders.events` | MULTICAST | Queue named per Billing identity | Yes | 0→1 | Per 10 events | |
| Analytics topic | `orders.events` | MULTICAST | Queue named per Analytics identity | Yes | 0→1 | Per 10 events | |
| Shared Billing | `orders.events` | MULTICAST | One shared subscription queue | Yes | 2 | Per 50 events | |
| Manual filtered queue | `orders.events` | MULTICAST | `billing.orders.created` | Yes | 1 | 4/8 events | |

**Remember to distinguish:** **routed**, **received**, **acked/committed**, and **business effect** counts are not necessarily equal at every moment.

## 14. Common errors and how to diagnose them

| Symptom | Conceptual or config mistake | Direct check |
|---|---|---|
| Topic send succeeds yet new subscriber does not see old events | Topic/durable subscription created after publish | Check creation timestamp of the subscription queue |
| Two Billing instances each receive the same event | Two independent durable identities | Compare `clientID`, name, queue count, shared flag |
| Billing and Analytics steal messages from each other | Reading **one queue** instead of two subscription queues | Inspect address bindings and actual queue names |
| Queue consumer receives wrong messages or none | JMS Queue name differs from queue name, or wrong FQQN | Check `address::queue`, routing type, and matching |
| Topic publishes events yet command queue grows | Producer sent via JMS Queue of same name / wrong mapping | Log JMS Destination class and message routing type |
| Cannot create durable subscription | `auto-create-queues=false`, missing `createDurableQueue` permission | Read exception and inspect settings/security |
| Old consumer reconnects as a new subscription | Changed `clientID`/subscription name | Compare queue bindings and orphaned durable queues |
| Billing retries while Analytics already finished | Each subscription queue has independent acks | Inspect delivering/redelivery/DLQ per queue |
| Updated selector does not see old events | Event didn't match prior filter so was never enqueued | Check filter/selector at publish time |
| FQQN creates unexpected extra queue | Wrong queue name / auto-create config | Diff inventory before/after connect, disable auto-create appropriately |
| Duplicate-purpose queues after migration | Both manual queue and JMS durable subscription created | Standardize on one subscription management approach, reconcile backlogs |

## 15. Pre-deployment checklist

- [ ] Every destination contract explicitly states **JMS Queue or JMS Topic**.
- [ ] For JMS Queues, **ANYCAST address** and shared worker **bound queue** are defined.
- [ ] For JMS Topics, **MULTICAST address** and subscriber groups with separate queues are defined.
- [ ] For durable subscriptions, `clientID`/subscription name (and shared flag) remain stable across deployments.
- [ ] Multiple instances of the same group are designed to use **shared subscriptions or one common queue**, not auto-generating identities per pod.
- [ ] Explicitly chose either **JMS-managed durable subscriptions** or **broker-managed multicast queues + FQQN** for static queue management.
- [ ] Auto-create address/queue, auto-delete, and ACLs match subscription lifecycles.
- [ ] Topic selectors/queue filters tested with real message properties.
- [ ] Broker management confirms expected queue count, routing type, durable flag, and backlogs.
- [ ] Acknowledgment, redelivery, DLQ, TTL/expiry, and consumer idempotency policies exist per stream.
- [ ] Tested offline consumers, broker restarts, selector changes, failover, and scaling.
- [ ] Did not equate "publish succeeded" with "all services finished processing".

## 16. Official references

1. [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): addresses, queues, and routing types.
2. [Apache ActiveMQ Artemis — Fully Qualified Queue Names](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html#fully-qualified-queue-names): specifying `address::queue`.
3. [Apache ActiveMQ Artemis — Using JMS](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html): JMS destinations, connections, topic subscriptions.
4. [Apache ActiveMQ Artemis — Configuring Routing](https://artemis.apache.org/components/artemis/documentation/latest/configuring-addresses.html): declaring `<addresses>`, ANYCAST/MULTICAST, and auto-create.
5. [Apache ActiveMQ Artemis — Security](https://artemis.apache.org/components/artemis/documentation/latest/security.html): `send`, `consume`, `createDurableQueue` permissions.
6. [Apache ActiveMQ Artemis — Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): redelivery, dead-letter address, and error handling.

> **Key takeaway:** In Artemis, **JMS Queue → ANYCAST address + consumer queue**, while **JMS Topic → MULTICAST address → subscription queues**. To know where messages actually go, always inspect **routing type, queue bindings, subscription identity, and filters** before investigating acknowledgment, DLQ, or persistence. Exact syntax/API and auto-create defaults must be verified on the exact Artemis/JMS client version deployed.
