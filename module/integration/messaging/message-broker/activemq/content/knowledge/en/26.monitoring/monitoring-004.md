# Oldest Message Age, Queue Wait Time, and End-to-End Latency

> **Chapter:** Monitoring  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Understanding Apache ActiveMQ Classic and Artemis for asynchronous communication with queues, topics, routing, and JMS; practicing Java producers/consumers, acknowledgment, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Focus:** Accurately measuring **the age of the oldest outstanding message**, **delivery wait time**, and **end-to-end latency from origination to processing/commit**. Distinguishing broker statistics from application timestamps, configuring Classic/Artemis monitoring, establishing SLOs, and investigating “few messages left in the queue, yet customers are still waiting a long time.”

## 1. The problem: QueueSize drops, yet requests remain delayed

Suppose the system receives `GenerateInvoice(orderId)` commands via queue `billing.invoice.jobs`. Over the last 10 minutes, the dashboard reports:

- `EnqueueCount` increasing steadily, consumer count = 4.
- `QueueSize` near 0.
- Business request `orderId=O-302` still has no invoice after 12 minutes.
- A worker with a large prefetch had the message **dispatched** by the broker, yet the handler has not reached it; or the message is sitting in an unACKed transaction or awaiting redelivery.

The claim **“QueueSize ≈ 0 so the pipeline has no latency”** can be false. The system may have few pending messages, while one or more messages are **dispatched/in-flight** and still awaiting business completion.

This guide answers three **distinct** questions:

1. **Oldest message age:** which outstanding processing obligation has existed **the longest** as of the observation time?
2. **Wait time:** how long did a message wait **before it became eligible/was picked up by a consumer**?
3. **End-to-end latency:** from when business logic created the event/command until the result was durably committed, **how long did it take**?

These three metrics are related, **not interchangeable**. A high-throughput queue can still hold one poison message waiting for hours; the p95 of completed messages can look healthy while **uncompleted** messages are breaching deadlines.

## 2. Map out the exact timestamps before measuring

A message passes through many timestamps, and **not all of them are available via the JMS API**.

```mermaid
sequenceDiagram
    participant D as Business/DB
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    participant X as Downstream DB/API
    D->>P: t0: event created/committed
    P->>B: t1: send(), JMS timestamp
    Note over B: t2: broker receives/routes/persists<br/>may follow send or transaction commit
    Note over B: t3: eligible-to-dispatch<br/>after delay/selector/TTL policy
    B->>C: t4: dispatch (may enter prefetch)
    C->>C: t5: receive() returns message
    C->>X: t6: start processing
    X-->>C: t7: side effect/DB committed
    C->>B: t8: JMS ack/Session.commit()
    Note over B,C: On failure: redelivery can repeat<br/>t4..t8 multiple times
```

Use consistent notation:

| Timestamp | How to collect | Reliability / caveats |
|---|---|---|
| `t0 = businessCreatedAt` | DB outbox commit timestamp or producer-assigned event envelope | Must define precisely: *before* or *after* DB commit |
| `t1 = providerSendTimestamp` | `message.getJMSTimestamp()` | Assigned by JMS provider when handed off to send; **does not mean broker persisted it** |
| `t2 = brokerEnqueuedAt` | Broker/plugin/trace or dedicated event telemetry | No portable JMS API returns this directly for every message |
| `t3 = eligibleAt` | Delivery delay/scheduled time and policy | Broker may hold a message even after send; not always exposed portably |
| `t4 = dispatchedAt` | Specialized broker metrics/tracing | Prefetch causes dispatch to happen before `receive()` |
| `t5 = receiveReturnedAt` | `System.currentTimeMillis()` immediately after `receive()` | Consumer-side timestamp; differs from broker dispatch |
| `t6 = handlerStartedAt` | Application instrumentation | Can be later than t5 if buffered inside app |
| `t7 = businessCommittedAt` | DB/gateway transaction record | **Most important** for business SLOs when side effects are the goal |
| `t8 = jmsCommitReturnedAt` | After `session.commit()` returns success | Closes the JMS transaction; does not prove all external side effects succeeded |

### 2.1. Formulas — without calling every interval “queue wait”

```text
Business end-to-end completed latency:
    E2E_business = t7 - t0

JMS processing lifecycle to acknowledgment:
    E2E_to_ack = t8 - t0

Provider-to-receive age (observed from JMS):
    provider_to_receive = t5 - t1

Broker residence before dispatch (requires accurate broker timestamp):
    broker_dispatch_wait = t4 - t2

Client buffer / dispatch-to-receive time:
    client_buffer_wait = t5 - t4

Handler start delay:
    consumer_local_wait = t6 - t5

Processing service time:
    handler_time = t7 - t6

JMS completion overhead:
    ack_completion_time = t8 - t7

An ideal linear processing segment:
    E2E_to_ack ≈ (t1-t0)+(t2-t1)+(t4-t2)
               +(t5-t4)+(t6-t5)+(t7-t6)+(t8-t7)
```

This decomposition is for **explanation**, not a set of default Classic/Artemis metrics. With retries, a message can go through multiple dispatch–receive–rollback–delay cycles before commit, so do not sum a single pass while ignoring retry loops.

**Specifically:** `t5 - JMSTimestamp` **is not pure queue wait**. It can include producer/network/broker storage, scheduled delays, time in the broker, client prefetch, redelivery, and clock skew. If you only have those two timestamps, name it honestly as **`send_to_receive_age`** or **`provider_to_receive_latency`**, rather than claiming it is exact “broker queue wait”.

### 2.2. Using clock types properly

- `System.nanoTime()`: suitable for **measuring durations within one JVM/process**, such as handler runtime or how long `receive(5000)` blocked. Never export raw nanoTime values to subtract across different hosts/JVMs.
- `System.currentTimeMillis()` and `Instant.now()`: suitable for **epoch timestamps** compared across producer–broker–consumer, though subject to clock sync errors and clock adjustments. Use NTP/chrony and monitor skew.
- `JMSTimestamp`: assigned by the provider by default, but can be `0` if the producer disables timestamps and the provider honors that hint. **Never assume it is always positive**.
- `businessCreatedAt`: recorded in the envelope/outbox using a consistent UTC epoch milliseconds convention; if captured before a long DB transaction, E2E includes that transaction time. That may be intentional, but must be stated clearly.

Example of two hosts with clock skew:

```text
Producer clock is 400ms fast.
Consumer clock is accurate.
consumerNow - producerCreatedAt = -150ms

A negative value does NOT prove “the message traveled backward in time.”
It can be clock skew or an untrusted timestamp.
```

Do not clamp every negative value to 0 and silently inflate histograms: **count `clock_skew/invalid_timestamp`**, log selectively, and use synchronized clocks or tracing with server timestamps for cross-checking.

## 3. Which set of messages defines oldest message age?

The most meaningful definition for operators:

> **Oldest outstanding business age at time T** = `T - min(businessCreatedAt)` across all **unfinished obligations** in the observed scope.

The scope must be stated clearly: one queue, one durable subscription, one tenant, one workflow, or the whole system? `businessCreatedAt` can be replaced by `brokerEnqueuedAt` if monitoring strictly the lifespan **inside the broker**, but **never swap the two definitions silently**.

