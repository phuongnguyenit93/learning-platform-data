# Testing Queue, Topic, and Durable Subscription Delivery

> **Chapter:** Testing  
> **Scope:** JMS integration testing with **ActiveMQ Classic** and **Artemis** across three delivery contracts: point-to-point queue, publish/subscribe topic, and durable subscription. Focuses on verifying **who receives messages, how messages are retained while a subscriber is offline, how ACK/rollback affects delivery, and what resources tests must clean up**.

A unit test calling a `processOrder()` method directly does not prove that a producer sent to the right queue, that topic subscribers received copies, or that a durable subscriber retrieved messages published while offline. These behaviors depend on the JMS provider and running broker; **integration tests with a real broker** are required to verify routing, delivery, and subscription lifecycles.

Three contracts to verify:

| Destination type | Delivery contract | When consumer/subscriber is inactive | What the test must prove |
|---|---|---|---|
| **Queue** | Each message is delivered to one consumer among competing consumers. | Messages wait in the queue per retention/delivery mode and broker policy. | Send -> receive exact payload; do not assume every consumer gets the same message. |
| **Non-durable topic** | Each subscriber active at publish time receives a copy. | Inactive subscribers normally miss messages. | Create subscribers before publishing; verify all active subscribers receive copies. |
| **Durable topic subscription** | A subscription with a durable identity receives matching messages. | The broker retains matching messages while the durable subscriber is offline, per persistence/retention policy. | Create subscription -> close consumer/connection -> publish persistent message -> reconnect with same client ID and subscription name -> receive the message. |

**Do not use a single test to prove all three contracts.** Queues, topics, and durable subscriptions have different routing/lifecycles; tests must create the right consumer type and position it at the right moment relative to publishing.

## 1. Lifecycle Model Under Test

```mermaid
flowchart TD
    P["Producer publishes"] --> Q{"Destination type"}
    Q -->|"Queue"| Q1["Queue holds message"]
    Q1 --> Q2["One competing consumer receives"]
    Q2 --> Q3["ACK / commit"]
    Q -->|"Topic"| T1["Fan-out to active subscribers"]
    T1 --> T2["Each active subscriber receives a copy"]
    Q -->|"Durable topic"| D1["Registered durable subscription"]
    D1 --> D2{"Subscriber online?"}
    D2 -->|"Yes"| D3["Deliver message"]
    D2 -->|"No"| D4["Retain matching message"]
    D4 --> D5["Reconnect with same clientID + subscriptionName"]
    D5 --> D3
```

A queue typically has at least two separate state sets to observe:

1. **Pending messages:** messages held by the broker that have not yet been successfully delivered to a consumer.
2. **Delivering messages:** messages dispatched by the broker, awaiting consumer acknowledgment. Messages can still be redelivered if the session rolls back, the consumer dies, or the connection drops before ACK is recorded.

Therefore:

\[
\text{Outstanding} \approx \text{Pending} + \text{Delivering}
\]

This sum **applies only when the two metrics represent disjoint sets**. Some UIs/adapters report queue size already including part of the other state; read the attribute semantics for your broker version before adding. Do not mechanically add `QueueSize + InFlightCount` if the exporter's `QueueSize` already counts in-flight messages.

### 1.1. Critical Timing Points

For a non-durable topic, subscribers must be created **before the producer publishes**. If you publish first and create the subscriber afterward, older messages are not a backlog that a new non-durable subscriber is entitled to receive.

For a durable subscription, the reverse sequence is intentional:

1. Create the durable subscription with a fixed `clientID` and `subscriptionName`.
2. Close the consumer and connection/context so the subscription enters the offline state.
3. Have the producer send **persistent messages** to the topic.
4. Create a new connection/context with the **same `clientID`** and reopen the **same subscription name**.
5. Receive the retained messages, acknowledge them, and unsubscribe when the test finishes.

If a test merely creates a durable consumer and publishes while it is online, that test **has not proved the ability to retain messages while a subscriber is offline**.

### 1.2. A Queue Is Not a Topic with One Subscriber

A queue can have multiple competing consumers. Each message is delivered to one consumer at a time; upon rollback or connection loss before ACK, it can be redelivered. A multicast topic can create one delivery per **subscription**. A durable subscription is a topic subscription with an identity and offline message retention state.

When testing a queue, do not assert that consumer A and consumer B both receive the same message. When testing topic fan-out, create both A and B before publishing and assert that **both** receive their copies.

## 2. Preparing a Dedicated Integration-Test Broker

Primary examples use **Java 17, Jakarta JMS 3.x, JUnit 5, and Artemis 2.38.0**. The broker must be started separately in CI or a local test profile—never use a production broker. Examples use `tcp://127.0.0.1:61616`; substitute your test environment's endpoint.

