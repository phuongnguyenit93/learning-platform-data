# Broadcasting Events to Multiple Systems with Topic, Virtual Topic, or Multicast

> **Chapter:** Integration Patterns  
> **Scope:** Java/JMS on **ActiveMQ Classic** and **Apache Artemis**; distributing the same event to multiple independent systems using a **JMS Topic**, **Classic Virtual Topic**, or **Artemis multicast address**. Focuses on fan-out boundaries, retaining data when receiving systems are offline, scaling by consumer group, and verification; does not re-cover general ACK, transaction, retry, or DLQ mechanics in depth. Examples use Java 17, `jakarta.jms`, Classic 6.x, and Artemis 2.57.x.

## 1. Fan-out invariant: one copy per system, not one copy per replica

Order `order-981` is confirmed. Three systems need to know about the `OrderConfirmed` event:

- **Billing** issues an invoice.
- **Inventory** updates stock.
- **Analytics** updates reports.

The requirement is not to split three messages across three systems in a round-robin fashion. **Each system must have the opportunity to process one copy of the same event**, while two Billing instances running in parallel **must not execute the same business operation twice by default**.

```text
                                  Order service
                            publish OrderConfirmed
                                       |
                                       v
                           Topic / multicast address
                         /             |             \
                        v              v              v
                 Billing copy    Inventory copy   Analytics copy
                        |              |              |
                   Billing queue  Inventory queue Analytics queue
                     /      \
                    v        v
                Billing-1  Billing-2
                 (competing consumers on the same queue)
```

There are **two independent levels**:

1. **Between systems:** there must be *fan-out* to three separate subscriptions/queues. Billing being slow does not mean Analytics loses its copy.
2. **Within one system:** replicas consume the same subscription/queue to share work; a message is delivered by the broker to only one worker at a time in normal operation. Redelivery after failure can still cause duplicate processing.

| Topology | One event sent | Billing-1 and Billing-2 | Consequence |
|---|---|---|---|
| One shared queue for all three systems | One message in queue | Compete against Inventory/Analytics | **Wrong:** usually only one system receives it |
| Three independent Topic subscribers | One copy per existing subscriber | Creating two separate subscriptions yields **two Billing copies** | Correct fan-out, but subscription identity must be designed carefully |
| One queue per group | One copy per group queue | Two Billing instances compete on the same queue | Correct fan-out **and** per-group scale-out |

**Delivery is not an exactly-once side effect:** the broker can redeliver after a consumer crash or timeout. Billing, Inventory, and Analytics all need a stable `eventId`/`orderId` key and idempotency for DB writes/API calls.

## 2. First option: JMS Topic and subscriptions

A JMS Topic expresses publish/subscribe through the standard API. A producer sends to a `Topic`; each eligible subscription receives its corresponding copy. What determines whether events are retained while a system is paused is the **subscription type registered prior to publish time**.

| Subscription type | When consumer is offline | Active consumers on the same subscription | Suitable for |
|---|---|---|---|
| **Non-durable, non-shared** | Does not retain new copies while no subscriber is active | Usually one consumer per subscription | Dashboards/telemetry needing events only while online |
| **Durable, non-shared** | Retains copies for the created subscription until consumed/expired | Only one active consumer for the same subscription identity | One independent worker per system, with backlog |
| **Shared durable** (JMS 2.0/3.1) | Retains backlog | Multiple consumers can share messages of **one** subscription | Scaling multiple replicas on one stream of one system |
| **Shared non-durable** | Does not retain backlog once the subscription has no active consumers | Multiple active consumers competing within the same subscription | Worker pools handling live-only traffic |

**Important:** durable does not mean saving events published *before the subscription existed*. If Billing only creates a durable subscription after `OrderConfirmed` was already published, the broker cannot retroactively recover that history. To avoid losing events from the first minute of deployment, **create subscriptions before enabling the producer**, or use pre-provisioned queues.

### 2.1. Example of a standard JMS durable subscriber

The Billing application uses a `ConnectionFactory` compatible with the running broker:

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.Session;
import jakarta.jms.Topic;

