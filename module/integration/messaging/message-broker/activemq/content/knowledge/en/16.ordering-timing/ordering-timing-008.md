# Classic Scheduled Messages with schedulerSupport and AMQ_SCHEDULED_*

> **Chapter:** Ordering and Timing  
> **Applies to:** Apache ActiveMQ **Classic**, primarily via the Classic/OpenWire JMS client (`org.apache.activemq`). This is a Classic-specific scheduling feature; do not apply this configuration directly to Artemis.  
> **Objectives:** Enable the scheduler on the broker, set `AMQ_SCHEDULED_DELAY`, `AMQ_SCHEDULED_PERIOD`, `AMQ_SCHEDULED_REPEAT`, and `AMQ_SCHEDULED_CRON` properties accurately, verify when messages are emitted, understand boundaries with transactions, TTL, retries, and ordering, and design safe scheduling for business workflows.

## 1. Problem: Send Now, Process No Earlier Than a Desired Time

Suppose an application receives a payment-reminder request, yet wants the consumer to start processing only **after 30 seconds**. A wasteful approach is having the producer spawn a thread and `Thread.sleep(30000)` before sending. That puts the schedule in application JVM memory: if the instance crashes, in-memory schedules can vanish.

ActiveMQ Classic has a **Job Scheduler** running on the broker side. The producer sends an ordinary JMS message accompanied by special **scheduled properties**. When the scheduler is enabled, the broker recognizes that the message must **be held back** and dispatched to the destination only when due.

```mermaid
sequenceDiagram
    participant P as Java producer
    participant B as ActiveMQ Classic broker
    participant S as Broker job scheduler
    participant Q as Queue reminders.send
    participant C as Consumer

    P->>B: send(message, AMQ_SCHEDULED_DELAY=30000)
    B->>S: Store scheduled job
    B-->>P: Send/transaction accepted
    Note over S: Wait until due per scheduler
    S->>Q: Publish message to target destination
    Q->>C: Dispatch when consumer is available
    C-->>Q: Ack/commit after processing
```

Separate three timestamps:

1. **Accepted/committed:** the broker accepts the send call per the JMS contract; if sent inside a local JMS transaction, `commit()` must be called.
2. **Scheduled fire:** the scheduler reaches the due time and publishes the message to the target destination.
3. **Business completion:** the consumer actually receives, processes, and successfully acks/commits.

**Becoming due does not mean completing on time.** If consumers are offline, queue backlog is large, the broker is busy, or the network fails, step 3 happens late. A scheduler does not replace SLA monitoring and business deadlines.

## 2. Prerequisite: Enabling `schedulerSupport` on the Classic Broker

In the `activemq.xml` configuration file actually loaded by the broker, set `schedulerSupport="true"` on the `<broker>` element:

```xml
<!-- Configuration snippet for ActiveMQ Classic, merged into existing broker. -->
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="classic-orders"
        persistent="true"
        schedulerSupport="true">

    <!-- Remaining sections such as persistenceAdapter,
         destinationPolicy, systemUsage, transportConnectors,
         plugins, and security must still be configured separately. -->

</broker>
```

**Do not replace the entire deployment configuration with this abbreviated snippet.** Practical steps:

1. Identify the exact Classic broker and `activemq.xml` file in use, including under Docker/Kubernetes.
2. Add the `schedulerSupport="true"` attribute to `<broker>`; preserve the environment's connectors, persistence, security, and usage limits.
3. Validate XML/schema syntax in a test environment.
4. Restart the broker per deployment procedure and read startup logs to confirm the scheduler initialized.
5. Send a delayed message **with no consumer running**, and verify it arrives in the queue at the right time.
6. Start a consumer and reconcile `sendAt`, message appearance time, `receiveAt`, and ack.

**Do not infer from `producer.send()` throwing no exception that the scheduler is enabled.** If the broker or client/protocol does not recognize the properties, the message may be treated as an immediate send or behave differently by version. Test both scheduler-enabled and scheduler-disabled cases with the same workload.

### 2.1. Scheduler Store and Recovery Capability

A scheduled entry can outlive a single producer connection. With persistence and a supported job scheduler store configured, the broker persists scheduled jobs into scheduler-managed storage. Distinguish:

- **Message store/queue:** stores messages that have reached the destination and await dispatch/ack.
- **Scheduler job store:** tracks pending schedules not yet due, recurring schedules, and job state.
- **Client buffer:** producer/consumer-side state; not the broker's schedule storage.

For production setups, verify the scheduler store path/configuration for your Classic version, write permissions, disk capacity, and restart recovery behavior. **Merely flipping the flag is not proof that schedules survive a crash**; use persistent messages, configure storage properly, and test fault injection.

### 2.2. Send Permissions and Quotas Still Apply

If a service has permission to send to `reminders.send`, it can create many future jobs by setting properties. Therefore, manage:

- Who is allowed to schedule to which destination?
- How many jobs are pending, earliest/latest due times, and job creation rate?
- Are high repeat counts or infinite schedules permitted?
- Does the scheduler store have quotas, disk alerts, and cleanup runbooks?
- When a tenant cancels a schedule, who is authorized to touch scheduler jobs?

