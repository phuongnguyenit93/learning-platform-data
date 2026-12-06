# Choosing Persistent, Non-Persistent, Priority, and Time-to-Live When Sending Messages

> **Chapter:** Producer  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis, queues/topics/routing, Java JMS, and reliable messaging operations.  
> **Focus:** Four QoS choices **right at the producer**: `DeliveryMode.PERSISTENT`, `DeliveryMode.NON_PERSISTENT`, `JMSPriority` (0–9), and `time-to-live` (TTL). The goal is knowing how to choose according to business requirements, configure them in Java/JMS, understand the exact guarantees of Classic/Artemis brokers, and verify behavior during restarts, backlogs, expiration, or message contention.

## 1. The problem: not all messages have equal value

An e-commerce platform emits four types of messages:

| Message | Business requirement | Initial recommended configuration |
|---|---|---|
| `CapturePayment` | Payment capture requests must not be "forgotten" just because the broker restarts; avoid double-charging | **PERSISTENT**, normal priority, TTL based on business processing deadline |
| `InventoryReservationExpiring` | Meaningful only before the reservation window expires; arriving late is wrong | **PERSISTENT**, TTL matching deadline, higher priority only if genuinely needed |
| `UserTypingIndicator` | Carries real-time info only; stale by a few seconds is useless | **NON_PERSISTENT**, low priority, TTL of a few seconds |
| `SecurityIncidentDetected` | Needs early handling and must not be lost during a broker outage | **PERSISTENT**, high priority, TTL per incident intake policy |

This table is only a **design input**. There is no universal formula like "every command = PERSISTENT + priority 9 + TTL 0." Four separate questions must be answered:

1. **Is losing a message on broker failure acceptable?** → delivery mode.
2. **Within the same destination, are some messages more urgent than others?** → priority.
3. **After how long is a message no longer worth delivering to a consumer?** → TTL.
4. **If a message is delivered, what happens if business processing fails?** → acknowledgment, retry, idempotency, and error workflows, **not** merely setting those three headers.

### 1.1. Lifecycle model

```mermaid
flowchart LR
    A["Producer<br/>chooses deliveryMode / priority / TTL"] --> B["JMS send()"]
    B --> C["Broker: authenticate, route<br/>store message per policy"]
    C --> D{"Message still valid?"}
    D -->|"TTL expired"| X["Expiry / discard<br/>per broker config"]
    D -->|"Not expired"| E["Queue / topic subscription<br/>pending + dispatch"]
    E --> F["Consumer receive()"]
    F --> G{"Ack / commit?"}
    G -->|"Yes"| H["Complete dequeue"]
    G -->|"Rollback / disconnect"| I["Redelivery / DLQ<br/>per policy"]
```

**Delivery mode** mainly concerns the broker's ability to retain messages across failures. **Priority** influences dispatch decisions **when choices exist**. **TTL** sets the validity window for message delivery. These three choices **do not replace** business transaction mechanisms.

## 2. Names, values, and JMS defaults

A JMS producer has three core send attributes: `deliveryMode`, `priority`, and `timeToLive`. Common JMS defaults:

| Option | Values | JMS default | Unit / meaning |
|---|---|---|---|
| Delivery mode | `DeliveryMode.PERSISTENT` or `DeliveryMode.NON_PERSISTENT` | `PERSISTENT` | Requested delivery durability |
| Priority | `0` to `9` | `4` | Priority level; higher numbers mean higher priority |
| TTL | `0` or non-negative milliseconds | `0` | `0` means **never expire by producer-set TTL** |
| `JMSExpiration` | `0` or epoch timestamp in milliseconds | Computed by provider at send | Absolute expiration timestamp |
| `JMSPriority` | `0`–`9` | Assigned by provider at send | Header observable by receivers |
| `JMSDeliveryMode` | `PERSISTENT` / `NON_PERSISTENT` | Assigned by provider at send | Header observable by receivers |

**These values are JMS requests/metadata.** A broker may enforce resource limits, TTL policies, address settings, or storage optimizations of its own. Actual expectations must be verified against the **JMS headers received on the message and end-to-end behavior**.

Two common sending APIs:

**JMS 1.1 (still works with Classic 5.x):**

```java
MessageProducer producer = session.createProducer(queue);

// Settings become defaults for subsequent sends on this producer.
producer.setDeliveryMode(DeliveryMode.PERSISTENT);
producer.setPriority(7);
producer.setTimeToLive(30_000L);
producer.send(message);

// Or configure SPECIFICALLY for one send call without changing defaults:
producer.send(message, DeliveryMode.NON_PERSISTENT, 2, 2_000L);
```

**JMS 2.0 / Jakarta Messaging simplified API:**

```java
JMSProducer producer = context.createProducer()
    .setDeliveryMode(DeliveryMode.PERSISTENT)
    .setPriority(7)
    .setTimeToLive(30_000L);

producer.send(queue, "payload");
```