public final class DurableTopicSubscriber {
    public static void readOnce(ConnectionFactory factory,
                                String user, String password) throws Exception {
        try (Connection connection = factory.createConnection(user, password)) {
            // Must choose a stable clientID before using the connection.
            connection.setClientID("billing-lab");
            try (Session session =
                     connection.createSession(Session.SESSION_TRANSACTED)) {
                Topic topic = session.createTopic("events.orders.v1");
                try (MessageConsumer consumer =
                         session.createDurableSubscriber(topic, "orders-v1")) {
                    connection.start();
                    Message message = consumer.receive(5_000L);
                    if (message != null) {
                        String eventId = message.getStringProperty("eventId");
                        // Lab processing only; production requires idempotency.
                        System.out.println("billing eventId=" + eventId);
                        session.commit();
                    }
                }
            }
        }
    }
}
```

To create the subscription **before publishing**, you can open the subscriber above, let `receive(5000)` time out, and close the consumer. Do not call `unsubscribe("orders-v1")`: that deletes the durable subscription and its backlog. Re-running with the **same `clientID` and subscription name** reconnects to the existing subscription; do not generate a random ID on each startup.

For Inventory/Analytics, use a `clientID`/subscription name pair different from Billing's. An **unshared durable subscription** does not allow multiple active consumers with the same identity; if you need multiple replicas, verify **shared durable subscription** support on your specific JMS provider/broker version or use the queue-per-group approach in sections 3/4.

### 2.2. A Topic with two online subscribers is not two consumers on the same queue

Two regular `createConsumer(topic)` calls create **two separate non-durable subscriptions**, so each subscriber receives a copy. Two `createConsumer(queue)` calls on the same queue are **competing consumers**, sharing messages. When running multiple replicas of the same service, do not accidentally create multiple independent Topic subscriptions and cause double billing.

## 3. Classic Virtual Topic: topic to publish, separate queue per system to process

ActiveMQ Classic's **Virtual Topic** is a *virtual destination* mechanism: the producer publishes to a JMS Topic name by convention; Classic fans out to the queues corresponding to each logical group. There is no need for three producers or three `send` calls.

With Classic's default convention:

```text
Producer:  Topic VirtualTopic.Orders
                 |
                 +--> Queue Consumer.Billing.VirtualTopic.Orders
                 +--> Queue Consumer.Inventory.VirtualTopic.Orders
                 +--> Queue Consumer.Analytics.VirtualTopic.Orders

Billing-1, Billing-2 --> same Queue Consumer.Billing.VirtualTopic.Orders
```

**Default convention** per Apache Classic: virtual topic names in the `VirtualTopic.>` namespace, consumer queue names matching the pattern `Consumer.*.VirtualTopic.>`. `*` is a **single-level** wildcard, and `>` is a **rest-of-name** wildcard in Classic destination syntax. Names like `Billing` are only **group names**, not usernames or JMS client IDs.

### 3.1. Provision queues *before* publishing events

To retain events even when Billing/Inventory are offline, the group queues must **exist before messages are published**. Do not rely on a consumer starting up for the first time after an event and expecting the broker to retroactively copy old events.

On Classic, you can pre-create destinations via admin tools/JMX or configure them in `conf/activemq.xml`. The fragment below goes **inside the existing `<broker>` element**, not as a complete configuration file:

```xml
<destinations>
    <queue physicalName="Consumer.Billing.VirtualTopic.Orders"/>
    <queue physicalName="Consumer.Inventory.VirtualTopic.Orders"/>
    <queue physicalName="Consumer.Analytics.VirtualTopic.Orders"/>
</destinations>
```

A default Classic broker already provides the Virtual Topic convention above; **you do not need to declare a new `destinationInterceptor`** just to use the default naming. If your broker config already customized Virtual Topic rules, inspect the actual rules before using this fragment. Queues must survive restarts and have appropriate persistence if the business requires a durable backlog.

A safe verification step: **list destinations via JMX/console** and confirm all three queues are present before sending the first event. In production, separate topology/ACL changes from producer code changes and maintain a procedure for onboarding a new receiving system.

### 3.2. Java/JMS: publisher creates Topic, consumer reads from Queue

**Publisher:**

```java
Topic destination = context.createTopic("VirtualTopic.Orders");
context.createProducer()
    .setDeliveryMode(DeliveryMode.PERSISTENT)
    .setProperty("eventId", eventId)
    .send(destination, payload);