Selectors and queue names do not replace authorization; never let users pass arbitrary CRON strings without validation.

## 3. The Four `AMQ_SCHEDULED_*` Properties and Required Data Types

The Classic client defines constants in `org.apache.activemq.ScheduledMessage`:

| Exact Property | JMS Type | Role | Example |
|---|---|---|---|
| `AMQ_SCHEDULED_DELAY` | `long` | Delays the first delivery in milliseconds | `30000L` |
| `AMQ_SCHEDULED_PERIOD` | `long` | Interval between repeats in milliseconds | `10000L` |
| `AMQ_SCHEDULED_REPEAT` | `int` | Number of repeats following the initial delivery | `3` |
| `AMQ_SCHEDULED_CRON` | `String` | CRON-style schedule expression understood by Classic scheduler | `"0 * * * *"` |

Use the **exact setter**: `setLongProperty` for delay/period, `setIntProperty` for repeat, and `setStringProperty` for cron. Do not use `setStringProperty("AMQ_SCHEDULED_DELAY","30000")` and expect the broker to reliably coerce it to a number.

```java
import org.apache.activemq.ScheduledMessage;

message.setLongProperty(
        ScheduledMessage.AMQ_SCHEDULED_DELAY, 30_000L);
```

### 3.1. One-Shot Delay: `DELAY` Only

```java
message.setLongProperty(
    ScheduledMessage.AMQ_SCHEDULED_DELAY, 30_000L);
```

This is the choice for a 30-second reminder email or an application-driven scheduled retry. Omitting `PERIOD` and `REPEAT` means only one scheduled firing occurs for that message.

### 3.2. Fixed Repeat: `DELAY` + `PERIOD` + `REPEAT`

```java
message.setLongProperty(
    ScheduledMessage.AMQ_SCHEDULED_DELAY, 5_000L);
message.setLongProperty(
    ScheduledMessage.AMQ_SCHEDULED_PERIOD, 10_000L);
message.setIntProperty(
    ScheduledMessage.AMQ_SCHEDULED_REPEAT, 3);
```

Under standard Classic scheduler interpretation: there is **one initial firing** after roughly 5 seconds, followed by **three subsequent repeats** roughly 10 seconds apart—four scheduled firings total. When measuring, however, separate **scheduler fire count**, **consumer delivery count**, and **successful business execution count**: rollbacks/redeliveries can make total `receive` calls exceed fire count.

Avoid using `REPEAT` without a positive `PERIOD`. When accepting external inputs, validate `delay >= 0`, `period > 0` when repeating, and `repeat` within business limits; do not rely on negative/boundary values to control schedules unless verified against the exact version documentation.

### 3.3. Calendar-Based Schedule: `CRON`

```java
message.setStringProperty(
    ScheduledMessage.AMQ_SCHEDULED_CRON, "0 * * * *");
```

This five-field expression means running at the **top of every hour** as Classic's scheduler interprets cron. It suits calendar times like the start of every hour, distinct from an interval “every 60 minutes from send time.”

**CRON here is not Quartz cron with a seconds field or full Linux crontab extensions.** Classic uses the parser and expression syntax documented for ActiveMQ Classic; stick to simple expressions and verify directly against the target broker environment. Do not prepend a seconds field.

### 3.4. Other Combinations Must Be Tested Separately

Classic can combine CRON with delay/period/repeat properties in certain cases to build complex firing sequences. Before using them:

- Verify whether “each CRON match spawns a new repeat series” holds in your running Classic version.
- Calculate peak emission rate if series overlap.
- Define when to stop and when to clean up scheduled jobs.
- Write tests counting fires over time, especially when CRON falls near restarts or clock changes.

**Do not combine CRON with PERIOD/REPEAT in basic examples.** Both mechanisms are presented independently to avoid unexpected schedule explosions.

## 4. Detailed Timeline: When Does the Queue Receive the Message?

A producer sends message `REM-42` at reference time `t0` with `AMQ_SCHEDULED_DELAY=30000`:

```text
t0: producer.send() / transaction commit
    |
    | scheduler holds job; target queue may still be empty
    |
t0 + ~30s: scheduler emits into reminders.send
    |
    | backlog / prefetch / dispatch / network
    v
tReceive: consumer.receive() returns Message
    |
    | DB call / business validation
    v
tCommit: JMS acknowledge / commit
```

Concepts to distinguish:

| Moment | Meaning | Directly Controlled by `DELAY`? |
|---|---|---|
| Producer send | JVM called `send` | No |
| Producer/JMS transaction commit | Send command confirmed in transaction | No |
| Scheduler due time | Broker reaches due time and attempts to emit message | **Yes**, per scheduling semantics |
| First dispatch | Broker delivers message to an eligible consumer | No, depends on broker/client |
| Business completion | Side effect completed and acked | No, depends on handler/DB |
| Business deadline | E.g., “do not send email after 23:00” | **Must check yourself**; delay does not replace deadline |

