# Ordering Guarantee Scope with One Producer, One Session, and One Consumer

> **Chapter:** Ordering and Timing  
> **Scope:** ActiveMQ Classic and ActiveMQ Artemis via Java JMS. This lesson examines only **a single producer sending sequentially to a single destination, a single JMS Session, and a single consumer receiving sequentially**; from there, it determines precisely when FIFO can be expected and which boundaries must not be generalized.

## 1. Question: If M1, M2, M3 are sent, will the consumer receive exactly M1 → M2 → M3?

Consider an order status update system:

```text
Order O-100:
  M1 = CREATED
  M2 = PAID
  M3 = SHIPPED
```

The producer sends the three messages in the order above. The consumer must process `CREATED` before `PAID` and `PAID` before `SHIPPED`; if the order is reversed, the projection may produce an invalid state.

In a **simple, controlled** scenario—one producer sending sequentially through one `Session` to the **same queue**, **one consumer** receiving and processing sequentially within one `Session`, messages having the **same priority**, no delay/expiration, no rollback/redelivery, and no other publishing source—you can **expect FIFO order upon receipt**:

```mermaid
sequenceDiagram
    participant P as Producer
    participant S as Single JMS Session
    participant B as Broker Queue
    participant C as Single Consumer
    P->>S: send(M1)
    S->>B: M1
    P->>S: send(M2)
    S->>B: M2
    P->>S: send(M3)
    S->>B: M3
    B->>C: receive M1
    C-->>B: ACK M1
    B->>C: receive M2
    C-->>B: ACK M2
    B->>C: receive M3
    C-->>B: ACK M3
```

**Do not turn the expectation above into a claim that “JMS guarantees every message is always processed in order.”** JMS allows factors such as priority, multiple producers/consumers, and redelivery to affect ordering. Furthermore, **receiving in order** and **completing business changes in order** are two different problems.

### Lesson Objectives

After this lesson, you must be able to:

1. Identify the **scope** of ordering at the producer, `Session`, destination, consumer, and business handler.
2. Establish a sufficiently clear set of conditions to test **M1 → M2 → M3** on a queue.
3. Understand why a single `Session` must not be used concurrently by multiple threads.
4. Distinguish the timing of `send()`, enqueue/commit, `receive()`, ACK, and business completion.
5. Accurately identify which cases break or weaken the FIFO expectation.
6. Write a Java test that records sequence numbers to **verify**, rather than guessing based on timestamps.

## 2. Four Ordering Layers That Must Be Separated

| Layer | Observed Event Sequence | What Is Being Preserved? | What Is Not Guaranteed |
|---|---|---|---|
| **Send call order** | `send(M1)` → `send(M2)` → `send(M3)` | The application calls the API in a sequential stream | Does not prove every message was accepted by the broker or that the transaction committed |
| **Destination ingress order** | Queue receives M1, M2, M3 | Messages were routed/enqueued under provider conditions | No global order across queues, other producers, or independent transactions |
| **Receive order** | `receive()` returns M1, then M2, then M3 | A single consumer observes messages in delivery sequence | Does not prove the business action has completed |
| **Business completion order** | DB updates M1, then M2, then M3 | Application executes and commits sequentially per domain rules | Does not automatically come from the broker when handlers run asynchronously or retry |

The three moments `send()`, `receive()`, and `business data commit` can be very far apart.

### 2.1. Where Does Send Order Reside?

Suppose:

```java
producer.send(m1);
producer.send(m2);
producer.send(m3);
```

If this is the **same producer, same Session, single execution thread**, the programmatic calls have a clear order. Conversely, creating three `CompletableFuture` instances that concurrently call `send()` on the same JMS `Session` is **not** a valid way to obtain an ordered sending stream: methods on a single JMS Session are generally not designed to be used concurrently from multiple threads.

A single `Connection` may contain multiple `Session`s. However, **one Connection is not a single ordering stream** for all Sessions.

### 2.2. Queue Ordering Is Scoped to the Destination

Queue `orders.command` and queue `orders.audit` have two independent distribution streams. The fact that M1 enters the command queue before M2 enters the audit queue does **not** mean the command consumer will process M1 before the audit consumer processes M2.

