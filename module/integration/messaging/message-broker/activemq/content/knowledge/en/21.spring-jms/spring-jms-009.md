# Durable Subscriptions, Shared Subscriptions, and Client Identity by Provider Capability

> **Chapter:** Spring JMS  
> **Context:** Spring Boot 3.x / Spring Framework 6.x, Jakarta Messaging (`jakarta.jms`), ActiveMQ Artemis, and ActiveMQ Classic.  
> **Goal:** Distinguish *durable*, *shared*, and *non-shared* on **topics**, design proper subscription identities, configure `DefaultJmsListenerContainerFactory` / `@JmsListener`, and verify **JMS provider** capabilities before scaling multiple consumers/replicas.

## 1. A Concurrency Change Can Turn "Process Once" Into "Process Once Per Replica"

Service `billing-projection` needs to receive `OrderPlaced` events from topic `orders.events`, even while the service is down for deployment. There are two distinct requirements:

1. **Durable:** when no consumer is active, the subscription retains the backlog so the service receives missed messages once back online.
2. **Shared:** multiple consumers join **one subscription**, so each message in that subscription is delivered to **one** consumer at a time rather than giving every instance its own copy.

A very common misconfiguration:

```text
orders.events (topic)
   |
   +-- durable subscription billing-pod-A -> consumer A
   |
   +-- durable subscription billing-pod-B -> consumer B
   |
   +-- durable subscription billing-pod-C -> consumer C
```

A/B/C are separate subscriptions; every message is delivered to **each subscription**. If the goal is three replicas **load-sharing one processing stream**, this duplicates business processing three times, even though their `@JmsListener` and code are identical.

Desired topology when the provider supports shared durable subscriptions:

```text
orders.events (topic)
   |
   +-- shared durable subscription "billing-projection-v1"
           |
           +-- consumer A (replica 1)
           +-- consumer B (replica 2)
           +-- consumer C (replica 3)

Each event belonging to the subscription is dispatched to one consumer;
ACK/commit and redelivery govern its subsequent lifecycle.
```

**Durable answers "is data retained while offline?"; shared answers "do consumers share a single subscription?"** Never use the two adjectives interchangeably.

## 2. Matrix of the Four Topic Subscription Models

| Model | Does subscription survive when all consumers are offline? | Can multiple consumers be active on **one subscription**? | Meaning |
| --- | --- | --- | --- |
| Non-durable, non-shared | Does not retain offline backlog | No | Single consumer receives only while active |
| **Durable, non-shared** | **Yes** | **No** | One active consumer for that subscription identity; fits one logical subscriber |
| Non-durable, shared | Does not retain offline backlog | **Yes** if JMS 2.0 provider supports it | Load-shares while consumers are online; not an offline holding queue |
| **Durable, shared** | **Yes** | **Yes** if JMS 2.0 provider supports it | Load-shares one backlog subscription while retaining data when no consumer is connected |

### 2.1. Prerequisite: Must Be in the Topic Domain

JMS durable/shared subscriptions are a **topic** (publish/subscribe) concept. In Spring JMS, set:

```java
factory.setPubSubDomain(true);
```

Spring JMS often defaults to the queue domain; if you forget `pubSubDomain=true`, `destination="orders.events"` may be interpreted as a **Queue**, not a Topic. In that case two consumers compete on a queue, so a "working" test **does not prove a durable topic subscription was created**.

In Artemis, JMS topics map to a **MULTICAST address** and corresponding subscription queues. JMS work queues typically map to **ANYCAST queues**. Do not judge by the name `orders.events` alone: inspect the actual routing type, queues, and subscriptions on the broker.

### 2.2. Shared Does Not Mean Broadcast to Every Replica

Within a **shared** subscription, multiple consumers split one subscription's message stream. If both **billing** and **analytics** must receive their own copy of every event, create **two differently named subscriptions**:

```text
orders.events
  +-- shared durable "billing-v1"   -> billing replicas share load
  +-- shared durable "analytics-v1" -> analytics replicas share load

Each subscription receives a logical copy of the event.
Within each subscription, each delivery goes to one consumer.
```

**Single delivery** does not guarantee **exactly-once business processing**: consumer crashes or uncertain ACKs can cause redelivery to another consumer in the same shared subscription. Always enforce `eventId`/idempotency when side effects exist.

## 3. Durable Subscription Identity: `clientId`, `subscription name`, and Provider Scope

### 3.1. Durable Non-Shared: Identity Must Remain Stable Across Restarts

In the classic JMS model, a durable subscription is identified by the pair:

```text
JMS client identifier + durable subscription name
```

For example:

```text
clientId           = billing-service-eu
subscriptionName   = billing-orders-v1
topic              = orders.events
```

When the service stops and restarts with **the exact same subscription identity** and the broker retains state, backlog delivery resumes. Changing `clientId` or `subscriptionName` causes the provider to create a **new** subscription; the old subscription's backlog sits untouched even though the destination name is unchanged.

