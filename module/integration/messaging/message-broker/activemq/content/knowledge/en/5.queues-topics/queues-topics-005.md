# Shared Subscriptions and Support Limits Across Brokers, Clients, and Versions

> **Chapter:** Queues and Topics  
> **Scope:** Apache ActiveMQ Classic, ActiveMQ Artemis, and Java/JMS in asynchronous event delivery systems. This lesson focuses on **multiple consumers sharing load on one topic subscription**, subscription types, API constraints, and version compatibility.

## 1. Goal and Problem to Solve

Suppose a system publishes `OrderCreated` events to the JMS topic `orders.events`. Two independent systems need to receive **all** events:

- **Notification**: sends emails or notifications to customers.
- **Analytics**: updates order reports.

As traffic grows, each system wants to run multiple worker replicas to share load. Specifically, the requirements are:

1. For each event, **Notification receives one copy** and **Analytics receives one copy**.
2. Within each group, **only one worker handles a given delivery** of that event; other workers pick up subsequent work.
3. If all workers in one group temporarily stop, events are retained for later processing, within configuration and durability limits.
4. When a worker fails after producing business side effects but before acknowledging, the system accepts the possibility of **redelivery** and prevents duplicate processing.

This is the classic use case for **shared durable subscriptions** in JMS 2.0/Jakarta Messaging, provided the broker, client library, and protocol all support it.

~~~mermaid
flowchart LR
    P[Order Service] --> T[(Topic orders.events)]
    T --> N[(Shared durable subscription: notification)]
    T --> A[(Shared durable subscription: analytics)]
    N --> N1[Email worker 1]
    N --> N2[Email worker 2]
    N --> N3[Email worker 3]
    A --> A1[Analytics worker 1]
    A --> A2[Analytics worker 2]
~~~

**Reading the diagram:** The topic duplicates messages **per subscription**; multiple consumers on **the same subscription** compete to receive messages from the copy allocated to that group. The two groups receive two independent logical streams. There is no requirement that workers within a group receive an exact 50/50 split or observe identical processing order.

### Expectations When Publishing 100 Events

| Component | Business messages to process |
|---|---:|
| Notification, across all three workers | 100 messages |
| Analytics, across both workers | 100 messages |
| Each individual worker | Depends on dispatch schedule/prefetch; do not assume 100 / worker count |
| Total logical copies across both subscriptions | 200 processing runs if no filtering, expiry, or errors occur |
| If rollbacks/redeliveries occur | Total **deliveries** may exceed 200 |

These figures describe normal operation: both subscriptions existed before publishing, selectors match, no messages expire, and every message is eventually acknowledged. Another system needing the same events must use its **own subscription**, rather than joining Notification's subscription.

## 2. Four Subscription Types: Shared and Durable Are Two Distinct Axes

`Shared` means multiple active consumers can pull messages from **the same subscription**. `Durable` means the subscription persists and retains eligible messages when no consumers are connected. Combining these two properties yields four combinations.

| Subscription type | JMS/Jakarta Messaging API | Concurrent consumers | When all consumers stop |
|---|---|---|---|
| **Unshared, non-durable** | `context.createConsumer(topic)` | One consumer on an anonymous subscription; creating a consumer again forms a different subscription | Subscription disappears; messages published afterward do not accumulate for it |
| **Shared, non-durable** | `context.createSharedConsumer(topic, "name")` | Multiple consumers on a named subscription | When the last consumer closes, the subscription is deleted; unreceived messages are lost |
| **Unshared, durable** | `context.createDurableConsumer(topic, "name")` | Only one active consumer on the subscription | Subscription and backlog are preserved; requires `clientID` per spec |
| **Shared, durable** | `context.createSharedDurableConsumer(topic, "name")` | Multiple consumers on a named subscription | Subscription persists until `unsubscribe`, so it can accumulate new messages |

The shared APIs above were introduced in **JMS 2.0** and remain present in Jakarta Messaging. Merely being able to import `JMSContext` does not prove the broker/client supports specific shared methods.

### Scenario Along a Timeline

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as Broker
    participant G as Shared durable group
    Note over G: Create subscription, then close all consumers
    P->>B: Publish E1
    B->>B: Retain E1 for existing group
    P->>B: Publish E2
    B->>B: Retain E2
    G->>B: Workers A, B reconnect
    B-->>G: Distribute E1 and E2 across A/B
    G-->>B: Commit/Acknowledge
~~~

If you replace the group above with **shared non-durable**, once the last consumer closes, events E1 and E2 are **not retained** for that group. If a shared durable group had **never been created** before E1, creating the group after E1 will not read E1 from the past either. JMS topics do not provide unbounded replay like an event log by default.

