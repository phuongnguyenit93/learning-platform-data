# Distinguishing Pending, In-Flight, and Acknowledged Messages

> **Chapter:** Broker Architecture  
> **Scope:** Apache ActiveMQ Classic and ActiveMQ Artemis in asynchronous systems using queues, topics, and JMS. This lesson focuses on message lifecycle, acknowledgment/transaction rules, redelivery, DLQ, and reading operational metrics.

## 1. Why Distinguish These Three States?

Consider a payment system:

1. `order-service` sends an `OrderCreated` message to queue `orders.in`.
2. The broker stores or holds the message and dispatches it to `payment-worker`.
3. The worker calls the payment API and writes the result to the database.
4. The worker acknowledges receipt/processing of the message so the broker can end its delivery responsibility for that attempt.

Many things can happen between steps: the worker is busy, the broker pushed the message into the client buffer before the app processed it, the payment API fails, the worker terminates mid-flight, or the broker never receives the acknowledgment (ACK). Therefore, **“producer sent,” “consumer received,” and “message acknowledged” are three distinct events**.

Without separating them, operators may wrongly assume an empty queue means all orders are processed, or that a message still existing means broker delivery failed. Those conclusions can be wrong due to prefetch, transactions, and how each broker calculates metrics.

### Learning Objectives

After this lesson, you will be able to:

- Accurately describe **pending/ready**, **dispatched/in-flight**, and **acknowledged/committed** states.
- Explain the relationship between client buffers, acknowledgment, rollback, recover, timeouts, and redelivery.
- Distinguish when the broker processes an ACK from when business work actually completes.
- Correctly read related metrics in ActiveMQ Classic and Artemis without conflating `queue size`, `delivering`, and `dequeue`.
- Practice Java JMS producer/consumer code with transactions and deliberate rollbacks to observe the message lifecycle.

## 2. Basic Lifecycle Model

Consider **one logical copy of a message associated with a single queue**. In a standard JMS queue, a message typically moves through these states:

| State | Meaning at the broker | What does the consumer see? | Possible transitions |
|---|---|---|---|
| **Pending** (*pending / ready / available*) | Message routed to the queue, not currently in an unacknowledged delivery attempt to a consumer | Not yet received by a client in this delivery attempt | Broker dispatches when a consumer and credit/prefetch are available |
| **In-flight** (*dispatched / in-flight / delivering*) | Broker has selected or sent the message to a consumer, but final acknowledgment/commit is still missing | May already be in the client buffer, inside `receive()`, or being processed | ACK/commit; rollback/recover; connection loss; retry/DLQ |
| **Acknowledged** (*acknowledged*) | Broker has applied a valid acknowledgment for that queue/subscription delivery | Consumer does not need to receive the message again from that queue | Message is removed from the queue's delivery responsibility; memory/storage may be reclaimed later |

**Core point:** these three labels represent **delivery states of a queue/subscription**, not necessarily three literal values of a single enum across all brokers.

```mermaid
flowchart TD
    P["Producer sends / commits"] --> Q["PENDING<br/>pending / ready"]
    Q -->|"dispatch / prefetch"| F["IN-FLIGHT<br/>in-flight / delivering"]
    F -->|"ACK or commit succeeds"| A["ACKNOWLEDGED<br/>acknowledged"]
    F -->|"rollback / recover / consumer lost"| R{"Redelivery policy"}
    R -->|"attempts remaining"| W["Wait retry / delay"]
    W --> Q
    R -->|"attempts exhausted"| DLQ["Dead-letter queue"]
    Q -->|"TTL expired"| EX["Expired / expiry destination"]
```

This diagram is simplified for learning the states. In practice, a message can also be **scheduled**, in **delayed redelivery**, **paged to disk**, **expired**, **moved to DLQ**, or inside an uncommitted transaction. Do not lump messages into “acknowledged” merely because they disappeared from the ready list.

### 2.1. State Belongs to a Queue Reference, Not Necessarily One Global Message

For a **queue**, there is typically a group of competing consumers sharing work from one queue. Once Consumer A ACKs a message, that message is finished for that queue.

