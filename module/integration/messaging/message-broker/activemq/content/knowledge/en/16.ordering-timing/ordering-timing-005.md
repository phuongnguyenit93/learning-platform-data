# Exclusive Consumer or Exclusive Queue for Streams Requiring Sequential Processing

> **Chapter:** Ordering and Timing  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic, Artemis, and Java/JMS.  
> **Focus:** Selecting **one consumer to receive messages at a time** to limit out-of-order processing while allowing other consumers to connect on standby. Distinguishes this mechanism from end-to-end business ordering guarantees.

## 1. Problem: Multiple Replicas Yet One Command Stream Requires Sequential Processing

An inventory system emits commands for the same stock ledger:

~~~text
seq=101  ReserveStock(ORD-01, SKU-A, 2)
seq=102  ReleaseStock(ORD-01, SKU-A, 2)
seq=103  ReserveStock(ORD-02, SKU-A, 1)
~~~

Suppose all three commands are published **in that order** into the same queue. If two consumers compete for messages, worker A might receive `101` while worker B receives `102`. Worker B hits the DB faster, so **102 finishes before 101** even though the broker dispatched messages in the expected order. Merely using a queue does not create a serialization point **at the moment of business commit**.

When you need **one worker executing the command stream** while still keeping standbys if the primary worker dies, there are two closely related mechanisms:

- **ActiveMQ Classic: exclusive consumer.** A consumer subscribes with the exclusive option; the broker prioritizes dispatching the queue's messages to one active exclusive consumer. Other consumers can stay connected as standbys.
- **ActiveMQ Artemis: exclusive queue.** The `exclusive` property belongs to the **broker-configured queue**; the broker picks only one consumer to receive messages from that queue at a time, even when multiple consumers are connected.

**Learning objectives:** distinguish the two mechanisms by broker, configure an exclusive queue, run two Java/JMS workers, measure which worker receives messages, test failover when the active consumer stops, and explain why exclusive still **does not mean exactly-once or strict global order guarantees**.

### Visual Illustration

~~~mermaid
flowchart TB
    P[Producer sends seq 1, 2, 3...] --> Q[(Exclusive queue: ordered.jobs)]
    Q -->|Deliveries to one active consumer| A[Worker A: ACTIVE]
    Q -.->|Connected, no messages dispatched| B[Worker B: STANDBY]
    A -.->|Disconnect / close| F[Broker selects remaining consumer]
    F --> B
~~~

The ACTIVE/STANDBY states in the diagram are **message-dispatch roles** on one queue, not a general-purpose application leader-election mechanism. A standby worker can still serve HTTP traffic, accept admin commands, or run work unrelated to this queue. An exclusive queue also **does not lock DB tables** or protect external systems outside the broker from concurrent writes.

## 2. What Does Exclusivity Actually Guarantee?

### 2.1. Four Kinds of “Order” That Must Be Separated

| Order Type | Example | How Does Exclusive Queue/Consumer Affect It? |
|---|---|---|
| **Send order** | Producer P sends message 1 before message 2 | Does not control producer emission order; multiple producers can interleave |
| **Enqueue/routing order** | Broker places 1 then 2 into the same queue | Does not alter queue entry order; priority/scheduled delivery still affect eligibility |
| **Delivery order** | Broker delivers 1 then 2 to a consumer | Prevents **concurrent dispatch to multiple consumers** on the same queue |
| **Business commit order** | DB transaction for 1 commits before transaction for 2 | Inferable only if the consumer **processes sequentially and ACKs/commits after completion**; not guaranteed across crashes/redeliveries |

In a simple scenario—**one producer, uniform priority, no scheduling, one queue, one active consumer, finishing each message before receiving the next**—exclusivity supports a predictable sequential processing path.

However, there is no absolute guarantee that every message always finishes in order in every situation: when a connection drops, an in-flight message can return after other messages have already been delivered; retry/redelivery delays, failover, message expiration, and business processing conditions can produce a different completion order.