```

**Billing consumer:**

```java
Queue billingQueue =
    context.createQueue("Consumer.Billing.VirtualTopic.Orders");
Message message = context.createConsumer(billingQueue).receive(5_000L);
```

These are snippets **placed inside a method** that already has `JMSContext context`, `eventId`, `payload`, and imports for `jakarta.jms.Topic`, `Queue`, and `Message`. To avoid code duplication, the complete program in section 6 is reused for both Classic Virtual Topic and Artemis multicast.

**Do not consume a Virtual Topic by using the same Topic name and calling `createConsumer(topic)`** if the goal is queue-per-group: that creates a **different subscription** with different durability/identity semantics from the `Consumer.Billing...` queue.

### 3.3. Why Virtual Topic is convenient for multiple instances

Each logical group has a physical queue, so:

- Two Billing replicas can compete on the **same** `Consumer.Billing.VirtualTopic.Orders` queue to scale throughput.
- An offline Billing service still accumulates backlog in its provisioned queue while Analytics continues processing its own queue.
- Backlog, consumer count, enqueue/dequeue, and in-flight counts can be inspected via JMX **per system**.
- DLQ/redelivery and consume permissions can be designed **per group queue**.

Limitations: Virtual Topics do not automatically handle idempotency, ordering across multiple workers, or network-of-brokers side effects. When using selectors on a consumer queue, **non-matching** messages can remain stuck in the backlog; `selectorAware` is an advanced option whose behavior with offline consumers must be verified before enabling. <https://activemq.apache.org/components/classic/documentation/virtual-destinations>

## 4. Artemis multicast: one address, multiple independent queues

Artemis uses three core concepts: an **address** is where messages are sent, a **queue** holds messages for consumers to receive, and a **routing type** determines which queues receive a message.

| Routing type | How it routes | Application to the example |
|---|---|---|
| `ANYCAST` | Routes a message to **one** eligible queue on the address | Competing consumers sharing work on one queue |
| `MULTICAST` | Routes a message to **all multicast queues** bound to the address | One copy each for Billing, Inventory, and Analytics |

A multicast address has **three subscription queues**. The producer sends one message to the address, and the broker routes a **logical reference** to each queue; each queue has its own backlog/ACK state. Do not equate "three copies for independent processing" with "the payload is physically tripled in the journal": the storage implementation can share data and references.

### 4.1. `broker.xml`: three explicit durable queues

This fragment goes **inside the existing `<addresses>` under `<core>`** in Artemis:

```xml
<address name="events.orders.v1">
    <multicast>
        <queue name="billing.orders.events">
            <durable>true</durable>
        </queue>
        <queue name="inventory.orders.events">
            <durable>true</durable>
        </queue>
        <queue name="analytics.orders.events">
            <durable>true</durable>
        </queue>
    </multicast>
</address>
```

Thus, from broker startup, **all three queues already exist**. Use a JMS Topic producer:

```java
Topic destination = context.createTopic("events.orders.v1");
context.createProducer()
    .setDeliveryMode(DeliveryMode.PERSISTENT)
    .setProperty("eventId", eventId)
    .send(destination, payload);
```

This publishes using **MULTICAST**, not JMS Queue ANYCAST. When creating a Core JMS consumer, you can specify the **Fully Qualified Queue Name (FQQN)** using `address::queue` syntax:

```java
Queue billingQueue =
    context.createQueue("events.orders.v1::billing.orders.events");