**Durability and persistence are not synonymous:** a durable subscription survives while consumers are offline; for messages to survive a broker restart/crash, the producer must send with `DeliveryMode.PERSISTENT` and the broker must have proper persistence configured. Message TTL, quotas, address-full policies, and administrative rules can still limit retention time/count.

## 3. Subscription Identity and Subtle Collisions

A shared subscription in JMS is identified by its **subscription name** and **JMS client identifier if set**. Topic and message selector are attributes that must be compatible when multiple consumers intend to join **the same** subscription.

Example:

~~~text
Topic: orders.events

Subscription "notification":
  Consumer N1
  Consumer N2
  Consumer N3

Subscription "analytics":
  Consumer A1
  Consumer A2
~~~

For N1/N2/N3 to share one backlog, all must use the same topic, the same subscription name, the same shared durable or shared non-durable type, and the same selector. Some systems name groups by `namespace/environment/service`, e.g., `prod.notification.v1`, to prevent another group from joining accidentally.

### ClientID: Should You Set It or Not?

- **Unshared durable:** requires clientID; clientID exclusivity per connection prevents multiple replicas from sharing the same active clientID.
- **Shared durable / shared non-durable:** the spec allows clientID to be **unset**. That is the simplest way for replicas to share a subscription name without triggering duplicate-clientID connection errors.
- If **clientID is set**, consumers joining the same subscription must use the same identifier per provider rules. They must also respect connection-level clientID uniqueness constraints; therefore, do not copy a fixed clientID configuration onto multiple pods and assume they can connect simultaneously.
- If two distinct groups accidentally use the same subscription name without a clientID, they risk **competing with each other**, causing each group to miss events. If they use two different clientIDs, they can create **two separate subscriptions** and receive independent copies.

Do not generate subscription names from `workerId` or `podName` when the goal is a shared subscription: doing so creates separate subscriptions and multiplies messages per worker.

### Selectors Must Be Managed as Part of the Contract

Suppose the Notification group only processes `eventType = 'OrderCreated'`. All replicas should call:

~~~java
JMSConsumer consumer = context.createSharedDurableConsumer(
    topic,
    "notification",
    "eventType = 'OrderCreated'"
);
~~~

If a replica uses a different selector or switches topics while the subscription has active consumers, the provider can reject it per spec. For a **shared durable** subscription with no active consumers, re-creating the same name with a different topic/selector may be treated as **deleting the old subscription and creating a new one**, losing the old backlog. Therefore, **do not alter selectors via an ad-hoc rollout**; create a new subscription name, inspect the old backlog, and plan a transition.

Selectors only inspect supported **JMS message properties/headers**; they do not parse JSON bodies with SQL expressions. For example, `eventType` must be set as a property by the producer; putting `eventType` only inside the JSON string is not enough for the selector above to work.

### Shared Does Not Mean Exactly-Once

Normally a message is given to one consumer at a time, but if a consumer dies before ACK or its transaction rolls back, the message may be redelivered to another consumer. For business actions like sending emails, charging cards, or generating shipping labels, use a stable `eventId` with a unique constraint/idempotency key; do not expect the name "shared durable" to eliminate duplicate effects on its own.

## 4. Support Matrix: JMS API, Clients, Brokers, and Protocols

**Verified as of 2026-11-17:** The ActiveMQ Classic JMS 2.0/Jakarta Messaging support page still lists **Shared Topic Consumer** (AMQ-8323) as in progress, targeting version `7.0.0`, with no completed release. At the time of verification, the Classic download page lists release lines `6.4.x` and `5.19.x`, and does not list `7.0.0`. Do not interpret a "target version" as a "shipped feature".

| Broker / client / API | Can standard JMS shared subscriptions be used? | Practical conclusion |
|---|---|---|
| **ActiveMQ Artemis** with compatible Artemis JMS/Jakarta client over a supported protocol | **Yes**, JMS 2.0 shared methods are implemented by Artemis | Direct choice for `createSharedConsumer` and `createSharedDurableConsumer` |
| **ActiveMQ Classic 5.18.x–5.19.x** and matching Classic `javax.jms` client | **Do not assume support**; Classic's JMS 2.0 matrix lists shared topic consumer as incomplete | Use Virtual Topics / queue consumers for load sharing |
| **ActiveMQ Classic 6.x** with `activemq-client` using `jakarta.jms` | **Do not assume support**; Classic 6.x supports partial Jakarta Messaging 3.1, with shared topic consumer still listed incomplete | Smoke-test the exact method; Virtual Topics remain the common option |
| **Clients or apps restricted to JMS 1.1 API** | **Shared methods do not exist in JMS 1.1** | Upgrade client/API if the broker supports it, or use queues/Virtual Topics |
| **Artemis broker + ActiveMQ Classic OpenWire JMS client** | **Do not infer from the Artemis broker that the older client supports JMS shared methods** | Verify both client and protocol mapping; consider the Artemis JMS client or Artemis FQQN |
| **STOMP, MQTT, AMQP clients not going through the JMS API** | No guarantee equivalent to `createSharedDurableConsumer` | Use each protocol's native subscription, shared subscription, or queue mechanism and test against the broker |

