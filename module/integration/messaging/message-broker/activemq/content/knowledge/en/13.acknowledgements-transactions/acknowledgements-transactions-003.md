# DUPS_OK_ACKNOWLEDGE and the Trade-off Between Acknowledgment Overhead and Redelivery Duplicates

> **Chapter:** Acknowledgments and Transactions  
> **Scope:** The JMS `Session.DUPS_OK_ACKNOWLEDGE` acknowledgment mode when a Java consumer reads messages from Apache ActiveMQ Classic or Artemis. Focuses on **lazy acknowledgment**, its impact on acknowledgment overhead, message redelivery under failure, and how to choose the right mode. Examples use ActiveMQ Classic 5.x and the `javax.jms` API; Artemis notes are provided separately.

## 1. The Problem: Per-Message Acknowledgment Has Overhead, Delayed Acknowledgment Carries Risk

A worker reads 10,000 telemetry events/second from the `metrics.raw` queue. Each event only updates a near-real-time statistics table. The operations team wants to reduce acknowledgment (ACK) overhead to free resources for receiving and processing messages.

JMS allows creating a session as follows:

~~~java
Session session = connection.createSession(
        false, Session.DUPS_OK_ACKNOWLEDGE);
~~~

The name `DUPS_OK_ACKNOWLEDGE` expresses a contract: **the application accepts the possibility of receiving duplicate messages**, in exchange for allowing the provider **to acknowledge deliveries lazily**.

Points to understand immediately:

- This is a **consumer session acknowledgment mode**, not a producer retry option.
- JMS allows the provider to delay ACKs; it **does not specify** acknowledging every exact N messages, flushing at a fixed interval, or guaranteeing how many packets are saved.
- When a connection/broker fails before an ACK takes effect, some previously delivered messages **may be redelivered**.
- Test runs might **not produce duplicates**: the provider is still permitted to ACK promptly, and crashes may happen after ACKs have completed.
- Potential duplicate delivery **does not automatically provide at-least-once business processing guarantees**. In this mode, the application does not control the ACK point to ensure it occurs after a database commit.

This lesson leads to an informed decision: **when is reducing ACK overhead worth accepting duplicates, and when must a stricter acknowledgment mode be used?**

## 2. The JMS Contract of DUPS_OK_ACKNOWLEDGE

JMS defines `DUPS_OK_ACKNOWLEDGE` as a mode in which the session **is permitted to lazily acknowledge message delivery**. In return, if the JMS provider fails, the application may receive previously delivered messages again.

The key phrase is **is permitted**:

- JMS does not require every provider to use the same ACK batching algorithm.
- A provider may send ACKs immediately, delay them, or batch multiple deliveries depending on implementation and load conditions.
- There is no standard JMS API like `flushDupsOkAcknowledgements()` for an application to explicitly push pending ACKs.
- The application **does not call `message.acknowledge()` to control the ACK point** as with `CLIENT_ACKNOWLEDGE`; responsibility rests with the provider.

### 2.1. What Does an ACK Confirm?

An ACK informs the broker that **delivery to the consumer/session has been confirmed per the JMS contract**. For a queue, an ACKed message is no longer pending for delivery to another consumer along the normal path. For a topic subscription, the ACK completes delivery responsibility for that subscription.

An ACK **does not mean**:

- The consumer successfully wrote all changes to the database.
- An external HTTP call or payment has completed.
- The message can never appear again as a new business publish.
- The producer cannot send a duplicate `eventId`.

In other words, **ACK is a messaging state**; business completion belongs to the application and external data systems.

### 2.2. A Receive Flow with Lazy ACK

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as JMS Consumer/Provider
    participant A as Application Logic
    B->>C: Deliver M1
    C->>A: receive() returns M1
    A->>A: Process M1
    Note over C,B: ACK may not be sent yet
    B->>C: Deliver M2
    C->>A: receive() returns M2
    A->>A: Process M2
    Note over C,B: Provider may delay/batch ACKs
    C-->>B: ACK for a batch of deliveries
    Note over B: M1, M2 confirmed within ACK scope
~~~