### 3.1. Three variants, three answers

| Proposed metric name | Target set | Meaning | Limitation |
|---|---|---|---|
| `oldest_pending_age_seconds` | Messages still **pending/not dispatched** in the queue | How long has a message been waiting for the broker to assign it? | Excludes prefetched/in-flight messages |
| `oldest_unacked_age_seconds` | Pending **and** dispatched unACKed/uncommitted | Oldest incomplete delivery obligation | Broker may not provide a single built-in gauge covering both sets accurately |
| `oldest_business_outstanding_age_seconds` | All commands/events without completed side effects, including retries/replays | How long is the oldest customer job still waiting? | Requires DB/inbox/outbox/state machine or application telemetry |

Never call `oldest_pending_age` **“oldest message age across the entire pipeline”** if a message has been sitting in a worker buffer.

### 3.2. A numeric example exposing the “QueueSize illusion”

At `12:10:00`:

| Message | `businessCreatedAt` | State | Current age |
|---|---|---|---:|
| `A` | 12:00:00 | Dispatched to consumer 1, not yet committed | **600 s** |
| `B` | 12:08:00 | Pending in queue | **120 s** |
| `C` | 12:09:45 | Pending in queue | 15 s |
| `D` | 12:09:59 | Processed/committed successfully | No longer outstanding |

Results:

- `oldest_pending_age = 120s` (B).
- `oldest_unacked_age = 600s` (A), if A is still unACKed.
- `oldest_business_outstanding_age >= 600s` if A has not completed its side effect.
- `QueueSize` under a broker's specific semantics cannot deduce A/B/C on its own; you need to know whether it includes in-flight messages and check per-consumer status.

A chart showing only `QueueSize` and `consumerCount` can miss this failure: **a consumer connected but holding a message for 10 minutes**.

### 3.3. When is the “first message” not the oldest message?

“First message” usually means the first message **queue management sees in the current ordering**. It may not have the smallest `JMSTimestamp` when:

- Higher priority allows newer messages to jump ahead of older ones.
- Scheduled delivery or redelivery delay keeps an older message temporarily ineligible.
- Selectors, message groups, and consumer priority alter dispatch order.
- An older message was already prefetched and is no longer in the pending set.
- A message expired/moved to DLQ/was replayed as a new `TextMessage`.
- Paging/cursors and concurrent produce/consume shift snapshots or ordering.

Therefore, Artemis's **`getFirstMessageAge()` is the age of the *first message in the queue*** per the API, not a contract for “max age across all outstanding messages.” When you need authoritative oldest age, design instrumentation **covering pending + delivering + business state**, instead of renaming the method to `getOldestMessageAge` on dashboards.

## 4. Wait time: three measurements commonly confused

### 4.1. Waiting before dispatch vs. waiting inside the consumer

```text
Producer → Broker backlog → Dispatched / Prefetched → App receive → Handler
              |                    |                  |
              +-- broker wait ------+-- buffer wait ----+-- handler time
```

Suppose the broker dispatches 100 messages to a Classic consumer with `prefetch=100`. The handler processes each message in 2 seconds:

- The last message may be **dispatched very early**, then sit in the client buffer for ~198 seconds.
- That message's broker-side pending wait is near 0.
- Producer-to-receive age is still near 198 seconds.
- `InFlightCount` is high; `QueueSize` can be misleading without checking MBean/provider semantics.

Measuring `t5 - t1` helps **observe the message's experience at the consumer**, even though it cannot split exactly how many seconds were spent in the broker versus prefetch. To separate them, instrument the broker dispatch timestamp or consumer pipeline with tracing.

### 4.2. Intentional delay does not equal bad backlog

A message sent by a producer with a 10-minute delivery delay:

```text
10:00 sent to broker
10:10 eligible for dispatch (notBefore)
10:11 app receive
10:12 handler completed/committed
```

We can compute:

- `send_to_receive_age ≈ 11 minutes`.
- **Delay after becoming eligible** `eligible_to_receive ≈ 1 minute`.
- `E2E_to_ack ≈ 12 minutes`.

If a dashboard treats `11 minutes` as “broker overloaded”, it creates a **false alarm**: 10 minutes were intentional wait. Include **`notBeforeAt`** and, where appropriate, **`deadlineAt`** in the business envelope to separate intentional waiting from unwanted delay.

**Do not confuse `TTL/JMSExpiration` with `deliveryDelay`:** TTL is message lifespan; if TTL is shorter than the delay, the message can expire before becoming eligible, leaving no receive sample for latency histograms.

### 4.3. How long `receive(timeout)` blocks is not queue age

Example:

```java
long start = System.nanoTime();
Message m = consumer.receive(5000L);
long receiveCallWaitMs =
        (System.nanoTime() - start) / 1_000_000L;
```

`receiveCallWaitMs = 5000` simply means the call waited up to ~5 seconds for a message (or timed out), **not** that “the broker held the message for 5 seconds.” When a queue is empty, every consumer can wait the full 5 seconds with zero backlog.

Conversely, `receiveCallWaitMs=0` can accompany a message that waited **20 minutes** in the broker/client buffer before the handler read it.

## 5. End-to-end latency: pick the end point that matches your goal

In many systems, the journey ends when the **business side effect is committed**, not when the JMS socket is ACKed.

### 5.1. Why is `Session.commit()` insufficient for business SLOs?

Example order processing flow:

```text
Business created event → outbox → JMS broker
    → invoice worker → database transaction commit
    → JMS Session.commit() acknowledges message
```

If DB commit succeeds at t7 while JMS ack/commit completes at t8, the **“invoice recorded” SLO** typically measures `t7 - t0`. `t8 - t0` is the time to **close the JMS obligation**; it is useful for broker performance and redelivery risk.

When the side effect calls an external API that returns asynchronous “accepted”, define the **final target**: accepted by the API, downstream job finished, email sent, or email received by the customer? Never treat `JmsTemplate.send()` returning as proof that “the customer received it.”

### 5.2. Two complementary layers of metrics

**Distribution over completed messages**:

- `message_e2e_seconds` histogram (p50/p95/p99).
- `message_handler_seconds` histogram.
- `message_send_to_receive_seconds` histogram.
- `message_completed_total{outcome}` counter.
- `message_failed_total{error_class}` counter.

**State of uncompleted messages**:

- `oldest_pending_age_seconds`.
- `oldest_unacked_age_seconds` or equivalent from application state.
- `business_outstanding_age_seconds`, `outstanding_jobs`.
- `queue_size`, `inflight/delivering`, `scheduled_count`, and `DLQ depth`.
- `oldest_unpublished_outbox_age_seconds` if the producer uses an outbox.

**Completed latency metrics suffer from survivorship bias.** If 99 fast messages complete in 1 second while the 100th message has been stuck for 3 hours, the p99 latency of the **99 completed messages** can still be 1 second. Only an **oldest outstanding** gauge catches the 100th message.

### 5.3. Illustrative SLOs

For `CreateInvoice` without intentional delay:

| SLO/SLI | Example | Purpose |
|---|---|---|
| `p95 business E2E` | Under 30 seconds over 30 minutes | General user experience |
| `p99 business E2E` | Under 120 seconds over 30 minutes | Tail latency |
| `oldest outstanding age` | Under 180 seconds on all live queues | Do not miss outliers |
| `consumer progress` | Completions present when backlog > 0 | Detect stuck workers |
| `DLQ ingress rate` | Below agreed threshold | Avoid hiding failures via dead-lettering |
| `expired business commands` | Equal to 0 for commands without a discard policy | Prevent dropped obligations |

These thresholds are **design examples only**: base yours on business deadlines, low-traffic behavior, redelivery policies, intentional delays, and real consequences of delay. Do not blindly copy 30/120/180 seconds for every workload.

## 6. ActiveMQ Classic: measure broker-side via JMX, do not invent message age attributes

Classic provides destination MBeans (via JMX or Jolokia if management is deployed). Queue MBeans typically have names like:

```text
org.apache.activemq:type=Broker,brokerName=<brokerName>,
destinationType=Queue,destinationName=<physicalQueueName>
```

To avoid confusing physical names with JMX ObjectName escaping, open **JConsole/VisualVM/JMX client** to inspect the exact ObjectName published by the broker rather than assembling unverified names when queues contain spaces or commas.

### 6.1. Available attributes and their limits

| Classic Queue destination MBean | Meaning | Can it derive oldest message age? |
|---|---|---|
| `QueueSize` | Messages not yet processed/ACKed per destination/store definition | **No**: count is not duration; read with `InFlightCount` |
| `InFlightCount` | Messages dispatched to consumers but not yet ACKed | **No**: no per-message timestamps |
| `DispatchCount` | Total dispatches, may include redeliveries | **No**: cumulative counter |
| `EnqueueCount` | Total enqueues since respective reset/restart | **No**: cumulative counter |
| `DequeueCount` | Total messages ACKed/removed from destination per broker | **No**: cumulative counter |
| `ExpiredCount` | Expired messages | Helps spot sample loss before completion |
| `ConsumerCount` | Connected consumers | Does not show whether they are still processing |
| `AverageEnqueueTime` | Queue time statistic per broker/provider logic | **Not max/oldest**; check meaning and window per version |
| `MemoryPercentUsage`, `StorePercentUsage` | Resource pressure | Helps explain why backlog is growing |

Classic's JMX documentation **does not promise a standard `OldestMessageAge` attribute on queue MBeans**. If your dashboard displays one, find out which **exporter/custom plugin/script** computes it, which message set it inspects, whether it skips in-flight messages, and its refresh cadence.

### 6.2. Java JMX read snippet — read-only

This uses **Java's platform JMX API**, requiring no extra dependencies for JMX. Assume an `MBeanServerConnection mbeanServer` is already connected through a secured JMX environment or local process:

```java
import javax.management.MBeanServerConnection;
import javax.management.ObjectName;

static void printClassicQueue(
        MBeanServerConnection mbeanServer,
        String actualObjectName) throws Exception {

    ObjectName queue = new ObjectName(actualObjectName);
    String[] attrs = {
        "QueueSize", "InFlightCount", "DispatchCount",
        "EnqueueCount", "DequeueCount", "ExpiredCount",
        "ConsumerCount"
    };

    for (String attr : attrs) {
        Object value = mbeanServer.getAttribute(queue, attr);
        System.out.printf("%s=%s%n", attr, value);
    }
}
```

**This is a snippet, not a program connecting to JMX over the Internet.** In production, use an exporter/management gateway with TLS, credentials, and least privilege; never expose unauthenticated remote JMX. Operations such as `purge`, `removeMessage`, and `resetStatistics` are **mutations**: never use them to “test queue age” on a real broker.

### 6.3. QueueBrowser: sampling to estimate oldest age

JMS `QueueBrowser` can read a few messages without consuming/ACKing them, then compute the age of **the visible set** from `JMSTimestamp` or a `createdAtMs` property:

```java
QueueBrowser browser = session.createBrowser(queue);
Enumeration<?> cursor = browser.getEnumeration();

long oldest = Long.MAX_VALUE;
int scanned = 0;
while (cursor.hasMoreElements() && scanned < 100) {
    Message message = (Message) cursor.nextElement();
    long created = message.propertyExists("createdAtMs")
            ? message.getLongProperty("createdAtMs")
            : message.getJMSTimestamp();
    if (created > 0L) {
        oldest = Math.min(oldest, created);
    }
    scanned++;
}

if (oldest != Long.MAX_VALUE) {
    System.out.printf("sampleOldestAgeMs=%d%n",
            Math.max(0L, System.currentTimeMillis() - oldest));
}
browser.close();
```

**Do not promote `sampleOldestAgeMs` as an exact whole-queue metric in production:**

- The browser may miss messages already **prefetched/in-flight**.
- Enumeration is not guaranteed to be a complete snapshot under concurrent consumers/producers.
- With broker paging/cursors, returning all messages within `scanned<100` is not guaranteed.
- Priorities/schedules/selectors and broker message management affect the visible set.
- Continuously scanning a huge queue consumes broker I/O/memory and can make a lagging system **even slower**.
- `JMSTimestamp=0` can happen; treating it as the 1970 epoch would generate false alerts spanning decades.

Use `QueueBrowser` only **in labs or bounded diagnostics**. For long-term oldest outstanding SLOs, design proper metrics/app state rather than polling full payloads.

## 7. Artemis: `getFirstMessageAge()` and default metrics

Artemis QueueControl API exposes specific methods:

```text
QueueControl.getMessageCount()
QueueControl.getDeliveringCount()
QueueControl.getScheduledCount()
QueueControl.getConsumerCount()
QueueControl.getMessagesAdded()
QueueControl.getMessagesAcknowledged()
QueueControl.getMessagesExpired()
QueueControl.getMessagesKilled()
QueueControl.getFirstMessageTimestamp()
QueueControl.getFirstMessageAge()
```

`getFirstMessageAge()` returns `Long` milliseconds or no value when the queue is empty. It is **not named `getOldestUnackedAge()`** and does not automatically cover all delivering/in-flight messages. When used, name the metric **`first_message_age_seconds`**, with a note “first message in queue per QueueControl”.

### 7.1. Diagram of the three message groups in Artemis

```text
                    Artemis queue/address
                          |
        +-----------------+-----------------+
        |                 |                 |
    Scheduled         Pending/ready      Delivering
  (not yet due)      (not dispatched)   (dispatched, unACKed)
        |                 |                 |
        +-----------------+-----------------+
                          |
                MessageCount/QueueControl
                  per Artemis definition
                          |
          Separate counters: ScheduledCount, DeliveringCount
```

**Key difference from Classic to remember:** In Artemis's `QueueControl` docs, `getMessageCount()` includes **scheduled, paged, and in-delivery** messages per the API description. It does not share the exact semantics of every Classic JMX `QueueSize`. **Do not subtract `DeliveringCount` from `MessageCount` without stating which specific “pending” definition you mean and checking your broker version.**

If an application uses scheduled messages or redelivery delays, the `first message` age can be large even though the message is **not yet eligible for delivery**. Check `ScheduledCount`/not-before so you do not treat every large age as overload.

### 7.2. What Micrometer metrics does Artemis provide?