With a topic, each subscription has its own backlog and delivery stream. Two subscriptions may both receive M1/M2 yet differ in processing speed and timing; do not compare completion order across them as a single total order.

### 2.3. Sequential Receipt Does Not Automatically Mean Sequential Completion

A synchronous loop:

```java
Message m1 = consumer.receive(5000);
processAndCommit(m1);

Message m2 = consumer.receive(5000);
processAndCommit(m2);
```

has a business order that is easier to reason about than a case where messages are received quickly and each is handed off to an asynchronous task:

```text
receive M1 -> submit worker A (runs 500 ms)
receive M2 -> submit worker B (runs 20 ms)

M2 may complete before M1,
even though the consumer received M1 then M2.
```

If the application ACKs the message right after merely **submitting the task**, the message may be considered processed before its side effect completes. That is a processing-model issue, not evidence that the queue received messages out of order.

## 3. Assumption Set for Verifying FIFO in a Narrow Scope

The test must satisfy **all** of the following conditions simultaneously:

| Condition | Test Setup | Why It Is Needed |
|---|---|---|
| One logical producer | One `MessageProducer`, calling `send()` sequentially on a single thread | Avoids send-order contention from multiple sources |
| One `Session` | Both the demo producer and consumer use the same session, not shared across threads | Provides one sequential, easily observable JMS context |
| One queue | All messages are sent to the **same destination** | Avoids inferring order across queues/topics |
| One consumer | Only one `MessageConsumer` for the test queue | No other consumer receives or processes in parallel |
| Same priority | All have priority `4` | Prevents the broker from prioritizing newer messages with higher priority |
| No TTL/delay | `timeToLive=0`, no scheduled-delivery properties set | Prevents messages from expiring or not yet being eligible for receipt |
| No rollback/recover | Handler does not intentionally request redelivery | Prevents redeliveries from interleaving into the observed stream |
| No old backlog | A unique queue for each run | Avoids mixing messages outside the test sequence |
| No failover during the test | Stable broker and connection | Excludes delivery changes during connection/broker failures |
| Sequential ACK | Receive and verify M_i before ACKing, then receive M_(i+1) | Clear message processing boundaries |

These conditions are **not a guarantee formula for every configuration and every version**. They form a reasonable operational verification scope for a JMS queue on ActiveMQ Classic/Artemis. If strict guarantees are required in business logic, you must still add business sequence/versioning, idempotency, and failure testing.

### 3.1. Things That Are Not Sufficient to Conclude Ordering

- `JMSMessageID` is a message identifier, **not** a business sequence number comparable to determine FIFO.
- `JMSTimestamp` is not a global ordering clock across producer, broker, and consumer.
- Identical `JMSPriority=4` removes one source of reordering, but does not by itself resolve redelivery and concurrency.
- `PERSISTENT` relates to storage durability by delivery mode, **not “enabling FIFO”**.
- Decreasing queue size does not prove handlers commit data in order.

To verify correct ordering, send an **application-assigned** `sequence` or `aggregateVersion`. That is observable data independent of provider metadata.

## 4. What Does One Session Mean for Producer and Consumer?

### 4.1. Session Is a Sequential Processing Context

A JMS `Session` is a single-threaded context for producers, consumers, listeners, transactions, and acknowledgments. In a simple program, calling:

```java
Session session = connection.createSession(
        false, Session.CLIENT_ACKNOWLEDGE);
MessageProducer producer = session.createProducer(queue);
MessageConsumer consumer = session.createConsumer(queue);
```

And then using the **same thread** to send the entire sequence before calling `receive()` one by one ensures there is no multi-threaded contention on Session operations.

In an asynchronous listener application, the JMS provider dispatches `onMessage()` callbacks for a Session according to the Session's sequential semantics. However, if the handler offloads work to a thread pool and returns from the callback early, the **business commit order** may differ from the callback order. Do not arbitrarily invoke `acknowledge()` or Session operations from multiple threads simultaneously.

### 4.2. One Producer Does Not Mean One Session for the Entire Application