With `MessageProducer.send(message, mode, priority, ttl)`, the QoS arguments apply **to that send call**. With `JMSProducer`, fluent setters update the state of the **producer instance** for subsequent `send` calls. Therefore, when reusing one producer for different message types, carefully manage setter state so you do not accidentally send a critical message with an overly short TTL or inflated priority.

## 3. PERSISTENT: what exactly are you asking the broker to guarantee?

### 3.1. Meaning under the JMS contract

`DeliveryMode.PERSISTENT` instructs the JMS provider to take storage measures so that a message **is not lost solely due to provider failure** after it has been successfully accepted according to session/transaction semantics. Providers typically write the message to a persistent store and recover it after restart/recovery.

```text
Producer
  | send(PERSISTENT)
  v
Broker  ────> persistent message store
  |           journal / KahaDB / JDBC ...
  |                  |
  |                  v
  |            recovery after broker restart
  v
Queue pending ──> Consumer ──> ack / commit ──> completed state
```

**What PERSISTENT does NOT promise:**

- It does not mean **a message can never be deleted**: a message can be acknowledged by a consumer, exceed its TTL, be purged/administratively deleted, or move to expiry/DLQ.
- It does not mean **business side effects run only once**. Crashing after a SQL write and before JMS ack can still trigger redelivery.
- It does not mean **a consumer has processed it** simply because `send()` or JMS `commit()` returned successfully.
- It cannot protect against all physical data loss such as disk corruption, deleted volumes, entire storage cluster loss, or misconfigured durability.
- It does not automatically replicate data to another broker or migrate stores between **ActiveMQ Classic** and **Artemis**.

For a producer using a transacted session, a message is generally considered finalized after **session commit succeeds**. If the producer crashes before commit, the broker may roll back the transaction and the message will not exist in the queue. If the network drops right around commit, the outcome can be **unknown from the client side**: you must use an idempotency key and status reconciliation instead of resending as a new business operation.

### 3.2. When to choose PERSISTENT?

Choose it for messages whose loss would cause the system to **drop a business obligation**, such as invoice issuance commands, refunds, order updates, or critical events serving multiple subscribers.

However, **PERSISTENT + short TTL** can still make sense: for example, a reservation command that must be processed within a 30-second window. Upon expiration, there must be a status-update/compensation mechanism; never let the producer unilaterally assume the command succeeded.

For a PERSISTENT message to genuinely survive a restart, additional conditions are required:

1. The broker has persistence enabled and the store is working, flushing/syncing at the selected durability level.
2. The destination exists with the required durability; for topics, a **durable subscription** or corresponding queue is needed if offline subscribers must receive messages.
3. The message has not expired, been acknowledged, deleted, or moved elsewhere.
4. A restarted container reattaches the exact broker data volume / JDBC database with no storage compatibility errors.
5. Monitoring is in place for journal/disk, expired/dead-letter messages, and backlog.

### 3.3. Cost of PERSISTENT

Persistent delivery can increase write I/O, flushes, index/store usage, and send confirmation latency; the impact depends on batching, disk, journal sync, and broker version. When disk is slow or the store nears capacity, **the producer can slow down or hit flow control**, regardless of how fast consumers are.

Do not lower durability just because a synthetic benchmark shows `NON_PERSISTENT` is faster. Quantify **acceptable data loss** and test recovery first, then optimize batching/connection reuse, journal, and storage.

## 4. NON_PERSISTENT: reduced durability requirement, not "lost immediately on restart"

`DeliveryMode.NON_PERSISTENT` tells the JMS provider that the application **does not require preserving the message across provider failures** at the PERSISTENT level. The broker can apply optimizations with fewer synchronous writes; some implementations may still temporarily write/page part of the data to disk under memory pressure.

### 4.1. Use for streams where stale data can be skipped

Suitable examples:

- Typing indicators and live user presence status.
- High-frequency telemetry samples where losing a few samples is acceptable.
- New snapshots continuously superseding older snapshots, provided consumers have another way to fetch current state.
- Ephemeral UI notifications that can be regenerated.

**NON_PERSISTENT is unsuitable** when losing a single message leaves the system in a hard-to-recover state, such as payment charges or legal transaction records.

### 4.2. Right and wrong experiments

Suppose two messages are sent:

```text
P-01  PERSISTENT      priority=4   TTL=0
NP-01 NON_PERSISTENT  priority=4   TTL=0
```

After restarting the broker:

- If `P-01` remains in the queue after a **proper restart/recovery**, the test matches durability expectations.
- If `NP-01` disappears, that behavior is permitted by the delivery mode.
- **If `NP-01` is still present**, you **cannot conclude the configuration is wrong**: the provider may have preserved the message during a clean restart. `NON_PERSISTENT` means "no commitment to retain," **not "must delete on restart."**

**Distinguish broker restart from container recreation:** In Docker, failing to re-mount the same volume can leave the new broker's entire persistent store empty. If you test PERSISTENT without verifying mount/store identity, you may mistake a container deployment error for a JMS behavior.

## 5. Priority 0–9: a dispatch ordering hint, not a strict queue

JMS defines **10 priority levels**, from `0` (lowest) to `9` (highest). `4` is the default. In practice, levels are often grouped as:

- `0`–`4`: regular messages.
- `5`–`9`: messages needing earlier handling.

A producer can send a `JMSPriority=9` message after a `JMSPriority=1` message, yet that **does not guarantee** priority 9 will always be the first message received by a consumer.

### 5.1. What priority does NOT guarantee

1. Low-priority messages already **dispatched/prefetched** to a consumer are not recalled by the broker just because a high-priority message arrived.
2. A consumer busy processing a long low-priority message is not interrupted to yield CPU to a high-priority message.
3. When a queue does not have priority dispatch enabled (or the store/dispatcher does not support or is not configured for it), `JMSPriority` may remain an observable header without altering processing order.
4. Multiple consumers, network bridges, redeliveries, transactions, and message grouping can cause **completion** order to differ from send order or broker dispatch order.
5. High priority does not allow a producer to bypass quotas, store limits, authorization, or acknowledgments.
6. Priority applies within the scope of a **destination/queue and dispatch mechanism**; there is no global priority ordering across all queues/topics in a broker.

JMS providers are expected to make a best effort to deliver higher-priority messages sooner when possible, but **there is no strict priority ordering guarantee**. For hard SLAs on urgent messages, consider **a dedicated queue + dedicated consumer capacity**, rather than relying solely on `priority=9`.

### 5.2. Classic configuration to observe prioritized dispatch

In ActiveMQ Classic, to test priority on a queue, check whether **prioritizedMessages** is enabled for the destination. Fragment inside `<destinationPolicy>` / `<policyEntries>` of `conf/activemq.xml`:

```xml
<policyEntry queue="lab.qos.>" prioritizedMessages="true" />
```

If the broker already has a `destinationPolicy`, **merge `policyEntry` into the existing configuration**; do not create multiple competing `destinationPolicy` elements. This attribute enables Classic's prioritized message dispatch mechanism, though observed ordering still depends on store, prefetch, consumers, and version. Check broker logs/management alongside actual receive results.

For example, the lab queue is `lab.qos.orders`, which matches the wildcard `lab.qos.>`.

In **Artemis**, priority is represented in the message and Artemis queue dispatch according to provider semantics, and does not use Classic's XML `prioritizedMessages`. Do not copy Classic destination policy configuration into Artemis `broker.xml`.

### 5.3. Why prefetch skews test conclusions

Suppose a consumer is already connected and the broker prefetches 100 priority-1 messages into the consumer's buffer. Then the producer sends a priority-9 message. The consumer may still be working through the already-delivered low-priority messages; you cannot use that result to conclude "priority does not work."

To test **dispatch priority** meaningfully:

1. Ensure the queue starts empty, with **no active consumer**.
2. Send several low- and high-priority messages; commit them **before starting the consumer**.
3. Configure priority dispatch on the broker (for Classic) and use a small prefetch to reduce noise.
4. Start a fresh consumer and record `JMSPriority` alongside the actual receive order.
5. Repeat multiple times and describe the result as **measured behavior of that specific broker**, rather than generalizing it as a JMS guarantee.

With the ActiveMQ Classic client, you can limit queue prefetch in the lab:

```java
ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
ActiveMQPrefetchPolicy prefetch = new ActiveMQPrefetchPolicy();
prefetch.setQueuePrefetch(1);
factory.setPrefetchPolicy(prefetch);
```

`ActiveMQPrefetchPolicy` belongs to `org.apache.activemq`. It is a **Classic client setting**, not a standard JMS API; if using the native Artemis client, check how to adjust Artemis consumer window/prefetch instead of copying this class.

### 5.4. Do not turn priority into permanent starvation

If urgent traffic is consistently heavy and the broker strictly favors high-priority messages, low-priority messages can suffer **starvation**. Measure oldest-message-age and per-class latency, and provision separate capacity/queues for slower workloads. Setting every message to priority 9 **destroys any differentiation**.

## 6. Time-to-live (TTL): once expired, messages are no longer delivered normally

`timeToLive` is a **duration in milliseconds**, specified by the producer at send time. With a positive TTL, the provider computes `JMSExpiration` from the send timestamp plus that duration. A TTL of 0 means **no expiration is set via this field**.

For example, if a message is sent at `2026-11-17T07:00:00.000Z` with TTL `5_000`:

```text
send at         07:00:00.000Z
TTL             5,000 ms
JMSExpiration   ~07:00:05.000Z

07:00:00 ─────── message valid for dispatch ──────┐
                                                  │
07:00:05                                       expired
                                                  │
                                      expiry / discard policy
```

Timestamp accuracy also depends on the provider's clock and machine clocks; synchronize system clocks when using tight, second-level SLAs.

### 6.1. When does TTL start?

- TTL starts when the **producer sends** the message, not when the consumer starts reading.
- TTL is not automatically "reset" after a broker restart, queue backlog, failover, or redelivery.
- Once a message has `JMSExpiration`, redeliveries **do not automatically extend** its expiration value.
- `setTimeToLive(0)` **does not** mean "send immediately"; it means no expiration based on send TTL. Dispatch timing can still be delayed by delivery delay, consumer availability, selectors, transactions, or quotas.

