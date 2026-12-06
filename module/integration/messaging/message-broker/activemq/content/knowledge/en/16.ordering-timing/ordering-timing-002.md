# Impact of Multiple Consumers, Prefetch, Priority, Rollback, and Failover on Ordering

> **Chapter:** Ordering and Timing  
> **Scope:** Analyzing **message ordering on a queue** in Apache ActiveMQ Classic and Artemis when multiple consumers, prefetch/consumer window buffers, JMS message priority, rollback/redelivery, and failover occur simultaneously. The hands-on code uses **ActiveMQ Classic 5.x, Java 17, and `javax.jms`**; Artemis specifics are explicitly noted rather than assuming both brokers share the same dispatch algorithm.

## 1. When Is “In Order” Actually In Order?

A producer sends three update commands for the same order:

```text
E1: OrderCreated(order-17, version=1)
E2: OrderAddressChanged(order-17, version=2)
E3: OrderCancelled(order-17, version=3)
```

The application must prevent the cancellation (E3) from being applied to the database **before** the order creation data (E1) is saved. Yet merely seeing “the producer sent E1 → E2 → E3 into one queue” is not enough: when two consumers are active, messages can start processing and **commit to business state in a different order**.

At least five concepts must be separated:

| Level | Exact Meaning | Observable Data |
|---|---|---|
| **Business creation order** | Events are generated according to an aggregate's version/sequence. | Domain-assigned `orderId`, `version`, `eventId`. |
| **Send/broker acceptance order** | Producer calls `send()` and the broker records the message per session/transaction conditions. | Producer timestamp, JMS transaction commit, broker enqueue. |
| **Dispatch order** | Broker delivers messages to consumers/sessions. | Queue delivering/in-flight count, consumer ID, dispatch metrics. |
| **Processing start order** | Application actually runs the handler after receiving the message. | `START` log by worker and time. |
| **Business completion and commit order** | The database or target system has accepted the change. | `DB COMMIT` log, version in DB, JMS ACK log. |

**You cannot use the order at one level to reliably infer the order at another level.** Even a `JMS ACK` log does not prove that the database transaction committed in the correct version order if the application placed the ACK at the wrong point.

```mermaid
flowchart LR
    P["Producer: E1 → E2 → E3"] --> Q[("Queue")]
    Q -->|"E1"| A["Consumer A<br/>takes 8 seconds"]
    Q -->|"E2"| B["Consumer B<br/>takes 100 ms"]
    Q -->|"E3"| C["Consumer C<br/>takes 200 ms"]
    B --> D[("DB: may commit E2 first")]
    C --> D
    A --> D
```

### Objectives After This Lesson

- Explain the conditions under which a queue can be observed as near-FIFO and why **multiple consumers** break the completion-order assumption.
- Interpret the difference between Classic's **prefetch count** and Artemis's **consumer window/credit**; recognize that in-flight messages are no longer in the pending list.
- Distinguish **JMS message priority** from **consumer priority**, and understand why priority can alter dispatch order.
- Analyze how a rollback, redelivery delay, consumer crash, or broker failover can cause messages to arrive late, duplicate, or change order.
- Complete the Java/JMS lab, record ordered logs, and design **per-business-key** ordering protection when transport FIFO is insufficient.

## 2. Queue Ordering: Conditions and Scope

The simplest assumption is **one producer sending sequentially to one queue, one consumer processing sequentially**, with all messages sharing the same priority and no delay/expiry, selectors, rollback, reconnect, or forwarding across brokers. Under those conditions, receive order can often be observed matching send order.

However, “a queue is FIFO” is a **conditional** model, not a promise that every system using a queue will commit transactions in the order events were created. Several factors invalidate that assumption:

1. **Multiple producers:** the order of `send()` calls across separate processes does not define a global business order. The order the broker accepts messages also depends on network and transactions.
2. **Multiple consumers:** dispatch can split E1/E2/E3 across three workers; the faster worker finishes first.
3. **Prefetch/consumer window:** several messages have already been allocated to the client buffer, even if the handler has not yet called `receive()` for each one.
4. **JMSPriority:** a high-priority message can be selected ahead of a lower-priority message **still pending** when policy enables it.
5. **Rollback/redelivery:** an unACKed E1 can be redelivered later than an already-committed E2; a delay widens the gap.
6. **Consumer/broker failover:** unACKed messages are recovered/redelivered; a new session, failure-detection latency, and different buffers can change the observed order.
7. **Delivery delay, expiration, and selectors:** messages not yet due for delivery, expired, or unmatched by a consumer can leave “gaps” in the observed sequence.

### 2.1 What Guarantees Can Be Built on the Broker?

| Need | Usable Assumption | Required Additional Design |
|---|---|---|
| An independent job processed at any time | Multiple competing consumers are good for throughput. | Idempotency, timeout, retry/DLQ. |
| Entire queue processed sequentially | A single consumer/session processing synchronously reduces reordering risk. | Accept the bottleneck; account for redelivery and producer state. |
| Same `orderId` sequential, different orders parallel | Message grouping can maintain per-key affinity. | DB sequence/version validation and failover strategy. |
| Never apply version N+1 before N | Domain requires monotonic versioning. | Atomic compare-and-set/optimistic lock or bounded buffer/retry. |
| Entire system has one “true order” across multiple producers/brokers | Not achievable from queue name alone. | Sequencer/partition/transaction log or explicit business ordering definition. |