This diagram **illustrates permitted behavior**, not an ACK schedule every ActiveMQ version is forced to follow. A provider may choose to send an ACK earlier.

## 3. Why Fewer ACKs Can Increase Throughput

Each acknowledgment carries overhead: client–broker communication, delivery state handling, counter updates, thread synchronization, and sometimes storage interactions. In a workload with very many small messages, this overhead can be significant.

Suppose **solely for modeling** an implementation sends on average one ACK per `B` messages, at a receive rate of `R` messages/second:

\[
\text{ACK requests/s} \approx \frac{R}{B}
\]

For example, `R = 20,000 message/s`:

| Assumed Batch Size `B` | Modeled ACK requests/s | Messages Potentially Unacked in the Batch at One Time |
|---:|---:|---|
| 1 | 20,000 | Roughly 0–1 |
| 20 | 1,000 | Up to ~20 |
| 100 | 200 | Up to ~100 |
| 500 | 40 | Up to ~500 |

This table **does not describe a standard JMS parameter `B`**, nor is it a duplicate bound for Classic or Artemis. A provider may use time, prefetch, byte size, load conditions, or other ACK schemes; a single protocol ACK can also cover multiple deliveries. The actual number of messages at risk of redelivery also depends on the network, ACK state, recovery, and the broker.

The verifiable takeaway is: **fewer ACK round-trips can reduce overhead, but they lengthen the time a delivery remains unconfirmed by the broker**. When a failure happens, the broker may have to redeliver more messages.

### 3.1. Does ACK Batching Reduce End-to-End Latency?

Not necessarily. When ACKing less frequently:

- Client/broker may save some ACK processing.
- Throughput (messages/second) **may** improve when ACK is the bottleneck.
- The broker may keep more messages in delivering/unacknowledged state longer.
- When a consumer crashes, the redelivery backlog may be larger.
- With large messages, slow business logic, or disk/network already saturated, the improvement may be negligible.

Do not conclude “DUPS_OK is always faster than AUTO_ACKNOWLEDGE” from the mode name. Only a **controlled benchmark** on the same workload, broker/client versions, prefetch, and hardware yields a useful answer.

## 4. Failure Window: Which Messages Can Be Redelivered?

Suppose a consumer has received three messages `M1`, `M2`, `M3`. Because of delayed ACKs, the broker does not yet know all three have been acknowledged.

~~~text
Time       Broker                              Consumer
---------  ----------------------------------  -------------------------------
t0         Deliver M1 --------------------->   receive M1; computation done
t1         Deliver M2 --------------------->   receive M2; computation done
t2         Deliver M3 --------------------->   receive M3; computing
t3         Batch ACK hasn't reached broker     crash/connection lost
t4         Recovery, unacked deliveries
t5         M1/M2/M3 may be redelivered -------> new consumer
~~~

In this scenario, **M1 and M2 may be redelivered even though application code finished processing them**, because the broker had not received an effective ACK.

Conversely, if the provider already ACKed M1/M2 before `t3`, the broker does not need to redeliver them. If M3's ACK also took effect before M3's business logic finished, the application could **lose the chance to reprocess M3** after a crash.

Therefore, distinguish two failure intervals:

| Failure Interval | Possible State | Consequence |
|---|---|---|
| Business work finished, broker **has not received ACK** | Message is still considered incomplete | May cause **duplicate processing** after recovery |
| Broker **accepted ACK**, business result not durably saved | Message is no longer available for redelivery | May **lose business effect** after crash |
| Both business work and ACK completed | No redelivery needed on normal path | Desired state |
| Message not yet delivered to consumer | Message may still wait in queue | Unrelated to duplicate processing |

**There is no portable guarantee in `DUPS_OK_ACKNOWLEDGE` forcing the ACK to happen after the application's database commit.** If the business flow requires guaranteed processing of every payment request, this is usually **not the mode to choose**.

### 4.1. Duplicates Here Are *Redelivery*, Not Producer Resends

Separate two phenomena:

1. **Broker redelivery**: the same message is redelivered because the previous delivery was not acknowledged.
2. **Producer duplicate publish**: the producer creates/sends another new message containing the same business event when unsure whether the previous send succeeded.