An expired message should normally not be dispatched to regular consumers under JMS semantics. However, **purging records from the store** may run on a periodic expiry job, so queue metrics or journal files may still reflect the message briefly. Do not conclude TTL is broken just because file sizes have not shrunk yet.

### 6.2. TTL and business deadline are two separate layers

For example, an inventory reservation request:

```json
{
  "commandId": "reserve-ord-801",
  "type": "ReserveInventory",
  "orderId": "ord-801",
  "deadlineAt": "2026-11-17T07:00:30Z"
}
```

The producer sends with a TTL close to the remaining time until `deadlineAt`. **However**, if the broker drops the message due to expiration, the order service still needs a mechanism to update `EXPIRED`/`FAILED` and notify the caller. The broker does not automatically complete a saga or compensate inventory.

Therefore, for critical deadline-bound work, use both:

- **Broker TTL:** limits pointless delivery of stale messages.
- **Contract deadline:** the consumer rechecks the deadline before causing side effects, and the orchestration system tracks overdue states.

### 6.3. TTL differs from delayed delivery and retry delay

| Mechanism | Purpose | Example |
|---|---|---|
| **TTL** | Stop normal delivery after expiration | UI indicator valid for only 5 seconds |
| **Delivery delay** | Prevent delivery **before** a future time | Payment reminder after 10 minutes |
| **Redelivery delay** | Delay the **retry attempt** after rollback/error | Retry network failure after 3 seconds |
| **Business deadline** | Business rule for completion cutoff | Inventory hold must finish before 17:00 |

If `deliveryDelay=10s` but `TTL=5s`, the message may **expire before ever being delivered to a consumer**. Do not use TTL as a scheduling mechanism; for scheduling, use a provider-supported feature with dedicated tests.

### 6.4. Where do expired messages go?

**Not every TTL-expired message automatically lands in the same DLQ.**

- **ActiveMQ Classic:** handles expired messages according to destination policy/dead-letter strategy and related attributes. Some environments route expired messages to a DLQ, while others drop them depending on configuration.
- **ActiveMQ Artemis:** can configure `expiry-address` so the broker moves expired messages to a dedicated tracking address/queue; without an appropriate expiry setup, messages may be discarded per the active policy.
- An expired message is different from a **poison message** moved to a DLQ after repeated failed deliveries. Monitor expiry and DLQ separately to track producer SLAs/quality.

Example Artemis fragment inside `<address-settings>`:

```xml
<address-setting match="lab.qos.#">
  <expiry-address>ExpiryQueue</expiry-address>
</address-setting>
```

And declare the expiry address/queue if the broker does not already have one, fragment **inside `<addresses>`**:

```xml
<address name="ExpiryQueue">
  <anycast>
    <queue name="ExpiryQueue" />
  </anycast>
</address>
```

This **preserves a trace of expired messages** for the lab; production operations need retention limits, access control, expiry queue sizing, and safe processing procedures. Do not confuse `expiry-address` with `dead-letter-address`. Artemis XML configuration **differs from** Classic policies.

## 7. Recommended QoS combinations by message type

| Use case | Delivery mode | Priority | Reference TTL | Rationale |
|---|---|---:|---|---|
| Payment/refund | PERSISTENT | 4–6 | 0 or explicitly designed deadline | Never drop obligation; business correctness requires idempotency |
| Order/invoice creation | PERSISTENT | 4 | Validity window, possibly 0 | Avoid losing work on broker restart; monitor backlog |
| Security alert | PERSISTENT | 7–9 | Per investigation requirements, usually not too short | Needs priority without dropping evidence across brief disruptions |
| Loss-tolerant clickstream events | NON_PERSISTENT | 1–3 | Seconds to minutes per SLA | Stale data has low value; optimize throughput |
| Presence/typing indicator | NON_PERSISTENT | 0–2 | 2–10 seconds | State ages out quickly; low priority |
| Real-time inventory check request | Per recovery capability | 4–6 | Matching timeout/deadline | Late replies may be useless, though losing requests also has a cost |
| Non-urgent marketing email | PERSISTENT if mandatory | 1–3 | Per campaign | Can tolerate delay; avoid competing with payments |

**The TTL ranges only illustrate selection methodology**, not system-wide optimal values. A sound TTL must stem from actual SLAs, expected backlog duration, the cost of dropping a message, and expiry handling. If you pick a TTL shorter than typical queue wait time, the producer itself introduces intentional work loss.

**Avoid configuring all four parameters as a single "profile" for an entire queue**: one queue may carry different message types with different deadlines. If priority and processing-speed requirements diverge sharply, splitting into dedicated queues is usually easier to operate and meet SLOs.

## 8. Runnable Java JMS lab: sending, browsing headers, and verifying dispatch

The lab uses the **ActiveMQ Classic 5.19.x JMS client** (`javax.jms`). The Classic OpenWire client can connect to a Classic broker or an **Artemis broker with OpenWire enabled**, though priority/expiry policies must be configured per broker. Do not mix `javax.jms` from this example with `jakarta.jms` when copying code.