If a scheduled message becomes due while the queue has no consumers, the message waits in the queue per delivery/persistence policy. If consumers are busy, the deadline can slip. Hence **a scheduler is a “do not process before the permitted time” mechanism, not a real-time guarantee**.

### 4.1. Send Transaction: `send` Does Not Mean the Job Was Committed

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);

producer.send(scheduledMessage);

// If rolled back before commit, the job must not be considered successfully scheduled.
session.commit();
```

In a transacted Session, only after `session.commit()` succeeds is there a basis to treat the send as confirmed. If `commit()` times out or loses connection, the outcome can be **unknown from the producer's standpoint**; manage `scheduleId`/idempotency if retrying so you do not create duplicate jobs.

### 4.2. TTL/Expiration: Do Not Accidentally Make a Schedule Longer Than the Message Lifetime

`DeliveryMode.PERSISTENT` and `AMQ_SCHEDULED_DELAY` are two separate concerns. `MessageProducer.setTimeToLive(...)`/`JMSExpiration` governs message validity lifetime. If TTL is configured shorter than the scheduler wait duration, a message may **no longer be valid when due**; exact expiration behavior depends on Classic broker/version and policy.

In one-shot tests, you can set TTL to 0 (no producer-imposed expiration) and check the business deadline yourself on the consumer. In production, if you need a delivery time limit, establish an explicit policy: what the business deadline is, and how overdue messages are audited or routed to expiry/DLQ.

### 4.3. JMS Topic: Subscriber Existence at Fire Time Matters Too

For scheduled messages sent to a **Topic**:

- Producer sends at `t0`; scheduler publishes to the topic at `tDue`.
- A **non-durable subscriber** receives it only if its subscription matches at the moment the topic publishes/delivers per provider semantics.
- A **durable subscription** must be registered before the point when messages must be retained while the subscriber is offline.
- A scheduled topic does not turn a Topic into an arbitrarily replayable event store.

If you expect each service group to get a copy, ensure subscriptions genuinely exist before the scheduler fires. If you only need one worker to process a job, usually choose a queue over a topic.

## 5. Java JMS: One-Shot Send After a Delay

The example uses ActiveMQ Classic's `activemq-client` with the `javax.jms` API, and illustrative transport endpoint `tcp://127.0.0.1:61616`. Do not mix Classic's `org.apache.activemq.ScheduledMessage` class into an Artemis client or another `jakarta.jms` artifact without verifying support/namespace.

```java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ScheduledMessage;

public final class DelayedReminderProducer {

    public static void main(String[] args) throws JMSException {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(
                        "tcp://127.0.0.1:61616");

        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("reminders.send");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                    producer.setTimeToLive(0L); // Test: no producer TTL.

                    TextMessage message =
                            session.createTextMessage("REM-42");
                    message.setStringProperty(
                            "scheduleId", "schedule-42");
                    message.setStringProperty(
                            "eventId", "reminder-42-once");
                    message.setLongProperty(
                            "publishedAtEpochMs",
                            System.currentTimeMillis());

                    message.setLongProperty(
                            ScheduledMessage.AMQ_SCHEDULED_DELAY,
                            30_000L);

                    try {
                        producer.send(message);
                        session.commit();
                        System.out.println(
                                "Scheduled one-shot: schedule-42, JMSMessageID="
                                        + message.getJMSMessageID());
                    } catch (JMSException | RuntimeException error) {
                        try {
                            session.rollback();
                        } catch (JMSException rollbackError) {
                            error.addSuppressed(rollbackError);
                        }
                        throw error;
                    }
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
```

**What to verify by testing:**

1. `schedulerSupport` is enabled on the broker, matching endpoint, Classic client, and queue `reminders.send`.
2. Before the due time, the consumer does not receive the message; the job may not yet count toward queue pending.
3. After roughly 30 seconds, the message is published to the queue and becomes receivable by the consumer.
4. Producer's `session.commit()` is the JMS send transaction, **not** the consumer's ack.
5. `eventId` is used to deduplicate on sender retry; `JMSMessageID` can change if the application sends a new message.

### 5.1. Consumer Measuring Latency from Send to Receive

```java
import javax.jms.Connection;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ReminderConsumer {

    public static void main(String[] args) throws JMSException {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(
                        "tcp://127.0.0.1:61616");
        Connection connection = factory.createConnection();

        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("reminders.send");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    connection.start();

                    Message message = consumer.receive(45_000L);
                    if (message == null) {
                        System.out.println("No delivery within 45s");
                        return;
                    }

                    try {
                        if (!(message instanceof TextMessage)) {
                            throw new IllegalArgumentException(
                                    "Expected TextMessage");
                        }
                        long now = System.currentTimeMillis();
                        long sentAt =
                                message.getLongProperty("publishedAtEpochMs");
                        System.out.printf(
                                "body=%s scheduleId=%s eventId=%s "
                              + "elapsedMs=%d redelivered=%s%n",
                                ((TextMessage) message).getText(),
                                message.getStringProperty("scheduleId"),
                                message.getStringProperty("eventId"),
                                now - sentAt,
                                message.getJMSRedelivered());

                        // Production: check deadline and process idempotently
                        // in DB before committing JMS.
                        session.commit();
                    } catch (JMSException | RuntimeException error) {
                        try {
                            session.rollback();
                        } catch (JMSException rollbackError) {
                            error.addSuppressed(rollbackError);
                        }
                        throw error;
                    }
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
```

