# Durable Subscriptions, Client IDs, and Subscription Names

> **Chapter:** Queues and Topics  
> **Scope:** Java Messaging Service (JMS)/Jakarta Messaging with Apache ActiveMQ Artemis and ActiveMQ Classic; focused on lifecycle, identity, backlogs, and operations of **durable topic subscriptions**.

## 1. The Problem: Subscriber Disconnects Yet Still Needs Events

An ordering system publishes `OrderPlaced` events to the topic `orders.events`. Two independent services need the events: **Billing** generates invoices and **Analytics** computes revenue metrics. Billing is redeployed over a 15-minute window; with a *non-durable* subscription, events arriving during its absence are generally not retained specifically for Billing. If Billing has registered a **durable subscription**, the broker can store matching messages for that subscription while Billing is offline so it can resume receiving them upon reconnecting.

Crucially, **registration must exist before messages are published**. A durable subscription does not automatically replay the entire history of a topic from the beginning of the broker's life.

```mermaid
sequenceDiagram
    participant B as Billing (JMS client)
    participant MQ as ActiveMQ broker
    participant P as Order producer
    B->>MQ: Create durable subscription (clientID=billing, name=orders-v1)
    MQ-->>B: Subscription registered
    B-xMQ: Close consumer / offline
    P->>MQ: Publish OrderPlaced #101 (persistent)
    P->>MQ: Publish OrderPlaced #102 (persistent)
    Note over MQ: Retain matching messages for Billing's subscription
    B->>MQ: Reconnect with same clientID + subscription name
    MQ-->>B: Deliver #101, #102
    B->>MQ: Process then commit/acknowledge
```

A durable subscription is **broker-managed state for a topic subscriber**, not a "durable=true" setting for the entire topic. A single topic can have multiple subscriptions with independent policies and backlogs.

| Situation when event is published | Non-durable topic subscriber | Pre-registered durable topic subscriber |
|---|---|---|
| Consumer is online | Can receive matching events | Can receive matching events |
| Consumer is offline | Normally does not accumulate events for the disconnected consumer | Broker retains matching events subject to delivery mode, TTL, persistence, and policies |
| Consumer reopens after downtime | Begins receiving new events | Resumes receiving unacknowledged backlog |
| Consumer had never registered beforehand | No dedicated history | Cannot retrieve old events simply by subscribing late |
| Subscription is `unsubscribe`d | Not applicable in the same way | Broker deletes the durable registration along with its associated backlog |

**Guarantee boundaries:** durable subscriptions and `DeliveryMode.PERSISTENT` messages must be paired with proper persistence configuration to survive **broker restarts/crashes**. TTL, expiry, memory/storage limits, subscription cleanup policies, and administrative deletion can still cause messages to disappear. Durable does not mean "kept forever" or "exactly-once business processing".

## 2. Subscription Identity Key: Client ID and Subscription Name

In the JMS **unshared durable subscription** model, a subscription is logically identified by the pair:

```text
(clientID, subscriptionName)
```

- **Client ID** (`clientID`): a stable identifier for the *JMS connection* (or the underlying connection of a `JMSContext`), such as `billing-service-lab`. Providers require IDs to be unique across active connections when using this identification mechanism.
- **Subscription name** (`subscriptionName`): a durable name chosen by the application, such as `billing-orders-v1`. This name identifies the subscription within the scope of the corresponding client ID.
- **Topic, selector, noLocal**: properties of the subscription definition, **not** components you can freely change while preserving the existing backlog. Changing the topic, selector, or `noLocal` flag when re-registering may cause the old subscription to be replaced per JMS/provider semantics, discarding pending messages.

Identity examples:

| clientID | subscriptionName | Result |
|---|---|---|
| `billing-service-lab` | `billing-orders-v1` | Billing's subscription |
| `billing-service-lab` | `billing-orders-v1` | Reconnects to **the exact same** Billing subscription, if topic/selector/noLocal match |
| `billing-service-lab-02` | `billing-orders-v1` | **A different subscription** because the client ID changed |
| `billing-service-lab` | `billing-orders-v2` | **A different subscription** because the subscription name changed |
| `analytics-service-lab` | `analytics-orders-v1` | Analytics's independent subscription; can receive a copy of each event |

