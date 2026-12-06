# JMSDeliveryMode, JMSPriority, JMSExpiration, and Redelivery Status

## 1. Reading message lifecycle-control headers correctly

In the **Message Design** chapter for ActiveMQ Classic and Artemis, the four information groups below answer different questions about **a JMS message**:

| Header/property on message | Question to answer | Who sets or updates it? |
| --- | --- | --- |
| **JMSDeliveryMode** | Which delivery durability effort should the broker apply across failures? | Producer requests **PERSISTENT** or **NON_PERSISTENT**; provider sets the header on send |
| **JMSPriority** | What relative priority should the message get when scheduling dispatch? | Producer requests level **0–9**; provider/broker applies it per policy |
| **JMSExpiration** | From what time is the message no longer valid for continued delivery? | Provider computes from **time-to-live (TTL)** at send time, unless broker policy adjusts it |
| **JMSRedelivered** | Does the provider indicate this message is being redelivered? | Provider/broker updates on redelivery |
| **JMSXDeliveryCount** | How many times has the message been delivered according to the provider's counter? | Provider/broker updates; it is a **JMSX property**, not a standard JMS header with its own getter |

These four groups **do not replace one another**. **PERSISTENT** does not stop a message from hitting its TTL; **high priority** does not guarantee success; **`JMSRedelivered=true`** does not prove business logic ran previously; and **`JMSXDeliveryCount`** cannot substitute for an application idempotency key.

For example, an **OrderPaid** message has:

~~~text
JMSDeliveryMode     = PERSISTENT (2)
JMSPriority         = 8
JMSExpiration       = 0
JMSRedelivered      = false      (first receipt)
JMSXDeliveryCount   = 1          (when supplied by provider)
businessEventId     = "pay-932"  (application property)
~~~

The first fields are **QoS/metadata managed by the JMS provider**. **businessEventId** is an application-set property identifying the exact same business event across both **broker redelivery** and **producer resends caused by ambiguous send outcomes**.

~~~mermaid
flowchart TD
    P["Producer sets delivery mode, priority, TTL"] --> S["JMS provider sends message"]
    S --> B["Broker routes to queue/subscription"]
    B --> E{"Expired at delivery check time?"}
    E -- Yes --> X["Expire / expiry handling per policy"]
    E -- No --> D["Dispatch to consumer"]
    D --> R{"Consumer confirms success?"}
    R -- Yes --> A["ACK / commit: delivery complete"]
    R -- No --> Q{"Redelivery still permitted?"}
    Q -- Yes --> RE["Redelivery: update status and delivery count"]
    RE --> E
    Q -- No --> DLQ["Dead-letter per policy"]
~~~

This diagram shows the **logical** flow. How Artemis and Classic implement expiry, delays, DLQs, storage, and delivery counting can vary by version, protocol, and configuration. A message may also be published to a **topic** and fan out into deliveries across multiple subscriptions; each subscription has independent ACK, retry, and backlog state.

## 2. JMSDeliveryMode: requested durability, not business outcome

JMS defines two delivery mode constants:

| Java constant | Value | Practical meaning |
| --- | ---: | --- |
| **DeliveryMode.NON_PERSISTENT** | **1** | Accepts durability trade-offs for lower overhead; provider may lose messages on certain failures |
| **DeliveryMode.PERSISTENT** | **2** | Requests the JMS provider guarantee message durability per its persistence contract and configuration |

In JMS, **PERSISTENT** is the default producer mode unless configured otherwise. Even so, applications should **set critical modes explicitly** so reviewers can clearly see the business decision.

### Setting mode with JMSProducer (Jakarta Messaging)

~~~java
import jakarta.jms.DeliveryMode;

// context is a JMSContext created from a connection factory.
context.createProducer()
       .setDeliveryMode(DeliveryMode.PERSISTENT)
       .send(queue, textMessage);
~~~

Or with **MessageProducer** in the classic API:

~~~java
// session/queue already created.
MessageProducer producer = session.createProducer(queue);
producer.setDeliveryMode(DeliveryMode.NON_PERSISTENT);
producer.send(message);
~~~

You can also specify **mode per send call** instead of mutating shared producer configuration:

~~~java
// Classic javax.jms or Jakarta JMS legacy API both provide this overload.
producer.send(queue, message,
              DeliveryMode.PERSISTENT,
              7,       // priority
              30_000L  // TTL, milliseconds
);
~~~

After receiving, the consumer inspects:

~~~java
int mode = receivedMessage.getJMSDeliveryMode();
boolean persistent = (mode == DeliveryMode.PERSISTENT);
~~~

Do not arbitrarily call **message.setJMSDeliveryMode(...)** expecting the broker to honor it on send: **delivery mode must be set via the producer/send API options**. The JMS provider writes the final send metadata.

### How far does PERSISTENT guarantee durability?

PERSISTENT increases the survivability of **messages accepted and persisted by the broker per policy**, yet you must distinguish:

1. **Broker received the message** vs. **producer received the send/commit response**.
2. **Broker persisted the message to disk** vs. **system has replication/HA** to survive host or disk loss.
3. **Message remains in the queue** vs. **consumer completed its side effects**.
4. **JMS transaction committed** vs. **external database transaction committed**.