Message message = context.createConsumer(billingQueue).receive(5_000L);
```

The Inventory consumer uses `events.orders.v1::inventory.orders.events`; Analytics uses `events.orders.v1::analytics.orders.events`. Two Billing replicas both use the **exact same FQQN** and share Billing's messages without creating a new queue per instance.

**An FQQN is not another topic.** It is a way to point to a specific queue bound to an address. If you mistype the queue or address name, the broker may reject it or auto-create unintended resources depending on policy; disable unnecessary auto-create and provision explicitly in production.

### 4.2. On Artemis, you can also use JMS durable Topic subscribers

Artemis maps a **JMS Topic** to a **multicast address**; each JMS Topic subscription is represented by an internal **multicast queue**. Non-durable subscriptions typically create connection-scoped queues; durable subscriptions typically have names derived from `clientID` and subscription name. Because of this, standard JMS Topics with durable subscriptions are also a form of multicast in Artemis. <https://artemis.apache.org/components/artemis/documentation/latest/jms-core-mapping.html>

Choose **one of the two models** for each system:

- **JMS-managed subscription model:** use `createDurableConsumer` or `createSharedDurableConsumer` on the Topic, letting Artemis manage the subscription queue.
- **Pre-provisioned queue model:** declare `billing.orders.events` inside `<multicast>` and consume via FQQN.

**Do not both declare an explicit Billing queue and create a separate durable Topic subscription for Billing** thinking both share the same backlog. Those are **two multicast queues**, each receiving a copy, which can lead to duplicate processing if both are consumed.

### 4.3. Queue filters to fan out only matching events

Suppose Billing only needs `OrderConfirmed` while Analytics receives all events. In Artemis, attach a **queue filter** (using the JMS property `eventType`) directly on the Billing queue:

```xml
<queue name="billing.orders.events">
    <durable>true</durable>
    <filter string="eventType = 'OrderConfirmed'"/>
</queue>
```

This **replaces the Billing queue definition** in the multicast address; do **not** add a second Billing queue. When the producer sends, it must set `eventType` as a JMS **String property**; the filter inspects metadata before routing the message into the queue, so Billing does not accumulate irrelevant events.

**Distinction:** a broker queue filter affects **whether a message is added to the queue**. A consumer selector only filters messages **already in the queue** when the consumer reads. With a selector only on the consumer, non-matching messages can still build up a backlog; where to filter should reflect the system's replay and permission requirements.

## 5. Choosing a pattern based on deployment requirements

| Requirement | JMS Topic (durable/shared) | Classic Virtual Topic | Artemis multicast + queue |
|---|---|---|---|
| One producer, multiple systems | Yes | Yes | Yes |
| Offline system still has backlog | Yes, **if durable subscription already exists** | Yes, **if consumer queue already exists** | Yes, **if durable multicast queue already exists** |
| Multiple replicas sharing work in one system | `shared durable subscription`, check provider support | Natural via shared consumer queue | Natural via shared multicast queue/FQQN |
| Managing group queues via console/JMX | Broker-dependent subscription representation | Physical queue named `Consumer.X.VirtualTopic.Y` | Dedicated physical queue on the same address |
| Portability across JMS providers | Highest at API and subscription contract level | Coupled to **ActiveMQ Classic** and Virtual Topic convention | Coupled to **Artemis address model** / FQQN |
| Adding a new system for future events | Create subscription | Provision group queue | Provision multicast queue |
| Automatically receiving events published **before** system was added | **No** | **No** | **No** |
| Isolating backlog and error handling per group | Per subscription | Per consumer queue | Per multicast queue |

**Quick selection rule:** if you only need a portable JMS contract and have few systems, durable/shared Topics are sufficient. When you need separate dashboards/backlogs per service and multi-replica scaling, queue-per-group is usually easier to operate; use Virtual Topic on Classic and multicast queues on Artemis.

## 6. Shared Java/JMS code to demonstrate fan-out

The code below uses `jakarta.jms`, so the business logic can be reused on both brokers **with the appropriate provider dependency**. Do not take an Artemis Core `tcp://...` URI and pass it to a Classic OpenWire factory or vice versa when the broker does not enable that protocol.

### 6.1. Maven: choose exactly one client provider

**Classic 6.4.x / OpenWire:**

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>6.4.0</version>
</dependency>
```

**Artemis 2.57.x / Core** (separate app/test):

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.57.0</version>
</dependency>
```

JDK 17 and `jakarta.jms` are used throughout the examples. With Classic 5.x, you must check the compatible client version and `javax.jms`/`jakarta.jms` namespace—do not mix APIs across namespaces.

### 6.2. `FanoutProbe.java`: one publish and three transacted receives

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.Topic;

import java.util.UUID;

public final class FanoutProbe {
    private FanoutProbe() {}