### 2.1. Maven Dependencies

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.activemq</groupId>
    <artifactId>queue-topic-integration-tests</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.10.5</junit.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.38.0</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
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
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
        </plugins>
    </build>
</project>
```

This is a standalone test project, not a dependency list to paste verbatim into a Spring Boot application. If the application uses Spring Boot, prefer Boot's BOM to manage compatible JUnit/Artemis client versions rather than pinning overlapping versions.

### 2.2. Broker Configuration for Test Destinations

With Artemis, put the policy under `address-settings` in the **test broker's** `broker.xml`:

```xml
<address-setting match="it.#">
    <auto-create-addresses>true</auto-create-addresses>
    <auto-create-queues>true</auto-create-queues>
</address-setting>
```

This snippet lets tests dynamically create destinations prefixed with `it.`; it is a convenience for **isolated environments**. Production should provision destinations through controlled configuration/administration rather than enabling broad auto-create just to make tests easier to run. With Classic, dynamic destinations may be created upon client access depending on broker policy; still verify permissions and cleanup.

### 2.3. Environment Variables

```text
ARTEMIS_URL=tcp://127.0.0.1:61616
ARTEMIS_USER=integration-test
ARTEMIS_PASSWORD=<secret-from-test-environment>
```

Create an account with only the required permissions on the `it.#` namespace; do not embed passwords in source code or logs. If the broker permits anonymous access in a lab, user/password can be omitted per provider config. Tests must **wait for the broker to be ready** before running the test class; an open TCP port alone does not prove address/queue policies and authentication are ready.

## 3. JMS Connection Fixture for Artemis

Use one factory per test class, but have each test create its own context to isolate sessions/consumers. `JMSContext` is a JMS 2.0/Jakarta JMS API; it is not Java-type compatible with legacy Classic clients implementing `javax.jms`.

```java
package lab.activemq;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.JMSContext;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

final class JmsTestSupport {
    private static final String DEFAULT_URL =
            "tcp://127.0.0.1:61616";

    private static final ConnectionFactory CONNECTION_FACTORY =
            new ActiveMQConnectionFactory(
                    System.getenv().getOrDefault(
                            "ARTEMIS_URL", DEFAULT_URL));

    private JmsTestSupport() {}

    static JMSContext context(int sessionMode) {
        String user = System.getenv("ARTEMIS_USER");
        String password = System.getenv("ARTEMIS_PASSWORD");
        return CONNECTION_FACTORY.createContext(
                user, password, sessionMode);
    }
}
```

`ConnectionFactory` serves as the provider entry point. `JMSContext` must be closed after each test; never share one context/session across parallel tests because JMS sessions are not thread-safe. The test suite should use uniquely prefixed queue/topic names and avoid reading/deleting destinations outside the test namespace.

## 4. Testing Queues: Send Once, Receive Once

For point-to-point tests, use `TemporaryQueue` so the test automatically cleans up the destination when the owning connection closes. The test verifies:

- A consumer is created on the queue.
- The producer sends a payload.
- The consumer receives the right message.
- After the message is ACKed via `AUTO_ACKNOWLEDGE`, the consumer does not receive the same message again.

```java
package lab.activemq;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.TemporaryQueue;
import jakarta.jms.TextMessage;
import org.junit.jupiter.api.Test;

class QueueTopicIntegrationTest {
    @Test
    void queueDeliversMessageToConsumer() throws Exception {
        try (JMSContext context =
                     JmsTestSupport.context(JMSContext.AUTO_ACKNOWLEDGE)) {
            TemporaryQueue queue = context.createTemporaryQueue();
            try (JMSConsumer consumer = context.createConsumer(queue)) {
                context.createProducer()
                        .setDeliveryMode(DeliveryMode.NON_PERSISTENT)
                        .send(queue, "ORDER|Q-101");

                Message received = consumer.receive(3_000);
                assertNotNull(received, "Queue did not deliver the message");
                assertEquals("ORDER|Q-101",
                        ((TextMessage) received).getText());

                assertNull(consumer.receive(250),
                        "ACKed message must not be delivered again");
            }
        }
    }
}
```

This is a baseline test; it can live in a JUnit 5 integration test class. `TemporaryQueue` is good for isolating routing, not for proving persistence across broker restarts. If you need to test a **persistent queue** or recovery after restart, use a dedicated provisioned named durable queue, send `PERSISTENT`, stop/start the test broker per scenario, and re-verify message state.

### 4.1. Testing Multiple Competing Consumers

For a queue with two consumers, a proper test asserts that **the total set of received messages has no losses or duplicates**; do not assert each consumer gets exactly half because prefetch/dispatch policies can distribute unevenly.

A stable approach is to send N messages with unique IDs, receive a total of N messages across the two consumers, collect IDs into a set, and assert:

- The number of unique IDs equals N.
- Every expected ID appears.
- No unexpected IDs outside the sent set appear.

If you want to test fairness, that is a separate test requiring control over prefetch, consumer lifetimes, message count, and provider policies. Do not turn even distribution into a portable JMS assumption.

## 5. Testing Topics: Fan-Out to Active Subscribers

Create both subscribers before publishing. Use `TemporaryTopic` so the broker cleans up the temporary topic when the context closes:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.TemporaryTopic;
import jakarta.jms.TextMessage;
import org.junit.jupiter.api.Test;

class TopicFanOutIntegrationTest {
    @Test
    void activeSubscribersEachReceivePublishedMessage()
            throws Exception {
        try (JMSContext context =
                     JmsTestSupport.context(JMSContext.AUTO_ACKNOWLEDGE)) {
            TemporaryTopic topic = context.createTemporaryTopic();

            try (JMSConsumer billing = context.createConsumer(topic);
                 JMSConsumer analytics = context.createConsumer(topic)) {
                context.createProducer().send(topic, "PAYMENT|P-501");

                TextMessage billingCopy =
                        (TextMessage) billing.receive(3_000);
                TextMessage analyticsCopy =
                        (TextMessage) analytics.receive(3_000);

                assertNotNull(billingCopy,
                        "Billing subscriber did not receive message");
                assertNotNull(analyticsCopy,
                        "Analytics subscriber did not receive message");
                assertEquals("PAYMENT|P-501", billingCopy.getText());
                assertEquals("PAYMENT|P-501", analyticsCopy.getText());
            }
        }
    }
}
```

The two consumers here are two distinct topic subscribers, so both receive the same payload. If the destination were changed to a queue, this test would fail: queues distribute messages across consumers rather than fanning out to each one.

### 5.1. Testing Offline Subscribers on Non-Durable Topics

A non-durable topic retains no backlog for a non-existent/offline subscriber. Control tests must use a **named topic** (provisioned or auto-created in the test broker), because a `TemporaryTopic` is deleted when its owning connection closes:

1. Create a named topic and a non-durable consumer, then close the consumer/context.
2. Use another publisher context to send an event while no subscriber is active.
3. Create a new non-durable consumer on the **same named topic**.
4. Verify the new consumer does not receive the old event within a bounded timeout.

This is the expected behavior of a non-durable subscription. Do not use this test to claim the broker lost messages; the producer published to a topic without any durable subscription required to hold messages for offline subscribers.

## 6. Testing Durable Subscriptions: Publishing While the Subscriber Is Offline

This is the most important test in this guide. It must completely close the context that registered the subscription before publishing. Generate a unique `clientID` and `subscriptionName` per run so you do not collide with leftover subscriptions from earlier tests.

```java
package lab.activemq;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
import jakarta.jms.Topic;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class DurableSubscriptionIntegrationTest {
    @Test
    void durableSubscriptionReceivesMessagePublishedWhileOffline()
            throws Exception {
        String topicName = "it.durable." + UUID.randomUUID();
        String clientId = "it-client-" + UUID.randomUUID();
        String subscriptionName = "orders-subscription";

        // Phase 1: register durable subscription then disconnect subscriber.
        try (JMSContext registration =
                     JmsTestSupport.context(JMSContext.AUTO_ACKNOWLEDGE)) {
            registration.setClientID(clientId);
            Topic topic = registration.createTopic(topicName);
            try (JMSConsumer ignored =
                         registration.createDurableConsumer(
                                 topic, subscriptionName)) {
                // Create subscription. Do not publish while consumer is online.
            }
        }

        // Phase 2: subscriber offline; producer sends persistent message.
        try (JMSContext publisher =
                     JmsTestSupport.context(JMSContext.AUTO_ACKNOWLEDGE)) {
            Topic topic = publisher.createTopic(topicName);
            publisher.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(topic, "OFFLINE-EVENT|D-101");
        }

        // Phase 3: reconnect with exact same clientID + subscription name.
        try (JMSContext resumed =
                     JmsTestSupport.context(JMSContext.AUTO_ACKNOWLEDGE)) {
            resumed.setClientID(clientId);
            Topic topic = resumed.createTopic(topicName);
            try {
                try (JMSConsumer durable =
                             resumed.createDurableConsumer(
                                     topic, subscriptionName)) {
                    Message received = durable.receive(5_000);
                    assertNotNull(received,
                            "Durable subscription did not retain offline message");
                    assertEquals("OFFLINE-EVENT|D-101",
                            ((TextMessage) received).getText());
                    assertNull(durable.receive(250),
                            "ACKed message must not be delivered again");
                }
            } finally {
                // Unsubscribe after the consumer is closed.
                resumed.unsubscribe(subscriptionName);
            }
        }
    }
}
```

**Conditions for a meaningful test:**

- `setClientID()` must be called before creating consumers or calling other context APIs on that connection.
- Registration and reconnect phases must use the **same client ID** and **same subscription name**.
- Producer sends while the subscriber is offline and uses `DeliveryMode.PERSISTENT`.
- Do not call `unsubscribe()` in the initial phase; unsubscribing deletes the subscription and its message backlog.
- After receiving, close the consumer and unsubscribe so no durable subscriptions linger in the test broker.

`createTopic()` only creates the client-side destination object; creating the address/queue on the broker depends on auto-create policies or provisioning. If the test times out, verify the broker has the address and durable subscription queue before blaming the JMS client.

### 6.1. Durable Subscription with a Selector

A durable subscription can retain only messages matching a JMS selector. Selectors evaluate **message properties/headers** and do not automatically parse JSON bodies:

```java
String selector = "eventType = 'ORDER'";
JMSConsumer durable = context.createDurableConsumer(
        topic, subscriptionName, selector, false);