State the **business requirement** first—for example, “for each `orderId`, the version stored in the DB must increment by 1 and never decrease”; do not turn the transport property “queues are usually FIFO” into a domain invariant.

## 3. Multiple Consumers: Early Dispatch Does Not Mean Early Commit

Suppose the broker receives `M1`, `M2`, `M3` in that order, consumer A takes 5 seconds/job, and B takes 100 ms/job.

```mermaid
sequenceDiagram
    participant B as Broker/Queue
    participant A as Consumer A
    participant C as Consumer B
    B->>A: Dispatch M1
    B->>C: Dispatch M2
    A->>A: Process M1 (slow)
    C->>C: Process M2 (fast)
    C-->>B: JMS commit M2
    B->>C: Dispatch M3
    C-->>B: JMS commit M3
    A-->>B: JMS commit M1
```

In a run like the one above:

```text
Broker enqueue: M1, M2, M3
Handler START:  M1, M2, M3       (just one possible schedule)
JMS COMMIT:    M2, M3, M1
```

The outcome does not depend on the broker “violating FIFO”: the broker may have dispatched one by one strictly in order, yet **multiple handlers have different processing times**. A queue does not automatically create a transaction or lock between consumers A and B.

Key point to remember: on the same queue, a normal delivery **does not duplicate a message to two consumers**, but **redelivery** after a failure can cause **the same logical message to be processed multiple times**. If a producer resends with the same `eventId`, there can also be **two physical messages** for the same work.

### 3.1 Does One Session with Multiple Threads Help?

Do not arbitrarily share the same JMS `Session` across multiple concurrent processing threads; a JMS session has a sequential execution model. If running multiple parallel consumers within one JVM, **give each worker its own session**. Yet proper thread safety **does not guarantee business commit order**: the more workers there are, the higher the likelihood that E2 is processed before E1.

If a single consumer receives sequentially and then `submit`s messages to a thread pool, handlers can still finish out of order even though the broker sees only **one JMS consumer**. Therefore, when testing, you must log the **business-execution thread** as well, not just the consumer count reported by the broker.

## 4. Prefetch and Consumer Window: Messages Can “Leave the Queue” Before Processing

### 4.1 Classic: Prefetch Is the Number of Messages the Broker Pre-Dispatches to a Consumer

In ActiveMQ Classic, a consumer can hold multiple messages in its client-side buffer due to **prefetch**. Suppose two workers A and B each process messages sequentially:

```text
Queue receives: M1 M2 M3 M4 M5 M6
Consumer A gets dispatched/prefetched: [M1 M2 M3 M4]
Consumer B connects later:             [M5 M6]

A is processing M1; M2 M3 M4 are already in-flight though handler A has not processed them yet.
B finishes processing M5 and M6 before A processes M2.
```

This is an example of **what can happen** when prefetch is large, not a mandatory distribution algorithm across all Classic versions. Messages in A's buffer are **not available for B to take automatically**, even if A is slow. When A dies or its connection is closed by the broker, unACKed messages can return for redelivery.

Set a small prefetch when you need to reduce in-flight messages per consumer:

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQPrefetchPolicy;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
ActiveMQPrefetchPolicy prefetch = new ActiveMQPrefetchPolicy();
prefetch.setQueuePrefetch(1);
factory.setPrefetchPolicy(prefetch);
```

This is an **ActiveMQ Classic client** configuration. A prefetch of `1` is often helpful when observing ordering, distributing work across workers, or when each job takes several seconds, though it can reduce throughput under high network latency. A small prefetch **does not turn multiple consumers into one consumer**, nor does it promise in-order completion.

### 4.2 Artemis: Consumer Window/Credit Is Not a Message Count

Artemis throttles messages to the client via **consumer credits/window**, where `consumerWindowSize` is typically a **byte threshold**, unlike Classic's message-count `queuePrefetch`. How to set it on an Artemis JMS client, depending on the client branch:

```java
// Example specific to the compatible Artemis JMS/Jakarta client.
org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory factory =
        new org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory(
                "tcp://127.0.0.1:61616");