### 2.2. One Receiving Consumer Does Not Mean Only One In-Flight Message

The broker can **buffer/prefetch** multiple messages on the active client. Thus, under exclusive mode, the following can exist simultaneously:

~~~text
Broker queue
  ├─ seq=11 (currently processing in callback)
  ├─ seq=12 (already dispatched/prefetched to active client)
  └─ seq=13 (waiting or already dispatched)
~~~

If worker code pushes messages into a thread pool and returns immediately, seq 12 can finish before seq 11 **within the same exclusive consumer**. To linearize at the business layer:

1. Maintain a **single sequential business-processing thread** for the queue.
2. `ACK/commit` a message only after its side effects complete.
3. Avoid dispatching messages to parallel executors without an ordering mechanism.
4. Verify redelivery/failover cases using **business sequence numbers**, not just the active consumer count.

**Do not use exclusivity as a substitute for transactions and idempotency.** The broker can redeliver an unACKed message even if the DB already committed.

## 3. ActiveMQ Classic: Client-Side Exclusive Consumer

### 3.1. How to Declare It

In **ActiveMQ Classic**, exclusivity is typically enabled on the **consumer's** destination via the `consumer.exclusive=true` option. Example with a Classic client using the `javax.jms` API:

~~~java
import javax.jms.Connection;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import org.apache.activemq.ActiveMQConnectionFactory;

// Illustrative snippet inside a method that throws JMSException.
ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

Connection connection = factory.createConnection("labuser", "lab-password");
Session session = connection.createSession(
    true, Session.SESSION_TRANSACTED);

// Broker destination is "ordered.jobs"; query option is specific to ActiveMQ Classic consumer.
Queue destination =
    session.createQueue("ordered.jobs?consumer.exclusive=true");

MessageConsumer consumer = session.createConsumer(destination);
connection.start();

// receive/commit/rollback per business logic.
// Finally close consumer, session, connection in appropriate order.
~~~

`consumer.exclusive=true` is an **ActiveMQ Classic-specific destination option**, not a standard JMS 1.1/Jakarta Messaging parameter. Do not copy `?consumer.exclusive=true` onto an Artemis JMS destination and assume Artemis will automatically configure an exclusive queue.

**Key points to remember:**

- Exclusivity lives on the **consumer subscription**. While a matching exclusive consumer is active, the broker dispatches queue messages to it; other consumers on the same queue wait.
- If the active consumer disconnects, the broker can choose a remaining connected consumer to continue processing.
- Not all consumers automatically receive equal priority; consumer priority/prefetch and client options can influence actual selection.
- Looking only at publisher code does not reveal whether the queue has an exclusive consumer, because the publisher still sends to the logical queue `ordered.jobs` normally.

For ActiveMQ Classic branches using `jakarta.jms`, imports and client artifacts may differ. Do not mix `javax.jms.*` from Classic 5.x with `jakarta.jms.*` from the Artemis example in Section 5.

### 3.2. Verification Conditions

Run consumer C1 with `consumer.exclusive=true` and consumer C2 with an equivalent setup, both subscribing to `ordered.jobs`. Publish N messages while both connections remain open. As long as **the active exclusive consumer stays open**, you expect **only one consumer to receive messages**; once it leaves, the remaining worker can receive subsequent or unacknowledged messages.

The exact active consumer selection order should not be hardcoded as “the first process started always wins” across all versions unless you have verified the actual selection policy.

## 4. ActiveMQ Artemis: Broker-Side Exclusive Queue

### 4.1. Configuring an Exclusive Queue in the Right Place

With an existing Artemis instance, open:

~~~text
<ARTEMIS_INSTANCE>/etc/broker.xml
~~~

Inside the **existing** `<addresses>` section, declare a dedicated anycast address and queue:

~~~xml
<address name="ordered.jobs">
    <anycast>
        <queue name="ordered.jobs" exclusive="true">
            <durable>true</durable>
        </queue>
    </anycast>
