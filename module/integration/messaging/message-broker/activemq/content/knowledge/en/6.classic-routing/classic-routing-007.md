# Retroactive consumers, subscription recovery, and retention limits

> **Chapter:** Classic Routing  
> **Scope:** **Apache ActiveMQ Classic**'s **retroactive consumer** mechanism, `subscriptionRecoveryPolicy` implementations, the scope of messages recovered for late-joining topic subscribers, and retention limits. XML/JMS examples in this lesson target **ActiveMQ Classic 5.x**; do not substitute verbatim for ActiveMQ Artemis.

## 1. Problem: a subscriber arrives after the topic has already published messages

An exchange-rate monitor publishes updates to topic `lab.retro.count.prices` whenever prices change. A dashboard starts at 09:05, while the producer has been publishing updates since 09:00. With a standard **non-durable JMS topic subscriber**, the dashboard normally receives only messages **published after its subscription becomes active**. That is sensible for real-time event streams, but inconvenient when a screen needs a small amount of recent context immediately upon connecting.

**Retroactive consumer** is an ActiveMQ Classic extension allowing a topic consumer to ask the broker to replay recent messages still held by a **subscription recovery policy**, and then seamlessly continue receiving live messages. This is useful for recent price ticks, latest device statuses, or a handful of recent announcements. It **does not turn a topic into an event log with unbounded historical queries**.

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as ActiveMQ Classic topic
    participant C as Late subscriber
    P->>B: price-001
    P->>B: price-002
    P->>B: price-003
    Note over B: Recovery policy retains a bounded set of messages
    C->>B: Subscribe with retroactive=true
    B-->>C: Replay messages still in recovery cache
    P->>B: price-004
    B-->>C: Deliver live messages
```

**Both** conditions must hold: (1) the broker configures a topic subscription recovery policy to cache messages, and (2) the consumer requests retroactive delivery when creating its subscription. If the broker does not retain past messages, setting the retroactive flag does not conjure history out of thin air.

### Learning outcomes for this lesson

- Explain **subscription recovery** at the broker layer and how late subscribers request replay.
- Choose among **fixed count**, **time window**, and **last image** policies and recognize each one's limits.
- Read and write ActiveMQ Classic `destinationPolicy` configuration snippets.
- Run a Java JMS experiment distinguishing plain consumers, retroactive consumers, and durable subscriptions.
- Size retention based on message rate, payload size, access window, memory, and broker restart expectations.
- Know when to switch to durable subscriptions, databases, or event stores instead of relying on recovery caches.

## 2. Exact semantics of retroactive consumers

### 2.1 Where are messages retained, who receives them, and when?

In ActiveMQ Classic, `subscriptionRecoveryPolicy` is a **broker-side topic destination policy**. The policy determines **the set of past messages eligible for replay** to a newly attached consumer marked retroactive. The recovery cache is maintained per broker policy; it is not a dedicated per-client queue guaranteed to exist for clients that have never subscribed.

| Scenario | Plain subscriber, non-durable | Retroactive subscriber, non-durable |
|---|---|---|
| Messages published **before** subscriber appears | Receives no history merely by connecting. | Can receive **history still retained in the recovery policy**. |
| Messages published **while** subscriber is active | Receives if selector, TTL, and delivery conditions match. | Receives like a plain subscriber after the recovery phase. |
| Subscriber disconnects and reconnects | Offline period is not automatically tracked individually. | New connection can re-fetch the **currently retained recovery window**; evicted messages may be missed. |
| Broker restarts | No automatic backlog for non-durable subscriptions. | Do not assume recovery cache survives restarts; depends on implementation/config and broker lifecycle. |
| Messages evicted from cache by policy | Not received. | Cannot request replay from evicted cache either. |

**Key takeaway:** retroactive delivery is a way to **seed initial state upon subscribing**, not a promise to deliver every message missed while absent. If the application must reliably receive every event per subscription identity, evaluate **durable subscriptions**; if it needs deep historical replay, pick a dedicated event storage system.

### 2.2 The retroactive flag is an ActiveMQ Classic-specific feature

One way to request retroactive behavior in the **Classic JMS client** is via a **destination consumer option**:

```java
Topic retroTopic = session.createTopic(
        "lab.retro.count.prices?consumer.retroactive=true");