factory.setConsumerWindowSize(0);
```

A value of `0` is commonly used to restrict **client-side buffering/prefetch**, preventing messages from piling up in batches on the consumer side. Do not infer that `0` means **cannot receive messages**, or that `1024` means 1,024 messages. Check the Artemis version, Core/JMS protocol, message sizes, and acceptor parameters.

### 4.3 Trade-offs: Fairness, Latency, and Throughput

| Setting | Typical Benefits | Trade-offs/Risks |
|---|---|---|
| High prefetch/window | Fewer round-trip waits, good throughput for small messages/fast handlers | Slow workers hold many in-flight messages; failover must handle many allocated messages; completion order harder to predict |
| Low prefetch/window | Fewer buffered messages, easier redistribution, receive logs closer to actual processing | Increases network/credit chatter; throughput may drop |
| Multiple consumers | Increases capacity for independent jobs | Loses queue-wide completion order |
| One sequential consumer | Simplifies consumer-side ordering | Throughput limited by a single worker; failover/retry can still invert state |

**How to measure:** capture pending count, delivering/in-flight count, consumer count, `START`/`COMMIT` per worker, and latency from enqueue to commit. Looking only at queue depth can make it seem as though messages “disappeared” when they are actually in-flight on the client.

## 5. Priority: Which Message Is Chosen First?

### 5.1 JMS Message Priority Is 0–9, Not Consumer Priority

JMS defines message priority levels **0 through 9**, defaulting typically to `4`. A producer can send:

```java
// Standard JMS 1.1 signature: send(message, deliveryMode, priority, timeToLive).
producer.send(normal, DeliveryMode.PERSISTENT, 4, 0L);
producer.send(urgent, DeliveryMode.PERSISTENT, 9, 0L);
```

If both messages are still waiting in the broker and the broker mechanism **actually prioritizes messages**, `urgent` can be dispatched before `normal` **even though it was enqueued later**. This is intentional when using priority, so you can no longer demand strict FIFO for all messages in the queue.

In **ActiveMQ Classic**, pay attention to the **`prioritizedMessages`** destination policy. For example, add the following inside existing `policyEntries` in `activemq.xml`:

```xml
<policyEntry queue="lab.ordering.>"
             prioritizedMessages="true"/>
```

This is **a single element**, not the entire `activemq.xml`. It must be merged into the existing policy, avoiding duplicate/conflicting patterns, restarted/reloaded per version, and verified to match the actual queue. Merely calling `producer.setPriority(9)` is not enough to assume a default-configured Classic broker will immediately reorder the entire backlog.

Artemis also handles **JMS message priority** across priority levels; its storage/selection mechanism and interaction with paging/scheduled messages/consumer credits may differ from Classic. Test on the actual Artemis version and do **not** copy Classic's `prioritizedMessages` XML attribute into Artemis's `broker.xml`.

### 5.2 Already-Dispatched Messages Are Not “Recalled” Just Because Higher Priority Arrives

```text
t0: M1 (priority 4) has already been sent to client A and sits in the prefetch buffer.
t1: M2 (priority 9) arrives at the broker.
t2: The broker may prioritize M2 among eligible pending messages.
t3: A still processes the M1 it already received; M2 cannot force it to abort work.
```

Priority strongly affects **message selection during broker dispatch**, not preempting an already-running business operation. A lower-priority message can finish before a higher-priority message that arrived later; or a higher-priority message can finish before an earlier-enqueued lower-priority message if the latter is still pending.

### 5.3 Do Not Confuse with Consumer Priority

**Consumer priority** (a broker/client-specific mechanism, e.g., Classic's `consumer.priority`) prioritizes **which consumer** receives dispatches; **JMS message priority** prioritizes **which message** is chosen. They can be combined, but there is **no default combined formula** across the two.

A practical risk is **starvation**: if many priority-9 messages arrive continuously, priority-4 messages may wait longer than expected. For work with deadlines, you may need **separate queues per SLO**, quotas, message-age policies, or application-level schedulers instead of setting priority 9 on everything.

## 6. Rollback/Redelivery: Older Messages Can Return After Newer Ones

### 6.1 Order Breakage Point

Consider consumers A and B:

```mermaid
sequenceDiagram
    participant Q as Queue
    participant A as Consumer A
    participant B as Consumer B
    Q->>A: E1
    Q->>B: E2
    A->>A: Processing E1 fails
    A-->>Q: rollback E1
    B-->>Q: commit E2
    Note over Q: E1 waits for redelivery (possibly with delay)
    Q->>B: E3
    B-->>Q: commit E3
    Q->>A: Redeliver E1
    A-->>Q: commit E1
```

Here, **completion order = E2, E3, E1** even though the initial enqueue order was E1, E2, E3. If E2 requires state from E1, both workers can run into business errors. When E1 returns after rollback, it cannot be treated as a “newer event” just because it was received later.

**`JMSRedelivered`** and **`JMSXDeliveryCount`** help observe redeliveries when supported by the provider, but they do not replace `eventId` and business sequence. Two physical messages with the same `eventId` caused by a producer retry can both report being on their first delivery.

### 6.2 How Does Rollback Differ from Not ACKing?

- In **SESSION_TRANSACTED**, `session.rollback()` cancels uncommitted receives/sends belonging to that JMS transaction; received messages can be redelivered according to policy.
- If a consumer **crashes/loses connection** before committing, the broker must detect that the session is no longer available and then handle the unACKed deliveries.
- In **CLIENT_ACKNOWLEDGE**, `message.acknowledge()` is typically cumulative across the session; it is not equivalent to a transacted session's rollback.
- If the handler **commits the DB before JMS**, a failure on the JMS commit can cause a duplicate business attempt after redelivery; idempotency is required. If **JMS commits before the DB**, a DB failure can make the message vanish from the queue without the business work happening.

### 6.3 Classic: Client-Side Redelivery Policy Affects Timing and Ordering

With the ActiveMQ Classic JMS client, for example:

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
RedeliveryPolicy redelivery = factory.getRedeliveryPolicy();
redelivery.setInitialRedeliveryDelay(1000L);
redelivery.setRedeliveryDelay(2000L);
redelivery.setMaximumRedeliveries(3);
redelivery.setUseExponentialBackOff(false);
```