Two producers may use **two different Sessions**. In that case, even when sending to the same queue, you must not assume a global order across calls on two threads or two machines. Even if producer A's log timestamp is “earlier,” the time the broker receives and enqueues depends on network and execution scheduling.

Similarly, a single consumer object placed in a service may be replaced by multiple consumers/Sessions when scaling out, at which point the “single consumer” condition of this lesson no longer holds.

## 5. Java JMS Practice: Measuring Order with a Sequence Number

This is a demo with **one Connection, one Session, one producer, one consumer**. The producer sends `M1..M10` to a dedicated queue, all with the same priority, delivery mode, and TTL; the consumer reads synchronously and checks each sequence number before ACKing.

### 5.1. Preparation

Use the ActiveMQ Classic 5.x JMS client over **OpenWire**:

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>5.18.5</version>
</dependency>
```

The types are `javax.jms`. It can run against ActiveMQ Classic, or Artemis with an OpenWire acceptor and permissions to create/write/read queues. The example broker listens on `tcp://localhost:61616`; if different, pass the URL via the command line. The dependency version is illustrative only; choose the version approved by your project.

### 5.2. Complete Program

Create `OrderingScopeDemo.java`:

```java
import java.util.UUID;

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

public final class OrderingScopeDemo {
    private static final int MESSAGE_COUNT = 10;
    private static final int SAME_PRIORITY = 4;

    public static void main(String[] args) throws JMSException {
        String brokerUrl = args.length > 0
                ? args[0]
                : "tcp://localhost:61616";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        String user = System.getenv("BROKER_USER");
        String pass = System.getenv("BROKER_PASSWORD");

        Connection connection =
                user == null || user.isEmpty()
                        ? factory.createConnection()
                        : factory.createConnection(user, pass);

        try {
            // Exactly one Session, not used concurrently across multiple threads.
            Session session = connection.createSession(
                    false, Session.CLIENT_ACKNOWLEDGE);

            try {
                String queueName =
                        "demo.ordering." + UUID.randomUUID();
                Queue queue = session.createQueue(queueName);

                MessageProducer producer = session.createProducer(queue);
                MessageConsumer consumer = session.createConsumer(queue);

                try {
                    String producerId = UUID.randomUUID().toString();

                    // Send sequentially via the same producer, same Session.
                    for (int seq = 1; seq <= MESSAGE_COUNT; seq++) {
                        TextMessage message =
                                session.createTextMessage("M" + seq);
                        message.setStringProperty(
                                "producerId", producerId);
                        message.setIntProperty("sequence", seq);
                        message.setStringProperty(
                                "eventId", producerId + "-" + seq);

                        // Same delivery mode, priority, TTL = 0 (no expiration).
                        producer.send(
                                message,
                                DeliveryMode.PERSISTENT,
                                SAME_PRIORITY,
                                0L);

                        System.out.printf(
                                "SEND sequence=%d id=%s%n",
                                seq, message.getJMSMessageID());
                    }

                    connection.start();

                    // Only after receiving/validating/ACKing one message
                    // do we call receive() for the next message.
                    for (int expected = 1;
                         expected <= MESSAGE_COUNT;
                         expected++) {

                        Message received = consumer.receive(10_000L);

                        if (!(received instanceof TextMessage)) {
                            throw new IllegalStateException(
                                    "Expected TextMessage at " + expected);
                        }

                        int actual =
                                received.getIntProperty("sequence");
                        String text =
                                ((TextMessage) received).getText();

                        System.out.printf(
                                "RECEIVE expected=%d actual=%d body=%s "
                                + "priority=%d redelivered=%s%n",
                                expected,
                                actual,
                                text,
                                received.getJMSPriority(),
                                received.getJMSRedelivered());

                        if (actual != expected) {
                            // Do not ACK an unexpected message.
                            throw new IllegalStateException(
                                    "Out of order: expected=" + expected
                                    + ", actual=" + actual);
                        }

                        // CLIENT_ACKNOWLEDGE applies per Session.
                        // Here only 1 new message has been consumed
                        // since the previous ACK, so the boundary remains easy to verify.
                        received.acknowledge();
                    }

                    Message extra = consumer.receive(1_000L);
                    if (extra != null) {
                        throw new IllegalStateException(
                                "Unexpected extra message: "
                                + extra.getJMSMessageID());
                    }

                    System.out.println(
                            "PASS: received 1..10 in order");
                } finally {
                    try {
                        consumer.close();
                    } finally {
                        producer.close();
                    }
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

**Why does the demo use `CLIENT_ACKNOWLEDGE`?** The goal is not to compare all ACK modes, but to show the receive and acknowledgment steps occurring sequentially. `CLIENT_ACKNOWLEDGE` in principle ACKs **all messages consumed in the same session** up to the time of the call; because the demo fetches just one new message and ACKs immediately, we get an intuitive boundary.

You could also create a transacted session and call `commit()` after each receive; the difference is that the producer must `commit()` the sends before starting to receive (see Section 6).

### 5.3. Expected Output and Interpretation

Condensed example:

```text
SEND sequence=1 id=ID:...
SEND sequence=2 id=ID:...
...
SEND sequence=10 id=ID:...
RECEIVE expected=1 actual=1 body=M1 priority=4 redelivered=false
RECEIVE expected=2 actual=2 body=M2 priority=4 redelivered=false
...
RECEIVE expected=10 actual=10 body=M10 priority=4 redelivered=false
PASS: received 1..10 in order
```

**A single PASS does not prove unconditional FIFO.** It confirms ordering under **one topology, one run, and one set of conditions**. Test thousands of times, vary payload sizes and broker/versions, and then use the negative tests at the end of this lesson to understand the boundaries.

### 5.4. Test Details That Prevent False Conclusions

- The queue has a unique UUID, avoiding backlog from previous runs. The queue resource may still exist on the broker after the demo; clean it up with administration tools when appropriate.
- `connection.start()` is only needed before the receive step; the producer can send before starting delivery to the consumer.
- One Session is used sequentially on one thread, with no `ExecutorService` sending or ACKing in parallel.
- Messages share the same priority and TTL 0; no scheduled delivery or selector is set.
- Message IDs are printed only for reconciliation; the ordering verification uses the **`sequence` property**.
- There is no real DB handler: the demo verifies **delivery order**, and does not prove multiple data transactions will commit in the right order if application code changes.

## 6. If Using a Transacted Session, How Do Ordering and Visibility Change?

In a transacted session, sending and receiving are bound to `Session.commit()` and `Session.rollback()`. The most important difference from the test above is that **uncommitted sent messages are not considered to have completed the send transaction**.

```java
// Illustrative snippet, assuming connection has already been created.
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
Queue queue = session.createQueue("demo.ordering.tx");
MessageProducer producer = session.createProducer(queue);
MessageConsumer consumer = session.createConsumer(queue);