Because the demo producer and consumer run on the same local machine, `elapsedMs` is adequate for rough observation. In distributed systems, **clock skew** across JVMs can distort epoch subtraction. To measure individual phases accurately, add broker scheduler timestamps/metrics, synchronize clocks, and measure round-trip/handler durations using a monotonic clock (`System.nanoTime()`) within the same process.

### 5.2. Execution

1. Start the test Classic broker with `schedulerSupport=true`.
2. Start `ReminderConsumer` first so it waits up to 45 seconds.
3. Run `DelayedReminderProducer` in another process.
4. Observe the producer exit promptly after send/commit, and the consumer receive ~30 seconds after publish, plus scheduling and dispatch latency.
5. If the consumer returns `null` after 45 seconds, inspect scheduler/queue/connection rather than assuming the message vanished.

There is no need to call `connection.start()` on a **send-only producer**; the consumer needs `start()` to enable delivery.

## 6. Java JMS: Sending on a Fixed Interval

When an action must repeat a finite number of times, combine initial delay, period, and repeat.

```java
import org.apache.activemq.ScheduledMessage;

// This snippet runs inside a valid JMS transacted Session + producer.
TextMessage message =
        session.createTextMessage("CHECK_PAYMENT_WINDOW");

message.setStringProperty("scheduleId", "check-payments-202");
message.setLongProperty(
        ScheduledMessage.AMQ_SCHEDULED_DELAY, 5_000L);
message.setLongProperty(
        ScheduledMessage.AMQ_SCHEDULED_PERIOD, 10_000L);
message.setIntProperty(
        ScheduledMessage.AMQ_SCHEDULED_REPEAT, 3);

producer.send(message);
session.commit();
```

Expected timeline in a typical configuration:

```text
send / commit
   |  5s       10s          10s          10s
   v           v            v            v
  fire #1 --> fire #2 --> fire #3 --> fire #4
```

After `fire #4`, no further jobs should fire from this schedule. This is a **finite repeating schedule**, not a guarantee that exactly four business transactions will succeed:

- If a consumer rolls back, an individual fire may be redelivered.
- If a consumer restarts, a fire may be reprocessed depending on ack/transaction.
- If the broker slows under load, firings can drift from calculated marks.
- If the message expires or the schedule is cancelled, delivery count may be fewer than expected.

### 6.1. The Idempotency Trap with Repeating Messages

For a one-shot message, using `eventId="reminder-42-once"` as a dedup key makes sense. However, if a producer creates **one scheduled message with `REPEAT=3`** and sets **the same `eventId="check-payments-202"`**, subsequent firings can carry **that identical property**.

If the consumer runs:

```sql
INSERT INTO processed_events(event_id)
VALUES ('check-payments-202')
ON CONFLICT DO NOTHING;
```

then after the first fire, the next three firings can easily be treated as duplicates and skipped. That is a **contract design bug**, not a scheduler bug.

Distinguish:

- `scheduleId`: ID of the **schedule**, constant across all firings.
- `occurrenceId`: ID of **one logical trigger**, which must differ across distinct planned fires yet remain stable across redeliveries of that same fire.
- `JMSMessageID`: provider transport ID; **do not use by default as a business occurrence ID** across retries/republishes.

**Safe design when each repetition is an independent business action:** have an application scheduler/outbox create a **separate message per occurrence** with an explicit `occurrenceId`, then send each message as a one-shot delay. If you still use broker-side `REPEAT`, prove that the consumer derives a stable occurrence per contract with proper time/window bounds, avoiding deriving it from actual receipt time and causing duplicates when delayed deliveries cross window boundaries.

### 6.2. Testing Repeat Differently from Testing Redelivery

In the four-fire example, first have the consumer **commit every message** and count four deliveries before testing rollbacks. Then enable rollback for one firing and watch `JMSRedelivered`/delivery count. Never infer from “received 5 times” that the scheduler fired 5 times: the fifth delivery may be a **redelivery of an earlier fire**.

## 7. Java JMS: CRON Schedules on the Classic Broker

Choose CRON when conditions follow **wall-clock calendar times**, not “every N milliseconds since producer send.”

```java
import org.apache.activemq.ScheduledMessage;

TextMessage message =
        session.createTextMessage("HOURLY_STATUS_CHECK");

message.setStringProperty("scheduleId", "hourly-check-v1");
message.setStringProperty(
        ScheduledMessage.AMQ_SCHEDULED_CRON, "0 * * * *");

producer.send(message);
session.commit();
```

`"0 * * * *"` is a five-field pattern to fire at the top of each hour per the scheduler. `"15 9 * * *"` expresses 09:15 daily under standard Classic cron rules. Always verify what the target broker version's parser accepts.

### 7.1. Timezone, DST, and System Clock