</address>
~~~

**This is a configuration fragment, not the entire `broker.xml`.** Do not create a duplicate `<addresses>` section or duplicate queue name; preserve the acceptors, namespaces, and policies generated by the instance. In the lab, restart the broker after editing and verify the queue's **exclusive=true** attribute in the console/JMX/management before concluding the test works.

- `<anycast>` is the appropriate routing type for a queue processing one unit of work per delivery.
- `exclusive="true"` is an attribute of the **queue**, not part of the producer/consumer URL.
- `<durable>true</durable>` preserves the queue across broker restarts per configuration. Messages needing durability across restarts still require persistence and persistent producer delivery.
- If you want competing consumers without limiting to one active consumer, change the queue attribute rather than merely changing `MessageConsumer` in Java.

Some Artemis versions also offer a **default exclusive queue** policy in `address-settings` to govern the default for queues created later. The example below is **optional**, for use only after checking the schema and running version:

~~~xml
<address-setting match="ordered.#">
    <default-exclusive-queue>true</default-exclusive-queue>
</address-setting>
~~~

In this lab, declare `exclusive="true"` **directly on the queue** to avoid relying on defaults for an auto-created queue. The default applies only when creating queues, not retroactively altering already-existing queues.

### 4.2. Exclusive Differs from `max-consumers="1"`

Artemis has an attribute limiting how many consumers can connect to a queue, for example:

~~~xml
<!-- Comparison example only; DO NOT add to the exclusive lab queue. -->
<queue name="single-consumer-only" max-consumers="1"/>
~~~

Do not confuse the two goals:

| Configuration | Can Multiple Consumers Connect to the Same Queue? | Benefit | Limitation |
|---|---|---|---|
| `exclusive="true"` | **Yes**, but only one consumer is chosen to receive messages at a time | Standby is already connected; broker switches delivery when active leaves | Throughput capped by one consumer; still must handle duplicates/failover |
| `max-consumers="1"` | **No**, a second consumer may be rejected for exceeding the limit | Blocks multiple consumers from subscribing concurrently | No pre-registered standby on the same queue; must reconnect once the slot frees |
| Default queue, two consumers | Yes | Parallel load sharing | Business completion order can invert between the two consumers |

**Exclusive is a dispatch property**, whereas `max-consumers` is a **consumer connection/registration quota**. Using both together defeats the standby benefit of an exclusive queue.

### 4.3. Why Not Switch to `JMSXGroupID` Right Away?

If one queue carries messages for **many independent accounts**, you might only need sequentiality *within each account*, without locking the entire queue to a single worker. In that case, message grouping—such as setting `JMSXGroupID=accountId`—lets different groups run in parallel while keeping each group's affinity to a consumer per provider mechanics.

Comparison:

| Mechanism | Scope of Serialization | When to Choose? |
|---|---|---|
| Exclusive queue | **An entire queue** | The command stream genuinely has a single total order to protect |
| Message grouping | **Per group key** within a queue | Many independent entities: `accountId`, `orderId`, `aggregateId` |
| Partition/shard into multiple queues | Each partition independently | High volume where the ordering domain can be split by routing key |

Message grouping also has client/broker/version limitations, failover behavior, and rebalancing caveats. There is no need to combine grouping into the exclusive queue config for this lesson; if processing all messages on a single worker is a bottleneck, re-evaluate the actual business requirement before choosing.

## 5. Java/JMS Lab: Two Workers Connect, Only One Receives

### 5.1. Preparation

Prerequisites:

- A local Artemis instance with a Core/JMS acceptor at `tcp://127.0.0.1:61616`.
- Queue `ordered.jobs` declared **exclusive=true** as in Section 4, empty at the start.
- Username/password with `send` and `consume` permissions on that address.
- Java 17 and a project using Jakarta Messaging with an Artemis Jakarta client compatible with the broker.

Example Maven dependency:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <artemis.version>2.33.0</artemis.version>
</properties>
<dependencies>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>${artemis.version}</version>
    </dependency>