For a **topic**, a single publish can be logically replicated into multiple subscription queues:

```mermaid
flowchart LR
    E["Publisher<br/>PaymentCompleted"] --> T["Topic / multicast address"]
    T --> NQ["Subscription notification<br/>pending 1"]
    T --> AQ["Subscription audit<br/>pending 1"]
    NQ -->|"deliver + ACK"| ND["Notification<br/>acknowledged"]
    AQ -->|"consumer offline"| AP["Audit<br/>still pending"]
```

One subscriber ACKing **does not** mean every subscriber has ACKed. In Artemis, this is visible through multicast addresses and subscription queues. In Classic, it is observable via destination/topic subscriptions. For a **non-durable topic subscription**, when no active subscriber remains, the broker typically does not retain backlog for the ended subscription; a durable subscription retains matching messages while the consumer is disconnected.

## 3. Pending (*pending*): In the Queue, Not Yet Delivered in an Unacked Attempt

A message may remain pending because:

- No consumer is available or consumers are stopped.
- Consumers have already received as many messages as allowed by prefetch/credit.
- The message is queued behind others; the broker applies selectors, priority, or dispatch policies.
- The message was rolled back and is waiting for its next delivery turn.

Example:

```text
Queue orders.in:
  M001 M002 M003 M004 M005

Consumer A: not connected
Consumer B: not connected

=> 5 messages pending delivery.
```

Once Consumer A connects, the broker may dispatch one or more messages immediately. **Never assume a consumer only holds one in-flight message at a time.**

### 3.1. “Pending” Does Not Mean “In RAM”

Both ActiveMQ Classic and Artemis have storage/memory mechanisms and resource limits. A pending message may sit in RAM, in the persistent store, or participate in paging. Physical placement alone does not dictate business state.

For Artemis, further distinguish:

- **Ready/available:** message is eligible for immediate dispatch.
- **Scheduled:** message has a scheduled time; not yet eligible for delivery.
- **Delayed redelivery:** message is waiting out a retry delay after failure.
- **Paged:** part of the message data is moved to the paging store to manage load; paging does not mean the message is ACKed.

Thus, “message exists on disk” does not prove “pending”; some storage records persist until cleanup/compaction runs.

### 3.2. Calling `send()` Does Not Guarantee a Pending Message Yet

Separate the moments of **producer sending**, **broker accepting**, and **transaction committing**:

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
Queue queue = session.createQueue("orders.in");

MessageProducer producer = session.createProducer(queue);
producer.setDeliveryMode(DeliveryMode.PERSISTENT);
producer.send(session.createTextMessage("OrderCreated: O-101"));

// In a transacted session, send only belongs to the transaction so far.
session.commit(); // The send transaction commits here.
```

Before `commit()`, do not report to business logic that the broker has durably committed the message. Even after commit, **persistent delivery** must still be interpreted within the context of storage configuration, hardware durability, and broker HA. No single `send()` call promises “zero message loss.”

## 4. In-Flight (*in-flight*): Dispatched by Broker, Valid ACK Not Yet Received

This is the easiest state to misunderstand.

A broker can dispatch messages to a JMS client via **prefetch**. At that point, the message has left the broker's ready set and sits in the **client-side buffer**, with no guarantee that business processing callback logic has started.

Example where Consumer A has prefetch 3:

```text
Broker queue:
  Ready: M004, M005, M006

Consumer A (local buffer):
  M001, M002, M003  <-- dispatched, not ACKed

Application:
  Currently processing M001
  Has not run logic for M002/M003 yet