```

The producer must create a message and set the property before sending:

```java
jakarta.jms.TextMessage order =
        context.createTextMessage("ORDER|D-102");
order.setStringProperty("eventType", "ORDER");
context.createProducer().send(topic, order);
```

In selector tests, publish two persistent messages while the subscriber is offline:

| Body | Property | Expected upon reconnect |
|---|---|---|
| `ORDER|D-102` | `eventType=ORDER` | Retained and delivered. |
| `INVOICE|D-103` | `eventType=INVOICE` | Excluded by subscription selector. |

You must use the **same selector** when reopening the durable subscription; changing the selector on an existing subscription is typically disallowed if the selector definition differs. To test a new selector, use a new `clientID`/subscription identity or unsubscribe the old subscription first.

### 6.2. Durable Subscription Does Not Guarantee Every Message Is Retained

Messages may not appear upon reconnect if:

- The producer sent non-persistent messages while the durable subscriber was offline.
- The message TTL expired before the subscriber returned.
- The subscription was unsubscribed or deleted by broker policy.
- The broker hit purge/retention limits or exhausted configured storage resources.
- The selector did not match message properties.
- The test accidentally used a different client ID or subscription name.

## 7. Testing Transactions and Redelivery on a Queue

Queue tests also need to prove that unacknowledged messages can be redelivered after rollback. Use `SESSION_TRANSACTED` to control commit/rollback boundaries:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.TemporaryQueue;
import jakarta.jms.TextMessage;
import org.junit.jupiter.api.Test;

class QueueTransactionIntegrationTest {
    @Test
    void rollbackMakesUnacknowledgedMessageAvailableAgain()
            throws Exception {
        try (JMSContext context =
                     JmsTestSupport.context(JMSContext.SESSION_TRANSACTED)) {
            TemporaryQueue queue = context.createTemporaryQueue();
            try (JMSConsumer consumer = context.createConsumer(queue)) {
                context.createProducer().send(queue, "TX|Q-201");
                context.commit(); // Commit send before receive.

                Message first = consumer.receive(3_000);
                assertNotNull(first);
                assertEquals("TX|Q-201",
                        ((TextMessage) first).getText());

                context.rollback(); // First delivery not committed.

                Message redelivered = consumer.receive(3_000);
                assertNotNull(redelivered,
                        "Message must become available again after rollback");
                assertEquals("TX|Q-201",
                        ((TextMessage) redelivered).getText());
                assertTrue(redelivered.getJMSRedelivered(),
                        "Provider must flag redelivery");

                context.commit(); // Acknowledge second receive.
            }
        }
    }
}
```

This tests a **JMS local transaction**; it does not prove a database transaction committed alongside JMS. `JMSRedelivered` is the flag indicating the provider marks the message as previously delivered; if tests use another client/provider, check version-specific semantics. For poison messages and DLQ, add dedicated tests for broker policy, because a single rollback test does not prove max delivery attempts.

### 7.1. Testing Different ACK Modes

Do not use one generic assertion across all acknowledgment modes:

| Mode | When is it acknowledged? | What tests should verify |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | Provider auto-ACKs per synchronous receive or asynchronous listener semantics after callback/receive succeeds. | Message is not redelivered after a successful receive. |
| `CLIENT_ACKNOWLEDGE` | Client calls `message.acknowledge()`; with a JMS Session, ACK can acknowledge previously received messages in that session. | Close session/connection before ACK to observe redelivery; after ACK, no redelivery. |
| `SESSION_TRANSACTED` | `commit()` confirms sends/receives in the transaction; `rollback()` aborts the transaction and may redeliver receives. | Intentionally roll back, receive again, then commit. |