CRON schedules depend on how the broker interprets **time and timezone**, not the timezone in the browser or producer JVM. If the broker runs in UTC, the producer is in Vietnam, and the requirement is “09:15 Vietnam time,” specify the business contract's timezone explicitly.

Example:

```text
Business requirement:
  09:15 Asia/Ho_Chi_Minh every day

Insufficient:
  Producer sets "15 9 * * *" while broker runs UTC
  -> actual execution may be 09:15 UTC, not 09:15 Vietnam time.
```

For local schedules subject to DST, define a policy for **non-existent** or **repeated** hours on transition days. Do not assume cron solves every timezone or catch-up issue when the broker was offline. For financially impactful jobs, persist business timezone, window ID, and execution audit in a database or dedicated schedule coordinator.

### 7.2. CRON Does Not Guarantee Firing While the Broker Was Down

If the broker is stopped right at 09:15 and restarted at 10:00, you cannot assume the scheduler will automatically catch up all missed occurrences per business rules. Test your Classic version, how the scheduler store recovers, and how cron jobs are rescheduled.

**Design decision:** if you must “never miss a daily billing cycle,” persist durable keyed occurrences in a DB and run reconciliation. Broker CRON works for finite or tolerance-flexible periodic tasks, not as a replacement for a business schedule manager with explicit audit and catch-up.

### 7.3. Risk of Overlapping or Excessive CRONs

For a long-lived CRON job, each firing can emit a new message. Consider how `"*/1 * * * *"` running every minute emits thousands of messages in just a few days. Enforce caps on job counts, ownership, retention/cancellation plans, and monitoring; never let tenants submit overly dense expressions or unexpired jobs without approval.

## 8. Scheduled Messages and Queue Order: No Send-Time FIFO Promise

A plain queue does not force scheduled messages into a fixed order based on `producer.send`.

Suppose:

```text
t=00s  Producer sends A, delay 30s
t=01s  Producer sends B, no delay
t=05s  Consumer receives B
t=30s  Scheduler emits A
t=31s  Consumer receives A

Send order:    A -> B
Receive order: B -> A
```

This is **intentional scheduler behavior**. Message A is not yet eligible for delivery while B is already sitting in the queue ready to dispatch.

### 8.1. Why Processing Order Also Differs from Fire Order

Even when the scheduler emits two messages in order, there are still:

- Multiple consumers sharing one queue and processing concurrently.
- ActiveMQ Classic prefetch holding messages in-flight on clients.
- `Session.rollback()`, redelivery, and Poison ACK/DLQ.
- Message priority, selectors, expiration, and broker failover.
- A due scheduler job whose target destination is throttled by flow control or has offline consumers.

Thus you must separate **send order, scheduled-fire order, dispatch order, and business-completion order**.

### 8.2. Need Processing by Business Sequence?

If `OrderCreated` and `OrderCancelled` require strict per-`orderId` ordering, do not rely on delays as a safe reordering mechanism. Consider:

1. `eventSequence` or `aggregateVersion` in the payload.
2. Idempotency and optimistic locking/version checks in the DB.
3. `JMSXGroupID` for per-key grouping, mindful of failover/rebalancing caveats.
4. A state machine deciding whether late-arriving events remain valid.
5. Testing and measuring late-arrival, retry, and replay cases.

Business completion order is not guaranteed merely by sequential producer sends or on-time scheduler firings.

## 9. Cancelling and Administering Scheduled Jobs

Scheduled messages can be cancelled before they become due, yet **cancelling an unfired job** differs from **deleting a message already emitted to the queue**. Classic provides scheduler management mechanisms to browse, delete, or manage scheduled jobs via management destinations/APIs supported in the deployed version.

### 9.1. Three States to Distinguish

| State | Where It Lives | Corresponding Cancellation Action |
|---|---|---|
| Job waiting in scheduler | Broker scheduler store | Cancel scheduled job via management API/command |
| Job fired, message waiting in queue | Destination queue | Business cancellation/correction must handle the queue message, not just the job |
| Message already received by consumer | In-flight / DB workflow | Needs cancellation token or idempotent state check in consumer |

That is why “cancelled schedule in UI” does not necessarily stop a consumer from sending an email if the job was already dispatched.

### 9.2. Designing Business-Level Schedule Cancellation

Suppose a user cancels a payment reminder:

1. Save `scheduleId` and status `CANCELLED` in the database inside a transaction.
2. If the job has not fired yet, use scheduler administration when permitted to cancel it.
3. The consumer checks schedule status or a cancellation token **before executing side effects**.
4. For messages already in the queue, the consumer records “skipped due to cancellation” and acks/commits per contract.
5. If cancellation races with firing, DB state + version/idempotency determines the business outcome.

Do not grant scheduler-admin privileges to every producer account. Enforce least privilege, auditing, and reconciliation for missing jobs or timed-out cancellations.

### 9.3. Redelivery and Copying Messages: Avoid Accidental Rescheduling

A consumer that receives a scheduled message and republishes it to another queue can **accidentally carry over `AMQ_SCHEDULED_*` properties** if it copies all properties blindly. The new message may then be scheduled **a second time** instead of sent immediately.