`clientId` also carries a key constraint: in providers/JMS modes enforcing uniqueness, **the same client identifier cannot be active concurrently on multiple connections**. Thus, three pods sharing one fixed `clientId` for a **non-shared** durable listener will hit duplicate client ID errors or subscription conflicts instead of scaling throughput.

For **non-shared durable**:

- Keep `clientId` and `subscription` stable across restarts of the same logical consumer.
- Allow **only one active consumer** on that durable subscription.
- For active–standby, ensure only one side activates via proper coordination; never set `concurrency=3` expecting the broker to turn it into shared.
- Never include pod UIDs or timestamps in the subscription name if you need to recover prior backlogs.

### 3.2. Shared Durable: Be Careful with `clientId` Across Replicas

JMS 2.0 introduced APIs for **shared durable consumers**. When multiple connections/replicas want to share **one subscription**, the cleanest operational setup is:

- Use the **same topic and subscription name** across replicas.
- Do not assign per-pod distinct `clientId` values **if the goal is one shared subscription**: distinct client IDs can create separate durable subscriptions.
- Do not force the **same `clientId`** across concurrent connections if the provider enforces client ID uniqueness.
- Rely on **shared durable without an explicit client ID** when supported by your provider/broker; inspect the actual identity in the broker console and test with multiple processes.

Note: rules for subscriptions without a client ID, durable queue creation, and multi-connection support **must be verified on your exact provider, protocol, and version**. Never treat `setSubscriptionShared(true)` alone as proof that three pods share one backlog.

### 3.3. Subscription Name Is a Long-Lived Contract, Not Just a "Consumer Label"

Suppose you rename:

```text
Release v1: subscription="billing-orders-v1"
Release v2: subscription="billing-orders-v2"
```

What can happen:

1. The old subscription `billing-orders-v1` remains on the broker holding unacked messages.
2. The new subscription `billing-orders-v2` starts from its creation time with its own backlog.
3. During parallel rollout, both subscriptions receive new copies.
4. After removing v1 pods, the broker may still retain the old durable queue.

To change a subscription name, selector, or topic, design a **migration plan**: decide how to drain the old backlog, any dual-run window, and when to unsubscribe/delete the old subscription. Unsubscribing a durable subscription just to "clean up" can **drop unprocessed messages**.

### 3.4. Attributes Forming the Contract

| Attribute | Why Stability Matters | Consequence of Uncontrolled Change |
| --- | --- | --- |
| `topic`/destination | Defines the message stream the subscription receives | Reads wrong stream or creates a new subscription |
| `subscriptionName` | JMS subscription identifier | Old backlog is no longer read by the new deployment |
| `clientId` (when used) | Part of durable/non-shared identity; must manage uniqueness | Duplicate client ID, separate subscriptions, or connection error |
| `messageSelector` | Controls which messages enter the subscription | Changing selector may error, recreate, or lose backlog depending on provider |
| `noLocal` (if used) | Filters messages published on the same connection | Alters subscription semantics |
| `durable/shared` | Governs retention and concurrency | Changing mode may conflict with an existing subscription |
| Broker identity/namespace | Subscription belongs to a specific broker/topology | Changing cluster/tenant creates a separate subscription |

An existing subscription created with a different selector/topic cannot always be "updated in place" while consumers run. Some providers reject the change; others replace/recreate it and drop backlog. **Never change a selector in a rollout without verifying how your provider handles pre-existing subscriptions.**

## 4. What Is Standard JMS vs. a Broker Extension?

### 4.1. JMS 1.1 Standard vs. JMS 2.0 / Jakarta Messaging

Classic durable API:

```java
// JMS 1.1 style API: durable, non-shared.
TopicSubscriber sub =
        session.createDurableSubscriber(topic, "billing-orders-v1");
```

JMS 2.0 model:

```java
// JMS 2.0: durable non-shared.
MessageConsumer nonShared =
        session.createDurableConsumer(topic, "billing-orders-v1");

// JMS 2.0: shared non-durable.
MessageConsumer shared =
        session.createSharedConsumer(topic, "audit-live-v1");

// JMS 2.0: shared durable.
MessageConsumer sharedDurable =
        session.createSharedDurableConsumer(topic, "billing-shared-v1");
```

These fragments assume properly initialized `session` and `topic` variables and illustrate API names only. On Spring Boot 3.x, standard imports live under `jakarta.jms`; older JMS 2.0 uses `javax.jms`. Avoid mixing `javax` clients with `jakarta` interfaces—their class names look similar yet are distinct Java types.

**Not every `ConnectionFactory` named ActiveMQ supports `createSharedDurableConsumer`.** Many ActiveMQ Classic 5.x deployments target JMS 1.1; setting `subscriptionShared=true` in Spring cannot conjure missing protocol and server capabilities.

### 4.2. Provider Selection Matrix