**Core issue:** support is the intersection of **API version** × **client implementation** × **broker/provider** × **wire protocol** × **destination/authorization config**. A method present at compile time can still throw `UnsupportedOperationException` at runtime; Classic documentation explicitly notes this exception for unimplemented JMS 2.0 features.

### Avoid Confusing Library Versions with Namespaces

| Typical library/environment | Namespace | Meaning |
|---|---|---|
| ActiveMQ Classic `activemq-client` 5.18.x | `javax.jms.*` | Partial JMS 2.0; unimplemented features must not be assumed supported |
| ActiveMQ Classic `activemq-client-jakarta` in 5.18.1+ transition branch | `jakarta.jms.*` | Provides namespace transition for remote clients; **does not turn** unimplemented shared methods into supported ones |
| ActiveMQ Classic `activemq-client` 6.x | `jakarta.jms.*` | Partial Jakarta Messaging 3.1; no longer uses the `activemq-client-jakarta` bridge module from 5.18.x |
| Artemis `artemis-jms-client` in compatible javax API line | `javax.jms.*` | Choose matching Artemis/JMS release |
| Artemis `artemis-jakarta-client` in compatible Jakarta line | `jakarta.jms.*` | Used for the Java 17 example in this lesson |

The rows above describe **typical product branches per documentation** and do not replace checking your running application's dependency tree. Maven can pull both `javax.jms` and `jakarta.jms` transitively. Inspect the dependency tree and package imports; never force-cast between the two APIs.

### Pre-Deployment Verification Procedure

1. Record **broker product + running version**, **JMS provider JAR + version**, **API package (javax/jakarta)**, and **protocol/URL**.
2. Confirm `createSharedDurableConsumer` compiles against the actual client.
3. Run **two consumer processes** with the same subscription name, same selector, and no fixed clientID; both must register successfully.
4. Publish N messages; verify each `eventId` is processed once by that group under fault-free conditions, and a second independent group also receives all N messages.
5. Stop all consumers, publish another N messages, then restart; verify backlog retention for the **durable** subscription.
6. Intentionally roll back a message; observe redelivery, ACK, DLQ, delivery count, and idempotency behavior.
7. Repeat verification after every broker or client upgrade. For Classic, check release notes / AMQ-8323 specifically rather than relying on version numbers.

If step 2 passes but step 3 throws `UnsupportedOperationException`, the stack is not eligible for the JMS shared API. A broker having multi-consumer queues does not automatically make the client's JMS shared methods work.

## 5. Configuring Artemis for Proper Shared Durable Creation

The lab assumes a local Artemis broker at `tcp://127.0.0.1:61616`, accepting the CORE protocol, with a user/password permitted to send, consume, and create durable queues. Do not replace the entire `broker.xml`; place **configuration snippets into the proper existing sections**.

### 5.1. Multicast Address for the JMS Topic

Inside `<addresses>` of `ARTEMIS_INSTANCE/etc/broker.xml`:

~~~xml
<address name="orders.events">
    <multicast/>
</address>
~~~

When consumers use the JMS shared subscription API, Artemis maps **each subscription to a multicast queue** on the topic's address. Consumers of the same shared subscription attach to **the same queue**; a different subscription gets its own queue.

Do not use `<anycast>` for this topic just because multiple workers exist inside a subscription: multicast governs duplicating messages **across subscriptions**, while the queue and its consumers govern load sharing **within a subscription**.

~~~mermaid
flowchart TB
    T[(Artemis address: orders.events, multicast)]
    T --> Q1[(Queue: subscription notification)]
    T --> Q2[(Queue: subscription analytics)]
    Q1 --> W1[notification-1]
    Q1 --> W2[notification-2]
    Q2 --> W3[analytics-1]
    Q2 --> W4[analytics-2]
~~~

### 5.2. Application Permissions

If restricting access by role `order-workers`, the existing `<security-settings>` section may need corresponding permissions:

~~~xml
<security-setting match="orders.events">
    <permission type="send" roles="order-workers"/>
    <permission type="consume" roles="order-workers"/>
    <permission type="createDurableQueue" roles="order-workers"/>
    <permission type="deleteDurableQueue" roles="order-workers"/>
</security-setting>
~~~