Create a fresh JMS Message, copy only **allowlisted business properties**, and **never copy scheduler-control properties** unless the business intentionally creates a new schedule.

```java
// When forwarding a message: create a new message and copy only business metadata.
TextMessage outbound =
        session.createTextMessage(
                ((TextMessage) inbound).getText());

outbound.setStringProperty(
        "eventId", inbound.getStringProperty("eventId"));
outbound.setStringProperty(
        "scheduleId", inbound.getStringProperty("scheduleId"));

// Do not automatically copy AMQ_SCHEDULED_DELAY/PERIOD/REPEAT/CRON.
producer.send(outbound);
```

If you genuinely need to reschedule, create a **new schedule** with an explicit `scheduleId`, max attempts, deadline, and audit rather than accidentally reusing old metadata.

## 10. Commonly Misunderstood Interactions

### 10.1. Scheduled Delivery ≠ Redelivery/Backoff on Consumer Error

| Mechanism | Triggered By? | Purpose |
|---|---|---|
| `AMQ_SCHEDULED_DELAY` | **Producer** before send | Deliver a message after a delay |
| `AMQ_SCHEDULED_PERIOD/REPEAT` | Producer before send | Emit repeatedly on a schedule |
| `AMQ_SCHEDULED_CRON` | Producer before send | Emit at calendar schedule marks |
| Classic client `RedeliveryPolicy` | Consumer rollback/recover/unacked | Retry an **already-delivered message** |
| Classic broker `RedeliveryPlugin` | Dead-letter path per plugin | Can schedule resends back to the original destination |
| DLQ/dead-letter strategy | Broker policy | Isolate messages that fail processing |

Once dispatched to a consumer, a scheduled message can still roll back/redeliver and land in the DLQ. **Do not conflate consumer retry count with `AMQ_SCHEDULED_REPEAT`.** Repeat is scheduled firing count, whereas redelivery is retry count because delivery/ack did not finish.

### 10.2. Scheduled Messages Are Not Millisecond-Exact Timers

`AMQ_SCHEDULED_DELAY=1000` instructs the broker to schedule around 1 second, with no guarantee that a consumer starts processing at exactly `t0+1000ms`. Sources of delay include:

- Busy scheduler thread, queue backlog, or slow storage.
- Broker restart/failover, network reconnect.
- JVM GC pauses or disk pressure.
- Offline consumers, prefetch/ack/window behavior.
- Clock jumps/timezone shifts with CRON.

For ordinary reminders, measuring **lateness distribution** is sensible; for strict financial deadlines, maintain DB source of truth, reconciliation, and overdue handling rules.

### 10.3. Do Not Use `AMQ_SCHEDULED_*` for Authorization or Anti-Spam

Anyone permitted to send to a queue and control scheduled properties can exhaust scheduler resources. Enforce application request validation, cap delay/repeat/cron bounds, apply rate limits, authentication, publish permissions, and broker quotas. A `tenantId` message property provides no security isolation if multiple tenants share publish/consume rights on the same destination.

## 11. Operations and Inspection: Pending Scheduler Jobs Differ from Pending Queue Messages

### 11.1. Dashboards Should Track Two Domains

**At the scheduler:**

- Pending job count, active repeating/CRON job count.
- Earliest due time, firing lateness vs. planned time.
- Scheduler store disk usage/health.
- Job creation/removal rate, firing errors, and post-restart recovery.

**At the destination and consumer:**

- Queue enqueue/pending/in-flight counts, message age, and consumer count.
- JMS ack/rollback, redelivery, DLQ, and business processing latency.
- Rate of messages processed past their business deadline.
- Unique occurrences actually completed (`occurrenceId`).

A dashboard showing only `QueueSize` misses **every job waiting inside the scheduler**. When the queue is empty and users ask “where is my schedule?”, check the job scheduler before concluding the producer never sent it.

### 11.2. Sample Log for Reconciliation

```text
scheduleId=schedule-42
eventId=reminder-42-once
destination=reminders.send
requestedDelayMs=30000
producerCommittedAt=2026-11-17T08:00:00Z
scheduledFireObservedAt=2026-11-17T08:00:30.2Z
consumerReceivedAt=2026-11-17T08:00:30.4Z
businessCommittedAt=2026-11-17T08:00:31.1Z
status=COMPLETED
```

This illustrates **fields worth observing**, not a log automatically emitted in full by Classic. If timestamps come from multiple hosts, synchronize clocks and indicate the timestamp source. `scheduledFireObservedAt` may come from management instrumentation or a dedicated probe rather than being inferred directly from `JMSTimestamp`.

### 11.3. Minimum Capacity Planning

Let:

- `R` = new schedules per minute.
- `D` = average minutes each job waits.
- `K` = average firings per job.
- `S` = message/metadata size and scheduler overhead (measured empirically).

Steady-state pending job backlog follows Little's law when arrival rate and delay are steady: **pending jobs ≈ R × D**. Then account for firings per job and destination load: **output rate ≈ R × K** long-term for finite schedules in steady state. For unbounded CRON, `K` is not fixed; compute separately from active job count and cron frequency.

