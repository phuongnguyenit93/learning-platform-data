# Verifying Support for `JMSContext`, Async Send, and Shared Subscriptions by Version

> **Chapter:** Classic and Artemis  
> **Scope:** Apache ActiveMQ Classic, Apache ActiveMQ Artemis, and Java applications using JMS/Jakarta Messaging.  
> **Focus:** Verify the **exact combination of client version – API – broker – configuration** before using `JMSContext`, `CompletionListener`, or shared topic subscriptions.

## 1. Why Must Support Be Verified by Version?

Suppose an order-processing system publishes `OrderCreated` events to topic `orders.events`:

- The **billing** service runs three replicas, but each event must be processed by only **one billing replica**.
- The **analytics** service must also receive an independent copy of each event.
- The producer wants to send batches without blocking its processing thread while waiting for broker acknowledgment.
- The development team wants to use the concise JMS 2.0 API instead of manually creating `Connection`, `Session`, and `MessageProducer`.

These three requirements map to three distinct features:

| Requirement | Related API | What Needs Verification |
| --- | --- | --- |
| More concise connection/session creation and messaging | `ConnectionFactory.createContext(...)`, `JMSContext`, `JMSProducer`, `JMSConsumer` | Does the client actually implement the Simplified JMS API, or are the interfaces merely present in the API library? |
| Sending without waiting for immediate result at `send` | `JMSProducer.setAsync(CompletionListener)` or `MessageProducer.send(..., CompletionListener)` | Is the callback fully implemented, returning success/failure and working properly with the chosen delivery mode? |
| Multiple consumers sharing one topic subscription | `createSharedConsumer`, `createSharedDurableConsumer` | Does the provider support standard JMS 2.0 shared subscriptions with the current broker and client versions? |

Logical diagram:

```text
                          topic orders.events
Producer ------------------------+
                                 |
                       +---------+----------+
                       |                    |
                subscription          subscription
                billing-workers       analytics
                       |                    |
              +--------+--------+      analytics-1
              |        |        |
           billing-1 billing-2 billing-3

Within one subscription: each message -> at most one consumer per delivery attempt.
Between two subscriptions: each subscription gets its own delivery copy.
```

**Do not infer from both brokers carrying the "ActiveMQ" name that they have the same level of JMS 2.0 support.** ActiveMQ Classic and ActiveMQ Artemis are two brokers with different implementation roadmaps. Furthermore, an application may use the **Classic client** to connect to another broker over OpenWire; in that case, the *client*'s capabilities remain a decisive factor.

## 2. Background: JMS 1.1, JMS 2.0, and Jakarta Messaging 3.x

### 2.1. What Problem Does `JMSContext` Solve?

In JMS 1.1, programs typically create `ConnectionFactory → Connection → Session → MessageProducer/MessageConsumer`, start the connection, and close multiple resources. JMS 2.0 adds the *Simplified API*:

```java
try (JMSContext context =
         factory.createContext(JMSContext.AUTO_ACKNOWLEDGE)) {
    Queue queue = context.createQueue("orders.created");
    context.createProducer().send(queue, "order-123");

    JMSConsumer consumer = context.createConsumer(queue);
    Message message = consumer.receive(3_000);
}
```

`JMSContext` combines the roles of `Connection` and `Session` at the API level, implements `AutoCloseable`, and typically starts message delivery automatically when a consumer is created. `JMSProducer` is a lightweight object with no separate `close()` method.

**Important limitation:** each `JMSContext` remains tied to the session concept, which is designed for sequential access. Do not share a single context concurrently across multiple worker threads; each independent worker thread should have its own context/session or rely on container-managed mechanisms.

### 2.2. Two Namespaces Cannot Be Swapped Arbitrarily

| Standard | Import in Source Code | Example Client Library |
| --- | --- | --- |
| JMS 2.0 (Java EE, `javax`) | `javax.jms.JMSContext` | Classic 5.18.x `activemq-client`; Artemis `artemis-jms-client` |
| Jakarta Messaging 3.x | `jakarta.jms.JMSContext` | Classic 6.x `activemq-client`; Artemis `artemis-jakarta-client` |
| Transition Jakarta client for Classic 5.18.1+ | `jakarta.jms.*` | `activemq-client-jakarta`, for remote broker connections only |

