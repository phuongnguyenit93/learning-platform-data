# Distinguishing Delivery Delay, Business Job Schedules, and Retries in ActiveMQ

> **Chapter:** Ordering and Timing  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — exploring Apache ActiveMQ Classic and Artemis for asynchronous messaging with queues, topics, routing, and JMS; Java producers/consumers, acknowledgments, transactions, redelivery, DLQ, security, and reliable broker operations.  
> **Lesson Focus:** Three requirements look similar because all involve “waiting,” yet differ fundamentally in **triggering event**, **who holds state**, **what happens when time expires**, **ability to reschedule/cancel**, and **business guarantees**: (1) delaying *delivery* of an already-sent message; (2) scheduling a business job; (3) retrying after a processing failure.

## 1. One Crucial Question: “Wait 5 Minutes” for What Purpose?

All three are described as “wait 5 minutes,” yet the three scenarios below demand different designs:

- **Scenario A — delivery delay:** The inventory service created a `RefreshInventoryCache` message and wants the broker **not to deliver it before** 5 minutes to avoid reading cache mid-update. No prior processing failure occurred.
- **Scenario B — business schedule:** A customer schedules a report for **08:00 on the first business day of the month** in timezone `Asia/Ho_Chi_Minh`; the customer can **reschedule, cancel, or pause** it. The job must retain run state, execution count, who rescheduled it, and outcome.
- **Scenario C — retry:** A consumer processing `ChargePayment` calls a payment API and gets HTTP 503. It **already tried once and failed**; the broker/application needs to retry after 5 minutes, with attempt limits, backoff, and a DLQ.

Three models:

```mermaid
flowchart LR
    subgraph D["A. Delivery Delay"]
      A1["Producer creates message"] --> A2["Broker holds until not-before"]
      A2 --> A3["Queue eligible for dispatch"]
      A3 --> A4["Consumer receives first time"]
    end
    subgraph S["B. Business Job Schedule"]
      B1["User creates schedule"] --> B2["DB: schedule + version + state"]
      B2 --> B3["Scheduler checks due jobs"]
      B3 --> B4["Outbox / publish command"]
      B4 --> B5["Consumer verifies schedule and processes"]
      B1 -. "cancel/reschedule" .-> B2
    end
    subgraph R["C. Retry"]
      C1["Consumer received message"] --> C2["Processing failed"]
      C2 --> C3["Rollback / nack / retry policy"]
      C3 --> C4["Wait redelivery delay"]
      C4 --> C1
      C3 -. "exceeds limit" .-> C5["DLQ / quarantine"]
    end
```

### 1.1. Shortest Decision Table

| Question | Delivery Delay | Business Schedule | Retry / Redelivery |
|---|---|---|---|
| **Triggered by** | Producer proactively sends a message while deferring when it can be received | User/business rule creates, modifies, cancels, or recurs a schedule | A receive/processing attempt **failed** or was unacked |
| **When does the message exist?** | Already sent to broker, but disallowed from dispatch before target time | There may be **no message at all** until right before run time | A message already exists with at least one delivery/processing attempt |
| **Source of truth for timing** | Broker scheduler / delivery-time metadata | Business DB: schedule, timezone, version, and state | Broker/client redelivery policy; sometimes an app retry ledger |
| **Time parameter** | Delay duration or `notBefore` | `dueAt`, timezone, calendar rule, state, generation | Backoff duration by failure count and retry cap |
| **If no consumer exists** | Still waits; once due, eligible for dispatch without forcing a consumer to run | Job still falls due and must be dispatched/reconciled | Retries may continue waiting; without workers it cannot complete |
| **Reschedule/cancel** | Depends on scheduler admin API; not a safe default business operation | Core system capability, with concurrency/version control | Usually adjusts retry policy or quarantines; does not “reschedule user job” |
| **On processing failure** | Delivery delay does not automatically become a retry policy | Job has its own state machine and execution retry | Rollback/nack → redeliver or DLQ per policy |
| **On-time guarantee** | **No**: guarantees only “no earlier than” when provider supports it | Requires SLO, misfire, timezone, and capacity controls | No: backoff is the **earliest time eligible to retry** |
| **Duplicate prevention** | Consumer still needs idempotency | Execution ID/generation + inbox/outbox | Same business key + idempotency; redeliveries can repeat |

**Selection rule:** If the producer already has a message and merely wants *deferred delivery*, use delayed delivery. If there is a schedule needing updates/cancellations, business-day rules, or proof of whether a job ran, use a **business scheduler with durable state**. If a consumer tried and failed, use **redelivery/retry** with bounded policies.

## 2. Timeline: The Difference Is Immediately Clear

Suppose a message `M1` is sent at `10:00:00`:

```text
10:00:00         10:00:05         10:00:08         10:00:11
   |                |                |                |
   |-- A send M1 ---|-- not-before --|-- actual recv --|-- done
   |                |                |
   |      (broker eligible to deliver from 10:00:05)
   |      actual receive arrives later if workers busy/backlog.

   |-- B user creates job id=J1: "tomorrow 08:00 in VN"
          Job lives in DB; message need not be published yet.
          If user changes to 09:00, scheduler follows new generation.

   |-- C consumer receives M2 --X fails at 10:00:02
                             |
                      redelivery delay = 5s
                             |
                      can re-receive from 10:00:07,
                      not creating a separate "job J2".
```

Three kinds of **timestamps** must be named differently:

- `createdAt`: when the message or schedule was created.
- `eligibleAt` / `notBefore`: **earliest** time the broker may deliver the message.
- `dueAt` / `scheduledFor`: expected business run time, with independent schedule and state.
- `retryNotBefore`: time when retrying is permitted **after failure**.
- `deadlineAt`: time after which the task **is no longer meaningful**, distinct from all three above.

Never overload one generic field like `delayTime` for all cases. A consumer reading `retryNotBefore` and mistaking it for `deadlineAt` may discard a still-valid message.

## 3. Delivery Delay: What Is Actually Guaranteed?

### 3.1. “Do Not Deliver Before” Is Not “Run Exactly On Time”

With Jakarta Messaging/JMS 2.0, a producer can use:

```java
JMSProducer producer = context.createProducer()
    .setDeliveryDelay(10_000L); // milliseconds

producer.send(queue, "RefreshInventoryCache");
```

The meaning of `setDeliveryDelay(10_000)`: the provider **must not deliver the message earlier than** 10 seconds from send time (per API contract). It does **not** promise the consumer begins running at exactly second 10.