MessageConsumer consumer = session.createConsumer(retroTopic);
connection.start();
```

Here the logical topic name is `lab.retro.count.prices`; everything after `?` is a **consumer option** interpreted by the ActiveMQ Classic client. This is **not** a standard JMS API capability and is not guaranteed to work on Artemis or other JMS providers. A consumer omitting the option will not request historical replay.

Apply the flag only on **consumers that actually need this behavior**, avoiding accidentally enabling retroactive replay across all apps and causing sudden replay spikes when many subscribers reconnect simultaneously.

### 2.3 Guarantees that replay does not automatically provide

1. **Not full event history:** count, time span, and byte size of replayed messages depend on policy, not total messages ever sent by producers.
2. **Not exactly-once:** if applications retry or a session fails mid-stream, identical business data can reappear; consumers need event keys for deduplication where required.
3. **Does not reconstruct final state per entity:** policies retain **messages**, not a computed snapshot per `symbol`, `deviceId`, or `orderId`.
4. **Does not replace broker persistence:** recovery policy caches must not be treated as durable long-term storage or disaster-recovery sources of truth.
5. **Does not bypass security or expiration:** consumers still require subscribe permissions, and expired messages must not be expected in recovery streams.

## 3. Classic configuration: per-topic subscription recovery policies

In ActiveMQ Classic XML configuration (typically `conf/activemq.xml`, actual path depends on packaging), destination policies reside in **`<destinationPolicy>`** inside the broker element. The snippets below are **fragments to integrate into your existing file**, not a complete `activemq.xml`. Keep **one valid `destinationPolicy` structure**, adding `policyEntry` rules into the existing `policyEntries`; do not overwrite persistence, `transportConnector`, or other policies.

### 3.1 Three classic policies in one configuration

```xml
<!-- Sub-fragment inside Classic broker: destinationPolicy -->
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <!-- Retain up to 3 recent messages per matching topic. -->
            <policyEntry topic="lab.retro.count.>">
                <subscriptionRecoveryPolicy>
                    <fixedCountSubscriptionRecoveryPolicy maximumSize="3"/>
                </subscriptionRecoveryPolicy>
            </policyEntry>

            <!-- Recover messages within the last 60-second window. -->
            <policyEntry topic="lab.retro.time.>">
                <subscriptionRecoveryPolicy>
                    <timedSubscriptionRecoveryPolicy recoverDuration="60000"/>
                </subscriptionRecoveryPolicy>
            </policyEntry>

            <!-- Recover only the last message of each topic. -->
            <policyEntry topic="lab.retro.image.>">
                <subscriptionRecoveryPolicy>
                    <lastImageSubscriptionRecoveryPolicy/>
                </subscriptionRecoveryPolicy>
            </policyEntry>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

In real XML, ensure elements conform to the **namespaces and schema structure** of the running ActiveMQ Classic version. In Classic destination wildcards, `>` matches multi-level suffixes, so `lab.retro.count.prices` matches `lab.retro.count.>`; scoping policies by topic prefix helps control recovery overhead. If other existing policies match the same destination, check which **`policyEntry` is actually selected** and prevent broad rules from unintentionally shadowing specific ones.

After editing broker config in the lab, restart/reload per your version's instructions, inspect startup logs for XML errors, and test against a **fresh topic**. Editing an XML file without applying it to the running broker will not change test behavior.

### 3.2 `fixedCountSubscriptionRecoveryPolicy`: fixed number of recent messages

`maximumSize="3"` retains up to **three messages** for recovery on each matching topic. If a producer publishes `p1`, `p2`, `p3`, `p4`, `p5` before a retroactive consumer connects, the late consumer typically sees **`p3`, `p4`, `p5`** from the recovery window, assuming none expired and no other environmental factors intervened.

```text
Timeline:   p1 ---- p2 ---- p3 ---- p4 ---- p5 ---- [consumer subscribes]
Cache (3):                [ p3 | p4 | p5 ]
Late consumer:            replays p3, p4, p5; then receives new messages
```

Advantage: **predictable message count**, useful for showing a few recent notices. Drawback: count **does not cap bytes**. Three 5 KiB messages differ drastically from three 20 MiB messages; a large `maximumSize` can pressure the heap. This policy also does not guarantee “messages from the last 60 seconds”: on a quiet topic, cached messages could already be stale in business terms while still valid technically.

### 3.3 `timedSubscriptionRecoveryPolicy`: time-window retention

