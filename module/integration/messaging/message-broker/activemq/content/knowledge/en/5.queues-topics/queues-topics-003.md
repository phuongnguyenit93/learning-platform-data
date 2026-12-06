# Non-Durable Subscriptions and Offline Consumer Behavior

## 1. Core Rule: A Non-Durable Subscriber Receives Only While the Subscription Is Active

In the JMS **publish/subscribe** model, a **non-durable subscription** on a **topic** is intended for message streams that an application only needs while actively participating. The broker is not obligated to retain messages published while that subscription **did not exist** to replay upon a later connection.

Suppose a system broadcasts real-time vehicle positions:

- 10:00:00 — monitoring application A opens a non-durable subscription on the topic **fleet.positions**.
- 10:00:01 — producer sends position **P1**; A can receive P1.
- 10:00:02 — A closes its consumer and disconnects; A's subscription ends.
- 10:00:03 — producer sends **P2**, while A no longer has an active subscription.
- 10:00:04 — A reconnects and creates a **new non-durable subscription**.
- 10:00:05 — producer sends **P3**; A can receive P3.

**A does not receive a replay of P2 merely because it previously subscribed to the same topic name.** This is an essential behavior in the **Queues and Topics** section for ActiveMQ Classic/Artemis. Using the same topic name across connections does not turn a non-durable subscription into one with history.

> **Important scope:** The rule applies to the **specific subscriber**. If B remained subscribed to the topic when P2 was sent, B can still receive P2. The message does not necessarily "disappear from the entire broker"; it simply is not saved to deliver to A after A re-subscribes.

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant T as Topic broker
    participant A as Subscriber A
    participant B as Subscriber B

    A->>T: Subscribe non-durable
    B->>T: Subscribe non-durable
    P->>T: Publish P1
    T-->>A: P1
    T-->>B: P1
    A->>T: Close consumer / disconnect
    P->>T: Publish P2
    T-->>B: P2
    Note over A,T: A has no subscription to receive P2
    A->>T: Re-subscribe (new subscription)
    P->>T: Publish P3
    T-->>A: P3
    T-->>B: P3
~~~

**A successful producer send does not prove every interested consumer received the message.** Producer-side success confirms the send operation under the JMS/broker contract; it does not promise that any subscriber is active or that every subscriber completed business processing.

## 2. "Offline" Must Be Defined Precisely

Not every situation where an application **has not yet processed** a message means its non-durable subscription has ended.

| State of application A | Does the subscription still exist? | What can happen to new messages? |
| --- | --- | --- |
| A has never created a consumer on the topic | No | No copy is reserved for A to receive later |
| A created a consumer and is receiving normally | Yes | Matching messages can be dispatched/buffered for A |
| A keeps the connection and consumer open but processes slowly | Usually yes | Messages can wait in the subscription's buffer/queue, subject to resource limits and broker policies |
| A calls **consumer.close()**, or closes the session/context/connection | The corresponding non-durable subscription ends once the broker processes the close | Messages published after that point are not kept for A |
| Network drops abruptly before the broker detects it | Transitional state, uncertain | Some messages may be in-flight or routed before the broker cleans up the subscription; do not rely on them for replay |
| A reconnects and calls **createConsumer(topic)** | A new subscription | Receives eligible messages from when the new subscription is established; does not automatically get old subscription history |
| Broker restart invalidates old non-durable connections | Old subscription no longer exists | Reconnecting clients must re-subscribe; no catch-up guarantee for the offline window |

The timestamps for **closing TCP on the client**, **the broker detecting a dead connection**, **consumer registration at the broker**, and **the application calling receive()** can differ. Therefore, do not write overly simplistic rules like "the exact millisecond the process loses network, P2 is guaranteed deleted immediately." What the model guarantees is: **a non-durable subscription provides no mechanism to retain messages published while the subscription is inactive and replay them after recreation**.

### Difference Between "Not Yet Processed" and "No Subscription"

