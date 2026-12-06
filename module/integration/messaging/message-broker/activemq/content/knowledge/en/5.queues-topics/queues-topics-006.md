# Distinguishing Destination Durability, Subscription Durability, and Message Persistence

> **Chapter:** Queues and Topics  
> **Scope:** Apache ActiveMQ Classic, ActiveMQ Artemis, and Java/JMS. This lesson examines three kinds of "durability" that are often conflated: destination existence, event subscription state, and message persistence.

An order system publishes `OrderCreated` events to the topic `orders.events`. The producer sends with `DeliveryMode.PERSISTENT`, yet the Audit service redeploys and misses the event. In another system, Audit has a **durable subscription**, yet messages still disappear when the broker crashes. These two situations do not contradict each other: **persistent messages**, **durable subscriptions**, and **durable destinations** govern *three different layers of state*.

Three questions must be separated:

1. **How long does the destination exist?** Do the broker's queue, topic, or queue binding remain when no consumers are connected and after the broker restarts?
2. **Who is entitled to receive messages while offline?** For a topic, does the broker maintain state for a **durable subscription** to hold events published while the consumer is disconnected?
3. **Is the message itself stored persistently?** `PERSISTENT` instructs the provider to protect the message against broker failure under JMS semantics; `NON_PERSISTENT` favors lighter delivery without an equivalent recovery guarantee.

You cannot deduce the answer to the second or third question simply by seeing a queue/topic name in the console.

## 1. Three-Layer Map: Topology, Subscription, and Message

```mermaid
flowchart LR
    P["Producer"] -->|"Message<br/>PERSISTENT / NON_PERSISTENT"| B["ActiveMQ broker"]
    B --> T["Destination<br/>queue or topic/address"]
    T --> S["Subscription<br/>durable / non-durable"]
    S --> C["Consumer"]
    D1["Axis 1:<br/>Does destination exist?"] -.-> T
    D2["Axis 2:<br/>Retain receipt rights offline?"] -.-> S
    D3["Axis 3:<br/>Does message survive failures?"] -.-> B
```

| Axis | What is retained | Question when consumer is offline | Question when broker restarts |
|---|---|---|---|
| **Destination/topology** | Destination definition, address, queue binding, and lifecycle config. | Does the destination stay present with no readers? | Is the destination persisted or recreated with the right config? |
| **Subscription** | Identity, filter, and backlog of one **topic** receive branch. | Does the broker still represent the receiver to route new events? | Is subscription state recovered? |
| **Message delivery mode** | Message body and metadata needed for redelivery. | Is the message queued into the right backlog? | Is the provider responsible for keeping the message across crashes/restarts per persistent semantics? |

**How to read this:** A durable subscription does not automatically make all messages persistent. A persistent message does not automatically create a subscription for someone who never registered. A durable queue does not force `NON_PERSISTENT` messages on that queue to be recovered after a crash.

The word "durable" in broker documentation is sometimes applied to both queues and subscriptions. In technical discussions, always specify **durable queue**, **durable subscription**, or **persistent message**, rather than simply saying "durable is enabled".

## 2. Destination Durability: Keeping Definitions Differs from Keeping Messages

In the **JMS** API, `Queue` and `Topic` are logical destinations. JMS lets you create handles such as `Session.createQueue("orders.work")` or `Session.createTopic("orders.events")`, but **there is no portable JMS property `destination.setDurable(true)`**. The broker governs destination lifecycles through configuration, administration, dynamic creation, and cleanup policies.

Contrast two situations:

- **Destination remains, messages are gone:** After a restart, the broker still shows queue `orders.work`; its backlog may be empty because messages were acknowledged, expired via TTL, purged, or previously sent as `NON_PERSISTENT` and lost in the crash.
- **Destination is recreated, old messages are gone:** Static config or auto-create recreates a queue with **the same name**, which does not prove data from the previous instance survived.

### 2.1. ActiveMQ Classic: Queues/Topics and Lifecycle Policies

In **ActiveMQ Classic**, destinations can be declared in configuration, dynamically created on producer/consumer access (subject to permissions/config), and cleaned up when inactive via policies. Seeing a `Queue` in the console **is not a JMS guarantee that its metadata persists forever**.

Classic typically uses a persistence adapter, such as KahaDB, to store **persistent messages** and related state. Check separately:

1. Does the broker have persistence enabled (e.g., the `persistent` attribute and `persistenceAdapter` configuration)?
2. Is the destination statically configured, auto-created, or subject to inactive-destination deletion policies?
3. Are there unacknowledged messages on the destination? Do TTL, DLQ, quotas, or administrative actions apply?

**Example:** Creating `orders.work` in Java with `session.createQueue("orders.work")`. In Classic, this first creates a **client-side destination handle**; actual broker queue creation/management happens upon send/consume subject to broker policy. Do not mistake this call for creating a durable datastore independent of server configuration.

### 2.2. ActiveMQ Artemis: Addresses, Routing Types, and Queue Bindings

In **ActiveMQ Artemis**, clearly separate:

- **Address:** Where producers send messages; the router applies **ANYCAST** or **MULTICAST**.
- **Queue binding:** A queue attached to an address, holding routed messages for consumers. At the core layer, queues have a **durable** attribute.
- **Auto-create/auto-delete:** Policies allowing addresses/queues to be created on demand and deleted when conditions are met. This is *topology lifecycle*, separate from each message's delivery mode.

For queues under **ANYCAST**, multiple consumers reading the same queue compete for messages. Under **MULTICAST**, different subscription queues bound to the same address receive independent copies of each event. Thus, the durability of a **subscription queue** in Artemis directly affects whether a subscriber's receive stream persists.

```mermaid
flowchart LR
    P["JMS producer"] --> A["Artemis address: orders.events<br/>MULTICAST"]
    A --> Q1["Queue binding audit<br/>durable"]
    A --> Q2["Queue binding live-dashboard<br/>non-durable"]
    Q1 --> C1["Audit consumer<br/>can go offline"]
    Q2 --> C2["Dashboard consumer<br/>online"]
```

This diagram is a logical model; **the broker does not automatically create these exact two queues by default**. You must configure and verify actual subscriptions/queue bindings. A queue configured as durable can still be empty if all messages were ACKed; a statically named queue can still be auto-deleted if policies permit.

| Criterion | Classic | Artemis |
|---|---|---|
| JMS destination | `Queue` / `Topic` with corresponding broker policies. | JMS queue/topic mapped to address/routing type/queue. |
| "Destination durability" | Mostly checked via declarations, create/delete rules, persistence, and pending data; not inferred from JMS interfaces. | Core queue `durable` flag can be inspected directly alongside auto-create/auto-delete and bindings. |
| Queue exists after restart | Depends on admin/topology config and recovered state. | Depends on durable binding, static config, auto-recreation policies, and journal state. |
| Old messages survive | Requires checking delivery mode + persistence + broker/store policies. | Also requires checking delivery mode + store; durable queue is only one condition. |

**Consequence:** In Artemis, **durable queue** is an infrastructure queue property; in JMS, **durable subscription** is a topic subscription registration contract. They relate when a JMS topic is backed by a queue binding, yet they are neither the same API nor the same guarantee.

## 3. Subscription Durability: Right to Receive Events While Offline

For topics, publishers **do not send to a list of running Java consumers**. The broker routes based on eligible subscriptions at publish time. Two main forms exist:

### 3.1. Non-Durable Subscription

A consumer created with:

```java
Topic topic = session.createTopic("orders.events");
MessageConsumer consumer = session.createConsumer(topic);
```

uses a standard topic subscription, normally **non-durable** (excluding special extensions). When the consumer closes and that subscription disappears, events published during the offline window usually have no dedicated "mailbox" holding them for it. Sending `PERSISTENT` does **not** change this rule.

**Scenario:** Notification Service runs at 09:00, stops at 09:05; `OrderCreated` arrives at 09:06; the service restarts at 09:10. With only a non-durable subscription and no separate store/replay mechanism, the service cannot expect to receive the 09:06 event.

### 3.2. Durable Subscription

In the `javax.jms` JMS API, an application can use:

```java
Connection connection = factory.createConnection();
connection.setClientID("audit-service");
Session session = connection.createSession(
    false, Session.CLIENT_ACKNOWLEDGE);
Topic topic = session.createTopic("orders.events");
MessageConsumer subscriber =
    session.createDurableSubscriber(topic, "audit-v1");
```

With the unshared JMS 1.1 API, subscription identity is typically determined by the pair **`clientID` + `subscriptionName`**. After registration, the consumer may close while the broker retains the durable subscription and its backlog per configuration. When reconnecting with **the same identity**, the application resumes consuming unacknowledged matching messages.

Critical boundaries:

- **The subscription must be created before events are published.** Creating a durable subscription after an event does not turn a topic into a historical archive readable backward from the start.
- **Keep the identity unchanged.** Changing `clientID` or `subscriptionName` creates/targets a different identity; old backlog does not migrate automatically.
- **Durable does not mean non-expiring.** Messages still obey TTL, selectors, expiry, DLQs, quotas, and administrative policies.
- **Once acknowledged, messages are no longer pending on that subscription.** Durable is not a mode that archives all events indefinitely for arbitrary replay.
- **Unsubscribing is a separate operation.** `session.unsubscribe("audit-v1")` can delete the subscription's state/backlog when eligible; calling `consumer.close()` alone does not cancel a durable subscription.

**Business example:** Audit Service must survive a 10-minute rolling deployment. Create `audit-v1` prior to deployment, keep identity stable across restarts, and ensure sufficient capacity for the backlog. This covers **consumer offline intervals**; to survive **broker crashes**, you must also verify delivery mode and persistence.

### 3.3. Shared Durable and Consumer Count

JMS 2.0/Jakarta Messaging and supporting clients/brokers can provide **shared durable subscriptions**: multiple consumers share one subscription, and each message in the subscription is normally delivered to **one consumer on success**, barring redeliveries. **Two durable subscriptions with different identities** on the same topic remain **two independent receive branches**, each with its own backlog.

Do not infer event copy count from consumer count. In particular, **ActiveMQ Classic 5.x with JMS 1.1 APIs** must not be assumed to support shared durable merely because a newer Jakarta/JMS library compiles the method. Check the client, broker, and API explicitly before designing horizontal scaling.