`recoverDuration="60000"` sets the recovery interval to **60,000 ms**, roughly **60 seconds**. For a late subscriber, the broker can replay only messages still within the policy's retained time window. If a topic sees 5 messages/second, a one-minute window holds far more messages than a topic seeing one message/minute.

This fits “a newly connected client needs updates **from roughly the last minute**”, while **not guaranteeing a fixed count**. Effective results also depend on expiration, cleanup sweeps, memory retention, and exact publish timing. Never write brittle tests assuming that at millisecond 60,000 the broker delivers an exact boundary set.

### 3.4 `lastImageSubscriptionRecoveryPolicy`: latest snapshot message

This policy keeps **the last message** on the topic so a new subscriber gets an immediate latest state, such as the “current on/off state” of a device:

```text
lab.retro.image.pump-A:
  OFF  -> ON -> OFF -> ON
                       ^ last message eligible for replay
```

**Major pitfall:** last image is **one message per topic**, not “one message per business key”. If the same topic carries prices for both `USDVND` and `EURVND`, last image typically keeps only the single most recently published message across the **entire topic**, belonging to whichever pair arrived last. When you need per-symbol snapshots, split topics by symbol where appropriate, or store state in a keyed database/cache.

### 3.5 Other options and selection criteria

ActiveMQ Classic also includes policies aimed at **memory-size bounds** (such as `fixedSizedSubscriptionRecoveryPolicy`) and customizable recovery policies. Those options must be checked against your exact Classic version and load-tested, especially regarding how message size, eviction, and overhead are accounted. Never assume a cache-size policy caps total broker memory or caps pending messages for durable subscribers.

| Business requirement | Recovery policy to consider | Limitations to accept |
|---|---|---|
| Dashboard wants a few recent updates | Fixed count | No byte cap if message sizes vary. |
| New consumer needs data published in the last 30–60 seconds | Timed | Message count varies with rate; traffic spikes can use heavy memory. |
| Need the latest state of **one topic** | Last image | Does not maintain per-key last images inside a shared topic. |
| Need to bound recovery cache footprint by size | Fixed size, after verifying version | Bounded according to how the policy measures size; still account for overhead and other buffers. |
| Must receive every message even after hours offline | Durable subscription / persistent storage | Recovery caches are not per-subscription backlog guarantees. |
| Historical queries with search, pagination, or replay from arbitrary dates | Database/event store or dedicated log platform | Recovery policies do not provide arbitrary reader offsets. |

## 4. Clearly distinguishing subscription recovery from durable subscriptions

The two concepts are easily confused because both involve subscribers connecting later:

| Property | Retroactive consumer + recovery policy | JMS durable subscription |
|---|---|---|
| When subscription is defined | Consumer can connect for the first time **after** producer already sent. | Must **create the durable subscription** before the offline window to accumulate messages. |
| Scope of past messages | Only what remains in the broker's topic cache. | Backlog for an **already-existing subscription**, per retention policy and TTL. |
| Subscription identity | No durable identity needed solely to use the retroactive flag. | Requires stable client ID / subscription name in JMS Classic 5.x. |
| Consumer offline | No dedicated durable backlog from retroactive alone. | Broker tracks the subscription and can retain matching messages while offline. |
| After broker restart | Never treat recovery cache as proof of preserved history. | Durability depends on persistent delivery, broker store, config, TTL, and subscription state. |
| Primary use case | *Warm start* with a little recent data. | Accumulating messages to deliver after subscriber downtime. |

Do not choose durable subscriptions just to display “latest price”: backlogs can grow huge if a consumer is slow or abandoned. Conversely, do not choose retroactive if “missing any transaction is unacceptable”. Real systems often combine **database snapshots** for initial state with **topics** for live updates, handling the snapshot/live boundary using sequence numbers or versions.

### 4.1 Distinguishing from pending messages of an active subscriber

ActiveMQ Classic also has **pending message policies**, **pending message limits**, and **message eviction strategies** for handling a subscriber that is **online yet consuming/processing slowly**. Those settings are not **`subscriptionRecoveryPolicy`**, which governs data replayed to **new retroactive subscribers**.

For example, raising a slow subscriber's pending message limit **does not extend the history window for newly joining subscribers**. Conversely, retaining 100 messages for recovery **does not mean** a slow consumer may accumulate infinite backlogs. When debugging “lost messages”, identify whether the case is **late join**, **slow subscriber**, **offline durable subscriber**, or **expired message** before changing any policy.