Maven downloading `jakarta.jms-api` only proves that **the interfaces are on the classpath**, not that the client provider implements a specific method. Conversely, pairing a client implementing `javax.jms.ConnectionFactory` with a variable typed `jakarta.jms.ConnectionFactory` will not work even though method names match.

### 2.3. Distinguishing Standard Async Send from Classic's Transport Option

Two terms are frequently confused:

1. **JMS 2.0 asynchronous send:** calls `setAsync(CompletionListener)`; the send outcome is delivered via `onCompletion(Message)` or `onException(Message, Exception)`.
2. **Classic `useAsyncSend=true`:** an ActiveMQ Classic-specific transport option allowing the client to send certain commands without synchronously awaiting a broker response. It is **not equivalent** to implementing the JMS 2.0 `CompletionListener` API.

For example, the URI `tcp://localhost:61616?jms.useAsyncSend=true` is a Classic-specific configuration. For non-transacted persistent messages, Classic's default synchronous mode relates directly to broker persistence confirmation; changing the send mode alters the guarantees the application observes on failure. Do not use this option as a substitute for a callback contract that the application relies upon.

## 3. Support Matrix to Check Before Selecting APIs

The following table is based on **ActiveMQ Classic's official implementation tracking table** and **Artemis's JMS documentation and examples** at the time of writing. "In progress" means **do not assume stable support**; check release notes and run a probe against the exact deployed version.

| Line / Version | Typical Namespace/Client | `JMSContext` | `setAsync(CompletionListener)` | Shared Topic Subscriptions |
| --- | --- | --- | --- | --- |
| **Classic before 5.18.0** | Primarily `javax.jms`, JMS 1.1 | Should not assume full implementation | Should not assume | Should not assume |
| **Classic 5.18.0+ (5.18.x branch)** | `activemq-client` with `javax.jms` | **Available from 5.18.0** | Not confirmed complete in Classic feature table | Not confirmed complete in Classic feature table |
| **Classic 5.18.1+ with transition client** | `activemq-client-jakarta`, `jakarta.jms` | Has Simplified API; **remote-only** client | Must verify against corresponding Classic behavior | Must verify against corresponding Classic behavior |
| **Classic 6.x** | `activemq-client` using `jakarta.jms` | Available | Official table notes work/PRs with target **6.5.0**; do not treat target as completed | Official table notes work/PRs with target **7.0.0**; do not treat target as completed |
| **Artemis 2.x** | `artemis-jms-client` (`javax`) or `artemis-jakarta-client` (`jakarta`), pick matching version | Available | Available; has `jms-completion-listener` example | Available; has `jms-shared-consumer` example |

Additional Classic milestones highlight **per-method** differences:

- **5.18.0:** official table marks `JMSContext`, `JMSConsumer`, `JMSProducer`, and conversion to `JMSRuntimeException` as complete (AMQ-8322).
- **6.4.0:** official table marks the `JMSConsumer.receiveBody(Class<T>)` group (AMQ-8464) and `JMSContext` in pooled connection factories (AMQ-9451) as complete. Therefore, examples compatible with 5.18.x should use `receive()` and read `TextMessage` instead of assuming `receiveBody(...)`.
- **6.5.0 / 7.0.0:** these are **target versions** displayed for async send callbacks / shared consumers, not proof that the feature already ships in the artifact your application uses. Check status columns, release notes, issues, and runtime probes.

Regarding namespaces:

- Classic 5.18.x: `activemq-client` uses `javax.jms`. Starting from 5.18.1, `activemq-client-jakarta` is available for `jakarta.jms` apps connecting to remote brokers; per Classic docs, do not load it in the same JVM as `javax` clients/brokers from the same line, and do not use embedded broker/`vm://` with the transition variant.
- Classic 6.x: uses `activemq-client` with `jakarta.jms`; the transition module `activemq-client-jakarta` was removed.
- Artemis: choose **one** of the two `javax`/`jakarta` clients matching the application. From **Artemis 2.50.0**, the official Maven `groupId` changed from `org.apache.activemq` to `org.apache.artemis`; projects on older Artemis versions must check the correct `groupId` for their release.

**Selection conclusion:** if the problem strictly requires `CompletionListener` or `createSharedDurableConsumer`, Artemis offers documented working examples out of the box. If your system runs Classic, verify the exact version before designing around those APIs; you can consider Classic queues or Virtual Topics as an alternative architecture.

## 4. Repeatable Compatibility Verification Process