When testing `CLIENT_ACKNOWLEDGE`, do not assume ACK affects only a single message when multiple messages have been received in the same session. To verify exact semantics, create separate sessions/consumers and send distinct message IDs.

## 8. ActiveMQ Classic Compatibility: `javax.jms` and JMS 1.1 Durable Subscribers

The main examples use Artemis Jakarta JMS 2.0 (`jakarta.jms.JMSContext`). ActiveMQ Classic 5.x versions common in legacy systems use **`javax.jms` and JMS 1.1**, so you cannot simply import `JMSContext` from the Artemis example and swap in a Classic `ConnectionFactory`.

In Classic JMS 1.1, durable subscriptions are created using `Connection.setClientID()` and `Session.createDurableSubscriber()`:

```java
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

public final class ClassicDurableSubscriptionProbe {
    private ClassicDurableSubscriptionProbe() {}

    public static void main(String[] args) throws JMSException {
        String brokerUrl = "tcp://127.0.0.1:61616";
        String clientId = "classic-it-client-101";
        String subscriptionName = "orders-durable";
        String topicName = "it.classic.orders";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        // 1. Register durable subscription, then close connection.
        Connection registration = factory.createConnection();
        try {
            registration.setClientID(clientId);
            Session session = registration.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Topic topic = session.createTopic(topicName);
                MessageConsumer durable =
                        session.createDurableSubscriber(
                                topic, subscriptionName);
                durable.close(); // Keep subscription, close consumer.
            } finally {
                session.close();
            }
        } finally {
            registration.close();
        }

        // 2. Publish while durable subscriber is offline.
        Connection publisherConnection = factory.createConnection();
        try {
            Session publisherSession = publisherConnection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Topic topic = publisherSession.createTopic(topicName);
                MessageProducer producer =
                        publisherSession.createProducer(topic);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                    TextMessage message =
                            publisherSession.createTextMessage(
                                    "OFFLINE|CLASSIC-101");
                    producer.send(message);
                } finally {
                    producer.close();
                }
            } finally {
                publisherSession.close();
            }
        } finally {
            publisherConnection.close();
        }

        // 3. Reconnect with same clientID and subscriptionName.
        Connection resumed = factory.createConnection();
        try {
            resumed.setClientID(clientId);
            Session session = resumed.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Topic topic = session.createTopic(topicName);
                MessageConsumer durable =
                        session.createDurableSubscriber(
                                topic, subscriptionName);
                try {
                    resumed.start();
                    Message received = durable.receive(5_000);
                    if (received == null) {
                        throw new AssertionError(
                                "Did not receive persistent offline message");
                    }
                    String body = ((TextMessage) received).getText();
                    if (!"OFFLINE|CLASSIC-101".equals(body)) {
                        throw new AssertionError("Wrong payload: " + body);
                    }
                } finally {
                    durable.close();
                    session.unsubscribe(subscriptionName);
                }
            } finally {
                session.close();
            }
        } finally {
            resumed.close();
        }
    }
}
```

This example uses the Classic `javax.jms` API and intentionally calls `start()` before receiving messages. `setClientID()` must be called before creating any session/consumer on that connection. In production code/test frameworks, use `try/finally` or helpers that close resources in order: consumer -> session -> connection; do not assume all JMS 1.1 objects implement `AutoCloseable`.

**Run Classic tests in a separate project/profile** with `org.apache.activemq:activemq-client` matching the broker. Do not put both `javax.jms` Classic 5.x and `jakarta.jms` Artemis clients in the same test source set and cast between them. Keep the same logical test cases, but compile each suite against its own namespace.

Minimal dependency for a separate Classic JMS 1.1 project:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.18.4</version>
    <scope>test</scope>
</dependency>
```

This version is an example for the Classic 5.x branch using `javax.jms`; when running against other brokers/clients, pick a compatibility-tested release with current security fixes.

## 9. Testing Non-Durable Topics When No Subscriber Exists

To avoid accidentally using a `TemporaryTopic` after its owning connection closes, this test creates a uniquely named **named topic**:

```java
import static org.junit.jupiter.api.Assertions.assertNull;