</dependencies>
~~~

Choose an Artemis client version compatible with your actual broker/JDK. Do not hardcode credentials; provide the two environment variables `ARTEMIS_USER` and `ARTEMIS_PASSWORD` at runtime. The `2.33.0` value serves only as a concrete configuration example, not a claim that every system must use that version.

### 5.2. Complete Source Code

The following class has three modes:

- `send <count>`: one producer sends `seq=1..count` sequentially; commits each message individually for easy reconciliation.
- `work <workerName>`: consumer processes one message, prints sequence and delivery count, **commits**, and then receives the next message.
- `hold <workerName>`: consumer receives the first message but **does not commit**, waiting so an operator can force-stop it and observe redelivery to the standby.

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;

public final class ExclusiveOrderingLab {
    private static final String URL = "tcp://127.0.0.1:61616";
    private static final String QUEUE = "ordered.jobs";

    public static void main(String[] args) throws Exception {
        if (!validArgs(args)) {
            System.out.println("Usage: ExclusiveOrderingLab send <1..100>");
            System.out.println("       ExclusiveOrderingLab work <workerName>");
            System.out.println("       ExclusiveOrderingLab hold <workerName>");
            return;
        }

        String user = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");
        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(URL);

        // Each process/worker has its own JMSContext (connection + session).
        try (JMSContext ctx = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = ctx.createQueue(QUEUE);

            if ("send".equals(args[0])) {
                sendSequence(ctx, queue, Integer.parseInt(args[1]));
            } else {
                consume(ctx, queue, args[1], "hold".equals(args[0]));
            }
        }
    }

    private static void sendSequence(
            JMSContext ctx, Queue queue, int count) throws Exception {
        String runId = UUID.randomUUID().toString();

        var producer = ctx.createProducer()
            .setDeliveryMode(DeliveryMode.PERSISTENT);

        for (int seq = 1; seq <= count; seq++) {
            String eventId = runId + ":" + seq;
            TextMessage message = ctx.createTextMessage(
                "{\"eventId\":\"" + eventId
                + "\",\"seq\":" + seq + "}");

            message.setStringProperty("eventId", eventId);
            message.setStringProperty("runId", runId);
            message.setIntProperty("seq", seq);

            try {
                producer.send(queue, message);
                ctx.commit();
                System.out.printf(
                    "SEND run=%s seq=%d JMSMessageID=%s%n",
                    runId, seq, message.getJMSMessageID());
            } catch (Exception failure) {
                ctx.rollback();
                throw failure;
            }
        }
    }

    private static void consume(
            JMSContext ctx, Queue queue, String name, boolean hold)
            throws Exception {

        JMSConsumer consumer = ctx.createConsumer(queue);
        int idlePolls = 0;

        try {
            while (idlePolls < 30) {
                Message message = consumer.receive(1000);
                if (message == null) {
                    idlePolls++;
                    continue;
                }

                idlePolls = 0;

                try {
                    if (!(message instanceof TextMessage text)) {
                        throw new IllegalArgumentException(
                            "Lab supports TextMessage only");
                    }

                    String eventId =
                        text.getStringProperty("eventId");
                    int seq = text.getIntProperty("seq");
                    int deliveryCount =
                        message.propertyExists("JMSXDeliveryCount")
                            ? message.getIntProperty("JMSXDeliveryCount")
                            : -1;

                    System.out.printf(
                        "[%s] RECEIVE seq=%d id=%s "
                        + "redelivered=%s deliveryCount=%d%n",
                        name, seq, eventId,
                        message.getJMSRedelivered(),
                        deliveryCount
                    );

                    if (hold) {
                        System.out.println(
                            "[" + name + "] HOLD uncommitted, "
                            + "waiting for failover test");
                        Thread.sleep(120_000);
                        // If not force-stopped, release the message.
                        ctx.rollback();
                        return;
                    }

                    // Only simulates sequential side effects.
                    // Production needs DB transaction, version check,
                    // and idempotency key by eventId.
                    Thread.sleep(250);
                    ctx.commit();

                    System.out.printf(
                        "[%s] COMMITTED seq=%d id=%s%n",
                        name, seq, eventId);
                } catch (Exception failure) {
                    try {
                        ctx.rollback();
                    } catch (Exception rollbackError) {
                        failure.addSuppressed(rollbackError);
                    }
                    throw failure;
                }
            }
        } finally {
            consumer.close();
        }
        System.out.println("[" + name + "] Observation window ended.");
    }