for (int seq = 1; seq <= 3; seq++) {
    TextMessage m = session.createTextMessage("M" + seq);
    m.setIntProperty("sequence", seq);
    producer.send(m, DeliveryMode.PERSISTENT, 4, 0L);
}

// With a transacted Session: commit the sends before receiving.
session.commit();

connection.start();

for (int expected = 1; expected <= 3; expected++) {
    Message m = consumer.receive(5000L);
    if (m == null || m.getIntProperty("sequence") != expected) {
        session.rollback();
        throw new IllegalStateException("Missing or reordered message");
    }

    processBusinessData(m); // Illustrative application method.
    session.commit();        // Commit this receive.
}
```

**Note:** The snippet above is an API example, not a standalone runnable program—`processBusinessData` needs to be implemented. If business data lives in a separate database, `session.commit()` **does not automatically commit the database transaction**. If the handler fails and calls `rollback()`, the message may be redelivered according to broker policy; at that point, ordering measurement must distinguish the initial receipt from redeliveries.

### 6.1. Committing Multiple Messages in One Transaction

A producer can send `M1,M2,M3` and then call `commit()` once. This creates a **visibility/atomicity boundary** for the send transaction: uncommitted sends should not be treated as successfully published messages. However, **transaction atomicity does not equate to a “system-wide ordering lock”** when multiple producers/sessions send to the same destination.

### 6.2. Redelivery Can Make the Receive History Differ from the Original Send Sequence

Example:

```text
Producer send:       M1  M2  M3
Consumer receives:   M1  M2
Consumer rollback M2
Broker:              retry M2 (possibly with delay)
Consumer receives:   M3, then M2  (depending on broker/policy/topology)
```

In the scenario above, `M2` was not completed and is redelivered. Seeing `M3` before the redelivery of `M2` **does not refute** the order of the initial send sequence; it is a change caused by the retry policy.

If business logic requires that version 3 must never be applied before version 2, do not rely solely on the fact that the broker initially delivered version 2 earlier. Check the **expected version** in application data.

## 7. Factors That Break or Limit Ordering Expectations

### 7.1. Different Priorities

Producer sends:

```java
producer.send(m1, DeliveryMode.PERSISTENT, 4, 0L);
producer.send(m2, DeliveryMode.PERSISTENT, 9, 0L);
```

If both messages are waiting to be selected from the queue, the broker may prioritize `m2` (priority 9) ahead of `m1` (priority 4). Actual ordering also depends on when messages have been dispatched/prefetched, priority policy, and broker configuration.

Therefore, **a priority test will not always reproduce reordering**: if `m1` has already been pushed to the client before `m2` arrives, you may still see m1 first. That is why enqueue/dispatch conditions must be described when writing tests.

### 7.2. Scheduled Delivery or Message Delay

A message `M1` is scheduled for delivery after 30 seconds, while `M2` is sent later but for immediate delivery:

```text
t=0s:  send M1 (scheduled for t=30s)
t=1s:  send M2 (ready immediately)
t=2s:  consumer receives M2
t=30s: M1 becomes eligible
```

Here, **delivery eligibility order** differs from send-call order. Scheduling properties may be Classic- or Artemis-specific extensions; do not use one broker's syntax on the other without checking.

### 7.3. Expiration

If M2 expires before delivery, the consumer may observe `M1, M3`. This is **a gap in the sequence**, not necessarily M3 being delivered “ahead of” M2. You must distinguish:

- **Gap:** a sequence number is missing due to expiry, filtering, dropping, or destination forwarding.
- **Reorder:** observing a higher sequence before a lower sequence that is still eligible for receipt.
- **Duplicate:** receiving the same sequence multiple times due to redelivery or duplicate producer sends.

All three require different handling in business logic.

### 7.4. Selector

If a consumer sets a selector to receive only `eventType='PAID'`, non-matching `CREATED` or `SHIPPED` messages **will not appear** at that consumer. You cannot use the logs of a filtered consumer to conclude it received the full sequence.

### 7.5. Prefetch / Consumer Buffer

ActiveMQ Classic has prefetch; Artemis has a consumer credit/window mechanism. Several messages may already be dispatched by the broker into the **client buffer** before the application calls `receive()`.

**Prefetch by itself does not necessarily reorder within a single consumer**; it makes interpreting “where a message currently is” harder and has an impact when there are multiple consumers, rollbacks, or reconnects.

A test with prefetch=1 can simplify the count of in-flight messages, but must not be used as a **global ordering guarantee**; and if an application wants to receive multiple messages before ACKing, a prefetch that is too small can block it.

### 7.6. Multiple Producers or Multiple Consumers

```mermaid
flowchart LR
    P1["Producer A"] --> Q["Queue orders"]
    P2["Producer B"] --> Q
    Q --> C1["Consumer X"]
    Q --> C2["Consumer Y"]