This illustrates **minimal permissions for lab tasks**, excluding other roles/permissions a broker template might need. The role must be defined in the instance's authentication system. In production, separate publisher, worker, and operator permissions; in particular, do not grant `deleteDurableQueue` to ordinary workers unless they need to manage subscription lifecycle.

When encountering permission errors while creating a subscription, check `createDurableQueue` before attempting to delete data or rename queues manually.

### 5.3. Should You Manually Declare Shared Subscription Queues?

For applications using the JMS shared API, **you should generally let the provider create subscription queues** and manage lifecycle via `createSharedDurableConsumer`/`unsubscribe`. Internal queue names may depend on clientID, subscription name, and version-specific mapping rules; do not guess physical names and hardcode them into files.

If you need **control over physical queues** or legacy client integration, Artemis offers an alternative via **FQQN** (Section 8), where queues are explicitly defined. FQQN and the shared JMS API can achieve similar distribution effects, but **they differ in naming, registration, and lifecycle**.

## 6. Hands-On Java/JMS: Two Groups, Multiple Workers Each

To observe real behavior, implement a Java program with four modes:

- `init`: creates **two shared durable subscriptions** then closes the consumers, leaving the subscriptions alive.
- `publish`: sends 20 events in one JMS transaction.
- `work <group> <workerName>`: a worker belonging to `notification` or `analytics`; multiple processes can run in the same group.
- `cleanup`: deletes subscriptions only after **all consumers have stopped**, after deciding to discard remaining backlog, and with appropriate admin permissions.

### 6.1. Dependencies and Prerequisites

The example uses Java 17, `jakarta.jms.*`, and a compatible Artemis JMS client. In `pom.xml`, set an **actual Artemis client version** for Maven property `artemis.version`, e.g., matching the version verified in your lab:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <artemis.version>2.57.0</artemis.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>${artemis.version}</version>
    </dependency>
</dependencies>
~~~

The version number above aligns the lab environment with Artemis 2.57.0 documentation; if using a different version, verify required Java level, Jakarta dependencies, and broker compatibility before running. Do not arbitrarily substitute Classic's `activemq-client` dependency.

Set environment variables `ARTEMIS_USER` and `ARTEMIS_PASSWORD` for an account granted the necessary permissions. For the same shared subscription name, **do not assign per-worker clientIDs**.

### 6.2. Complete Source Code

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.Topic;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Set;
import java.util.UUID;