### 8.1. Environment requirements

- JDK 17, Maven 3.9+, an ActiveMQ Classic broker with OpenWire endpoint `tcp://127.0.0.1:61616`. If using Artemis, configure a Netty acceptor supporting `OPENWIRE` and create the corresponding anycast queue.
- A test account with send/browse/consume permissions on queue `lab.qos.orders`; set `BROKER_USER` and `BROKER_PASSWORD`, or omit the user if the lab broker allows anonymous access.
- Do not run a background consumer on this queue while testing priority/TTL.
- If testing restarts, ensure the broker has a persistent store and uses the **same storage** after restart/recreate.

### 8.2. Maven `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo.messaging</groupId>
  <artifactId>producer-qos-lab</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>activemq-client</artifactId>
      <version>5.19.12</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.5.1</version>
      </plugin>
    </plugins>
  </build>
</project>
```

### 8.3. Java `ProducerQosLab`

Create `src/main/java/demo/ProducerQosLab.java`:

```java
package demo;

import org.apache.activemq.ActiveMQConnectionFactory;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.QueueBrowser;
import javax.jms.Session;
import javax.jms.TextMessage;

import java.time.Instant;
import java.util.Enumeration;

public final class ProducerQosLab {
    private static final String QUEUE_NAME = "lab.qos.orders";

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            usage();
            return;
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        // Lab: reduce prefetch noise when observing order,
        // still does not create a strict priority ordering guarantee.

        try (Connection connection =
                     user == null || user.isBlank()
                             ? factory.createConnection()
                             : factory.createConnection(user, password)) {
            connection.start();

            switch (args[0]) {
                case "send" -> send(connection, args);
                case "browse" -> browse(connection);
                case "consume" -> {
                    if (args.length != 2) {
                        usage();
                        return;
                    }
                    consume(connection, Integer.parseInt(args[1]));
                }
                default -> usage();
            }
        }
    }

    private static void send(Connection connection, String[] args)
            throws JMSException {
        if (args.length != 5) {
            usage();
            return;
        }

        String businessId = args[1];
        int mode = switch (args[2].toLowerCase()) {
            case "persistent" -> DeliveryMode.PERSISTENT;
            case "nonpersistent" -> DeliveryMode.NON_PERSISTENT;
            default -> throw new IllegalArgumentException(
                    "delivery must be persistent or nonpersistent");
        };

        int priority = Integer.parseInt(args[3]);
        long ttlMillis = Long.parseLong(args[4]);

        if (priority < 0 || priority > 9 || ttlMillis < 0) {
            throw new IllegalArgumentException(
                    "priority 0..9 and ttlMillis >= 0 required");
        }

        Session session =
                connection.createSession(true, Session.SESSION_TRANSACTED);
        try {
            Queue queue = session.createQueue(QUEUE_NAME);
            MessageProducer producer = session.createProducer(queue);
            try {
                TextMessage message = session.createTextMessage(
                        "work:" + businessId);
                message.setStringProperty("businessId", businessId);

                // Set QoS specifically for THIS send call.
                producer.send(message, mode, priority, ttlMillis);
                session.commit();

                System.out.println("SENT " + businessId);
                printHeaders(message);
            } finally {
                producer.close();
            }
        } catch (JMSException | RuntimeException failure) {
            session.rollback();
            throw failure;
        } finally {
            session.close();
        }
    }

    private static void browse(Connection connection) throws JMSException {
        Session session =
                connection.createSession(false, Session.AUTO_ACKNOWLEDGE);
        try {
            Queue queue = session.createQueue(QUEUE_NAME);
            QueueBrowser browser = session.createBrowser(queue);
            try {
                Enumeration<?> messages = browser.getEnumeration();
                int count = 0;

                while (messages.hasMoreElements()) {
                    Message message = (Message) messages.nextElement();
                    printHeaders(message);
                    count++;
                }
                System.out.println("BROWSED count=" + count);
            } finally {
                browser.close();
            }
        } finally {
            session.close();
        }
    }

    private static void consume(Connection connection, int max)
            throws JMSException {
        if (max < 1 || max > 1000) {
            throw new IllegalArgumentException("max must be 1..1000");
        }

        Session session =
                connection.createSession(true, Session.SESSION_TRANSACTED);
        try {
            Queue queue = session.createQueue(QUEUE_NAME);
            MessageConsumer consumer = session.createConsumer(queue);
            try {
                for (int i = 0; i < max; i++) {
                    Message message = consumer.receive(2000L);
                    if (message == null) {
                        System.out.println("NO_MORE_MESSAGES");
                        break;
                    }

                    printHeaders(message);
                    // Lab only logs. A real handler must complete
                    // idempotent business work before commit.
                    session.commit();
                    System.out.println("CONSUMED_AND_COMMITTED");
                }
            } finally {
                consumer.close();
            }
        } catch (JMSException | RuntimeException failure) {
            session.rollback();
            throw failure;
        } finally {
            session.close();
        }
    }

    private static void printHeaders(Message message) throws JMSException {
        int deliveryMode = message.getJMSDeliveryMode();
        long expiration = message.getJMSExpiration();

        System.out.printf(
                "businessId=%s, mode=%s, priority=%d, "
                + "expiration=%s, redelivered=%s, messageId=%s%n",
                message.getStringProperty("businessId"),
                deliveryMode == DeliveryMode.PERSISTENT
                        ? "PERSISTENT" : "NON_PERSISTENT",
                message.getJMSPriority(),
                expiration == 0L
                        ? "NO_TTL"
                        : Instant.ofEpochMilli(expiration).toString(),
                message.getJMSRedelivered(),
                message.getJMSMessageID());
    }

    private static void usage() {
        System.out.println(
                "send <businessId> persistent|nonpersistent <0..9> <ttlMs>");
        System.out.println("browse");
        System.out.println("consume <max>");
    }
}
```

**Why does the code use a transaction?** The producer wants to distinguish "QoS configured" from "send finalized," so it uses `Session.SESSION_TRANSACTED` and `session.commit()`. The lab consumer also commits after each message so logs show messages being removed from the queue. These transactions manage JMS only, with **no** database or business side effects.

**Why `QueueBrowser`?** `browse` lets you inspect `JMSDeliveryMode`, `JMSPriority`, and `JMSExpiration` of pending messages **without consuming them**. `QueueBrowser` is not a consistent snapshot if concurrent producers/consumers are active; therefore, use an isolated lab queue with no background workers running.

**Why not use `JMSMessageID` itself for deduplication?** Message IDs are assigned by the provider after send; if a producer retries a logical command, a new message ID may be generated. Use a business-stable `businessId`/idempotency key and persist processing state on the consumer side.

### 8.4. Running send commands with different QoS settings

Set environment variables for the lab broker. Bash:

```bash
export BROKER_URL='tcp://127.0.0.1:61616'
export BROKER_USER='labuser'
export BROKER_PASSWORD='lab-only-password'
```

PowerShell:

```powershell
$env:BROKER_URL = 'tcp://127.0.0.1:61616'
$env:BROKER_USER = 'labuser'
$env:BROKER_PASSWORD = 'lab-only-password'
```

If the broker requires no login, omit `BROKER_USER` so the code calls no-arg `createConnection()`. Use actual lab credentials; do not commit secrets.

Send three messages:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.ProducerQosLab' '-Dexec.args=send payment-101 persistent 4 0'

mvn -q compile exec:java '-Dexec.mainClass=demo.ProducerQosLab' '-Dexec.args=send urgent-101 persistent 9 60000'

mvn -q compile exec:java '-Dexec.mainClass=demo.ProducerQosLab' '-Dexec.args=send typing-101 nonpersistent 1 3000'

mvn -q compile exec:java '-Dexec.mainClass=demo.ProducerQosLab' '-Dexec.args=browse'
```