A persistent message can still **expire by TTL**, move to a DLQ per error policy, be purged by an admin, or hit retention/storage limits. If the broker or client uses asynchronous sends or transactions, understand the exact **send acknowledgment point** provided by that configuration.

**Never use PERSISTENT to claim "exactly-once business processing."** If a consumer commits to a DB and loses connection before JMS ACK, the broker can redeliver. If a producer times out after broker receipt but before seeing the reply, the producer can resend a duplicate under a **new `JMSMessageID`**.

### When to use NON_PERSISTENT?

Use it for regenerable or loss-tolerant data, such as per-second temperature readings, live vehicle coordinates, or online presence status. Even with `NON_PERSISTENT`, a broker may **buffer in memory** or apply paging policies; never assume messages can never touch disk under any configuration.

Choose the mode based on **the business impact of loss** rather than throughput benchmarks alone. Generally prefer `PERSISTENT` for order changes, payments, inventory, or commands that must execute accurately, combined with durable queues/subscriptions, transactions, and idempotency.

## 3. JMSPriority: dispatch preference, not strict global FIFO

**JMSPriority** is an integer from **0 to 9**, defaulting to **4**. JMS divides priorities into lower (**0–4**) and higher (**5–9**); the broker **may** consider priority when choosing messages to dispatch. In many implementations, higher-priority messages waiting in a queue are served sooner, but there is **no absolute global ordering guarantee** across all schedules and configurations.

~~~java
context.createProducer()
       .setPriority(9)
       .send(queue, urgentMessage);

context.createProducer()
       .setPriority(1)
       .send(queue, routineMessage);
~~~

If a consumer already received or the broker already dispatched a low-priority message into a prefetch buffer before the high-priority message was sent, high priority **does not preempt in-flight work**. Multiple producers, multiple consumers, redeliveries, message groups, caches, paging, and transactions also cause completion order to diverge from priority order.

### Queue illustration

A queue holds three messages, all waiting **before** the consumer starts:

| Message | Priority | Enqueue time | Realistic expectation |
| --- | ---: | --- | --- |
| M1: Daily report | 1 | 09:00:00 | May be processed after urgent messages |
| M2: Order needing review | 8 | 09:00:01 | Likely selected before M1 if broker supports priority |
| M3: Device alert | 9 | 09:00:02 | Likely selected early |

This is a **scheduling preference**, not a requirement that the broker always deliver **M3 → M2 → M1**. If a consumer prefetches M1 before M3 arrives, the application may finish M1 first. Never use `JMSPriority` to enforce a business rule like "OrderCancelled must arrive before OrderPaid."

### Priority is not a deadline

A **priority 9** message whose **JMSExpiration** has passed should not be delivered merely because its priority is high. Conversely, a **priority 0** message whose TTL has not expired can still be received. To isolate critical work from slow tasks, consider **separate queues + dedicated consumer capacity/SLOs** rather than expecting priority alone to coordinate mixed workloads cleanly.

**Starvation** must also be watched: a continuous stream of high-priority messages can starve low-priority messages indefinitely. Monitor oldest-message age by priority and test under realistic load.

## 4. JMSExpiration: absolute timestamp derived from TTL

**TTL (time-to-live)** is a send-time option, typically in **milliseconds**. **JMSExpiration** is an **absolute timestamp** (milliseconds since the Unix epoch) calculated by the JMS provider at send time; if TTL is **0**, **JMSExpiration = 0**, meaning no JMS TTL expiration.

~~~java
// TTL: 15 seconds.
context.createProducer()
       .setTimeToLive(15_000L)
       .send(queue, message);
~~~

In standard logic:

~~~text
JMSExpiration ≈ time provider executes send + TTL

If sent at 10:00:00.000 and TTL = 15_000 ms:
JMSExpiration is roughly 10:00:15.000.

If TTL = 0:
JMSExpiration = 0 (no JMS TTL deadline).
~~~

**Do not recompute expiration using the consumer's clock** and treat it as the standard header; read **message.getJMSExpiration()**. Send timestamp (`JMSTimestamp`) and expiration are related in normal setups, yet can be affected by disabled timestamps or provider/broker policies. Absolute business deadlines may also differ from JMS TTL.

### TTL starts at send time, not consumer receive time

Suppose:

- Producer sends M1 at **10:00:00** with a **5-second** TTL.
- The queue has a backlog; the consumer becomes ready at **10:00:07**.
- Even if sent as **PERSISTENT**, M1 is past its JMS deadline; the provider can trigger **expiration** and avoid delivering it as a live message.

Conversely, a message **delivered successfully before expiration** may still be mid-processing in the consumer after expiration passes. The broker cannot automatically roll back an already-started database transaction just because TTL elapsed. For strict business deadlines (such as OTP codes or quote requests), the consumer should also check a business deadline in the payload/headers and guard transactions before committing side effects.

### Expiration does not mean routing to a DLQ

- **Expiration**: message exceeded TTL; the broker may **discard** it or move it to an **expiry address/queue** depending on configuration.
- **Dead-letter**: message was delivered, failed processing, and hit retry/dead-letter thresholds per policy.
- **Rollback/redelivery**: message was not ACKed and the broker can redeliver if still valid and within retry limits.