| Stack | Durable Non-Shared | Shared Durable | Must Verify |
| --- | --- | --- | --- |
| Spring Boot 3.x + Artemis Jakarta JMS client + Artemis broker | Yes, with proper config | **Yes when client/broker support JMS 2.0 shared APIs** | Artemis version, `jakarta.jms` client artifact, subscription queues |
| Spring Framework 6.x + **Jakarta-compatible** Apache Qpid JMS + Artemis AMQP 1.0 | Per JMS provider | Per JMS 2.0/Jakarta provider support | AMQP link/terminus mapping, shared identity, durable semantics |
| Common ActiveMQ Classic 5.x client/broker (JMS 1.1) | Yes | **Do not assume supported** | Check actual API; do not judge merely by an ActiveMQ JAR name |
| ActiveMQ Classic 6.x and newer client/broker combinations | Per version | **Must verify actual feature support** | Jakarta namespace, broker capabilities, multi-consumer tests |

Even when two providers both implement `jakarta.jms.ConnectionFactory`, shared durable behavior across reconnects, client-ID-less subscriptions, selectors, session transactions, and listener concurrency **must still be verified via integration tests**.

### 4.3. Artemis Broker Does Not Mean Every Client Has Identical JMS Capabilities

Artemis supports multiple wire protocols: Core, AMQP 1.0, OpenWire, STOMP, MQTT. When Spring JMS uses:

- **Artemis native JMS client**: typically speaks **Artemis Core protocol**.
- **Qpid JMS provider**: speaks **AMQP 1.0**.
- **ActiveMQ Classic JMS client**: typically speaks **OpenWire**.

Shared durable on the Spring side works only if **the JMS provider implements the required API** and the broker/protocol **has a compatible representation for the subscription**. Broker support for MULTICAST does not make a JMS 1.1 client understand JMS 2.0 shared subscriptions.

## 5. Artemis Broker Setup: MULTICAST Address for Topics

To isolate subscriptions, provision a dedicated topic address in Artemis `broker.xml`:

```xml
<!-- Fragment inside <addresses> of broker.xml -->
<address name="orders.events">
    <multicast/>
</address>
```

This is a **multicast address**, not an ANYCAST queue named `orders.events`. When creating durable subscriptions through the Artemis JMS provider, the broker creates **durable queues bound to the subscription** with internal names governed by provider rules and client identity. Do not hardcode assumptions about internal physical queue names in business code; inspect the console/management API to verify:

- Address: `orders.events`.
- Routing type: `MULTICAST`.
- Created subscription queue(s).
- `durable`, consumer count, message count, delivering count.
- Each subscription's identity and selector.

Broker security may require **create durable queue**, `consume`, or `delete durable queue` (when unsubscribing) permissions. In production, do not grant unrestricted queue create/delete rights to every service that only needs to consume a pre-provisioned subscription.

### 5.1. Order Matters When Testing Offline Retention

```text
(1) Start subscriber the first time: broker creates the durable subscription.
(2) Close subscriber/connection WITHOUT unsubscribing.
(3) Publish events A, B while subscriber is offline.
(4) Restart using the exact same subscription identity.
(5) Receive and commit A, B.
```

If step (3) publishes **before the subscription was created for the first time**, durability cannot "retrieve historical messages from before the subscription existed." Durable retention keeps messages for an **already-established** subscription; it does not turn a topic into an arbitrarily replayable event log.

To test survival across a **broker** restart, you also need persistent delivery mode, proper storage/HA, and confirmed transaction commits. Stopping and restarting only the app while the broker stays up **does not prove** data survives a broker crash.

## 6. Spring JMS: A Clearly Identified Durable **Non-Shared** Subscription

Example using Spring Boot 3.x, Spring Framework 6.x, Artemis Jakarta client, and an external broker. Spring manages the `JMS ConnectionFactory` via `spring-boot-starter-artemis`; listener code simply declares the subscription.

### 6.1. Maven and Connection Config

Assuming the project uses the Spring Boot BOM/parent:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-artemis</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

`application.yml` for an **external broker**:

```yaml
spring:
  artemis:
    mode: native
    broker-url: ${ARTEMIS_BROKER_URL:tcp://localhost:61616}
    user: ${ARTEMIS_USER}
    password: ${ARTEMIS_PASSWORD}
```

Use your lab's actual URL/DNS/secrets. Inside a container, `localhost` refers to the app container itself, **not** automatically the broker container.

### 6.2. Factory for Non-Shared Durable Topic

```java
package example.jms;

import jakarta.jms.ConnectionFactory;
import org.springframework.boot.autoconfigure.jms
        .DefaultJmsListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;

@Configuration
public class NonSharedDurableJmsConfig {

    @Bean
    DefaultJmsListenerContainerFactory nonSharedDurableTopicFactory(
            ConnectionFactory connectionFactory,
            DefaultJmsListenerContainerFactoryConfigurer configurer) {

        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();

        // Keep Spring Boot-managed options: converter, QoS,
        // ErrorHandler/transaction if configured in Boot.
        configurer.configure(factory, connectionFactory);

        factory.setPubSubDomain(true);
        factory.setSubscriptionDurable(true);
        factory.setSubscriptionShared(false);
        factory.setClientId("billing-service-eu");
        factory.setConcurrency("1");

        // JMS transaction so ACK occurs only after listener completes.
        factory.setSessionTransacted(true);
        return factory;
    }
}
```