    private static boolean validArgs(String[] args) {
        if (args.length != 2) return false;

        if ("send".equals(args[0])) {
            try {
                int count = Integer.parseInt(args[1]);
                return count >= 1 && count <= 100;
            } catch (NumberFormatException failure) {
                return false;
            }
        }
        return ("work".equals(args[0]) || "hold".equals(args[0]))
            && !args[1].isBlank();
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing variable " + key);
        }
        return value;
    }
}
~~~

**Details that make the lab verify the intended behavior accurately:**

1. Each worker is an **independent process or context**. Never share the same `JMSContext` across two threads.
2. The producer sends from **one session**, sequentially incrementing `seq` and calling `commit()` after each send. Thus, queue input has a clear reference baseline. Do not run another producer concurrently during this run.
3. Both workers create consumers on the **same queue `ordered.jobs`**; the application does **not** attach an exclusive option on the JMS destination. Exclusivity comes from broker config.
4. `work` processes and commits **on the same thread**, without dispatching jobs to a thread pool. At any given moment, the code has only one message actively executing business logic.
5. `hold` intentionally leaves a message uncommitted. Used to observe the standby being selected after the active dies; **never use in production**.
6. `JMSXDeliveryCount=-1` means the provider did not supply that property in the example or it could not be read; do not use it as a business identifier.

### 5.3. If You Want to Reduce Prefetch in the Test

The Artemis Core client has the `consumerWindowSize` (consumer credit/window) setting. During ordering and redelivery tests, you can evaluate setting a small window or 0 **according to your client/version** to limit how many messages are pre-buffered in the client.

**Do not assume setting window=0 suffices to guarantee absolute commit order.** With rollbacks, delayed redelivery, failover, or external application side effects, ordering must be enforced at the business layer. Changing the window can also reduce throughput; benchmark empirically before applying.

## 6. Lab A: Connecting Together, One Active and One Standby

### Procedure

1. Confirm queue `ordered.jobs` is **empty** and has `exclusive=true` in the broker.
2. Run `ExclusiveOrderingLab work A` in terminal A.
3. Run `ExclusiveOrderingLab work B` in terminal B **before the 30-second timeout expires**.
4. In terminal C, run `ExclusiveOrderingLab send 12`.
5. Watch A/B logs and queue counts in the console.

Expected outcome while both consumers stay continuously connected:

- **One** worker receives and commits the messages in the batch—for example, worker A receives seq 1 through 12. The other worker remains connected without receiving messages during that observation window.
- If the broker selects B instead of A, the result is **still valid**. Do not treat “A must be leader because it started first” as a hard requirement.
- The chosen worker's log may show `RECEIVE 1, COMMITTED 1, RECEIVE 2, COMMITTED 2...` because the code processes/commits sequentially. This is the result of **test data + one worker processing sequentially + no errors**, not an unconditional guarantee for every application using exclusive.
- Queue depth returns to 0 after all 12 messages commit; `JMSRedelivered` is typically false for initial deliveries.

| Observation | Normal Queue with Two Workers | Exclusive Queue with Two Workers |
|---|---|---|
| Who receives messages in a batch? | Possibly both A and B, competing for work | One consumer chosen at a time |
| Completion order between A/B | Can invert | No completion competition between two consumers on the same queue while active is stable |
| When active leaves | Remaining consumer can receive new messages | Standby is selected by the broker to continue receiving |
| Total throughput | Can utilize both | Bounded by the single chosen consumer |