=> In-flight can be 3, while business logic is only processing 1.
```

Therefore:

> **In-flight ≠ number of business requests actively executing.** It reflects messages currently in an unacknowledged delivery cycle, including prefetched messages.

Prefetch/consumer credits, dispatch optimizations, and concurrency all affect this number. A client with many sessions/consumers raises total in-flight counts without necessarily increasing the rate of successfully committed messages.

### 4.1. What Happens If the Consumer Disappears?

A message that is in-flight but not yet ACKed may need redelivery when:

- The consumer calls `session.rollback()` in a transacted session.
- The consumer calls `session.recover()` in a non-transacted session.
- The connection/session drops before the broker completes acknowledgment.
- A transaction fails or is aborted.
- The broker detects the consumer is no longer valid.

The broker routes the message into the **redelivery** flow per policy. It may become immediately ready, wait for a delay before retrying, or move to a DLQ if delivery limits are exceeded.

**Do not assume the message goes right back to the head of the queue** or that the same consumer will receive it again. Ordering can change when multiple consumers, priorities, prefetch, selectors, and retry delays are involved.

### 4.2. Redelivery Differs from a Producer Sending a New Message

When a broker redelivers, the old message is re-sent because the previous delivery did not finish; it does not correspond to a new `producer.send()`. Consequently, **dispatch/delivery** metrics can increase while total messages sent by producers stay flat.

Conversely, if a producer is unsure whether a previous send succeeded after a network failure and resends on its own, **two different physical messages** can represent the same business `eventId`. The system needs an idempotency key or duplicate detection at the business-key level.

## 5. Acknowledged (*acknowledged*): Ending Delivery Responsibility for That Attempt

ACK is a signal from the client/JMS session informing the broker that the message was received/processed under the **conditions of the acknowledgment mode or transaction**.

For a queue, once an ACK takes effect:

- The broker no longer needs to deliver that message to other consumers on that queue.
- The queue's **outstanding** message count decreases.
- Acknowledged/dequeued counters can increment, depending on the broker and specific metric definitions.
- Physical data may be deleted/reclaimed asynchronously; **“ACKed” is a logical state**, not identical to every byte being wiped from storage immediately.

Distinguish **JMS ACK** from **business confirmation**. The broker only understands a delivery acknowledgment mechanism; it does not verify that a bank transfer was recorded properly, an email was sent, or a database committed.

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as JMS consumer
    participant D as Database
    B->>C: Dispatch M001
    Note over B: M001 in-flight / unacked
    C->>D: Write order result
    D-->>C: Commit succeeded
    C->>B: ACK or JMS commit
    Note over B: M001 acknowledged
```

In the window between database commit and broker ACK, if the consumer fails, the broker can redeliver M001. This is why critical transactional handlers need **idempotency** or **transactional outbox/inbox**, rather than relying solely on the `JMSRedelivered` flag.

### 5.1. JMS Acknowledgment Modes

| Session creation | When/how it acknowledges | Risks and usage |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | Provider automatically acknowledges when `receive()` completes successfully or listener callback finishes normally per JMS semantics | With `receive()`, business work done after the call returns can fail **after ACK already occurred** |
| `CLIENT_ACKNOWLEDGE` | Application calls `message.acknowledge()` | In a standard JMS session, acknowledging confirms **all messages consumed so far in that session**, not just one specific message |
| `DUPS_OK_ACKNOWLEDGE` | Provider may acknowledge lazily/in batches | Can encounter duplicates on failure; unsuitable if the application assumes exactly-once |
| `SESSION_TRANSACTED` | Call `session.commit()` to commit receives/sends; `rollback()` to abort transaction | Suitable for controlling message-processing boundaries; does not merge DB and JMS transactions into one atomic transaction |

**Trap example with `CLIENT_ACKNOWLEDGE`:**

```java
Session session = connection.createSession(
        false, Session.CLIENT_ACKNOWLEDGE);
Queue queue = session.createQueue("orders.in");
MessageConsumer consumer = session.createConsumer(queue);

Message first = consumer.receive(5_000);
Message second = consumer.receive(5_000);

if (second != null) {
    // Per JMS session CLIENT_ACKNOWLEDGE semantics,
    // acknowledges both first (if consumed) and second.
    second.acknowledge();
}
```

If an application wants to acknowledge each business item independently, design the number of sessions/transactions appropriately; never assume calling `acknowledge()` on one instance only acknowledges that instance.

### 5.2. Consumer Transactions and When Messages Truly Leave the Queue

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
Queue queue = session.createQueue("orders.in");
MessageConsumer consumer = session.createConsumer(queue);