Factors that can make `actual receive` later: queue backlog, lack of consumers, prefetch, selectors, quota/store flow control, broker restart/recovery, network, GC, dispatcher load, and priority policies.

**With transacted sends:** JMS defines delivery delay as starting from **when the client sends** the message, **not** when the transaction commits. Yet an uncommitted message is also not considered a completed send; therefore, actual deliverable time must respect both **commit** and **delivery delay**. Never hold a transaction open for 30 minutes as a substitute for a scheduler.

### 3.2. `JMSDeliveryTime`, TTL, and Timing Conditions

Jakarta Messaging 3.1 provides `JMSDeliveryTime` for the **earliest permitted delivery time**. `JMSExpiration` expresses expiry lifetime per TTL. Two independent constraints:

```text
send() at t0
    │
    ├─ JMSDeliveryTime ≈ t0 + deliveryDelay
    └─ JMSExpiration   ≈ t0 + timeToLive (if TTL > 0)

For a normal delivery to occur:
    message committed/accepted by broker
    AND now >= notBefore
    AND message has not expired
    AND eligible consumer exists + broker has capacity
```

Example **delay = 10 seconds, TTL = 3 seconds**:

```text
t=0       t=3                        t=10
send      expire                     not-before
 |----------X--------------------------|
            message expires BEFORE becoming eligible for delivery
```

The message may never be received by the consumer through normal delivery. Expiry behavior (discarding vs. moving to an expiry address/queue) depends on broker configuration. **TTL is not delivery delay**, and redelivery delay does not extend `JMSExpiration`.

**Clock requirement:** relative delays are usually easier to manage than absolute timestamps; with absolute scheduling like `_AMQ_SCHED_DELIVERY`, keep host/broker clocks aligned via NTP and express timestamps in epoch milliseconds. Never take a timezone-less `LocalDateTime` and convert it straight to epoch.

### 3.3. A Delayed Message Is Still One Message

If a producer sends `M1` once and the broker holds it until due, that is **not** a retry. `JMSRedelivered` on that first delivery is normally `false`, and `JMSXDeliveryCount` normally starts at `1`. Only if M1 later fails processing and rolls back does a redelivery cycle begin.

Do not increment business `attempt` merely because the message waited for delayed delivery inside the broker. A timer elapsing is not a handler failure.

## 4. ActiveMQ Classic: Scheduling via Classic-Specific Properties

### 4.1. Enabling the Scheduler on the Broker

ActiveMQ Classic has an optional **persistent scheduler**. Per Apache documentation, enable `schedulerSupport="true"` on the `<broker>` element in `conf/activemq.xml`, e.g. fragment:

```xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="lab-classic"
        persistent="true"
        schedulerSupport="true">
  <!-- Existing broker configuration: store, connectors, policies ... -->
</broker>
```

This is **only an attribute example** on the broker element, not a complete `activemq.xml` file. In practice, add `schedulerSupport="true"` to your **existing `<broker>` element**, without creating a second broker node or replacing existing store/transport settings.

To ensure written schedules survive a broker restart, verify Classic's **persistent scheduler store** sits on durable storage, check write permissions, data directory/backup config, and the failure modes the system must tolerate. `schedulerSupport=true` does not replace backups or guarantee infrastructure against disk loss.

### 4.2. One-Shot Delay of 8 Seconds

Classic 5.x OpenWire/JMS clients use `javax.jms` and the `org.apache.activemq.ScheduledMessage` interface:

```java
import javax.jms.Session;
import javax.jms.TextMessage;
import javax.jms.MessageProducer;
import org.apache.activemq.ScheduledMessage;

// session is an open JMS Session from the Classic client.
TextMessage message = session.createTextMessage("refresh-cache");
message.setStringProperty("businessId", "cache-run-001");
message.setLongProperty(
    ScheduledMessage.AMQ_SCHEDULED_DELAY, 8_000L);

MessageProducer producer =
    session.createProducer(session.createQueue("lab.timing.delay"));
producer.send(message);
```

`AMQ_SCHEDULED_DELAY` is an **ActiveMQ Classic-specific property**, not a standard JMS property. If using transactions, call `session.commit()` to finalize the send. Do **not** call `producer.setTimeToLive(8000)` instead of delay: that sets an expiration limit, not a delivery schedule.

### 4.3. Classic Period, Repeat, and CRON

Beyond one-shot delays, the Classic scheduler accepts:

| Property | Type | Role |
|---|---|---|
| `AMQ_SCHEDULED_DELAY` | `long` milliseconds | Delay before first delivery |
| `AMQ_SCHEDULED_PERIOD` | `long` milliseconds | Interval between repeats |
| `AMQ_SCHEDULED_REPEAT` | `int` | Number of repeats **after the first**, clarify total firings |
| `AMQ_SCHEDULED_CRON` | `String` | Cron expression for the broker scheduler |

Classic example creating an initial delivery after 5 seconds, then repeating 2 more times 10 seconds apart:

```java
message.setLongProperty(
    ScheduledMessage.AMQ_SCHEDULED_DELAY, 5_000L);
message.setLongProperty(
    ScheduledMessage.AMQ_SCHEDULED_PERIOD, 10_000L);
message.setIntProperty(
    ScheduledMessage.AMQ_SCHEDULED_REPEAT, 2);
producer.send(message);
```

With this configuration, the scheduler can produce **three scheduled deliveries** (initial + two repeats), **not** one message repeatedly retried after failures. Each scheduler trigger should be treated as **an intentional execution trigger**, not interpreted via `JMSRedelivered=true`.

Classic Cron expression example per docs:

```java
message.setStringProperty(
    ScheduledMessage.AMQ_SCHEDULED_CRON, "0 * * * *");
producer.send(message);
```

**Warning:** Classic's scheduler Cron does not automatically provide a full enterprise scheduling model: “business days,” holidays, per-customer timezones, skipped/duplicated DST hours, user cancellation, approval permissions, execution history, and missed-window catch-up when the broker is offline. Cron also interacts with delay/repeat according to specific rules; when combining them, read the documentation carefully and test firing counts before production.

A very Classic-specific trap: the `scheduledJobId` property is used by the scheduler. If an application copies all properties from an already-scheduled/received message and republishes it while accidentally **retaining `scheduledJobId`**, the scheduler may **not schedule the new message as expected**. When republishing, construct a fresh message and **copy only allowlisted business attributes**, never copying every header/property blindly.

### 4.4. JMS 2.0 Delivery Delay Limitations in Classic