During the lab, do not run a third consumer, a queue browser with side effects, or a live service also consuming `ordered.jobs`. Otherwise, results no longer reflect the two-worker test.

## 7. Lab B: Failover While Active Holds an Uncommitted Message

This experiment illustrates the most critical boundary of exclusivity: **failover can cause redelivery**.

### Setup and Steps

1. Clear the lab queue (only if it holds no data that must be kept), start the broker, and confirm `exclusive=true`.
2. Run `ExclusiveOrderingLab hold A`. Worker A will receive the first message without committing.
3. Run `ExclusiveOrderingLab work B`. Worker B connects as standby.
4. Run `ExclusiveOrderingLab send 1`; wait for `[A] HOLD uncommitted` to confirm A received the message.
5. **In an isolated lab environment**, force-stop process A before the 120-second sleep finishes. For instance, Linux/macOS can use `kill -9 <PID>` **strictly on A's PID**; Windows can use the corresponding force-termination tool. Never use this action on the broker or production processes.
6. Observe B: after the broker detects A's disconnect, B can receive the uncommitted message via redelivery. Record `eventId`, `JMSRedelivered`, `JMSXDeliveryCount`, and B's commit log.
7. Confirm the queue returns to 0 after B commits; if not, check connection timeout, redelivery delay, broker policy, in-flight state, and any other consumers.

Illustrative log **might** look like this:

~~~text
[A] RECEIVE seq=1 id=<run-id>:1 redelivered=false deliveryCount=1
[A] HOLD uncommitted, waiting for failover test

# Process A is force-stopped; broker detects disconnect.

[B] RECEIVE seq=1 id=<run-id>:1 redelivered=true deliveryCount=2
[B] COMMITTED seq=1 id=<run-id>:1
~~~

**Do not hardcode `deliveryCount=2` or a fixed takeover time** as mandatory criteria across all providers/versions; check the actual counters. The core condition to verify is that **an uncommitted message is not treated as completed** and the standby consumer can take over after the active disconnects.

### Why Does This Test Not Prove Strict FIFO in All Cases?

When a queue contains seq 1, 2, 3... and seq 1 is in-flight, retries/redelivery delays, failover, or pre-buffered messages can produce an observed order different from the emission order. **Exclusivity constrains where delivery happens; it does not automatically form an atomic transaction spanning consumer A's DB and the JMS broker.**

To evaluate rigorously, repeat the test with `send 10`, kill the active after observing a specific uncommitted seq, and record both **receive order and commit order** at the standby. This is a failure-mode test, not a claim that the broker always reorders. Use `eventId`/sequence to detect loss, duplication, or inversion rather than relying on worker names.

### Another Risk: The Active Is Not Completely Dead

If a JVM pauses for a long time, loses its broker connection, and the broker promotes the standby, the old instance may **still be executing side effects outside JMS** while the standby receives the redelivered message. Thus, an exclusive queue is **not a distributed lock/fencing token** for a DB, inventory API, or payment gateway. If side effects must be strictly exclusive, add fencing leases or conditional state updates at the target system.

## 8. Protecting Business Order with Sequence and Idempotency

When the requirement is **“seq n+1 must only be applied after seq n”**, enabling exclusive alone is insufficient. Have messages carry:

~~~json
{
  "eventId": "order-42:103",
  "aggregateId": "order-42",
  "sequence": 103,
  "operation": "ReserveStock"
}
~~~

The DB should store `last_applied_sequence` **per aggregate** and process within a transaction:

~~~sql
BEGIN;

-- Must lock the aggregate's state record within the transaction,
-- or use an equivalent version/CAS mechanism.
SELECT last_applied_sequence
FROM aggregate_state
WHERE aggregate_id = 'order-42'
FOR UPDATE;