Message message = consumer.receive(5_000);
if (message != null) {
    try {
        processOrder(message); // Application business logic
        session.commit();      // Broker processes receive commit.
    } catch (Exception failure) {
        session.rollback();    // Message may be redelivered.
    }
}
```

Here, `processOrder` is pseudocode. If it writes to a database in a separate transaction, then **JMS commit and DB commit are not atomic**. The application must handle the case where the DB commits and JMS rolls back, or evaluate XA when the system truly requires it and all components support it.

## 6. Java Practice: Observing State Transitions and Redelivery

This experiment uses the **ActiveMQ Classic JMS client** over OpenWire and can run against ActiveMQ Classic or Artemis configured with an OpenWire acceptor and permissions to create/write/read queues. Choose a test broker with no other consumers competing on the same queue.

### 6.1. Maven Dependency

```xml
<dependencies>
  <dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.18.5</version>
  </dependency>
</dependencies>
```

This is an illustrative version; in real projects, use the dependency approved for your Java/JMS version and support matrix. `activemq-client` 5.x uses the `javax.jms` types shown in the example.

### 6.2. Complete Program

Create `MessageLifecycleDemo.java`:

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

public final class MessageLifecycleDemo {
    public static void main(String[] args) throws JMSException {
        String brokerUrl = args.length > 0
                ? args[0]
                : "tcp://localhost:61616?jms.prefetchPolicy.queuePrefetch=1";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        String username = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        Connection connection = username == null || username.isEmpty()
                ? factory.createConnection()
                : factory.createConnection(username, password);

        try {
            // Set prefetch = 1 in URL to easily observe a single message.
            Session sender = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            Session receiver = connection.createSession(
                    true, Session.SESSION_TRANSACTED);

            try {
                // Unique queue name to avoid leftover data from prior runs.
                String queueName = "demo.lifecycle."
                        + UUID.randomUUID().toString();
                Queue sendQueue = sender.createQueue(queueName);
                Queue receiveQueue = receiver.createQueue(queueName);

                MessageProducer producer = sender.createProducer(sendQueue);
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                TextMessage outgoing =
                        sender.createTextMessage("OrderCreated: O-123");
                outgoing.setStringProperty("eventId", "evt-123");

                producer.send(outgoing);
                sender.commit();
                System.out.println("1. SEND COMMIT: message entered the queue.");

                MessageConsumer consumer =
                        receiver.createConsumer(receiveQueue);
                connection.start();

                Message first = consumer.receive(15_000L);
                if (first == null) {
                    throw new IllegalStateException(
                            "Did not receive message on first attempt");
                }

                logDelivery("2. FIRST RECEIVE", first);
                receiver.rollback();
                System.out.println("3. ROLLBACK: not ACKed, redelivery needed.");

                Message second = consumer.receive(15_000L);
                if (second == null) {
                    throw new IllegalStateException(
                            "Did not receive message after rollback");
                }

                logDelivery("4. SECOND RECEIVE", second);
                receiver.commit();
                System.out.println("5. RECEIVE COMMIT: ACKed.");

                Message third = consumer.receive(1_000L);
                System.out.println("6. QUEUE EMPTY FOR TEST: "
                        + (third == null));

                consumer.close();
                producer.close();
            } finally {
                try {
                    sender.close();
                } finally {
                    receiver.close();
                }
            }
        } finally {
            connection.close();
        }
    }

    private static void logDelivery(String stage, Message message)
            throws JMSException {
        int deliveryCount = message.propertyExists("JMSXDeliveryCount")
                ? message.getIntProperty("JMSXDeliveryCount")
                : -1;

        System.out.printf(
                "%s: id=%s, eventId=%s, redelivered=%s, count=%s%n",
                stage,
                message.getJMSMessageID(),
                message.getStringProperty("eventId"),
                message.getJMSRedelivered(),
                deliveryCount < 0 ? "n/a" : deliveryCount);
    }
}
```

Run against a default Classic broker (or pass the corresponding Artemis OpenWire URL):

```bash
java -cp "target/classes:target/dependency/*" \
    MessageLifecycleDemo "tcp://localhost:61616?jms.prefetchPolicy.queuePrefetch=1"
```