## 4. `PERSISTENT` vs. `NON_PERSISTENT`: Per-Send Property

JMS defines two `DeliveryMode` values:

```java
import javax.jms.DeliveryMode;

producer.setDeliveryMode(DeliveryMode.PERSISTENT);     // 2
producer.send(persistentMessage);

producer.setDeliveryMode(DeliveryMode.NON_PERSISTENT); // 1
producer.send(nonPersistentMessage);
```

This is a property of **each message sent via the producer**, not a durability flag on a queue/topic. `MessageProducer` defaults to **`PERSISTENT`** in JMS, yet production code should set it explicitly when the choice carries business significance.

| Aspect | `PERSISTENT` | `NON_PERSISTENT` |
|---|---|---|
| Purpose | Requests stronger provider guarantees against message loss on broker failure. | Allows the provider to optimize by not requiring equivalent recovery guarantees. |
| While broker is running | Can deliver messages to eligible consumers/queues/subscriptions. | Can also deliver, including to durable subscriptions holding backlog. |
| After broker crash/restart | Expects recovery of *unprocessed* messages when broker persistence, storage, and config are sound. | **Cannot rely on survival** across broker failures; provider may drop messages. |
| Does the mode itself help offline topic subscribers? | **No:** requires an existing durable subscription. | **No:** also requires an appropriate subscription to retain while offline. |
| Does it guarantee business exactly-once? | No. ACKs, transactions, retries, and idempotency are still required. | No. |
| Does it guarantee infinite retention? | No: TTL, expiry, DLQs, quotas, purges, and policies still apply. | No. |

**Subtlety:** JMS specifies how the provider treats delivery modes; actual durability depends on the broker having **real persistence configured** (e.g., Classic KahaDB/JDBC, Artemis journal), storage health, HA config, and infrastructure limits. A broker with persistence disabled, failing disks, or admin purges cannot be fixed by the client passing `PERSISTENT`.

### 4.1. Persistent Does Not Mean "Processed"

Consider queue `payments.commands`:

1. Producer sends a message with `PERSISTENT`.
2. Broker persists/routes the message per policy.
3. Consumer receives it and records payment results in the database.
4. Consumer crashes **before** ACK/commit.
5. Broker can redeliver the same message once another consumer connects.

Persistent messages protect **incomplete inputs** across certain failures, but do not provide exactly-once guarantees for external side effects outside JMS. Payment consumers must use an idempotency key, such as `paymentRequestId`, to avoid charging twice.

### 4.2. ACK and Transactions Are Another Axis

| Mechanism | Question answered |
|---|---|
| `DeliveryMode.PERSISTENT` | How does the broker/provider protect messages *before failures*? |
| Durable subscription | When a topic consumer is offline, is this receive branch still represented? |
| `CLIENT_ACKNOWLEDGE` | When does the receiver acknowledge consumed messages in the JMS session? |
| Transacted session / `commit()` | When are JMS operations inside the transaction accepted as complete? |
| Retry/redelivery/DLQ | How are failed deliveries and poison messages handled? |

Specifically, `CLIENT_ACKNOWLEDGE` in JMS can acknowledge **all messages already consumed in the same session** up to the `acknowledge()` call. An acknowledged message leaves the pending backlog regardless of whether it was sent persistent or belonged to a durable subscription.

## 5. State Matrix: Consumer Offline vs. Broker Restart

Assume the message was accepted by the broker, is **unacknowledged**, has not expired, was not purged, and has no special policies. Distinguish **consumer offline while broker stays alive** from **broker crashes and restarts**.

| Destination and subscriber | Delivery mode | Consumer offline, broker running | Broker crashes/restarts before consume |
|---|---|---|---|
| Queue with valid state/binding | `PERSISTENT` | Message normally waits on the queue. | Recoverable with proper persistence/store and config; the queue itself must also exist/recover. |
| Queue with valid state/binding | `NON_PERSISTENT` | May wait in memory or active broker mechanism. | **No JMS guarantee** the message survives. |
| Topic, **non-durable** subscription offline | `PERSISTENT` | Subscriber misses events published while unregistered. | No dedicated backlog to recover for that subscriber. |
| Topic, **non-durable** subscription offline | `NON_PERSISTENT` | Also misses events. | No dedicated backlog. |
| Topic, **pre-existing durable subscription**, offline | `PERSISTENT` | Broker retains matching messages in the subscription's backlog. | Expected to recover when subscription metadata, persistent store, and config are proper. |
| Topic, **pre-existing durable subscription**, offline | `NON_PERSISTENT` | Broker **may** retain messages for the subscriber while running. | **Not guaranteed to recover** messages after broker failure. |

Two important observations:

- **Durable subscription + NON_PERSISTENT** is not an "invalid" combination. A running broker can still retain and later deliver the message. However, you cannot rely on it if the broker dies.
- **Non-durable subscription + PERSISTENT** is also valid: online consumers receive messages, yet if the subscription was absent at publish time, persistent messages do not replay to a new consumer.