-- Application pseudocode:
-- If sequence == last_applied_sequence + 1: apply side effect.
-- If sequence <= last_applied_sequence: duplicate/stale, do not re-apply.
-- If sequence > last_applied_sequence + 1: prior event missing;
--     defer/rollback/quarantine in a controlled way, DO NOT skip ahead.

UPDATE aggregate_state
SET last_applied_sequence = 103
WHERE aggregate_id = 'order-42';

INSERT INTO processed_messages(consumer_name, event_id)
VALUES ('stock-worker', 'order-42:103');

COMMIT;
~~~

This is a **transaction outline**: the sequence check branch must run in business code **before** the two write statements and use appropriate conditions/locks. The `processed_messages` table needs a unique constraint on `(consumer_name, event_id)`. In real environments, `aggregate_state` must initialize sequences consistently with the producer, and business side effects must also reside inside the same DB transaction if protected by sequence.

Only after the DB commits successfully does the consumer call `JMSContext.commit()`. If the JMS commit fails, redelivery encounters the same `eventId` or old sequence, recognizes the duplicate, **skips re-applying the side effect**, and commits/ACKs JMS. If a gap (e.g., seq 105 without 104) occurs, rolling back infinitely can create a poison loop; use timeouts, retry budgets, separate storage for out-of-order events, and alerts when gaps cannot self-heal.

For HTTP/API side effects that cannot participate in a DB transaction, use downstream idempotency keys/fencing or a separate outbox. An exclusive queue by itself does not turn multiple systems into one unified transaction.

## 9. When Should Exclusive Not Be Enabled?

Exclusive fits when **an entire queue** genuinely depends on a single processing order and one worker's throughput meets the load.

Conversely, do not turn it on merely “to be safe” if:

- The system has many **independent** accounts/orders that can be processed concurrently by key.
- Per-message processing time is very long, so one poison message can block everything in the queue.
- Producer rate exceeds a single worker's rate, causing backlog to grow steadily.
- Outputs only need idempotency, with no global-ordering requirement.
- You want active/active consumption to utilize multiple CPUs without a single total-ordering bottleneck.

For example, a producer emits 500 messages/second, and one worker processes 300 messages/second. Because an exclusive queue has only one active worker, backlog grows by roughly **200 messages/second** during that period. Three standby consumers still will not raise throughput to 900 messages/second. If that rate persists for 60 seconds, backlog grows by roughly **12,000 messages**, excluding message size and traffic from other systems.

When hitting this bottleneck, consider **partitioning by `aggregateId`** or message grouping so each independent entity retains its own ordering, rather than sacrificing all throughput for one exclusive queue. Decisions should rest on real business requirements: **global FIFO** is generally far costlier than **per-key ordering**.

## 10. Diagnosing Misconfigurations and Failure Modes

| Symptom | Cause to Check | Verification Direction |
|---|---|---|
| Both workers continuously receive messages simultaneously | Artemis queue lacks exclusive enabled, connected to two different queues, or config not loaded | Inspect actual queue in broker management: address, name, routing, exclusive |
| Worker B cannot register a consumer | Queue has `max-consumers=1`, or permissions error | Distinguish consumer limit from exclusive; check roles |
| Classic C1 still shares load with C2 | `consumer.exclusive=true` not on actual consumer destination, or affected by another client/version | Check queue options, client library, and Classic broker in use |
| Business commit order inverts despite exclusive | Parallel processing inside one callback, redelivery, multi-threaded producers, priority/scheduling | Log send/enqueue/receive/commit sequences and `eventId` |
| Standby does not take over immediately | Broker hasn't detected disconnect yet, in-flight/rollback/redelivery delay active | Inspect heartbeat/TTL, connection state, retry config |
| Same `eventId` processed twice after failover | DB committed before JMS ACK, old active still running, or redelivery | Unique constraints, fencing, and idempotency |
| One poison message blocks the whole queue | Exclusive allows only one active worker and retries hold up the queue | DLQ/rollback/backoff, poison message classification |
| Queue keeps growing despite adding consumers | Standbys do not increase processing capacity | Optimize active worker or partition by key |
| Event 11 commits before 10 | Reordering from failover/prefetch/scheduled/redelivery, or producer does not serialize sends | Enforce sequence/version in consumer DB |
| Classic config has no effect on Artemis | `consumer.exclusive=true` is not Artemis exclusive queue syntax | Configure `exclusive="true"` on the broker queue |