The command shows **Unix-style classpath** syntax assuming dependencies have been copied into `target/dependency`; on Windows use `;` as the classpath separator, or run directly via the Maven Exec Plugin if configured. The program requires a running broker that permits creating queues under the granted credentials.

**Expected progression:**

| Step | Message state | Action to observe |
|---|---|---|
| `sender.commit()` | Ready/pending (if no consumer yet) | Queue holds 1 persistent message |
| `receiver.receive()` | In-flight, unacknowledged | Broker has an unacked dispatch |
| `receiver.rollback()` | Not ACKed; enters retry/redelivery | Broker must redeliver per policy |
| 2nd `receiver.receive()` | In-flight on next attempt | Typically `JMSRedelivered=true`; `JMSXDeliveryCount` may increment if supported by provider |
| `receiver.commit()` | Acknowledged | Message no longer needs delivery from the test queue |
| 3rd `receive()` returns `null` | Queue has no message to deliver within check window | Proves this only for the isolated test queue |

**Measurement warning:** `JMSXDeliveryCount` is a delivery-related header/property whose level of support varies across clients/brokers; do not use it as the sole basis for concluding data was processed accurately. When the property is absent, the example prints `n/a`.

Do not turn the final step into a claim that the broker immediately erased every record from disk. It only shows no messages are ready to be received at that moment.

### 6.3. Advanced Exercise: Intentionally Kill the Consumer Before ACK

Modify the program to send only once, keep a fixed queue name for the exercise, and **close the connection or terminate the process after receiving but before committing**. Start a new consumer to receive the message again. Watch the broker and logs:

- How many times was the message dispatched?
- Was it redelivered immediately or after a delay?
- Was `JMSRedelivered` marked?
- With multiple consumers, could the other consumer be chosen?
- When a retry limit is enabled, where does the message go after repeated rollbacks?

In production environments, only perform failure injection using dedicated test queues and synthetic data.

## 7. Reading Metrics in ActiveMQ Classic and Artemis

### 7.1. ActiveMQ Classic

Classic typically exposes counters via JMX, the Web Console, and monitoring tools:

| Common metric | How to interpret | Pitfalls to avoid |
|---|---|---|
| `QueueSize` | Destination/queue depth per Classic's definition | Do not assume it always equals pending-ready or includes every in-flight in all versions |
| `InFlightCount` | Messages dispatched but awaiting acknowledgment | Can include messages sitting in the prefetch buffer |
| `DispatchCount` | Total dispatch attempts | Can rise during redeliveries; not unique business messages |
| `DequeueCount` | Messages removed from the queue via dequeue/ack mechanisms | Do not equate with successful business operations in the DB |
| `EnqueueCount` | Total enqueues into the destination | Does not directly reflect remaining message count |
| `ConsumerCount` | Current number of consumers | Does not indicate how many messages/sec consumers can process |

**Important:** MBeans/metrics can be aggregated or defined differently depending on version and destination type. To draw accurate conclusions, cross-check numbers against a test using known message IDs, verify the broker version, and check the corresponding documentation.

### 7.2. ActiveMQ Artemis

Artemis manages messages by **address/queue** and exposes metrics via its management API/JMX/console:

| Common queue metric | Practical meaning |
|---|---|
| `MessageCount` | Total messages belonging to the queue per Artemis management definition; in operations, verify whether delivering/scheduled items are included in the running version |
| `DeliveringCount` | Messages currently being delivered, awaiting queue acknowledgment |
| `MessagesAdded` | Counter of messages added to the queue |
| `MessagesAcknowledged` | Counter of acknowledged messages |
| `ScheduledCount` | Messages scheduled for later, not yet due for delivery |
| `ConsumerCount` | Number of consumers connected to the queue |

Do not build a universal formula like **`pending = MessageCount - DeliveringCount`** and apply it across every dashboard, because `MessageCount`, scheduled messages, paging, expiry, DLQs, and client statistics have different scopes. Subtraction is only meaningful once you **explicitly verify** that the total metric includes the exact in-flight set being subtracted, with no overlap, sampled at the same instant.

### 7.3. Example of Correctly Interpreting Numbers

Suppose you observe 10 distinct messages entering a test queue over a short window:

- 10 messages were accepted/committed by the broker.
- 4 messages were dispatched to consumers.
- Out of those 4, 3 received ACK/commit; 1 remains unacked.
- 6 messages have not yet been dispatched.

In a **simple logical model without retries/TTL/DLQ**, the breakdown is:

| Group | Count |
|---|---:|
| Pending ready | 6 |
| In-flight, awaiting ACK | 1 |
| ACKed | 3 |
| Total messages ever sent successfully | 10 |
| Total messages incomplete on the queue | 7 |

There is no reason to interpret “4 dispatched” as “4 processed.” Nor should this logical table be treated as the default definition of every metric named `QueueSize` or `MessageCount`.

### 7.4. Monitoring Formulas Used in Proper Context

**At the logical level for one queue over a test window without expiry/DLQ/rollback:**

\[
N_{\text{accepted}} = N_{\text{ready}} + N_{\text{in-flight}} + N_{\text{acknowledged}}
\]

**When retries, expiration, DLQs, subscriptions, and multiple snapshots exist**, this formula is insufficient because different events can increment dispatch counters multiple times and messages can leave the queue for various reasons. To build reliable reconciliation, store `eventId`, group business outcomes by **unique ID**, and cross-reference `sent / delivered / committed / moved-to-DLQ / expired` events.

To measure **ACK rate**, take the difference of a monotonically increasing acknowledgment counter across two samples:

\[
\text{ACK rate} \approx \frac{\Delta \text{AcknowledgedCount}}{\Delta t}
\]

However, ensure the counter did not just reset on a broker restart and that the measurement does not mix different queues or other dequeue types.

## 8. When Acknowledgment Fails: Redelivery, DLQ, and Timeouts

Consider a payment consumer:

```text
M101 -> dispatch -> processing fails -> rollback
     -> wait retry 1 second -> redeliver
     -> processing fails -> rollback
     -> wait retry 2 seconds -> redeliver
     -> limit exceeded -> move to DLQ
```

**DLQ is not a “successful ACK” state.** The message leaves the source queue per dead-letter policy because it could not be processed after a set number of attempts; a separate DLQ queue retains the message for investigation or manual replay.

### 8.1. Example Artemis Configuration

In `broker.xml`, you can define a DLQ address/queue and retry policy:

```xml
<address-settings>
  <address-setting match="orders.in">
    <redelivery-delay>1000</redelivery-delay>
    <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
    <max-redelivery-delay>10000</max-redelivery-delay>
    <max-delivery-attempts>3</max-delivery-attempts>
    <dead-letter-address>DLQ</dead-letter-address>
  </address-setting>
</address-settings>

<addresses>
  <address name="orders.in">
    <anycast>
      <queue name="orders.in"/>
    </anycast>
  </address>
  <address name="DLQ">
    <anycast>
      <queue name="DLQ"/>
    </anycast>
  </address>
</addresses>
```

These are **two configuration sections that must be placed inside their respective parent elements** in `broker.xml`. In the example, queue `orders.in` receives business messages and queue `DLQ` receives messages exceeding delivery attempts per policy. Production systems may use separate dead-letter addresses/queues per business domain, but naming, read permissions, observability, and redrive procedures must be clearly defined.

Items to test:

1. How many times is a failing message delivered (including the first attempt)?
2. Does the delay between attempts match the policy?
3. Once attempts are exhausted, does the message disappear from the source queue and appear in the right DLQ?
4. Does the message retain its business key, failure reason, and enough data for reprocessing?
5. If the worker restarts, is the delivery counter preserved per your configuration and broker version?

Classic has its own redelivery and dead-letter policies, which may depend on client/`RedeliveryPolicy` and `deadLetterStrategy`. Do not copy Artemis XML to Classic or assume identical parameters have identical effects.

### 8.2. Which “Timeout” Can Trigger Redelivery?

Distinguish carefully:

- **Receive wait timeout**: `consumer.receive(5000)` returns `null` when no message arrives; it does not mean a delivered message was rolled back.
- **Business timeout**: the consumer's HTTP/DB call times out; it only affects acknowledgment if the application rolls back, recovers, or lets the session drop.
- **Broken connection detection**: broker/client detects an invalid connection via transport/heartbeat mechanisms and re-manages the delivery.
- **Transaction timeout** (if managed): a transaction can be aborted, triggering redelivery per policy.

Seeing only “timeout” in a log without knowing which kind it is does not prove that message state changed.

## 9. Designing Business Processing for Reliable State

### 9.1. Scenario One: ACKing Too Early Loses Retry Opportunities

A synchronous consumer might be written as:

```java
Session s = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);
Message m = consumer.receive(5_000L);

// If receive returns normally, automatic ACK may already be complete.
// Only afterward does it call the database:
savePaymentToDatabase(m); // May fail, yet the broker will no longer retry.
```

This example illustrates **business ordering** and assumes `consumer` was created from `s`. If failure risk exists after receiving, prefer an ack/transaction strategy tied to handler completion along with recovery/idempotency mechanisms.

### 9.2. Scenario Two: DB Committed, Broker Has Not Received ACK

```text
Broker dispatches M501
  -> Worker writes DB, DB COMMIT succeeds
  -> Worker crashes before JMS COMMIT
  -> Broker redelivers M501
  -> Another worker sees M501 again
```

If the handler executes a payment again without checking for duplicates, it risks double charging. Common solution:

1. Attach a unique, stable `eventId` or transaction ID.
2. Record processed status using a unique constraint/index in the DB; keep business changes and inbox state updates in the **same DB transaction**.
3. If `eventId` was already recorded as successful, skip side effects and ACK JMS for the current delivery.
4. Monitor the DLQ and perform controlled redrives proactively; never blindly replay messages with side effects.

A simple inbox pattern:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
```

Inside the DB transaction, the handler inserts the unique `event_id` and applies side effects only if the insert succeeds. **This is a conceptual outline**; isolation/concurrency, duplicate-key errors, and external interactions like payment gateways must be handled per use case.

### 9.3. Scenario Three: Topic With Subscriptions in Different States

```text
Topic = orders.events

Subscription billing:
  Event E1 -> ACK

Subscription analytics:
  Event E1 -> IN-FLIGHT, unacked

Subscription audit (durable, offline):
  Event E1 -> PENDING