Do not assume `JMSProducer.setDeliveryDelay(...)` works merely because `JMSProducer` appears on the classpath. ActiveMQ Classic's JMS 2.0 support documentation notes that **delivery delay is not yet fully supported across the listed Classic 5.19.x/6.x lines**, whereas the vendor-specific `AMQ_SCHEDULED_DELAY` scheduler uses its own mechanism.

On Classic 5.19.x, use the verified vendor scheduler API and enable broker `schedulerSupport` instead of copying Artemis/Jakarta JMS `setDeliveryDelay` snippets and treating compilation as proof of support. When upgrading versions, run a capability test against the real broker+client. See [Classic — Delay and Schedule Message Delivery](https://activemq.apache.org/components/classic/documentation/delay-and-schedule-message-delivery) and [Classic — JMS 2.0 Support](https://activemq.apache.org/components/classic/documentation/jms2).

## 5. Artemis: JMS Delivery Delay and Absolute-Time Scheduled Delivery

### 5.1. Standard Delivery Delay via `JMSProducer`

With the **Artemis native Jakarta JMS client**, you can use the simplified API:

```java
try (JMSContext context =
         factory.createContext(JMSContext.SESSION_TRANSACTED)) {
    Queue queue = context.createQueue("lab.timing.delay");

    JMSProducer producer = context.createProducer()
        .setDeliveryMode(DeliveryMode.PERSISTENT)
        .setDeliveryDelay(8_000L)
        .setTimeToLive(0L);

    producer.send(queue, "refresh-cache");
    context.commit();
}
```

This expresses a **relative delay** portably at the JMS/Jakarta API level, **assuming the provider genuinely supports it**. The message still only becomes eligible after the delay; there is no guarantee the consumer completes right at `t0 + 8 seconds`.

### 5.2. Scheduling by Epoch Milliseconds with the Artemis Property

Artemis provides the vendor-specific property `"_AMQ_SCHED_DELIVERY"`, type `long`, holding the **Unix epoch milliseconds of the earliest delivery time**:

```java
long notBeforeEpochMillis =
    System.currentTimeMillis() + 8_000L;

TextMessage message =
    context.createTextMessage("refresh-cache");
message.setLongProperty(
    "_AMQ_SCHED_DELIVERY", notBeforeEpochMillis);

context.createProducer().send(queue, message);
```

This is a **message already sent to the broker** and held until `notBeforeEpochMillis`; it is **not a mutable business schedule record supporting rescheduling**. When using `setDeliveryDelay`, **do not** also set `_AMQ_SCHED_DELIVERY`; if both are present, never guess implementation precedence—choose one mechanism per message.

**Do not carry Classic's property** `AMQ_SCHEDULED_DELAY` to native Artemis expecting it to behave like Classic. Conversely, `_AMQ_SCHED_DELIVERY` is an Artemis extension not required by the JMS spec on other providers. If connecting a **Classic OpenWire client to Artemis**, verify how the protocol adapter translates properties rather than assuming all vendor scheduler properties are equivalent.

### 5.3. Queue Setup for the Artemis Lab

In `etc/broker.xml`, if not relying on auto-create, define the anycast addresses/queues. Place the following fragments **inside the existing `<addresses>` element**, without creating multiple `<addresses>` blocks:

```xml
<address name="lab.timing.delay">
  <anycast>
    <queue name="lab.timing.delay"/>
  </anycast>
</address>

<address name="lab.timing.retry">
  <anycast>
    <queue name="lab.timing.retry"/>
  </anycast>
</address>
```

The lab requires a reachable Artemis native connector/client; Netty port 61616 normally supports CORE in standard configurations. OpenWire configuration is needed only when testing with a Classic client, not for the Artemis native client.

**Observing scheduled messages:** An Artemis scheduled message may already be routed into the queue yet sit in **scheduled/not yet deliverable** state, distinct from “consumer received.” Queue depth, scheduled count, consumer count, and expired count must each be read using the right metric.

## 6. Retry After Failure: Same Message, Different Starting Point

### 6.1. Retry Only Makes Sense After a Failed Delivery/Processing Attempt

Proper flow:

```text
Broker dispatches M (attempt 1)
         |
Consumer receives M in transacted session
         |
business handler hits transient error
         |
Session.rollback() / recover / nack (per API)
         |
Redelivery policy computes next not-before
         |
Broker/client waits; may deliver other messages
         |
Broker dispatches M (attempt 2)
         |
succeeds -> Session.commit()/ack
or keeps failing -> retry/DLQ
```

**Retry is a recovery policy for an unfulfilled obligation**, not the producer emitting “new work after 5 minutes.” For the same message, `JMSRedelivered` can flip to `true` and `JMSXDeliveryCount` can increment. Producing a fresh message for every application “retry-by-resend” creates a **new JMSMessageID**, breaking distinction unless a business key is present.

### 6.2. Artemis: Broker-Side Redelivery Policy

Fragment **inside `<address-settings>`** of `broker.xml`, targeting the lab's retry queue:

```xml
<address-setting match="lab.timing.retry">
  <redelivery-delay>3000</redelivery-delay>
  <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
  <max-redelivery-delay>10000</max-redelivery-delay>
  <redelivery-collision-avoidance-factor>0.0</redelivery-collision-avoidance-factor>
  <max-delivery-attempts>4</max-delivery-attempts>
  <dead-letter-address>DLQ</dead-letter-address>
</address-setting>
```

Timeline explanation if a message keeps failing (jitter = 0):

| Delivery Attempt | What Happened Prior? | Next Delay on Rollback |
|---|---|---:|
| 1 | First receipt | 3,000 ms |
| 2 | Attempt 1 failed | 6,000 ms |
| 3 | Attempt 2 failed | 10,000 ms (capped at max) |
| 4 | Attempt 3 failed | After attempt 4 fails, may move to DLQ per `max-delivery-attempts=4` |

`redelivery-delay-multiplier` provides exponential backoff; `max-redelivery-delay` prevents waits from growing unbounded; `collision-avoidance-factor` adds jitter to reduce synchronized retry storms across consumers. For easy millisecond comparisons in labs, set the factor to `0.0`. Those numbers represent **configuration intent**; actual receipt can still be later under heavy broker/consumer load.

Declare a dedicated DLQ in `<addresses>` if the broker does not have one yet:

```xml
<address name="DLQ">
  <anycast>
    <queue name="DLQ"/>
  </anycast>
</address>
```

If the broker file already defines shared address settings/DLQ, **merge the config** in the proper place without duplicate names. For production configurations, design DLQ permissions, retention, quotas, and replay procedures.

### 6.3. Classic: Redelivery Policy Is Separate from the Scheduler

**Classic OpenWire client** example:

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

RedeliveryPolicy policy = factory.getRedeliveryPolicy();
policy.setInitialRedeliveryDelay(3_000L);
policy.setRedeliveryDelay(3_000L);
policy.setBackOffMultiplier(2.0);
policy.setUseExponentialBackOff(true);
policy.setMaximumRedeliveryDelay(10_000L);
policy.setMaximumRedeliveries(3);
```

This is Classic client's **post-rollback/nack redelivery policy**; you **do not** set `AMQ_SCHEDULED_DELAY` on a producer message just to perform rollback retries. Distinguish:

- Classic client's `maximumRedeliveries=3` typically means up to **3 redeliveries after the initial attempt**.
- Artemis broker's `max-delivery-attempts=4` typically counts **4 total delivery attempts including the first**.
- The mechanisms and configuration locations differ. Do not assume arithmetic settings map 1:1 across providers.
- Classic also has a **broker RedeliveryPlugin** as an optional feature that may require enabling the scheduler; do not confuse that plugin with the basic client `RedeliveryPolicy`.

Once the limit is exceeded, the Classic client typically sends a poison acknowledgment and the broker executes its dead-letter strategy. **Do not manually republish messages back to the source queue forever** just to bypass `maximumRedeliveries`: doing so mints new message IDs, can lose failure metadata, and exhausts quotas.

## 7. Business Job Schedules: Why Broker Timers Are Not Enough

### 7.1. Scheduling Message Delivery ≠ Managing a Business Commitment

Suppose a customer schedules `GenerateMonthlyStatement` at 08:00 in their timezone and can mutate it:

- Schedule today for the 1st of next month.
- Change time to 09:30.
- Pause while the account is suspended.
- Skip holidays per market calendar.
- Generate only **one** statement per month per customer, even across scheduler/broker restarts.
- Display “scheduled,” “running,” “completed,” “cancelled,” and reasons.
- Investigate a missed schedule (*misfire*) or run an approved replay.

Broker delayed messages **do not inherently provide this model**. Even though the Classic scheduler supports CRON, the broker knows nothing about `accountSuspended`, business calendars, payment status, user cancellation permissions, or schedule versions.

**Principle:** A business schedule is a **domain aggregate/state machine**, while broker delayed delivery can serve only as a **transport/wakeup mechanism**.

### 7.2. Data Model for One-Shot Business Jobs

PostgreSQL example (illustrative schema fragment, not a replacement for real migrations):

```sql
CREATE TABLE scheduled_work (
    work_id        UUID PRIMARY KEY,
    tenant_id      UUID NOT NULL,
    kind           TEXT NOT NULL,
    due_at         TIMESTAMPTZ NOT NULL,
    time_zone      TEXT NOT NULL,
    generation     BIGINT NOT NULL DEFAULT 1,
    state          TEXT NOT NULL CHECK
                   (state IN ('SCHEDULED', 'QUEUED',
                              'RUNNING', 'COMPLETED',
                              'CANCELLED', 'FAILED')),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE work_outbox (
    event_id       UUID PRIMARY KEY,
    work_id        UUID NOT NULL,
    generation     BIGINT NOT NULL,
    event_type     TEXT NOT NULL,
    payload        JSONB NOT NULL,
    published_at   TIMESTAMPTZ,
    UNIQUE (work_id, generation, event_type)
);
```

Field meanings:

- `due_at` is an **absolute instant** stored as `TIMESTAMPTZ`, avoiding ambiguous local times.
- `time_zone` stores an **IANA Zone ID** (e.g., `Asia/Ho_Chi_Minh`) for computing subsequent recurrences and display rules, **never replacing `due_at`**.
- `generation` increments on every business reschedule/cancel to recognize stale triggers.
- `state` tracks whether a job is scheduled, queued, running, completed, or cancelled.
- `UNIQUE(work_id, generation, event_type)` prevents multiple schedulers from writing duplicate triggers for the same generation in the DB. For recurring jobs, add an **occurrence key** to distinguish each valid period.

### 7.3. Safe Option: DB Scheduler + Transactional Outbox

```mermaid
flowchart LR
    U["User/API: create, cancel, reschedule"] --> DB[("scheduled_work<br/>state + due_at + generation")]
    SC["Scheduler poll / claim due rows"] --> DB
    SC -->|same DB transaction| OB[("work_outbox")]
    OB --> RELAY["Outbox publisher<br/>retry send"]
    RELAY --> Q["Broker queue<br/>WorkDue command"]
    Q --> WORKER["Worker verifies generation<br/>and idempotency"]
    WORKER --> DB
```

A scheduler worker can claim due rows using PostgreSQL `FOR UPDATE SKIP LOCKED` and commit the claim **together with the outbox in one transaction**. Pseudocode transaction flow:

```sql
BEGIN;

SELECT work_id, generation, kind, due_at
FROM scheduled_work
WHERE state = 'SCHEDULED'
  AND due_at <= CURRENT_TIMESTAMP
ORDER BY due_at, work_id
FOR UPDATE SKIP LOCKED
LIMIT 50;

-- For each locked row: INSERT into work_outbox with
-- application-assigned event_id, payload containing work_id + generation.
-- Rely on UNIQUE(work_id, generation, event_type) to prevent
-- multiple schedulers from recording duplicate triggers for one generation.

-- For each row written to outbox:
UPDATE scheduled_work
SET state = 'QUEUED', updated_at = CURRENT_TIMESTAMP
WHERE work_id = :work_id
  AND generation = :generation
  AND state = 'SCHEDULED';

COMMIT;
```

**Why outbox?** If the app updates `state=QUEUED` in the DB and crashes before `JMSProducer.send()`, no broker message exists yet the job is marked queued—**lost work**. If it sends JMS first and crashes before DB commit, it can leave **orphaned or duplicate messages**. Writing **outbox + state in the same DB transaction**, then having a relay send with retry/idempotency, recovers cleanly from all of those failure points.

Never keep a DB transaction open while calling the broker or running long jobs; keep claim/outbox writes short, and manage business execution separately with status and timeouts/recovery.

### 7.4. Rescheduling, Cancelling, and Race Conditions

Suppose generation 7 is scheduled for 08:00. At 07:59:59, the customer moves it to 09:00:

1. The API updates `due_at` and bumps `generation=8` in a concurrency-controlled DB transaction.
2. A delayed message for generation 7 **may still exist** in the broker or outbox. Never assume it was completely recalled merely because the DB changed.
3. A worker receiving `WorkDue(workId, generation=7)` loads the DB record, sees the generation is now 8, **skips the stale trigger**, and acks safely.
4. The scheduler emits a new trigger only for generation 8 when it becomes due.
5. If cancellation happens **after the worker already began side effects**, define *cancellation semantics*: cancel before claim, best-effort cancel while RUNNING, or compensation. You cannot promise “cancel always aborts an already-committed operation” once execution started.

**A generation guard is a stronger line of defense than trying to delete every individual broker scheduled message.** Cancelling a broker timer can still be a resource optimization, yet the **source of truth for cancelled schedules** must remain in the DB.

### 7.5. Monthly/Business-Day Recurrence: What Cron Does Not Solve Automatically

- **Timezone:** store an IANA `ZoneId`, not a fixed offset if users live in DST zones.
- **DST spring-forward:** a local hour can **fail to exist**. The system must define whether to skip or shift to the next valid time.
- **DST fall-back:** a local hour can occur **twice**. The system must define whether to run once or twice.
- **Business calendar:** holidays, weekends, trading sessions, quiet hours.
- **Misfire:** after 3 days of scheduler downtime, catch up all 3 periods, coalesce into one, or skip missed periods?
- **Late arrival:** if a job scheduled for 08:00 is enqueued at 08:10, is it still valid? Are there deadlines and late-job handlers?
- **Idempotency:** recurring periods need keys like `(workId, occurrenceDate)`, not just `workId`.
- **Audit:** record `scheduledFor`, `enqueuedAt`, `startedAt`, `finishedAt`, and outcome to measure lateness.

Broker timers are handy for *message delivery*, but should not serve as the **sole business scheduler** when requirements like these exist.

## 8. Java Artemis Lab: Testing All Three Phenomena in One JVM

The lab's goal is **accurate timing measurement**, avoiding skew from Maven starting a separate JVM per command. Use Artemis 2.57.0 with the native Jakarta Messaging client, Java 17, anycast queues from Section 5, and retry address settings from Section 6.

### 8.1. Maven `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                  https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo.messaging</groupId>
  <artifactId>message-timing-lab</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.apache.artemis</groupId>
      <artifactId>artemis-jakarta-client</artifactId>
      <version>2.57.0</version>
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

### 8.2. Code `MessageTimingLab.java`

Create `src/main/java/demo/MessageTimingLab.java` in the lab project:

```java
package demo;

import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.time.Instant;
import java.util.UUID;

public final class MessageTimingLab {
    private static final String DELAY_QUEUE = "lab.timing.delay";
    private static final String RETRY_QUEUE = "lab.timing.retry";

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            usage();
            return;
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = required("BROKER_USER");
        String password = required("BROKER_PASSWORD");

        try (ActiveMQConnectionFactory factory =
                     new ActiveMQConnectionFactory(
                             url, user, password)) {
            switch (args[0]) {
                case "delay" -> testDelay(factory);
                case "expire" -> testExpiryBeforeDelay(factory);
                case "retry" -> testRollbackRedelivery(factory);
                case "at" -> {
                    if (args.length != 2) {
                        usage();
                        return;
                    }
                    testAbsoluteTime(factory, Instant.parse(args[1]));
                }
                default -> usage();
            }
        }
    }

    // SEND and CONSUME in the same JVM to measure waiting accurately.
    private static void testDelay(ActiveMQConnectionFactory factory)
            throws Exception {
        String id = UUID.randomUUID().toString();
        send(factory, DELAY_QUEUE, id, 7_000L, 0L, null);

        try (JMSContext context =
                     factory.createContext(JMSContext.AUTO_ACKNOWLEDGE);
             JMSConsumer consumer = context.createConsumer(
                     context.createQueue(DELAY_QUEUE), selector(id))) {

            long start = System.nanoTime();
            Message beforeDue = consumer.receive(1_000L);
            System.out.println("before-due="
                    + (beforeDue == null ? "NONE" : "UNEXPECTED"));

            if (beforeDue != null) {
                // If send/commit took several seconds, the message may
                // have already become due before calling receive(1000).
                long deliveryTime = beforeDue.getJMSDeliveryTime();
                long receivedAt = System.currentTimeMillis();
                if (deliveryTime > 0L && receivedAt < deliveryTime) {
                    throw new IllegalStateException(
                            "Received before JMSDeliveryTime");
                }
                System.out.println("ALREADY_ELIGIBLE_AT_FIRST_POLL"
                        + " deliveryTime=" + deliveryTime);
                return;
            }

            Message afterDue = consumer.receive(15_000L);
            long elapsedMs =
                    (System.nanoTime() - start) / 1_000_000L;
            if (afterDue == null) {
                System.out.println("TIMEOUT elapsedMs=" + elapsedMs);
            } else {
                long deliveryTime = afterDue.getJMSDeliveryTime();
                if (deliveryTime > 0L
                        && System.currentTimeMillis() < deliveryTime) {
                    throw new IllegalStateException(
                            "Received before JMSDeliveryTime");
                }
                System.out.println("RECEIVED elapsedMs=" + elapsedMs
                        + " messageId=" + afterDue.getJMSMessageID());
                // Under AUTO_ACKNOWLEDGE, returning from receive acks
                // the message; this is a lab with no DB.
            }
        }
    }

    private static void testExpiryBeforeDelay(
            ActiveMQConnectionFactory factory) throws Exception {
        String id = UUID.randomUUID().toString();

        // TTL=2s, delay=7s: message normally expires before
        // becoming eligible for dispatch.
        send(factory, DELAY_QUEUE, id, 7_000L, 2_000L, null);

        try (JMSContext context = factory.createContext();
             JMSConsumer consumer = context.createConsumer(
                     context.createQueue(DELAY_QUEUE), selector(id))) {
            Message message = consumer.receive(9_000L);
            System.out.println(message == null
                    ? "NOT_DELIVERED (expected; inspect expiry metrics)"
                    : "UNEXPECTED_DELIVERY");
        }
    }

    private static void testRollbackRedelivery(
            ActiveMQConnectionFactory factory) throws Exception {
        String id = UUID.randomUUID().toString();
        send(factory, RETRY_QUEUE, id, 0L, 0L, null);

        try (JMSContext context =
                     factory.createContext(JMSContext.SESSION_TRANSACTED);
             JMSConsumer consumer = context.createConsumer(
                     context.createQueue(RETRY_QUEUE), selector(id))) {
            Message first = consumer.receive(5_000L);
            if (first == null) {
                context.rollback();
                System.out.println("NO_FIRST_DELIVERY");
                return;
            }

            logDelivery("FIRST", first);
            long rollbackStart = System.nanoTime();
            context.rollback();  // trigger redelivery policy
            System.out.println("ROLLED_BACK");

            Message second = consumer.receive(20_000L);
            if (second == null) {
                context.rollback();
                System.out.println("NO_REDELIVERY_IN_TIMEOUT"
                        + " (check policy/DLQ)");
                return;
            }

            long elapsedMs =
                    (System.nanoTime() - rollbackStart) / 1_000_000L;
            logDelivery("SECOND", second);
            System.out.println("afterRollbackElapsedMs=" + elapsedMs);
            context.commit();    // ack message in JMS transaction
            System.out.println("COMMITTED");
        }
    }

    private static void testAbsoluteTime(
            ActiveMQConnectionFactory factory, Instant notBefore)
            throws Exception {
        if (!notBefore.isAfter(Instant.now().plusSeconds(3))) {
            throw new IllegalArgumentException(
                    "Select a UTC time > 3s in the future");
        }
        String id = UUID.randomUUID().toString();
        send(factory, DELAY_QUEUE, id, 0L, 0L,
                notBefore.toEpochMilli());

        try (JMSContext context = factory.createContext();
             JMSConsumer consumer = context.createConsumer(
                     context.createQueue(DELAY_QUEUE), selector(id))) {
            Message message = consumer.receive(60_000L);
            System.out.println("requestedNotBefore=" + notBefore);
            System.out.println("receivedAt=" + Instant.now());
            System.out.println("received="
                    + (message == null ? "NO" : "YES"));
        }
    }

    private static void send(ActiveMQConnectionFactory factory,
                             String queueName, String id,
                             long deliveryDelayMs, long ttlMs,
                             Long absoluteNotBeforeMs) throws Exception {
        try (JMSContext context =
                     factory.createContext(JMSContext.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue(queueName);
            TextMessage message =
                    context.createTextMessage("TimingProbe:" + id);
            message.setStringProperty("runId", id);

            if (absoluteNotBeforeMs != null) {
                // Artemis extension: absolute epoch milliseconds.
                message.setLongProperty(
                        "_AMQ_SCHED_DELIVERY", absoluteNotBeforeMs);
            }

            JMSProducer producer = context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setTimeToLive(ttlMs);
            if (absoluteNotBeforeMs == null) {
                producer.setDeliveryDelay(deliveryDelayMs);
            }

            producer.send(queue, message);
            context.commit();

            System.out.println("SENT " + queueName
                    + " at=" + Instant.now()
                    + " delayMs=" + deliveryDelayMs
                    + " ttlMs=" + ttlMs
                    + " notBeforeMs=" + absoluteNotBeforeMs);
        }
    }

    private static String selector(String runId) {
        // UUID generated by code, not directly from untrusted input.
        return "runId = '" + runId + "'";
    }

    private static void logDelivery(String label, Message message)
            throws Exception {
        String count = message.propertyExists("JMSXDeliveryCount")
                ? Integer.toString(
                        message.getIntProperty("JMSXDeliveryCount"))
                : "not-provided";
        System.out.println(label + " messageId="
                + message.getJMSMessageID()
                + " redelivered=" + message.getJMSRedelivered()
                + " count=" + count);
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + name);
        }
        return value;
    }

    private static void usage() {
        System.out.println("delay | expire | retry");
        System.out.println("at <ISO-8601 UTC instant, e.g. "
                + "2026-11-18T03:00:00Z>");
    }
}
```

**Understand how to test:**

- `delay`: sends a `PERSISTENT` message with `setDeliveryDelay(7000)`, calls `receive(1000)`, then waits further and prints **elapsedMs**. If send/commit was slow enough that the message was already eligible, the first poll **is allowed to receive it**; the code checks `JMSDeliveryTime` before concluding “early delivery.” Running inside one continuous JVM avoids skew from per-command Maven startup latency.
- `expire`: sets **delay=7s, TTL=2s**, expecting no normal queue delivery. To confirm where it went, check Artemis expiry address/metrics rather than treating `null` as proof of deletion.
- `retry`: **uses no producer delivery delay**. Sends immediately to `lab.timing.retry`, worker receives attempt 1, calls `rollback()`, measures time to attempt 2, and prints `JMSRedelivered`/`JMSXDeliveryCount`.
- `at`: sets `_AMQ_SCHED_DELIVERY` to a **UTC absolute Instant**, checking that actual receive is no earlier than `requestedAt`. If set too far ahead, `receive(60000)` times out by design; that alone does not prove the scheduler failed.
- Each run uses a UUID `runId` and dedicated selector to avoid interference from prior backlogs. Queues must exist, be auto-created by policy, or be declared per Section 5.
- The lab uses `AUTO_ACKNOWLEDGE` so delay/expiry can be tested **without side effects**. Real business workers should ack/commit after processing and enforce idempotency.
- `BROKER_USER` and `BROKER_PASSWORD` are lab environment variables, not hardcoded in source. Artemis connections may require appropriate TLS/ACLs when not on localhost.

### 8.3. Running with Bash / PowerShell

Bash:

```bash
export BROKER_URL='tcp://127.0.0.1:61616'
export BROKER_USER='labuser'
export BROKER_PASSWORD='lab-only-password'

mvn -q compile exec:java '-Dexec.mainClass=demo.MessageTimingLab' '-Dexec.args=delay'
mvn -q compile exec:java '-Dexec.mainClass=demo.MessageTimingLab' '-Dexec.args=expire'
mvn -q compile exec:java '-Dexec.mainClass=demo.MessageTimingLab' '-Dexec.args=retry'
```

PowerShell:

```powershell
$env:BROKER_URL = 'tcp://127.0.0.1:61616'
$env:BROKER_USER = 'labuser'
$env:BROKER_PASSWORD = 'lab-only-password'

mvn -q compile exec:java '-Dexec.mainClass=demo.MessageTimingLab' '-Dexec.args=delay'
mvn -q compile exec:java '-Dexec.mainClass=demo.MessageTimingLab' '-Dexec.args=retry'
```

To test `at`, pick a **future UTC timestamp within 60 seconds** of execution time:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.MessageTimingLab' '-Dexec.args=at 2026-11-18T03:00:00Z'
```

The timestamp above **is only a format example**, with no guarantee it will still be in the future when you run the lab; substitute an upcoming `Instant`. With a timestamp more than 60 seconds ahead, the program can print `received=NO` even though the broker accepted the schedule.

### 8.4. Expectations to Record in Test Reports

| Case | What Must Be Observed | What Must **Not** Be Concluded |
|---|---|---|
| `delay` | Not received in first ~1s; received at >=7s when broker/worker ready | “Runs at exact 7th second” |
| `expire` | Not received before TTL expires and delay elapses; expiry count/address may increment | “Message lost due to connection error” |
| `retry` | Attempt 1 observed; after rollback, redelivery occurs per broker delay, count usually increases | “Producer sent two messages” |
| `at` | `receivedAt >= requestedNotBefore` when received | “Broker manages user schedules and cancellation” |
| `restart broker` | Persistent scheduled messages/transactions recover when storage holds properly | “No backup needed and zero duplicates” |

If results differ, measure `sendAt`, `JMSDeliveryTime`, `JMSExpiration`, `receiveAt`, queue scheduled/delivering counts, redelivery/DLQ/expiry metrics, client/broker versions, and host clocks; do not guess causes from a single `receive(null)`.

## 9. Combining All Three Mechanisms Without Overlapping Responsibilities

### 9.1. Workflow Scheduling a Report and Retrying on API Error

```text
API: create ReportJob(dueAt, timezone, generation)
    |
    v
DB: SCHEDULED
    |
    v
Scheduler reaches due -> outbox -> publish ExecuteReport
    |
    v
Consumer: validate generation + job status
    |
    +-- stale generation / CANCELLED: ack, do nothing
    |
    +-- valid: claim RUNNING, call report service
          |
          +-- success: update COMPLETED, ack
          |
          +-- transient error: rollback/nack;
          |       broker redelivery policy + backoff
          |
          +-- permanent error: record FAILED/quarantine;
                  ack per workflow or DLQ
```

In this flow:

- **Business scheduler** decides *when to start* a job and whether it is still allowed to run.
- **Broker** transports commands to workers; optional delivery delay can serve for wakeups/coalescing, yet is not the source of truth for cancellation.
- **Retry policy** handles attempts where **a worker already started and failed**.
- **Idempotency and state machine** prevent duplicate executions if the broker redelivers or the scheduler/outbox republishes.
- **Deadlines/expiry** handle overdue commands. Expired messages must still have a path updating the job to FAILED/EXPIRED or reconciling, never treating “no longer in queue” as success.

### 9.2. When to Retry via a New Message?

Sometimes an external API returns a long `Retry-After`, or the retry step must change payload/parameters. The application may **create a new command** with `nextAttemptAt`. However, when doing so:

1. This becomes an *application-managed retry workflow*, **no longer just broker redelivery**.
2. Persist “attempt N failed, attempt N+1 planned” durably.
3. Publish the retry job via outbox to avoid crashing between acking the source and sending the new message.
4. Keep the **same business key**, with a distinct `attemptId` and an overall cap.
5. Never both roll back the source and emit a new retry message without coordination, or both paths will execute.
6. Define DLQ/quarantine and circuit breakers clearly once the retry window is exhausted.

If the failure is simply a brief DB timeout and the broker supports redelivery delay/backoff, **broker retry on the same message** is usually simpler than manually publishing new copies.

## 10. Common Design Mistakes

| Symptom | Misconception | Fix |
|---|---|---|
| 08:00 arrives yet job hasn't run | “Delivery delay guarantees execution at exact 08:00” | Separate `eligibleAt` and `startedAt`; measure broker backlog, consumer capacity, late SLO |
| User cancels schedule yet old command arrives | “Deleting DB schedule automatically cancels broker message” | Enforce generation/version guard on consumer; cancelling broker timer is only an optimization |
| Job executes twice after restart | “PERSISTENT scheduled message means exactly-once” | Idempotency/unique occurrence key, outbox, state machine |
| Message delivered before business time | Used `TTL` or `redelivery-delay` instead of `notBefore` | Pick proper delivery delay/absolute schedule and align clocks |
| Message never received even past due time | `TTL < deliveryDelay`; message expired | Inspect `JMSExpiration` and expiry address |
| Rollback yet not redelivered immediately | Mistook redelivery delay for queue failure | Inspect backoff, scheduled/delivering counts, DLQ, max attempts |
| Job rescheduled yet broker still holds old timer | Assumed broker scheduled message tracks domain version | DB source of truth + generation guard |
| Classic client `setDeliveryDelay` does nothing | Assumed JMS 2.0 simplified API is complete | Use Classic scheduler properties and `schedulerSupport`; test version |
| Native Artemis ignores `AMQ_SCHEDULED_DELAY` | Copied Classic vendor-specific property | Use `_AMQ_SCHED_DELIVERY` or standard `setDeliveryDelay` |
| Multiple retries create multiple charges | Used `JMSXDeliveryCount` instead of idempotency | Business ID + unique constraint/inbox/gateway idempotency key |
| Cron repeats twice in the same period | DST, scheduler failover, duplicate dispatch, missing occurrence key | Define timezone/misfire policy; dedupe on `workId + occurrence` |
| DLQ empty yet error rate climbs | Worker retrying infinitely, policy lacks DLA, message expiring | Check max attempts, `dead-letter-address`, expiry, consumer logs |
| Simultaneous retries overload DB | Backoff lacks jitter/circuit breaker | Exponential backoff + collision avoidance + concurrency limits |
| Scheduler marks QUEUED yet broker lacks message | DB committed before JMS publish, crashed in between | Transactional outbox/replay relay |
| Broker has message yet DB job is CANCELLED | Cancellation race or stale message | Consumer checks status/generation before side effects |

## 11. Observability and Acceptance Criteria

You cannot operate effectively if everything is reduced to a single “queue size” metric. Design specifically:

| Category | Metric | Question Answered |
|---|---|---|
| Delayed delivery | `scheduledCount` / scheduled backlog, `eligibleAt`, `receiveAt`, dispatch lateness | How many messages is the broker holding before due time? How late past target? |
| Business schedule | `jobs_due`, `jobs_misfired`, `jobs_cancelled`, `queued_not_published`, `oldest_due_age` | Which jobs were missed after downtime? |
| Outbox | `unpublished_outbox_count`, publisher retries, oldest event age | How long has the DB recorded a schedule without emitting its trigger? |
| Retry | `JMSXDeliveryCount` histogram, rollback rate, redelivery delay, DLQ count | Which messages fail repeatedly? Is backoff helping? |
| Expiry | Expired count/expiry queue, reason, business state reconciliation | Are expired messages being “silently lost”? |
| Consumer | `startedAt`, `finishedAt`, outcome, idempotency hits, handler error class | When did work **actually** run and finish? |
| Storage | Broker scheduler store, journal, persistent volume, DB availability | Can schedules recover after restart/disk failure? |

**Core acceptance tests:**

1. **Delay:** send at `t0` with 7-second delay; not received at `t0+1s`, received no earlier than `t0+7s`; record actual skew rather than demanding “exact 7,000 ms.”
2. **TTL:** delay greater than TTL; watch the expiry path and confirm no normal delivery.
3. **Retry:** attempt 1 rolls back, redelivery delay and `JMSXDeliveryCount`/`JMSRedelivered` behave as expected, subsequent attempt commits; also test max attempts→DLQ.
4. **Business cancel/reschedule:** create job generation 1, reschedule to generation 2; inject stale generation-1 trigger into queue; worker must **skip** based on DB.
5. **Crash boundary:** kill scheduler after DB outbox commit but before broker publish; relay recovers without producing two executions for the same occurrence.
6. **Timezone/misfire:** cross a DST boundary and downtime spanning a scheduled period; verify the documented skip/run-once/catch-up policy.
7. **Security:** separate permissions for users creating schedules, scheduler publishing commands, consumers reading queues, and operators inspecting DLQ/expiry; never share an admin account across all services.

## 12. Applied Exercises with Solutions

### Exercise 1 — Choosing the Mechanism

A service must send a “one-time after 30 seconds” reminder, with no cancel/reschedule feature, and consumers may briefly go offline.

**Hint:** Delayed delivery with a persistent message and durable broker scheduler is the simplest fit. Still enforce idempotency if the reminder must not duplicate, and handle expiry if it arrives too late.

### Exercise 2 — Multi-Month Schedule

A customer creates a schedule for “last business day of each month at 18:00,” pausable, auditable, and cancellable.

**Hint:** Business scheduler with DB `dueAt + timezone + calendar rule + version/state`, outbox, and consumer validation. Never delegate sole business truth to broker CRON.

### Exercise 3 — 503 Error After Receive

A worker receives an inventory update command and the API returns 503; you want retries after 2s, 4s, and capped at 10s.

**Hint:** Rollback/nack and a redelivery policy with 2,000 ms base delay, multiplier 2, max 10,000 ms, and attempt limit/DLQ. Do not immediately emit three new messages from the producer.

### Exercise 4 — Overlapping Mechanisms

Producer sets `deliveryDelay=15_000` and `timeToLive=5_000`.

**Hint:** The message can expire before becoming eligible for delivery. Inspect `JMSDeliveryTime`, `JMSExpiration`, and expiry address. Set TTL per real deadline, never shorter than not-before if you still intend the message to be processed.

### Exercise 5 — User Cancelled Yet Old Trigger Remains in Queue

Job generation 12 transitions to `CANCELLED`, yet the outbox relay already published the generation-11 message.

**Hint:** Consumer reads `workId/generation` from payload, checks DB, detects stale generation, and acks without running side effects. If the job was already RUNNING prior to cancellation, follow agreed cancellation semantics without promising to undo committed work.

### Exercise 6 — Counting “Work” Attempts

Classic scheduler uses `AMQ_SCHEDULED_REPEAT=2`; the message fires three scheduled times and the handler succeeds each time. Can those be called “two retries”?

**Hint:** No. Those are three scheduled triggers (initial + two repeats), with no failed rollback causing them. Retry count belongs to a separate mechanism.

### Exercise 7 — Failover Test

A PERSISTENT scheduled message was sent before a broker restart. After restarting on the same volume, a receiver does not see the message in `QueueBrowser` immediately.

**Hint:** It may still be **undue** and sitting in the scheduler/scheduled count rather than as a pending deliverable message; or there may be a persistence/mount/TTL issue. Inspect the broker scheduler store, scheduled count, due time, journal, expiry, and actual delivery.

## 13. Technical Conclusion

**Delivery delay, business schedules, and retries are three distinct layers**:

1. **Delivery delay:** producer sends an existing message; broker/client merely ensures it is **delivered no earlier than** a target time. Classic uses `AMQ_SCHEDULED_DELAY` with `schedulerSupport`; Artemis provides `JMSProducer.setDeliveryDelay` and `_AMQ_SCHED_DELIVERY`.
2. **Business schedule:** a domain commitment with `dueAt`, timezone, state, cancel/reschedule, occurrence/generation, and audit. DB scheduler + transactional outbox + consumer idempotency is the durable pattern when real operational requirements exist.
3. **Retry:** occurs **after a failed attempt**; governed by rollback/nack, redelivery delay/backoff, max attempts, and DLQ. Classic client `RedeliveryPolicy` and Artemis broker `address-settings` differ in placement and attempt-counting semantics.

Do not use `TTL` to create delays, do not use broker Cron as a business-schedule database, and do not publish fresh messages to simulate redelivery without duplicate controls. Ultimately, **none of the three mechanisms proves end-to-end exactly-once**: designs require business IDs, idempotency, state transitions, and failure observation/recovery.

## 14. Official Reference Documentation

- [Apache ActiveMQ Classic — Delay and Schedule Message Delivery](https://activemq.apache.org/components/classic/documentation/delay-and-schedule-message-delivery): `schedulerSupport`, `AMQ_SCHEDULED_DELAY`, period, repeat, CRON, `scheduledJobId`.
- [Apache ActiveMQ Classic — JMS 2.0 Support](https://activemq.apache.org/components/classic/documentation/jms2): status of delivery delay support in Classic.
- [Apache ActiveMQ Classic — Redelivery Policy](https://activemq.apache.org/components/classic/documentation/redelivery-policy): client backoff/limit configuration.
- [Apache ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling): retry, poison ACK, and DLQ.
- [Apache ActiveMQ Artemis 2.57.0 — Scheduled Messages](https://artemis.apache.org/components/artemis/documentation/latest/scheduled-messages.html): `_AMQ_SCHED_DELIVERY` and absolute epoch timestamps.
- [Apache ActiveMQ Artemis 2.57.0 — Message Redelivery and Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): broker `redelivery-delay`, multiplier, jitter, DLQ.
- [Apache ActiveMQ Artemis — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): address-level parameters.
- [Jakarta Messaging 3.1 — JMSProducer](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/JMSProducer.html): `setDeliveryDelay`, `setTimeToLive`, and delay start time in transacted sends.
- [PostgreSQL — SELECT / SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html): how multiple scheduler workers claim rows in queue-like tables, not a JMS broker guarantee.