In specific broker versions, a **graceful restart** can behave differently from an abrupt crash: some `NON_PERSISTENT` messages may reappear after restart due to implementation details, yet that is not a durability contract applications can rely upon. Never conclude `NON_PERSISTENT` is safe across failures from one clean restart test.

## 6. Counterintuitive Cases Worth Remembering

### Case A — Durable Queue but Non-Persistent Messages

An Artemis queue has a durable binding, the producer sends `NON_PERSISTENT`, and no consumer connects for 5 minutes. While the broker stays up, messages can wait for a consumer. If the broker crashes, **the queue binding may survive restart while the messages are lost**. Checking "the queue still exists" does not prove "the jobs were preserved".

### Case B — Persistent Message but Non-Durable Topic Subscriber

A publisher sends `OrderCreated` as `PERSISTENT` to `orders.events` at 14:00. A dashboard subscriber starts at 14:01 using `createConsumer(topic)`. It will normally **not** receive the 14:00 event: no subscription branch existed at publish time to keep a copy for the dashboard.

### Case C — Durable Subscription but Non-Persistent Publish

Audit has durable subscription `audit-v1` registered since morning. A `NON_PERSISTENT` `OrderCreated` event arrives while Audit is offline. Because the broker remains up, it can deliver the event when Audit returns. If the broker lost power beforehand, there is **no guarantee** this event recovers.

### Case D — All Three Conditions Met, Yet Message Is Gone from Queue

Destination and subscription recover and the message was sent `PERSISTENT`, yet it had a 30-second TTL while the consumer was offline for 10 minutes. It may expire per policy, move to expiry/DLQ, or be discarded; do not diagnose this as "persistence failed" before checking `JMSExpiration` and broker policies.

### Case E — Already ACKed, Restart Does Not Bring Messages Back

A persistent message in a durable subscription was received and **validly committed/ACKed** before restart. When the broker comes back up, there is no reason to redeliver a completed message merely because the subscription is durable. Durability does not mean archiving already-consumed history.

## 7. Hands-On Java/JMS: Verifying All Three Axes on ActiveMQ Classic

This experiment uses a **standalone ActiveMQ Classic** broker with OpenWire at `tcp://127.0.0.1:61616`, persistence active, and a Java client permitted to create/send/receive on two dedicated lab destinations:

- Queue `lab.durability.commands`: verifies queue message retention with no consumer; compares both delivery modes.
- Topic `lab.durability.events`: compares a **durable audit subscription** and a **non-durable live subscriber** receiving the same event stream.

The program has five independent run modes. To verify topic offline retention, **register the durable subscription first**, stop the client process, and then publish events. There is no need to keep the Audit consumer running continuously.

### 7.1. Maven Dependency and API

The code below uses `javax.jms` with ActiveMQ Classic 5.x. A minimal `pom.xml` can be:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.activemq</groupId>
    <artifactId>durability-axis-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>11</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>activemq-client</artifactId>
            <version>5.18.4</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.11.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.2.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

`5.18.4` is an illustrative version to reproduce the lab, not a claim that it is the latest or recommended production version. For **Artemis** or clients using `jakarta.jms`, choose the matching compatible dependency and packages rather than mixing `javax.jms` and `jakarta.jms` in the same program.

Create `src/main/java/lab/DurabilityAxisLab.java`:

```java
package lab;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.Destination;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import javax.jms.Topic;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class DurabilityAxisLab {
    private static final String QUEUE = "lab.durability.commands";
    private static final String TOPIC = "lab.durability.events";

    // Keep both values stable across runs.
    private static final String CLIENT_ID = "lab-audit-client-006";
    private static final String SUB_NAME = "audit-v1";

    private DurabilityAxisLab() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Choose register-audit | publish | drain-queue "
                + "| drain-audit | listen-live");
        }
        switch (args[0]) {
            case "register-audit":
                registerDurableAudit();
                break;
            case "publish":
                publishToQueueAndTopic();
                break;
            case "drain-queue":
                receive(false, false);
                break;
            case "drain-audit":
                receive(true, true);
                break;
            case "listen-live":
                receive(true, false);
                break;
            default:
                throw new IllegalArgumentException("Invalid mode");
        }
    }

    private static Connection newConnection(boolean durable)
            throws JMSException {
        String url = System.getenv("ACTIVEMQ_BROKER_URL");
        if (url == null || url.trim().isEmpty()) {
            url = "tcp://127.0.0.1:61616";
        }
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        Connection connection = factory.createConnection();
        if (durable) {
            // Must be set before createSession()/start().
            connection.setClientID(CLIENT_ID);
        }
        return connection;
    }

    private static void registerDurableAudit() throws JMSException {
        Connection connection = newConnection(true);
        try {
            Session session = connection.createSession(
                    false, Session.CLIENT_ACKNOWLEDGE);
            try {
                Topic topic = session.createTopic(TOPIC);
                MessageConsumer subscriber =
                        session.createDurableSubscriber(topic, SUB_NAME);
                subscriber.close();
                System.out.println(
                    "REGISTERED durable subscription: " + CLIENT_ID
                    + " / " + SUB_NAME);
                // Do not unsubscribe: broker retains the subscription.
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void publishToQueueAndTopic() throws JMSException {
        Connection connection = newConnection(false);
        try {
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue queue = session.createQueue(QUEUE);
                Topic topic = session.createTopic(TOPIC);
                publishPair(session, queue, "COMMAND");
                publishPair(session, topic, "EVENT");
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void publishPair(
            Session session, Destination destination, String label)
            throws JMSException {
        MessageProducer producer = session.createProducer(destination);
        try {
            sendWithMode(
                session, producer, label, DeliveryMode.PERSISTENT);
            sendWithMode(
                session, producer, label, DeliveryMode.NON_PERSISTENT);
        } finally {
            producer.close();
        }
    }

    private static void sendWithMode(
            Session session, MessageProducer producer,
            String label, int mode) throws JMSException {
        producer.setDeliveryMode(mode);
        String modeName = mode == DeliveryMode.PERSISTENT
                ? "PERSISTENT" : "NON_PERSISTENT";
        TextMessage message = session.createTextMessage(
                label + " / " + modeName);
        message.setStringProperty("lab", "durability-006");
        producer.send(message);
        System.out.println("SENT " + label + ": " + modeName);
    }

    private static void receive(
            boolean topicDestination, boolean durable) throws JMSException {
        Connection connection = newConnection(durable);
        try {
            Session session = connection.createSession(
                    false, Session.CLIENT_ACKNOWLEDGE);
            try {
                MessageConsumer consumer;
                if (!topicDestination) {
                    consumer = session.createConsumer(
                        session.createQueue(QUEUE));
                } else if (durable) {
                    consumer = session.createDurableSubscriber(
                        session.createTopic(TOPIC), SUB_NAME);
                } else {
                    consumer = session.createConsumer(
                        session.createTopic(TOPIC));
                }

                try {
                    connection.start();
                    System.out.println("LISTENING "
                        + (topicDestination ? TOPIC : QUEUE)
                        + (durable ? " (durable)" : ""));

                    // listen-live waits for publisher running in another terminal.
                    long firstTimeoutMs =
                            (topicDestination && !durable) ? 30000 : 3000;
                    for (int i = 0; i < 10; i++) {
                        Message message = consumer.receive(
                            i == 0 ? firstTimeoutMs : 1500);
                        if (message == null) {
                            break;
                        }
                        String body = message instanceof TextMessage
                                ? ((TextMessage) message).getText()
                                : "<not TextMessage>";
                        String mode = message.getJMSDeliveryMode()
                                == DeliveryMode.PERSISTENT
                                ? "PERSISTENT" : "NON_PERSISTENT";
                        System.out.println("RECEIVED " + mode
                                + " | " + body
                                + " | redelivered="
                                + message.getJMSRedelivered());

                        // ACK only after demo processing succeeds.
                        message.acknowledge();
                        System.out.println("ACKED");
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

The example intentionally uses **one consumer per session** and calls `acknowledge()` after each successful print for clarity. In real applications, calling `acknowledge()` under `CLIENT_ACKNOWLEDGE` can acknowledge other messages previously consumed in the same session.

### 7.2. Scenario 1: Offline Consumer, Broker Still Running

Open a terminal in the Maven project directory. The sample commands below quote `-D` options so they work in PowerShell as well as Bash.

**Step 1 — create durable identity before sending events:**

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.DurabilityAxisLab" "-Dexec.args=register-audit"
```

When the command exits, the Audit consumer is **offline**, yet durable subscription `lab-audit-client-006 / audit-v1` remains maintained by the broker if broker config and permissions allow.

**Step 2 — send both modes to the queue and topic while no receivers are active:**

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.DurabilityAxisLab" "-Dexec.args=publish"
```

The producer sends **four messages**:

| Destination | Message | Delivery mode |
|---|---|---|
| Queue `lab.durability.commands` | `COMMAND / PERSISTENT` | `PERSISTENT` |
| Queue `lab.durability.commands` | `COMMAND / NON_PERSISTENT` | `NON_PERSISTENT` |
| Topic `lab.durability.events` | `EVENT / PERSISTENT` | `PERSISTENT` |
| Topic `lab.durability.events` | `EVENT / NON_PERSISTENT` | `NON_PERSISTENT` |

**Step 3 — drain the queue backlog and durable subscription backlog:**

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.DurabilityAxisLab" "-Dexec.args=drain-queue"
mvn -q compile exec:java "-Dexec.mainClass=lab.DurabilityAxisLab" "-Dexec.args=drain-audit"
```

While the broker continues running normally, you will typically observe **two messages on the queue** and **two topic copies for durable Audit**. `NON_PERSISTENT` may remain retained while the consumer is offline as long as the broker has not failed; this does **not** make it persistent. Once received/ACKed, those messages are no longer pending for a restart experiment; publish a fresh batch to test again.

Expected output looks like:

```text
REGISTERED durable subscription: lab-audit-client-006 / audit-v1
SENT COMMAND: PERSISTENT
SENT COMMAND: NON_PERSISTENT
SENT EVENT: PERSISTENT
SENT EVENT: NON_PERSISTENT
RECEIVED PERSISTENT | COMMAND / PERSISTENT | redelivered=false
ACKED
RECEIVED NON_PERSISTENT | COMMAND / NON_PERSISTENT | redelivered=false
ACKED
RECEIVED PERSISTENT | EVENT / PERSISTENT | redelivered=false
ACKED
RECEIVED NON_PERSISTENT | EVENT / NON_PERSISTENT | redelivered=false
ACKED
```