Once registered successfully, subscription state is stored on the broker. After the application closes its consumer or loses connection, **the subscription persists**. On the next run, it must reuse **the exact same identity pair** to consume the backlog, rather than generating a new name from a PID, hostname, UUID, or pod name.

### 2.1. Stable Naming to Avoid "Ghost" Subscriptions

Example of a consistent configuration for an environment:

```text
Topic:             orders.events
JMS clientID:      billing-dev-tenant-a
Subscription name: orders-placed-v1
Message selector:  eventType = 'OrderPlaced'
noLocal:           false
```

When the application restarts, keep all settings above unchanged. Change `clientID` or `subscriptionName` only when **intentionally creating a new logical subscription**. Include environment/tenant in naming conventions so deployments do not consume each other's backlogs, and keep names stable within a given deployment.

Do not use `clientID` as a password or authorization mechanism. It is a **JMS identifier**; authentication and permissions to create durable subscriptions and read topics must be enforced separately by the broker.

### 2.2. Why Client ID Is Not a Consumer Instance Name

An unshared durable subscription is designed for **one active consumer at a time**. If two Billing instances connect simultaneously with **the same client ID**, the broker can reject the duplicate client ID connection; if the instances set **different client IDs**, they become **two separate subscriptions** and each instance can receive every event.

When you want multiple replicas to **share** events within **the same subscription**, use a **shared durable subscription** from JMS 2.0/Jakarta Messaging if the broker/client supports it, or design an appropriate queue/consumer-group model. Do not generate random client IDs to "fix duplicate ID errors": doing so multiplies message copies and leaves behind unconsumed backlogs.

## 3. Standard Lifecycle of a Durable Subscription

```mermaid
stateDiagram-v2
    [*] --> Registered: createDurableConsumer
    Registered --> Active: consumer receives messages
    Active --> Inactive: close consumer / disconnect
    Inactive --> Active: reconnect with same identity
    Active --> Inactive: close consumer
    Inactive --> Deleted: unsubscribe when no active consumer
    Deleted --> [*]
```

**Phase 1 — Registration:** the client creates a durable consumer on the topic and sets the client ID/subscription identity. The broker creates or locates the corresponding subscription. Only matching publishes **after the subscription exists** are eligible to be retained while offline.

**Phase 2 — Consumer online:** the broker dispatches matching messages; the consumer must complete processing and ACK/commit. On processing failure, messages can be redelivered.

**Phase 3 — Consumer offline:** the broker retains the subscription along with uncompleted messages and new messages matching the subscription criteria. Data durability depends on delivery mode, journal/store, and limits/TTL.

**Phase 4 — Reconnect:** the client starts up with **the same client ID and subscription name**, and the same topic/selector/noLocal definition. The broker can deliver both backlog and new messages. Consumers must process idempotently because a failure between business work and ACK can cause redelivery.

**Phase 5 — Removal:** only when certain the backlog is no longer needed, close all related consumers and call `unsubscribe(subscriptionName)` under the matching identity, or delete the subscription via broker administration. Depending on subscription type and API, unsubscribing deletes messages stored for that subscription. Afterward, re-registering **will not** recover deleted history.

**Distinguishing close vs. unsubscribe:**

```java
consumer.close();              // Closes consumer; durable subscription still remains.
context.unsubscribe("orders-placed-v1"); // Deletes subscription and backlog: destructive operation.
```

Note: call `unsubscribe` **only after the subscription's consumer has closed** and no other consumer is using it; the two lines above illustrate semantics, not a production reset pattern without state checks.

## 4. Relationship to Artemis and Classic Brokers