Artemis `metrics` documentation lists queue meters such as:

```text
message.count
durable.message.count
delivering.message.count
scheduled.message.count
messages.acknowledged
messages.added
messages.expired
messages.killed
consumer.count
persistent.size
```

These are **logical meter names** in Artemis/Micrometer. **Prometheus exporters may convert `.` to `_` and add prefixes/units/labels depending on the plugin and version**; do not invent a metric like `artemis_oldest_message_age_seconds` and claim the broker exports it by default.

Specifically: **the default queue meter list does not include a full oldest-outstanding-age metric.** If a dashboard has one, document whether it comes from `QueueControl.getFirstMessageAge`, a custom poller, an event ledger, or a separate plugin.

### 7.3. `broker.xml` fragment to enable JVM/queue metric collection via plugin

Artemis documentation provides a metrics plugin configuration example:

```xml
<!-- Place inside <core> in broker.xml and merge
     with any existing <metrics>; do not declare twice. -->
<metrics>
  <jvm-memory>true</jvm-memory>
  <jvm-gc>true</jvm-gc>
  <jvm-threads>false</jvm-threads>
  <plugin class-name="org.apache.activemq.artemis.core.server.metrics.plugins.LoggingMetricsPlugin"/>
</metrics>
```

**LoggingMetricsPlugin** is an example plugin from the Artemis docs, **not a Prometheus HTTP endpoint**. For Prometheus scraping, deploy a supported metrics plugin/exporter for your distribution and verify the actual endpoint/metric names; the plugin class and JAR must be on the broker classpath. Never expose Jolokia/JMX to the public Internet just for dashboard convenience.

You can also configure `<address-settings>`:

```xml
<address-setting match="lab.age.#">
  <enable-metrics>true</enable-metrics>
</address-setting>
```

This is a **fragment inside existing `<address-settings>`**. `enable-metrics` applies to matching queues/addresses and is typically true by default; setting it explicitly is mainly useful when overriding a metrics-disabled policy elsewhere. It **does not automatically create a message age meter**.

### 7.4. When to use `getFirstMessageAge()`?

It is useful when you quickly want to ask “how long has the visible head-of-queue message been sitting here?”, such as a backed-up queue with no consumers. For production monitoring:

- Read this value **alongside** `MessageCount`, `DeliveringCount`, `ScheduledCount`, `ConsumerCount`, and outcomes.
- Check that the method returns `null`/no value on an empty queue; **do not coerce it to 0 and lose visibility into a broken exporter**.
- Verify it uses the **broker API message timestamp**, not the upstream outbox's `businessCreatedAt`.
- Do not treat a large value as the root cause; it could be a poison message, scheduled delivery, downtime, missing consumer, or idle subscription.
- When you need exact oldest age per business SLA, instrument **outstanding job state** or bounded server-side tracking.

## 8. Java 17 Lab: measuring age and E2E on the same messages

Lab goal: **send a batch of messages, intentionally let the backlog wait, watch pending age grow by the clock, then consume and measure end-to-end milestones.**

The lab chooses the **ActiveMQ Classic 5.19.12 client (`javax.jms`/OpenWire)** because it fits the Classic module. You can run a Classic broker at `tcp://127.0.0.1:61616`; Artemis can also accept Classic OpenWire if the corresponding acceptor is open and an anycast queue exists. Doing so **does not turn Artemis metrics into Classic metrics**.

### 8.1. Create a standalone Maven project

`pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo.monitoring</groupId>
  <artifactId>message-age-probe</artifactId>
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

### 8.2. `MessageAgeProbe.java`

Place `src/main/java/demo/MessageAgeProbe.java` in the lab project. There are three commands:

- `publish <runId> <count>`: sends PERSISTENT messages to a dedicated lab queue.
- `browse <runId> <maxScan>`: only **samples** browsable messages without ACKing.
- `consume <runId> <count> <processMs>`: receives in a transacted Session, simulates processing, and commits each message.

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

import java.util.Enumeration;

public final class MessageAgeProbe {
    private static final String PREFIX = "lab.age.";

    public static void main(String[] args) throws Exception {
        if (args.length < 3) {
            usage();
            return;
        }
        String mode = args[0];
        String runId = args[1];
        if (!runId.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new IllegalArgumentException("Invalid runId");
        }
        int count = Integer.parseInt(args[2]);
        if (count < 1 || count > 100) {
            throw new IllegalArgumentException("count must be 1..100");
        }
        if (mode.equals("consume") && args.length != 4) {
            usage();
            return;
        }
        if (!mode.equals("consume") && args.length != 3) {
            usage();
            return;
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        Connection connection = user == null || user.isBlank()
                ? factory.createConnection()
                : factory.createConnection(user, password);
        try {
            connection.start();
            String queueName = PREFIX + runId;
            switch (mode) {
                case "publish" -> publish(connection, queueName, runId, count);
                case "browse" -> browse(connection, queueName, count);
                case "consume" -> consume(connection, queueName, count,
                        boundedInt(args[3], "processMs", 0, 10000));
                default -> usage();
            }
        } finally {
            connection.close();
        }
    }

    private static int boundedInt(String text, String name,
                                  int min, int max) {
        int n = Integer.parseInt(text);
        if (n < min || n > max) {
            throw new IllegalArgumentException(
                    name + " must be " + min + ".." + max);
        }
        return n;
    }

    private static void publish(Connection connection, String queueName,
                                String runId, int count) throws Exception {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        try {
            Queue queue = session.createQueue(queueName);
            MessageProducer producer = session.createProducer(queue);
            try {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                for (int i = 1; i <= count; i++) {
                    String eventId = runId + "-" + i;
                    long createdAtMs = System.currentTimeMillis();

                    TextMessage message = session.createTextMessage(
                            "work:" + eventId);
                    message.setStringProperty("eventId", eventId);
                    message.setLongProperty("createdAtMs", createdAtMs);

                    producer.send(message);
                    session.commit();

                    System.out.printf(
                            "PUBLISHED eventId=%s createdAtMs=%d "
                            + "JMSTimestamp=%d JMSMessageID=%s%n",
                            eventId, createdAtMs,
                            message.getJMSTimestamp(),
                            message.getJMSMessageID());
                }
            } finally {
                producer.close();
            }
        } catch (Exception failure) {
            rollbackQuietly(session, failure);
            throw failure;
        } finally {
            session.close();
        }
    }

    // Only a SAMPLE across browsable messages.
    // Do NOT treat this as the entire queue, especially with prefetch.
    private static void browse(Connection connection, String queueName,
                               int maxScan) throws Exception {
        Session session = connection.createSession(
                false, Session.AUTO_ACKNOWLEDGE);
        try {
            QueueBrowser browser = session.createBrowser(
                    session.createQueue(queueName));
            try {
                Enumeration<?> entries = browser.getEnumeration();
                long minCreatedAt = Long.MAX_VALUE;
                int examined = 0;
                int invalidTimestamps = 0;

                while (entries.hasMoreElements() && examined < maxScan) {
                    Message message = (Message) entries.nextElement();
                    examined++;

                    if (!message.propertyExists("createdAtMs")) {
                        invalidTimestamps++;
                        continue;
                    }
                    long createdAt = message.getLongProperty(
                            "createdAtMs");
                    if (createdAt <= 0L) {
                        invalidTimestamps++;
                        continue;
                    }
                    minCreatedAt = Math.min(minCreatedAt, createdAt);
                }

                long observedAt = System.currentTimeMillis();
                System.out.println("BROWSE_SAMPLE examined=" + examined
                        + " invalidTimestamps=" + invalidTimestamps);
                if (minCreatedAt == Long.MAX_VALUE) {
                    System.out.println("NO_SAMPLE_AGE");
                } else {
                    long ageMs = observedAt - minCreatedAt;
                    System.out.println("sampleOldestAgeMs=" + ageMs
                            + " (NOT authoritative queue oldest)");
                }
            } finally {
                browser.close();
            }
        } finally {
            session.close();
        }
    }

    private static void consume(Connection connection, String queueName,
                                int count, int processMs) throws Exception {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        try {
            MessageConsumer consumer = session.createConsumer(
                    session.createQueue(queueName));
            try {
                for (int i = 1; i <= count; i++) {
                    long receiveStartedNs = System.nanoTime();
                    Message message = consumer.receive(10000L);
                    long receiveReturnedNs = System.nanoTime();
                    long receivedAtMs = System.currentTimeMillis();

                    if (message == null) {
                        session.rollback();
                        System.out.println("RECEIVE_TIMEOUT");
                        return;
                    }

                    String eventId =
                            message.getStringProperty("eventId");
                    long createdAtMs = message.getLongProperty(
                            "createdAtMs");
                    long providerTimestamp =
                            message.getJMSTimestamp();

                    boolean redelivered = message.getJMSRedelivered();
                    String deliveryCount =
                            message.propertyExists("JMSXDeliveryCount")
                            ? Integer.toString(message.getIntProperty(
                                    "JMSXDeliveryCount"))
                            : "NOT_PROVIDED";

                    // processMs simulates a handler; no real DB here.
                    Thread.sleep(processMs);
                    session.commit();
                    long committedAtMs = System.currentTimeMillis();
                    long committedAtNs = System.nanoTime();

                    // Same-JVM durations: use monotonic clock.
                    long receiveCallWaitMs =
                            (receiveReturnedNs - receiveStartedNs)
                            / 1_000_000L;
                    long handlerToAckMs =
                            (committedAtNs - receiveReturnedNs)
                            / 1_000_000L;

                    // Cross-component: requires clock sync & event metadata.
                    boolean hasProviderTimestamp =
                            providerTimestamp > 0L;
                    long sendToReceiveMs = hasProviderTimestamp
                            ? receivedAtMs - providerTimestamp : -1L;
                    long createdToReceiveMs =
                            receivedAtMs - createdAtMs;
                    long createdToAckMs =
                            committedAtMs - createdAtMs;

                    System.out.printf(
                            "CONSUMED id=%s redelivered=%s count=%s "
                            + "receiveCallWaitMs=%d "
                            + "sendToReceiveMs=%d "
                            + "createdToReceiveMs=%d "
                            + "handlerToAckMs=%d "
                            + "createdToAckMs=%d%n",
                            eventId, redelivered, deliveryCount,
                            receiveCallWaitMs, sendToReceiveMs,
                            createdToReceiveMs, handlerToAckMs,
                            createdToAckMs);

                    if (!hasProviderTimestamp || createdAtMs <= 0L
                            || createdToReceiveMs < 0L
                            || createdToAckMs < 0L
                            || (hasProviderTimestamp
                                && sendToReceiveMs < 0L)) {
                        System.err.println(
                                "CLOCK_SKEW_OR_INVALID_TIMESTAMP "
                                + eventId);
                    }
                }
            } finally {
                consumer.close();
            }
        } catch (Exception failure) {
            rollbackQuietly(session, failure);
            throw failure;
        } finally {
            session.close();
        }
    }

    private static void rollbackQuietly(Session session, Exception failure) {
        try {
            session.rollback();
        } catch (JMSException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
    }

    private static void usage() {
        System.out.println("publish <runId> <count:1..100>");
        System.out.println("browse <runId> <maxScan:1..100>");
        System.out.println(
                "consume <runId> <count:1..100> <processMs:0..10000>");
    }
}
```

### 8.3. Why is this lab focused on the right concepts?

- `Queue` uses `lab.age.<runId>` so runs do not mix old backlogs. The broker must allow auto-creation or have the queue provisioned beforehand.
- `publish` attaches `createdAtMs` **before send** and commits a persistent message. This is an app-side epoch, not the broker persistence time. In production, take the timestamp from a more meaningful source such as outbox event creation/commit.
- `browse` finds `min(createdAtMs)` across **at most 100 visible messages**. It intentionally prints “NOT authoritative” so it is not mistaken for the true queue oldest age.
- `consume` measures **receive call wait** using `nanoTime`, **provider-to-receive** using `JMSTimestamp`, and **created-to-ack** using app metadata + epoch clock.
- `handlerToAckMs` includes `Thread.sleep(processMs)` and JMS commit overhead. In production it can include DB/API calls and app logic.
- On a message missing a valid app timestamp, the current method might print a nonsensical number; the lab producer always sets the property properly. Production code must validate presence/type before recording metrics.
- `createdToAckMs` is **latency to JMS commit in this lab**, **not** “invoice business completed” because the code performs no DB side effect.
- Transacted sessions ensure the `CONSUMED` log prints only after `commit()` succeeds. If a response is lost right at commit time, the outcome can be in-doubt, requiring idempotency.
- With other consumers, priorities, delayed deliveries, redeliveries, or failover, receive order can differ from send order; do not assume the *i*-th receive always matches the *i*-th produce.

### 8.4. Commands for Bash and PowerShell

Bash:

```bash
export BROKER_URL='tcp://127.0.0.1:61616'
export BROKER_USER='labuser'
export BROKER_PASSWORD='lab-only-password'

mvn -q compile exec:java '-Dexec.mainClass=demo.MessageAgeProbe' '-Dexec.args=publish caseA 10'
```

PowerShell:

```powershell
$env:BROKER_URL = 'tcp://127.0.0.1:61616'
$env:BROKER_USER = 'labuser'
$env:BROKER_PASSWORD = 'lab-only-password'

mvn -q compile exec:java '-Dexec.mainClass=demo.MessageAgeProbe' '-Dexec.args=publish caseA 10'
```

If the lab broker allows anonymous access, you may **omit `BROKER_USER`**. Never store production credentials in documentation or logs.

Wait about 10 seconds manually (no script needed), then:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.MessageAgeProbe' '-Dexec.args=browse caseA 100'
mvn -q compile exec:java '-Dexec.mainClass=demo.MessageAgeProbe' '-Dexec.args=consume caseA 10 500'
mvn -q compile exec:java '-Dexec.mainClass=demo.MessageAgeProbe' '-Dexec.args=browse caseA 100'
```

Typical output:

```text
BROWSE_SAMPLE examined=10 invalidTimestamps=0
sampleOldestAgeMs≈10000 (NOT authoritative queue oldest)