```

- With **two producers**, each producer has its own local order. The broker does not receive a “global order” invented by the application without a shared sequence generator/coordinator.
- With **two consumers**, the broker may dispatch M1 to X and M2 to Y. X takes 500 ms, Y takes 20 ms: M2 **completes before M1**.
- With a topic having multiple subscriptions, each subscription has its own backlog and ACKs. Completion order across subscriptions is not a single shared sequence.

This is why the condition **one producer, one Session, one consumer** must not be omitted from a conclusion about FIFO.

### 7.7. Recover, Rollback, Broker Failover

`Session.recover()`, `Session.rollback()`, and connection failures can lead to redelivery. Redeliveries can interact with prefetch, retry delays, and other consumers. If a producer does not receive a send result and republishes the event with a new `JMSMessageID`, the consumer may even observe a **business duplicate**.

With failover, always verify:

- whether the business `eventId` remains stable across retries;
- whether `sequence` is assigned **before publishing**;
- whether the handler is idempotent;
- whether after reconnect the system detects duplicates/gaps/out-of-order events.

## 8. Business Ordering: When Is Broker FIFO Not Enough?

Suppose two events for the same order:

```json
{"orderId":"O-100","version":2,"state":"PAID"}
{"orderId":"O-100","version":3,"state":"SHIPPED"}
```

Even if the broker received version 2 before version 3 in the normal flow, a retry of version 2 or consumer scale-out can still cause version 3 to reach a handler while version 2 has not committed yet.

### 8.1. Protecting with Versioning in the Database

Example table:

```sql
CREATE TABLE order_projection (
    order_id VARCHAR(64) PRIMARY KEY,
    version BIGINT NOT NULL,
    state VARCHAR(32) NOT NULL
);
```

For an event with version `nextVersion`, one optimistic concurrency control approach:

```sql
UPDATE order_projection
SET state = ?, version = ?
WHERE order_id = ?
  AND version = ?;