For example, 100 schedules/minute with an average 60-minute delay yields roughly **6,000 pending scheduled jobs**. This estimates only count, **not raw disk bytes**: storage layout, indexes, batching, repeats, persistence, and metadata overhead must be benchmarked.

## 12. Verifiable Experiment Suite

Run on an **isolated staging ActiveMQ Classic broker**, with test data, exact client/version/protocol, and management visibility. Keep all test jobs in namespace `test.scheduled.*`; never run continuous CRON test jobs in production.

### Lab A — Toggling Scheduler Support

1. Run a Classic test broker with `schedulerSupport=true`.
2. Send a persistent one-shot 10-second delay to `test.scheduled.once`.
3. Confirm the consumer does not receive it before due, then receives it afterward.
4. On a **separate test broker**, disable scheduler and repeat the exact same send.
5. Record actual behavior and logs: is the message delivered immediately, rejected, or handled differently per version?

**Pass:** proves the broker must understand scheduler properties. Do not accept mere Java `send` success as proof.

### Lab B — Delay + Period + Repeat

1. Send a message with `DELAY=2000`, `PERIOD=3000`, `REPEAT=3`.
2. Have the consumer commit all deliveries so no redeliveries occur.
3. Record all four receive timestamps, compute intervals, and verify observed fire count.
4. After the final fire, wait another period and verify no extra firings occur.
5. Enable rollback on one delivery in a separate test and compare repeat vs. redelivery.

**Pass:** distinguishes four scheduled firings from potentially more than four consumer deliveries during retries.

### Lab C — CRON and Timezone

1. Pick a simple CRON expression with an upcoming fire near test time.
2. Record broker timezone and system clock.
3. Send the cron message; verify due time and consumer receipt.
4. Test with two different broker timezone configs or analyze offsets relative to UTC.
5. Verify how many CRON fields the broker parser accepts.

**Pass:** avoids confusing “09:15 broker time” with “09:15 client time,” backed by timestamp and timezone evidence.

### Lab D — Restart While Jobs Are Pending

1. Send a persistent one-shot with ~60–120 seconds delay and commit.
2. Confirm the scheduler holds the unfired job.
3. Gracefully stop the test broker and restart it before due time.
4. Monitor job recovery, destination enqueue, and consumer receipt.
5. If the job disappears or fires unexpectedly, check scheduler store, persistence, recovery logs, and version.

**Pass:** verifies recovery on your **actual setup**, rather than assuming from `persistent=true`.

### Lab E — Sending in a JMS Transaction Then Rolling Back

1. Producer uses a transacted Session to create a scheduled message with a 15-second delay.
2. Call `producer.send(message)` then `session.rollback()`, without committing.
3. Wait past the delay and verify no scheduled delivery occurs.
4. Repeat with the same payload in a new transaction and `commit()`.

**Pass:** proves commit is required for sends under local JMS transactions; rollback must not leave an accepted schedule.

### Lab F — TTL and Business Deadline

1. On the test broker, send a message whose delay exceeds its chosen TTL.
2. Observe whether the message fires, expires, or follows broker policy.
3. Send another message with TTL=0 but carrying property `businessDeadlineEpochMs`.
4. Have the consumer read the deadline and decide skip/ack if overdue per policy.

**Pass:** separates broker-level expiration from application-enforced business deadlines.

### Lab G — Cancelling Close to Fire Time

1. Create a scheduled job with `scheduleId` and a delay long enough to observe.
2. Locate the scheduled job via the management mechanism supported by your running version.
3. Cancel the job before due and verify it does not fire.
4. Repeat right near due time to observe the race between cancel and enqueue.
5. Have the consumer check DB cancellation state before side effects.

**Pass:** understands that cancelling a scheduler job cannot undo an already-enqueued message or completed business effect.

### Lab H — Send Order vs. Processing Order

1. Send A with a 10-second delay.
2. Send B with no delay roughly 1 second after A.
3. Use a transacted consumer committing every message.
4. Compare `sentAt`, `receivedAt`, `completedAt`, and sequence.

**Pass:** observes B arriving ahead of A; does not infer business FIFO from send order.

### Sample Data Sheet

| Case | Scheduled Props | Producer Tx | Broker Scheduler | Expected Fires | Actual Receive/Ack | PASS/FAIL |
|---|---|---|---|---:|---|---|
| A | DELAY=10s | Commit | Enabled | 1 | | |
| B | DELAY=2s, PERIOD=3s, REPEAT=3 | Commit | Enabled | 4 | | |
| C | Permitted CRON | Commit | Enabled | Per observed marks | | |
| D | DELAY=90s, persistent | Commit | Enabled + restart | 1 if recovered properly | | |
| E | DELAY=15s | Rollback | Enabled | 0 | | |
| F | DELAY > TTL | Commit | Enabled | Depends on expiry policy | | |
| G | DELAY=20s + cancel | Commit | Enabled | 0 if cancelled before fire | | |
| H | A delayed, B immediate | Commit | Enabled | 2 | Order B before A can occur | |