public final class SharedSubscriptionLab {
    private static final String URL = "tcp://127.0.0.1:61616";
    private static final String TOPIC = "orders.events";
    private static final String SELECTOR = "eventType = 'OrderCreated'";
    private static final Set<String> GROUPS =
        Set.of("notification", "analytics");

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            usage();
            return;
        }

        String user = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(URL);

        switch (args[0]) {
            case "init":
                requireArgs(args, 1);
                for (String group : GROUPS) {
                    register(factory, user, password, group);
                }
                break;
            case "publish":
                requireArgs(args, 1);
                publish(factory, user, password, 20);
                break;
            case "work":
                requireArgs(args, 3);
                checkGroup(args[1]);
                work(factory, user, password, args[1], args[2]);
                break;
            case "cleanup":
                requireArgs(args, 1);
                cleanup(factory, user, password);
                break;
            default:
                usage();
        }
    }

    // Pre-register to capture events published while no workers are running.
    private static void register(
            ActiveMQConnectionFactory factory,
            String user, String password, String group) {
        try (JMSContext ctx = factory.createContext(
                user, password, JMSContext.AUTO_ACKNOWLEDGE)) {

            Topic topic = ctx.createTopic(TOPIC);
            JMSConsumer consumer = ctx.createSharedDurableConsumer(
                topic, group, SELECTOR);
            consumer.close(); // Durable subscription remains alive.
            System.out.println("Created shared durable group: " + group);
        }
    }

    private static void publish(
            ActiveMQConnectionFactory factory,
            String user, String password, int count) throws JMSException {
        try (JMSContext ctx = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Topic topic = ctx.createTopic(TOPIC);
            try {
                for (int i = 1; i <= count; i++) {
                    TextMessage msg = ctx.createTextMessage(
                        "{\"orderId\":\"ORD-" + i + "\"}");

                    msg.setStringProperty(
                        "eventId", UUID.randomUUID().toString());
                    msg.setStringProperty("eventType", "OrderCreated");
                    msg.setIntProperty("seq", i);

                    ctx.createProducer()
                        .setDeliveryMode(DeliveryMode.PERSISTENT)
                        .send(topic, msg);
                }
                ctx.commit(); // Commit batch of 20 messages.
                System.out.println("Published " + count + " events.");
            } catch (RuntimeException ex) {
                ctx.rollback();
                throw ex;
            }
        }
    }

    private static void work(
            ActiveMQConnectionFactory factory,
            String user, String password,
            String group, String workerName) throws Exception {
        try (JMSContext ctx = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Topic topic = ctx.createTopic(TOPIC);
            JMSConsumer consumer = ctx.createSharedDurableConsumer(
                topic, group, SELECTOR);

            int idlePolls = 0;
            while (idlePolls < 8) {
                Message msg = consumer.receive(1500);
                if (msg == null) {
                    idlePolls++;
                    continue;
                }
                idlePolls = 0;

                try {
                    if (!(msg instanceof TextMessage)) {
                        throw new IllegalArgumentException(
                            "Only TextMessage supported in example");
                    }

                    TextMessage body = (TextMessage) msg;
                    String eventId = body.getStringProperty("eventId");
                    int seq = body.getIntProperty("seq");

                    // Log only in lab; production needs
                    // idempotency on eventId inside the business transaction.
                    System.out.printf(
                        "[%s/%s] seq=%d eventId=%s body=%s%n",
                        group, workerName, seq, eventId, body.getText());

                    Thread.sleep(60); // Simulate processing.
                    ctx.commit(); // Confirm successful processing.
                } catch (Exception ex) {
                    ctx.rollback(); // Allow redelivery.
                    System.err.println("Rollback: " + ex.getMessage());
                }
            }
            consumer.close();
        }
    }

    // Run only after stopping all workers in every group
    // and intentionally deciding to discard remaining backlog.
    private static void cleanup(
            ActiveMQConnectionFactory factory,
            String user, String password) {
        try (JMSContext ctx = factory.createContext(
                user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
            for (String group : GROUPS) {
                ctx.unsubscribe(group);
                System.out.println("Unsubscribed " + group);
            }
        }
    }

    private static void checkGroup(String group) {
        if (!GROUPS.contains(group)) {
            throw new IllegalArgumentException("Invalid group: " + group);
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env var " + name);
        }
        return value;
    }

    private static void requireArgs(String[] args, int expected) {
        if (args.length != expected) {
            throw new IllegalArgumentException(
                "Expected exactly " + (expected - 1) + " arguments for " + args[0]);
        }
    }

    private static void usage() {
        System.out.println("SharedSubscriptionLab init");
        System.out.println("SharedSubscriptionLab publish");
        System.out.println(
            "SharedSubscriptionLab work <notification|analytics> <workerName>");
        System.out.println("SharedSubscriptionLab cleanup");
    }
}
~~~

**Notes when running the code:**

- Each `work` process creates **its own JMSContext and connection**. Do not share one `JMSContext` or `Session` across multiple threads because session APIs are generally not thread-safe for concurrent calls.
- Calls to `createSharedDurableConsumer` always use the same `TOPIC`, group name, and `SELECTOR`. Leave clientID unset so processes can join the same subscription.
- `publish` uses a transaction and persistent delivery. If the process fails before `commit`, the send is not confirmed successful. If a connection error occurs during commit, the sender may not know the outcome; idempotency is still required.
- Both workers in the same group can receive messages; **do not expect each worker to get exactly 10 messages**. Distribution depends on timing, prefetch/window, worker speed, and broker policy.
- `work` uses an idle timeout so the demo exits automatically. In real services, consumers typically run continuously with a graceful shutdown lifecycle.
- `cleanup` deletes the durable subscriptions and any unreceived backlog; do not run it while consumers remain active or transactions/ACKs are pending.

### 6.3. Run Scenario and Observed Results

After building/running the class above with your IDE or Java build tool:

1. Run one process with `init`. Both `notification` and `analytics` subscriptions are created and their consumers close.
2. With **no workers** running, call `publish`. Each durable group can hold 20 messages matching the selector.
3. Start four processes nearly simultaneously:
   - `work notification N1`
   - `work notification N2`
   - `work analytics A1`
   - `work analytics A2`
4. Total log lines for `notification` should represent 20 processed `eventId`s; `analytics` should also represent 20 `eventId`s. Each group has two processes, yet both processes **must not both process the same event like two separate subscriptions** on the happy path without retries.
5. Run `publish` again while two workers per group are active to observe live distribution. Inspect queue depth, consumer count, and ACKs in the broker console/JMX.
6. After all workers stop, you can publish another batch; durable subscriptions retain the backlog. Compare this with shared non-durable in Section 7.
7. Only when test data is no longer needed, stop all workers and call `cleanup`.

When verifying, reconcile using **eventId** rather than just counting log lines. One event may appear twice due to rollback and redelivery; total log lines exceeding 20 does not by itself prove the group received multiple logical copies.

## 7. Testing Shared Non-Durable to See Lifecycle Boundaries