`DefaultJmsListenerContainerFactoryConfigurer` comes from Spring Boot auto-configuration in this stack. In plain Spring without Boot, configure the factory with equivalent setters without Boot's configurer.

**Constraint:** `clientId="billing-service-eu"` must be **stable**, and only one logical consumer/connection may hold that identity at a time. Never deploy three replicas with this factory and set `concurrency="3"` trying to turn non-shared durable into shared; that is a different model.

### 6.3. Listener Receiving Messages

```java
package example.jms;

import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class BillingDurableListener {

    @JmsListener(
        destination = "orders.events",
        subscription = "billing-orders-v1",
        containerFactory = "nonSharedDurableTopicFactory"
    )
    public void handle(String json) {
        // Parse/validate JSON, execute idempotent business logic.
        // If an exception is thrown with a transacted session,
        // the container can roll back and the broker redelivers.
        System.out.println("Billing event: " + json);
    }
}
```

Include `@EnableJms` on a `@Configuration`/Spring Boot application class if not already enabled; Boot supports JMS infrastructure, yet do not assume listener annotations are registered if config is disabled.

`@JmsListener.subscription` is the subscription name, **not a queue name**. `destination` must be a Topic because the factory sets `setPubSubDomain(true)`.

**Do not run non-shared and shared listeners simultaneously for the same business requirement unless testing deliberately.** Two differently named subscriptions on one topic both receive every message—causing double processing if both update the same DB.

### 6.4. Notes on Connection Caching

Spring Boot may wrap the provider `ConnectionFactory` in `CachingConnectionFactory` or configure pooling depending on version/properties. Client ID is a **connection-level** attribute, while some factories cache/reuse connections. When running **multiple non-shared durable listeners with distinct client IDs**:

- Do not assume multiple listeners can share a single physical JMS connection while asserting two different client IDs.
- Configure dedicated `ConnectionFactory` beans or listener container settings to isolate ownership and `clientId`.
- Inspect the broker console: actual client IDs, connection counts, and subscription identities.
- Never put one shared `setClientId` across factories for independent apps, unless implementing a coordinated single-active pattern.

## 7. Spring JMS: **Shared Durable** for Multiple Consumers and Replicas

Requires a provider supporting JMS 2.0 / Jakarta shared durable subscriptions. The key differences are `subscriptionShared=true`, `subscriptionDurable=true`, and **not pinning a unique clientId per replica**.

### 7.1. Shared Durable Factory

```java
package example.jms;

import jakarta.jms.ConnectionFactory;
import org.springframework.boot.autoconfigure.jms
        .DefaultJmsListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;

@Configuration
public class SharedDurableJmsConfig {

    @Bean
    DefaultJmsListenerContainerFactory sharedDurableTopicFactory(
            ConnectionFactory connectionFactory,
            DefaultJmsListenerContainerFactoryConfigurer configurer) {

        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();
        configurer.configure(factory, connectionFactory);

        factory.setPubSubDomain(true);
        factory.setSubscriptionDurable(true);
        factory.setSubscriptionShared(true);

        // Do not set distinct clientId per POD_NAME:
        // the goal is a single shared durable subscription.
        // Let provider/broker create a client-ID-less shared identity
        // when the version combination supports it.
        factory.setConcurrency("2");
        factory.setSessionTransacted(true);
        return factory;
    }
}
```

`setConcurrency("2")` asks the container to run two concurrent consumers for one listener endpoint; multiple app instances increase total consumers further. This is **valid only** if the provider supports multiple consumers on a shared durable subscription; otherwise listener startup will fail.

In Spring's `DefaultMessageListenerContainer`, shared durable subscriptions are tied to **subscription configuration + provider**, not a broker-side flag that magically activates even if you accidentally leave it in the queue domain.

### 7.2. Listener Using a Fixed Subscription Name Across Replicas

```java
package example.jms;

import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class SharedBillingListener {

    @JmsListener(
        destination = "orders.events",
        subscription = "billing-shared-v1",
        containerFactory = "sharedDurableTopicFactory"
    )
    public void handle(String body) {
        System.out.printf(
            "handled by %s: %s%n",
            java.lang.management.ManagementFactory
                .getRuntimeMXBean().getName(),
            body);
    }
}
```

When deploying multiple replicas:

```text
Replica A: subscription="billing-shared-v1"
Replica B: subscription="billing-shared-v1"
Replica C: subscription="billing-shared-v1"

Do NOT use:
Replica A: subscription="billing-shared-pod-A"
Replica B: subscription="billing-shared-pod-B"
Replica C: subscription="billing-shared-pod-C"
```