## 5. ActiveMQ Classic lab: send first, subscribe later

The hands-on below uses an **ActiveMQ Classic 5.x** broker, JDK 17, and Gradle. Focusing on **subscription behavior**, it skips repeating JDK/Docker setup or creating a broker from scratch. Ensure the `destinationPolicy` from section 3 is active on the lab broker, OpenWire listens on `tcp://127.0.0.1:61616`, and your account (if auth is enabled) can publish/subscribe.

**Version note:** Java examples use Classic client `org.apache.activemq:activemq-client:5.18.3` and the **`javax.jms`** namespace; this is an illustrative API-compatible version for Classic 5.x, not a claim of latest release or a mandate to pin production to an old version. Do not swap in `artemis-jakarta-client` while keeping the same imports.

### 5.1 Project structure and dependencies

```text
classic-retro-lab/
├── settings.gradle
├── build.gradle
└── src/main/java/lab/ClassicRecoveryLab.java
```

`settings.gradle`:

```groovy
rootProject.name = 'classic-retro-lab'
```

`build.gradle`:

```groovy
plugins {
    id 'java'
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.apache.activemq:activemq-client:5.18.3'
}

application {
    mainClass = 'lab.ClassicRecoveryLab'
}
```

Each invocation creates **a new connection**. Modes `send`, `plain`, `retro`, `durable-create`, and `durable-read` demonstrate the difference between policy-based recovery caches and durable subscription backlogs.

### 5.2 Java code: producer, plain subscriber, retroactive, and durable

`src/main/java/lab/ClassicRecoveryLab.java`:

```java
package lab;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Session;
import javax.jms.TextMessage;
import javax.jms.Topic;
import javax.jms.TopicSubscriber;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ClassicRecoveryLab {
    private static final String CLIENT_ID = "classic-recovery-lab-client";
    private static final String SUBSCRIPTION = "classic-recovery-lab-sub";

    private ClassicRecoveryLab() { }

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            usage();
            return;
        }

        String mode = args[0];
        String topicName = args[1];
        String url = env("BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory = new ActiveMQConnectionFactory(url);
        Connection connection = user == null || user.isBlank()
                ? factory.createConnection()
                : factory.createConnection(user, password);
        Session session = null;
        try {
            // clientID must be set before creating a Session.
            if (mode.startsWith("durable-")) {
                connection.setClientID(CLIENT_ID);
            }

            session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            Topic topic = session.createTopic(topicName);

            switch (mode) {
                case "send":
                    if (args.length != 3) {
                        usage();
                        break;
                    }
                    int count = Integer.parseInt(args[2]);
                    if (count < 1 || count > 1000) {
                        throw new IllegalArgumentException(
                                "count must be between 1 and 1000");
                    }
                    send(session, topic, count);
                    break;
                case "plain":
                case "retro":
                    // consumer.retroactive option is ActiveMQ Classic specific.
                    Topic chosenTopic = "retro".equals(mode)
                            ? session.createTopic(
                                    topicName + "?consumer.retroactive=true")
                            : topic;
                    MessageConsumer consumer =
                            session.createConsumer(chosenTopic);
                    try {
                        connection.start();
                        receiveAvailable(consumer);
                    } finally {
                        consumer.close();
                    }
                    break;
                case "durable-create":
                    TopicSubscriber initial =
                            session.createDurableSubscriber(topic, SUBSCRIPTION);
                    // Close subscriber while retaining the durable subscription.
                    initial.close();
                    System.out.println("Created durable subscription");
                    break;
                case "durable-read":
                    TopicSubscriber durable =
                            session.createDurableSubscriber(topic, SUBSCRIPTION);
                    try {
                        connection.start();
                        receiveAvailable(durable);
                    } finally {
                        durable.close();
                    }
                    break;
                default:
                    usage();
            }
        } finally {
            try {
                if (session != null) {
                    session.close();
                }
            } finally {
                connection.close();
            }
        }
    }

    private static void send(Session session, Topic topic, int count)
            throws JMSException {
        MessageProducer producer = session.createProducer(topic);
        try {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            for (int i = 1; i <= count; i++) {
                String eventId = "event-" + i;
                TextMessage message =
                        session.createTextMessage("PriceUpdate " + eventId);
                message.setStringProperty("eventId", eventId);
                producer.send(message);
                System.out.println("SENT " + eventId);
            }
        } finally {
            producer.close();
        }
    }

    private static void receiveAvailable(MessageConsumer consumer)
            throws JMSException {
        int received = 0;
        while (true) {
            Message message = consumer.receive(1500);
            if (message == null) {
                break; // No new message within 1.5 seconds.
            }
            received++;
            String eventId = message.getStringProperty("eventId");
            if (message instanceof TextMessage) {
                TextMessage text = (TextMessage) message;
                System.out.println("RECEIVED " + eventId
                        + " | " + text.getText());
            } else {
                System.out.println("RECEIVED " + eventId
                        + " | type=" + message.getClass().getSimpleName());
            }
        }
        System.out.println("Total received: " + received);
    }

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static void usage() {
        System.out.println("Usage:");
        System.out.println("  send <topic> <count>");
        System.out.println("  plain <topic>");
        System.out.println("  retro <topic>");
        System.out.println("  durable-create <topic>");
        System.out.println("  durable-read <topic>");
    }
}
```