No full rewrite is needed. Replace the consumer creation call in the worker branch:

~~~java
JMSConsumer consumer = ctx.createSharedConsumer(
    topic, "lab.live.notification", SELECTOR);
~~~

Run **two concurrent consumers** with the same name `lab.live.notification`, publish 10 messages, and watch them share load. Then close **both** consumers and publish 5 more messages. When you recreate a shared non-durable consumer with the same name, **the 5 messages sent while no consumer was active do not belong to the old subscription's backlog**.

This differs from a shared durable subscription: closing the last consumer does **not** delete a durable subscription; it continues retaining matching messages for the next connection.

| State | Shared non-durable | Shared durable |
|---|---|---|
| Publish while at least one group consumer is active | Can be received and distributed within the group | Can be received and distributed within the group |
| Publish after the last consumer closes | Does not accumulate for the group | Accumulates if the subscription exists and messages remain valid |
| Re-created with the same name after group absence | Creates a new subscription, with no prior history | Resumes the existing subscription |
| To delete completely | Usually closing the last consumer suffices | Call `unsubscribe` when no consumers or pending ACKs/transactions remain |
| Scaling out multiple workers | Both support it when broker/client implement the shared API | Both support it when broker/client implement the shared API |

## 8. When the JMS 2.0 Shared API Cannot Be Used: Classic Virtual Topics and Artemis FQQN

### 8.1. ActiveMQ Classic: Virtual Topic + Competing Queue Consumers

ActiveMQ Classic provides **Virtual Topics** to model fan-out across groups and queue-based load sharing within a group, suitable when the Classic client/broker does not yet support JMS 2.0 shared methods.

Under the common default convention:

- Publishers send to JMS Topic `VirtualTopic.Orders`.
- Notification workers consume from JMS Queue `Consumer.Notification.VirtualTopic.Orders`.
- Analytics workers consume from JMS Queue `Consumer.Analytics.VirtualTopic.Orders`.

~~~mermaid
flowchart LR
    P[Classic JMS producer] --> T[(VirtualTopic.Orders)]
    T --> QN[(Consumer.Notification.VirtualTopic.Orders)]
    T --> QA[(Consumer.Analytics.VirtualTopic.Orders)]
    QN --> N1[Notification 1]
    QN --> N2[Notification 2]
    QA --> A1[Analytics 1]
    QA --> A2[Analytics 2]
~~~

Classic consumer code uses a **JMS Queue** instead of calling the shared topic API:

~~~java
// Illustrative code using javax.jms.* and a compatible ActiveMQ Classic client:
Queue queue = session.createQueue(
    "Consumer.Notification.VirtualTopic.Orders");

MessageConsumer consumer = session.createConsumer(queue);
~~~

Analytics replaces `Notification` with `Analytics`. Each logical queue receives a copy of events from the Virtual Topic, and multiple consumers on each queue compete for work. This is a **Classic Virtual Destinations** feature, not JMS 2.0's `createSharedDurableConsumer` API.

**Pre-use checks:** the broker must enable/preserve Virtual Topic rules; destination naming conventions may be customized; group queues should be created/registered before publishers send messages that must be retained; selector-aware policies can affect backlog while consumers are offline. In multi-broker Classic topologies, verify network bridges so you do not forward both the virtual topic and consumer queues, causing duplicate processing.

### 8.2. Artemis: Multicast Subscription Queues + FQQN

If legacy clients cannot use the JMS shared API but the target broker is Artemis, you can explicitly declare **queues on a multicast address** and access them via Fully Qualified Queue Name (FQQN).

Inside `<addresses>` of `broker.xml`:

~~~xml
<address name="orders.events">
    <multicast>
        <queue name="orders.notification" max-consumers="4">
            <durable>true</durable>
        </queue>
        <queue name="orders.analytics">
            <durable>true</durable>
        </queue>
    </multicast>
</address>
~~~

Two Notification Java consumers can use:

~~~java
// Used with an FQQN-compatible Artemis JMS provider/client:
Queue subscriptionQueue =
    session.createQueue("orders.events::orders.notification");

MessageConsumer consumer =
    session.createConsumer(subscriptionQueue);
~~~

The Analytics group uses `orders.events::orders.analytics`. With this setup, each multicast message is routed into both queues, and consumers on each queue share load like an ordinary queue.

**Three differences to call out explicitly:**

1. FQQN is **syntax for directly accessing a queue** in Artemis's address model; it does not guarantee the queue is treated as a JMS shared subscription created via the JMS API of the same name.
2. `max-consumers="4"` is a cap on concurrent consumers on the queue, not a directive to "split evenly into 4 parts", nor is the value 4 mandatory.
3. Lifetime, creation/deletion, and permissions are managed as **physical queues**. Do not arbitrarily call `unsubscribe("orders.notification")` expecting the broker to delete a manually declared queue like a JMS subscription.