When A is subscribed but its processing callback stalls, the broker may hold messages in the buffer or queue associated with the subscription. Having an active subscription allows messages to be delivered and potentially redelivered per acknowledgment rules. Conversely, when A closes a non-durable consumer, **that subscription's eligibility to receive messages ends**; a new message published then does not enter a backlog for A.

This is also why you cannot conclude "the topic lost messages" solely because a consumer received fewer events than the producer sent: you must inspect **subscription active intervals**, selectors, TTL, connectivity, ACKs, and broker health.

## 3. Behavior by Publish Timing and Number of Subscribers

Consider topic **orders.events** with two independent non-durable subscribers A and B.

| Time | A | B | Published message | Expected outcome |
| --- | --- | --- | --- | --- |
| t0 | Not subscribed | Not subscribed | M0 | No copy stored for A/B |
| t1 | Online | Online | M1 | Both A and B can receive a delivery |
| t2 | Offline, subscription ended | Online | M2 | B still receives; A does not receive a replay of M2 |
| t3 | Re-subscribed | Online | M3 | Both A and B receive M3 |
| t4 | Offline | Offline | M4 | No non-durable subscriber to deliver to |
| t5 | A re-subscribes | Offline | Nothing published | A does not automatically receive M4 |

In a standard JMS topic, two independent subscriptions are **two receivers**: M1 is delivered to both A and B, not winner-take-all per message. A topic may also have **durable subscriptions** alongside non-durable ones; M2 can be retained for a pre-registered durable subscriber even though A missed it.

### PERSISTENT Does Not Make a Non-Durable Subscription Durable

Configuring the producer with **DeliveryMode.PERSISTENT** does not instruct the broker to store messages for anyone who might subscribe in the future. Delivery mode specifies the durability of deliveries that the broker **is responsible for keeping** given the existing destination and subscription types. When A has no non-durable subscription at send time, no commitment is created to retain a copy for A.

Likewise, increasing **message TTL**, expanding journal size, or enabling persistence does not create a "topic history" for new non-durable consumers. If A must catch up on messages sent while offline, use a backlog-retaining design such as a **durable subscription** or an appropriate event store/replay mechanism.

### Subscription Selectors Affect What Is Received

A consumer created with a selector, such as **eventType = 'OrderPlaced'**, receives only messages matching the selector. An **OrderCancelled** message will not reach that consumer even while its subscription is active. When investigating data gaps, distinguish **offline**, **filtered out by selector**, **expired by TTL**, and **dispatched but not yet processed**.

## 4. How ActiveMQ Classic and Artemis Implement Non-Durable Topics

Both products provide the JMS API for **Topic** and **MessageConsumer**, though internal routing representations differ slightly.

| Aspect | ActiveMQ Classic | ActiveMQ Artemis |
| --- | --- | --- |
| Java-side concept | **Topic** and non-durable **MessageConsumer** | **Topic** and non-durable **JMSConsumer/MessageConsumer** |
| Delivery path | Broker dispatches messages to active subscriptions/consumers | A JMS topic typically maps to a **MULTICAST address** and associated **subscription queues** |
| Upon subscribing | Consumer becomes a topic receiver | Broker/client creates a subscription binding, typically with a non-durable queue for the subscriber |
| Upon closing subscription | Broker stops delivering and retains no new backlog for that consumer | The non-durable subscription queue is released/deleted according to lifecycle and corresponding policies |
| Upon opening a new consumer | Does not automatically recover missed messages | A new non-durable subscription/queue is created; old backlog is not replayed |
| Configuration to inspect | Topic policies, prefetch, advisories, plugins, or **retroactive consumer** if enabled | **MULTICAST** routing type, auto-create/auto-delete, permissions to create non-durable queues, and address policies |

In Artemis, distinguish **the address still existing** from **the subscription queue still existing**. A topic address can exist for years; that does not mean every disconnected client has a durable queue underneath. Even if a non-durable queue remains briefly visible due to delayed-delete policies, **do not rely on it** to guarantee history for a fresh subscription.