A "supported" result is trustworthy only when it answers four questions: **Which API? Which client implementation? Which broker/protocol? Which behaviors were tested?**

### Step 1: Lock Down Actual Runtime Versions

Record clearly:

```text
JDK:                 17
Application API:     javax.jms 2.0  OR  jakarta.jms 3.x
Client artifact:     groupId:artifactId:version
Broker:              Classic/Artemis + exact version
Protocol/URL:        OpenWire, Artemis Core, AMQP 1.0... + URL
Environment:         Java SE, Spring, Jakarta EE container; XA/transactions?
Broker permissions:  connect, create destination, consume, send
```

Inspect resolved dependencies with Maven:

```bash
mvn dependency:tree
```

Look for `activemq-client`, `activemq-client-jakarta`, `artemis-jms-client`, `artemis-jakarta-client`, and `javax.jms`/`jakarta.jms` API jars. Specifically eliminate cases where **two implementations with conflicting namespaces** or multiple JMS API versions are loaded together.

### Step 2: Check Documentation for the **Exact** Client Version

Read Classic's JMS 2.0 support table or Artemis's versioned documentation/release notes. For features still tracked as open issues/PRs, a "target" status is insufficient for production deployment.

An Artemis broker supporting shared subscriptions will not make an unimplemented method in a **Classic client jar** magically work. You must identify the exact `ConnectionFactory` implementation inside the JVM.

### Step 3: Compile and Run Probes Against a Test Broker

Test sequentially:

1. Create a `JMSContext`, send, and receive a `TextMessage`.
2. Call `setAsync(CompletionListener)`, wait for the callback, check for errors, and confirm the message actually reached the queue.
3. Create **two separate contexts** using the same shared subscription name on a topic, publish multiple messages, and verify the group receives each ID only once in total.
4. If messages must be retained while consumers are disconnected, separately test `createSharedDurableConsumer` via a "subscribe → offline → publish → reconnect → receive" cycle.

Do not probe directly against business topics/queues: probes can create subscriptions, inject test data, or grow backlogs. Use dedicated test destinations with proper permissions and cleanup policies.

### Step 4: Classify Errors Properly

| Symptom | Interpretation to Check |
| --- | --- |
| `cannot find symbol: JMSContext` at compile time | Missing/wrong API jar or using JMS 1.1 API |
| `ClassNotFoundException` for `jakarta.jms.*` | Missing Jakarta dependency, wrong packaging, or wrong classpath |
| `NoSuchMethodError` / `AbstractMethodError` | API and provider implementation mismatch in version/ABI; do not treat as broker feature rejection |
| `UnsupportedOperationException` on method call | Provider has the interface method but has not implemented the feature in the running version |
| `JMSRuntimeException` / `JMSSecurityRuntimeException` | Inspect nested cause, permissions, destination name, connection, or config before concluding "unsupported" |
| Callback reports error or times out | Send failed/did not complete; inspect broker logs, connection, persistence, transactions, and timeouts |
| Both shared consumers receive the same event | Likely created **two differently named subscriptions**; compare `subscriptionName`, `clientID`, and selectors |
| Messages lost when all consumers are offline | Using a **non-durable** subscription; use durable and verify persistence settings to retain backlog |

## 5. Java Practice: Verifying `JMSContext` and Async Send

The examples below use **Artemis 2.57.0** with `jakarta.jms` and Java 17 as a concrete reference combination. An Artemis broker must be running at `tcp://localhost:61616` with appropriate credentials/permissions. When using Classic, **update the dependency, imports, and `ConnectionFactory` accordingly**, then re-run to observe feature differences.

### 5.1. Maven Dependency

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.artemis</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>2.57.0</version>
    </dependency>