Artemis provides migration guidance for Virtual Topics from Classic to FQQN/OpenWire wildcard mappings. When migrating systems, verify naming and bridge behavior with integration tests; do not just swap the connection URL and assume all consumers preserve identical semantics.

### 8.3. Choosing an Approach Based on Constraints

| Practical condition | Preferred approach |
|---|---|
| Artemis broker + supporting Artemis JMS 2.0/Jakarta client | `createSharedDurableConsumer` (or `createSharedConsumer` if offline retention is not needed) |
| Classic broker + Classic 5.x/6.x client without shared API per matrix | Virtual Topic, one queue per group, multiple workers per queue |
| Artemis broker, but app uses JMS 1.1 or requires fixed queue names | Multicast queue + FQQN, verified against client protocol |
| Only one processing group, no fan-out to multiple groups needed | JMS Queue + competing consumers may be simpler than shared topics |
| Requires replaying events by offset across arbitrary points in time | Evaluate an event log/bus or dedicated event store; durable JMS subscriptions do not provide arbitrary offset replay |

## 9. Operational Limits Even When Shared Subscriptions Work

### 9.1. Adding Consumers Does Not Eliminate Throughput Bottlenecks

Shared subscriptions parallelize processing, yet total throughput remains bounded by CPU, DB, downstream APIs, broker capacity, and producer speed. If publishing rises to 3,000 events/second while Notification processes only 2,000 events/second, the backlog of the **Notification subscription** grows by roughly 1,000 events/second even if Analytics keeps up. Both groups must have independent SLAs, backlog tracking, and alerts.

### 9.2. Global Processing Order Is Not Guaranteed by Default

When two workers receive events 11 and 12 close together, event 12 may finish/commit before 11. You can use `JMSXGroupID` or provider grouping configuration to route messages with the same key to the same consumer in some cases, but verify version support, failover behavior, and throughput impact; message grouping does not guarantee global order across multiple publishing sources.

Order-sensitive business logic should validate `aggregateId`/`version` when writing state and handle late arrivals. For instance, `OrderCancelled` arriving after `OrderShipped` must not silently overwrite shipped state.

### 9.3. Acknowledgment, Transactions, and Redelivery

Within a shared subscription, a consumer ACK confirms processing only within **that subscription**, not that any other group has processed the message. When a worker rolls back or crashes, the same message may be redelivered to another worker in **the same group**.

A safe consumer workflow can be:

1. Extract `eventId` and payload data from the message.
2. Within a DB transaction, insert `processed_messages(event_id, group_name)` with a unique constraint **and** apply the business mutation.
3. Once the DB commit succeeds, commit/ACK the JMS message.
4. If redelivered, the DB transaction detects that `(eventId, groupName)` was already processed, skips repeating the mutation, and ACKs.

Do not use `eventId` alone as a shared key across all groups if two groups share one idempotency table: Notification finishing must not cause Analytics to skip its legitimate copy.

If a consumer performs external side effects like sending emails or calling partner APIs, use a downstream-recognized idempotency key or an outbox pattern for side effects. A JMS transaction **does not automatically make** an HTTP request and a DB transaction atomic.

### 9.4. Per-Group Retries, Poison Messages, and DLQs

If an invalid event causes Notification to roll back continuously, DLQ/redelivery limits must protect Notification without stalling Analytics. On Artemis, subscription queues under the same address can inherit shared `address-settings`; when different error-handling policies are required, consider separate queues/routes per architecture and configuration capabilities.

Track at minimum:

- Number of existing queues/subscriptions and consumer count per subscription.
- Message count/backlog and **oldest message age** per queue.
- Enqueue/dequeue/ACK rates, redelivery count, and DLQ growth.
- Unique messages processed **by eventId + group**, not merely receive attempts.
- Broker disk usage, address-full policy, paging/journal state, and end-to-end latency from publish to completion per group.

Avoid dynamically generating different subscription names per deployment or per pod. With durable subscriptions, abandoned subscriptions can continuously retain messages and consume disk with no consumers draining them.

## 10. Specific Failures and How to Distinguish Them