In **Artemis**, `expiry-address` and `dead-letter-address` are **two separate settings**. In **ActiveMQ Classic**, expired-message handling and dead-letter strategies also depend on policy. Never interpret "message vanished from queue" as "must be sitting in the DLQ."

### TTL may not suit every SLA

If an event must be processed **eventually**, a short TTL can drop business data during a consumer outage. For payments or reconcilable tasks, teams typically use **PERSISTENT + TTL 0** (or a TTL aligned with data retention policy) plus an explicit **business deadline**. If past deadline, the consumer decides to reject or compensate rather than letting the broker silently expire it while preserving auditability.

## 5. JMSRedelivered: indicator that a message was previously delivered

**JMSRedelivered** is a **boolean header** set by the JMS provider when a message is being redelivered after an incomplete delivery per broker/client mechanics. On the consumer, read it via:

~~~java
boolean redelivered = message.getJMSRedelivered();
~~~

Commonly observed:

- **false** on first delivery.
- **true** on redelivery after rollback, session recover, connection failure, or provider redelivery triggers.

**`JMSRedelivered=true` does not mean side effects already ran.** The consumer might have crashed before parsing the payload or starting a database transaction. This flag is solely a signal about **broker delivery lifecycle**, not a business receipt.

### JMSXDeliveryCount: delivery attempts per provider

This is a **message property**, accessed through the JMS property API:

~~~java
if (message.propertyExists("JMSXDeliveryCount")) {
    int attempts = message.getIntProperty("JMSXDeliveryCount");
    System.out.println("JMSXDeliveryCount=" + attempts);
}
~~~

In many modern Artemis/Classic clients, the value is typically **1** on the first delivery and **2** on the second. Verify your provider/client version and redelivery policy; never treat this property as an exact count of how many times **your business handler executed**. A message can be dispatched, rolled back, and redelivered before business logic even starts.

Comparison table:

| Observation at consumer | What you can infer | What you **cannot** infer |
| --- | --- | --- |
| **JMSRedelivered=false** | Provider did not mark this as a redelivery | The business message was never sent by the producer before |
| **JMSRedelivered=true** | Provider treats this as a repeated delivery | The database definitely committed last time |
| **JMSXDeliveryCount=3** | Provider recorded three deliveries per its rules | Business handler ran and failed exactly three times |
| **JMSMessageID** unchanged across redelivery | Usually seeing the same JMS message redelivered by the broker | This is a unique business key across all producer retries |
| **businessEventId** repeated across two `JMSMessageID`s | Producer likely emitted two JMS messages for the same event | The broker necessarily malfunctioned |

**Distinguishing producer retry from broker redelivery:**

~~~mermaid
flowchart TD
    E["One business event: businessEventId=pay-932"] --> P["Producer send"]
    P --> M1["JMS Message A / JMSMessageID=A"]
    M1 --> B["Broker delivery attempt 1"]
    B --> F["Consumer rollback / crash before ACK"]
    F --> R["Broker redelivers JMS A<br/>JMSRedelivered=true"]
    P --> T["Producer timeout: send outcome unknown?"]
    T --> P2["Producer resends same businessEventId"]
    P2 --> M2["JMS Message B / JMSMessageID=B"]
~~~

The **redelivery branch** can keep the same message A's `JMSMessageID` and increment delivery count. The **producer retry branch** can create a brand-new message B with **`JMSRedelivered=false`** on its first delivery despite carrying a **duplicate business event**. Therefore, always use a stable **`businessEventId`/`eventId`** for idempotency rather than relying solely on the redelivered flag.

## 6. Interactions among expiration, persistence, priority, and redelivery

Predicting outcomes requires combining all four factors with timing and queue state:

| Scenario | JMSDeliveryMode | Priority | TTL | Expected behavior |
| --- | --- | ---: | ---: | --- |
| OrderPaid requiring processing and reconciliation | PERSISTENT | 4–7 per SLA | 0 or long per policy | Retains backlog appropriately; still needs retry and idempotency |
| Continuous GPS telemetry updates | NON_PERSISTENT | 2 | 2 seconds | Stale updates expire; app reads latest state |
| Alert needing prompt attention | PERSISTENT | 9 | 30 seconds | May be prioritized, but not delivered after expiry |
| Queue backlogged while consumer is offline | PERSISTENT | 9 | 5 seconds | PERSISTENT does not save messages once TTL elapses |
| Consumer rolls back near TTL boundary | PERSISTENT | 4 | 2 seconds | Redelivery may not happen if message already expired |
| Producer times out and retries same event | PERSISTENT | 4 | 0 | Can yield **two JMS messages**, each with its own delivery count |

Priority ordering applies only among **messages still eligible for delivery**. Expiration governs time validity, whereas redelivery reflects delivery history; a single message can have **priority 9** and **`JMSRedelivered=true`** simultaneously.

### Race condition: TTL can expire between deliveries