DUPS_OK primarily affects **(1)**. It **does not prevent (2)**, even if the provider always ACKs early. A stable `eventId` and consumer idempotency must handle both paths.

## 5. Comparison with AUTO, CLIENT, and Transacted Sessions

| JMS Mode | Who Decides When to Acknowledge? | Control After Business Processing | Duplicate/Redelivery Possibility |
|---|---|---|---|
| `AUTO_ACKNOWLEDGE` | Provider per JMS automatic rules | Low; with synchronous `receive()`, ACK does not wait for DB commit after method returns | May redeliver on timing-dependent failures; not exactly-once |
| `DUPS_OK_ACKNOWLEDGE` | Provider, allowed to delay/lazy ACK | Low; no application-controlled ACK point | **Permits** more duplicates on provider failure |
| `CLIENT_ACKNOWLEDGE` | Application calls `Message.acknowledge()` | Can ACK after processing, noting **session-wide** ACK scope | Crash after processing and before ACK may trigger redelivery |
| `SESSION_TRANSACTED` | Application calls `Session.commit()`/`rollback()` | Controls JMS transaction for send/receive | Rollback or uncommitted work can redeliver; still need DB deduplication |

In a session with `transacted=true`, the ACK mode passed to `createSession(...)` **has no effect as an independent choice**. A local JMS transaction has commit/rollback semantics.

Example creating each of the four modes:

~~~java
// JMS 1.1 / javax.jms:
Session auto = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);

Session dups = connection.createSession(
        false, Session.DUPS_OK_ACKNOWLEDGE);

Session client = connection.createSession(
        false, Session.CLIENT_ACKNOWLEDGE);

Session tx = connection.createSession(
        true, Session.SESSION_TRANSACTED);
~~~

### 5.1. CLIENT_ACKNOWLEDGE Can Also Reduce ACK Count

With `CLIENT_ACKNOWLEDGE`, calling `message.acknowledge()` acknowledges **messages consumed in the session since the previous acknowledgment**, not just the single message in hand. Thus, an application can process a batch and ACK after the entire batch succeeds.

However, that places responsibility on the application:

- Do not use the same session concurrently from multiple workers.
- Do not ACK if any message in the batch failed to process successfully.
- If processing fails, consider `Session.recover()` or closing the session per provider contract.
- If atomic rollback of receives/sends in the broker is needed, use a transacted session.

The difference from DUPS_OK is that **the application actively chooses when to ACK**, so it can place the ACK **after** the processing transaction. In return, code must carefully manage batch state, errors, and timeouts.

### 5.2. When to Choose Which Mode?

| Need | Recommendation |
|---|---|
| Reading a telemetry stream where replaying a few records is harmless and losing a few messages on app failure is an acceptable risk | Benchmark `DUPS_OK_ACKNOWLEDGE` |
| Processing invoice creation, payment, or inventory update commands | Prefer post-processing `CLIENT_ACKNOWLEDGE` or transacted session, with idempotency |
| Wanting to acknowledge batches after all messages in the batch are processed | Session-level `CLIENT_ACKNOWLEDGE` or batched JMS transaction |
| Wanting to receive one message and send another as an atomic unit in the broker | Transacted session; note transaction limits outside the broker |
| Wanting to reduce end-to-end duplicates across producer retries and consumer crashes | Use event ID, inbox/unique key, and clear commit boundaries; ACK mode alone is insufficient |

For critical flows, **DUPS_OK is not the default choice simply because throughput appears high**. You need benchmark data and explicit acceptance of duplicate/missed processing risks.

## 6. Classic JMS 1.1 Example: Generating a Measurable Workload

The following programs use **ActiveMQ Classic 5.x** and the `org.apache.activemq:activemq-client` library on the `javax.jms` branch. Choose a version matching your broker/JDK. Run the lab broker at `tcp://localhost:61616`; examples use user `app`, password `lab-secret`, and queue `lab.dupsok.jobs`. Adjust credentials to match your actual lab broker.

We intentionally use JMS 1.1 with `try/finally` because `javax.jms.Connection` and `javax.jms.Session` in this API do not implement `AutoCloseable`.