The second group creates **separate subscriptions**, each receiving a copy of every event. The subscription name is the **logical name of the consumer group**, not an instance ID.

### 7.3. Shared Durable and Client ID Placement

In many runtimes, a JMS client ID must be unique across active connections. Therefore:

- A shared durable subscription **without a client ID** is the natural choice when multiple replicas share one subscription, if supported by the provider.
- If each replica gets its own distinct client ID, **do not assume** they still join the same subscription identity just because `subscriptionName` matches.
- If all three replicas try to share the same client ID, the provider may reject connections for duplicate client ID regardless of `subscriptionShared=true`.
- Always **verify the queue/subscription count on the broker**: if three durable queues appear instead of one, you are duplicating the event stream.

If your provider/version **mandates a client ID** for the subscription type you use or lacks client-ID-less shared durable support, **fail fast** and choose a compatible design. Never silently fall back to non-shared durable.

### 7.4. Parallel Consumption and Ordering Notes

Shared durable improves concurrency, yet **does not guarantee global processing order** across consumers. For example:

```text
M1 -> consumer A (slow DB call)
M2 -> consumer B (fast processing)
M2 commits before M1
```

If order events must stay ordered per `orderId`, consider message grouping/partitioning strategies and business-layer idempotency; never merely lower `max-concurrency` and claim all events across a cluster stay ordered across failures and reconnects.

## 8. Topic Producer: Sending Persistent Messages and Tracking `eventId`

Both non-shared durable and shared durable are **consumer-side subscription choices**. The publisher need not know how many consumers exist, yet must send to a **Topic** with an appropriate delivery mode if messages must survive broker restarts.

```java
package example.jms;

import jakarta.jms.DeliveryMode;
import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.core.JmsTemplate;

@Configuration
public class TopicProducerConfig {

    @Bean
    JmsTemplate topicJmsTemplate(ConnectionFactory connectionFactory) {
        JmsTemplate template = new JmsTemplate(connectionFactory);
        template.setPubSubDomain(true);

        // Enable explicit QoS so delivery mode is applied on send.
        template.setExplicitQosEnabled(true);
        template.setDeliveryMode(DeliveryMode.PERSISTENT);
        return template;
    }
}
```

```java
package example.jms;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
public class OrderEventPublisher {
    private final JmsTemplate topicJmsTemplate;

    public OrderEventPublisher(
            @Qualifier("topicJmsTemplate") JmsTemplate template) {
        this.topicJmsTemplate = template;
    }

    public String publish(String orderId) {
        String eventId = UUID.randomUUID().toString();
        String json = "{\"eventType\":\"OrderPlaced\","
                + "\"eventId\":\"" + eventId + "\","
                + "\"orderId\":\"" + orderId + "\"}";

        topicJmsTemplate.convertAndSend(
                "orders.events",
                json,
                message -> {
                    message.setStringProperty("eventId", eventId);
                    message.setStringProperty("eventType", "OrderPlaced");
                    return message;
                });

        return eventId;
    }
}
```

This is a **lab** example assuming safe characters in `orderId`; production must serialize JSON with a library (Jackson) to prevent escaping/injection bugs and validate schemas. `eventId` tracks redelivery/deduplication rather than replacing the provider's `JMSMessageID`.

**PERSISTENT does not automatically guarantee exactly-once:** a producer may lose the `send/commit` response and retry, creating a duplicate event; a consumer may update the DB before JMS ACK fails. Idempotent design remains mandatory.

## 9. Lab: Proving Three Semantics on One Topic

Run against an **isolated Artemis broker** with MULTICAST address `orders.events` provisioned and a compatible Spring Boot 3.x / Artemis Jakarta JMS client. Use a **fresh subscription name per scenario** so prior tests do not pollute results. Do not run listeners from other production examples on the same topic while measuring.

### 9.1. Test A — Non-Shared Durable Retains Messages Offline

1. Start the app with `nonSharedDurableTopicFactory`, `clientId=billing-service-eu`, `subscription=billing-orders-v1`.
2. Confirm on the broker that the durable subscription exists.
3. Stop the **listener container/app** **without unsubscribing**.
4. Publish events `A` and `B` while the subscriber is offline; producer sends persistent messages.
5. Restart the app with **the exact same client ID, subscription name, and topic**.
6. Verify `A` and `B` are received and committed.

Expected: `A` and `B` buffer in the durable subscription while offline and are delivered upon reconnect. If missing, check that the subscription was **created before** publishing and the broker uses matching destination/routing.

### 9.2. Test B — Shared Durable Splits Load Without Intra-Group Broadcast