    static void publish(ConnectionFactory factory, String user, String password,
                        String topicName, String eventId, String payload) {
        try (JMSContext ctx = factory.createContext(user, password)) {
            Topic topic = ctx.createTopic(topicName);
            ctx.createProducer()
                .setDeliveryMode(DeliveryMode.PERSISTENT)
                .setProperty("eventId", eventId)
                .setProperty("eventType", "OrderConfirmed")
                .send(topic, payload);
            System.out.println("PUBLISHED eventId=" + eventId);
        }
    }

    static void receiveOne(ConnectionFactory factory,
                           String user, String password,
                           String group, String queueName, String eventId) {
        try (JMSContext tx = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue groupQueue = tx.createQueue(queueName);
            // eventId is an app-generated UUID, not taken from arbitrary input.
            String selector = "eventId = '" + eventId + "'";
            Message msg = tx.createConsumer(groupQueue, selector)
                .receive(5_000L);
            if (msg == null) {
                throw new IllegalStateException(
                    "Missing event for group=" + group + ", queue=" + queueName);
            }
            String actualId = msg.getStringProperty("eventId");
            String body = msg.getBody(String.class);
            if (!eventId.equals(actualId) || !"ORDER-981".equals(body)) {
                throw new IllegalStateException(
                    "Unexpected body/ID for group=" + group);
            }
            // In the lab, only verify then commit. Production must be idempotent
            // and finish side effects before ACK/commit.
            tx.commit();
            System.out.println("PASS group=" + group + ", eventId=" + actualId);
        }
    }

    static void runClassic(ConnectionFactory cf, String u, String p) {
        String id = "order-" + UUID.randomUUID();
        // Three Consumer.<group>.VirtualTopic.Orders queues must be created FIRST.
        publish(cf, u, p, "VirtualTopic.Orders", id, "ORDER-981");
        receiveOne(cf, u, p, "Billing",
            "Consumer.Billing.VirtualTopic.Orders", id);
        receiveOne(cf, u, p, "Inventory",
            "Consumer.Inventory.VirtualTopic.Orders", id);
        receiveOne(cf, u, p, "Analytics",
            "Consumer.Analytics.VirtualTopic.Orders", id);
    }

    static void runArtemis(ConnectionFactory cf, String u, String p) {
        String id = "order-" + UUID.randomUUID();
        // Three multicast queues must be provisioned FIRST.
        publish(cf, u, p, "events.orders.v1", id, "ORDER-981");
        receiveOne(cf, u, p, "Billing",
            "events.orders.v1::billing.orders.events", id);
        receiveOne(cf, u, p, "Inventory",
            "events.orders.v1::inventory.orders.events", id);
        receiveOne(cf, u, p, "Analytics",
            "events.orders.v1::analytics.orders.events", id);
    }
}
```

**Classic wiring** (placed in `main` or a startup method that already has `user`/`password`):

```java
import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
FanoutProbe.runClassic(factory, user, password);
```

**Artemis wiring** (separate app, separate provider):

```java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
try {
    FanoutProbe.runArtemis(factory, user, password);
} finally {
    factory.close();
}
```

**Limitation:** `FanoutProbe` proves **each group queue has one copy** when the topology is properly provisioned. It is **not** a complete business consumer—it lacks DB transactions, DLQ, retries, or duplicate side-effect testing. On lab queues with old messages, the selector reads only the test `eventId` without removing other backlog; never purge business queues to make a test green.

## 7. Operational exercises: offline consumers, scaling replicas, and event filtering

### 7.1. Verifying basic fan-out

1. On **Classic**, start the broker with the three consumer queues; on **Artemis**, start the broker with the multicast address and three queues.
2. Verify **all three queues exist** via JMX/management **before** publishing.
3. Publish one `OrderConfirmed` event with a fixed `eventId` in the test.
4. Check that all three queues contain the event; consume each queue sequentially with `FanoutProbe`.
5. Verify three `PASS` lines, each group receiving the same `eventId`. Do not generate three different event IDs and claim fan-out succeeded.

### 7.2. One offline system

1. Pre-provision all subscription queues, and do **not** start the Billing consumer.
2. Start Inventory/Analytics consumers; publish a new event.
3. Inventory and Analytics receive the event; Billing's message **remains pending** in the Billing queue (until expired/processed per policy).
4. Start the Billing consumer; verify it receives that exact `eventId`.

If you use a **non-durable Topic subscriber** instead of persistent queues, step 3 differs: the broker does not retain messages for offline subscribers. This test distinguishes **online-only fan-out** from **durable fan-out**.

### 7.3. Two replicas in Billing

Two consumers both consume `Consumer.Billing.VirtualTopic.Orders` on Classic or `events.orders.v1::billing.orders.events` on Artemis; send 50 new events with distinct IDs:

| What to measure | Expectation |
|---|---|
| Total events Billing processes | 50 logical events, assuming no failures/expiry |
| Billing-1 and Billing-2 | Share the 50 events; **25/25 is not guaranteed** |
| Inventory | Independently receives 50 events |
| Analytics | Independently receives 50 events |
| Duplicate processing | May occur if a consumer fails before ACK or on re-send; requires idempotency |

Do not compare raw callback counts as proof of exactly-once: after rollback/redelivery, callbacks can fire multiple times for the same `eventId`. Use a processed table with a per-group unique key, such as the composite key `(groupName, eventId)`.

### 7.4. Filtering event types

Set JMS String property `eventType="OrderConfirmed"` or `"OrderCancelled"`. With the Artemis queue filter in section 4.3, Billing does not store `OrderCancelled`; Inventory/Analytics still receive it if unfiltered. On Classic, if conditional fan-out before queueing is required, look up `selectorAware`/virtual destination filters **for your exact version**; do not assume adding a JMS selector to a consumer causes the broker to exclude unmatched messages from the physical queue.

## 8. Key differences when migrating Classic Virtual Topics to Artemis

Artemis has an OpenWire acceptor for Classic clients to connect, but **you cannot assume** that simply switching brokers makes every queue named `Consumer.A.VirtualTopic.Orders` behave identically to Classic.

Artemis supports **Virtual Topic Consumer Destination Translation** on the OpenWire acceptor. Example in `broker.xml`:

```xml
<!-- Fragment replacing/configuring the appropriate OPENWIRE acceptor.
     URL encodes '>' and ';' inside the mapping value. -->