### 6.1. Producer Sending 200 PERSISTENT Messages with Explicit Event IDs

Illustrative Java file `DupsOkSeed.java`:

~~~java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class DupsOkSeed {
    private static final String URL = "tcp://localhost:61616";

    public static void main(String[] args) throws JMSException {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(URL);

        Connection connection =
                factory.createConnection("app", "lab-secret");
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("lab.dupsok.jobs");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    for (int i = 1; i <= 200; i++) {
                        String eventId = "dupsok-lab-" + i;
                        TextMessage message = session.createTextMessage(
                                "{\"eventId\":\"" + eventId + "\"}");
                        message.setStringProperty("eventId", eventId);
                        producer.send(message);
                    }

                    // Transacted producer: commit finalizes sending.
                    session.commit();
                    System.out.println("Sent 200 persistent messages");
                } catch (JMSException | RuntimeException error) {
                    try {
                        session.rollback();
                    } catch (JMSException rollbackFailure) {
                        error.addSuppressed(rollbackFailure);
                    }
                    throw error;
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
~~~

The program creates **a batch with IDs `dupsok-lab-1` through `dupsok-lab-200`**. Run on an empty lab queue; do not run multiple seed passes without cleaning up or using a new prefix, as that would intentionally send duplicate event IDs from the producer and skew redelivery measurements.

This producer **does not use DUPS_OK_ACKNOWLEDGE**; it supplies messages for the consumer below to test. ACK mode only applies to a receiving session.

### 6.2. DUPS_OK Consumer with Abrupt Crash Option

File `DupsOkConsumer.java`:

~~~java
import javax.jms.Connection;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class DupsOkConsumer {
    private static final String URL = "tcp://localhost:61616";

    public static void main(String[] args) throws Exception {
        // Only run "crash" in a lab environment.
        boolean crash = args.length > 0 && "crash".equals(args[0]);

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(URL);
        Connection connection =
                factory.createConnection("app", "lab-secret");

        try {
            Session session = connection.createSession(
                    false, Session.DUPS_OK_ACKNOWLEDGE);
            try {
                Queue queue = session.createQueue("lab.dupsok.jobs");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    connection.start();
                    int received = 0;

                    while (true) {
                        Message m = consumer.receive(3_000L);
                        if (m == null) {
                            break;
                        }

                        received++;
                        String eventId = m.getStringProperty("eventId");
                        String deliveryCount =
                                m.propertyExists("JMSXDeliveryCount")
                                ? String.valueOf(m.getIntProperty(
                                        "JMSXDeliveryCount"))
                                : "unavailable";

                        System.out.printf(
                                "RECEIVED eventId=%s jmsId=%s "
                              + "redelivered=%s deliveryCount=%s%n",
                                eventId,
                                m.getJMSMessageID(),
                                m.getJMSRedelivered(),
                                deliveryCount);

                        // Simulate a bit of work; do not call acknowledge().
                        Thread.sleep(40L);

                        if (crash && received == 20) {
                            System.err.println(
                                    "SIMULATED ABRUPT CRASH after 20 receives");
                            // Skip finally: simulate process being killed.
                            Runtime.getRuntime().halt(71);
                        }
                    }

                    System.out.println("Received this run: " + received);
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
~~~

**Points to Observe:**

1. `Session.DUPS_OK_ACKNOWLEDGE` is selected when creating the non-transacted session.
2. The consumer **does not call `message.acknowledge()`**; the provider decides how to ACK lazily.
3. `connection.start()` begins delivery before `receive()`.
4. `JMSRedelivered` and the `JMSXDeliveryCount` property are observational signals, **not the sole proof** of business duplicates.
5. The `crash` option calls `Runtime.getRuntime().halt(71)` to terminate **the consumer Java process itself**, without shutting down the broker. Use only in the lab; it skips cleanup to simulate an abrupt failure.
6. Do not rely on `20` as an unacked threshold: the provider may have already ACKed some or all messages before the process halts.

**Why not call `consumer.close()` to simulate a crash?** Closing the consumer/session normally gives the provider a chance to flush/finalize state; that behavior differs from an abruptly killed process. `halt()` is better suited for testing an incomplete ACK window, even though duplicates are still not guaranteed to occur.

### 6.3. Lab Execution Order

1. Ensure `lab.dupsok.jobs` is empty and the broker has persistence enabled. Run producer `DupsOkSeed` **once**.
2. Run `DupsOkConsumer crash` and save the `eventId` lines printed across the 20 receives.
3. Run `DupsOkConsumer` without arguments so a new consumer reads the remainder.
4. Compare `eventId` across both runs. Event IDs present in **both runs** are evidence of observed redelivery.
5. If there are no duplicates, record the result; **do not conclude DUPS_OK never causes duplicates**. The provider may have acknowledged early enough, or the run missed the failure window.
6. Repeat on a fresh queue with `AUTO_ACKNOWLEDGE` and `CLIENT_ACKNOWLEDGE` to evaluate differences. For CLIENT mode, add post-processing batch ACK logic if you want to control the acknowledgment point.

When observing accurately, remember that `JMSMessageID` can be preserved across **broker redeliveries** of the same message, whereas two producer publishes of the same event can often have different JMSMessageIDs. **Comparing `eventId`** is the most important step for evaluating business-layer duplicates.

### 6.4. Observing Zero Duplicates in One Run Is a Valid Result

JMS permits DUPS_OK lazy ACK, but **does not promise that the provider must delay ACKing until the kill point**. To gather reliable data:

- Repeat across several runs with different queues/test run IDs.
- Test different load sizes and consumer speeds.
- Record the exact broker version, ActiveMQ library, persistence mode, prefetch, topology, and crash timing.
- Do not change multiple variables at once; record counts of messages **received**, **processed**, **redelivered**, and **remaining in queue**.
- Avoid using a single message as quantitative evidence of ACK batching.

## 7. Lazy ACK, Prefetch, and Broker Metrics: Three Separate Layers

In ActiveMQ Classic, a consumer may prefetch multiple messages. Artemis has its own flow control/buffering mechanisms. Separate three things:

1. **Dispatch/prefetch:** broker/client has moved the message into the consumer buffer.
2. **Application receive:** Java code actually receives the message from `receive()` or a listener.
3. **Acknowledgment:** broker has received a valid ACK for the delivery.

Consequently:

~~~text
Broker queue:    ready       delivering / unacknowledged
Consumer client: prefetched  delivered to application
Business DB:     processed   not yet processed
~~~

You cannot look solely at `queue depth = 0` to conclude all messages are ACKed or the DB has committed. Broker consoles and JMX may separately display pending, dequeued, dispatched, in-flight, or delivering metrics, depending on version.

When measuring the impact of DUPS_OK, observe:

| Metric | Meaning |
|---|---|
| Message throughput (msg/s) | Overall performance when changing ACK mode |
| Consumer receive latency | Time for application to receive messages |
| Broker in-flight/delivering | Messages dispatched but not yet completed per broker |
| ACK/dequeue rate | Rate at which broker acknowledges/removes messages from backlog |
| Redelivery count | Messages redelivered; inspect per test ID |
| Client/broker CPU | Whether overhead actually decreased |
| Network bytes/packets | Whether ACK traffic decreased, especially for many small messages |
| Disk/store load | Whether ACKs and transactions create I/O pressure |
| Duplicate business events | How many times an `eventId` is processed; measured via inbox/unique key |

In some providers, `optimizeAcknowledge`/ack batching or client optimizations are **separate settings**, not synonymous with DUPS_OK mode itself. Explicitly record whether they are enabled for a fair comparison.

## 8. Preventing Duplicate Processing: Stable Event ID and Transactional Inbox

If a message was processed by the application but the broker has not recorded the ACK, it may be redelivered. The consumer needs to recognize the same business event across deliveries.

For example, the producer sets a stable ID:

~~~java
TextMessage message = session.createTextMessage(payload);
message.setStringProperty("eventId", "EVT-1001");
producer.send(message);
~~~

On the consumer side, **do not rely solely on `JMSRedelivered`** to decide whether to skip. A producer might send two new messages containing the same `eventId`, both having `JMSRedelivered=false`.

### 8.1. SQL Inbox for Deduplication

Example using PostgreSQL:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(100) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Consumer pseudocode:

~~~text
Receive message(eventId)
  BEGIN DB TRANSACTION
    INSERT INTO processed_events(consumer_name, eventId)
      ON CONFLICT DO NOTHING

    If new INSERT succeeded:
      Apply business changes in the SAME DB TRANSACTION
    If eventId already existed:
      Do not repeat side effects
  COMMIT DB TRANSACTION
  ACK JMS per chosen mode
~~~

**Critical condition:** record the inbox entry and side effects in the same database transaction or an equivalent atomic mechanism. Maintaining only an in-memory `HashSet` is insufficient, because a crash erases history and other workers do not share that state.

### 8.2. Idempotency Cannot Patch Message Loss from Premature ACK

An inbox prevents **repeating side effects**, but cannot fix the scenario:

~~~text
DUPS_OK provider ACKs message
-> application has not committed DB yet
-> process crashes
-> broker no longer has the message to redeliver
~~~

For critical data, switch to `CLIENT_ACKNOWLEDGE` and **call ACK only after DB commit**, or use an appropriate transacted JMS receive/commit. An inbox is still needed for the case where the DB commit succeeded but the JMS ACK/commit never reached the broker.

This is the most practical criterion for choosing DUPS_OK: **can the application truly accept the risk tied to ACK timing outside its control?**

## 9. Switching to CLIENT_ACKNOWLEDGE for Critical Business Flows

Example replacing the consumer receive section with an explicitly ACKed session:

~~~java
Session session = connection.createSession(
        false, Session.CLIENT_ACKNOWLEDGE);

Queue queue = session.createQueue("billing.commands");
MessageConsumer consumer = session.createConsumer(queue);

try {
    connection.start();
    Message message = consumer.receive(5_000L);

    if (message != null) {
        // Must commit business work + idempotent inbox before ACK.
        processAndCommitDatabaseTransaction(message);

        // In CLIENT_ACKNOWLEDGE, ACK covers messages received
        // in the session since the previous ACK.
        message.acknowledge();
    }
} finally {
    consumer.close();
    session.close();
}
~~~

This snippet assumes an existing `Connection connection` and an application-implemented `processAndCommitDatabaseTransaction(Message)`. In JMS 1.1, close `Connection` in a `finally` block where it is owned.

In a real program:

- If DB processing fails: do not call ACK; handle `session.recover()` or close the session so the provider restores delivery per contract.
- If the DB committed and the consumer dies before ACK: redelivery can occur; the inbox protects against duplicate side effects.
- If a session received multiple messages, calling ACK confirms the entire session scope. When per-task independent ACK is needed, use **one session per worker** and design a sensible receive/ACK order.
- If atomicity across multiple JMS operations is needed, `SESSION_TRANSACTED` provides `commit/rollback`; it is **not automatically atomic with a database transaction**.

Changing modes changes actual delivery behavior, so test under crash/reconnect rather than checking only the happy path.

## 10. Classic and Artemis: Shared JMS Contract, Different Operational Details

Both ActiveMQ Classic and Artemis support the JMS semantics of `DUPS_OK_ACKNOWLEDGE`, though how the client/broker optimizes acknowledgments can vary by version and protocol.

| Aspect | ActiveMQ Classic | ActiveMQ Artemis |
|---|---|---|
| Traditional Java API | JMS 1.1 `javax.jms.Session.DUPS_OK_ACKNOWLEDGE` in compatible Classic client | JMS provider matching the client namespace/version in use |
| Creating a session | `connection.createSession(false, Session.DUPS_OK_ACKNOWLEDGE)` | Equivalent in JMS API, or `JMSContext.DUPS_OK_ACKNOWLEDGE` where supported |
| ACK batching details | Depends on transport/client config, prefetch, and version | Depends on Artemis client/protocol/flow control and version |
| Duplicates from broker redelivery | Can observe `JMSRedelivered` and delivery count property if supported by provider | Same per JMS contract; test client mapping |
| DLQ/redelivery policy | Classic/ActiveMQ client and broker policies | Artemis address settings |
| Verification | JMX/Web Console, client logs, fault injection | Management API/console, metrics, fault injection |

With the Jakarta Messaging/JMS 2.0 API, a concise syntax can be:

~~~java
// API example with a Jakarta JMS client supporting JMSContext.
try (jakarta.jms.JMSContext context =
             factory.createContext(
                     jakarta.jms.JMSContext.DUPS_OK_ACKNOWLEDGE)) {
    jakarta.jms.Queue queue = context.createQueue("metrics.raw");
    jakarta.jms.JMSConsumer consumer = context.createConsumer(queue);
    jakarta.jms.Message message = consumer.receive(3_000L);
    // Provider handles lazy ACK; application must tolerate duplicates.
}
~~~

`factory` in this example must be a `jakarta.jms.ConnectionFactory` from a compatible provider, such as an Artemis Jakarta client matching the broker/JDK. Do not mix `javax.jms` from Classic 5.x with `jakarta.jms` in the same source. `JMSContext` belongs to the modern API and supports `AutoCloseable`; JMS 1.1 `Connection`/`Session` in the earlier example do not.

**Do not treat both brokers having DUPS_OK mode as a promise of the same unacked message count.** Differences in prefetch, buffering, journal, transactions, topology, and client libraries can yield different crash/benchmark results.

## 11. Verification Scenarios and Interpreting Results

### 11.1. Comparing ACK Modes on the Same Workload

Set up three independent test runs, each with a separate queue or cleaned state between runs:

1. `AUTO_ACKNOWLEDGE`.
2. `DUPS_OK_ACKNOWLEDGE`.
3. `CLIENT_ACKNOWLEDGE` ACKing after every N **successfully processed** messages, e.g. N=50.

Keep producer count, message type, delivery mode, consumer count, payload, prefetch, broker persistence, network, and measurement duration constant. Do not change N and prefetch simultaneously when isolating a single variable.

Record results in a table:

| Metric | AUTO | DUPS_OK | Batched CLIENT ACK |
|---|---:|---:|---:|
| Throughput (msg/s) | Measure | Measure | Measure |
| p95 receive latency (ms) | Measure | Measure | Measure |
| Broker CPU (%) | Measure | Measure | Measure |
| ACK/dequeue rate | Measure | Measure | Measure |
| Duplicate deliveries after crash | Count | Count | Count |
| Duplicate business side effects after inbox | Count | Count | Count |

**Do not pre-fill speedup numbers** without measuring. If throughput improves slightly while crash risk is high, a faster config on paper may not be operationally worthwhile.

### 11.2. Conclusions to Avoid

- **“No duplicates appeared in the lab, so this mode guarantees zero duplicates.”** Wrong: you simply did not hit the right failure window.
- **“DUPS_OK reduces ACKs so it definitely won't lose messages.”** Wrong: ACK timing is not tied to business commit.
- **“The flag `JMSRedelivered=false` proves the event has never been processed.”** Wrong: the producer can publish a duplicate with a brand-new JMS message.
- **“Empty queue means the consumer finished processing.”** Wrong: prefetch/in-flight and logical ACK differ from DB transactions.
- **“Producer sets `PERSISTENT`, so a DUPS_OK consumer gets exactly-once.”** Wrong: persistence and acknowledgment solve different failure modes.
- **“Having a DLQ solves duplicates.”** Wrong: DLQ handles policy-based failures, not deduplicating side effects.

### 11.3. Lab Acceptance Criteria

The lab succeeds when:

1. The producer sends exactly 200 messages with 200 distinct `eventId` values in one test run.
2. The consumer reads from the queue with a `DUPS_OK_ACKNOWLEDGE` session and makes no manual ACK calls.
3. Logs include `eventId`, `JMSMessageID`, `JMSRedelivered`, and `JMSXDeliveryCount` (if available).
4. The learner can explain why crash mode **can** produce duplicates and why **zero duplicates** is also valid.
5. The learner does not extrapolate a “fixed DUPS_OK duplicate rate” from a single run.
6. An inbox deduplication plan is in place, clearly noting the risk of uncommitted business work before ACK.
7. An appropriate ACK mode is chosen for a telemetry stream and a payment stream, with justifications.

## 12. Scenario Exercises and Solutions

**Scenario A — Repeated Metrics Updates.** An event with ID `metric-2026-11-17-001` only upserts the latest reading of a device, so receiving the same value again does not alter the outcome. The pipeline tolerates losing a few samples because a periodic sync mechanism exists.

**Question:** Can DUPS_OK be used?  
**Answer:** It can be considered after benchmarking, because duplicates are tolerated and missing a sample in some failure windows does not break the business logic. Still keep an event ID and monitor lag.

**Scenario B — Charging Credit Cards.** A consumer receives `ChargeCard(orderId=O-1001)` and calls a payment API lacking an idempotency key. The dev team wants to switch from AUTO to DUPS_OK to boost throughput.

**Question:** Primary risk?  
**Answer:** If the broker redelivers the command, the API may charge twice; if ACK happens before the side effect is durably stored, the command may be dropped after a crash. Do not choose DUPS_OK for this flow without idempotency/transactions and a post-processing ACK boundary.

**Scenario C — A Consumer Receives 50 Messages Before ACKing.** A team uses `CLIENT_ACKNOWLEDGE` and calls `acknowledge()` on the 50th message after processing all 50.

**Question:** Is that ACKing only message 50?  
**Answer:** No. Under JMS, that ACKs **all messages consumed in the session** since the previous acknowledgment. If one message in the batch fails, do not ACK the group as completed. DUPS_OK does not give the application this kind of explicit ACK-point control.

**Scenario D — Graceful Consumer Close and Reopen.** A DUPS_OK test receives 10 messages, calls `consumer.close()` and `connection.close()` normally, reopens, and sees no redeliveries.

**Question:** Does this prove the mode does not lazy ACK?  
**Answer:** No. The provider may flush state on close, or ACKs may have taken effect earlier. To test failure windows, inject controlled crashes/connection losses across multiple runs.

**Scenario E — Same `eventId` but Different `JMSMessageID`.** A consumer observes two messages with `eventId=EVT-99`, both with `JMSRedelivered=false`.

**Question:** Could this be a duplicate?  
**Answer:** Yes. These may be two fresh producer publishes of the same event. Deduplicate by business event ID; DUPS_OK only governs delivery acknowledgment and does not stop duplicate producer publishes.

## 13. Production Readiness Checklist

- [ ] Does this flow genuinely tolerate duplicates and failure windows with provider-decided ACK timing?
- [ ] Has DUPS_OK been benchmarked against AUTO/CLIENT/transacted under the **same** throughput and payload?
- [ ] Have broker/client versions, prefetch, and active ACK optimizations been verified?
- [ ] Is there a stable event ID across producer retries, plus an idempotent inbox/unique key at the consumer?
- [ ] If DB side effects are critical, is an ACK/commit boundary placed **after** the DB commit?
- [ ] Are `JMSMessageID`, `eventId`, redelivery count, and in-flight queue depth logged/monitored?
- [ ] Have consumer kill mid-processing, reconnect, and control-mode rollback been tested?
- [ ] Are single-run duplicate counts avoided as a baseline system error rate?
- [ ] Are alerts configured for duplicate business events, backlog, latency, and disk/store pressure?
- [ ] Does the system have a replay/incident-investigation runbook that preserves event ID/idempotency?

## 14. Technical Summary

`Session.DUPS_OK_ACKNOWLEDGE` allows the JMS provider to **delay delivery acknowledgments**, which **can** lower ACK overhead and improve throughput on some workloads. In return, when failures occur while ACKs have not yet taken effect, the broker **may redeliver** messages the application already saw or processed.

This mode fits consumers that **genuinely tolerate duplicate deliveries** and do not require an exact ACK point after business commits. For financial commands, invoices, or critical data updates, use controlled **CLIENT_ACKNOWLEDGE** or **transacted sessions**, paired with **event IDs and idempotent consumers**.

What decides the choice is not the word “DUPS_OK” in the mode name, but the actual contract: **who picks the ACK point, which deliveries can be redelivered upon failure, and whether duplicate processing or lost business effects are acceptable**.