CONSUMED id=caseA-1 ... receiveCallWaitMs=...
  sendToReceiveMs≈10000 createdToReceiveMs≈10000
  handlerToAckMs≈500 createdToAckMs≈10500

CONSUMED id=caseA-10 ... createdToAckMs≈15000
  (9 earlier messages took ~500ms each ahead of it)

BROWSE_SAMPLE examined=0 invalidTimestamps=0
NO_SAMPLE_AGE
```

These are **approximate values for intuition checks**, not exact millisecond outputs. Different brokers and Maven startup/network/GC change timings.

### 8.5. Two experiments separating root causes

**Experiment A — Backlog waiting before consumer starts**

1. `publish backlogA 20`.
2. Keep consumers stopped for 15 seconds.
3. Run `browse backlogA 100` twice a few seconds apart: `sampleOldestAgeMs` increases while waiting message count stays roughly flat.
4. `consume backlogA 20 0`: large `createdToReceiveMs` comes primarily from **waiting before a consumer was present**.

**Experiment B — Slow handler inflating tail latency**

1. `publish slowB 20`.
2. Start `consume slowB 20 1000` immediately, one consumer taking one second per message.
3. Observe `createdToAckMs` generally rising toward the last message, even though `receiveCallWaitMs` may be very low due to prefetch.
4. If the producer published earlier and prefetch is high, the browser may **no longer see already-dispatched messages** even while the worker is still processing them; never conclude oldest age dropped solely from browse.

**Learning goal:** Both experiments can yield similar `createdToAckMs` numbers for different reasons—one from **pending backlog**, the other from **processing capacity**.

## 9. Designing semantically sound dashboards and Prometheus queries

This section assumes your organization instruments its own **custom application metrics**, and does not claim the names below are default broker metrics.

### 9.1. Proposed metric contract

| Application metric | Type | Unit | When updated |
|---|---|---|---|
| `app_mq_oldest_pending_age_seconds` | Gauge | Seconds | From a clearly defined pending monitor; when empty, record 0 or absent per published policy |
| `app_mq_oldest_outstanding_age_seconds` | Gauge | Seconds | From a state store/outstanding ledger covering in-flight/business state; not inferred from broker QueueSize alone |
| `app_mq_send_to_receive_seconds` | Histogram | Seconds | When consumer actually receives and timestamp is valid |
| `app_mq_created_to_ack_seconds` | Histogram | Seconds | Only after JMS commit succeeds, with valid createdAt |
| `app_mq_business_e2e_seconds` | Histogram | Seconds | After business state/DB commit succeeds |
| `app_mq_handler_seconds` | Histogram | Seconds | After handler finishes, tagged with outcome |
| `app_mq_completed_total` | Counter | Messages | After side effect/commit per contract |
| `app_mq_redelivered_total` | Counter | Deliveries | When a redelivered message is observed |
| `app_mq_invalid_timestamp_total` | Counter | Samples | Missing/zero/type error/skew |
| `app_mq_expired_or_dlq_total` | Counter | Messages | From broker and/or reconciliation |
| `app_mq_oldest_unpublished_outbox_age_seconds` | Gauge | Seconds | When upstream wrote outbox rows not yet published |

**Histograms of completed messages cannot replace gauges of stuck messages.** Use bounded labels like `service`, `queue`, `event_type`, `outcome`, and never attach `eventId`/`orderId`/`JMSMessageID` due to cardinality and sensitive data.

### 9.2. Micrometer Timer for completed latency

In a Spring Boot/Spring JMS service using Micrometer:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

static Timer e2eTimer(MeterRegistry registry, String queue) {
    return Timer.builder("app.mq.business.e2e")
        .description("Created-to-business-commit latency")
        .tag("queue", queue)
        .publishPercentileHistogram()
        .serviceLevelObjectives(
            Duration.ofSeconds(5),
            Duration.ofSeconds(30),
            Duration.ofSeconds(120))
        .register(registry);
}

// Record only when createdAt is valid and business commit is confirmed:
long elapsedMs = businessCommittedAtMs - createdAtMs;
if (elapsedMs >= 0) {
    e2eTimer(registry, "billing.invoice.jobs")
        .record(elapsedMs, TimeUnit.MILLISECONDS);
}
```

This is a **fragment** requiring Micrometer in the project; it is not part of the Maven Classic CLI lab. Use `publishPercentileHistogram()` if you want to compute **aggregated percentiles across multiple instances** with PromQL; individual client-side percentiles are generally **not aggregatable**.

**Clock skew warning:** `businessCommittedAtMs` and `createdAtMs` from two hosts require synchronized clocks or tracing/state stores with reliable timestamp sources. Never subtract `System.nanoTime()` directly across two services.

### 9.3. PromQL (assuming your exporter exposes the app metrics named below)

**P95 E2E of completed business jobs over 5 minutes:**

```promql
histogram_quantile(
  0.95,
  sum by (le, queue) (
    rate(app_mq_business_e2e_seconds_bucket[5m])
  )
)
```

**Completion rate per second:**

```promql
sum by (queue) (
  rate(app_mq_completed_total[5m])
)
```

**Age of the oldest unfinished obligation per queue:**

```promql
max by (queue) (
  app_mq_oldest_outstanding_age_seconds
)
```

**Sample alert condition, only for queues without intentional delay:**

```promql
max by (queue) (
  app_mq_oldest_outstanding_age_seconds{
    queue="billing.invoice.jobs"
  }
) > 180
```

Set `for: 5m` on alert rules to filter brief spikes, and pair with an exporter-missing/`up==0` alert. If the metric disappears because the exporter broke, the query above may **stop firing**: monitoring **telemetry health** is mandatory.

**Do not write PromQL as if Classic/Artemis natively provide `app_mq_*`.** This is an **illustrative naming contract for custom instrumentation**. If using Artemis's Prometheus plugin, check the actual series names and label mappings produced by the exporter.

### 9.4. Charts to place side by side

A dashboard for a critical queue should include at least:

1. **Liveness:** connected consumer count, receive/commit progress, exporter health.
2. **Backlog:** queue size/message count, delivering/in-flight, scheduled, DLQ/expiry.
3. **Age:** oldest pending **and** oldest business outstanding (two separate lines).
4. **Latency:** p50/p95/p99 `created→receive`, `handler`, `business E2E`.
5. **Throughput:** enqueue/dispatch/commit rates, redelivery rate, error codes.
6. **Resources:** broker memory/store/paging, producer flow control, worker CPU/GC, DB/API latency.

If oldest age grows while `completed/sec` remains high, **one very old message** may be stuck while newer messages flow normally. If `completed/sec` drops to 0 and QueueSize rises rapidly, **all workers may have stalled**. Each case requires a different runbook.

## 10. Factors that distort or invalidate measurements

### 10.1. Prefetch and competing consumers

A consumer with prefetch 1000 on Classic can hold hundreds of messages in its client buffer while the handler processes one at a time. `QueueBrowser` and pending counters do not necessarily see that buffer. To uncover the issue:

- Inspect per-consumer dispatch/in-flight.
- Record `handlerStartedAt` and `JMSMessageID` in traces (never use message IDs as metric labels).
- Compare oldest pending with oldest business outstanding.
- Re-measure after tuning prefetch on a canary rather than abruptly cutting production prefetch, since throughput trade-offs exist.