Order or the `JMSRedelivered` flag can vary due to broker/prefetch/retries, especially if stale messages remain on the queue. This is **illustrative output**, not mandatory across every environment.

### 7.3. Scenario 2: Non-Durable Listener Online vs. Offline

To observe a non-durable subscription, open terminal A and run:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.DurabilityAxisLab" "-Dexec.args=listen-live"
```

Within the 30-second first-receive window, use terminal B to run `publish`. The online listener can receive two events. After `listen-live` exits, publish another batch while no `listen-live` instance is running; then start `listen-live` again **without publishing anything new**. The new subscriber will normally not receive events published while it was offline, even though that batch contained a `PERSISTENT` event.

**Observe carefully:** Independently of the dashboard, durable subscription `audit-v1` **can continue accumulating backlog** from those `publish` runs. If you run `drain-audit` after multiple batches, you will see events that the non-durable listener did not see. This is the exact behavior to verify, not a broker duplication bug.

### 7.4. Scenario 3: Broker Restart and the Meaning of Persistent

Run on a **dedicated lab broker** with persistence active and sufficient disk space:

1. Ensure durable subscription `audit-v1` exists before sending events.
2. Run `publish`, **without** running `drain-audit` or `drain-queue` yet.
3. Stop the broker via a clean shutdown; wait for the store to close and restart using **the same broker/data directory**.
4. Run `drain-queue` and `drain-audit`, comparing delivery modes, timestamps, and backlogs.
5. Compare with queue/subscription state in console/JMX if observability tools are available.

If persistence is configured properly and no expiry or purge occurred, unacknowledged `PERSISTENT` messages must be protected/recovered according to provider guarantees. For `NON_PERSISTENT`, **do not claim they definitely survive or definitely vanish** on restart: clean-shutdown behavior does not represent all failure modes. Do not deliberately cut power or `kill -9` a broker serving another system's data just to induce message loss.

One successful restart test only verifies the path under **those exact test conditions**. Evaluating reliability under power loss, full disks, journal corruption, or failover requires dedicated fault testing and operational validation.

## 8. Choosing Configuration by Business Requirement

There is no single "turn durable on everywhere" setting that automatically delivers maximum reliability. Every mechanism brings storage, backlog, operational, and complexity costs.

| Requirement | Destination/topology | Subscription | Delivery mode and handling |
|---|---|---|---|
| Payment queue must survive offline workers and broker restarts | Managed queue/binding with proper persistent storage. | Do not use topic subscriptions for a normal queue flow. | `PERSISTENT`, ACK/commit after processing, idempotency on `paymentRequestId`. |
| Audit must receive every `OrderCreated` across redeployments | Topic routed to an Audit branch existing prior to publish. | **Durable subscription** with stable client ID/name and sufficient backlog capacity. | `PERSISTENT`, broker persistence, deduplication, and TTL/retention management. |
| Real-time dashboard needs data only while screen is open | Topic/address active while viewers are present. | **Non-durable subscription**. | `NON_PERSISTENT` acceptable if sample loss is tolerated; decide per SLA. |
| Multiple Audit instances process in parallel, yet each event is handled once in business terms | One Audit backlog stream. | **Shared durable subscription** if supported by API/broker, or a broker-routed work queue. | `PERSISTENT`, idempotency, ACK/transaction, retry/DLQ. |
| Both Billing and Search need the same event | Topic/multicast address routing to two branches. | **Two independent subscriptions**, one identity per service. | `PERSISTENT` if each service must recover from failure; each ACKs independently. |
| High-speed telemetry tolerates dropping samples on broker failure | Queue/topic with clear lifecycle and appropriate quotas. | Based on reader presence needs. | `NON_PERSISTENT` acceptable, preventing unbounded backlog. |

From this table follows a design rule: first determine **for whom receipt rights must be preserved**, then determine **which failure modes each message must survive**. Only then choose topology, subscription, and delivery mode.

### 8.1. Four Conditions Often Required Together for Failure Recovery

For a topic event to remain receivable by Audit after a broker failure, treat it as a chain of conditions:

1. **The subscription was created before publish**, with a stable identity and never unsubscribed.
2. **The message was sent with `PERSISTENT`**, and accepted by the provider per the corresponding send/transaction semantics.
3. **The broker has persistence operating properly**, recovering store data and subscription metadata; Artemis has the proper queue binding.
4. **The message has not expired, been ACKed, purged, or handled by another policy** by the time consumption occurs.

If any single condition is unmet, an operator cannot conclude the broker "lost persistent messages" simply because Audit did not see an event.

### 8.2. Distinguishing Durability from Availability

**Durability** asks whether state is saved/recoverable; **availability** asks whether the broker/client can operate and respond on time. A broker storing persistent messages on disk while stopped is temporarily **unavailable**. HA/failover, replication, networking, and client reconnect are related concerns not solved by `DeliveryMode.PERSISTENT` alone.

At the same time, **durability is not exactly-once processing**: the broker can redeliver persistent messages when ACKs are lost. Implementers must combine transactions, idempotency keys, and DLQ monitoring proportional to business risk.

## 9. Tracking Actual State on Classic and Artemis

When investigating a specific message, capture at minimum:

| Subject | Data to inspect | Conclusion to draw |
|---|---|---|
| **Producer/message** | Destination, `JMSMessageID`, `JMSDeliveryMode`, `JMSExpiration`, send timestamp, transaction commit. | Where was it sent, was it accepted, does it have a TTL? |
| **Queue/destination** | Destination exists, pending count, enqueue/dequeue, in-flight/delivering count. | Is there unprocessed backlog or only messages currently held by consumers? |
| **Topic subscription** | Durable/non-durable, client ID/name, selector, active/inactive, pending count. | Did the right receive branch exist before the event was published? |
| **Persistence** | Broker persistence enabled, store path, disk/journal state, flush/IO errors. | Were conditions met to recover the message after failure? |
| **Consumer** | Connection state, ACK/commit, redelivery count, exception logs. | Was the message processed successfully, awaiting ACK, or redelivered? |
| **Expiry/DLQ** | TTL, expiry/dead-letter policy, count of redirected messages. | Was the message moved or expired rather than lost randomly? |

**Classic:** Use console/JMX and logs to inspect queues/topics, active or inactive durable subscribers, the persistent store, and destination policies. Enqueue, dequeue, dispatch, and pending metrics are available per version. Never rely solely on "consumer count = 0": an **existing, inactive** durable subscription can still hold backlog.

**Artemis:** Inspect **address**, **routing type**, **queue binding**, **durable** flag, **auto-delete**, consumer count, message count, and delivering count. On a multicast topic, Audit's backlog lives in **Audit's subscription queue**, not in a single "shared topic queue". Two queues on the same address can have different pending counts because each consumer group ACKs independently.

Some UIs show "delivering" messages separately from "pending". Do not add or subtract metrics blindly without knowing the broker version's exact definitions and how prefetch/transactions affect counts.

### 9.1. Troubleshooting Sequence When Messages Disappear After Restart

```mermaid
flowchart TD
    A["Consumer sees no messages after restart"] --> B{"Right destination / queue binding?"}
    B -->|"No"| B1["Check address, routing, queue name, config"]
    B -->|"Yes"| C{"Topic and consumer offline at publish?"}
    C -->|"Yes"| D{"Did durable subscription already exist?"}
    D -->|"No"| D1["No backlog existed for this subscriber"]
    D -->|"Yes"| E["Check selector, identity, expiry"]
    C -->|"No / Queue"| E
    E --> F{"Message ACKed, TTL expired, DLQed, or purged?"}
    F -->|"Yes"| F1["Explained by message lifecycle"]
    F -->|"No"| G{"DeliveryMode is PERSISTENT?"}
    G -->|"No"| G1["No survival guarantee across broker failure"]
    G -->|"Yes"| H["Check persistence enabled, store, IO errors, transactions, and HA"]