These values are **lab** examples: after a failure it can wait before redelivering, with the maximum number of redeliveries controlled by the client policy. Classic's behavior of sending a **poison ACK** and routing to a DLQ after exceeding the threshold also depends on the broker/dead-letter strategy. Do not confuse `maximumRedeliveries=3` with “exactly three total processing attempts” in all circumstances; the initial delivery and redeliveries must be counted according to actual APIs/metrics.

**There is no guarantee** that a redelivered message is placed strictly ahead of all newer messages or retains its exact position in the queue. Prefetch, multiple workers, delays, and failure policies can cause E1 to return after E2.

### 6.4 Artemis: Configuring Redelivery in Address Settings

With Artemis, an example **sub-fragment** inside an existing `<address-settings>` section:

```xml
<address-setting match="lab.ordering.#">
    <redelivery-delay>2000</redelivery-delay>
    <max-delivery-attempts>4</max-delivery-attempts>
    <dead-letter-address>DLQ</dead-letter-address>
</address-setting>
```

For messages to actually move to the DLQ under this policy, **the DLQ address/queue must exist or be configured for appropriate auto-creation** and permissions must be valid. This is Artemis syntax—do **not** apply it to Classic's `activemq.xml`. Delay/retry/DLQ protects operations and avoids tight failure loops, but can allow later events to overtake earlier ones in completion time.

**Poison messages and ordering:** if E1 rolls back repeatedly, a system enforcing strict queue-wide order can stall; letting E2/E3 proceed helps throughput but may violate business dependencies. That trade-off must be explicitly captured in requirements: **block per key**, move to DLQ with reconciliation, or compensate/version-check; do not let the broker implicitly decide domain correctness.

## 7. Failover: Ordering Can Change Even When the Broker Persists Messages

### 7.1 Consumer Failover (One Worker Dies)

Timeline:

```text
t0: Broker dispatches E1, E2 to A; E3 to B.
t1: A processes E1 and commits DB, but has not yet JMS-committed.
t2: A loses connection; B finishes processing E3.
t3: Broker detects A's lost session; unACKed E1/E2 can be redelivered.
t4: B receives E1 or E2 again per broker/redelivery policy.
t5: E1 may be executed again; the DB must prevent duplicate effects.
```

When worker A disappears, unACKed messages are normally not treated as processed; the broker seeks to redeliver them. **The timing** of failure detection is not fixed. With TCP half-open sockets or a paused worker, A may continue operating outside the broker while the broker has already invalidated A's receiving session and chosen worker B.

No JMS flag creates a **fencing token** for the database. If you require that only the live owner can write, you need storage-level lease/fencing checks or business-level **idempotent/optimistic versioning** handling.

### 7.2 Broker Failover (An ActiveMQ Node Dies)

This is a different issue from a consumer dying:

- **Classic:** clients can use the failover transport, e.g., URI `failover:(tcp://host-a:61616,tcp://host-b:61616)?randomize=false`. However, that is only **a client configuration to attempt reconnection**; whether the two hosts share/replicate their store and transfer broker authority safely must be guaranteed by the HA topology.
- **Artemis:** failover depends on shared-store/replication HA, live/backup setup, client reconnect, and cluster configuration. Do not assume two brokers with the same queue name preserve the same message set or global order.
- **Both:** old sessions/consumers may be re-established; unACKed messages may be redelivered, in-flight state changes, and transaction outcomes at the moment of failure may be indeterminate from the application's perspective.

**Persistent ≠ FIFO across failover.** Persistence supports durability against message loss according to the store/HA configuration; it does not promise that messages are processed exactly once and in strict business order across failures.

### 7.3 Two Commonly Overlooked Sources of Reordering

1. **Duplicate after uncertain commit:** E1 committed to the database and is then redelivered. If the consumer does not deduplicate, an old update can **overwrite** a newer versioned state.
2. **Producer retry/transaction recovery:** the producer observes a timeout even though the broker actually committed E1; resending E1 after E2 has entered the queue creates physical order `E1, E2, E1`, completely different from the logical events `version=1, version=2`.

Therefore, **ordering protection in business storage** must have both **sequence/version** and **identity/idempotency**.

## 8. Java JMS Classic Lab: Observing Different Orders

The lab consists of **one producer** that can send messages with uniform priority or interleaved priorities 4/9, and **two consumers** running in two JVMs. Each consumer has its own JMS transaction, processing time, configurable prefetch, and an option to roll back one job on its first delivery.

**Prerequisites:** JDK 17, Gradle 8.x, **ActiveMQ Classic 5.x** listening on OpenWire at `tcp://127.0.0.1:61616`. Operations use only the **lab queue** `lab.ordering.jobs` or the name specified via `LAB_QUEUE`, without touching production queues.

### 8.1 Gradle Structure

```text
ordering-lab/
├── settings.gradle
├── build.gradle
└── src/main/java/lab/OrderingLab.java
```

`settings.gradle`:

```groovy
rootProject.name = 'ordering-lab'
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
    runtimeOnly 'org.slf4j:slf4j-simple:1.7.36'
}

application {
    mainClass = 'lab.OrderingLab'
}
```

Versions are pinned to illustrate the API, with no claim that they are the latest releases. In production, evaluate compatibility and security patches for the corresponding Classic/client versions.