1. Start two app instances (or two listener consumers) sharing `subscription=billing-shared-v1`, `subscriptionShared=true`, without conflicting client IDs.
2. Confirm on the broker there is **one logical durable subscription** with two active consumers.
3. Publish 100 events with distinct `eventId` values.
4. Record `(eventId, consumerInstance)` pairs across both instances and commit counts.
5. Merge the processed ID sets; with no errors/retries in the lab, expect **100 unique events**, not 200.
6. Stop both instances; publish 10 more events; restart both apps with the same identity; confirm those 10 events are processed.

Do not expect a strict **50/50** split between the two consumers—broker scheduling/credits/prefetch and handler speed can skew distribution. The valid conclusion is **one subscription load-shared**, not guaranteed round-robin.

### 9.3. Test C — Two Differently Named Durable Subscriptions Both Receive Copies

1. Create subscriptions `billing-v1` and `analytics-v1` on `orders.events`.
2. Start one consumer per subscription.
3. Publish one event `E1`.
4. Expect both billing and analytics to receive `E1` (one copy per subscription).
5. Contrast with Test B: two shared consumers **within one subscription** are not the same as two distinct subscriptions.

### 9.4. Test D — Provider Without Shared Durable Support

Switch to a provider/client lacking JMS 2.0 shared durable support while keeping `subscriptionShared=true`:

- Listener startup should fail when the container tries to create a shared consumer.
- An error such as `UnsupportedOperationException`, `JMSException`, or a provider-specific exception must be treated **as incompatibility**, not fixed by flipping `pubSubDomain=false`.
- If code falls back, tests must verify that the fallback semantics are **explicitly approved**; failing startup clearly with "shared durable topic subscription required" is preferable.

This is a **contract/provider test**, not a "keep tweaking until errors stop" test.

## 10. Writing a Direct JMS Consumer to Probe Provider Capability

Spring hides consumer creation inside the listener container. When checking whether a provider supports shared durable subscriptions, you can write a short Spring-independent API probe:

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.Session;
import jakarta.jms.Topic;

public final class SharedDurableCapabilityProbe {

    public static void check(ConnectionFactory factory) throws Exception {
        try (Connection connection = factory.createConnection()) {
            Session session = connection.createSession(
                    false, Session.CLIENT_ACKNOWLEDGE);
            Topic topic = session.createTopic("orders.events");

            // Jakarta Messaging / JMS 2.0 API:
            MessageConsumer consumer =
                    session.createSharedDurableConsumer(
                            topic, "capability-probe-v1");

            connection.start();
            Message message = consumer.receive(500);

            if (message != null) {
                System.out.println("Received: "
                        + message.getJMSMessageID());
                message.acknowledge();
            }

            consumer.close();
            // Do not unsubscribe: intentionally leave the durable subscription
            // only in the lab to inspect offline retention; clean up via a
            // separate cleanup step after testing.
        }
    }
}
```

This example **only proves the client can invoke the shared durable consumer API and the broker accepts it**; it does not yet prove multiple connections share one backlog. To verify true sharing, run **two concurrent connections** using the same subscription name and compare `eventId` sets and subscription queue counts on the broker.

**Caution:** reusing `capability-probe-v1` across tests while changing selectors or topics can clash with the leftover durable subscription. Use a lab namespace / unique test ID and clean up subscriptions via an authorized operation once no backlog needs to be kept.

### 10.1. Probe for Unique Client ID

For non-shared durable, try two concurrent JMS connections with the same `setClientID("billing-service-eu")` against the provider:

```java
// Pseudocode: run in LAB only.
Connection c1 = factory.createConnection();
c1.setClientID("billing-service-eu");

Connection c2 = factory.createConnection();
c2.setClientID("billing-service-eu"); // typically rejected by provider
```

The goal is verifying the **client identifier uniqueness** rule, not writing a retry loop to "steal" the active durable subscriber. In Spring, the container manages connections so the error can surface during listener startup rather than factory construction.

## 11. Spring Listener Concurrency, Sessions, and ACK When Shared

### 11.1. `subscriptionShared=true` Is Not Spring-Side Load Balancing

Spring simply asks the JMS provider to create a shared consumer per configuration. The broker/protocol handles dispatch and redelivery. If the provider lacks support, raising `factory.setConcurrency("2-8")` still will not produce a valid shared durable subscription.

| Setting | Effect | Do Not Infer |
| --- | --- | --- |
| `pubSubDomain=true` | Destination is a Topic | Automatically durable |
| `subscriptionDurable=true` | Requests durable subscription | Automatically shared |
| `subscriptionShared=true` | Requests shared subscription | Supported by every provider |
| `subscription="billing-shared-v1"` | Sets subscription name | Automatically avoids collisions with other apps |
| `setClientId(...)` | Sets client ID on connection | Allows multiple connections to share one ID |
| `concurrency="2"` | Container requests two consumers/threads | Guarantees even split or exactly-once processing |
| `sessionTransacted=true` | Local JMS transaction for listener | Atomically commits external DB alongside JMS |

### 11.2. Transactions and Redelivery in Shared Durable

Suppose `M1` reaches consumer A:

```text
Broker -> shared durable "billing-shared-v1"
        -> consumer A: M1