Record your observations:

| ID | Delivery mode header | Priority header | Expiration header |
|---|---|---:|---|
| `payment-101` | PERSISTENT | 4 | `NO_TTL` / `JMSExpiration=0` |
| `urgent-101` | PERSISTENT | 9 | Roughly 60 seconds after send time |
| `typing-101` | NON_PERSISTENT | 1 | Roughly 3 seconds after send time |

`typing-101` may have already expired right before `browse` runs because each Maven invocation boots a new JVM; that is the **expected** result, not a bug failing to send the message. To inspect the header accurately, use a longer TTL on the first run, or write an integration test running the steps inside the same JVM to minimize startup delay.

### 8.5. Experiment 1 — TTL prevents late delivery

With the isolated lab queue and no workers running:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.ProducerQosLab' '-Dexec.args=send expire-fast persistent 4 2000'
```

Wait **more than 2 seconds**, then run:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.ProducerQosLab' '-Dexec.args=browse'
mvn -q compile exec:java '-Dexec.mainClass=demo.ProducerQosLab' '-Dexec.args=consume 10'
```

`expire-fast` is no longer expected to be delivered normally after its TTL. If the broker has an `expiry-address` or policy routing expired messages to a DLQ/expiry queue, look there. If another consumer already received the message **before TTL**, processing may still be underway; TTL is not a mechanism to cancel tasks already started.

**Verification:** record the `JMSExpiration` from the send, the timestamps of `browse` and `consume`, and the broker's expired message count; do not infer that the message was physically deleted at the exact millisecond of expiration.

### 8.6. Experiment 2 — Dispatch priority

On an empty lab queue and before starting the consumer, send low-priority messages first:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.ProducerQosLab' '-Dexec.args=send low-a persistent 1 0'
mvn -q compile exec:java '-Dexec.mainClass=demo.ProducerQosLab' '-Dexec.args=send low-b persistent 1 0'
mvn -q compile exec:java '-Dexec.mainClass=demo.ProducerQosLab' '-Dexec.args=send high-a persistent 9 0'
mvn -q compile exec:java '-Dexec.mainClass=demo.ProducerQosLab' '-Dexec.args=send high-b persistent 9 0'