### 8.2 Full Java Source Code

Create `src/main/java/lab/OrderingLab.java`:

```java
package lab;

import java.time.Instant;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQPrefetchPolicy;

public final class OrderingLab {
    private OrderingLab() { }

    public static void main(String[] args) throws Exception {
        if ((args.length != 3 || !"send".equals(args[0]))
                && (args.length != 2 || !"work".equals(args[0]))) {
            System.err.println("Usage: send <count> uniform|mixed");
            System.err.println("   or: work <workerId>");
            return;
        }

        String brokerUrl = env("BROKER_URL", "tcp://127.0.0.1:61616");
        String queueName = env("LAB_QUEUE", "lab.ordering.jobs");
        int prefetchSize = Integer.parseInt(env("QUEUE_PREFETCH", "1"));
        if (prefetchSize < 0 || prefetchSize > 1000) {
            throw new IllegalArgumentException("QUEUE_PREFETCH must be 0..1000");
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);
        ActiveMQPrefetchPolicy prefetch = new ActiveMQPrefetchPolicy();
        prefetch.setQueuePrefetch(prefetchSize);
        factory.setPrefetchPolicy(prefetch);

        String user = System.getenv("BROKER_USER");
        String pass = System.getenv("BROKER_PASSWORD");
        Connection connection = user == null || user.isBlank()
                ? factory.createConnection()
                : factory.createConnection(user, pass);

        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(queueName);
                if ("send".equals(args[0])) {
                    int count = Integer.parseInt(args[1]);
                    if (count < 1 || count > 500) {
                        throw new IllegalArgumentException("count must be 1..500");
                    }
                    if (!"uniform".equals(args[2])
                            && !"mixed".equals(args[2])) {
                        throw new IllegalArgumentException(
                                "mode must be uniform|mixed");
                    }
                    send(session, queue, count, args[2]);
                } else {
                    String workerId = args[1];
                    if (!workerId.matches("[A-Za-z0-9_-]{1,32}")) {
                        throw new IllegalArgumentException("Invalid workerId");
                    }
                    long workMs = Long.parseLong(env("WORK_MS", "500"));
                    if (workMs < 0 || workMs > 60000) {
                        throw new IllegalArgumentException("WORK_MS must be 0..60000");
                    }
                    connection.start();
                    work(session, queue, workerId, workMs);
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void send(
            Session session, Queue queue, int count, String mode)
            throws JMSException {
        MessageProducer producer = session.createProducer(queue);
        try {
            for (int i = 1; i <= count; i++) {
                String jobId = String.format("job-%03d", i);
                int priority = "mixed".equals(mode) && (i % 2 == 0)
                        ? 9 : 4;
                TextMessage message = session.createTextMessage(
                        "Process " + jobId);
                message.setStringProperty("jobId", jobId);
                message.setIntProperty("sourceSequence", i);
                producer.send(message, DeliveryMode.PERSISTENT, priority, 0L);
                System.out.printf("SEND job=%s seq=%d priority=%d%n",
                        jobId, i, priority);
            }
            session.commit(); // Only after commit are messages finalized on the broker.
            System.out.println("PRODUCER JMS COMMITTED count=" + count);
        } finally {
            producer.close();
        }
    }

    private static void work(
            Session session, Queue queue, String workerId, long workMs)
            throws Exception {
        MessageConsumer consumer = session.createConsumer(queue);
        String failFirstJob = env("FAIL_FIRST_JOB", "");
        try {
            System.out.println(workerId + " listening on " + queue
                    + " workMs=" + workMs);
            while (true) {
                Message message = consumer.receive(5000);
                if (message == null) {
                    continue;
                }
                String jobId = message.getStringProperty("jobId");
                int sourceSequence = message.getIntProperty("sourceSequence");
                int priority = message.getJMSPriority();
                boolean redelivered = message.getJMSRedelivered();
                int deliveryCount = message.propertyExists("JMSXDeliveryCount")
                        ? message.getIntProperty("JMSXDeliveryCount") : -1;
                System.out.printf(
                        "%s START worker=%s job=%s seq=%d priority=%d"
                        + " redelivered=%s deliveryCount=%d%n",
                        Instant.now(), workerId, jobId, sourceSequence,
                        priority, redelivered, deliveryCount);

                try {
                    if (jobId.equals(failFirstJob) && !redelivered) {
                        System.out.println(workerId + " ROLLBACK " + jobId);
                        session.rollback();
                        continue;
                    }
                    Thread.sleep(workMs);
                    session.commit();
                    System.out.printf("%s JMS_COMMIT worker=%s job=%s%n",
                            Instant.now(), workerId, jobId);
                } catch (InterruptedException e) {
                    session.rollback();
                    Thread.currentThread().interrupt();
                    break;
                } catch (Exception e) {
                    session.rollback();
                    System.err.printf("%s FAIL worker=%s job=%s error=%s%n",
                            Instant.now(), workerId, jobId, e.getMessage());
                }
            }
        } finally {
            consumer.close();
        }
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }
}
```