### Minimum Observability

To prove exclusive is working, capture these metrics:

- **Queue/address** name, routing type, exclusive attribute, and connected consumer count.
- Which worker is currently receiving messages, active duration, and takeover time on failover.
- Counters for ready, delivering, acknowledged, redelivered, and DLQ messages.
- Per business operation: `eventId`, `aggregateId`, `sequence`, `workerId`, and **DB commit / JMS commit** timestamps.
- Enqueue/dequeue rates, queue age, and gap/duplicate counts when the consumer checks versions.

Do not log sensitive full payloads or passwords just to verify ordering.

## 11. Self-Assessment Exercises

1. Two workers consume an Artemis queue. Is adding `max-consumers=1` equivalent to enabling `exclusive=true`? Explain the difference when the primary worker dies.
2. An exclusive queue receives seq 1, 2, 3 from one producer. The active worker dispatches each message to three DB-processing threads. Why can 3 still commit before 1?
3. Does Classic's exclusive trigger sit on the producer, the consumer, or Artemis queue configuration? Write concrete examples for both brokers.
4. In the `hold A` test, when A is killed before commit, which message can B receive via redelivery? May you assume A's DB side effect definitely did not run?
5. If serialization is needed per `accountId` while accounts are independent, would you choose a queue-wide exclusive queue, message grouping, or partitioning? Why?
6. Why are `JMSRedelivered=true` or `JMSXDeliveryCount>1` insufficient to prevent double-charging during consumer failover?
7. An exclusive queue's backlog grows by 200 messages/second. Why won't adding 5 standby consumers solve throughput?
8. The DB already has `last_applied_sequence=103`. The consumer receives seq 102, 104, and 106—how should each case be handled?
9. If producers P1 and P2 send to the same queue concurrently, does exclusive guarantee business order by emission timestamp across the two machines? What additional design is needed?
10. Why must an exclusive queue not be used as a distributed lock for an inventory API that does not support fencing?

**Answer guidelines:** (1) no, `max-consumers` rejects connected standbys; (2) delivery exclusivity does not serialize three threads; (3) Classic in consumer destination option, Artemis on queue; (4) unACKed messages are eligible for redelivery, DB may already have updated; (5) per-key grouping/partitioning; (6) idempotency in the target system is required; (7) only one is active; (8) 102 duplicate/stale, 104 next, 106 gap; (9) no, a sequence/logical ordering contract is required; (10) old active may still execute side effects after losing delivery ownership.

## 12. Takeaways

**ActiveMQ Classic exclusive consumer** selects a single priority consumer to receive messages via **client-side** configuration. **ActiveMQ Artemis exclusive queue** places the exclusive attribute on the **broker-side queue**, allowing one active consumer and multiple connected standbys; do not confuse it with `max-consumers=1`.

Both prevent multiple consumers from concurrently completing messages from the same queue under steady conditions, yet **neither automatically guarantees strict FIFO under all failures, solves multiple producers, or grants business exactly-once**. When true sequentiality is needed, combine *one sequential worker → ACK/commit at the right boundary → sequence/version + idempotency in the target system → failover/redelivery testing*.

**Version-verification references:** [ActiveMQ Classic — Exclusive Consumer](https://activemq.apache.org/components/classic/documentation/exclusive-consumer) and [ActiveMQ Artemis — Exclusive Queues](https://artemis.apache.org/components/artemis/documentation/latest/exclusive-queues.html). When deploying, verify the exact broker/client/version and actual management configuration before relying on provider-specific attributes.