mvn -q compile exec:java '-Dexec.mainClass=demo.ProducerQosLab' '-Dexec.args=consume 4'
```

If Classic has `prioritizedMessages="true"` enabled and there is no dispatch/prefetch interference, you may observe priority 9 before priority 1. If FIFO order appears, check the **broker policy**, queue state when the consumer connected, client prefetch, store, and version before drawing conclusions.

**Lab criterion:** record the observed receive order and explain mechanisms that can cause a different order; do not write unit tests asserting strict absolute ordering because JMS does not guarantee it.

### 8.7. Experiment 3 — Restart while PERSISTENT messages remain pending

1. Send `persist-test` with `PERSISTENT`, TTL 0, and no consumer running.
2. Run `browse` to record `businessId`, `JMSDeliveryMode`, and `JMSMessageID`.
3. Restart the broker **preserving its persistent store**; if using Docker, ensure the same named volume is mounted.
4. Run `browse` again to locate the message; then run `consume 1` (if the queue holds exactly one message) and observe the queue count drop.
5. Repeat with a `NON_PERSISTENT` message, recording the result without **expecting it to necessarily disappear**.

If a `PERSISTENT` message is missing after restart, check pre-restart acks, TTL, expiry/DLQ, store, journal sync, and volume; **simply seeing an empty queue is not enough to conclude**.

## 9. Short snippet with JMSContext/JMSProducer (Artemis Jakarta)

New applications using the **Artemis Jakarta client** can set the same QoS via the fluent API; the JMS semantics remain the same as in Classic 5.x.

Example dependency:

```xml
<dependency>
  <groupId>org.apache.artemis</groupId>
  <artifactId>artemis-jakarta-client</artifactId>
  <version>2.57.0</version>
</dependency>
```

Java SE code (`jakarta.jms`):

```java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Queue;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