Suppose a message has a **10-second TTL**, is first received after 7 seconds, fails and rolls back after 2 seconds, and the broker has a **3-second redelivery delay**. When the broker tries to redeliver, the clock has passed expiration. Depending on how expiration policy is applied, the message may be treated as expired instead of being redelivered. Never rely on **`max-delivery-attempts=5`** to promise 5 attempts if TTL can cut them short.

### High priority cannot fix an overloaded consumer

If a worker processes one message per minute while producers send 100 per minute, raising `JMSPriority` from 4 to 9 on every message adds zero throughput. To improve latency, adjust consumer concurrency, prefetch sizing, rate limiting, queue separation, or downstream bottlenecks; priority only defines relative dispatch order.

## 7. Artemis configuration: verifiable retry, DLQ, and expiry

Artemis configures these behaviors via **address-settings**. An example matching demo queues/addresses starting with **`lab.headers.`**, placed inside the existing **`address-settings`** section of **`broker.xml`**:

~~~xml
<address-setting match="lab.headers.#">
    <dead-letter-address>DLQ</dead-letter-address>
    <expiry-address>ExpiryQueue</expiry-address>

    <redelivery-delay>2000</redelivery-delay>
    <redelivery-multiplier>2.0</redelivery-multiplier>
    <max-redelivery-delay>10000</max-redelivery-delay>
    <max-delivery-attempts>4</max-delivery-attempts>
</address-setting>
~~~

If the broker does not yet define DLQ and expiry destinations, an illustrative **ANYCAST** address/queue configuration under **`addresses`** could be:

~~~xml
<address name="DLQ">
    <anycast>
        <queue name="DLQ" durable="true"/>
    </anycast>
</address>
<address name="ExpiryQueue">
    <anycast>
        <queue name="ExpiryQueue" durable="true"/>
    </anycast>
</address>
~~~

These are **XML snippets to merge into an existing `broker.xml`**, not a standalone config file; verify against your Artemis instance's schema and configuration. Expiry/DLQ targets may already exist from your image or default policy; do not declare duplicates without checking first.

Key effects:

- **redelivery-delay**: wait before redelivery, preventing tight rollback loops.
- **redelivery-multiplier** and **max-redelivery-delay**: control backoff across repeated failures.
- **max-delivery-attempts**: failure threshold before applying the dead-letter policy.
- **dead-letter-address**: where failed messages go once the threshold is reached.
- **expiry-address**: where expired messages can be routed.

**These settings do not alter `JMSPriority` or invent a TTL automatically.** TTL is set by the producer via **`setTimeToLive`**; the broker may have additional policies overriding expiration by release and address, so keep producer requests distinct from broker overrides.

### Console checks to verify

| Action | Observation to check |
| --- | --- |
| Send message with very short TTL and no consumer | Message leaves source queue after expiration; if expiry policy applies, appears in `ExpiryQueue` |
| Roll back an unexpired message | **`JMSRedelivered`/`JMSXDeliveryCount`** update on redelivery |
| Roll back repeatedly up to threshold | Message moves to DLQ if configured and permitted |
| Send priority 1 and 9 to same queue before consumer connects | Observe receive order; do not treat one run's order as a strict guarantee |
| Restart broker with pending PERSISTENT message | Message survives restart if queue/storage/delivery mode support durability |

Artemis can **process expiry via periodic scans or at receive/dispatch time**, so queue metrics and the moment a message appears in the expiry queue may not align to an exact millisecond. Observe over a time window and inspect logs and policies.

## 8. ActiveMQ Classic: client redelivery policy vs. Artemis address-settings

With **ActiveMQ Classic**, JMS applications use **ActiveMQConnectionFactory** and can configure **RedeliveryPolicy** on the client, for example:

~~~java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

RedeliveryPolicy policy = factory.getRedeliveryPolicy();
policy.setInitialRedeliveryDelay(1000L);
policy.setRedeliveryDelay(2000L);
policy.setUseExponentialBackOff(true);
policy.setBackOffMultiplier(2.0);
policy.setMaximumRedeliveries(4);
~~~

Configure the policy **before creating a Connection**. In Classic, client-side redelivery coordinates with the broker's dead-letter strategy; once the client exceeds its threshold, it can send a poison acknowledgment so the broker moves the message per DLQ policy. Inspect broker **`destinationPolicy`/`deadLetterStrategy`** to verify the exact DLQ queue and expired-message handling.

Scope comparison:

- **Artemis:** typically tunes redelivery, DLQ, and expiry via **broker-side `address-settings`**.
- **Classic:** uses **client-side `RedeliveryPolicy`** alongside **broker-side `deadLetterStrategy`**. Changing client policy is not equivalent to changing the broker's DLQ destination.
- For both: **`JMSRedelivered`/`JMSXDeliveryCount`** are what the application **observes upon receipt**, not a reliable business counter across producer retries.

Never copy Artemis XML into a Classic configuration or assume Classic's **ActiveMQConnectionFactory** supports every Artemis option.

## 9. Java/JMS hands-on on Artemis: printing headers and triggering real redelivery

The example below uses **Jakarta Messaging** on ActiveMQ Artemis. It supports three modes:

- **redelivery:** send a PERSISTENT message, print headers, **roll back** the first receipt, read again, then **commit**.
- **expiry:** send a message with a short TTL, wait past expiration before opening the consumer, and verify it is not received as a live message.
- **priority:** send low- and high-priority messages **before opening the consumer**, observe the actual order chosen by the broker, **without asserting high priority must arrive first**.

### 9.1. Prerequisites

Required:

1. Running Artemis broker; Java client connects via **`tcp://127.0.0.1:61616`**, or **`61617`** if a separate host port was mapped for Artemis.
2. Account with send/consume rights and permission to **auto-create ANYCAST queues**, or an admin pre-creates the queues. The example generates a unique queue name per run to avoid leftover messages from prior runs.
3. JDK 17+, Maven. Use an **`artemis-jakarta-client`** dependency compatible with your broker. Version numbers in the example illustrate the API; pin versions to match your deployment environment.
4. For `redelivery` mode, broker delay/policy must allow redelivery within the **30-second** receive timeout; if messages move straight to DLQ or delay is longer, adjust the lab policy.

Standalone **`pom.xml`** example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.messaging</groupId>
    <artifactId>artemis-message-headers-lab</artifactId>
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

### 9.2. Complete program

Create **`src/main/java/MessageHeadersLab.java`**:

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Objects;
import java.util.UUID;

public final class MessageHeadersLab {

    public static void main(String[] args) throws Exception {
        if (args.length != 1
                || (!"redelivery".equals(args[0])
                    && !"expiry".equals(args[0])
                    && !"priority".equals(args[0]))) {
            throw new IllegalArgumentException(
                    "Usage: redelivery | expiry | priority");
        }

        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = Objects.requireNonNull(
                System.getenv("BROKER_USER"), "Missing BROKER_USER");
        String password = Objects.requireNonNull(
                System.getenv("BROKER_PASSWORD"), "Missing BROKER_PASSWORD");

        String queueName = "lab.headers." + args[0] + "."
                + UUID.randomUUID().toString().replace("-", "");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        switch (args[0]) {
            case "redelivery":
                runRedelivery(factory, user, password, queueName);
                break;
            case "expiry":
                runExpiry(factory, user, password, queueName);
                break;
            case "priority":
                runPriority(factory, user, password, queueName);
                break;
            default:
                throw new IllegalStateException("Unknown mode");
        }

        System.out.println("Finished mode=" + args[0]
                + ", queue=" + queueName);
    }