```

For version 3 event, pass `newVersion=3` and `expectedVersion=2`. If the update returns 0 rows, you must **distinguish**:

- current version is already >= 3: the event may already be processed/duplicate or stale; inspect business `eventId`/version to decide;
- current version = 1: there is still a **gap** for version 2; need to wait, buffer, or retry in a controlled manner;
- order does not exist yet: the order-creation event has not been applied yet; handle per the corresponding workflow.

Do not interpret every `UPDATE 0 rows` as a benign duplicate and ACK-skip it, because a required event may be missing.

### 8.2. Choosing the Guarantee Level That Fits the Problem

| Business Requirement | Appropriate Design |
|---|---|
| A standalone job, independent of previous jobs | Queue, multiple consumers; no global order needed |
| A single consumer processing one message stream one by one | One Session/consumer, synchronous, same priority, FIFO testing |
| Ordering **per orderId** when scaling multiple workers | Message grouping/partitioning by orderId, plus version checks |
| Never double-add or write duplicate side effects | Idempotency/inbox or unique key in business data |
| Prevent newer versions from overtaking older versions | Expected-version update, gap detection, and retry/buffer policy |
| Multiple services receiving the same event | Independent subscriptions; do not assume cross-service commit order |

Both ActiveMQ Classic and Artemis have **message grouping** capabilities (typically using `JMSXGroupID` in JMS). Grouping helps messages in the same group stick to one consumer during stable periods, but **does not turn every retry/failover failure into an exactly-once or global-order guarantee**. Reassignment configuration/conditions must be tested per broker version.

## 9. Test Matrix Needed in a Project

| Test Case | Setup | What to Observe |
|---|---|---|
| **Baseline FIFO** | 1 producer, 1 Session, 1 consumer, same priority, dedicated queue | Receive sequence `1..N` |
| Synchronous consumer | Finish processing M_i before receiving M_(i+1) | Business completion in `1..N` |
| Transacted producer | Send M1..M3 then commit, then receive | Messages appear after commit; check receive order |
| Different priorities | M1 priority 4, M2 priority 9 | Broker may prioritize M2; do not assert guaranteed reordering |
| Scheduled delivery | M1 delayed 30s, M2 ready immediately | May see M2 before M1 |
| Expiration | Short TTL on M2, consumer receives late | Detect gap; do not misclassify as reorder |
| Rollback/redelivery | Consumer receives M2 then rolls back | Track attempt count and redelivery position; do not assume old FIFO |
| Two consumers | One slow worker, one fast worker | Receive/business commit may no longer have total order |
| Two producers | Both sending to queue, each producer with its own sequence | No total order by send-call time across two machines |
| Failover | Restart/network drop at send/ACK boundary | Detect duplicates, gaps, and handle idempotently |
| Message group | Each `orderId` is one group | Measure ordering **per key**, including after consumer death/reassignment |

### 9.1. Proper Logging to Distinguish Failures

Instead of logging only “Received OrderPaid”, log:

```text
broker=activemq-test
destination=orders.commands
producerId=producer-01
eventId=evt-1002
aggregateId=O-100
sequence=2
jmsMessageId=ID:...
jmsPriority=4
jmsRedelivered=false
jmsDeliveryCount=1
consumerId=orders-worker-01
phase=RECEIVED|DB_COMMITTED|ACKED
```

This is a **log template**; not all providers supply `JMSXDeliveryCount` in all situations. Use `eventId` to identify duplicates, `sequence` to detect reordering/gaps, and `phase` to know whether **receipt** or **business commit** took place.

A simple check on the logs of **one aggregate**:

```text
lastCommittedVersion = 1
incoming version = 2 -> valid, commit -> last = 2
incoming version = 4 -> GAP: missing version 3
incoming version = 2 -> DUPLICATE or stale event, must reconcile eventId
incoming version = 3 -> cannot conclude from receive order alone
```

Never use `JMSTimestamp` in place of `aggregateVersion` to detect gaps.

## 10. Common Misconceptions

**“One producer means ordering is always preserved.”** Not enough: you must also consider same Session, destination, priority, scheduling, and retry state. Calling a producer concurrently from multiple threads through a shared Session is also a flawed design.

**“One Connection guarantees ordering for all Sessions.”** Incorrect. Each Session has its own operating context; messages from independent Sessions do not have global order just because they share the same socket/Connection.

**“If one consumer receives M1 before M2, the DB always commits M1 before M2.”** Incorrect if the handler processes in parallel or completes asynchronously.

**“Prefetch=1 turns on FIFO.”** Incorrect. Prefetch mainly controls the volume of unACKed deliveries at the client; it does not fix multiple producers, retries, priorities, or parallel DB writes.

**“You can sort by JMSMessageID to recover ordering.”** There is no portable JMS contract that allows interpreting message IDs as business order.

**“The broker guarantees correct ordering so events don't need a version.”** For version-dependent domains, there must be mechanisms to detect gaps/duplicates/reordering during scaling or failure recovery.

## 11. Self-Check Questions

1. State the exact conditions under which a consumer can expect to receive M1 → M2 → M3 with one producer and one Session.
2. Why does `producer.send(M1)` before `producer.send(M2)` not automatically prove the database committed M1's side effects before M2's?
3. Does converting a sequential producer into three threads sharing a single `Session` safely increase throughput? Why?
4. M1 has priority 4, M2 has priority 9. Can you guarantee the consumer always receives M1 first? Can you guarantee it always receives M2 first?
5. With a delayed retry, the consumer receives M3 before the redelivery of M2. How do you distinguish this phenomenon from the initial send order?
6. Why is `aggregateVersion` more reliable than `JMSTimestamp` when processing an order's events in order?
7. Design a test with two workers competing on the same queue and prove that “receiving in order” does not mean “completing in order.”

## 12. References

- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/) — semantics of JMS Session, delivery mode, priority, transactions, and message delivery.
- [ActiveMQ Classic — Prefetch Policy](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for) — pre-dispatching and in-flight messages at the consumer.
- [ActiveMQ Classic — Message Groups](https://activemq.apache.org/components/classic/documentation/message-groups) — routing message groups when scaling consumers.
- [ActiveMQ Artemis — Message Grouping](https://artemis.apache.org/components/artemis/documentation/latest/message-grouping.html) — grouping by key, caveats on reassignment.
- [ActiveMQ Artemis — Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html) — retry, redelivery delay, and impact on delivery scheduling.

**Remember:** **One producer + one Session + one consumer + one queue + stable delivery conditions** allows expecting and verifying FIFO within the scope of **sequential receipt**. Do not generalize this to global ordering, business commit ordering, or exactly-once under all failures. If ordering affects domain correctness, add **per-aggregate sequence/version**, check for gaps/duplicates, and decide ACK/commit based on actual processing results.