// Fragment inside a method with url, user, password configured by caller.
try (ActiveMQConnectionFactory factory =
         new ActiveMQConnectionFactory(url, user, password);
     JMSContext context =
         factory.createContext(JMSContext.SESSION_TRANSACTED)) {

    Queue queue = context.createQueue("lab.qos.orders");

    JMSProducer producer = context.createProducer()
        .setDeliveryMode(DeliveryMode.PERSISTENT)
        .setPriority(8)
        .setTimeToLive(15_000L);

    producer.send(queue, "urgent-work");
    context.commit();
}
```

**Notes:**

- `artemis-jakarta-client` uses `jakarta.jms`; the earlier Classic example used `javax.jms`. Pick the right dependency and **do not mix namespaces**.
- `JMSContext` manages the connection/session and is `AutoCloseable`. `JMSProducer` does not need/have `close()`.
- A reused fluent producer **retains** its priority/TTL settings for subsequent sends; for multiple message types, configure per branch or use separate producer instances.
- If `deliveryDelay` is needed, it is a **different feature from TTL** and actual support in your provider/version must be verified.
- Classic-specific settings (`prioritizedMessages`, Classic prefetch policy) do not automatically apply to Artemis.

## 10. Measure what actually matters in production

Merely counting `send()` calls is insufficient to evaluate QoS. At minimum, separate these metric groups:

| Group | Metrics to monitor | Meaning |
|---|---|---|
| Producer | `send` error/timeout, JMS transaction commit latency, throughput by delivery mode | How many sends were accepted/committed by the provider |
| Queue | pending count, dispatched/inflight count, oldest message age | Whether backlog and delay are exceeding TTL/SLA |
| Expiry | expired count, expiry address/queue depth and retention duration | Whether too many messages are dropped due to overly short TTLs |
| Priority | latency/p95/p99 by priority class, low-class starvation | Whether priority provides real benefit and stays fair |
| Persistence | store/journal usage, disk I/O latency, flow control, fsync policy | Whether persistent sends threaten throughput or recovery |
| Consumer | ack/rollback/redelivery, DLQ count, business outcome, idempotency duplicate | Whether messages are processed safely rather than merely delivered |
| Broker lifecycle | restart/recovery time, journal errors, volume identity | Whether PERSISTENT actually survives outages |

### 10.1. Notable practical traps

**Trap A — "PERSISTENT means never lost."**  
False if the message exceeds TTL, was acked, was purged, used a different volume, or finished processing. Persistence is a **guarantee across provider failure under proper configuration**, not infinite retention.

**Trap B — "NON_PERSISTENT must disappear after restart."**  
False. The provider may still preserve it under certain circumstances; the application just must not **rely** on it.

**Trap C — "Priority 9 always runs before priority 1."**  
False when messages are already prefetched, the broker has not enabled prioritized dispatch, or multiple consumers exist. For stable urgent SLAs, allocate dedicated workers/queues and monitor latency.

**Trap D — "TTL equals producer timeout."**  
False. TTL bounds **message delivery validity after send**; send-call timeout is about transport/broker response; consumer deadlines and request/reply timeouts are separate contracts.

**Trap E — "Expired messages automatically retry or go to DLQ."**  
False. Expired messages may be dropped or moved to an expiry address depending on the broker. Processing-failure retries and dead-lettering after redelivery require separate policies.

**Trap F — "Expiring TTL cancels an already-running task."**  
False. If a consumer received the message before expiration, TTL does not guarantee canceling an in-flight REST call or SQL transaction. For strict deadlines, the consumer must check `deadlineAt` itself and protect side effects.

**Trap G — "Sending PERSISTENT gives exactly-once."**  
False. A producer can hit an uncertain outcome if the network drops at commit time; consumers can redeliver after crashes. Use `businessId` and idempotency/inbox/outbox as needed.

### 10.2. Recommendation for per-message-class policy design

Document the contract for each message type:

```yaml
# Example expressing BUSINESS POLICY; not broker configuration.
messageType: InventoryReservationRequested
deliveryMode: PERSISTENT
priority: 6
ttlMillis: 30000
businessDeadlineField: deadlineAt
idempotencyField: commandId
expirationHandling: mark-reservation-expired-and-notify-caller
```

Specifying `expirationHandling` prevents the system from treating "the broker dropped an expired message" as business success. Priority should have a **measurable target** (such as p95 under X seconds when a queue has backlog); otherwise, tweaking priority numbers is purely cosmetic.

## 11. Scenario questions with answers

**Question 1.** A payment capture command is sent `PERSISTENT`, priority 9, TTL 5 seconds. The broker takes 8 seconds to drain its backlog. Is the command guaranteed to execute?

**Answer:** No. The command may expire before being dispatched. Priority 9 does not bypass all backlog/in-flight messages; measure latency, choose TTL according to real deadlines, and handle overdue outcome reporting.

**Question 2.** Two messages with priority 1 and 9 have already been dispatched by the broker to a consumer with a large prefetch. Which message is processed first?

**Answer:** Depends on the order already delivered to the client and processing logic; the broker may not reorder prefetched messages. JMS does not require strict priority ordering.

**Question 3.** A `NON_PERSISTENT` message survives a clean broker restart. Does this violate JMS?

**Answer:** No. This delivery mode does not require the provider to protect the message against failure; the provider is still **permitted** to retain messages under favorable conditions.

**Question 4.** A producer sends `PERSISTENT` in `SESSION_TRANSACTED` but forgets `commit()` and closes the session. Is the message durably stored?

**Answer:** Uncommitted transactions are rolled back when the session closes; this must not be treated as a successfully finalized send.

**Question 5.** A message has a 3-second TTL and a 5-second redelivery delay after the first processing failure. Might it never be redelivered?

**Answer:** Yes. Expiration is not extended upon redelivery; the message can expire before it becomes eligible for retry. TTL and retry windows must be designed consistently.

**Question 6.** An important event was published `PERSISTENT` to a topic, but a long-offline subscriber never sees it. What could be wrong?

**Answer:** The subscriber may not have been durable/created at publish time, TTL expired, the broker store/policy did not retain data, or the corresponding subscription already acked it. Producer persistence **does not automatically create durable subscriptions**.

**Question 7.** The client sent successfully, yet the message is no longer in the queue. How can you distinguish a processed message from an expired message?

**Answer:** Correlate message/business IDs with logs and business state, queue enqueue/dequeue/expired counts, expiry address, ack/commit, and DLQ. Observing an empty queue alone is insufficient.

## 12. Hands-on checklist

- [ ] I know when `PERSISTENT` is required and understand that `NON_PERSISTENT` does not request durability across provider failures.
- [ ] I set `priority` within 0–9 and verify whether the broker actually prioritizes dispatch under queue backlog.
- [ ] I know `TTL=0` sets no expiration and positive TTL is measured in **milliseconds from send time**.
- [ ] I can read `JMSDeliveryMode`, `JMSPriority`, and `JMSExpiration` from messages in `QueueBrowser`.
- [ ] I distinguish `JMSExpiration` from request timeouts, delivery delays, redelivery delays, and business deadlines.
- [ ] I test PERSISTENT across restarts with the **exact same persistent store**, without mistaking NON_PERSISTENT survival for a guarantee.
- [ ] I verify expiry/DLQ policies and know how to report business outcomes when commands expire.
- [ ] I have idempotency keys, handling for uncertain send states, producer/broker/consumer metrics, and recovery procedures.

## 13. References

- [Jakarta Messaging — MessageProducer (delivery mode, priority, TTL, send overloads)](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/messageproducer).
- [Jakarta Messaging — JMSProducer](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/jmsproducer).
- [Jakarta Messaging — Message: JMSDeliveryMode, JMSPriority, JMSExpiration](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/message).
- [Apache ActiveMQ Classic — Message Priority](https://activemq.apache.org/components/classic/documentation/message-priority).
- [Apache ActiveMQ Classic — Message Expiration](https://activemq.apache.org/components/classic/documentation/message-expiration).
- [Apache ActiveMQ Artemis — Message Expiry](https://artemis.apache.org/components/artemis/documentation/latest/message-expiry.html).
- [Apache ActiveMQ Artemis — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html).
- [Apache ActiveMQ Artemis — Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html).