<acceptor name="openwire-vt">tcp://0.0.0.0:61617?protocols=OPENWIRE;virtualTopicConsumerWildcards=Consumer.*.%3E%3B2</acceptor>
```

For `Consumer.Billing.VirtualTopic.Orders`, Artemis translates it into an FQQN-style queue address:

```text
VirtualTopic.Orders::Consumer.Billing.VirtualTopic.Orders
```

The `VirtualTopic.Orders` address needs `MULTICAST` routing and matching/created subscription queues. `virtualTopicConsumerWildcards` is a configuration **for OpenWire connections**, not an automatic rule applied when apps use Artemis Core JMS. If using Core JMS directly, the clearest approach is to publish to a Topic on a multicast address and consume via FQQN as in section 4.

**Migration checklist:**

- Inventory topic/consumer queue names, which systems are online/offline, selectors, durable backlogs, message groups, and DLQs.
- Choose one approach: use **OpenWire translation** for legacy naming compatibility, or migrate apps to **Artemis Core + multicast queues/FQQN**.
- Create/restore subscription queues **before** enabling producers; verify correct routing types.
- Test with offline consumers, broker restarts, multiple replicas, selectors, and events with `JMSExpiration`. Migrating backlog data requires **a separate migration plan**—swapping the broker does not carry over Classic's journal/queues.
- Separate broker networking: Artemis acceptors listen on appropriate protocols; `ActiveMQConnectionFactory` classes share similar names, but Core and OpenWire wire formats differ.

**Classic network of brokers note:** official documentation warns to **bridge consumer queues or bridge the virtual topic, not both simultaneously**, because messages can be re-fanned-out and duplicated. When linking brokers, designate **one place responsible for fan-out** and test the event path at each hop. <https://activemq.apache.org/components/classic/documentation/virtual-destinations>

## 9. Reliability and operating fan-out per system

| Scenario | What happens | Mitigation |
|---|---|---|
| Billing downtime while other systems run | Billing backlog grows in its own queue | Monitor queue depth, age, and consumption rate; do not let TTL drop mandatory events |
| Billing sends payment command then crashes before ACK | Broker can redeliver the event | Idempotency on `(Billing, eventId)` and payment API idempotency key |
| One event has multiple subscribers | Each subscription/queue has its own ACK position | Never treat one consumer ACK as the event being processed by all systems |
| Inventory queue overloaded | Inventory queue backlogs; address/broker may face shared storage pressure | Capacity/paging/backpressure policies; fan-out does **not** isolate resources infinitely |
| New consumer registers after event was published | Does not automatically receive historical events | Backfill from an event store/outbox/replay pipeline via a defined process, not from the Topic |
| Consumer selector filters too narrowly | Unmatched messages can accumulate in the queue | Use queue filters/selector-aware with proper semantics; measure unmatched backlog |
| Adding a replica doubles Billing events | Replica may have registered a **new** subscription instead of sharing the queue | Compare subscription IDs, FQQN, clientID, and queue names |
| Fan-out across multiple brokers | Risk of duplicate fan-out if both topic and queues are bridged | Design a single forwarding path; test for duplicates/cycles |

### Minimum metrics

For each group `Billing`/`Inventory`/`Analytics`, track:

- Queue depth/pending, delivering/in-flight, consumer count, and enqueue/dequeue rates over time.
- Age of oldest pending message, expired/failed/redelivered rates, and separate DLQ backlog.
- Latency from event `createdAt` to successful side effect **per group**, not using producer latency as end-to-end latency.
- Processed event IDs, duplicates blocked by idempotency, systems still pending, and retry age.

**Difference between "fan-out" and "all-systems completion workflow":** the broker delivering to three groups does not tell the producer that all three succeeded. If the Order service needs confirmation that both Billing and Inventory are DONE before the next step, use an **orchestrator/saga or tracking table** keyed by `eventId` and per-group status. Topic/Virtual Topic/multicast alone does not provide that business barrier.

## 10. Acceptance checklist

- [ ] Producer publishes **a single event** and does not manually send three times for three groups.
- [ ] Billing, Inventory, and Analytics each have a **separate subscription/queue**, created **before** publishing.
- [ ] Two replicas of **the same system** use **one shared subscription or one shared queue**, not two independent subscriptions.
- [ ] Classic Virtual Topic follows `VirtualTopic.*` and `Consumer.<group>.VirtualTopic.*`; queues exist and backlog is measurable.
- [ ] Artemis uses `MULTICAST` with durable queues, and Core consumers read the exact `address::queue`.
- [ ] Offline test for one group does not cause the other two groups to lose events; once back online, that group receives its backlog.
- [ ] Multi-replica test does not create an extra event copy for the Billing group.
- [ ] Immutable `eventId`, side-effect idempotency, appropriate TTL/retention, and per-group backlog monitoring are in place.
- [ ] If traversing multiple brokers, routing/bridges have been verified to fan out only once, with no loops or double-forwarding.

**Conclusion:** JMS Topics provide standard pub/sub; Classic Virtual Topics map a Topic to **a dedicated queue per group**; Artemis multicast fans out via **multiple queues bound to the same address**. All three can distribute a single event to multiple systems, but reliable deployment requires getting **subscription identity** right, creating backlogs **before publishing**, having replicas **share work within a group**, and controlling duplicates, capacity, and replay.

## Official Documentation

1. [ActiveMQ Classic — Virtual Destinations](https://activemq.apache.org/components/classic/documentation/virtual-destinations): `VirtualTopic.>`, `Consumer.*.VirtualTopic.>`, selectorAware, and bridge warnings.
2. [Apache Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): ANYCAST/MULTICAST, queue-per-subscription, FQQN, and queue filters.
3. [Apache Artemis — Mapping JMS Concepts to the Core API](https://artemis.apache.org/components/artemis/documentation/latest/jms-core-mapping.html): Topic ↔ multicast address, durable subscription ↔ multicast queue.
4. [Apache Artemis — OpenWire](https://artemis.apache.org/components/artemis/documentation/latest/openwire.html): `virtualTopicConsumerWildcards`, Virtual Topic → FQQN translation.
5. [Apache Artemis — Messaging Concepts](https://artemis.apache.org/components/artemis/documentation/latest/messaging-concepts.html): durable and non-durable pub/sub.
6. [Jakarta Messaging 3.1 — JMSContext](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/jmscontext): `createDurableConsumer`, `createSharedDurableConsumer`, `createQueue`/`createTopic`.