A: updates DB
A: crashes before JMS commit
Broker: M1 unacked/uncommitted -> redelivery per policy
        -> consumer B: may receive M1
```

Even with a shared subscription, a local JMS transaction does not encompass DB transactions. If DB committed and `M1` redelivers to B, B must check `eventId` to avoid duplicate side effects.

With Spring `@JmsListener` and `setSessionTransacted(true)`, a listener throwing an exception causes the container to roll back the JMS session so the broker retries per policy. **Never catch an exception and return normally** if business work failed; the container may commit/ACK. For DLQ/quarantine, configure broker retry/redelivery and classify errors explicitly.

### 11.3. Ordering, Slow Consumers, and Backlogs

- Parallel shared-subscription consumption can **reorder completions** across consumers.
- One slow consumer can hold messages in flight while others continue.
- When **all shared durable consumers go offline**, backlog accumulates and can trigger **paging** in Artemis.
- If a deployment accidentally creates **one subscription per pod**, backlog and journal/page references multiply by subscription count rather than just adding consumers.
- Closing a consumer (`close`) does not unsubscribe/delete a durable subscription; remaining backlogs still need operational ownership.

## 12. Real-World Failures and Pinpointing the Right Layer

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Test runs like a queue with no durable subscription | Forgot `pubSubDomain=true` | Check destination object and MULTICAST/queues on broker |
| Every pod receives the same event | Each pod creates its own subscription with distinct clientID/subName | Broker console: count durable queues/subscriptions |
| Second replica fails to start listener | Non-shared durable or duplicate `clientId` | Provider exception, active connections/consumer count |
| Stopped app, published, restarted yet missed events | Subscription did not exist beforehand, changed clientID/name, or non-durable | Compare identity before/after restart |
| Shared durable works on Artemis native yet fails on Classic client | Client/provider lacks JMS 2.0 shared API | Provider dependency, namespace, protocol, capability probe |
| Changing selector fails app startup | Existing subscription has a different selector/topic and cannot be mutated dynamically | Broker subscription metadata, migration plan |
| Queue "disappeared" after switching brokers | Subscription lived on the old broker/topology | HA/migration, persistence, broker identity |
| Backlog grows while workers run | Slow consumer, rollback/redelivery, paging, or unacked failures | Queue metrics, consumer count, DLQ, transaction logs |
| `@JmsListener` never runs | Missing `@EnableJms`, container not started, connection error | Listener registration, startup/health logs |
| Boot properties ignored | Custom `ConnectionFactory` bean or wrong active profile | Actual bean types, profile, URL (without logging secrets) |
| One message processed twice | Redelivery after ACK/JMS commit failure, or producer duplicate | Business `eventId`, DB idempotency |

### 12.1. Especially Avoid "Fixing" Failures by Switching to the Queue Domain

If a shared durable topic fails because the provider lacks the API, changing `setPubSubDomain(false)` may make the listener appear to run on **a separate queue of the same name**. That destroys topic broadcast to **other logical subscriptions** and is not an equivalent fix.

Proper solutions must be designed: upgrade the provider/broker, use a compatible Artemis native JMS setup, or **build a subscription consumer bridge** forwarding topic events into a separately managed work queue. That is an architectural change, not flipping a boolean.

## 13. Migrating Between Classic and Artemis

### 13.1. Migration Must Account for Both Namespace and Feature Set

- **ActiveMQ Classic 5.x** primarily runs JMS 1.1 in older Java deployments (`javax.jms`). Durable non-shared is common; `createSharedDurableConsumer` cannot be assumed.
- **Spring Boot 3.x** uses Jakarta Messaging (`jakarta.jms`), so a `javax.jms`-only client cannot be used directly.
- **Artemis Jakarta JMS client** provides the matching JMS API with shared durable support in compatible versions.
- Pointing a Classic OpenWire client at an Artemis broker does not give that client full Artemis Core JMS shared-subscription semantics.

A migration plan must answer:

1. What identity does the old subscription carry (`clientId + subscriptionName`)?
2. Which broker/store holds the old subscription's backlog?
3. After cutover, at what point does the new subscription start; is backlog replay needed?
4. Is shared durable supported by the target **client and broker**?
5. Are selector, topic, clientID, durable flag, or concurrent replica count changing?
6. How is double processing prevented during dual-run?
7. When is it safe to unsubscribe/delete the old subscription?

**Never mount Classic's KahaDB store onto Artemis** to move subscription backlogs; the two brokers use completely different storage formats. Plan a migration/replay process guarded by event IDs.

### 13.2. When the Provider Only Offers Non-Shared Durable

If you need **one logical subscription** yet must scale across multiple workers, you can use:

```text
Topic -> single durable non-shared consumer/bridge
      -> shared work queue -> multiple workers