At the application layer, JMS provides `Topic` and the durable consumer API. At the Artemis layer, a topic typically maps to an **address with routing type MULTICAST**; each subscription can map to a **backing storage queue** under that address. Two independent durable subscriptions have two independent backlogs.

```mermaid
flowchart LR
    P["Producer: OrderPlaced"] --> T["Address orders.events<br/>MULTICAST"]
    T --> BQ["Durable subscription queue<br/>Billing"]
    T --> AQ["Durable subscription queue<br/>Analytics"]
    BQ --> B["Billing consumer"]
    AQ --> A["Analytics consumer"]
```

**Example address declaration in Artemis `broker.xml`** (placed properly under the broker's addresses configuration):

```xml
<addresses>
    <address name="orders.events">
        <multicast/>
    </address>
</addresses>
```

Calling `createDurableConsumer` may create an internal subscription queue; the broker must allow queue creation per configuration and grant proper permissions. Do not guess internal queue names using an assumed formula without checking the management tools of your **running Artemis version**. In systems where queues are managed declaratively, align provisioning before starting subscribers.

With **ActiveMQ Classic**, JMS clients use the same client ID/subscription name concept, but durable subscriber management and persistence follow Classic's configuration (typically KahaDB), not Artemis's address/anycast/multicast model. Migrating from Classic to Artemis requires checking subscription metadata, topic names, selectors, backlogs, client libraries, and a data migration plan; **merely keeping the same two name strings does not automatically migrate backlogs between brokers**.

| Property | Meaning for the subscription |
|---|---|
| Topic/address | Where producers send events; topic existence does not prove a subscription has been created |
| Durable subscription | Unit tracking event delivery state for one subscriber |
| Selector | Only messages matching the expression enter the subscription's delivery stream |
| `noLocal` | When `true`, suppresses messages published on the same JMS connection; must remain consistent across re-registrations |
| Persistent delivery | Protects messages against broker failure within persistence/transaction configuration limits |
| Acknowledgment/transaction | Determines when the broker can consider a message processed |
| Expiry, DLQ, cleanup policy | Can end a message/subscription lifecycle even if no consumer receives it |

## 5. Hands-On with Jakarta Messaging and ActiveMQ Artemis

This lab empirically demonstrates: **register → offline → publish → reconnect → receive the exact events → intentional unsubscribe**. Assume Artemis is running at `tcp://localhost:61616`, has a user/password, and allows access to topic `orders.events`. On Artemis, the broker must have a MULTICAST address and appropriate permissions; you can use the declaration from Section 4 or matching auto-create policies.

### 5.1. Maven Configuration

The application uses **Jakarta Messaging** with package `jakarta.jms`, so we select `artemis-jakarta-client`. The example pins the client version for reproducible runs; in real projects choose a client compatible with your broker, JDK, and upgrade policy.

Create `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.messaging</groupId>
    <artifactId>durable-subscription-lab</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <artemis.version>2.38.0</artemis.version>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>${artemis.version}</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.3.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Create `src/main/java/DurableSubscriptionLab.java` with the full contents below:

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
import jakarta.jms.Topic;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;

public final class DurableSubscriptionLab {
    private static final String TOPIC = "orders.events";
    private static final String SELECTOR = "eventType = 'OrderPlaced'";

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Usage: register | publish | receive | unsubscribe");
        }

        String brokerUrl = env("BROKER_URL", "tcp://localhost:61616");
        String user = env("BROKER_USER", "lab");
        String password = System.getenv("BROKER_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Set BROKER_PASSWORD");
        }

        // These values must REMAIN THE SAME across runs.
        String clientId = env("JMS_CLIENT_ID", "billing-service-lab");
        String subName = env("JMS_SUBSCRIPTION_NAME", "billing-orders-v1");

        ConnectionFactory factory = new ActiveMQConnectionFactory(brokerUrl);

        switch (args[0]) {
            case "register": {
                try (JMSContext ctx = factory.createContext(
                        user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
                    ctx.setClientID(clientId);
                    // Register subscription without starting dispatch.
                    ctx.setAutoStart(false);
                    Topic topic = ctx.createTopic(TOPIC);
                    try (JMSConsumer consumer = ctx.createDurableConsumer(
                            topic, subName, SELECTOR, false)) {
                        System.out.printf(
                            "REGISTERED clientId=%s subscription=%s%n",
                            clientId, subName);
                    }
                }
                break;
            }

            case "publish": {
                try (JMSContext ctx = factory.createContext(
                        user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
                    Topic topic = ctx.createTopic(TOPIC);
                    String eventId = UUID.randomUUID().toString();
                    TextMessage message = ctx.createTextMessage(
                        "{\"eventId\":\"" + eventId +
                        "\",\"eventType\":\"OrderPlaced\"}");
                    message.setStringProperty("eventId", eventId);
                    message.setStringProperty("eventType", "OrderPlaced");

                    ctx.createProducer()
                       .setDeliveryMode(DeliveryMode.PERSISTENT)
                       .send(topic, message);
                    System.out.println("PUBLISHED eventId=" + eventId);
                }
                break;
            }

            case "receive": {
                try (JMSContext ctx = factory.createContext(
                        user, password, JMSContext.SESSION_TRANSACTED)) {
                    ctx.setClientID(clientId);
                    Topic topic = ctx.createTopic(TOPIC);
                    try (JMSConsumer consumer = ctx.createDurableConsumer(
                            topic, subName, SELECTOR, false)) {
                        for (int i = 0; i < 10; i++) {
                            Message message = consumer.receive(2000L);
                            if (message == null) {
                                System.out.println("NO_MORE_MESSAGES");
                                break;
                            }

                            try {
                                if (!(message instanceof TextMessage)) {
                                    throw new IllegalStateException(
                                        "Expected TextMessage");
                                }
                                String body = ((TextMessage) message).getText();
                                String eventId =
                                    message.getStringProperty("eventId");
                                System.out.printf(
                                    "RECEIVED id=%s redelivered=%s body=%s%n",
                                    eventId, message.getJMSRedelivered(), body);

                                // Replace with idempotent business logic.
                                // Commit after processing to confirm JMS delivery.
                                ctx.commit();
                            } catch (Exception ex) {
                                ctx.rollback();
                                throw ex;
                            }
                        }
                    }
                }
                break;
            }

            case "unsubscribe": {
                try (JMSContext ctx = factory.createContext(
                        user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
                    ctx.setClientID(clientId);
                    // Do not create a consumer; ensure subscription is inactive.
                    ctx.unsubscribe(subName);
                    System.out.printf(
                        "UNSUBSCRIBED clientId=%s subscription=%s%n",
                        clientId, subName);
                }
                break;
            }

            default:
                throw new IllegalArgumentException("Unknown action: " + args[0]);
        }
    }
}
```

**Important code choices:**

1. `ctx.setClientID(clientId)` is called **before** using the connection to create a durable consumer. Client ID is a stable value across all restarts.
2. `register` calls `setAutoStart(false)` to avoid starting message dispatch when the sole intent is creating the subscription, then closes the consumer; the subscription is **not** deleted.
3. `publish` uses `DeliveryMode.PERSISTENT` to test durable broker storage. The producer does not need—and must not reuse—the subscriber's client ID just to publish to the topic.
4. `receive` recreates the durable consumer with **the same topic, client ID, subscription name, selector, and noLocal**. Each message calls `commit()` after processing; crashing before commit can trigger redelivery.
5. `unsubscribe` **deletes the durable subscription**, used only when deciding to discard remaining backlog. Ensure no consumer for the subscription is active.

This is a console program for learning semantics, not a production application replacement: it lacks controlled retries, health checks, observability, an idempotency store, TLS, or coordination with database transactions. Implementing those policies requires dedicated client and broker configuration.

### 5.2. Run the "Receive Even After Offline" Experiment

In Bash/WSL, set environment variables matching **your lab broker**:

```bash
export BROKER_URL='tcp://localhost:61616'
export BROKER_USER='lab'
export BROKER_PASSWORD='your-local-lab-password'
export JMS_CLIENT_ID='billing-service-lab'
export JMS_SUBSCRIPTION_NAME='billing-orders-v1'

# 1. Create durable subscription, close consumer immediately.
mvn -q compile exec:java -Dexec.mainClass=DurableSubscriptionLab -Dexec.args=register

# 2. Consumer is offline; send two persistent events.
mvn -q compile exec:java -Dexec.mainClass=DurableSubscriptionLab -Dexec.args=publish
mvn -q compile exec:java -Dexec.mainClass=DurableSubscriptionLab -Dexec.args=publish

# 3. Reopen the same subscription and read the backlog.
mvn -q compile exec:java -Dexec.mainClass=DurableSubscriptionLab -Dexec.args=receive
```

In PowerShell, the equivalent environment setup is `$env:BROKER_URL = 'tcp://localhost:61616'`, `$env:BROKER_USER = 'lab'`, `$env:BROKER_PASSWORD = '...'`, `$env:JMS_CLIENT_ID = 'billing-service-lab'`, and `$env:JMS_SUBSCRIPTION_NAME = 'billing-orders-v1'`; the Maven commands stay the same.

**Expected output:** `register` prints `REGISTERED`; each `publish` prints `PUBLISHED eventId`; `receive` prints two `RECEIVED id=...` lines with the same two `eventId`s sent, followed by `NO_MORE_MESSAGES`. If there was leftover backlog from an earlier test, more than two messages may appear; use a dedicated lab subscription or intentionally purge beforehand.

Re-run `receive` with no new events: the output should be `NO_MORE_MESSAGES` because both messages were committed. This test proves **backlog retention while the client is offline and reconnecting to the exact subscription**, not exactly-once database processing.

**Variants to try and explain:**

- **Change `JMS_CLIENT_ID`** to `billing-service-lab-02` and run `register` and `receive`: you created a different logical subscription and will not receive the two events published **before it was registered**.
- **Keep client ID but change `JMS_SUBSCRIPTION_NAME`** to `billing-orders-v2`: this also creates a different subscription, not a renamed version of the old backlog.
- **Reuse the original pair:** the old subscription remains present unless `unsubscribe` was called, but messages already committed in the prior run are not redelivered merely upon reconnecting.
- **Unsubscribe then re-register:** only after confirming the backlog is no longer needed, run `unsubscribe`, then `register`. Events published while the subscription did not exist **are not retroactively delivered** when re-registering.

Do not change the selector directly on a subscription that holds backlog just to test a "new filter": re-registering with a different selector can replace the subscription under JMS/provider rules and lose old data. Use a **new subscription name** for independent selector tests or plan a clean migration.

## 6. Shared Durable Subscriptions: Multiple Consumers, One Backlog

JMS 2.0 introduced **shared durable subscriptions**. This differs from unshared durable: **multiple consumers can attach to the same subscription** and messages are split among them. If Billing wants to run two replicas to process in parallel while ensuring each event goes to only one Billing replica, this is the pattern to consider.

```mermaid
flowchart LR
    P["Producer"] --> T["Topic orders.events"]
    T --> B["Shared durable subscription: billing-shared-v1"]
    T --> A["Durable subscription: analytics-v1"]
    B --> B1["Billing replica 1"]
    B --> B2["Billing replica 2"]
    A --> A1["Analytics"]
```

Identity characteristics:

- For **unshared durable**, the pair `(clientID, subscriptionName)` identifies the subscription, and only **one active consumer** is allowed for that subscription.
- For **shared durable**, the subscription is identified by name and **client ID if a client ID is set**. When no client ID is set, the subscription name can identify it within provider scope. Both consumers must join **the same logical subscription**.
- Two JVMs using **the same explicit client ID** risk rejection by the provider due to duplicate client IDs across connections. Under appropriate configurations supported by Artemis, shared durable consumers typically **omit setting a client ID** and share the same subscription name and topic/selector definition.
- If two replicas set **different client IDs**, they can form **two separate durable subscriptions**, creating fan-out instead of load sharing.

Jakarta Messaging shared durable API example; this snippet illustrates the consumer side using `factory`, `user`, and `password` initialized as in the lab:

```java
try (JMSContext ctx = factory.createContext(
        user, password, JMSContext.SESSION_TRANSACTED)) {
    Topic topic = ctx.createTopic("orders.events");

    // Deliberately DO NOT call setClientID() when two replicas should
    // join the same named shared durable subscription.
    try (JMSConsumer consumer = ctx.createSharedDurableConsumer(
            topic, "billing-shared-v1",
            "eventType = 'OrderPlaced'")) {
        Message message = consumer.receive(5000L);
        if (message != null) {
            // Execute idempotent business logic.
            ctx.commit();
        }
    }
}
```

Start two JVMs running this consumer snippet and verify in the broker console that there is only **one subscription queue** with two active consumers. When sending multiple messages, each message goes to one of the replicas; there is no guarantee of an exact 50/50 split or business completion order across replicas.

**Compatibility note:** Artemis supports Jakarta Messaging/JMS APIs matching the chosen client. With ActiveMQ Classic and older clients/versions implementing only JMS 1.1, `createSharedDurableConsumer` does not exist; verify **the JMS specification version actually supported by both client and broker** before adopting it. Also do not treat an MQTT session ID as automatically equivalent to a durable JMS subscription: cross-protocol mapping must be verified separately.

## 7. Selectors, `noLocal`, and Changing Configuration When Backlog Exists

The initial experiment used:

```java
ctx.createDurableConsumer(
    topic,
    "billing-orders-v1",
    "eventType = 'OrderPlaced'",
    false
);
```

Here, `eventType` is a **message property** (set by the producer via `setStringProperty`), not a JSON field inside the body. The broker evaluates selectors under JMS semantics; if the producer sends only JSON without setting the property, the selector above will **not** match.

**A subscription cannot be treated as an arbitrary historical store whose filter you change later:**

- A subscription with selector `eventType = 'OrderPlaced'` does not store non-matching `OrderCancelled` events for Billing to retrieve later.
- Changing the selector to `eventType IN ('OrderPlaced', 'OrderCancelled')` on the same identity and reopening the durable consumer may **delete and recreate** the subscription due to the changed definition. Do not assume the old backlog survives.
- When `noLocal=true`, messages published on the same connection can be excluded from the subscription; changing this flag also changes the definition.
- Switching the topic from `orders.events` to `orders.events.v2`, even while keeping client ID and subscription name, is a change that can **replace the existing subscription**, not a way to "forward backlog" between topics.

**Safer procedure for changing selector/topic:** create a new subscription with a new versioned name; define a cutover point (event ID or controlled timestamp), coordinate producers/consumers to avoid missing or duplicating events, keep the old subscription until its backlog is drained or archived/deleted deliberately, and then `unsubscribe` the old one once confirmed by all parties. If historical data migration is required, use broker- or application-supported transfer/replay mechanisms; simply changing `createDurableConsumer` parameters is not a migration.

## 8. Acknowledgment, Rollback, and Redelivery for Durable Subscribers

Durable subscriptions solve **retaining events while the subscriber is offline**; when a message is removed from the backlog depends on **acknowledgment/transactions**.

| Mechanism | Effect on messages in the subscription |
|---|---|
| `AUTO_ACKNOWLEDGE` | Provider acknowledges per auto-acknowledgment semantics; if the app crashes during post-receive business work, it may lose the chance to reprocess because the message is already ACKed |
| `CLIENT_ACKNOWLEDGE` | Application calls `message.acknowledge()`; within a session, this call can acknowledge all unacknowledged messages in that session, not just the current one |
| `SESSION_TRANSACTED` + `commit()` | Broker treats received messages in the transaction as complete upon successful commit |
| `SESSION_TRANSACTED` + `rollback()` | Messages can be redelivered according to broker delay/attempt policies |
| Broker DLQ policy | Messages failing repeatedly can be routed to a DLQ; in Artemis this can happen on the queue representing a specific subscription |

Real-world failure example:

1. Billing receives `OrderPlaced(event-101)` and writes an invoice to the database.
2. Billing crashes **before** JMS `ctx.commit()`.
3. The broker has not received confirmation of completion; on reconnect, Billing can receive `event-101` again.
4. If the invoice insert lacks an idempotency key, two invoices may be created.

Proper design requires a **stable business key**, such as a unique constraint on `eventId` or `orderId + eventType` in the database. On redelivery, if the event is already processed, the consumer can acknowledge the message without repeating business effects. A JMS session transaction **does not automatically span** external database transactions.

With multiple durable subscriptions, the same event might already be committed by Billing while still uncommitted in Analytics. Both backlogs advance independently; Billing ACKing does not delete Analytics's pending copy.

## 9. Operations: Counting Backlog Properly and Cleaning Up Subscriptions

Inspect **the exact subscription object**, not just total topic message counts. When Billing is offline, its durable subscription can have a queue with **consumer count = 0** whose message count grows as the producer emits matching events.

Details to inspect in the Artemis management console or corresponding management API:

| Metric/attribute | Operational question |
|---|---|
| Address/topic and routing type | Is the subscription attached to the right MULTICAST topic? |
| Subscription name / corresponding queue | Is this the durable subscription of the service being debugged? |
| Client ID, selector, filter, durable flag | Is a wrong identity being used or are messages being filtered out? |
| Consumer count | Is it offline, one consumer, or two consumers sharing load? |
| Ready/message count and delivering count | Are messages waiting, or dispatched to a consumer but not yet ACKed? |
| Messages added/acknowledged | Is backlog growing from new publishes or shrinking from consumer processing? |
| Redelivery count, expiry, and DLQ | Are there poison messages, expired TTLs, or exceeded retries? |
| Storage/paging/journal, broker resource limits | Does the broker have enough capacity to hold backlog during extended subscriber downtime? |

**Checklist before deleting a subscription:** confirm the exact topic, client ID (if any), subscription name, active consumers, backlog, retention needs, snapshot/backup if required, and owning service sign-off. **Purging a backlog** can keep the subscription intact to receive future events; **unsubscribing/deleting a subscription** removes both registration and backlog. These are two distinct operations.

A classic cleanup incident occurs when an older application release keeps changing client IDs based on pod names. The broker ends up with hundreds of `billing-<pod-id>` subscriptions with consumer count 0 and growing backlogs. Remediation steps:

1. Stop generating new client IDs; establish the right model (one stable unshared consumer or shared durable).
2. Inventory subscriptions by topic/selector and last active time; verify no valid service depends on them.
3. Evaluate backlogs needing retention or replay; take backups via supported tools before deletion.
4. Delete only obsolete subscriptions via management API/console or `unsubscribe` with the exact identity; do not delete the entire address/topic.
5. Monitor resource usage and subscription counts after cleanup.

**Do not confuse with security:** permissions to send to a topic, create durable queues, consume a subscription, and perform admin actions can be granted separately. On Artemis, verify appropriate permissions such as `send`, `consume`, and `createDurableQueue` in security settings; on Classic, policy/authorization names differ. Never grant full broker admin rights just so an app can create a durable subscriber.

## 10. Common Errors and Troubleshooting

| Symptom | Common cause | Check and fix |
|---|---|---|
| Offline then reconnect, no messages seen | Subscription created **after** publish; wrong client ID/name; non-matching selector; expired TTL; persistence/storage did not retain messages | Compare registration time, identity, selector, event properties, expiry, and subscription queue on broker |
| Connection rejected because client ID already exists | Two active connections using the same client ID | Locate the instance holding the connection; use shared durable or a queue if multiple replicas are needed |
| Every replica receives a copy of every event | Replicas use different client IDs, unintentionally creating independent subscriptions | Consolidate under one shared durable subscription or change processing model |
| Broker disk fills while a service is stopped | Durable subscription keeps accumulating backlog; no consumer or cleanup/expiry policy | Inspect consumer count/queue depth; restore consumers or execute planned cleanup |
| Changing selector makes backlog "disappear" | Changed subscription definition may cause provider to replace the registration | Check redeclare behavior; use a new subscription with a new name and a migration plan |
| Some messages reappear after a crash | Not ACKed/committed before consumer died | Inspect transacted session, redelivery, idempotency, DLQ |
| `unsubscribe` reports subscription is active | A consumer is still attached to the subscription | Close consumer/connection first, verify consumer count, then unsubscribe |
| Topic exists but no durable queue | Client failed to create subscriber; queue creation permissions or address/routing config incorrect | Read client/broker errors; check permissions, MULTICAST topic, and broker configuration |
| `receive()` times out despite producer sending | Selector mismatch; client attached to wrong subscription/topic; messages in DLQ/expired | Compare event properties with selector, destination, and queue state |

### 10.1. Special Note for Broker Upgrades or Migrations

Do not treat client ID and subscription name as an export/import mechanism. Those two strings help a client **re-locate an existing subscription on the same broker/provider or properly configured cluster**, but they do not contain the backlog. When migrating ActiveMQ Classic → Artemis, test topic provisioning, internal addresses/queues, subscriber metadata, selectors, stores, redelivery/DLQ policies, and message transfer boundaries. A valid migration plan must specify when producers stop, how old backlog is drained, how new subscriptions are created, event ID reconciliation testing, and rollback procedures.

## 11. Extended Labs with Verification Criteria

1. **Two independent applications:** register `billing-service-lab/billing-orders-v1` and `analytics-service-lab/analytics-orders-v1` before publishing. Stop both, send three persistent events, then reopen each consumer. Verify **each subscription** receives all three events and Billing committing does not remove Analytics's messages.
2. **Identity change:** change only one of `JMS_CLIENT_ID` or `JMS_SUBSCRIPTION_NAME`. Observe the new subscription appearing and explain why it lacks history prior to creation.
3. **Event filtering:** publish both `OrderPlaced` and `OrderCancelled` with proper message properties. Register a durable subscription with selector `eventType = 'OrderPlaced'`. Verify only matching events arrive, even after an offline interval. Do not change the selector on an old subscription holding backlog.
4. **Redelivery check:** in a transacted receive session, call `rollback()` instead of commit after reading an event; reopen the consumer and observe `JMSRedelivered`, redelivery counts, and delay/DLQ policies for your broker.
5. **Test shared durable:** run two JVMs with `createSharedDurableConsumer(topic, "billing-shared-v1", selector)` and no client ID; send multiple events, and verify in the console that there is one subscription with two active consumers. Confirm that the total number of events **committed across both replicas** equals the number of matching events sent in a fault-free, retry-free lab run.
6. **Intentional subscription cleanup:** close the consumer, verify the exact client ID/name, then call `unsubscribe`. Re-register and prove that events published **before the new registration** do not automatically appear. Note that this operation can discard backlog.

### Self-Assessment

You have mastered this topic when you can explain and demonstrate:

- Why `createDurableConsumer` must occur before an offline subscriber can capture new events.
- Why the same `subscriptionName` with a different `clientID` forms two distinct subscriptions in the unshared model.
- When to use unshared durable vs. shared durable; why random client IDs must not be assigned per replica.
- Why changing selector/topic/noLocal on an existing identity must be treated as a configuration change carrying backlog-loss risk.
- Why `close()` keeps a subscription while `unsubscribe()` deletes it; why ACK/commit and idempotency remain mandatory for reliable business processing.

**Guiding principle:** a durable subscription is **the identity and backlog-retention lifecycle of a topic subscriber**. For it to work reliably across restarts, register before publishing, keep identity stable, reuse the exact topic/selector definition, commit after processing, and unsubscribe only when intentionally discarding remaining data.