```

A dashboard checking only the billing subscription would draw the incomplete conclusion that “the entire topic has finished processing.” When evaluating pub/sub, **monitor each subscription queue**, not just the aggregate address/topic.

### 9.4. Scenario Four: Low Queue Depth Yet High Latency

If a consumer has a large prefetch, the broker has already dispatched many messages into the client buffer. The ready queue drops, yet messages sit in the local buffer awaiting business execution. Observe simultaneously:

- ready/pending;
- delivering/in-flight;
- ACK or dequeue rate;
- actual handler processing duration;
- age of oldest message and backlog growth rate;
- consumer count and prefetch/credit;
- redelivery, DLQ, scheduled, and paging.

No single metric shows the complete picture.

## 10. Symptom-Based Diagnostic Checklist

| Symptom | Likely state-related cause | What to check next |
|---|---|---|
| Ready queue grows continuously | Messages arrive faster than dispatch/consume rate | Consumer count, filter/selector, flow control, connect errors, throughput |
| Ready is low, but in-flight is high | Messages dispatched, sitting in buffer or slow handler | Prefetch, DB/HTTP processing, uncommitted transactions |
| Dispatch rises fast, ACK rises little | Retries or consumer failing to acknowledge | Rollback/error logs, dead-letter policy, processing time |
| Message repeats after restart | Previous delivery not committed/ACKed or producer re-sent | `JMSRedelivered`, `eventId`, commit logs, connection failover |
| Source queue drops, yet business work did not succeed | Early ACK, expiry, or moved to DLQ | ACK mode, DLQ, expiry address, application audit |
| On a topic, one subscriber receives while another does not | Each subscription has its own queue/lifecycle | Durable subscription, selector, online/offline, multicast routing |
| Broker shows a different message count from manual subtraction | Metrics have different scopes; scheduled/paging and racing snapshots | Version docs, JMX/management definitions, synchronized snapshots |

## 11. Structured Observation Lab

Set up a queue `demo.states`, one producer, and one consumer, then run each scenario. Save the `eventId` for every message and capture management snapshots before and after each step.

| Scenario | State outcome to demonstrate |
|---|---|
| Send 5 messages with no consumer running | Messages are pending, no consumer ACK yet |
| Start one consumer with prefetch 1, receive without ACK | One message enters in-flight; the rest remain pending |
| Roll back the in-flight message | Message does not complete; broker schedules or executes redelivery |
| Receive again and commit | Message is ACKed; not redelivered from that queue under normal conditions |
| Close connection before ACK | Unacknowledged delivery must be reprocessed per broker policy and state |
| Run two consumers with large prefetch | More in-flight messages can exist than actively executing handlers |
| Use a failing message that always rolls back up to DLQ limit | Message leaves source queue and appears in DLQ; never marked as business success |
| Durable topic with two subscriptions, one offline | One subscription ACKs while the other retains backlog |

**How to log results:** for each `eventId`, record timestamps for publish, dispatch, business processing, rollback/commit, redelivery, DLQ move, and consumer name. Compare the event log against broker metrics to learn the exact metric definitions in your environment.

## 12. Misconceptions to Eliminate

**“Producer finished `send()` means the consumer processed it.”** False: the message may only be in the queue, or the send transaction may not even be committed yet.

**“Ready queue = 0 means all messages are ACKed.”** False: many messages could be in-flight, scheduled, expired, or already moved to the DLQ.

**“Broker dispatched means the `onMessage` callback ran.”** False: the message may still be sitting in the prefetch buffer.

**“ACK proves the database committed.”** False: JMS has no automatic knowledge of business outcomes outside the broker.

**“Rollback always immediately redelivers to the same consumer.”** False: it depends on policy, delay, topology, sessions, prefetch, and consumer selection.

**“Once a message is ACKed, all bytes disappear from disk instantly.”** False: delivery responsibility ends logically; storage reuse/cleanup may occur later.

**“The same metric name in Classic and Artemis uses the same formula.”** Never assume this; verify exact broker version, queue scope, and each counter's meaning.

## 13. Self-Check Questions

1. When `QueueSize` drops and `InFlightCount` rises, can you conclude orders have finished paying? Why?
2. With a `CLIENT_ACKNOWLEDGE` session that received two messages, what does calling `acknowledge()` on the second message do?
3. Why are a successful producer commit and a consumer seeing `JMSRedelivered=false` still insufficient to guarantee “exactly once business processing”?
4. On a topic with three durable subscribers—one ACKed and two offline—describe the corresponding message state for each subscription.
5. A consumer updates the DB successfully then crashes before JMS commit. How will you use `eventId`, a unique constraint, and ACK logic to prevent duplicate side effects?
6. Design a monitoring dashboard combining ready, delivering, ACK rate, DLQ, and message age to detect a stalled consumer.

## 14. Official References

- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/) — message delivery, acknowledgment, and session transaction semantics; check against the API edition in use (`javax.jms` or `jakarta.jms`).
- [ActiveMQ Classic – What is the prefetch limit for?](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for) — prefetch mechanism and dispatched messages.
- [ActiveMQ Classic – Redelivery Policy](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling) — redelivery, poison ACK, and DLQ.
- [ActiveMQ Classic – JMX](https://activemq.apache.org/components/classic/documentation/jmx) — destination management and queue metrics.
- [ActiveMQ Artemis – Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html) — addresses, anycast, multicast, and subscription queues.
- [ActiveMQ Artemis – Message Redelivery and Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html) — rollback, redelivery delay, delivery count, and DLQ.
- [ActiveMQ Artemis – Management](https://artemis.apache.org/components/artemis/documentation/latest/management.html) — inspecting queues, management API, and counters.

**Takeaway:** Pending means **not yet distributed in an unacked delivery attempt**; in-flight means **dispatched, awaiting final broker confirmation**; ACKed means **the receive attempt was confirmed per JMS/transaction rules**. When evaluating system health, always combine broker state with business outcomes, individual subscriptions, and retry/DLQ policies.