**Reading the code:** `send` requests persistent delivery so durable tests remain meaningful across broker restarts; `plain` creates a topic consumer without the retroactive flag; `retro` appends the destination option; `durable-create` registers a durable subscriber and closes it to simulate an offline window; `durable-read` reopens **the same `clientID` and subscription name**. The example uses `AUTO_ACKNOWLEDGE` to inspect messages and does not simulate a database-transacted business workflow.

**Lab code limitations:** it reads until 1.5 seconds pass with no message, so exact counts depend on producer timing and machine latency; it does not handle business deduplication/ordering, does not `unsubscribe()` durable subscriptions automatically, and is not meant as a production consumer.

### 5.3 Running in sequence to observe retroactive behavior

Inside `classic-retro-lab`, run using an installed Gradle or the project's Gradle Wrapper. The commands below use `gradle run`, assuming Gradle is on `PATH`. Windows users with a Gradle Wrapper can substitute `.\gradlew.bat`, and Linux/macOS users can substitute `./gradlew`.

**Step A — fixed count (3 most recent messages):**

```bash
gradle run --args="send lab.retro.count.prices 5"
gradle run --args="plain lab.retro.count.prices"
gradle run --args="retro lab.retro.count.prices"
```

If the broker has `maximumSize="3"` active, expected output:

```text
# Producer
SENT event-1
SENT event-2
SENT event-3
SENT event-4
SENT event-5

# Plain subscriber run after producer finished
Total received: 0

# Retroactive subscriber run after producer finished
RECEIVED event-3 | PriceUpdate event-3
RECEIVED event-4 | PriceUpdate event-4
RECEIVED event-5 | PriceUpdate event-5
Total received: 3
```

This illustrates a freshly started broker/clean test topic, no competing publishers, no expiration, and valid configuration. Re-running the producer on the same topic updates the cache; use a topic suffix for a new test run (like `lab.retro.count.runB`) to keep runs isolated.

**Step B — time window (60 seconds):**

```bash
gradle run --args="send lab.retro.time.prices 4"
gradle run --args="retro lab.retro.time.prices"
```

Run the subscriber promptly after the producer to observe messages still inside the 60-second window. Wait beyond the window and retry with a **new consumer**; recovered count should drop to 0. Avoid relying on fixed `sleep` durations to assert exact time boundaries in high-precision tests: clock drift, JVM startup, and broker scheduling introduce variance.

**Step C — last image:**

```bash
gradle run --args="send lab.retro.image.prices 5"
gradle run --args="retro lab.retro.image.prices"
```

Under stable lab conditions, the retroactive consumer typically receives only the last message `event-5`. Never interpret “last image” as a per-subscriber queue or as a queryable latest price for **every instrument** when multiple symbols share a single topic.

### 5.4 Comparing with durable subscriptions

Pick a separate topic `lab.durable.prices` to avoid mixing with retroactive test data. Crucially, **register durable before sending**:

```bash
gradle run --args="durable-create lab.durable.prices"
gradle run --args="send lab.durable.prices 5"
gradle run --args="durable-read lab.durable.prices"
```

If the broker stores persistent messages normally and the durable subscription had no prior backlog, the consumer receives all five messages sent while offline. Try sending more and reading again to see a durable subscriber accumulate backlogs across batches.