    private static void runRedelivery(
            ActiveMQConnectionFactory factory,
            String user, String password, String queueName)
            throws Exception {
        try (JMSContext publisher = factory.createContext(
                     user, password, JMSContext.AUTO_ACKNOWLEDGE);
             JMSContext receiver = factory.createContext(
                     user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = publisher.createQueue(queueName);
            TextMessage outgoing = publisher.createTextMessage(
                    "OrderPaid:ORD-321");
            outgoing.setStringProperty("businessEventId", "pay-321");

            publisher.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setPriority(7)
                    .setTimeToLive(0)
                    .send(queue, outgoing);
            show("SENT", outgoing);

            JMSConsumer consumer = receiver.createConsumer(queue);
            Message first = consumer.receive(10000);
            requireMessage(first, "first delivery");
            show("FIRST", first);
            String firstId = first.getJMSMessageID();

            // Not committed to JMS; broker may redeliver.
            receiver.rollback();

            Message second = consumer.receive(30000);
            requireMessage(second, "redelivery");
            show("AGAIN", second);

            if (!firstId.equals(second.getJMSMessageID())) {
                receiver.rollback();
                throw new IllegalStateException(
                        "Expected redelivery of same JMS message");
            }

            receiver.commit();
            System.out.println("ACK via receiver.commit()");
        }
    }

    private static void runExpiry(
            ActiveMQConnectionFactory factory,
            String user, String password, String queueName)
            throws Exception {
        try (JMSContext publisher = factory.createContext(
                     user, password, JMSContext.AUTO_ACKNOWLEDGE);
             JMSContext receiver = factory.createContext(
                     user, password, JMSContext.AUTO_ACKNOWLEDGE)) {

            Queue queue = publisher.createQueue(queueName);
            TextMessage outgoing = publisher.createTextMessage(
                    "Telemetry:temporary");

            publisher.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setPriority(8)
                    .setTimeToLive(1_200L)
                    .send(queue, outgoing);
            show("SENT", outgoing);

            // Wait until message expires before creating consumer.
            Thread.sleep(2_500L);

            JMSConsumer consumer = receiver.createConsumer(queue);
            Message unexpected = consumer.receive(2_500L);
            if (unexpected != null) {
                show("UNEXPECTED", unexpected);
                throw new IllegalStateException(
                        "Expired message should not be delivered");
            }
            System.out.println("EXPIRED: consumer received none");
        }
    }

    private static void runPriority(
            ActiveMQConnectionFactory factory,
            String user, String password, String queueName)
            throws Exception {
        try (JMSContext publisher = factory.createContext(
                     user, password, JMSContext.AUTO_ACKNOWLEDGE);
             JMSContext receiver = factory.createContext(
                     user, password, JMSContext.AUTO_ACKNOWLEDGE)) {

            Queue queue = publisher.createQueue(queueName);
            TextMessage low = publisher.createTextMessage("LOW");
            TextMessage high = publisher.createTextMessage("HIGH");

            // Send both before consumer starts receiving.
            publisher.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setPriority(1)
                    .send(queue, low);
            publisher.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setPriority(9)
                    .send(queue, high);

            JMSConsumer consumer = receiver.createConsumer(queue);
            Message one = consumer.receive(10000L);
            Message two = consumer.receive(10000L);
            requireMessage(one, "priority result 1");
            requireMessage(two, "priority result 2");

            show("RECV-1", one);
            show("RECV-2", two);
            System.out.println(
                    "Observe order; JMS priority is not strict FIFO");
        }
    }

    private static void show(String stage, Message message)
            throws JMSException {
        String deliveryCount = message.propertyExists("JMSXDeliveryCount")
                ? Integer.toString(
                        message.getIntProperty("JMSXDeliveryCount"))
                : "n/a";

        String mode = message.getJMSDeliveryMode()
                == DeliveryMode.PERSISTENT
                ? "PERSISTENT" : "NON_PERSISTENT";

        System.out.printf(
                "%s id=%s mode=%s priority=%d expiration=%d"
                + " redelivered=%s deliveryCount=%s%n",
                stage,
                message.getJMSMessageID(),
                mode,
                message.getJMSPriority(),
                message.getJMSExpiration(),
                message.getJMSRedelivered(),
                deliveryCount);
    }

    private static void requireMessage(Message message, String stage) {
        if (message == null) {
            throw new IllegalStateException(
                    "No message during " + stage
                    + "; inspect queue, retry delay and broker policy");
        }
    }
}
~~~

The code uses **Jakarta Messaging** APIs with the **Artemis Jakarta client**. Each run creates a **new queue name** to isolate runs from leftover messages, which increases queue count if auto-create is enabled. Clean up test queues afterward, and run this only on a lab broker. If auto-create is disabled, replace the random naming with an admin-provisioned **ANYCAST** queue name.

### 9.3. How to run

In PowerShell, set your actual Artemis credentials:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61617"
$env:BROKER_USER = "artemis_app"
$env:BROKER_PASSWORD = "<your-artemis-password>"

mvn -q compile exec:java "-Dexec.mainClass=MessageHeadersLab" "-Dexec.args=redelivery"
mvn -q compile exec:java "-Dexec.mainClass=MessageHeadersLab" "-Dexec.args=expiry"
mvn -q compile exec:java "-Dexec.mainClass=MessageHeadersLab" "-Dexec.args=priority"
~~~

Replace the placeholder password with your real password. If Artemis listens on **61616** instead of **61617**, adjust the URL accordingly. Do not point the **Artemis Jakarta client** at an ActiveMQ Classic URL in this test.

**Redelivery:** expect **FIRST** and **AGAIN** to share the same `JMSMessageID`; after rollback, **JMSRedelivered** typically changes from **false** to **true**, and **JMSXDeliveryCount** can move from **1** to **2**. If nothing arrives within 30 seconds, inspect `redelivery-delay` and `max-delivery-attempts` rather than assuming the broker dropped the message.

**Expiry:** a `PERSISTENT` message with a 1.2-second TTL is still not delivered after waiting past expiration when the broker enforces TTL. If an **ExpiryQueue** is configured, you can check the message or expiry count there. In practice, clocks and expiry scans introduce observable lag; the script only verifies **no expired message is received on the source queue**, without claiming exact queue-metric drop timing.

**Priority:** output may show **HIGH before LOW** when both are queued, yet observing **LOW before HIGH** on a single run does not prove a broken configuration. Check broker support, prefetch, and consumer window, and test repeatedly under representative load; never treat a single test run as an ordering contract.

## 10. Checking the same headers with ActiveMQ Classic (javax.jms)

In an **ActiveMQ Classic 5.x** project using the **`javax.jms`** namespace, set delivery mode, priority, and TTL via the **`MessageProducer.send`** overload:

~~~java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import org.apache.activemq.ActiveMQConnectionFactory;

// Snippet placed inside a method declaring throws Exception.
// user, password are Classic broker credentials.
ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

Connection connection = factory.createConnection(user, password);
try {
    Session tx = connection.createSession(
            true, Session.SESSION_TRANSACTED);
    try {
        Queue queue = tx.createQueue("lab.classic.headers");
        MessageProducer producer = tx.createProducer(queue);
        try {
            TextMessage message =
                    tx.createTextMessage("OrderPaid:ORD-987");

            producer.send(
                    queue,
                    message,
                    DeliveryMode.PERSISTENT,
                    8,          // JMSPriority
                    15_000L);   // TTL: 15 seconds

            tx.commit(); // Send participates in the JMS transaction.
            System.out.println("DeliveryMode="
                    + message.getJMSDeliveryMode());
            System.out.println("Priority="
                    + message.getJMSPriority());
            System.out.println("Expiration="
                    + message.getJMSExpiration());
        } finally {
            producer.close();
        }
    } finally {
        tx.close();
    }
} finally {
    connection.close();
}
~~~

This clearly illustrates that **mode/priority/TTL attach to the send operation**, while JMS headers are populated on the message by the provider. In a Classic consumer, read:

~~~java
// received is the incoming javax.jms.Message.
boolean redelivery = received.getJMSRedelivered();
int priority = received.getJMSPriority();
long expiresAt = received.getJMSExpiration();

String count = received.propertyExists("JMSXDeliveryCount")
        ? Integer.toString(
                received.getIntProperty("JMSXDeliveryCount"))
        : "n/a";
~~~

Classic snippets require the matching **`org.apache.activemq:activemq-client`** dependency and compatible Java API. Never mix **`javax.jms`** imports from this Classic example with **`jakarta.jms`** from Artemis in the same file; the JMS model is similar, while binary/API artifacts are distinct.

### When a Classic producer resends

If a Classic producer times out, check whether the client offers suitable duplicate-detection/producer-sequence features, yet the application **must still preserve an idempotency key** across retries and reconcile business state. A JMS message sent a second time by the application can receive a **different `JMSMessageID`**, even with an identical payload. **`JMSRedelivered`** does not solve that case.

## 11. Designing business events alongside JMS headers

Alongside JMS headers, the producer needs a clear data contract, for example:

~~~json
{
  "eventId": "pay-932",
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "orderId": "ORD-932",
  "paidAt": "2026-11-17T10:15:00Z"
}
~~~

The message can carry matching application properties:

~~~java
message.setStringProperty("eventId", "pay-932");
message.setStringProperty("eventType", "OrderPaid");
message.setIntProperty("schemaVersion", 2);
~~~

**`JMSMessageID`** is the identifier assigned by the JMS provider to a single send. **`eventId`** is the business identifier; only `eventId` is preserved by the producer when retrying the same event across timeouts, outboxes, or network failures.

Suggested starting configurations based on actual requirements:

| Message type | Suggested starting mode | Suggested priority for load testing | TTL to consider | Redelivery handling |
| --- | --- | --- | --- | --- |
| **OrderPaid / ReserveInventory** | PERSISTENT | 4–7 | Usually avoid short TTL | Deduplicate by `eventId` + DB transaction |
| **Notification required within business hours** | PERSISTENT | 4 | Aligned with business SLA, e.g., 1 hour | Idempotency for email/SMS or provider request key |
| **Live location telemetry** | NON_PERSISTENT | 1–3 | Short, e.g., 2 seconds | Can discard stale updates and keep latest snapshot |
| **Urgent operational alert** | PERSISTENT | 8–9 | Set to useful lifetime of the alert | Deduplicate `alertId`; monitor backlog |
| **Non-urgent batch report** | PERSISTENT if loss unacceptable | 1–3 | Typically long enough to survive maintenance | Bounded retry + idempotency |

These are **design starting points**, not mandatory configuration standards. Retention policies, business rules, and actual processing capacity determine final TTL and durability settings.

### Idempotent consumer: preventing duplicates inside the database transaction

If each **OrderPaid** message updates a ledger, enforce a unique key **(consumerName, eventId)** inside the same DB transaction as the ledger write:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Pseudocode:

~~~text
BEGIN DATABASE TRANSACTION
    INSERT processed_events(consumer_name, event_id)
    IF already exists:
        skip side effect
    ELSE:
        apply business update
COMMIT DATABASE TRANSACTION

ACK/COMMIT JMS
~~~

If the DB commits but the JMS ACK fails, redelivery sees **`eventId` already processed**, skips re-applying the update, and proceeds to ACK. For external APIs outside the database such as payments, HTTP, or email, use an idempotency key on the target service or a reconciliation workflow, since a local DB transaction does not cover external side effects.

## 12. Diagnosing "missing," "delayed," or "redelivered" messages

| Symptom | Which headers to inspect first? | Possible causes to investigate |
| --- | --- | --- |
| Producer send succeeds, but consumer sees nothing | **JMSExpiration**, TTL, destination | Message expired, misrouted, missing subscription, permissions/selector |
| Priority 9 message arrives after priority 1 | **JMSPriority**, queue state | Prefetch, consumer already had low-priority message dispatched, multiple workers, priority policy |
| Message survives broker restart | **JMSDeliveryMode** | PERSISTENT, durable queue, storage/journal/HA |
| Message disappears after restart | **JMSDeliveryMode**, **JMSExpiration** | NON_PERSISTENT, expired, non-durable queue/subscription, policy/storage |
| Consumer receives same `JMSMessageID` twice | **JMSRedelivered**, **JMSXDeliveryCount** | Rollback, connection drop, uncommitted JMS transaction |
| Consumer receives same `eventId` with two different `JMSMessageID`s | **eventId** and **JMSMessageID** | Producer resend/timeout, outbox relay retry |
| Message enters DLQ earlier than expected retry count | **JMSXDeliveryCount**, DLQ policy | `max-delivery-attempts`, Classic client `RedeliveryPolicy`, different exception |
| Message expires during retries | **JMSExpiration**, delay | TTL shorter than backlog wait + retry delays |
| Queue size is 0 yet work is incomplete | In-flight/ACK metrics; `eventId` | Message held by consumer, premature ACK, expired, or moved to DLQ |

During investigation, structured logs should include at least **`eventId`**, **`JMSMessageID`**, destination, **`JMSDeliveryMode`**, **`JMSPriority`**, **`JMSExpiration`**, **`JMSRedelivered`**, **`JMSXDeliveryCount`** (if present), receive time, DB commit status, and JMS ACK status. Avoid logging credentials or payloads containing unnecessary personal data.

### Follow chronological order when investigating

1. **At send:** what QoS options did the producer set, and did send/commit return success or time out?
2. **At route/enqueue:** did the message reach the right queue/subscription, and did the queue and permissions exist?
3. **While queued:** did the message hit TTL or sit behind higher-priority work in a backlog?
4. **At dispatch:** was this a first delivery or redelivery, and what was the delivery count?
5. **After processing:** did the database commit, and did the JMS ACK/commit succeed?
6. **When gone from main queue:** was it ACKed, expired, moved to DLQ, purged by an admin, or routed elsewhere?

From **`JMSRedelivered=false`** or **queue size=0** alone, you cannot conclude an event was never duplicated, was processed cleanly, or was lost at the producer.

## 13. Self-verification experiments and acceptance criteria

### A. Comparing PERSISTENT vs. NON_PERSISTENT

Send two messages to an **existing test queue**, each with a distinct `eventId`—one `PERSISTENT`, one `NON_PERSISTENT`, both with TTL `0`. Stop and restart the broker under an appropriate test scenario without wiping the data volume. Observe which messages remain; note that **`NON_PERSISTENT` is not guaranteed to be lost**, it simply lacks the same durability commitment. To compare realistically, repeat across restart/failure modes permitted in your lab.

### B. Comparing priority

Before any consumer connects, enqueue multiple **priority 1** and **priority 9** messages, then start a consumer and log the order. Repeat with different prefetch and consumer concurrency settings. Explain why **a priority preference** does not mean **priority 9 is guaranteed to finish before priority 1**.

### C. Proving expiry

Send a **`PERSISTENT` + 1,200 ms TTL** message, wait over 2 seconds before starting the consumer. Confirm the consumer does not receive the expired message; if an expiry queue is configured, verify the broker moved the message per policy. Compare **`JMSExpiration`** against send time and observation time, noting broker expiry scans are not millisecond-exact.

### D. Proving redelivery

Receive using **`SESSION_TRANSACTED`**, log **`JMSMessageID`/`JMSRedelivered`/`JMSXDeliveryCount`**, then call **`rollback()`**. Receive again and compare both receipts. Then commit. Experiment with `redelivery-delay` and `max-delivery-attempts` to see broker policy effects. When testing dead-lettering, use a test queue and reasonable thresholds to avoid stalling consumers.

### E. Proving producer retries can duplicate even with redelivery false

Send **two distinct messages carrying the same `businessEventId`**, simulating a producer retry after timeout. On the consumer, observe **two `JMSMessageID`s** and two initial deliveries with **`JMSRedelivered=false`**. Use the **`processed_events`** table to allow the side effect to happen only once.

| Acceptance criterion | Passed when |
| --- | --- |
| Accurately read `JMSDeliveryMode`/`Priority`/`Expiration` | Producer and consumer log exact provider-assigned values |
| Understand expiration | Distinguish relative send-time TTL from absolute `JMSExpiration` timestamp |
| Understand priority | Explain why strict global priority order is not guaranteed |
| Understand redelivery | Observe rollback triggering redelivery and read flag/counter accurately |
| Distinguish resend vs. redelivery | Recognize producer retries can create new `JMSMessageID`s for the same `eventId` |
| Align broker policy | Identify what belongs to Artemis `address-settings` vs. Classic `RedeliveryPolicy` |
| Handle side effects safely | Use a stable idempotency key rather than relying on `JMSRedelivered` |

## 14. Pre-production message design checklist

- **JMSDeliveryMode:** Would losing this data break business correctness? Do the broker, journal, durable queues/subscriptions, and HA topology match?
- **JMSPriority:** Is priority genuinely required? Have you measured backlog, prefetch, and starvation under realistic load?
- **JMSExpiration:** What is the TTL and which SLA justifies it? Is message expiration acceptable, and is expiry archiving/auditing needed?
- **Redelivery:** Does the consumer use appropriate transactions or ACK mode? Are retry delay, max attempts, and DLQ configured properly on Classic/Artemis?
- **Identity:** Does the application `eventId` stay constant across producer retries and outbox replays? Does the consumer deduplicate in the same transaction as side effects?
- **Observability:** Are logs/metrics sufficient to distinguish expired, DLQ, double-sent, broker redelivery, and successful ACK?
- **Security:** Who can send, receive, and browse DLQ/expiry queues? Do payloads or headers expose sensitive data?

With ActiveMQ Classic and Artemis, **`JMSDeliveryMode`** governs durability intent, **`JMSPriority`** hints dispatch ordering, **`JMSExpiration`** bounds delivery lifetime, and **`JMSRedelivered`/`JMSXDeliveryCount`** describe provider delivery history. Combine them to build reliable transport while relying on **`eventId`, business transactions, and idempotency** to protect final outcomes.