**How to read the output:** `sourceSequence` records the order the producer intended to send; `JMSPriority` shows the priority provided by the broker/client; `JMSRedelivered` and `JMSXDeliveryCount` assist in diagnosing retries. The timestamps on `START` and `JMS_COMMIT` are the process's log times; if running across multiple hosts, clocks may drift. **`JMS_COMMIT` does not mean a database commit occurred**, because the lab code merely simulates processing with `Thread.sleep`.

### 8.3 Build and Run Two Consumers

In the project directory, after installing Gradle:

```bash
gradle wrapper --gradle-version 8.10.2
./gradlew installDist
```

On Windows, use `.\gradlew.bat installDist`. `installDist` generates scripts in `build/install/ordering-lab/bin/` to launch **two separate JVMs**; environment variables `LAB_QUEUE`, `QUEUE_PREFETCH`, `WORK_MS`, and `FAIL_FIRST_JOB` must be set separately in each worker's terminal.

**Linux/macOS — three terminals:**

```bash
# Terminal A:
export WORK_MS=3000
export QUEUE_PREFETCH=1
./build/install/ordering-lab/bin/ordering-lab work A

# Terminal B:
export WORK_MS=200
export QUEUE_PREFETCH=1
./build/install/ordering-lab/bin/ordering-lab work B

# Terminal C (after both workers are ready):
./build/install/ordering-lab/bin/ordering-lab send 12 uniform
```

**Windows PowerShell — equivalent terminals:**

```powershell
# Terminal A:
$env:WORK_MS = "3000"
$env:QUEUE_PREFETCH = "1"
.\build\install\ordering-lab\bin\ordering-lab.bat work A

# Terminal B:
$env:WORK_MS = "200"
$env:QUEUE_PREFETCH = "1"
.\build\install\ordering-lab\bin\ordering-lab.bat work B

# Terminal C:
.\build\install\ordering-lab\bin\ordering-lab.bat send 12 uniform
```

Illustrative output, **not a mandatory schedule**:

```text
SEND job=job-001 seq=1 priority=4
SEND job=job-002 seq=2 priority=4
...
PRODUCER JMS COMMITTED count=12

... START worker=A job=job-001 seq=1 ...
... START worker=B job=job-002 seq=2 ...
... JMS_COMMIT worker=B job=job-002
... START worker=B job=job-003 seq=3 ...
... JMS_COMMIT worker=B job=job-003
... JMS_COMMIT worker=A job=job-001
```

Observe the difference between `sourceSequence` on the `START` lines and the order of `JMS_COMMIT`. In a test with two consumers and uneven processing times, completion order typically differs from producer send order.

### 8.4 Testing the Effect of Prefetch

Repeat the exercise with a **new empty lab queue**, for example setting `LAB_QUEUE=lab.ordering.prefetch` in all three terminals. Start A first and wait for it to connect, setting `QUEUE_PREFETCH=20` for A; connect B later, then send a batch `send 30 uniform`. Compare the `START`/`JMS_COMMIT` counts per worker and the **delivering/in-flight** metric.

If the broker dispatches many messages to A up front, B may have to wait even though A is slow. With prefetch 1, the broker usually has a chance to distribute the next message to an available consumer sooner. **Do not turn this observation into a 50/50 guarantee**: behavior also depends on subscription timing, transactions, processing duration, and dispatch policy.

### 8.5 Testing Message Priority

First enable `prioritizedMessages="true"` on the appropriate Classic policy as in Section 5.1, then create a **clean** lab queue such as `lab.ordering.priority`. **Send messages while no consumer is connected**:

```bash
./build/install/ordering-lab/bin/ordering-lab send 12 mixed
```

Next, start **one consumer** with `QUEUE_PREFETCH=1` to observe `START` order. Even-numbered messages have priority 9 and odd-numbered messages have priority 4. Once the priority policy is genuinely active and all messages are still pending, some **later-sent** priority-9 messages may be dispatched **before** priority-4 messages.

Because priority indexing/dispatch depends on version and timing, **do not require the exact sequence 2,4,6,…,1,3,5,… across all environments**. If the outcome does not change, check whether the policy actually matches the queue, when the queue was created, and whether messages were already in-flight before concluding the broker ignores priority.

### 8.6 Testing Rollback and Failover

**Rollback:** use a new queue `lab.ordering.rollback`, set `FAIL_FIRST_JOB=job-003` in a worker terminal, and run `send 8 uniform`. The first receipt of `job-003` will be rolled back; watch the redelivery with `redelivered=true` and delivery count if the provider supplies it. In some scenarios, `job-004` or a later job may commit before `job-003`. Caution: if both workers set the same `FAIL_FIRST_JOB`, redelivery may go to the other worker; `JMSRedelivered` is an observational indicator, not an ordering identifier.

**Consumer failover:** use a clean queue, set `WORK_MS=20000` for worker A, start A and B, and send a few messages. After A prints `START` for a job but before it commits, **force-stop only process A in the lab** and observe B continue receiving/re-delivering once the broker detects A's session loss. Do not run this test on a real queue; stopping with Ctrl+C may perform a graceful shutdown rather than fully simulating a killed process or network loss.

**Broker failover:** run only in an environment with genuine HA configured. Record `START`/`JMS_COMMIT` logs, queue depth, in-flight count, and DB versions; compare before and after failover. Do not fake HA by running two independent brokers with the same queue name and claiming messages will be preserved.