`clientID` and subscription name must remain consistent; in Classic JMS, a single durable subscription generally cannot be opened **concurrently** by two independent clients under the same identity like competing queue consumers. Changing the topic bound to a subscription without managing the old subscription can trigger provider errors. When cleaning up the lab, manage subscriptions via console/JMX or `Session.unsubscribe(name)` properly only while the consumer is offline; avoid deleting needed backlogs.

**Crucial distinction:** a producer sending with `DeliveryMode.PERSISTENT` **does not automatically create a durable subscription**. Persistent messages published to a topic when **no durable subscription exists** do not turn into a durable backlog waiting for future consumers. Retroactive caches, durable subscriptions, and broker persistence are three separate mechanisms with distinct responsibilities.

## 6. Retention limits: count, time, size, expiration, and broker lifecycle

### 6.1 A simple memory budget

Suppose a topic averages \(\lambda=40\) messages/second, with an average payload of 8 KiB per message. Retaining a \(T=60\)-second window under steady traffic requires holding roughly:

\[
N \approx \lambda T = 40\times 60 = 2\,400
\]

Counting payloads alone:

\[
M_{\text{payload}} \approx N \times 8\text{ KiB}
= 19\,200\text{ KiB} \approx 18.75\text{ MiB}
\]

This is **not** actual broker memory usage. You must also account for JMS headers/properties, object structures, references, copies, flow-control buffers, and internal bookkeeping. For topics with highly variable message sizes or many topics matching the same policy, size for **peak traffic** and **high-percentile message sizes**, not averages alone.

A policy retaining **100 messages** uses little payload memory for 1 KiB messages, yet hundreds of MiB for multi-MiB messages. Conversely, a **60-second** policy when throughput jumps from 40 to 400 messages/second multiplies cache demand nearly 10x if the system sustains that rate.

### 6.2 Commonly confused limits

| Mechanism | What it controls | Must not be mistaken for |
|---|---|---|
| `fixedCountSubscriptionRecoveryPolicy` | Recent message count in recovery window. | Byte cap, fixed retention duration, or full history since topic creation. |
| `timedSubscriptionRecoveryPolicy` | Time span of messages eligible for replay. | Fixed cap on message count or heap. |
| `lastImageSubscriptionRecoveryPolicy` | Single last message of a topic. | Snapshot per business key. |
| `fixedSizedSubscriptionRecoveryPolicy` | Bounds cache size according to policy rules. | Hard cap on entire broker memory or all subscriptions. |
| `JMSExpiration` / time-to-live | When a message expires under JMS delivery semantics. | Guarantee that history stays through the recovery window regardless of TTL. |
| Broker `memoryLimit` / `systemUsage` | Resource budget and producer throttling/flow control. | Guarantee that new subscribers get full historical messages. |
| Pending/eviction policies | Handling active slow subscribers and pending messages. | Synonymous with `subscriptionRecoveryPolicy`. |
| Durable subscription backlog | Messages retained for an existing subscription. | A global history queryable by any arbitrary client. |

**Rule:** wanting 5 minutes of replay does not mean merely setting `recoverDuration=300000`. Check peak throughput, message sizes, destination count, TTL, broker lifecycle, memory buffering, failure detection, and overload behavior.

### 6.3 Message expiration and loss of recoverability

JMS allows setting a TTL when sending, for example:

```java
// Illustrative only: message with 30-second TTL.
MessageProducer producer = session.createProducer(topic);
producer.setTimeToLive(30_000L);
producer.send(session.createTextMessage("temporary price"));
```

Do not expect a retroactive consumer connecting **two minutes** later to receive a message with a **30-second** TTL, even if the broker has a 5-minute recovery policy. What can be replayed is the **intersection** of what the policy still holds and what remains valid to deliver, subject to other provider constraints. Expiry/cleanup sweeps may run asynchronously; test actual behavior on the exact Classic version in use.

### 6.4 Broker restart, failover, and persistence

Recovery policies like fixed count, timed, and last image generally serve as **short-term caches**, not journal-backed history guarantees. Do not assume that because a producer used `PERSISTENT`, a first-time retroactive consumer connecting after a broker restart will still receive messages that were in the recovery cache. **Persistent delivery** only delivers its full guarantee when evaluated alongside destination/subscription types and broker persistence policies.