### Illustrative Artemis Routing Configuration

If an Artemis broker disables address auto-creation, an administrator can declare a **MULTICAST address** in the **addresses** section of **broker.xml**:

~~~xml
<address name="lab.events.nonDurable">
    <multicast/>
</address>
~~~

This is a **snippet inside an existing addresses configuration**, not a standalone `broker.xml` file. **Do not create a single static queue** under the address and treat it as every client's non-durable subscription: a static queue can turn consumers into competing receivers or unintentionally retain backlog with a lifecycle different from a JMS topic.

If the broker enforces role-based permissions, an illustrative policy in **security-settings** can grant the application rights to publish and create/consume non-durable subscription queues:

~~~xml
<security-setting match="lab.events.nonDurable">
    <permission type="send" roles="topic_publisher"/>
    <permission type="consume" roles="topic_subscriber"/>
    <permission type="createNonDurableQueue" roles="topic_subscriber"/>
    <permission type="deleteNonDurableQueue" roles="topic_subscriber"/>
</security-setting>
~~~

The **roles** must actually be assigned to users in the instance's security configuration. Merge XML snippets into the proper existing elements, account for any other active `security-setting` blocks, and verify settings on your deployed release. If you are only testing a local broker with default auto-create settings, editing `broker.xml` is not strictly required.

**ActiveMQ Classic** has extensions such as **retroactive consumer** and recovery policies that let new subscribers receive some prior messages under specific configurations. That is **not default JMS non-durable behavior**. If old messages appear after reconnecting, check whether such features, plugins, or custom retained/replay mechanisms are enabled; do not extrapolate a specially configured broker's behavior as a general ActiveMQ rule.

## 5. Java/JMS Experiment: Two Subscribers, One Goes Offline

The following experiment runs on **ActiveMQ Artemis** using **Jakarta Messaging (jakarta.jms)**. One producer sends four messages **M1–M4**:

- M1: A and B are online, **both receive**.
- M2: A has closed its consumer, B remains online, **only B receives**.
- A re-subscribes: calls **receive** before sending the next message to confirm **it does not catch up on M2**.
- M3: A and B are online, **both receive**.
- M4: both A and B have closed their consumers; a new subscriber created afterward **does not receive M4**.

To avoid accidentally reading messages from other runs on the same topic, the sample sets a UUID **labRun** property on every message and uses a matching JMS selector. The sample deliberately uses **PERSISTENT** to prove that this delivery mode still creates no backlog for an offline non-durable consumer.

### Setup

JDK 17+, Maven, and a running Artemis broker are required. In this example:

- **BROKER_URL** is the URL to Artemis's JMS port, defaulting to **tcp://127.0.0.1:61616** when running a single broker.
- If running Classic and Artemis side by side with Artemis exposed on host port **61617**, set **BROKER_URL=tcp://127.0.0.1:61617**.
- **BROKER_USER** and **BROKER_PASSWORD** are actual Artemis credentials; the user needs **send**, **consume**, and non-durable subscription queue creation permissions when the broker restricts access.
- Topic name **lab.events.nonDurable**; if the broker disables address auto-creation, configure MULTICAST as in Section 4.

Minimal Maven **pom.xml** example (versions are only for reproducing the sample; in real projects check broker/client compatibility for your release):

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.messaging</groupId>
    <artifactId>topic-nondurable-lab</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.42.0</version>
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
~~~

Create **src/main/java/NonDurableTopicLab.java**:

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
import jakarta.jms.Topic;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Objects;
import java.util.UUID;

public final class NonDurableTopicLab {