| Symptom | Likely cause | Check |
|---|---|---|
| `UnsupportedOperationException` right at `createSharedDurableConsumer` | Classic client does not implement JMS shared API even though it compiles | Check provider JAR/version against Classic JMS2 feature matrix; use Artemis provider or Virtual Topics |
| `ClassNotFoundException` / `NoSuchMethodError` / import error | JMS 1.1 dependency or mixed `javax.jms`/`jakarta.jms` | Inspect Maven dependency tree and actual runtime versions |
| Two workers "in the same group" each receive all events | They created **two distinct subscriptions** | Check clientID, subscription name, durable flag, and topic |
| Second worker fails to join subscription | Duplicate clientID, mismatched selector/topic, or shared/unshared mismatch | Inspect identity and active consumers |
| Shared subscription created but misses older events | Subscription created **after** publish | Pre-register durable groups before publishing; do not treat topics as event logs |
| Messages lost after restart | Using shared non-durable, non-persistent messages, or non-persistent broker config | Verify `createSharedDurableConsumer`, persistent delivery, broker persistence/TTL |
| Only one worker is busy while others stay mostly idle | Prefetch/window, batch too small, differing processing costs | Check consumer counts/rates; do not assume equal splits |
| Adding workers lowers throughput | Downstream DB/API overloaded or contending | Throttle concurrency, size connection pools, apply rate limits |
| Permission error when creating subscription | Missing permission to create durable queue on Artemis | Check `security-settings` and user roles |
| Unsubscribe fails | Consumers still open or unACKed messages/pending transactions | Stop workers, resolve transactions, and decide on discarding backlog before deleting |

## 11. Knowledge-Check Exercises

**Exercise 1 — Diagnosing Duplication:** A publisher sends 30 events. Two services run on the same topic with subscription names `email-v1` and `email-v2`. Each service processes 30 events. Is this a "two-worker shared group"? Show how to change subscription naming and configuration so both workers **combined** process 30 messages.

**Exercise 2 — Losing Messages Offline:** A group uses `createSharedConsumer`; all processes stop for 10 minutes while the producer keeps publishing. Why does the group receive only new events upon restart? When switching to `createSharedDurableConsumer`, what must be considered regarding subscription creation timing, persistence, and deletion?

**Exercise 3 — Comparing Brokers:** A `javax.jms` app runs against ActiveMQ Classic 5.18.x, compiles shared methods, but throws `UnsupportedOperationException` at runtime. Why is upgrading dependencies to a JMS 2.0 API branch insufficient? Outline two paths forward: upgrading the entire verified stack or using Virtual Topics + queue consumers.

**Exercise 4 — Missing Queue in Artemis:** A producer sends to `orders.events`, but no subscription/queue exists yet for Analytics. Under multicast, are messages kept waiting for Analytics to arrive later? Propose how to register the durable subscription before publishing.

**Exercise 5 — Duplicates and Ordering:** Worker N1 processes `OrderCreated/E-42` in the DB successfully but crashes before JMS commit; N2 receives E-42 again. Sketch a DB transaction with unique constraint `(event_id, consumer_group)` and one approach to safeguard actual email sending.

### Completion Criteria

You should only conclude "the application supports shared durable subscriptions" after proving **two concurrent consumers on the same subscription, one logical copy per event per group, independent fan-out across groups, message retention while all workers are offline, and recovery after rollback**. Also record the exact broker/client/protocol/version tested; claiming "it is JMS 2.0 so it must work" is not sufficient.

## Official Documentation for Version Verification

- [ActiveMQ Classic — Jakarta Messaging 3.1 & JMS 2.0 Support](https://activemq.apache.org/components/classic/documentation/jms2): progress table and AMQ-8323 status.
- [ActiveMQ Classic — Download](https://activemq.apache.org/components/classic/download/): released Classic product lines.
- [ActiveMQ Classic — Virtual Destinations](https://activemq.apache.org/components/classic/documentation/virtual-destinations): Virtual Topic conventions and consumer queues.
- [ActiveMQ Artemis — Virtual Topics Migration](https://artemis.apache.org/components/artemis/migration-documentation/VirtualTopics.html): shared subscriptions and FQQN migration path.
- [ActiveMQ Artemis — Mapping JMS Concepts to the Core API](https://artemis.apache.org/components/artemis/documentation/latest/jms-core-mapping.html): one topic subscription mapping to one multicast queue.
- [ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): multicast queues, FQQN, `max-consumers`.
- [Jakarta Messaging 3.1 Specification](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html): shared/unshared, durable/non-durable constraints, identity, selectors, and subscription lifecycle.

**Practical conclusion:** Shared subscriptions deliver the "**one copy per group, multiple workers within a group share load**" model. To use them properly, choose shared vs. unshared and durable vs. non-durable, define subscription identity clearly, and verify feature support on **both client and broker**. Artemis supports the shared JMS APIs; on ActiveMQ Classic 5.x/6.x, rely on the official support matrix and prefer Virtual Topics when shared APIs are unavailable. Regardless of approach, reliability still depends on message persistence, idempotency, retry/DLQ policies, and operational observability.