Retesting after a broker restart is the right way to verify actual boundaries; if survival across crashes/HA is mandatory, rely on pre-created durable subscriptions, properly configured message stores, or data reconstructible from an authoritative source.

### 6.5 Performance limits when many subscribers reconnect simultaneously

If 200 dashboards reconnect at once and each requests up to 1,000 recent messages, the broker may need to perform up to **200,000 replay message deliveries** in the worst case. That is delivery operations, not 200,000 distinct historical messages. Account for serialization, network bandwidth, consumer processing, and the risk of delaying live messages.

Practical mitigations:

- Keep recovery windows **short and purposeful**, scoped per topic group.
- Limit payload sizes and avoid broadcasting huge snapshots repeatedly via recovery.
- Add jitter/backoff when many clients reconnect; throttle mass restarts.
- If the goal is only per-key latest state, consider a **snapshot API** or database, then consume the live stream from the synchronized point.
- Monitor heap/GC, memory usage, connection/subscriber counts, and send/receive latency under load tests.

## 7. Failure modes, testing, and diagnostics

### 7.1 Symptom-based diagnostic table

| Symptom | Causes to check | Verification action |
|---|---|---|
| Late subscriber gets **0 messages** | `consumer.retroactive=true` omitted, policy does not match topic, broker not reloaded/restarted, empty cache, or expired messages | Check destination name, consumer option, XML policy, broker logs, and re-test on a fresh topic |
| Retro receives **fewer messages than expected** | Small `maximumSize`, time window elapsed, TTL, eviction, or memory pressure | Measure send/subscribe timestamps, sent count, sizes, and expiration status |
| Retro receives **stale messages** | Fixed count retains last N regardless of age | Inspect business timestamps and accept state only if sufficiently fresh |
| Last image holds only **one symbol** | Policy keeps one final message for the whole topic | Split topics by key or keep keyed snapshots in storage |
| No history after restart | Recovery caches are not designed as durable stores | Test on exact broker version; move history requirements to durable/database |
| Durable subscriber backlog grows huge | Long subscriber downtime, high publish rate, mismatched selector/TTL | Monitor backlog/inactive duration, enforce business retention limits, plan catch-up |
| Consumer errors opening durable subscription | Duplicate client ID, subscription already active, or topic/selector mismatch | Enforce single owner, inspect durable subscriber list, manage lifecycle |
| CPU/memory spikes when hundreds reconnect | Heavy recovery replay, large messages, overly deep cache retention | Check cache retention, client count, heap/GC, throttle reconnects |
| Duplicate business records in dashboard | Recovery/live overlap, producer retry, or re-subscribing without dedupe | Use stable `eventId`, `sequence`/`version`, and idempotent consumers |

### 7.2 Pre-deployment behavioral test matrix

| Test | Setup | What to prove |
|---|---|---|
| R1 — non-retro | Publish 5 then start plain subscriber. | New subscriber does not get pre-connection history automatically. |
| R2 — fixed count | Publish 5 to topic with `maximumSize=3`, subscribe retro. | Bounded recovery by count, typically the last 3 messages. |
| R3 — timed | Publish, subscribe inside and outside 60-second window. | Replayed data changes with message age. |
| R4 — last image | Publish multiple times, subscribe retro. | Receives latest topic state, not all events. |
| R5 — TTL | Publish short-TTL messages, wait past TTL, subscribe retro. | Expired messages cannot be relied upon as history. |
| R6 — durable | Create durable first, go offline, publish, reconnect. | Backlog belongs to pre-existing subscription, unlike recovery cache. |
| R7 — restart | Publish, restart broker, test retro vs durable. | Observe difference in recovery; do not infer durability from cache. |
| R8 — reconnection storm | Many retro subscribers connect at once to busy topic. | Measure CPU, heap, GC, backlog, and latency under concurrent replay. |

Never alter production policies just to run tests. Use `lab.retro.` topic prefixes, dedicated accounts/permissions, and small message volumes. For consistent test records, **document the exact Classic version**, broker config, publish times, TTLs, message counts, and consumer state before drawing conclusions.

## 8. When to use retroactive, and when not to

### 8.1 Appropriate use cases

- Dashboards needing a few recent updates immediately upon opening a page.
- Newly connected monitoring clients wanting the **latest state** of a dedicated topic quickly.
- Near-real-time analytics needing a short warm-up context window, where missing older history is acceptable.
- Continuously emitted data whose value decays rapidly and that has no audit retention requirement.