    public static void main(String[] args) throws Exception {
        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = Objects.requireNonNull(
                System.getenv("BROKER_USER"), "Missing BROKER_USER");
        String password = Objects.requireNonNull(
                System.getenv("BROKER_PASSWORD"), "Missing BROKER_PASSWORD");

        String runId = UUID.randomUUID().toString();
        // UUID contains only digits, letters, and hyphens: safe in this selector literal.
        String selector = "labRun = '" + runId + "'";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        try (JMSContext publisher = factory.createContext(
                user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
            Topic topic = publisher.createTopic("lab.events.nonDurable");

            // B remains online across M1, M2, and M3.
            try (JMSContext subscriberB = factory.createContext(
                    user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
                JMSConsumer b = subscriberB.createConsumer(topic, selector);

                // A is online when M1 is published.
                try (JMSContext subscriberA1 = factory.createContext(
                        user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
                    JMSConsumer a1 =
                            subscriberA1.createConsumer(topic, selector);

                    publish(publisher, topic, runId, "M1");
                    expect(a1, "M1", "A");
                    expect(b, "M1", "B");
                } // Closing A1 ends A's non-durable subscription.

                // A is offline. B still has an active subscription.
                publish(publisher, topic, runId, "M2");
                expect(b, "M2", "B");

                // Recreate consumer A => new subscription.
                try (JMSContext subscriberA2 = factory.createContext(
                        user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
                    JMSConsumer a2 =
                            subscriberA2.createConsumer(topic, selector);
                    expectNone(a2, "M2", "A reconnect");

                    publish(publisher, topic, runId, "M3");
                    expect(a2, "M3", "A reconnect");
                    expect(b, "M3", "B");
                }
            } // Now both A and B are offline.

            // No subscription for this run is active.
            publish(publisher, topic, runId, "M4");

            try (JMSContext subscriberA3 = factory.createContext(
                    user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
                JMSConsumer a3 =
                        subscriberA3.createConsumer(topic, selector);
                expectNone(a3, "M4", "A after both offline");
            }
        }

        System.out.println("PASS: non-durable subscription does not replay"
                + " messages missed while offline");
    }

    private static void publish(
            JMSContext publisher, Topic topic, String runId, String payload)
            throws JMSException {
        TextMessage message = publisher.createTextMessage(payload);
        message.setStringProperty("labRun", runId);
        publisher.createProducer()
                .setDeliveryMode(DeliveryMode.PERSISTENT)
                .send(topic, message);
        System.out.println("PUBLISH " + payload);
    }

    private static void expect(
            JMSConsumer consumer, String expected, String subscriber)
            throws JMSException {
        Message message = consumer.receive(5000);
        if (!(message instanceof TextMessage)) {
            throw new IllegalStateException(
                    subscriber + " did not receive " + expected);
        }
        String actual = ((TextMessage) message).getText();
        if (!expected.equals(actual)) {
            throw new IllegalStateException(
                    subscriber + " expected " + expected + " but got " + actual);
        }
        System.out.println(subscriber + " RECEIVED " + actual);
    }

    private static void expectNone(
            JMSConsumer consumer, String missed, String subscriber) {
        Message unexpected = consumer.receive(1500);
        if (unexpected != null) {
            throw new IllegalStateException(
                    subscriber + " unexpectedly received a message"
                    + " after reconnect; expected to miss " + missed);
        }
        System.out.println(subscriber + " MISSED " + missed + " (expected)");
    }
}
~~~

How to run in **PowerShell**, using the password configured on your broker:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61617"
$env:BROKER_USER = "artemis_app"
$env:BROKER_PASSWORD = "<your-artemis-password>"

mvn -q compile exec:java "-Dexec.mainClass=NonDurableTopicLab"
~~~

If Artemis listens on host port 61616, adjust **BROKER_URL** accordingly. In PowerShell, do not copy literal **<your-artemis-password>** as the real password. When running Maven with this command, the Java process inherits environment variables from that terminal; a Docker Compose **.env** file is not automatically loaded into the Maven process.

### Reading the Output

Valid output (the order of **PUBLISH/RECEIVED** lines follows program flow):

~~~text
PUBLISH M1
A RECEIVED M1
B RECEIVED M1
PUBLISH M2
B RECEIVED M2
A reconnect MISSED M2 (expected)
PUBLISH M3
A reconnect RECEIVED M3
B RECEIVED M3
PUBLISH M4
A after both offline MISSED M4 (expected)
PASS: non-durable subscription does not replay messages missed while offline
~~~

If **A reconnect** receives M2, do not immediately conclude that standard JMS automatically retains messages for non-durable subscribers. Check whether a **durable subscription**, a **retroactive/recovery** plugin, a persistently configured subscription queue, a wrong selector/endpoint, or an unclosed previous subscriber session was involved. If A fails to receive M1/M3 while online, check subscription queue creation permissions, **MULTICAST** routing, selector, connection state, and broker logs.

The test uses **AUTO_ACKNOWLEDGE** and **synchronous receive()** because the focus is **subscription presence at publish time**. It does not simulate database transactions or guarantee end-to-end exactly-once delivery.

## 6. Applying the Same Behavior in ActiveMQ Classic

ActiveMQ Classic supports the same JMS non-durable topic model, though the client API/package may differ from Artemis. With Classic clients using **javax.jms**, creating a non-durable consumer uses **Session.createConsumer(topic)** or **Session.createConsumer(topic, selector)** without registering a **clientID + durable subscription name**.

Condensed Classic example:

~~~java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Session;
import javax.jms.TextMessage;
import javax.jms.Topic;
import org.apache.activemq.ActiveMQConnectionFactory;

// Place inside a method that throws Exception.
// Load user/password/url from app configuration, do not hardcode.
ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
Connection publisherConnection = factory.createConnection(user, password);
Connection subscriberConnection = factory.createConnection(user, password);

try {
    Session publisherSession = publisherConnection.createSession(
            false, Session.AUTO_ACKNOWLEDGE);
    Session subscriberSession = subscriberConnection.createSession(
            false, Session.AUTO_ACKNOWLEDGE);

    Topic topic = publisherSession.createTopic("lab.events.nonDurable");
    MessageProducer producer = publisherSession.createProducer(topic);
    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

    MessageConsumer subscriber = subscriberSession.createConsumer(topic);
    subscriberConnection.start();
    publisherConnection.start();

    producer.send(publisherSession.createTextMessage("ONLINE"));
    TextMessage online = (TextMessage) subscriber.receive(5000);
    if (online == null) {
        throw new IllegalStateException("Expected ONLINE");
    }
    System.out.println("Received: " + online.getText());

    subscriber.close(); // Ends the current non-durable subscription.
    producer.send(publisherSession.createTextMessage("OFFLINE"));

    MessageConsumer freshSubscriber = subscriberSession.createConsumer(topic);
    if (freshSubscriber.receive(1500) != null) {
        throw new IllegalStateException("Unexpected offline replay");
    }
    producer.send(publisherSession.createTextMessage("AFTER_RECONNECT"));
    TextMessage after = (TextMessage) freshSubscriber.receive(5000);
    if (after == null) {
        throw new IllegalStateException("Expected AFTER_RECONNECT");
    }
    System.out.println("Received: " + after.getText());

    freshSubscriber.close();
    producer.close();
    subscriberSession.close();
    publisherSession.close();
} finally {
    subscriberConnection.close();
    publisherConnection.close();
}
~~~

Use the **org.apache.activemq:activemq-client** dependency compatible with your running Classic release. This is a **sample logic snippet** to place inside a Java method with **user/password** variables and proper exception handling; the Artemis example in Section 5 is a full standalone program. Do not mix the **javax.jms** package from the Classic example with **jakarta.jms** from Artemis in the same Java file. Different Classic branches/releases have different client variants and JMS API support levels; pick the dependency matching your actual release.

The commonality is not the factory class name, but the behavior: **createConsumer** creates an active non-durable subscription; **close** terminates it; calling **createConsumer** again does not ask the broker to return messages published during the gap.

## 7. What Happens to Messages Dispatched but Not Yet ACKed?

Do not conflate two questions:

1. **Did the broker have an active subscription to route the message at publish time?**
2. **Was that routed message successfully ACKed/committed?**

The first question determines whether the message could be delivered to A under the active subscription. The second determines whether the broker can redeliver an already-delivered message **while the subscription and processing session remain eligible**.

For example, A creates a non-durable consumer and receives P1 using **SESSION_TRANSACTED**:

~~~java
try (JMSContext context = factory.createContext(
        user, password, JMSContext.SESSION_TRANSACTED)) {
    Topic topic = context.createTopic("lab.events.nonDurable");
    JMSConsumer consumer = context.createConsumer(topic);

    Message message = consumer.receive(5000);
    if (message != null) {
        try {
            handleBusinessLogic(message); // Application function
            context.commit();             // ACKs receives in the JMS transaction
        } catch (Exception error) {
            context.rollback();           // Can be redelivered per policy
            throw error;
        }
    }
}
~~~

This snippet illustrates **processing/commit ordering**, assuming **factory**, **user**, **password**, and **handleBusinessLogic** are provided. If you roll back while the consumer/session is still active, the message can be redelivered per policy. However, if the client or broker terminates **the entire non-durable subscription**, the application must not assume unACKed messages remain available for a newly created subscription. This is an important reliability boundary: non-durable fits data where omissions are tolerable, not workflows where every event must be processed.

### Commonly Misunderstood Cases

- **AUTO_ACKNOWLEDGE:** once a listener returns normally or a synchronous receive call finishes per JMS rules, the provider may treat the message as ACKed; do not offload side effects to a background thread and return from the callback prematurely.
- **CLIENT_ACKNOWLEDGE:** the application calls **acknowledge()**; in JMS, this call can ACK all messages consumed within the same session. It does **not** make the subscriber durable.
- **SESSION_TRANSACTED:** **commit()** confirms receives in the transaction; **rollback()** enables redelivery while a suitable subscription still exists. A JMS transaction does not automatically cover an external database.
- **JMSRedelivered/JMSXDeliveryCount:** helps inspect redeliveries when supported by the provider, but is not proof that the broker retains messages after a non-durable subscription has ended.
- **DLQ:** a message that is delivered and repeatedly fails may be governed by redelivery/DLQ policies; a message missed because **no non-durable subscription existed at publish time** usually cannot be "recovered from the DLQ" simply by reconnecting.

## 8. One Subscriber Offline vs. All Subscribers Offline

If two consumers A and B subscribe to the same topic using **two independent non-durable subscriptions**, each consumer has its own delivery path. B, remaining online, can receive M2 while A is offline. When A returns, A does not inherit B's backlog.

~~~mermaid
flowchart TD
    P[Producer publishes M2] --> T[Topic]
    T --> SA{Is Subscription A active?}
    T --> SB{Is Subscription B active?}
    SA -- No --> MISS[A misses M2]
    SB -- Yes --> DELIVER[B receives M2]
    MISS --> NEW[A re-subscribes]
    NEW --> FUTURE[A receives only new matching messages]
~~~

### Shared Non-Durable Subscriptions Are a Different Case

JMS includes the concept of a **shared non-durable subscription**: multiple consumers share **one logical subscription** rather than each consumer receiving its own delivery stream. In that case:

- If A closes while **B is still consuming from the same shared subscription**, the subscription remains active; messages can continue being delivered through B.
- If **the last consumer** of the shared non-durable subscription closes and the subscription terminates, messages published afterward are not accumulated to replay on a new connection.
- Consumers sharing a subscription normally **split work** within that subscription; not every consumer receives a copy of every message.

Across Classic and Artemis, **shared subscription support and APIs depend on the JMS/client and broker versions**. When studying offline behavior, verify whether you are using **one dedicated subscription per client** or **multiple clients sharing one subscription**, otherwise received message counts will be misleading.

## 9. When Should You Switch to a Durable Subscription or Another Design?

**Non-durable** works well when message value decays quickly and the application remains correct even if some updates are skipped—for example, live metrics dashboards, online presence, or continuous location feeds. On reconnect, the application can call an API to fetch the **latest snapshot** and resume receiving live events.

If every event must be processed, the choice changes:

| Requirement | Non-durable topic | Better choice |
| --- | --- | --- |
| Live updates only; missing updates while offline is fine | Suitable | Keep non-durable + fetch snapshot on reconnect |
| Each service must receive every event even across maintenance downtime | Not suitable | **Durable topic subscription** with a stable identity |
| Each job should go to only one worker in a pool | Not the right model | **Queue** with competing consumers |
| Must replay from arbitrary dates/offsets or rebuild state | Does not meet need | Event log / event store with retention and replay |
| Each service must process completely without duplicate side effects | Not sufficient | Durable subscription/queue + database-level idempotency |
| Need only current state after reconnect | Can be used | Snapshot from source of truth + non-durable live updates |

A properly registered JMS **durable subscription** can retain messages published while a subscriber is temporarily disconnected, subject to TTL, storage, quotas, broker policies, and subscription existence. Yet **durable** still does not mean exactly-once business processing: consumers must handle redelivery, transactions, and idempotency.

Brief comparison with **Jakarta JMS**: when durability is required, the application creates a **durable consumer** with a stable subscription name (and client identity per JMS/provider rules), rather than simply calling **createConsumer(topic)** again:

~~~java
JMSContext context = factory.createContext(
        user, password, JMSContext.AUTO_ACKNOWLEDGE);
context.setClientID("inventory-service-01"); // Before creating consumer/starting
Topic topic = context.createTopic("orders.events");
JMSConsumer consumer =
        context.createDurableConsumer(topic, "inventory-orders-v1");
~~~

This is an **API illustration**, not complete code for durable subscription lifecycle management. You must stably manage **clientID**, **subscriptionName**, permissions to create durable queues, and unsubscribe lifecycles per broker rules; for unshared durable subscriptions, do not let multiple concurrent clients use the same identity in a conflicting manner. Non-durable subscriptions do not persist any such identity merely by reusing a topic name.

### "Snapshot + Live" Design to Avoid Startup Gaps

If an application needs **current state** and then tracks live updates, handle the race between taking the snapshot and subscribing:

1. Register the live subscription.
2. Fetch a snapshot tagged with a **version/timestamp** from the canonical data source.
3. Apply events with versions newer than the snapshot via buffering/reconciliation.
4. If missing versions or connection loss are detected, re-fetch the snapshot.

Simply **fetching the snapshot first and subscribing afterward** can miss an update occurring between the two steps. Conversely, subscribing first and fetching the snapshot without version reconciliation can apply older events over a newer snapshot. For critical data requiring every state change, durable subscriptions or offset-based logs remain easier to verify.

## 10. Diagnosing "Producer Sent 100 Messages, Consumer Received 73"

A log reading **producer sent=100** and **subscriber received=73** is not enough to conclude ActiveMQ has a bug. Check in order:

1. **Actual online intervals:** when the broker registered the consumer/connection, close times, restarts, and network drops.
2. **Subscription type:** non-durable, durable, shared non-durable, or queue; also check how many consumers are receiving.
3. **Destination and selector:** same topic/address/routing type? How many messages did the selector filter out? Did the publisher send to the wrong topic?
4. **ACK mode and callback errors:** are messages stuck in-flight, rolled back/recovered, or did the listener throw an exception or close its context early?
5. **TTL/expiration:** did messages expire before dispatch/receipt?
6. **Special policies:** Artemis auto-create/auto-delete, Classic retroactive/recovery, quotas, paging/prefetch, broker restarts.
7. **Per-eventId evidence:** producer logs `eventId`, timestamp, and JMS destination; subscriber logs `eventId` on receipt and after processing completes.

| Symptom | Likely explanation | Investigation direction |
| --- | --- | --- |
| Consumer starts after producer and misses old messages | Expected non-durable behavior | Send a new event after the consumer subscribes |
| B gets M2, offline A misses it; after reconnect A still lacks M2 | Expected independent subscription behavior | Confirm A closed its subscription before M2 |
| A appears "online" but does not call `receive()` | Possible processing stall or prefetch, not necessarily offline | Check connection, subscription queue, in-flight count, and exceptions |
| Old messages appear after reconnect | May be using durable, a shared subscription with remaining consumers, retroactive/recovery, or an unclosed previous session | Check subscription type and configuration |
| Producer uses PERSISTENT yet subscriber still misses events | PERSISTENT does not create offline backlog for non-durable | Correlate publish/subscribe timelines |
| Broker queue size is 0 yet app is missing events | No backlog kept for offline non-durable | Reconcile `eventId` against event store/outbox, not queue size |
| Only certain event types are missing | Selector, routing, or schema filter | Compare properties, selector, and actual topic |

**Broker observation:** ActiveMQ Artemis can show MULTICAST addresses and subscription queues; ActiveMQ Classic exposes topic/consumer statistics. Key metrics are **active consumer/subscription count**, **enqueue/dispatch**, **in-flight**, **redelivery**, **expiry**, and connection status. Different releases expose different metric names. Notably, **queue depth = 0** on a destroyed non-durable subscription does not imply all earlier messages were processed by the consumer.

### Limits of DLQ When No Subscriber Existed

A DLQ typically handles messages that **had a delivery path but repeatedly failed processing** (per policy), not a default archive of every event published to a topic when no one was subscribed. Without a durable subscription or an active consumer/archive service receiving the events, there is usually no copy for A to find in the DLQ. Replay requires an **independent historical source** or durable registration prior to event emission.

## 11. Extended Labs and Verification Questions

### Lab A — Reverse Startup Order

Run the publisher before creating a consumer, publish **BEFORE_SUBSCRIBE**, then create a non-durable consumer. Verify `receive` times out. Publish **AFTER_SUBSCRIBE** while the consumer is open; verify only the later event arrives. Repeat with both **DeliveryMode.PERSISTENT** and **NON_PERSISTENT** to explain why delivery mode creates no offline backlog in either case.

### Lab B — Ensure "Only A Is Offline"

Keep B online, close A, publish 10 events, and count how many B receives. Reopen A and publish 3 new events; verify A receives only the 3 events sent after re-subscribing. Avoid using two **shared** consumers in this exercise, as the objective is comparing **two independent subscriptions**.

### Lab C — Distinguish Offline from Slow Processing

Keep the consumer connected and subscription active while deliberately slowing the processing callback. Observe pending/in-flight message counts (if exposed by the broker). Then close the subscription completely and publish new events. Explain why the two states have different consequences. Do not run unbounded tests that fill broker memory/disk.

### Lab D — Choose the Right Mechanism for Business Needs

A system has three consumers: a temperature dashboard (can tolerate missing old readings), an invoicing service (cannot miss events), and a daily report aggregator (needs historical replay). Choose individually for each consumer among **non-durable topic**, **durable topic subscription**, **queue**, or **event log**; explain retention, offline recovery, and duplicate handling.

### Key Takeaways to Verify

- **A non-durable subscription does not retain messages published while that subscription is inactive.**
- **Two independent online non-durable subscriptions can both receive the same topic event; one offline subscriber does not block the other.**
- **PERSISTENT, long TTLs, or a pre-existing topic address do not automatically provide history to a new subscriber.**
- **ACK, rollback, and redelivery apply to messages that already had a subscription to deliver to; they do not replace durable subscriptions.**
- **If missing events is unacceptable, design for backlog retention or replayability and handle side effects idempotently.**

The core lesson is determining **whether the subscription existed at publish time**. From that boundary, you can accurately predict consumer disconnect behavior, choose between non-durable and durable, and avoid treating a successful JMS send as a guarantee that all subscribers received everything.