```

Trade-off: the bridge becomes a component whose throughput, persistence, transactions, and failover you must manage. This is an **architectural option** when shared durable is unavailable, not `@JmsListener`'s default behavior. Avoid the window where a topic message is ACKed before entering the work queue; use a same-broker transaction when supported or an outbox/reliable forwarding pattern.

## 14. Acceptance Checklist

- [ ] Confirmed the app consumes a **Topic**, with `pubSubDomain=true`.
- [ ] Clarified intent: durable retains offline backlog; shared lets multiple active consumers share one subscription.
- [ ] `@JmsListener.subscription` uses a stable logical name, not a pod UID.
- [ ] For non-shared durable, clientID/subscription name stay stable across restarts and **only one consumer is active**.
- [ ] For multi-replica shared durable, distinct clientIDs are not inadvertently created per replica.
- [ ] Avoided sharing the same clientID across active connections when the provider requires uniqueness.
- [ ] Verified **JMS provider version**, `javax`/`jakarta` namespace, and `createSharedDurableConsumer` support.
- [ ] Artemis broker has MULTICAST address, subscription queues, and proper permissions.
- [ ] Durable subscription is created **before** any offline publish window requiring retention.
- [ ] Did not confuse multiple shared consumers with multiple independent subscriptions.
- [ ] Tested two active consumers checking the **`eventId` set**, without demanding an exact 50/50 split.
- [ ] Tested stop-all/publish/start-all and confirmed the offline backlog was received properly.
- [ ] Tested throwing exceptions/crashes to observe rollback/redelivery across consumers.
- [ ] Listeners have explicit JMS transactions/ACK and business idempotency.
- [ ] Changing selector, subscription name, or clientID has a backlog migration runbook.
- [ ] Never unsubscribe durable subscriptions just to "clean up" without checking pending messages.
- [ ] When migrating Classic ↔ Artemis, reconciled client API, wire protocol, and storage separately.

## 15. Self-Check Questions

1. Why might three replicas using three different `subscriptionName` values on the same topic each receive the same event?
2. Along which two axes do durable non-shared and shared durable differ?
3. Why does `concurrency="3"` not make a non-shared durable subscription valid for three concurrent consumers?
4. With two Spring Boot replicas setting `clientId=pod-1` and `clientId=pod-2` alongside the same `subscriptionName`, are they guaranteed to form one shared durable subscription?
5. Why can't Spring "upgrade" a JMS 1.1-only client into shared durable via `setSubscriptionShared(true)`?
6. If an event is published before a durable subscription has ever been created, will the broker retain it for that future subscription?
7. Why is `pubSubDomain=true` essential?
8. Does shared durable guarantee exactly-once business processing if consumer A crashes after DB commit and before JMS commit?
9. What can changing the selector on a durable subscription with existing backlog cause?
10. When should you separate a topic subscription from a work queue via a bridge?

**Hints:** (1) they are independent subscriptions, each getting a copy; (2) offline backlog retention and sharing active consumers; (3) the non-shared API permits only one active consumer; (4) no, clientID can be part of subscription identity; (5) missing provider API/capability; (6) no, the subscription must be created beforehand; (7) to create a topic subscriber rather than a queue consumer; (8) no, redelivery/idempotency still applies; (9) provider may reject/recreate or alter matching messages, requiring migration; (10) when the provider lacks shared durable yet multiple workers must share load.

## 16. References

- [Spring Framework — JMS Annotated Endpoint Methods](https://docs.spring.io/spring-framework/reference/integration/jms/annotated.html): `@JmsListener`, `subscription`, and listener container configuration.
- [Spring Framework — JMS Listener Container Features](https://docs.spring.io/spring-framework/reference/integration/jms/using.html): durable subscribers, shared subscriptions, transactions, and lifecycle.
- [Spring API — DefaultJmsListenerContainerFactory](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jms/config/DefaultJmsListenerContainerFactory.html): listener container factory setters.
- [Jakarta Messaging API — Session](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/session): durable/shared consumers and `unsubscribe`.
- [Apache ActiveMQ Artemis — JMS](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html): JMS/Jakarta client and durable subscriptions.
- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): multicast addresses, queues, and topic subscriptions.
- [Apache ActiveMQ Classic — How do Durable Subscribers Work](https://activemq.apache.org/components/classic/documentation/how-do-durable-subscribers-work): Classic's durable non-shared model.
- [Spring Boot — JMS Messaging](https://docs.spring.io/spring-boot/reference/messaging/jms.html): Artemis starter and auto-configuration.

> **Takeaway:** **Durable** retains subscription state and backlog while consumers are offline; **shared** lets multiple consumers share **one subscription**; `clientId` and `subscriptionName` define identity rather than cosmetic labels. In Spring JMS, configure **Topic + subscriptionDurable + subscriptionShared** to match your intent, then verify provider API support, **one vs. multiple subscription queues** on the broker, offline backlog delivery, and idempotency under redelivery.