```

This troubleshooting flow intentionally **does not start by tweaking journal settings**. Rule out missing subscriptions, wrong routing, or normal message lifecycle termination first; those are far more often the true root cause behind mistaken persistence complaints.

## 10. Common Misconceptions in Design Reviews

### “The producer sets `PERSISTENT`, so every service will get the event after reconnecting.”

**False.** Persistent protects **messages routed to an appropriate storage location**; it does not create backlog for new subscribers or offline non-durable subscribers. For Audit to receive events while offline, create a durable subscription before publishing and maintain its identity.

### “The queue has the durable flag, so every message in the queue is safe across restarts.”

**False.** A durable queue/binding belongs to topology. `NON_PERSISTENT` messages do not carry the same recovery guarantee; even `PERSISTENT` messages may already be ACKed, expired, or purged. Verify delivery mode, broker persistence, and data lifecycle independently.

### “A durable topic subscriber must keep a Java consumer online at all times.”

**False.** The purpose of a durable subscription is to **maintain registration state while the consumer is offline**. The client must register beforehand; while offline, backlog can be retained per broker rules. Keeping consumers online continuously serves availability/throughput goals, not the definition of durable subscriptions.

### “Setting TTL to 0 means messages live forever.”

**False.** A TTL of 0 in JMS normally means no producer-specified expiration timestamp; it **does not disable** storage policies, quotas, manual deletion, DLQ, store failures, unsubscribing, or acknowledgment.

### “There are two consumers, so every event is definitely delivered twice.”

**False.** Two consumers on the same queue compete; two consumers sharing a **shared subscription** also split one stream; only two **independent subscriptions** on a topic receive separate copies. The relationship between consumers and subscriptions matters more than connection count.

### “Calling `send()` means the broker saved the message forever.”

**False.** The producer might be inside an **uncommitted JMS transaction**; additionally, async sends, persistent storage, and failover semantics vary by provider/config. Even after send completes, TTL, ACKs, and admin policies still govern message retention.

## 11. Timeline for Incident Analysis

Suppose Audit requires zero missed events across both consumer offline intervals and broker restarts:

| Timestamp | Event | What state matters? |
|---|---|---|
| 08:00 | Audit creates durable subscription `audit-v1` on the topic. | Broker records subscription identity and may create the corresponding queue binding. |
| 08:05 | Audit stops its process to deploy a new version. | **Consumer offline**, yet durable subscription remains alive. |
| 08:07 | Order Service publishes `M1` `PERSISTENT`, `M2` `NON_PERSISTENT`. | Both can enter the subscription's backlog while the broker is running. |
| 08:08 | Broker crashes before Audit consumes. | Only `M1` is expected to recover per persistent guarantees, given sound store/config. |
| 08:10 | Broker recovers, Audit reconnects with same client ID/name. | Inspect recovered subscription, backlog, TTL, and received messages. |
| 08:11 | Audit processes `M1`, writes to DB, then crashes before ACK. | `M1` may **redeliver**; idempotency is required. |
| 08:12 | Audit reconnects, processes/ACKs validly. | Completed message leaves pending state; subscription continues to exist. |

**Decision takeaways:**

- If business events **must never be lost**, choose durable subscriptions + persistent delivery + appropriate persistence/HA and recovery for unprocessable messages.
- If another service needs only real-time data, it can use a non-durable subscription and accept that events sent while offline are not redelivered.
- If retention requires **re-reading already-ACKed historical events by offset**, standard JMS durable subscriptions do not fit; design a dedicated event store/streaming layer or replay mechanism.

## 12. Applied Exercises

**Exercise 1 — Classifying Three Attributes**

A design states: "The Artemis queue is set durable; the producer uses `NON_PERSISTENT`; the consumer receives with `AUTO_ACKNOWLEDGE`." Identify which axis each attribute belongs to and what happens if the broker fails before the consumer receives the message.

**Suggested answer:** Durable queue belongs to **destination/topology**; `NON_PERSISTENT` belongs to **message delivery mode**; `AUTO_ACKNOWLEDGE` belongs to **consumption acknowledgment**. If the broker fails before receipt, the queue binding may recover, but `NON_PERSISTENT` messages have no recovery guarantee. The ACK mode has not taken effect yet because the consumer never received the message.

**Exercise 2 — Missed Order Events**

Notification Service only calls `session.createConsumer(topic)` after startup. During a 20-minute deployment, the producer sent 500 `PERSISTENT` events. After restart, the service only receives new events. Did the broker violate JMS durability?

**Suggested answer:** There is no evidence of a broker bug. Notification uses a **non-durable subscription** and had no receive branch holding backlog during those 20 minutes; persistent messages do not auto-create subscriptions. If events during downtime must be received, a durable subscription must be registered prior to stopping.

**Exercise 3 — Changing Client ID During Upgrade**

Audit was using `clientID=orders-audit-v1` and `subscriptionName=audit`. After deployment, the new configuration uses `clientID=orders-audit-v2` with the same subscription name. Audit does not receive the old backlog. Explain why.

**Suggested answer:** Subscription identity changed; the broker treats the new identity pair as a different stream. Keep ID/name stable to resume the backlog; if changing intentionally, execute a cutover plan and clean up the old state rather than assuming the broker transfers backlogs across identities.

**Exercise 4 — Persistent Messages Gone After Restart**

Broker persistence is enabled, `PERSISTENT` messages reached a durable subscription, yet the consumer finds none after a two-hour outage. Propose at least three causes other than disk failure.

**Suggested answer:** (1) Messages had a short TTL and expired; (2) the subscription was `unsubscribe`d, deleted, or recreated under a different identity; (3) messages were already ACKed/committed before the outage; (4) selectors/routing excluded those messages from this branch; (5) admin purge/expiry/DLQ policies took effect. Check concrete evidence rather than assuming persistence failed.

**Exercise 5 — Shared Durable Across Multiple Instances**

Three Audit instances want to scale throughput while recording each event once in business terms. If three separate durable subscriptions are created, each with a different identity, what happens?

**Suggested answer:** Each subscription can receive a copy, resulting in **three writes** without duplicate controls. Use one shared receive stream (a shared durable subscription when supported by broker/client, or a properly routed queue), combined with idempotency and ACKs/transactions.

## 13. Summary

**Destination durability** describes the lifecycle of a **destination/queue binding**; **subscription durability** describes the persistence of **topic event-receipt rights while a consumer is offline**; **message persistence** describes the broker/provider's protection of **message content across failures**. The three axes work together but do not replace one another.

With ActiveMQ Classic, check queue/topic lifecycle policies, the persistence adapter, and durable subscriber identity. With ActiveMQ Artemis, trace from address/routing type to **durable queue bindings** and auto-create/auto-delete policies, then verify delivery mode. In both, verify **where messages were routed, whether they were ACKed/expired, and how the broker persists data** before concluding a message was genuinely lost.

For business flows that must recover from both consumer downtime **and** broker failures: create the right destination/subscription **before publish time**, send `PERSISTENT` messages, enable proper persistence, keep identity stable, and handle redelivery with idempotency. Reliable design comes from this combination of conditions, not a single "durable" toggle.