## 9. Designing Per-Business-Key Ordering While Keeping Parallelism

### 9.1 Message Grouping: Preserving Affinity by `orderId`

If the business requires **E1/E2/E3 of the same order** to be processed sequentially by one worker while other orders run in parallel, consider **message groups** using the JMS property `JMSXGroupID`:

```java
TextMessage e2 = session.createTextMessage("OrderAddressChanged");
e2.setStringProperty("eventId", "evt-E2");
e2.setStringProperty("orderId", "order-17");
e2.setIntProperty("eventVersion", 2);
e2.setStringProperty("JMSXGroupID", "order-17");
producer.send(e2);
```

Messages in the same group can be given consumer affinity by the broker per its implementation, while other groups can run on other consumers. However:

- Grouping **does not automatically create a business transaction** across multiple messages.
- If the consumer holding a message group crashes or rolls back, ownership and redelivery can shift; verify behavior per broker.
- One high-volume group can **overload a single worker** while other workers sit idle.
- If multiple producers generate versions and send them out of order from the start, grouping does not fix domain logic on its own.

Both Classic and Artemis support message grouping, though specific group/consumer management rules and limits must be tested per broker/version. **Do not put all messages into the same `JMSXGroupID`** if the goal is parallel scaling.

### 9.2 Database Version Check: Invariant Matters More Than Dispatch Schedule

Suppose there is a table `order_projection(order_id, version, status)`. The consumer receives an event with version `v`. A conditional update can be applied:

```sql
-- Assume a row for order_id already exists with version >= 0.
UPDATE order_projection
SET version = :incoming_version,
    status  = :incoming_status
WHERE order_id = :order_id
  AND version = :incoming_version - 1
RETURNING version;
```

If `UPDATE` returns **1 row**, the next version was validly applied within the transaction. If **0 rows**, you must distinguish:

1. Existing version **≥ incoming_version**: stale/duplicate event; can be marked idempotently processed after confirming `eventId` and state match.
2. Existing version **< incoming_version - 1**: **missing a prior event**; should not ACK as successfully applied. Needs a buffer/pending store, retry with backoff, or snapshot sync/reconciliation workflow.
3. No row exists yet: check aggregate creation order, lost data, or whether the first event has not arrived yet; do not synthesize a row from a mid-sequence event if the schema forbids it.

**Do not roll back continuously every few milliseconds waiting for a missing event:** this can cause a hot retry loop or poison message, especially if E1 was lost. You need bounded buffering, timeouts, alerts, and a data recovery plan. If multiple consumers update the same key, a DB transaction/unique key or optimistic locking is what protects the invariant regardless of delivery order.

### 9.3 When Completion Order Matters More Than Receive Order

Some systems allow **parallel** processing but need to publish results in order. In that case, you can:

- Process on parallel workers and feed results into a **sequencer** per `orderId` before publishing.
- Write state conditionally by `version` atomically; late arrivals are discarded or held.
- Partition by key with one worker per partition plus failover/dedupe mechanisms.

Every approach must answer: “what if event v2 arrives and v1 never shows up?” and “what if the old worker keeps processing after failover?”. Broker FIFO is not the answer to those two cases.

## 10. Practical Observation: Which Logs Prove What?

A good ordering test should log these attributes together:

```text
eventId, aggregateId/orderId, sourceSequence, JMSMessageID,
JMSPriority, JMSRedelivered, JMSXDeliveryCount (if available),
workerId, brokerDestination, enqueueSentAt, startAt,
dbCommitAt, jmsCommitAt, outcome
```

Do not put passwords/PII into logs. Timestamps across multiple hosts can skew: use UTC, synchronize clocks, and when needed rely on **business sequence** or database commit order for stronger inference than log timestamps.

| Metric/Signal | Proper Interpretation |
|---|---|
| **Queue size/pending** growing | Producers are faster than consumers or there is a bottleneck; does not prove ordering is broken |
| **Delivering/in-flight** high | Many messages dispatched but unACKed; high prefetch or slow handlers may contribute |
| **JMSRedelivered/JMSXDeliveryCount** | Indicates delivery retry history per provider, not full business duplicate logic |
| **Dequeue/ACK rate** | Indicates broker messaging completion rate; not yet DB commit rate |
| **Version conflict / gap count** | More direct evidence of out-of-order at the domain layer |
| **Duplicate event ID** | Detects retries/redeliveries that could apply effects multiple times if not idempotent |
| **DLQ age/count** | Indicates missing/failed events needing recovery, critical when versions cannot be skipped |
| **Failover takeover time** | Time from owner/connection loss until a new worker safely ACKs |

**Focus on measuring data correctness:** queue depth returning to 0 does not prove every event was applied at the right version; some messages may have been ACKed, expired, dropped, or routed to the DLQ.

## 11. Ordering Test Matrix