</dependencies>
```

Keep in mind when switching stacks:

| Scenario | Appropriate Artifact | Imports |
| --- | --- | --- |
| Artemis 2.50.0 or later, Jakarta | `org.apache.artemis:artemis-jakarta-client` | `jakarta.jms.*` |
| Artemis 2.50.0 or later, JMS 2.0 | `org.apache.artemis:artemis-jms-client` | `javax.jms.*` |
| Artemis before 2.50.0 | `org.apache.activemq:artemis-jms-client` or `artemis-jakarta-client` if provided in that release | Depends on artifact |
| Standard Classic 5.18.x | `org.apache.activemq:activemq-client` | `javax.jms.*` |
| Transition Classic 5.18.1+ | `org.apache.activemq:activemq-client-jakarta` | `jakarta.jms.*` |
| Classic 6.x | `org.apache.activemq:activemq-client` | `jakarta.jms.*` |

Actual versions must use **specific release numbers** aligned with project upgrade policies. Do not mix the `javax` and `jakarta` Artemis clients in the same example.

### 5.2. First Probe: How Far Does `JMSContext` Work?

```java
import jakarta.jms.*;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ContextProbe {
    public static void main(String[] args) throws Exception {
        String url = args.length == 0
                ? "tcp://localhost:61616"
                : args[0];
        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        try (JMSContext context =
                     factory.createContext(JMSContext.AUTO_ACKNOWLEDGE)) {
            // TemporaryQueue is automatically cleaned up when the connection closes.
            TemporaryQueue queue = context.createTemporaryQueue();
            JMSConsumer consumer = context.createConsumer(queue);

            context.createProducer().send(queue, "probe-context");
            Message received = consumer.receive(5_000);

            if (!(received instanceof TextMessage)) {
                throw new IllegalStateException("Did not receive TextMessage");
            }

            String body = ((TextMessage) received).getText();
            if (!"probe-context".equals(body)) {
                throw new IllegalStateException("Wrong payload: " + body);
            }

            System.out.println("JMSContext: PASS");
        }
    }
}
```

Intentional design note: the example uses `receive()` and `TextMessage.getText()` instead of `receiveBody(String.class)` so it can also evaluate Classic versions that have `JMSContext` but have not yet implemented every `JMSConsumer` method.

A passing `JMSContext` test **does not imply** async send or shared subscriptions also work. Test each independently.

### 5.3. Second Probe: Async Send with Callback

```java
import jakarta.jms.*;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class AsyncSendProbe {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://localhost:61616");

        CountDownLatch completed = new CountDownLatch(1);
        AtomicReference<Exception> sendFailure = new AtomicReference<>();

        try (JMSContext context =
                     factory.createContext(JMSContext.AUTO_ACKNOWLEDGE)) {
            TemporaryQueue queue = context.createTemporaryQueue();
            JMSConsumer consumer = context.createConsumer(queue);

            CompletionListener listener = new CompletionListener() {
                @Override
                public void onCompletion(Message message) {
                    completed.countDown();
                }

                @Override
                public void onException(Message message, Exception exception) {
                    sendFailure.set(exception);
                    completed.countDown();
                }
            };

            JMSProducer producer = context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setAsync(listener);

            producer.send(queue, "order-123");

            if (!completed.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("No callback within 10 seconds");
            }
            if (sendFailure.get() != null) {
                throw new IllegalStateException(
                        "Broker/provider reported send error", sendFailure.get());
            }

            Message received = consumer.receive(5_000);
            if (!(received instanceof TextMessage)
                    || !"order-123".equals(((TextMessage) received).getText())) {
                throw new IllegalStateException("Sent, but expected data was not received");
            }
            System.out.println("Async CompletionListener: PASS");
        }
    }
}
```

If the API is not yet implemented, `setAsync` or `send` may throw `UnsupportedOperationException`. That is a meaningful probe result on that client, **not a reason to turn on `useAsyncSend=true` and claim the API is supported**.

How to interpret callbacks properly:

- `send(...)` returning **does not mean** the message has finished sending; the program must await or track the callback.
- `onCompletion` notifies that the provider's send operation completed per the JMS contract; it **does not confirm** the consumer finished business processing or committed a downstream database.
- `onException` is a separate error path. The thread calling `send` can also throw an exception before any callback runs; production code must handle both.
- Do not read or mutate the same `Message` object after async `send` until the callback completes; the provider may still be updating headers/properties. Do not perform heavy work or close/commit the context directly inside the callback.
- Do not close `JMSContext` or let the application exit before pending sends resolve. Critical flows need timeouts, bounded in-flight counts, controlled retries, and deduplication keys.

**Environment note:** the Jakarta Messaging specification restricts async send calls inside Jakarta EE-managed web/EJB containers. The example above targets Java SE; inside an application server, follow the container-supported transaction and messaging model.

## 6. Java Practice: Testing Shared Topic Subscriptions

### 6.1. How Do Shared Subscriptions Differ from Queues and Regular Subscribers?

Consider topic `orders.events`:

| Consumption Approach | Do Two Billing Replicas Receive the Same Message? | Survives When All Replicas Are Offline? |
| --- | --- | --- |
| Each replica calls `createConsumer(topic)` | **Likely yes:** each replica owns a separate subscription | No, if non-durable |
| Two replicas share `createSharedConsumer(topic, "billing")` | **No** within a single shared subscription on a single delivery pass; broker dispatches to one consumer | No; subscription vanishes when the last consumer closes |
| Two replicas share `createSharedDurableConsumer(topic, "billing")` | **No** within a single shared durable subscription on a single delivery pass | **Yes**; subscription is retained until `unsubscribe` |
| Two replicas read from **one JMS Queue** | Each message is delivered to one consumer on a single delivery pass | Depends on queue/message durability and configuration |
| Classic Virtual Topic + two consumers on the same group queue | Work is shared on the group's queue; other groups get independent copies | Depends on queues, persistence, and Classic-specific config |

"On a single delivery pass" does not mean the system guarantees *exactly once* processing: if a worker fails before acknowledgment/commit, the broker may redeliver that message. Handlers must be **idempotent** by message/business ID.

### 6.2. Shared Non-Durable Probe Using Two `JMSContext` Instances

```java
import jakarta.jms.*;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class SharedConsumerProbe {
    private static void record(Message message, Set<String> received)
            throws JMSException {
        if (message instanceof TextMessage) {
            received.add(((TextMessage) message).getText());
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://localhost:61616");

        String runId = UUID.randomUUID().toString();
        String subscription = "billing_" + runId;
        int expected = 8;

        try (JMSContext worker1 = factory.createContext();
             JMSContext worker2 = factory.createContext();
             JMSContext publisher = factory.createContext()) {

            // Configure a dedicated probe topic separate from real topics.
            Topic topic = publisher.createTopic("probe.shared.orders");

            JMSConsumer c1 =
                    worker1.createSharedConsumer(topic, subscription);
            JMSConsumer c2 =
                    worker2.createSharedConsumer(topic, subscription);

            JMSProducer sender = publisher.createProducer();
            for (int i = 0; i < expected; i++) {
                sender.send(topic, runId + ":" + i);
            }

            Set<String> received = new HashSet<>();
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(12);

            while (received.size() < expected
                    && System.nanoTime() < deadline) {
                Message m1 = c1.receive(250);
                Message m2 = c2.receive(250);
                if (m1 != null) record(m1, received);
                if (m2 != null) record(m2, received);
            }

            if (received.size() != expected) {
                throw new IllegalStateException(
                        "Shared group received " + received.size()
                        + "/" + expected + " messages");
            }
            System.out.println("Shared non-durable: PASS");
            // When both consumers/contexts close, the non-durable subscription disappears.
        }
    }
}
```

This tests **one shared group with two consumers**, not fair load-balancing benchmarks. Do not expect an exact 50% split per consumer; counts depend on prefetch, load, and broker policy. For a stricter test, assert the **exact expected set of IDs**, check for duplicate IDs, and verify a second subscription receives its own copy.

If the method is unsupported in Classic, an error typically occurs right at `createSharedConsumer`. If messages are missing on Artemis, check permissions to create/consume topics, `MULTICAST` routing setup, subscription creation timing, timeouts, and redelivery before concluding the product lacks support.

### 6.3. Shared Durable: Retaining Backlog When No Consumer Remains

A solid verification flow includes:

1. Create a persistent shared durable subscription: `createSharedDurableConsumer(topic, "billing_v1")`.
2. Close **all** consumers for that subscription.
3. Publish `PERSISTENT` messages while no consumer is connected.
4. Recreate one or more consumers with the **same subscription name**, topic, and selector.
5. Verify messages sent during the offline window are received, then acknowledge/commit appropriately.
6. Only when testing finishes and no active consumers remain, call `context.unsubscribe("billing_v1")`.

Core example snippet:

```java
// factory is a ConnectionFactory compatible with the client and broker.
String name = "billing_probe_v1";
String topicName = "probe.durable.orders";

// 1. Register the durable subscription, then close the consumer.
try (JMSContext setup = factory.createContext()) {
    Topic topic = setup.createTopic(topicName);
    setup.createSharedDurableConsumer(topic, name).close();
}

// 2. With no consumers online, send a persistent message.
try (JMSContext publisher = factory.createContext()) {
    publisher.createProducer()
            .setDeliveryMode(DeliveryMode.PERSISTENT)
            .send(publisher.createTopic(topicName), "order-offline-1");
}

// 3. Two workers reopen the same subscription together.
try (JMSContext workerA = factory.createContext();
     JMSContext workerB = factory.createContext()) {
    Topic topic = workerA.createTopic(topicName);
    JMSConsumer a = workerA.createSharedDurableConsumer(topic, name);
    JMSConsumer b = workerB.createSharedDurableConsumer(topic, name);

    Message m = a.receive(1_000);
    if (m == null) m = b.receive(1_000);
    if (m == null) throw new IllegalStateException("Lost offline backlog");

    a.close();
    b.close();
}

// 4. Clean up the demo subscription after all consumers are closed.
try (JMSContext admin = factory.createContext()) {
    admin.unsubscribe(name);
}
```

This snippet demonstrates subscription **lifecycle**; use `try/finally` in real probes to clean up test state if a step fails. In production applications, **do not automatically call `unsubscribe` whenever a worker stops**, because doing so deletes the durable subscription itself along with any pending backlog.

Per the JMS 2.0 specification, a shared subscription is identified by **name and `clientID` if set**. For shared durable subscriptions, `clientID` is **optional**, unlike unshared durable subscriptions. If a system sets `clientID`, all connections joining the same subscription must use the proper identifier per provider rules; never generate random clientIDs on each restart. Consumers sharing a subscription must agree on the topic and message selector.

### 6.4. Behind Shared Subscriptions on Artemis

Artemis uses the **address + queue + routing type** model:

- A JMS topic typically corresponds to an address with `MULTICAST` routing; each subscription is represented by a queue bound to that address.
- Two consumers on the **same subscription queue** compete for messages, so one copy of a message for that subscription goes to one consumer.
- Two differently named subscriptions get two queues; messages are multicast to each queue, satisfying the requirement for billing and analytics to receive independently.
- Subscription durability determines whether the queue/backlog remains when no consumer is attached.

Therefore, when troubleshooting, inspect **address, routing type, subscription queue, consumer count, message count, and delivering count** in the Artemis Console rather than checking only the topic name.

## 7. When You Must Continue Using ActiveMQ Classic

Classic offers the **Virtual Topics** model to achieve "fan-out to multiple groups, compete within each group" without relying on JMS 2.0 shared consumers:

```text
Producer -> Topic: VirtualTopic.Orders
                       |
          +------------+----------------+
          |                             |
Queue: Consumer.Billing.VirtualTopic.Orders
Queue: Consumer.Analytics.VirtualTopic.Orders
          |                             |
   +------+-------+                 analytics-1
   |              |
billing-1      billing-2
```

In Classic JMS code, a producer sends to `Topic("VirtualTopic.Orders")`; billing group consumers all read from `Queue("Consumer.Billing.VirtualTopic.Orders")`. The analytics group uses its own queue. This is an **ActiveMQ Classic convention/mechanism**, not a JMS 2.0 `createSharedConsumer` call, so broker configuration and migration require separate verification.

If you only need one worker group sharing work and **do not** need group-level fan-out, a standard JMS queue may be simpler. If you need portable standard JMS shared durable subscriptions across providers, choose a client/broker that genuinely implements the standard and run compatibility tests before going to production.

## 8. Common Operational Pitfalls

### 8.1. Confusing "Has the Interface" with "Has the Behavior"

An API library containing `JMSContext.createSharedConsumer` can compile cleanly while the implementation throws `UnsupportedOperationException`. Acceptance criteria must include **compile + object creation + send/receive behavior + callbacks + network errors/disconnects** on the real version.

### 8.2. Confusing "Async Send Succeeded" with "Processed Exactly Once"

A successful send callback only describes state on the producer/provider side. A consumer can still fail and cause redelivery. For payment/order workflows, use appropriately scoped transactions, idempotency keys, bounded retries, and a DLQ. When updating a database and emitting an event, consider a **transactional outbox** to prevent divergence between the two systems.

### 8.3. Confusing Shared Non-Durable with Shared Durable

A shared non-durable subscription is deleted when the last consumer leaves; subsequent events may not be retained for the group. To reduce event loss when deploying across all replicas, use shared **durable** subscriptions, persistence, and appropriate expiration/retention policies.

### 8.4. Sharing One `JMSContext` Across Multiple Threads

`JMSContext` simplifies the API, but it does not make a JMS session thread-safe. Each consuming thread should have its own session/context. With multiple shared consumers, each replica or worker gets its own consumer and context using the shared subscription name.

### 8.5. Forgetting Selectors and Subscription Identity

Using the same `subscriptionName` with a different topic or selector can be rejected or cause the subscription to be replaced under certain conditions. Manage stable subscription names by **service/group + environment + contract version**, e.g., `billing-prod-v1`. If `clientID` is used, document its role in subscription identity and reconnect behavior.

### 8.6. Testing in a Non-Equivalent Environment

Results in Java SE differ from a Jakarta EE container in transaction handling, connection management, and permitted APIs. Furthermore, destination auto-create permissions, `MULTICAST` configuration, prefetch/consumer windows, broker failover, and persistence all affect outcomes. Test in the actual target mode or document the differences explicitly.

## 9. Pre-Deployment Acceptance Checklist

- [ ] Recorded broker version, client artifact, Java version, and namespace (`javax` or `jakarta`).
- [ ] Confirmed `ConnectionFactory` belongs to the intended implementation; verified dependency tree has no conflicts.
- [ ] Ran `JMSContext` probe and received `TextMessage` on a test broker.
- [ ] If using async send, verified both success callbacks and failure signals under simulated disconnects; configured timeouts and in-flight limits.
- [ ] If using shared subscriptions, verified two consumers open the same subscription without duplicating messages between them on a delivery pass, while another group receives its own copy.
- [ ] If offline backlog is needed, tested shared durable across disconnect/reconnect cycles; ensured `unsubscribe` is not called on normal shutdown.
- [ ] Verified acknowledgment, rollback/redelivery, duplicate handling, DLQ, access permissions, and backlog monitoring.
- [ ] Reviewed release notes/issues for the exact target version when upgrading; did not rely solely on major/minor numbers.

## 10. Self-Check Questions

1. Why can a project with `jakarta.jms.JMSContext` in its dependencies still throw `UnsupportedOperationException` when calling `setAsync`?
2. How does Classic's `useAsyncSend=true` differ from `JMSProducer.setAsync(CompletionListener)`?
3. When billing has three replicas sharing work and analytics needs its own copy of events, how should shared subscriptions or queues be used?
4. Why can `createSharedDurableConsumer` recover messages sent while no workers are running, whereas `createSharedConsumer` cannot?
5. When upgrading Artemis from an older branch to 2.50.0+, which Maven metadata must be updated and why?
6. Does the `onCompletion` callback confirm that the consumer's database transaction has committed?

**Answer hints:** (1) The API jar and provider implementation are two separate layers; (2) one is a Classic-specific transport option while the other is a standard callback contract; (3) one shared subscription/queue for billing, a separate subscription/queue for analytics; (4) subscription lifecycle and persistence; (5) `groupId` changed to `org.apache.artemis`; (6) no.

## 11. Reference Documentation

1. [Apache ActiveMQ Classic — Jakarta Messaging 3.1 & JMS 2.0 Support](https://activemq.apache.org/components/classic/documentation/jms2): per-feature table, target versions, and implementation status.
2. [ActiveMQ Classic — Async Sends](https://activemq.apache.org/components/classic/documentation/async-sends): Classic-specific synchronous/asynchronous send behavior.
3. [Apache Artemis — JMS/Jakarta Client Classpath](https://artemis.apache.org/components/artemis/documentation/latest/client-classpath): how to choose Maven clients for both namespaces.
4. [Apache Artemis — Maven GroupId Migration](https://artemis.apache.org/artemis-tlp-groupid-migration): transition from `org.apache.activemq` to `org.apache.artemis` at 2.50.0.
5. [Apache Artemis — Examples](https://artemis.apache.org/components/artemis/documentation/latest/examples.html): `jms-context`, `jms-completion-listener`, and `jms-shared-consumer` examples.
6. [Apache Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): mapping topic subscriptions to multicast addresses/queues.
7. [Jakarta Messaging 3.1 Specification](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html): standard contract for async send, shared non-durable/durable subscriptions, lifecycle, and `clientID`.

> **Remember:** Versioned support documentation is the starting point; **behavioral testing on your exact client, broker, and runtime** is the final basis for enabling a feature.