### 8.2 Inappropriate use cases

- Every financial/order transaction must be processed with zero loss even across long consumer outages.
- Arbitrary replay by timestamp/offset or multi-attribute historical querying is required.
- Exact state across **many entities** is required where last-image retains only one shared last message.
- Multi-day/multi-month retention, auditing, reconciliation, or disaster recovery is mandated.
- Business “exactly once” is expected without proper idempotency/transaction controls.

In those cases, define an authoritative data source (database, event log, or properly operated durable subscriptions). Retroactive delivery may still assist **fast UI warm-up**, but must never be the sole layer protecting business correctness.

### 8.3 A pattern combining snapshot + live stream

For dashboards tracking many symbols/rates, the following architecture is usually much easier to reason about than a single-topic last image:

```mermaid
flowchart LR
    DB[("Snapshot DB/cache<br/>per key")] --> S["Dashboard: load initial state"]
    P["Producer updates"] --> T[("Event topic")]
    T --> L["Subscriber: live updates"]
    S --> V["Merge by version/sequence"]
    L --> V
```

You must handle **the overlap boundary between snapshot and live stream**: if you fetch the snapshot first and subscribe afterward, updates in between can be missed. A safer design subscribes first, buffers live updates briefly, reads the snapshot with its version/sequence, and applies only events with newer versions; or uses a consistent snapshot+cursor API. A retroactive window can reduce the gap risk, yet **does not prove zero gaps** without explicit versioning and synchronization rules.

## 9. ActiveMQ Classic configuration review checklist

Before enabling this feature for an application group, answer:

1. Which topics **genuinely** need warm-start history? Are `policyEntry topic="..."` patterns narrow enough?
2. Which consumers enable `consumer.retroactive=true`? Is there protection against hundreds of clients triggering simultaneous heavy replays?
3. Did you choose **count**, **time**, **last image**, or size policy, and how does it map to business requirements?
4. Do messages carry `eventId`, `publishedAt`, `schemaVersion`, or `sequence` to distinguish stale/new updates, deduplicate, and handle versions?
5. Do TTL and retention policies conflict? Do consumers check timestamps before treating a message as current state?
6. Have you measured peak rates, message sizes, topic counts, subscriber counts, cache memory, heap/GC, and reconnect costs?
7. If the broker restarts or consumers stay offline long, where should apps recover from? Do durable subscriptions or snapshot/data stores meet the requirement?
8. Are monitoring and alerts in place for empty recovery caches, growing durable backlogs, reconnect loops, or memory pressure?
9. Are subscribe permissions scoped by topic, sensitive payload fields protected, and TLS/ACLs aligned with environment policy?
10. Have you tested on the exact **deployed ActiveMQ Classic version** and recorded plain/retro/durable, TTL, and restart results?

## 10. Self-check

1. A producer sends 15 messages to a topic with fixed-count recovery `maximumSize=4`, and a late consumer attaches with `consumer.retroactive=true`. Assuming no expiration and a clean test topic, which messages should the consumer expect?
2. A topic emits one message every 10 minutes, and the policy retains 10 messages. Why can a new dashboard receive a very old message even though “last 10 messages” is working accurately?
3. A shared topic publishes prices for 100 symbols under a last-image policy retaining one message. Why can a new subscriber not obtain the latest price for all 100 symbols?
4. Compare a first-time consumer enabling retroactive with a durable subscriber created yesterday that was offline for an hour.
5. Why is `DeliveryMode.PERSISTENT` on the producer insufficient to guarantee a retroactive subscriber receives messages after a broker restart?
6. If 500 clients each demand replay of 2,000 messages upon reconnect, what load should you estimate and which metrics should you watch?
7. When combining a DB snapshot with a live topic, what must you do to avoid losing updates arriving during the snapshot/subscription window?

**Conclusion:** ActiveMQ Classic **retroactive consumers** let late-joining topic subscribers fetch a **window of recent messages** held by `subscriptionRecoveryPolicy` and then continue receiving live messages. **Fixed count** bounds message count, **timed** bounds age, and **last image** retains one final message on the topic; all carry constraints around memory, TTL, and broker lifecycle. This is a useful *warm start* tool, not a replacement for durable subscriptions, historical storage, or versioned/idempotent event synchronization when business rules require completeness and durability.