| ID | Setup | What to Observe |
|---|---|---|
| O1 | 1 producer, 1 consumer, same priority, prefetch 1, no errors | Compare producer sequence against `START`/`JMS_COMMIT` under baseline conditions |
| O2 | 1 producer, 2 consumers (slow A / fast B) | Commit order may differ from enqueue order |
| O3 | High prefetch, A connects first, B arrives later | Many messages in-flight at A; B may sit idle |
| O4 | Prefetch 1, same workload as O3 | Compare fairness and throughput, without demanding 50/50 |
| O5 | Classic `prioritizedMessages=true`, send mixed priorities before consumer connects | High-priority messages can overtake pending low-priority ones |
| O6 | High priority published while low-priority message is already dispatched | In-flight message is not preempted |
| O7 | Roll back E1 once while E2/E3 are processing | E2/E3 may commit before E1; log redelivery |
| O8 | Redelivery delay 2 seconds, another worker active | Measure wait interval and completion order shift |
| O9 | Kill consumer before JMS commit | Measure redelivery/takeover and business duplicate handling |
| O10 | Properly configured broker HA failover | Measure store recovery, in-flight, reconnect, ordering, and unknown transaction outcome |
| O11 | `JMSXGroupID=orderId` + multiple consumers | Observe per-key affinity and takeover when one worker fails |
| O12 | Event version 3 reaches DB before version 2 | Version check must reject/wait, never jump DB state improperly |

To prevent stale data from polluting tests, use a **dedicated lab queue per case** via `LAB_QUEUE` or delete the specific test queue when you are sure the data is unneeded. Record broker/client versions, policies, worker counts, prefetch/window, send mode, priority, and startup order. Do not generalize from a single run.

## 12. Misconceptions to Avoid

| Misconception | Correct Interpretation |
|---|---|
| “The queue is FIFO so the DB will definitely commit FIFO.” | FIFO dispatch is conditional; multiple consumers or async handlers can commit out of order. |
| “Prefetch is just a speed optimization, unrelated to order.” | Prefetch changes allocated and in-flight messages, affecting receive timing, distribution, and failover. |
| “Setting prefetch=1 gives global order.” | Multiple consumers, rollbacks, priority, multiple producers, and differing DB commits still exist. |
| “Priority 9 definitely completes before priority 4.” | Priority affects pending message selection; it does not preempt already-dispatched messages or running handlers. |
| “JMSPriority and consumer.priority are the same thing.” | One selects the **message**, while the other (extension) prioritizes the **consumer**. |
| “Rollback automatically puts the message back in its old spot.” | Redelivery policy/delay and other consumers can alter the observed order. |
| “Persistent guarantees order across broker failover.” | Persistence supports durability; session recovery, in-flight messages, and duplicates still require testing. |
| “One consumer is enough to always keep versions right.” | Producers can send out of order or retry old events; version/sequence checks are required. |
| “Message grouping equals exactly-once.” | Grouping supports affinity; it does not eliminate duplicates or protect DB transactions. |

## 13. Applied Exercises and Design Checklist

**Exercises:**

1. With E1, E2, E3 enqueued in order, A takes 10 seconds to process E1 while B takes 0.1 seconds each for E2/E3. Draw separate **dispatch** and **DB commit timelines**. State the conditions so E2 does not overwrite E1's state.
2. Increase Classic prefetch from 1 to 50 when consumer A connects before B. Predict and measure the difference in **in-flight**, not just queue size.
3. A broker has 10 priority-4 messages waiting; then a priority-9 message is sent. When can priority 9 be delivered first? When can it not?
4. Roll back E1 and let E2 commit. If E2 requires version 1, why can ACKing E2 immediately break correctness? Design a bounded pending/retry strategy.
5. After failover, the producer resends E1 even though E2 has already committed. Explain why `JMSMessageID` is insufficient for deduplication and design an `eventId`/`version` check.
6. With 1,000 customers, each with 10 ordered events independent of other customers, would you choose a queue-wide exclusive consumer or group by `customerId`? Evaluate hotspots and how to measure throughput.
7. Suppose message `version=5` arrives while the DB only has `version=2`. List at least three possibilities (early arrival, lost events 3/4, filter/TTL/DLQ) and how to detect them.

**Acceptance Checklist:**

- [ ] Clearly defined whether the required order is **enqueue**, **dispatch**, or **business commit per key/version**.
- [ ] Every important event carries `eventId`, `aggregateId`, and business sequence/version.
- [ ] Tested with **two consumers at different speeds** and separate start/commit logs.
- [ ] Measured Classic prefetch or Artemis consumer window alongside in-flight/pending metrics.
- [ ] If using message priority, enabled/verified the corresponding broker policy and accepted potential reordering/starvation.
- [ ] Tested rollback, redelivery delay, consumer crash, and HA failover matching the real topology.
- [ ] DB has idempotency + version checks; does not rely by default on queue FIFO to protect invariants.
- [ ] Strategy exists for early-arriving events, missing versions, poison retries, DLQ, and recovery.
- [ ] Did not confuse JMS message priority with consumer priority or message grouping.

**Conclusion:** On ActiveMQ Classic and Artemis, **enqueue**, **dispatch**, **processing start**, and **business commit** order are not the same concept. **Multiple consumers** introduce parallelism; **prefetch/window** holds in-flight messages before the application processes them; **priority** can select later arrivals ahead of older messages; **rollback/redelivery** and **failover** can cause older messages to reappear, arrive late, or duplicate. If the business requires per-entity ordering, use **sequence/version + idempotency in the database**, combined with grouping or partitioning when needed—rather than treating broker FIFO as an end-to-end ordering transaction guarantee.