import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Topic;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class NonDurableTopicOfflineIntegrationTest {
    @Test
    void nonDurableSubscriberDoesNotReceiveOfflinePublication()
            throws Exception {
        String topicName = "it.nondurable." + UUID.randomUUID();

        // Create address/topic in test broker then close subscriber.
        try (JMSContext initial =
                     JmsTestSupport.context(JMSContext.AUTO_ACKNOWLEDGE)) {
            Topic topic = initial.createTopic(topicName);
            try (JMSConsumer ignored = initial.createConsumer(topic)) {
                // Active consumer triggers provider temporary subscription.
            }
        }

        // Publish after no active subscribers remain.
        try (JMSContext publisher =
                     JmsTestSupport.context(JMSContext.AUTO_ACKNOWLEDGE)) {
            Topic topic = publisher.createTopic(topicName);
            publisher.createProducer().send(topic, "MISSED|N-101");
        }

        // New subscriber has no backlog from old non-durable subscription.
        try (JMSContext later =
                     JmsTestSupport.context(JMSContext.AUTO_ACKNOWLEDGE)) {
            Topic topic = later.createTopic(topicName);
            try (JMSConsumer consumer = later.createConsumer(topic)) {
                assertNull(consumer.receive(300),
                        "New non-durable subscriber must not receive offline event");
            }
        }
    }
}
```

This test requires the named topic to persist between contexts. The test broker must provision or allow auto-creation of the address; the test does not use a temporary topic. The first subscriber's temporary subscription queue is deleted when its connection closes, so the publication in phase 2 has no active subscriber to receive it.

## 10. Test Isolation and Subscription/Destination Cleanup

Integration tests commonly fail not because JMS routing is broken, but because of **leftover state from earlier runs**. The following rules keep suites repeatable and parallel-safe:

| Resource | Isolation method | Cleanup |
|---|---|---|
| Temporary queue/topic | Created with a test-dedicated context. | Close the context owning the temporary destination. |
| Named queue | Test namespace prefix plus UUID suffix; or fixed queue provisioned for a sequential suite. | Use management API/admin fixture to delete only the test queue after verifying it is empty. |
| Durable subscription | Unique `clientID` and subscription name per test. | Close consumer, call `unsubscribe(subscriptionName)` on a connection with the same client ID. |
| Named topic/address | `it.` prefix and unique identifier. | Delete address/queue via management fixture if test broker does not auto-clean; or use a disposable broker per test run. |
| JMS connection/context | One context per test/phase; never share sessions across threads. | Close consumer before context/connection. |

**Do not purge shared queues** to clean up one test. Purging can delete messages belonging to other tests or users. If using fixed destinations, run the test suite sequentially and clean up via a namespace-scoped admin API; if running in parallel, prefer unique names and isolated brokers.

### 10.1. Why Must Durable Subscriptions Be Unsubscribed?

Closing a durable consumer only makes the subscription **offline**; it does not delete the subscription. The broker retains its identity and matching backlog for the next reconnect. If every test generates a new client ID without unsubscribing, the broker accumulates orphaned durable queues/subscriptions.

During test teardown, you must:

1. Close the durable consumer.
2. On a context with the same client ID, call `unsubscribe(subscriptionName)`.
3. Close the context.
4. If the test created a named topic/address, clean it up via the management fixture or reset the test broker.

Never call unsubscribe before asserting backlog; doing so deletes the subscription and destroys the very data under test.

### 10.2. Running Tests in Parallel

- Use UUIDs for `clientID`, topic name, and durable subscription name.
- Do not reuse the same `clientID` concurrently across two tests; the provider may reject the second connection.
- Do not share a `JMSContext` or JMS Session across threads.
- If tests use a singleton broker and a shared named queue, disable parallel execution or switch to unique destinations.
- Aggregate results only after confirming exactly which queue/topic/subscription belongs to which test.

## 11. Making Tests Stable: Timeouts, Readiness, and Assertions

### 11.1. Use Bounded Timeouts Instead of Sleep

For synchronous consumers, use `receive(timeoutMillis)` and assert the result. For asynchronous `MessageListener`, use `CountDownLatch.await(timeout, unit)` or Awaitility; never use `Thread.sleep(5000)` to guess that the broker has delivered the message.

A pattern for asynchronous callbacks:

```java
CountDownLatch received = new CountDownLatch(1);
AtomicReference<String> body = new AtomicReference<>();

consumer.setMessageListener(message -> {
    try {
        body.set(((TextMessage) message).getText());
        received.countDown();
    } catch (JMSException error) {
        throw new IllegalStateException(error);
    }
});