### 10.2. Redelivery changes receive time without resetting the obligation

Message M is created at 10:00, first attempt fails at 10:02, retried at 10:07, and succeeds at 10:10:

- `created→ack = 10 minutes`: reflects the real total experience.
- `first receive→ack` or `last receive→ack` captures only part of it.
- `JMSXDeliveryCount=2` helps classify retries; it does not measure duration.
- If the consumer records a histogram on each **delivery attempt**, the same event creates **two samples**. If your SLO counts **one logical event**, measure from stable `eventId` to **final completion** rather than double-counting business operations.
- A 5-minute redelivery delay is intentional waiting from the **retry policy**; do not mistake it for broker overload.

### 10.3. DLQ/expiry makes oldest age drop even though work did not succeed

If a 2-hour-old poison message moves to the DLQ, the source queue's oldest age can plunge from 2 hours to 10 seconds. The dashboard looks greener, yet the business obligation **remains unresolved**.

You need to:

- Track DLQ/expiry entry counts, ages, and triage SLOs.
- Preserve `eventId`/`originalCreatedAtMs` on replay; a new JMS message gets a fresh `JMSTimestamp`.
- Distinguish **completed**, **accepted terminal failure**, **unresolved DLQ**, and **expired**.
- Never equate “message left the source queue” with “business completed.”

### 10.4. Scheduled delivery and deadlines

A message scheduled with `deliver after 24h` will have a send-to-receive age of at least 24h. That is not necessarily a breach. Compute:

```text
eligible_to_receive_ms =
    receiveAtMs - notBeforeAtMs

deadline_lateness_ms =
    max(0, businessCompletedAtMs - deadlineAtMs)
```

Document `notBeforeAtMs`/`deadlineAtMs` in your business contract. `JMSExpiration` can also remove a message from the normal delivery path before a consumer ever measures its latency.

### 10.5. Priorities, selectors, groups, and topic subscriptions

- **Priority:** newer high-priority messages can overtake older ones.
- **Selector:** an old message matching no active consumer can sit indefinitely even when total backlog is small.
- **Message group:** a slow consumer holding a large group inflates age specifically for that group.
- **Topic durable subscription:** each subscription has independent backlog/age; never sum “oldest” across two subscriptions and call it an overall age.
- **Non-durable topic:** offline subscribers accumulate no backlog of missed events; missing samples do not mean “zero latency.”
- **Classic Virtual Topic:** each consumer-group physical queue needs its own age metric.
- **Artemis anycast/multicast:** messages routed to multiple subscription queues can have different completion times per service.

### 10.6. Broker restarts and counter resets

Classic `EnqueueCount`/`DequeueCount` can reset on restart or `resetStatistics`; Artemis counters also follow their own lifecycle. Never infer throughput from **the delta of two counter snapshots** across a reset without handling it. In Prometheus, use `rate`/`increase` appropriately on monotonically increasing counters and track broker instance/restarts.

Gauge-based oldest age is **not a counter**: when the oldest message finishes or expires, the gauge can **drop sharply**, which is semantically right rather than a broken reset.

### 10.7. Timezones and timestamp precision

Store UTC epoch milliseconds in properties like `createdAtMs`. Local time rendering in Grafana is a **presentation concern**. Never compare timezone-less local time strings like `"17/11/2026 15:30"` across services.

`JMSExpiration` is provider epoch milliseconds computed from TTL; when downstream republishes a new message, TTL and `JMSTimestamp` can be recalculated. To preserve **business age**, carry immutable `originalCreatedAtMs` and a stable event ID across translators/replays.

## 11. Runbook: what to do when the dashboard shows abnormal age?

### 11.1. 7-step procedure

1. **Confirm the exact scope:** physical queue, durable subscription, consumer group, broker cluster, region, and routing type.
2. **Confirm the age definition:** pending sample, first message in Artemis, or outstanding DB state? Using `JMSTimestamp` or business event time?
3. **Cross-check state:** queue depth, in-flight/delivering, scheduled count, consumer count, DLQ, expiry, retry rate.
4. **Locate a specific message:** via eventId/trace logs or bounded read-only management inspection; avoid bulk reading sensitive payloads.
5. **Classify where it is waiting:** upstream outbox, broker pending, prefetch buffer, handler, DB/API, redelivery delay, DLQ.
6. **Verify business effects:** DB state or downstream idempotency ledger; never ack/purge/replay based solely on an age number.
7. **Remediate safely:** scale workers for real backlog, fix selectors/groups/prefetch for dispatch skew, restore DB/API when handlers stall, quarantine poison messages per policy, and watch age and completion recover afterward.

### 11.2. Symptom → reasonable conclusion matrix

| Symptom | Likely cause | What to inspect |
|---|---|---|
| Low queue depth, high E2E | Prefetch/in-flight, slow handler, pre-broker outbox | Per-consumer in-flight, handler spans, outbox oldest age |
| High queue depth, rising oldest pending | Missing consumers or throughput < ingress | Consumer count, enqueue/dequeue rates, CPU/DB |
| High oldest pending while throughput remains high | Single outlier/poison message or blocked group | Head `eventId`, selectors, group owner, redelivery |
| Oldest age drops suddenly while success stays flat | Expiry/DLQ/purge/move | ExpiredCount, killed/DLQ, operations audit |
| Good p95 E2E yet business complaints rise | Survivorship bias or specific cohort/tenant stuck | Oldest outstanding, cohort SLO, missing completions |
| Negative `send_to_receive` | Clock skew or invalid timestamp | NTP, JMSTimestamp=0, app property type |
| JMS `receive()` waits 5s on empty queue | Receive timeout when no message exists | Do not report this as 5s queue latency |
| High Artemis `FirstMessageAge` with high scheduled | Intentional delay or retry backoff | notBefore, scheduledCount, eligible age |
| High Classic `InFlightCount`, low handler starts | Prefetch or uncommitted transactions | Prefetch, unACKed messages, listener lifecycle |
| Low age yet backlog stays high | Rapid ingress, eviction/expiry, reset JMS timestamps | Rates, expiry, throughput, originalCreatedAt |
| DLQ rising while source queue looks fast | Obligations shifted to another queue | DLQ resolution age and replay outcomes |

**Avoid destructive actions during initial investigation:** do not `purge`, reset MBean counters, delete queues, or bulk replay before capturing snapshots/evidence and preparing a rollback plan.

## 12. Practice exercises with answers

### Exercise 1 — Distinguishing three ages

At 10:10, a queue holds M1 (created 10:00, dispatched but unACKed), M2 (created 10:07, pending), and M3 (created 10:09, pending). Find oldest pending and oldest outstanding.

**Answer:** oldest pending = 3 minutes (M2); oldest unACKed/outstanding = 10 minutes (M1), assuming M1 has not completed its business side effect. Never deduce this from a single `QueueSize` counter.

### Exercise 2 — “Healthy” P99 while customers wait

999 messages finished in 1 second; one message has sat unprocessed for 2 hours. Is it reasonable to report only a green p99 completed latency?

**Answer:** Yes—and that is the trap. Unfinished messages **contribute no sample** to completed latency histograms. Add an oldest outstanding gauge and alerts for in-flight/poison messages.