## 13. Troubleshooting by Symptom

| Symptom | Causes to Check | How to Verify |
|---|---|---|
| Message hits queue immediately despite DELAY | Broker lacks `schedulerSupport`, sent via unsupported protocol/client, or wrong property type | Check effective broker config, startup logs, client `ScheduledMessage` constants, test single DELAY |
| Producer `send` succeeds yet no queue message visible | Job still waiting in scheduler until due | Inspect scheduler jobs/store, due time, and queue counts over time |
| Message never appears after due | Broker down, scheduler/store failure, flow control, expired, or wrong destination | Scheduler logs/job state, message expiry, destination, enqueue count |
| CRON fires at wrong hour | Broker timezone differs from business timezone, DST, or unsupported cron syntax | Log timezones/UTC offsets, check parser and actual fire timestamps |
| Fires more times than expected | `REPEAT` combined with redelivery, or producer retry created two jobs | Reconcile `scheduleId`, broker jobs, `JMSRedelivered`, app attempts |
| Fires fewer times than expected | TTL, job cancelled, restart recovery, consumer selector/filter, bad config | Check scheduler and queue metrics; separate firing from processing |
| One-shot received much later than DELAY | Queue backlog, offline consumer, GC, disk/dispatch lag | Measure due-to-enqueue and enqueue-to-ack per phase |
| Schedule cancelled yet email still sent | Message already in queue/in-flight or raced with cancellation | Consumer DB status check before side effect |
| Restart fails to recover jobs | Scheduler store/persistence inadequate or recovery error | Drill restarts with persistent test jobs; inspect storage and logs |
| Repeating event skipped three times by consumer | Same `eventId` across all firings, wrong idempotency key scope | Separate `scheduleId` and `occurrenceId`, or emit one-shot per occurrence |
| Republish delays message a second time | Copied `AMQ_SCHEDULED_*` from inbound to outbound | Copy allowlisted properties only; exclude scheduler controls |
| DLQ contains scheduled message | Consumer failed after scheduler fired; normal redelivery/poison handling | Check delivery attempts, rollbacks, and separate DLQ policy |

## 14. Checklist and References

Before promoting a Classic scheduled-message flow to production:

- [ ] **Classic** broker genuinely has `schedulerSupport="true"`, was restarted, and scheduler startup is visible.
- [ ] Client uses a provider/protocol supporting `AMQ_SCHEDULED_*` with exact property types.
- [ ] Distinguished `DELAY`, `PERIOD`, `REPEAT`, and `CRON`; tested individually before combining.
- [ ] Caps enforced on delay, repeat, cron frequency, ownership, and scheduled-job management permissions.
- [ ] `send` inside transacted Session is committed; uncertain outcomes have idempotency/schedule dedupe strategies.
- [ ] Message TTL, business deadline, and timezone are defined independently of scheduler delay.
- [ ] Cancellation plan handles races with firing/enqueue/consumer execution.
- [ ] Never reuse a single `eventId` across all occurrences if each firing requires an independent business effect.
- [ ] Consumer ack/rollback, redelivery/DLQ, and idempotency tested alongside scheduled deliveries.
- [ ] Verified processing order can differ from producer send order.
- [ ] Metrics measure scheduler jobs/store, due lateness, queue backlog, oldest age, and business completion.
- [ ] Tested broker restart before due, offline consumers, and storage/network failure recovery.
- [ ] Never auto-copy `AMQ_SCHEDULED_*` when forwarding/redriving messages; never use Classic syntax on Artemis.

### Official Documentation

1. [ActiveMQ Classic — Message Scheduling](https://activemq.apache.org/components/classic/documentation/delay-and-schedule-message-delivery): `schedulerSupport`, `AMQ_SCHEDULED_DELAY`, `AMQ_SCHEDULED_PERIOD`, `AMQ_SCHEDULED_REPEAT`, and `AMQ_SCHEDULED_CRON`, with Java JMS examples.
2. [ActiveMQ Classic — How Do I Configure the Job Scheduler?](https://activemq.apache.org/components/classic/documentation/job-scheduler): scheduler/broker concepts and related configuration (check against deployed version).
3. [ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling): distinguishing scheduled delivery from consumer-error retry/redelivery.
4. [JMS MessageProducer API](https://docs.oracle.com/javaee/7/api/javax/jms/MessageProducer.html): `send`, `setTimeToLive`, delivery modes.
5. [JMS Session API](https://docs.oracle.com/javaee/7/api/javax/jms/Session.html): transactions and commit/rollback.

> **Conclusion:** `schedulerSupport="true"` enables the job scheduler on a Classic broker; producers control schedules via typed **JMS properties** `AMQ_SCHEDULED_DELAY`, `AMQ_SCHEDULED_PERIOD`, `AMQ_SCHEDULED_REPEAT`, and `AMQ_SCHEDULED_CRON`. The scheduler determines only **when a message becomes eligible to be published to its destination**, never guaranteeing when the consumer completes. For business correctness, manage transactions, deadlines, timezones, cancellation, occurrence identity, ordering, monitoring, and recovery as explicit, separate contracts.