producer.send(topic, "EVENT|ASYNC-1");
assertTrue(received.await(5, TimeUnit.SECONDS));
assertEquals("EVENT|ASYNC-1", body.get());
```

This snippet is for a JMS 1.1/Jakarta `MessageConsumer` with a listener and requires importing `CountDownLatch`, `AtomicReference`, `TimeUnit`, `JMSException`, and `TextMessage`. In real tests, because callbacks run on provider threads, store exceptions in an `AtomicReference<Throwable>` so the main test thread can assert after the latch releases; do not let assertion exceptions get swallowed inside the callback.

### 11.2. Readiness Must Verify Protocol and Permissions

A broker process may open its port before finishing address-settings loading or becoming ready to authenticate. Fixtures should create a real connection/context, create a temporary destination, and send/receive a probe message before running the suite; or use a configured broker health/readiness endpoint.

If a test fails on `createDurableConsumer`, check:

- Does the broker allow durable subscriptions?
- Does the client ID collide with another connection?
- Does the user have permission to create/consume durable subscription queues?
- Are the topic address and routing type correct?
- Does an older subscription still exist with a different selector from a previous run?

### 11.3. Assertions Should Check Both Payload and Metadata

For each test type, assert at a minimum:

| Test type | Payload | Metadata/behavior |
|---|---|---|
| Queue | Correct body, correct correlation/business ID. | No redelivery after ACK; `JMSRedelivered` accurate on rollback. |
| Topic fan-out | Each subscriber receives the same event ID. | Subscribers created before publish; active subscriber count matches. |
| Durable offline | Exact persistent event published while offline received. | Same client ID/subscription name; selector matched; no accidental new subscription created. |
| Durable selector | Only messages with matching properties received. | Non-matching messages are not retained in the subscription. |

Do not rely on `JMSMessageID` as the primary business assertion across topic subscribers. **Within a single topic publish, subscriptions receive copies of the same logical message**, so tests should assert the business event ID/correlation ID and body rather than depending on provider headers outside the business contract.

## 12. Test Matrix for Queue, Topic, and Durable Subscriptions

A practical suite should include the following cases:

| ID | Setup | Action | Result to verify |
|---|---|---|---|
| Q-01 | Queue + one consumer | Send one message. | Consumer receives exact body/properties. |
| Q-02 | Queue + two competing consumers | Send N unique IDs. | Total N messages received; do not assert 50/50 split. |
| Q-03 | Transacted queue | Receive message then roll back. | Message is redelivered; after commit, no further delivery. |
| Q-04 | Persistent queue | Send persistent, restart test broker per scenario. | Messages recover per configured persistence guarantee. |
| T-01 | Topic + two active non-durable subscribers | Publish one event. | Both subscribers receive one copy. |
| T-02 | Named topic with no subscribers | Publish then create a new subscriber. | New non-durable subscriber does not receive old message. |
| D-01 | Durable subscription created then offline | Publish persistent message, reconnect. | Subscriber receives the message sent while offline. |
| D-02 | Durable selector | Offline, publish matching and non-matching messages. | Only matching message is retained/delivered. |
| D-03 | Durable subscription cleanup | Receive message then unsubscribe. | Subscription disappears; later tests do not read stale backlog. |
| D-04 | Durable subscription TTL | Offline longer than TTL. | Message expires per policy; do not assume indefinite durable retention. |

### 12.1. Distinguishing Broker Contract Tests from Application Tests

- **Broker contract tests:** use the JMS client directly to verify queue/topic/durable semantics, transactions, and broker policies.
- **Application integration tests:** start the real service (Spring listener, Camel route, or Spring Integration flow), send messages through the broker, and assert business side effects.
- **End-to-end tests:** verify producer service, broker, consumer service, and persistence together; use business IDs to reconcile duplicates/missing events.

If direct JMS client tests pass while the application listener does not receive, the issue likely lies in framework config, bean lifecycle, selector, converter, transaction manager, or destination name. If broker contract tests fail, never mask the failure with a mock listener.

## 13. Diagnosing Test Failures by JMS Contract

| Symptom | Common cause | How to verify |
|---|---|---|
| Queue `receive()` times out | Consumer not started, unprovisioned destination, wrong broker URL/ACL, or producer sent to another queue. | Broker logs, destination name, user permissions, and message count. |
| Queue test receives message with wrong body | Producer used a different converter, different payload type, or test read the wrong message. | Assert `instanceof TextMessage`, properties/correlation ID, and encoding. |
| Two queue consumers both get the same business ID | Producer sent duplicates or consumer rolled back causing redelivery. | Log JMS message ID, business ID, redelivered flag, and transaction outcome. |
| Second topic subscriber receives nothing | Subscriber created after publish, consumer inactive, or wrong topic routing/address. | Create all subscribers before publish; check subscription count and routing type. |
| Durable subscriber misses offline message | Subscription not created before disconnect, wrong client ID/name, non-persistent message, selector mismatch, or TTL expired. | Verify identity, delivery mode, selector, expiry, and durable queue backlog. |
| `setClientID()` throws error | Client ID already set, called after context/connection created a session/consumer, or ID already in use by another connection. | Use unique ID and call before any other JMS operation on the connection. |
| `createDurableConsumer()` reports subscription conflict | Old durable subscription still exists with a different selector or identity is active on another connection. | Unsubscribe properly, inspect broker management, and check test cleanup. |
| `unsubscribe()` reports subscription in use | Consumer not closed or another connection still holds the durable subscription active. | Close consumer first; only one connection may own a client ID/subscription at a time. |
| Offline message lost after broker restart | Broker persistence disabled/not working, non-persistent delivery mode, or non-durable store. | Check persistence config, journal/store health, and delivery mode. |
| Message appears twice after rollback | Expected redelivery semantics; handler already executed side effects before rollback. | Assert `JMSRedelivered`, delivery count if exposed by provider, and business idempotency. |
| Passes individually, fails in parallel | Colliding client IDs, fixed destinations, shared queue state, or competing test cleanup. | UUIDs for identities, isolated brokers/destinations, disable parallel if needed. |
| Random timeouts in CI | Slow broker readiness, too-short timeout, high CPU/disk load, or sleep-based synchronization. | Real JMS health check, appropriate bounded receive, and latch/awaitility for async. |
| Classic test fails compiling `jakarta.jms` | Client/API namespace mismatch. | Separate Classic `javax.jms` and Artemis `jakarta.jms` source sets/projects. |

### 13.1. Inspecting Durable Subscriptions via Broker Management

When a durable test times out, do not just bump `receive(5000)` to 60 seconds. Check in order:

1. Was the subscription created in phase 1?
2. Were the phase 1 consumer/context completely closed before the producer sent?
3. Did the producer send a persistent message to the right topic?
4. Does the broker have a queue/subscription for the exact `clientID` and subscription name?
5. Does the selector match the message properties?
6. Was the subscription unsubscribed/expired/purged or constrained by storage limits?
7. Did the reconnect phase use the exact same identity, and was it claimed by another connection?

If broker management shows the subscription queue has no messages after phase 2, the fault is in setup/publish/selector/retention; if the queue has messages but `receive()` times out, check reconnect identity, consumer creation, routing, and authorization.

### 13.2. Shared Durable Subscriptions Are a Different Contract

JMS 2.0 provides shared durable subscriptions via APIs like `createSharedDurableConsumer()`. They allow multiple consumers to share one durable subscription under provider-supported semantics. Do not use the unshared durable test in Section 6 to infer shared durable behavior; write a separate test for:

- Two consumers using the same subscription identity via the shared API.
- Each message delivered to one consumer in the group, not fanned out to all consumers.
- Group offline/reconnect and pending messages.
- Selectors, ACK/rollback, and subscription cleanup.

Older Classic client/broker versions may not support the same JMS 2.0 APIs; check compatibility before writing portable tests.

## 14. Running the Suite and Completion Checklist

For the Artemis Jakarta JMS project in Section 2, once the test broker is ready and environment variables are set, run:

```bash
mvn test
```

A test is considered stable only when it runs repeatedly on a clean broker, relies on no data from previous runs, and cleans up subscriptions properly. Never share the broker/destinations with running applications or production environments.

### 14.1. Pre-Merge Checklist

- [ ] Queue tests verify point-to-point delivery, payload, and ACK.
- [ ] Competing consumer tests assert only the total message set, without assuming a 50/50 split.
- [ ] Topic tests create all non-durable subscribers before publishing and verify fan-out.
- [ ] Non-durable offline tests use a named topic and prove new subscribers do not receive old publications.
- [ ] Durable tests create the subscription first, close the full context, publish persistent messages while offline, and reconnect using the exact client ID/name.
- [ ] Durable cleanup unsubscribes after closing the consumer; no orphaned subscriptions remain.
- [ ] Selector tests verify only messages with matching properties are retained.
- [ ] Transaction rollback tests verify redelivery and that commit completes delivery.
- [ ] Persistent queue/durable subscription restart tests are included if product requirements guarantee persistence across restarts.
- [ ] Tests use timeouts/latches instead of fixed sleeps.
- [ ] Destinations, client IDs, and subscription names are isolated; parallel suites do not contend.
- [ ] Classic and Artemis are compiled/tested against their respective JMS namespaces/client versions.
- [ ] CI archives broker logs and test IDs to investigate timeouts, duplicates, and redeliveries.

## 15. Takeaways

JMS testing must verify **subscriber existence timing, durable subscription identity, delivery mode, ACK/rollback, and broker state**. Queue tests confirm one consumer receives each message; topic tests confirm active subscribers receive copies; durable tests confirm the broker retains matching persistent messages while the subscriber is offline and delivers them when reconnecting with the exact same client ID and subscription name.

With modern Artemis, you can use Jakarta JMS 2.0 (`JMSContext`, `createDurableConsumer`) and JUnit 5. With many ActiveMQ Classic 5.x systems, the test suite must use the `javax.jms` JMS 1.1 API (`Connection`, `Session`, `createDurableSubscriber`) in a compatible project/profile. Keep test destinations isolated, use bounded timeouts, clean up durable subscriptions, and separate broker contract tests from application integration tests so results remain repeatable and trustworthy.