### Exercise 3 — QueueBrowser returns 0

Classic has one consumer with very large prefetch; the app processes only 1 message/minute, and `QueueBrowser` sees 0 messages. Can we conclude no work remains?

**Answer:** No. The broker may have dispatched many messages into the consumer's buffer, unACKed. Check `InFlightCount`, subscription state, and the business completion ledger.

### Exercise 4 — Artemis `getFirstMessageAge`

A developer calls `QueueControl.getFirstMessageAge()` and names the metric `oldest_unacked_age_seconds`. Is that accurate?

**Answer:** No. That method returns the age of the **first message in the queue**, without guaranteeing max age over all pending+delivering messages. Name it `first_message_age_seconds` and document its limitation, or use a ledger for true oldest age.

### Exercise 5 — Receive call duration

`receive(5000)` returns null after 5 seconds on an empty queue. Is queue wait time 5 seconds?

**Answer:** No. That is how long the **consumer thread waited on `receive`**; no message existed, so there is no queue latency sample.

### Exercise 6 — Delayed delivery

A message is sent at 08:00, scheduled for 08:30, received at 08:31, and finishes processing at 08:32. Should we report 31 minutes of broker latency?

**Answer:** `send_to_receive=31 minutes` is true for total duration, but **`eligible_to_receive=1 minute`** reflects delay after becoming eligible. Business E2E to completion is 32 minutes if the start point is 08:00.

### Exercise 7 — Clock skew

Producer clock is 300ms fast; consumer receives 100ms later in real time. `consumerNow - createdAt = -200ms`. What should you do?

**Answer:** Record an invalid timestamp/clock skew metric, synchronize clocks, and check the timestamp source. Never feed negative values into p95, and never silently clamp to 0 and hide the bug.

### Exercise 8 — DLQ lowers age

A 45-minute-old poison message moves to the DLQ, and source queue oldest age drops to 5s. Has the SLO been met?

**Answer:** It only proves the source queue no longer holds that message. Business work is still unfinished; track DLQ unresolved age and triage/replay workflows.

### Exercise 9 — E2E calculation

An event is created at t0=10:00:00; JMS send t1=10:00:01; receive t5=10:00:11; DB commit t7=10:00:15; JMS ack t8=10:00:16. Find provider-to-receive, business E2E, and created-to-ack.

**Answer:** `t5-t1=10s`, `t7-t0=15s`, `t8-t0=16s`. You cannot deduce pure broker queue wait from these four timestamps alone, because t2 and t4 are unknown.

### Exercise 10 — Designing an SLO

A workflow defines “99% of invoices recorded within 30 seconds of payment,” but only broker `DequeueCount` and `QueueSize` exist. Is that sufficient?

**Answer:** No. You need payment completion timestamps, invoice DB commit timestamps, eventId correlation, a completed latency histogram, and oldest business outstanding. Broker counters aid diagnostics but do not measure the business SLO by themselves.

## 13. Technical acceptance checklist

- [ ] I distinguish **pending**, **dispatched/in-flight**, **handler processing**, and **business completed**.
- [ ] I know oldest pending differs from oldest unACKed/outstanding, especially with prefetch.
- [ ] I do not treat `QueueSize` or `ConsumerCount` as timestamps or latency.
- [ ] I interpret `JMSTimestamp` accurately and know it can be 0 when disabled.
- [ ] I use `System.nanoTime()` for same-JVM durations and UTC epochs across components, checking for clock skew.
- [ ] I do not call `t_receive - JMSTimestamp` pure broker queue wait.
- [ ] I know Artemis `QueueControl.getFirstMessageAge()` differs from oldest outstanding.
- [ ] I know Classic JMX offers counters/queue metrics and does not guarantee a built-in oldest age metric.
- [ ] I have a `publish → browse → consume` lab showing oldest sample age increasing before receive.
- [ ] I pair completed E2E histograms with gauges of unfinished work age to avoid survivorship bias.
- [ ] I separate intentional delays, retry delays, DLQ/expiry, and prefetch when finding root causes.
- [ ] I use bounded-cardinality metric labels; event IDs belong only in controlled traces/logs.
- [ ] I alert on exporter health alongside oldest age and completion SLOs.
- [ ] I verify business state before replaying, purging, or ACKing any message.
- [ ] I document **seconds/milliseconds units** and timestamp sources for every metric.

## 14. Conclusion

**Oldest age** answers “how long has the oldest unfinished obligation been waiting”; **wait time** answers “how long did a message take from becoming eligible to being received/started”; **end-to-end latency** answers “how long did the business flow take from origination until the side effect was committed.”

- **Classic:** JMX `QueueSize`/`InFlightCount`/`DispatchCount` are valuable, yet **do not automatically compute max message age**. Browsing only gives a bounded sample.
- **Artemis:** `QueueControl.getFirstMessageAge()` gives the age of the **first message in the queue**; combine delivering/scheduled/message counters and a business ledger to understand true age. Default Micrometer queue meters are primarily counts/sizes, not full-pipeline E2E histograms.
- **Application:** requires `businessCreatedAt`, `eventId`, `handlerStartedAt`, `businessCommittedAt`, and histogram/gauge telemetry. Ensure consistent clock semantics, idempotency, and retry-aware measurement.
- **Good monitoring:** read oldest outstanding, p95/p99 completed latency, throughput, queue state, DLQ/expiry, and app outcomes side by side. No single metric proves customers are being served on time.

## 15. Official references

1. [ActiveMQ Classic — JMX](https://activemq.apache.org/components/classic/documentation/jmx) — Destination MBeans, QueueSize, InFlightCount, Enqueue/Dequeue/Expired.
2. [ActiveMQ Classic — How Do I Find the Size of a Queue](https://activemq.apache.org/components/classic/documentation/how-do-i-find-the-size-of-a-queue) — queue depth and counter meanings.
3. [ActiveMQ Classic — DestinationViewMBean API](https://activemq.apache.org/components/classic/documentation/maven/apidocs/org/apache/activemq/broker/jmx/DestinationViewMBean.html) — JMX attributes and read-only/browse management.
4. [Apache ActiveMQ Artemis — QueueControl 2.57.0 API](https://artemis.apache.org/components/artemis/documentation/javadocs/javadoc-latest/org/apache/activemq/artemis/api/core/management/QueueControl.html) — `getFirstMessageAge`, `getFirstMessageTimestamp`, `getDeliveringCount`, `getScheduledCount`, and `getMessageCount`.
5. [Apache ActiveMQ Artemis — Metrics](https://artemis.apache.org/components/artemis/documentation/latest/metrics.html) — queue meters, JVM metrics, and plugin configuration.
6. [Apache ActiveMQ Artemis — Management](https://artemis.apache.org/components/artemis/documentation/latest/management.html) — management API/message counters/JMX.
7. [Jakarta Messaging 3.1 — Message API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/message) — `JMSTimestamp`, `JMSExpiration`, and JMS properties.
8. [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — `Timer.record`/duration units.
9. [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html) — aggregated percentiles via `publishPercentileHistogram`.
10. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/) — `histogram_quantile`, `rate`, and histogram observation semantics.
