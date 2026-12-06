# Delayed Scheduling via Application Code or Version-Appropriate Features

**Chapter:** Retries and Failed Messages  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — Building asynchronous messaging systems with RabbitMQ, exchanges, queues, bindings, routing, and Java/Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load throttling, security, and cluster operations.

A retail application needs to do three things:

1. **Send a payment-reminder email after 15 minutes** from when an order is created.
2. **Retry an inventory API call after 5 seconds** when a consumer hits a transient failure.
3. **Schedule a renewal reminder 30 days ahead**, allowing cancellation or rescheduling if the customer changes plans.

All three look like “delayed messages,” yet **none should share the same blanket mechanism**:

- Case (1) is **initial delayed delivery**: the publisher sets a future delivery time at publish time. RabbitMQ **4.4+ with quorum queues** supports this natively via header `x-opt-delivery-time`.
- Case (2) is **delayed retry**: a consumer already received and failed to process the message, needing a delay before redelivery. RabbitMQ **4.3+ with quorum queues** has its own delayed retry feature; other versions/queue types can use TTL+DLX or an external coordinator.
- Case (3) is a **long-horizon business schedule with cancellation/modification**. An **application-managed durable scheduler** (database + worker/outbox) usually fits better because schedule state, ownership, and cancellation rights must be queryable, mutable, and auditable.

A seemingly quick option is the **Delayed Message Exchange plugin** using header `x-delay`. However, as of November 2026, the plugin's official repository states **“This Project Is No Longer Maintained”**. RabbitMQ 4.4 brings native capabilities to quorum queues, so **do not default to this plugin for new systems**. This area depends heavily on RabbitMQ version and queue type.

> **Principle:** A “delay” specifies the **earliest eligible time for delivery/processing**, not a promise of millisecond-exact execution. Choose where schedules live based on **durability, time horizon, cancellability, retry semantics, message volume, operations, and RabbitMQ version**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **delayed initial publish**, **delayed retry**, **deferred messages**, and **business schedulers**.
2. Explain why a publisher-confirmed message is **not necessarily available to consumers yet**.
3. Use `x-opt-delivery-time` with **RabbitMQ 4.4+ quorum queues** to schedule initial delivery, including via Java AMQP 0.9.1.
4. Configure **native delayed retry** on **RabbitMQ 4.3+ quorum queues**, distinguishing `all`, `failed`, `returned`, and linear backoff.
5. Use **TTL + DLX** to design compatible delays/retries where native features aren't available, while understanding head-of-line blocking and DLX-transfer loss risks.
6. Recognize the **Delayed Message Exchange plugin (`x-delayed-message` / `x-delay`)** as a legacy, unmaintained solution with specific limitations.
7. Design a **database-backed application scheduler** for long-term scheduling, cancellation/rescheduling, crash recovery, and multi-instance leasing.
8. Map delays through Spring AMQP/`RabbitTemplate` without confusing the plugin's `MessageProperties.setDelay` with native `x-opt-delivery-time`.
9. Handle **publisher confirms, mandatory returns, idempotency, outbox, ACKs**, and unknown outcomes during scheduling.
10. Write a Java lab comparing native delayed delivery against TTL+DLX, verifying messages do not arrive early and do eventually deliver.
11. Build a fault matrix covering broker restarts, worker crashes, routing changes, TTL expiry, multiple scheduler instances, and retry storms.
12. Select technology by broker version, queue type, and reliability requirements rather than copying outdated recipes.

## 2. Four Requirements Commonly Lumped Together as “Delay”

| Requirement | Who Decides the Delay? | Where Does the Message Live? | Example |
|---|---|---|---|
| **Initial delayed delivery** | Producer at publish time | Routed/persisted, waiting to become available on queue | Send reminder 15 minutes later |
| **Delayed retry** | Consumer/broker after failure | Returned to source queue and held until retry deadline | DB 503, retry after 5s |
| **Deferred message** | Consumer when prerequisites aren't met | Held with token, claimable early on demand | Event v3 waiting for v2 |
| **Application business schedule** | Business service/scheduler | Stored in DB/durable store; published when due | Next month's renewal, cancellable |

### 2.1. Comparison Diagram

```mermaid
flowchart TB
    P["Publisher / business service"] --> CHOICE{"What kind of delay?"}
    CHOICE -->|"Initial delivery at time T"| Q44["RabbitMQ 4.4+ quorum<br/>x-opt-delivery-time"]
    CHOICE -->|"Retry failed delivery"| QR["RabbitMQ 4.3+ quorum<br/>delayed retry"]
    CHOICE -->|"Cancellable/editable, long horizon"| DB[("DB scheduled_jobs / outbox")]
    CHOICE -->|"Older broker/queue, simple delay"| TTL[("TTL wait queue → DLX")]
    DB --> RELAY["Scheduler worker<br/>confirm publish"]
    RELAY --> WORK[("Work queue")]
    Q44 --> WORK
    QR --> WORK
    TTL --> WORK
```

This diagram is a **feature-based decision tree**, not a rule that every system needs all four. Never pick a mechanism merely because the word “delay” sounds similar.

### 2.2. Minimum Delay Is Not On-Time Execution

Distinguish these timestamps:

- `requestedAt`: when business logic created the schedule.
- `dueAt/notBefore`: **never execute before** this instant.
- `acceptedAt`: when the broker or DB durably persisted the job.
- `availableAt`: when the broker makes it available to consumers.
- `deliveredAt`: when the client actually receives the message.
- `startedAt`: when the handler begins running.
- `committedAt`: when the business side effect commits.

We generally want:

\[
committedAt \ge dueAt
\]

and measure delay variance as:

\[
lateness = committedAt - dueAt
\]

Yet this invariant is not automatic if clocks drift, the queue type ignores the header, the consumer ignores `notBefore`, or the message was mistakenly routed to a classic queue. For time-sensitive jobs, **the consumer must re-verify `dueAt` against a trusted business source**.

### 2.3. Event TTL vs. Scheduled Delivery

- **Message TTL** (`x-message-ttl` or `expiration`) specifies when a message **expires and is removed from its current queue**; with a DLX, it may be routed elsewhere.
- **Scheduled delivery** specifies when a message **becomes eligible for consumer delivery**.
- **Business deadline** specifies until when the business operation remains valid (e.g., pay before 12:00).

These three mechanisms serve different purposes; never treat “TTL = 15 minutes” as a promise that “the reminder runs at exact minute 15.”

## 3. RabbitMQ Version Decision Table — Check Before Writing Code

| Environment | Initial Future Delivery | Delayed Retry After Consumer Failure | Recommendation |
|---|---|---|---|
| **RabbitMQ 4.4+, quorum queue** | **Native `x-opt-delivery-time`** | **Native quorum delayed retry** (since 4.3) | Prefer when SLA and semantics fit |
| **RabbitMQ 4.3.x, quorum queue** | No 4.4 native initial delayed publish | Native delayed retry | Use app DB scheduler or TTL+DLX for initial scheduling |
| **RabbitMQ ≤4.2, classic/quorum** | Do not rely on 4.4 native header | No 4.3 native quorum delayed retry | App DB scheduler / TTL+DLX |
| **RabbitMQ 4.4+, classic queue** | Do not assume native quorum header is honored | No quorum delayed retry on classic | App DB scheduler / TTL+DLX |
| **Legacy broker with compatible Delayed Message Exchange plugin** | `x-delayed-message`, `x-delay` | Can use plugin to republish | **Legacy only**; plugin is unmaintained |
| **Systems needing cancel/edit over weeks/months** | DB scheduler/outbox | DB scheduler for complex workflows | Durable, queryable, cancellable |

Sources: [RabbitMQ Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues), [RabbitMQ 4.4 Highlights](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release), [Delayed Message Exchange plugin README](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange).

**Version notes:**

- 4.3 native **delayed retry** applies when a consumer returns a delivery to a quorum queue.
- 4.4 native **delayed messages** let producers choose a future timestamp; also adds **deferred messages** over AMQP 1.0.
- 4.4 **does not make the Delayed Message Exchange plugin a built-in exchange**.
- Setting `x-delay` on an ordinary exchange **creates no delay**.
- Putting `x-opt-delivery-time` on a message sent to a classic queue **does not mean** the classic queue will delay it like 4.4 quorum queues.
- Feature names in an old blog post **do not** replace checking the release/version running in your cluster.

### 3.1. What Environment Facts Must Be Verified?

Before choosing an approach:

1. RabbitMQ **server version**, and whether a mixed-version cluster is running.
2. Target queue type: **quorum or classic**, and whether the source provides replicated safety / quorum leadership.
3. Protocol/client: AMQP 0.9.1 vs. AMQP 1.0; Java/Spring AMQP version.
4. Enabled capabilities: native policies, feature flags (if any), legacy plugins.
5. Delay horizon: seconds/minutes/hours vs. months/years.
6. Requirements for cancellation, changing `dueAt`, schedule queries, and tenant quotas.
7. Crash/reconnect safety and desired fault-tolerance model.
8. “Not early” vs. “on-time ±1s” goals; clock skew and queue backlog.
9. Scheduled message volume and memory/disk/queue-length budgets.
10. Retry policies, poison DLQ, idempotency, replay, and auditing.

Never attempt to convert an existing classic queue to quorum by redeclaring it with a different `x-queue-type`; that fails with `PRECONDITION_FAILED` and requires a dedicated migration plan.

## 4. RabbitMQ 4.4+: Native Delayed Messages on Quorum Queues

Starting in RabbitMQ 4.4, producers can specify an **absolute Unix epoch milliseconds timestamp** for initial delivery:

```text
Header (AMQP 0.9.1): x-opt-delivery-time = Long(epochMillis)
AMQP 1.0: message annotation x-opt-delivery-time
Queue type: quorum
Feature: supported in RabbitMQ 4.4+
```

Example: `2026-12-01T09:00:00Z` → convert to epoch milliseconds and set in the header. Do **not** pass `"900000"` as a relative offset like the `x-delay` plugin.

### 4.1. What Does the Broker Do on Publish?

```mermaid
sequenceDiagram
    participant P as Publisher
    participant E as Exchange
    participant Q as Quorum queue 4.4+
    participant C as Consumer
    P->>E: Publish with x-opt-delivery-time=T
    E->>Q: Route now
    Q->>Q: Replicate and persist now
    Q-->>P: Publisher confirm after queue acceptance
    Note over Q: Message retained, not available until T
    Q->>C: Deliver at/after T (subject to capacity)
    C-->>Q: ACK after business commit
```

**Routing and replication happen immediately at publish time.** Therefore the target queue must exist and routing must resolve **when publishing**, not when the timer fires. The quorum queue confirms publication once durably accepted per its protocol—**not** waiting until delivery time to confirm.

Advantage over TTL+DLX: no internal republish upon expiration, eliminating a queue-transfer hop with loss/duplicate exposure. Trade-off: delayed messages still **count toward queue length limits** and consume queue resources.

### 4.2. Java AMQP 0.9.1: Minimal Native Delayed Publish

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.time.Instant;
import java.time.Duration;
import java.util.Map;

long dueAt = Instant.now()
        .plus(Duration.ofMinutes(15))
        .toEpochMilli();

AMQP.BasicProperties props =
        new AMQP.BasicProperties.Builder()
                .messageId("reminder-order-1001")
                .deliveryMode(2)  // persistent
                .contentType("application/json")
                // Type is Long; not String or Integer.
                .headers(Map.of(
                        "x-opt-delivery-time", Long.valueOf(dueAt)))
                .build();

channel.confirmSelect();
channel.basicPublish(
        "orders.events", "orders.reminder",
        true, props, bodyBytes);
channel.waitForConfirmsOrDie(10_000);
```

This snippet illustrates **publishing** and assumes `channel`, `bodyBytes`, exchanges, bindings, and the quorum queue already exist properly. Production also needs **mandatory returns**, correlation, outage/retry handling, and `eventId`/idempotency.

**Common mistakes:**

```java
// NOT RabbitMQ 4.4 native scheduled delivery:
headers.put("x-delay", 900_000); // Legacy plugin, different semantics

// NOT epoch milliseconds:
headers.put("x-opt-delivery-time", "900000"); // Wrong String type and meaning

// NOT a queue declaration argument:
queueArgs.put("x-opt-delivery-time", ...); // Wrong place
```

### 4.3. Delay Lives on the Broker Timeline, Not a JVM Process Timer

Once confirmed on a durable quorum queue, the app does not need `Thread.sleep` or an in-memory `ScheduledFuture` staying alive until delivery. If the app restarts during the wait, the message stays in the quorum queue (subject to durability/availability).

Still, never infer **exactly-once execution**: consumer ACKs can be lost after business commit, and publishers can retry after confirm UNKNOWN.

### 4.4. Clock Skew and `notBefore`

`x-opt-delivery-time` is an absolute timestamp. Publisher and broker clocks can drift. If a consumer receives a message slightly earlier than the business time stored in the DB, re-check `businessNotBefore` in the handler. If `now < notBefore`, defer or reschedule cleanly rather than executing side effects early.

Never promise 1 ms precision merely because the header uses milliseconds. Actual latency depends on queue backlog, consumer availability, prefetch, network, broker load, and downstream services.

### 4.5. When Native 4.4 Is Not Enough

- Jobs must be easily **cancelled or rescheduled** after publish.
- Schedules span months or years and require per-tenant querying, auditing, and state updates.
- Need cron expressions, timezones/holidays/business hours, recurrence, or approval workflows.
- Targets include classic queues or mixed-version clusters lacking uniform semantics.
- Need broker-vendor independence.
- Must enforce once-only business job execution by invariant rather than at-least-once message delivery alone.

In these cases, use a durable database-backed application scheduler plus consumer-side business state verification.

## 5. RabbitMQ 4.3+: Native Delayed Retry on Quorum Queues

This is a **distinct mechanism** from 4.4 `x-opt-delivery-time`. When a consumer receives a message and **returns it to the queue** via the corresponding reject/nack/modified action, the source quorum queue can hold it in a waiting state before redelivering.

### 5.1. Linear Backoff — Not Exponential

Per quorum queue documentation:

\[
delay = \min(minDelay \times deliveryCount,\ maxDelay)
\]

For example, with `minDelay=1000 ms`, `maxDelay=30000 ms`, and returns incrementing the failure count:

| Failed Delivery Count | Expected Delay |
|---:|---:|
| 1 | 1 s |
| 2 | 2 s |
| 3 | 3 s |
| 10 | 10 s |
| 30 | 30 s |
| 31 | 30 s |

If a return does not increment the failed delivery count, delay will not grow solely because you emit more `basic.nack(requeue=true)` calls. That is why **return type** matters.

### 5.2. Four Delayed Retry Types

| `delayed-retry-type` | Meaning on Quorum Queues 4.3+ |
|---|---|
| `disabled` | Default: no native delayed retry applied |
| `all` | Delay all returned messages, regardless of whether failure count increments |
| `failed` | Delay only returns marked as failed processing, e.g. `basic.reject(requeue=true)` |
| `returned` | Delay only returns that **do not** increment failure count, e.g. `basic.nack(requeue=true)` |

In RabbitMQ **4.3+**, `basic.reject(requeue=true)` and `basic.nack(requeue=true)` have different **failure-counting** semantics: reject indicates processing failure, while a NACK return leaves the failed-delivery count unchanged unlike legacy behavior. Size retry budgets for your version and never rely on `delivery-limit` alone to stop a NACK loop.

### 5.3. Policy Configuration (Preferred for Production)

```bash
rabbitmqctl set_policy -p / qq-delayed-retry \
  '^orders\.qq\.work$' \
  '{"delayed-retry-type":"all","delayed-retry-min":1000,"delayed-retry-max":30000}' \
  --apply-to quorum_queues --priority 10
```

This command is an **illustration for an authorized lab vhost**. Never apply broad regex patterns in production without change approval. Check RabbitMQ version, source queue type, and active policies first.

### 5.4. Queue Arguments for Creating a New Lab Queue

```java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");
args.put("x-delayed-retry-type", "all");
args.put("x-delayed-retry-min", 1_000);
args.put("x-delayed-retry-max", 5_000);

channel.queueDeclare("lab.qq.delayed-retry", true, false, false, args);
```

This requires a RabbitMQ 4.3+ **new** quorum queue with no conflicting policies/arguments. In production, prefer policies for easy updates instead of hardcoded queue arguments that require queue recreation.

### 5.5. How Consumers Use It

```java
// Message was delivered; processing hit a transient failure.
channel.basicReject(deliveryTag, true); // return and record failure
// Or:
channel.basicNack(deliveryTag, false, true); // return without failed count
```

**Native delayed retry is not triggered automatically just by “throwing an exception” in a raw Java callback.** The consumer/container must settle the delivery appropriately under a properly configured policy. With Spring AUTO mode, how exceptions map to reject/nack/requeue also depends on the container, retry interceptor, and error handler.

### 5.6. Broker Delayed Retry Does Not Replace Classifiers and Deadlines

A message with a permanent schema error must never be requeued to wait 30 seconds and loop forever. Consumers still must classify TRANSIENT/DATA/BUSINESS/UNKNOWN, check deadlines, and route permanent failures to a terminal DLQ/quarantine.

If the database goes completely down, RabbitMQ 4.4 documentation recommends **pausing consumers** rather than queuing millions of retrying messages simultaneously. Native delayed retry fits isolated transient failures, not replacing circuit breakers and admission control.

## 6. RabbitMQ 4.4+: Deferred Messages as a Specialized Option via AMQP 1.0

RabbitMQ 4.4 also introduces **deferred messages** on quorum queues. A consumer can:

1. Receive event v3 while still waiting on event v2.
2. **Defer** v3 with `x-opt-deferral-token` and a fallback `x-opt-delivery-time`.
3. Once v2 completes, **claim** v3 by token ahead of the fallback deadline.
4. If unclaimed, v3 becomes available again at the fallback deadline.

This differs from **delayed retry** (backoff-based auto-wait) and **initial delayed publishing**.

Conceptual example with **RabbitMQ AMQP 1.0 Java client 1.7.0+**:

```java
// Inside AMQP 1.0 client handler:
context.defer("order-42:v3", Duration.ofHours(1));

// Once prerequisite completes:
consumer.claimDeferred("order-42:v3");
```

This snippet illustrates the documented API and is **not a standalone program**. **AMQP 0.9.1 consumers do not have this same defer/claim token API.** Do not copy `context.defer` into Java client 0.9.1 or a Spring `RabbitListener` running over AMQP 0.9.1.

Deferred messages also consume queue resources/limits. Workflows requiring long-lived user state, cancellation, or schedule edits still warrant a durable inbox/scheduler.

## 7. TTL + DLX: Traditional Delay for Brokers/Queues Without Native Support

A common pattern, especially on RabbitMQ < 4.3 or classic queues:

```mermaid
flowchart LR
    P["Publisher"] --> WQ[("retry.wait.5s<br/>x-message-ttl=5000")]
    WQ -->|"expired"| DLX{"retry.back.exchange<br/>DLX"}
    DLX -->|"order.work"| WORK[("orders.work")]
    WORK --> C["Consumer"]
```

**Key insight:** TTL **expires messages inside the wait queue**, and DLX **routes them to the target queue**; this is not a direct scheduled-delivery feature of a RabbitMQ queue.

### 7.1. Declaring a Wait Queue with `x-message-ttl`

```java
channel.exchangeDeclare(
        "retry.back.exchange", "direct", true);

channel.queueDeclare(
        "orders.work", true, false, false, null);
channel.queueBind(
        "orders.work", "retry.back.exchange", "order.work");

Map<String, Object> args = new HashMap<>();
args.put("x-message-ttl", 5_000);
args.put("x-dead-letter-exchange", "retry.back.exchange");
args.put("x-dead-letter-routing-key", "order.work");
channel.queueDeclare(
        "retry.wait.5s", true, false, false, args);
```

Each message entering `retry.wait.5s` waits until TTL expires, then the broker dead-letter republishes it to `retry.back.exchange`, routing into `orders.work`.

**Do not attach a consumer to the TTL wait queue**, or messages will be consumed before their TTL expires.

### 7.2. Per-Message Expiration Risks Head-of-Line Blocking

An older technique publishes messages with per-message `expiration="5000"`/`"20000"` into a shared retry queue:

```text
Queue order:
  M1: expiration=20s
  M2: expiration=2s
```

In many cases, M2 expires earlier yet **is not immediately dead-lettered** while sitting behind unexpired M1. RabbitMQ sweeps expired messages when they reach the head of the queue (or on specific queue/policy events). Thus **a single retry queue with varying per-message TTLs is not an earliest-deadline scheduler**.

Simpler design:

```text
retry.wait.1s  -> work
retry.wait.5s  -> work
retry.wait.30s -> work
retry.wait.5m  -> work
```

Each bucket uses a **fixed queue-level TTL** and a DLX back to work. It still makes no exact-time promise, yet eliminates scenarios where a 2s message gets stuck behind a 20s message in one shared per-message-TTL queue.

### 7.3. Do Not Confuse Queue TTL with Message TTL

- `x-message-ttl`: applies to messages; can dead-letter upon expiry.
- `expiration`: per-message TTL.
- `x-expires`: expires the **queue itself** when unused per queue-lifecycle semantics. When a queue is deleted by `x-expires`, messages inside **are not dead-lettered**.

A retry topology using `x-expires` to “wait 5 seconds and forward to DLX” is **broken**.

### 7.4. At-Most-Once Risk Upon TTL Expiry

When a message expires in a wait queue, the broker dead-letters it through an internal exchange. Default dead-lettering **does not use publisher confirms** for that transfer; if the target queue is unavailable, unroutable, or encounters an unsafe failure, the message can be lost.

Where stronger durability is required, a quorum source supports **at-least-once dead-lettering** with `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, and associated prerequisites. That adds **resource overhead**, pending backlog, duplicate risk, and policy-migration constraints. Never assume classic TTL+DLX provides the same durability as 4.4 native quorum delayed messages.

### 7.5. Retry Cycles and `x-death`

RabbitMQ updates `x-death` only when a message **actually dead-letters** (`expired`/`rejected`/`maxlen`/`delivery_limit`). `x-death.count` compacts by `queue+reason`; it does **not** equal business attempts if the app republishes fresh messages or retries in-process with Spring.

TTL+DLX can reorder work and create source → retry → source loops. Pair it with `eventId`, durable attempt tracking, max retries, and a terminal DLQ. Never construct infinite cycles for unfixable data errors.

## 8. Application Scheduler: When You Need a True Business Schedule

For jobs needing **long horizons, cancellation/rescheduling, querying/auditing, condition-based triggers, or strict SLAs**, use application-owned durable storage:

```mermaid
flowchart LR
    CMD["Business command"] --> TX[("DB transaction<br/>business state + schedule row")]
    TX --> SC["Scheduler workers<br/>claim due jobs"]
    SC --> PUB["RabbitMQ publisher<br/>confirms + returns"]
    PUB --> EX{"Exchange"}
    EX --> Q[("Consumer work queue")]
    Q --> CON["Idempotent consumer"]
    SC --> AUD[("Schedule state/attempt audit")]
```

Once the business transaction commits, a **schedule row** exists durably and survives pod restarts. Scheduler workers wake periodically, claim due rows, publish, and record results—no need to keep `ScheduledFuture` instances alive across days.

### 8.1. Why Not Rely Solely on `Thread.sleep` / `ScheduledExecutorService`?

```java
// Safe only if task loss is acceptable and auditing is unnecessary:
scheduler.schedule(() -> publishReminder(orderId),
        15, TimeUnit.MINUTES);
```

If the JVM/pod restarts before 15 minutes pass, schedules in RAM **vanish**. Across 20 pods, two pods might schedule the same task; without idempotency, duplicate actions occur. `ScheduledExecutorService` is an **executor**, not a durable scheduler.

It suits **best-effort** internal timers, cache refreshes, or non-critical reminders; it should never be the sole source of truth for payments, inventory reservations, or business-deadline notifications.

### 8.2. Separating Schedule Identity from Event Identity

A job row includes:

- `scheduleId`: identifies the **schedule**.
- `eventId`: logical message ID used when publishing.
- `aggregateId`: target order/account.
- `dueAt`: earliest eligible execution timestamp.
- `expiresAt` or `businessDeadline`: cutoff after which stale execution must be skipped.
- `state`: `PENDING`/`CLAIMED`/`PUBLISHED`/`CANCELLED`/`FAILED`.
- `leaseOwner`, `leaseUntil`: prevent multiple workers from claiming simultaneously.
- `attemptCount`, `nextAttemptAt`: handle publisher failures.
- `payload/schemaVersion`: payload or reconstructible reference.
- `updatedAt` and audit metadata.

**Cancellation must have real force:** if a user cancels after the job already published yet before consumer processing, never assume the message “vanished from RabbitMQ.” The consumer must re-check `scheduleId`/business state before applying side effects, or follow an explicit cancellation command/version.

## 9. Schema and State Machine for a DB Scheduler

Concise PostgreSQL example:

```sql
CREATE TABLE scheduled_messages (
    schedule_id UUID PRIMARY KEY,
    event_id VARCHAR(150) NOT NULL UNIQUE,
    aggregate_id VARCHAR(150) NOT NULL,
    payload JSONB NOT NULL,
    due_at TIMESTAMPTZ NOT NULL,
    business_deadline TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempt_count INT NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL,
    lease_owner VARCHAR(150),
    lease_until TIMESTAMPTZ,
    claim_generation BIGINT NOT NULL DEFAULT 0,
    last_error VARCHAR(500),
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (status IN (
        'PENDING', 'CLAIMED', 'PUBLISHED',
        'CANCELLED', 'FAILED'
    )),
    CHECK (attempt_count >= 0)
);

CREATE INDEX scheduled_messages_due_idx
ON scheduled_messages (next_attempt_at, due_at)
WHERE status IN ('PENDING', 'CLAIMED');
```

A schedule **must be inserted in the same DB transaction** as business state if the contract guarantees “creating an order always creates a reminder schedule”:

```sql
BEGIN;

INSERT INTO orders(order_id, status)
VALUES ('O-1001', 'UNPAID');

INSERT INTO scheduled_messages(
    schedule_id, event_id, aggregate_id,
    payload, due_at, next_attempt_at
)
VALUES (
    '11111111-1111-1111-1111-111111111111',
    'reminder-O-1001-v1',
    'O-1001',
    '{"orderId":"O-1001","kind":"PAYMENT_REMINDER"}',
    NOW() + INTERVAL '15 minutes',
    NOW() + INTERVAL '15 minutes'
);

COMMIT;
```

Without a shared transaction, the service could insert the order and crash before inserting the schedule (dual-write gap).

### 9.1. Claiming Due Jobs with `FOR UPDATE SKIP LOCKED`

In a short transaction, a worker claims only **due `PENDING` jobs** or **expired-lease `CLAIMED` jobs**:

```sql
WITH due AS (
    SELECT schedule_id
    FROM scheduled_messages
    WHERE due_at <= NOW()
      AND (
          (
              status = 'PENDING'
              AND next_attempt_at <= NOW()
          )
          OR (
              status = 'CLAIMED'
              AND lease_until <= NOW()
          )
      )
    ORDER BY next_attempt_at, schedule_id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE scheduled_messages AS s
SET status = 'CLAIMED',
    lease_owner = :worker_id,
    lease_until = NOW() + INTERVAL '30 seconds',
    claim_generation = claim_generation + 1,
    attempt_count = attempt_count + 1,
    updated_at = NOW()
FROM due
WHERE s.schedule_id = due.schedule_id
RETURNING s.*;
```

**Never hold DB transactions or row locks open while awaiting RabbitMQ confirms.** Commit the claim first, publish out-of-band, and update final state in a separate transaction.

`due_at <= NOW()` prevents claiming jobs early even if `next_attempt_at` was set improperly. If a schedule is past `businessDeadline`, the worker should mark it terminal/alert per contract instead of publishing stale jobs blindly. Every system must define exact due criteria, deadline rules, and cancellation behavior while `CLAIMED`.

### 9.2. Leases and Fencing Tokens

Race scenario:

```text
Worker A claims job, 30s lease.
A hits a 40s network stall.
Worker B sees lease expired, claims job, and publishes cleanly.
A wakes up and publishes too.
```

Leases alone **do not prevent** duplicate publishes/side effects. Combine:

- `claim_generation` or a fencing token incremented on every claim.
- When marking `PUBLISHED`, guard with `WHERE schedule_id=? AND lease_owner=? AND claim_generation=?`.
- Stable `eventId` plus consumer idempotency to suppress duplicate business effects.
- Lease heartbeats/extensions when publishing/awaiting confirms legitimately runs long.
- Publisher confirms and reconciliation when ACK outcome is UNKNOWN.

Even DB fencing cannot merge two separate `basicPublish` calls if an old worker already dispatched before rechecking its lease. **At-least-once publish + idempotent consumer** is the realistic design.

### 9.3. After Publish Confirms

```text
DB claim commits
  → publish message with stable eventId
  → publisher confirm ACK + no mandatory return
  → mark status=PUBLISHED (matching lease generation)
```

If publish confirm is UNKNOWN, **never falsely mark `PUBLISHED`**. Keep the job retryable; since the broker may already hold the message, retries must reuse the **same `eventId`**.

### 9.4. Cancellation and Rescheduling

```sql
-- Cancel only schedules not yet published:
UPDATE scheduled_messages
SET status = 'CANCELLED',
    updated_at = NOW()
WHERE schedule_id = :schedule_id
  AND status = 'PENDING';
```

A `CLAIMED` job needs coordination, pre-publish claim validation, and a race policy for cancellations. A `PUBLISHED` job requires a **consumer check** against latest business state before acting; RabbitMQ has no standard API to search and delete a single message by `eventId` inside a quorum queue.

Rescheduling `dueAt` should carry a version/epoch. If the scheduler already emitted an older message, the consumer acts only when the message's `scheduleVersion` matches the DB's current version.

### 9.5. Auditing State Transitions

```text
PENDING
   ├─(due)→ CLAIMED
   │           ├─(confirmed)→ PUBLISHED
   │           ├─(timeout/unknown)→ PENDING nextAttemptAt
   │           ├─(lease expires)→ CLAIMED by another worker
   │           └─(too many failures)→ FAILED + alert
   └─(cancel/reschedule)→ CANCELLED / PENDING new version
```

`FAILED` does not mean the message was lost—it means automatic scheduling stopped due to retry budget or deadline and needs triage. Never delete rows just to shrink `PENDING` counts on a dashboard.

## 10. Selecting a Scheduler Backend by Requirements

| Criterion | RabbitMQ 4.4 Native Quorum | RabbitMQ 4.3 Native Retry | TTL + DLX | Application DB Scheduler |
|---|---|---|---|---|
| Initial scheduling | **Yes** | Not its purpose | Yes, via wait queue | **Yes** |
| Delay failed delivery | Can republish with delay, differs from settlement | **Yes** | **Yes** | Yes, if consumer hands off durably |
| Per-message custom times | **Yes**, absolute timestamp | Queue policy backoff | Per-message TTL has trade-offs; buckets preferred | **Yes**, arbitrary `dueAt` |
| Cancel / edit after send | No scheduler CRUD API | No scheduler CRUD API | Hard, no delete by `eventId` | **Best** |
| Weeks/months horizon | Watch capacity/retention/ops | Unsuited to business horizons | Error-prone, many pitfalls | **Better suited** |
| Per-event retry budget/max attempts | App must track | App / broker delivery limit | App must track | Durably stored in DB |
| Native on classic queues | No | No | Yes, traditional pattern | Independent of queue type |
| Cross-node safety | Quorum replication | Quorum replication | Depends on source queue/DLX strategy | Depends on DB HA + broker confirms |
| Pending visibility/monitoring | Delayed column in quorum UI | Delayed retries in quorum UI | Ready in wait queues, `x-death` | Query DB, full audit trail |
| Precision | Not hard real-time | Not hard real-time | Not hard real-time | Depends on polling/clocks/workers |
| Key failure boundary | Confirm/ACK & queue capacity | Redelivery/limits | DLX internal republish | DB claim → publish → DB finalize |

**No technology by itself guarantees “exactly-once, exact-time business side effects.”** Business idempotency, validation, and operational discipline remain mandatory.

## 11. Java Lab: Native 4.4 Quorum and TTL+DLX in One Program

This lab uses **one AMQP 0.9.1 publisher**, two independent mechanisms, and one reader observing outputs:

- **NATIVE branch:** `NATIVE-...` published directly to a **quorum queue** with `x-opt-delivery-time = now + 6 seconds`.
- **TTL branch:** `TTL-...` published to a **classic wait queue** with `x-message-ttl=1500`, expiring through a DLX into a classic ready queue.
- The publisher awaits confirms **immediately after initial publish**; confirming does not mean messages are available yet.
- The reader confirms the NATIVE message is **not delivered early**, then awaits both deliveries.
- Measured timings **illustrate real-world behavior**, never asserting millisecond-exact timers.

### 11.1. Lab Prerequisites

- RabbitMQ **4.4+** for the native branch to work properly; never run native assertions against 4.3 or a classic target.
- JDK 17+, RabbitMQ Java Client (AMQP 0.9.1) 5.x.
- Lab broker on `localhost:5672`, sample credentials `labuser/labpass`.
- Fresh UUID-suffixed queues/exchanges; never touch production queues.
- A single-node 4.4 broker suffices for functional verification; it does **not** test multi-node quorum failover/replication.

If starting a separate lab container, only bind ports that are free on the host:

```bash
docker run -d --name rabbitmq-delay-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Never stop/delete shared brokers or reuse existing container names to “reset” an experiment.

Maven dependency:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

The client version is an example for Java 17; verify project dependency management and compatibility for production.

### 11.2. Lab Topology Diagram

```mermaid
flowchart LR
    P["Publisher with confirms"] -->|"x-opt-delivery-time=T"| N[("NATIVE<br/>quorum queue 4.4")]
    P --> W[("TTL WAIT<br/>classic queue TTL=1500")]
    W -->|"expired"| D{"DLX<br/>direct"}
    D -->|"ready"| R[("TTL READY<br/>classic queue")]
    N --> C["Reader after T"]
    R --> C
```

### 11.3. Standalone Java Code

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;

public final class VersionAwareDelayLab {
    private static final long NATIVE_DELAY_MS = 6_000L;
    private static final int WAIT_TTL_MS = 1_500;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String suffix = UUID.randomUUID()
                .toString().substring(0, 8);

        String nativeQ = "lab.delay.native.qq." + suffix;
        String waitQ = "lab.delay.wait.classic." + suffix;
        String readyQ = "lab.delay.ready.classic." + suffix;
        String dlx = "lab.delay.back.dlx." + suffix;

        String nativeId = "NATIVE-" + suffix;
        String ttlId = "TTL-" + suffix;
        Set<String> returnedIds = ConcurrentHashMap.newKeySet();

        try (Connection connection =
                     factory.newConnection("delay-lab-" + suffix);
             Channel setup = connection.createChannel();
             Channel publisher = connection.createChannel();
             Channel reader = connection.createChannel()) {

            // 1. Quorum queue: native initial delay
            //    exists only in RabbitMQ 4.4+.
            setup.queueDeclare(
                    nativeQ, true, false, false,
                    Map.of("x-queue-type", "quorum"));

            // 2. Classic ready queue fed by DLX.
            setup.exchangeDeclare(
                    dlx, BuiltinExchangeType.DIRECT, true);
            setup.queueDeclare(
                    readyQ, true, false, false,
                    Map.of("x-queue-type", "classic"));
            setup.queueBind(readyQ, dlx, "ready");

            // 3. Classic wait queue 1500ms; upon expiry
            //    dead-letters to readyQ via DLX.
            Map<String, Object> waitArgs = new HashMap<>();
            waitArgs.put("x-queue-type", "classic");
            waitArgs.put("x-message-ttl", WAIT_TTL_MS);
            waitArgs.put("x-dead-letter-exchange", dlx);
            waitArgs.put("x-dead-letter-routing-key", "ready");

            setup.queueDeclare(
                    waitQ, true, false, false, waitArgs);

            publisher.confirmSelect();
            publisher.addReturnListener(returned ->
                    returnedIds.add(
                            returned.getProperties().getMessageId()));

            long dueAt = Instant.now()
                    .plusMillis(NATIVE_DELAY_MS)
                    .toEpochMilli();

            AMQP.BasicProperties nativeProps =
                    new AMQP.BasicProperties.Builder()
                            .messageId(nativeId)
                            .deliveryMode(2)
                            .contentType("text/plain")
                            .contentEncoding("UTF-8")
                            .headers(Map.of(
                                    "x-opt-delivery-time",
                                    Long.valueOf(dueAt)))
                            .build();

            // 4. Publish to quorum queue via default exchange.
            publisher.basicPublish(
                    "", nativeQ, true, nativeProps,
                    nativeId.getBytes(StandardCharsets.UTF_8));

            AMQP.BasicProperties ttlProps =
                    new AMQP.BasicProperties.Builder()
                            .messageId(ttlId)
                            .deliveryMode(2)
                            .contentType("text/plain")
                            .contentEncoding("UTF-8")
                            .build();

            // 5. Publish to TTL wait queue.
            publisher.basicPublish(
                    "", waitQ, true, ttlProps,
                    ttlId.getBytes(StandardCharsets.UTF_8));

            // 6. Publisher confirms only show initial publish
            //    was accepted by the broker.
            publisher.waitForConfirmsOrDie(10_000);

            require(!returnedIds.contains(nativeId)
                            && !returnedIds.contains(ttlId),
                    "One initial publish was unroutable");

            System.out.println("Publisher confirmed both messages.");
            System.out.println("NATIVE dueAt UTC: "
                    + Instant.ofEpochMilli(dueAt));

            // 7. Right after confirm: native message must not
            //    be delivered yet if well ahead of dueAt.
            GetResponse tooEarly = reader.basicGet(
                    nativeQ, false);
            require(tooEarly == null,
                    "Native message was available too early; "
                    + "verify RabbitMQ 4.4 and quorum queue");

            boolean gotNative = false;
            boolean gotTtl = false;

            long timeout = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(20);

            while (System.nanoTime() < timeout
                    && !(gotNative && gotTtl)) {

                if (!gotTtl) {
                    GetResponse ready = reader.basicGet(
                            readyQ, false);

                    if (ready != null) {
                        require(ttlId.equals(
                                        ready.getProps().getMessageId()),
                                "Wrong TTL eventId");

                        // DLX from wait queue populates x-death.
                        Map<String, Object> headers =
                                ready.getProps().getHeaders();
                        require(headers != null
                                        && headers.containsKey("x-death"),
                                "Expected x-death on TTL transfer");

                        System.out.println("TTL delivered at "
                                + Instant.now());

                        reader.basicAck(
                                ready.getEnvelope().getDeliveryTag(),
                                false);
                        gotTtl = true;
                    }
                }

                if (!gotNative) {
                    GetResponse nativeDelivery =
                            reader.basicGet(nativeQ, false);

                    if (nativeDelivery != null) {
                        require(nativeId.equals(
                                        nativeDelivery.getProps()
                                                .getMessageId()),
                                "Wrong native eventId");

                        // Log timestamp to observe skew,
                        // DO NOT assert exact milliseconds.
                        System.out.println("NATIVE delivered at "
                                + Instant.now());

                        reader.basicAck(
                                nativeDelivery.getEnvelope()
                                        .getDeliveryTag(),
                                false);
                        gotNative = true;
                    }
                }

                if (!(gotNative && gotTtl)) {
                    Thread.sleep(100);
                }
            }

            require(gotTtl, "TTL/DLX message not observed");
            require(gotNative, "4.4 native delayed message missing");

            System.out.println(
                    "PASS: native and TTL+DLX both delivered");
            System.out.println("Native quorum queue: " + nativeQ);
            System.out.println("TTL wait queue:      " + waitQ);
            System.out.println("TTL ready queue:     " + readyQ);
            System.out.println("TTL DLX:             " + dlx);

            // Do not auto-delete resources before capturing
            // logs/Management UI screenshots. Clean up only the
            // four resources containing this run's suffix.
        }
    }

    private static void require(
            boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }
}
```

### 11.4. Expected Output (Illustrative, Not an Executed Run)

```text
Publisher confirmed both messages.
NATIVE dueAt UTC: 2026-11-28T09:10:06Z
TTL delivered at 2026-11-28T09:10:01.6Z
NATIVE delivered at 2026-11-28T09:10:06.1Z
PASS: native and TTL+DLX both delivered
Native quorum queue: lab.delay.native.qq.<suffix>
TTL wait queue:      lab.delay.wait.classic.<suffix>
TTL ready queue:     lab.delay.ready.classic.<suffix>
TTL DLX:             lab.delay.back.dlx.<suffix>
```

Timestamps are **illustrative** and vary by load/clock; record the actual values observed on your machine.

### 11.5. Notable Assertions

1. **Confirms happen before delayed delivery:** publish succeeded even though consumers have no message yet.
2. **Native path:** initially absent to the reader, then delivered from the quorum queue when due.
3. **TTL path:** starts in the wait queue; upon expiry, traverses DLX into the ready queue.
4. **TTL `x-death`:** marks a dead-letter transfer, unlike 4.4 native which skips the TTL-then-DLX hop.
5. **Only two logical messages:** each `eventId` is ACKed once by the reader in a clean lab.
6. **No ordering assertion between native and TTL:** their deadlines differ and broker/consumer scheduling is asynchronous.

### 11.6. Limitations and Interpreting Results

- `basicGet` is strictly for the lab; production uses push consumers and proper lifecycle handling.
- With significant clock skew between client and broker, absolute timing checks require clock synchronization or broker-side instrumentation; the lab does not certify hard real-time behavior.
- If broker overload causes `waitForConfirmsOrDie` to take longer than the 6s delay, the “not early” assertion can fail even when the native feature works. Run on a healthy lab broker or widen the delay.
- A single-node quorum queue does **not** prove replicated durability under node loss.
- This code skips business DB transactions; deliveries are ACKed after logging.
- Default TTL+DLX carries **at-most-once transfer risk** in failure modes; a passing lab run does not eliminate that risk.
- `mandatory=true` and `ReturnListener` cover only initial publish; they do **not** validate bindings/targets later when TTL dead-letters.
- Never adapt lab code to delete or sweep production queues.

## 12. Second Lab: Native Quorum Delayed Retry 4.3+

Section 11 compared **initial delays**. For consumer retries on RabbitMQ 4.3+:

### 12.1. Creating a New Quorum Queue with Retry Policy

```java
Map<String, Object> retryArgs = new HashMap<>();
retryArgs.put("x-queue-type", "quorum");
retryArgs.put("x-delayed-retry-type", "all");
retryArgs.put("x-delayed-retry-min", 1_000);
retryArgs.put("x-delayed-retry-max", 5_000);

channel.queueDeclare(
        "lab.qq.retry." + suffix,
        true, false, false, retryArgs);
```

This snippet assumes `channel`/`suffix` from the lab program and RabbitMQ 4.3+. Never redeclare an existing queue with different arguments.

### 12.2. Reading, Rejecting, and Measuring Redelivery Intervals

```java
// Consumer received event with manual ACK.
try {
    callTemporaryDependency(event);
    channel.basicAck(deliveryTag, false);
} catch (TemporaryDependencyException transientError) {
    // 4.3+ quorum: mark failed and return.
    // Native delayed-retry-type=all delays redelivery.
    channel.basicReject(deliveryTag, true);
}
```

No separate TTL retry queue is needed just to delay redelivery under queue policy. Keep in mind:

- `basicReject(requeue=true)` increments the failed-delivery count under 4.3+ semantics; exceeding `delivery-limit` can DLX or drop the message.
- `basicNack(...,requeue=true)` does not increment the count under the new semantics; with `all`, delay still applies, but **do not expect delay to keep growing** without count increments.
- Never return every exception type; malformed payloads must reject without requeue to parking.
- Measure redelivery intervals using a client monotonic timer rather than assuming the broker fires at exact 1000 ms marks.
- When all consumers fail continuously due to a DB outage, consider **pausing consumers** until health recovers.

### 12.3. Do Not Use `x-death` as a Retry Attempt Count

Quorum native returns keep the message inside the source queue; it is **not** dead-lettered to a DLX on each retry. `x-death` does not track those attempts. For accurate retry budgets across pod restarts, use a durable per-`eventId` counter or version-supported broker headers/mechanisms.

## 13. Spring AMQP: 4.4 Native Initial Delayed Messages and TTL+DLX

### 13.1. Quorum Queue and Native Header in Spring

For RabbitMQ 4.4 native delays to apply, the destination must be a quorum queue:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ReminderQueueConfiguration {

    @Bean
    public Queue orderReminderQueue() {
        return QueueBuilder.durable("orders.reminders.qq")
                .quorum()
                .build();
    }
}
```

If your Spring AMQP version lacks fluent `.quorum()`, use `.withArgument("x-queue-type", "quorum")`. Manage queue names/arguments consistently to avoid redeclaration conflicts against existing queues.

Publishing with `RabbitTemplate`:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.time.Instant;

@Service
public class NativeReminderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public NativeReminderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishReminder(
            String eventId, String json, Duration delay) {

        long dueAt = Instant.now()
                .plus(delay)
                .toEpochMilli();

        rabbitTemplate.convertAndSend(
                "", "orders.reminders.qq", json,
                message -> {
                    // 4.4 native quorum: Unix epoch millis, Long.
                    message.getMessageProperties().setHeader(
                            "x-opt-delivery-time", Long.valueOf(dueAt));
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setDeliveryMode(
                            org.springframework.amqp.core
                                    .MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }
}
```

**Important:** returning from `convertAndSend` does not prove a publisher confirm ACK. Production requires proper publisher confirm types, `CorrelationData`, waiting on futures/callbacks, and mandatory returns to verify routing. On UNKNOWN confirm outcomes, persist an outbox and retry with the **same `eventId`**; never resend a logical reminder with a newly generated random ID.

Spring's `MessageProperties.setDelay(n)` **differs** from `x-opt-delivery-time`:

- `setDelay(n)`: API for the **legacy Delayed Message Exchange plugin**, passing relative milliseconds; requires a delayed exchange.
- `setHeader("x-opt-delivery-time", epochMillisLong)`: **native RabbitMQ 4.4 quorum queues**, passing an absolute timestamp.
- Never mix them arbitrarily simply because both appear in the Spring AMQP reference.

### 13.2. Spring AMQP TTL Wait-Queue Topology

When supporting older brokers or classic queues:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LegacyRetryTopologyConfig {

    @Bean
    public Declarables retryWaitTopology() {
        DirectExchange back =
                new DirectExchange("orders.retry.back", true, false);

        Queue work = QueueBuilder
                .durable("orders.work")
                .build();

        Queue wait = QueueBuilder
                .durable("orders.retry.wait.5s")
                .ttl(5_000)
                .deadLetterExchange("orders.retry.back")
                .deadLetterRoutingKey("work")
                .build();

        Binding backBinding = BindingBuilder
                .bind(work).to(back).with("work");

        return new Declarables(
                back, work, wait, backBinding);
    }
}
```

Publish to the wait queue via the default exchange/routing key:

```java
rabbitTemplate.convertAndSend(
        "", "orders.retry.wait.5s", eventJson,
        msg -> {
            msg.getMessageProperties().setMessageId(eventId);
            return msg;
        });
```

**Do not attach a consumer to `orders.retry.wait.5s`.** Messages expire per queue-level TTL and dead-letter via `orders.retry.back` into `orders.work` (assuming valid topology). In production, prefer configuring TTL/DLX via **policies** where appropriate to avoid immutable queue arguments; new lab queues may use hardcoded x-args.

### 13.3. Spring `@Scheduled` Is Not Durable by Itself

```java
@Scheduled(fixedDelayString = "PT1S")
public void pollDueSchedules() {
    schedulerService.claimAndPublishDueJobs();
}
```

This is **only a polling trigger**. Durability comes from the `scheduled_messages` table, claim/lease logic, idempotency, and publisher confirms—not `@Scheduled`.

Multiple pods can run `@Scheduled` simultaneously. Ensure DB row locks/`SKIP LOCKED` or lease semantics prevent double-claiming at the exact same moment, and **still** design for duplicate publishes when lease/callback outcomes are ambiguous.

### 13.4. Scheduler Service Pseudocode

```java
public void claimAndPublishDueJobs() {
    // 1. Short DB tx: claim <=100 due jobs and commit;
    //    returns scheduleId, eventId, dueAt, payload,
    //    leaseOwner, claimGeneration.
    List<ScheduledJob> jobs = repository.claimDueJobs();

    for (ScheduledJob job : jobs) {
        if (job.businessDeadlineExpired()) {
            repository.markFailedIfCurrentLease(
                    job, "EXPIRED_BUSINESS_DEADLINE");
            continue;
        }

        if (repository.isCancelledOrSuperseded(job)) {
            // Handle strictly per atomic fencing protocol;
            // status can race with the publisher.
            repository.skipIfCurrentLease(job);
            continue;
        }

        try {
            // Publish and await correlated confirm + return.
            // Never settle for convertAndSend() returning alone.
            publisher.publishAndConfirm(
                    job.eventId(), job.payload());

            repository.markPublishedIfCurrentLease(job);

        } catch (PublishOutcomeUnknownException unknown) {
            // Reuse same eventId for retry; never set
            // status=PUBLISHED without confirmation evidence.
            repository.rescheduleWithBackoffIfCurrentLease(
                    job, unknown);
        }
    }
}
```

This is **architectural pseudocode**, not a compilable class: `ScheduledJob`, repository, publisher, and helper methods belong to the application implementation. If **publish ACKs yet marking `PUBLISHED` in DB fails**, retrying after lease expiry can produce duplicates; consumers must be idempotent.

### 13.5. Timezones and `java.time`

Store `dueAt` in the DB as `TIMESTAMPTZ` or a UTC instant. If a user picks “09:00 on Dec 1 Vietnam time,” convert using `ZoneId.of("Asia/Ho_Chi_Minh")` at the **business boundary** and persist UTC.

Never store a bare local string `"09:00"` and assume all servers and brokers share one timezone. In regions observing daylight saving time, define explicit policies for skipped or repeated hours. Scheduled delivery does not enforce local calendar rules for your domain.

## 14. Delayed Message Exchange Plugin: Understanding Legacy Systems Only

In older articles, you will frequently see:

```java
// LEGACY EXAMPLE; DO NOT pick for new 4.4 systems.
Map<String, Object> args = Map.of(
        "x-delayed-type", "direct");

channel.exchangeDeclare(
        "legacy.delayed.exchange",
        "x-delayed-message",
        true, false, args);

AMQP.BasicProperties props =
        new AMQP.BasicProperties.Builder()
                .headers(Map.of("x-delay", 15_000))
                .build();

channel.basicPublish(
        "legacy.delayed.exchange",
        "orders.work", props, body);
```

This works **only when a compatible plugin is installed and enabled**: an `x-delayed-message` exchange holds messages and routes them to queues after the milliseconds specified in `x-delay`.

### 14.1. Official Status as of Late 2026

The [rabbitmq-delayed-message-exchange](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange) repository was **archived on 2026-09-24**, and its README explicitly states **the RabbitMQ team no longer maintains the project**. Its older design depended on Mnesia, which was removed during RabbitMQ 4.3 development. Consequently:

- **Do not recommend installing this plugin as the default for RabbitMQ 4.4.**
- If operating a legacy RabbitMQ cluster with a compatible plugin build, treat it as **technical debt with a migration plan**, not a long-term strategic capability.
- Never assume a 3.x plugin artifact works on 4.4; verify per-version compatibility and test in staging.
- Evaluate migrating to **native quorum delayed messages**, TTL+DLX, or an application scheduler.

### 14.2. Limitations of the Legacy Plugin

The official README notes:

- Delayed messages reside in a single copy on one node, without distributed replication like quorum queues.
- Losing the node holding delayed messages can lose un-delivered delayed messages.
- **`mandatory` is not supported** in a way that emits `basic.return` when future routing runs.
- The plugin performs a single publish when due; topology may have changed by then.
- Unsuitable for massive volumes of hundreds of thousands or millions of scheduled messages.
- Not intended as a multi-month or multi-year scheduler.
- **Disabling the plugin can wipe all currently delayed messages.**

These limitations explain why, now that native 4.4 quorum features exist, new systems should not depend on the legacy plugin for modern durability goals.

### 14.3. Spring's Delayed Exchange Property Is Strictly for the Plugin

```java
DirectExchange legacy = new DirectExchange(
        "legacy.delayed.exchange", true, false);
legacy.setDelayed(true);
```

Spring declares an `x-delayed-message` exchange when `delayed=true`, and `MessageProperties.setDelay(15000)` writes the `x-delay` header. **Do not mistake this convenience API for RabbitMQ 4.4 native quorum scheduling.**

If the plugin is missing or incompatible, exchange declaration can fail. This lesson documents legacy syntax solely so you can recognize it and plan migrations—**never install this plugin on a modern lab setup**.

## 15. When Application Scheduling Beats Handing Everything to the Broker

### 15.1. Payment Reminder After 15 Minutes

**Suitable approach:** If using RabbitMQ 4.4+ quorum queues and you simply need one reminder without direct delete/cancel support, native `x-opt-delivery-time` is straightforward.

Even then, if the order is paid at minute 5, the reminder remains in the queue until minute 15. The consumer must verify **`ORDER_PAID` status in the DB** and ACK to skip it—never send a stale reminder email blindly upon arrival.

### 15.2. Retrying an Inventory API After 5 Seconds

When a consumer on a 4.3+ quorum queue hits a transient failure: **native delayed retry** is usually simplest, avoiding TTL-queue hops. Configure retry type, counts, deadlines, idempotency, and consumer pausing during widespread outages.

On classic queues or older brokers: **TTL+DLX retry wait queues** remain compatible, provided you validate dead-letter reliability/routing and bound attempt counts.

### 15.3. 30-Day Renewal Schedule

Requires cancelling when customers switch plans, modifying `dueAt`, auditing “who scheduled it,” querying thousands of due jobs, enforcing tenant quotas, and applying timezone rules. A **DB scheduler** fits best; workers publish when due, and consumers re-verify the contract.

### 15.4. Millions of Future Schedules

Partition DB tables by `dueAt`/tenant, claim in batches, rate-limit publishing, and never allocate one `ScheduledFuture` per job in one JVM. At high scale, benchmark a dedicated scheduler service and storage/indexing plan.

Quorum delayed messages still consume **queue length capacity** even before becoming available. Never push millions of messages 6 months early into a quorum queue without load testing and resource/retention planning.

### 15.5. Combining Mechanisms Is Normal

One architecture can combine them:

```text
Long-horizon business scheduling
  → DB schedules/outbox (up to months)
  → publish at dueAt to RabbitMQ 4.4 quorum queue
  → on transient failure, native quorum delayed retry
  → on terminal failure, DLX / parking DLQ
  → on UNKNOWN, reconciliation
```

Each tier owns a **clear responsibility**. Never unintentionally “stack” the same delay in both DB and `x-opt-delivery-time`, which schedules **twice** and makes jobs unexpectedly late.

## 16. Publisher Confirms, ACKs, Idempotency, and Durability Boundaries

### 16.1. Producer → RabbitMQ

For 4.4 native quorum delayed messages:

- Routing to the target queue must succeed at publish time.
- Use persistent delivery mode / proper durability and correlated publisher confirms.
- Handle `mandatory`/`basic.return` whenever unroutable publishes are possible.
- Confirm ACK verifies broker acceptance of the publish, **not consumer execution**.
- Confirm timeout/connection loss ⇒ **UNKNOWN**; retain outbox/schedule row and retry with the same `eventId`.

### 16.2. Application Scheduler → Broker

No default distributed transaction binds both steps:

```text
DB claim → RabbitMQ publish → publisher confirm → DB mark PUBLISHED
```

Failure windows:

| Crash Point | Possible State | Recovery |
|---|---|---|
| Before claim COMMIT | Job stays `PENDING` | Another worker claims later |
| After claim, before publish | Job `CLAIMED` | Lease expires, reclaimed |
| Broker accepted publish, confirm lost | Outcome `UNKNOWN` | Retry with same `eventId`, idempotent consumer |
| Confirm ACK before DB mark `PUBLISHED` | Job may retry after crash | Duplicate delivery possible |
| DB marked `PUBLISHED` after confirm | Schedule finished on publisher side | Consumer still must process and ACK |
| Consumer committed then ACK lost | Redelivery | Dedupe inside DB transaction |
| Consumer ACKed early before business commit | Work may lose effect | **Bug**; fix ACK boundary |

### 16.3. Consumer Message Retries

When **republishing** to a retry queue (TTL pattern):

1. Consume source with manual ACK.
2. Classify error and check attempt count / deadline.
3. Publish to retry queue with **confirms and returns**.
4. ACK source **only after** verifying the retry copy landed safely.
5. On UNKNOWN confirm, leave source Unacked or let broker redeliver; duplicates remain possible.

Use separate publishing and consuming channels in Java Client (or Spring template with correlation) for clean tracking. **There is no atomicity** between source ACK and publisher confirm across two channels.

### 16.4. Delay Features Never Provide Exactly-Once Effects

A reminder event can be published or redelivered multiple times across timeouts. Maintain:

```sql
CREATE TABLE processed_reminders (
    subscription VARCHAR(100) NOT NULL,
    event_id VARCHAR(150) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (subscription, event_id)
);
```

Write the processed marker and business update **in the same DB transaction** when targeting the same database. For sending emails or calling payment APIs, rely on provider idempotency keys or outbox/reconciliation; a DB marker cannot roll back an already-executed external call.

### 16.5. Never Treat `x-death.count` as Scheduled Trigger Count

`x-death` tracks dead-letter transitions—never:

- Business attempts inside Spring Retry.
- Native quorum delayed-retry loops not passing through a DLX.
- Application scheduler republishes after UNKNOWN confirms.
- Schedule creations or cancellations.

Track `scheduleId`/`eventId`/`attemptCount` in durable storage when accurate auditing is required.

## 17. Scalability, Timing Precision, and Operations

### 17.1. SLOs Must Measure Both Lateness and Earliness

Sample contract:

```text
Business notBefore:  2026-12-01T09:00:00Z
Max acceptable late: 30 seconds
No early side effects
```

Definitions:

```text
early_violation = committedAt < businessNotBefore
lateness        = max(0, committedAt - businessNotBefore)
late_violation  = lateness > 30s
```

Early broker delivery caused by clock skew or misconfiguration never authorizes early business execution. Consumers verify `notBefore` and latest state.

### 17.2. No Hard Real-Time Guarantees

Even in 4.4 native mode, messages become **available** when due—meaning handlers may not run instantaneously if consumers are offline, prefetch is saturated, CPU/DB is backed up, or topologies are rebalancing. In app schedulers, poll intervals, DB contention, and publisher confirms also add latency.

Tight deadlines require end-to-end measurement, headroom provisioning, and latency alerts.

### 17.3. Queue Length and “Delayed” Are Not Ready

In 4.4 quorum queues, delayed messages count toward queue length limits even though they are **not yet available to consumers**. Management UI exposes a delayed count; looking solely at `Ready=0` can mislead you into thinking a queue is empty when thousands of reminders are waiting.

In a DB scheduler, broker `Ready=0` is completely normal even with millions of `PENDING` jobs in Postgres. Dashboards must aggregate across every schedule store.

### 17.4. Quotas and Admission Control

Enforce bounds on:

- Scheduled jobs per tenant.
- Maximum lead time (e.g., max 90 days) per business contract.
- Total payload bytes / queue length on quorum queues.
- Jobs claimed/published per scheduler tick.
- Waiting retries and TTL wait-queue depth.
- Max time-in-flight / lease duration.
- Pending age limits and dead-letter retry budgets.

A schedule can be syntactically valid yet rejected for violating horizon or resource limits. Never turn the broker into an unmanaged unbounded store.

### 17.5. Ordering and Starvation

Delayed messages naturally **arrive after** messages published later. If `aggregateId` schedules v1 yet publishes v2 immediately, consumers can observe v2 before v1.

Use `aggregateVersion`, ordered relays/sharding, and version gates where ordering matters; never rely on delayed delivery to preserve business order.

Mixing varying per-message TTLs in one queue risks head-of-line blocking when a long-delay item sits ahead of a short-delay one; queue-level TTL buckets or native quorum delayed messages eliminate maintaining one queue with dozens of distinct expirations.

## 18. Version-Appropriate Testing and Fault-Injection Matrix

| ID | Scenario | Version / Queue | Expectation |
|---|---|---|---|
| **S-01** | Publish future `x-opt-delivery-time` | 4.4+ quorum | Confirms early; unavailable before due time; eventually delivers |
| **S-02** | Same header targeting classic queue | 4.4 classic | Do not assume native delay works; detect mismatch |
| **S-03** | Same header on older quorum queue | 4.3 quorum | Never rely on 4.4 feature |
| **S-04** | Header typed as `String` instead of `Long` | 4.4 quorum | Validation/type test fails; never accept silent config mistakes |
| **S-05** | Publisher confirm lost after broker acceptance | 4.4 quorum | Outbox retries same `eventId`; consumer dedupes |
| **S-06** | Broker restarts with pending delayed messages | Multi-node quorum lab | Messages replicated and available after recovery |
| **S-07** | Quorum loses majority | Cluster | Delayed availability/confirms degrade; alert fires |
| **S-08** | Quorum `delayed-retry-type=all`, reject requeue | 4.3+ quorum | Redelivery delayed per linear backoff |
| **S-09** | `delayed-retry-type=returned`, NACK requeue | 4.3+ quorum | Waits minimum delay; count does not necessarily increment |
| **S-10** | Invalid-schema payload retried | Any | **FAIL design**; must quarantine immediately |
| **S-11** | Widespread DB outage | Any | Circuit breaker/pause/backpressure; zero retry storm |
| **S-12** | TTL wait message expires while DLX target down | Classic retry topology | Verify loss exposure under default at-most-once |
| **S-13** | 20s TTL ahead of 2s TTL in same queue | Per-message TTL | Head-of-line can stall the 2s message |
| **S-14** | Consumer attached to wait queue | TTL topology | Bug: messages consumed prematurely without delay |
| **S-15** | Using `x-expires` instead of `x-message-ttl` | Retry wait | Bug: queue expiry does not dead-letter contents |
| **S-16** | Legacy plugin disabled with waiting items | Legacy plugin | Pending delayed messages risk loss |
| **S-17** | DB scheduler crashes after claim | Application | Lease expires, reclaimed cleanly |
| **S-18** | DB scheduler crashes after publish confirm before marking `PUBLISHED` | Application | Possible duplicate, handled by idempotent consumer |
| **S-19** | Two workers claim same schedule | Multi-instance app | DB lock/lease/fencing prevents duplicate side effects |
| **S-20** | Customer cancels after job published | Application + broker | Consumer checks latest business state before acting |
| **S-21** | User edits `dueAt` while job is `CLAIMED` | Application | Generation check / cancellation race policy |
| **S-22** | DST / timezone conversion bug | Application | UTC instants and explicit timezone boundary policy |
| **S-23** | Publisher vs. broker clock skew | Native delay | Zero side effects executed prior to business `notBefore` |
| **S-24** | Retries past business deadline | All | Terminal outcome/alert; never run expired commands |
| **S-25** | Consumer ACK lost after DB COMMIT | All | Redelivery suppressed by idempotency marker |
| **S-26** | Queue `max-length` hit by delayed backlog | Native quorum | Reject/drop per overflow policy; backpressure engages |
| **S-27** | Missing binding on initial publish | All | Mandatory return/confirm handling; source job stays durable |
| **S-28** | Delayed message due in quorum while consumers offline | Native quorum | Waits as available; processed when consumers return |

### 18.1. Testing “Not Early” vs. “Exact On-Time”

For native 4.4:

1. Publish with `dueAt = now + 6s` and await confirm.
2. Poll/consume during the first 1–2s and assert unavailable.
3. Wait past due time and assert eventual delivery within a reasonable timeout.
4. Record observed lag and clock offset.
5. Never assert “arrived at exact 6000.000 ms”—that is never promised.

For app schedulers:

1. Insert a future-`dueAt` row and commit.
2. Verify workers do not claim it before `dueAt`.
3. Once due, run claim and assert publish confirm.
4. Crash **after broker confirm yet before DB update**, verifying eventual publish and duplicate suppression.
5. Exercise cancel/reschedule races right at the boundary.

### 18.2. Never Equate Single-Node Tests with Cluster Durability

A single-node local broker verifies API syntax and routing. Testing node loss or quorum majority requires an isolated cluster and planned fault injection—never on production brokers. If those tests were not run, explicitly document **multi-node failure behavior unverified**.

## 19. Observability and Runbook for Delayed or Missing Schedules

### 19.1. Separate Metrics by Where Schedules Reside

| Suggested Metric | Meaning |
|---|---|
| `scheduler_jobs_pending` | DB schedules waiting for due time |
| `scheduler_jobs_due` | Due jobs awaiting publish |
| `scheduler_jobs_claimed` | Jobs currently leased by workers |
| `scheduler_oldest_due_lag_seconds` | Age of most overdue schedule |
| `scheduler_claim_lease_expired_total` | Expired claim leases |
| `scheduler_publish_confirm_unknown_total` | Publishes with unknown outcome |
| `scheduler_publish_return_total` | Unroutable messages |
| `scheduler_cancel_race_total` | Cancel/edit collisions during claim |
| `quorum_messages_delayed` | Native delayed messages held (exporter/version-dependent) |
| `quorum_delayed_retry_count` | Messages awaiting redelivery (per actual metric) |
| `ttl_wait_queue_ready` | Backlog in wait queues |
| `ttl_expired_dead_letter_total` | Messages expired and routed via DLX |
| `retry_exhausted_total` | Retry budget exhaustions |
| `consumer_duplicate_suppressed_total` | Duplicate side effects prevented |
| `message_business_early_violation_total` | Business side effects executed before `notBefore` |
| `message_business_lateness_seconds` | End-to-end lateness |
| `queue_overflow_reject_total` | Publishes rejected due to queue limits |

These are **suggested metric names**; RabbitMQ Prometheus exporters do not necessarily expose identical series names. Never put `eventId`/`scheduleId` in high-cardinality metric labels; keep IDs in correlated, redacted logs/traces.

### 19.2. Dashboards Must Answer Four Distinct Questions

1. **Was the schedule durably persisted?** DB schedule row or quorum publisher confirm.
2. **Where does it currently sit?** DB `PENDING`, native delayed, retry delayed, TTL wait, work Ready/Unacked, or DLQ.
3. **Why hasn't a due job executed yet?** Consumer offline, queue backlog, DB locks, broker alarms, missing routing, or stale claim lease.
4. **Did the business side effect finish?** Business transaction/outbox state—not publisher confirm alone.

### 19.3. Sample Audit Record

```json
{
  "scheduleId": "sched-101",
  "eventId": "reminder-O-1001-v1",
  "aggregateId": "O-1001",
  "requestedAt": "2026-11-28T08:00:00Z",
  "dueAt": "2026-11-28T08:15:00Z",
  "businessDeadline": "2026-11-28T08:30:00Z",
  "strategy": "APP_DB_SCHEDULER",
  "status": "CLAIMED",
  "claimGeneration": 3,
  "publishAttempt": 2,
  "lastPublishOutcome": "UNKNOWN",
  "sourceRef": "order-created-transaction-22"
}
```

Never place sensitive payloads, auth tokens, or customer PII in unrestricted metrics or logs.

### 19.4. Runbook When Jobs Are Delayed

1. **Scope it:** queue, `eventId`, `scheduleId`, `dueAt`, strategy, broker version, queue type.
2. **Check business preconditions:** is the job still valid, or already cancelled/paid?
3. **Check durable source:** DB `PENDING`/`CLAIMED`, native delayed UI count, or TTL wait Ready.
4. **Check publishing:** confirm ACK/NACK/UNKNOWN, mandatory returns, and source routing.
5. **Check target:** queue leader/quorum health, Ready/Unacked, consumer count, prefetch, resource alarms.
6. **Check claim leases:** are scheduler workers alive, are leases expiring, are generations mismatching?
7. **Check retry/DLX:** max attempts, `x-death`, target bindings, DLQ, or legacy plugin state if present.
8. **Controlled recovery:** retry with the same `eventId` without bypassing idempotency.
9. **Verify business outcome:** side effect committed, deadlines and ordering intact.
10. **Convert the incident into a regression test** targeting the exact failure boundary.

Never purge queues or delete schedule rows merely to bring dashboard pending counts down.

## 20. Hands-On Exercises with Suggested Answers

### Exercise A — Picking Strategy by Version

Given four cases:

1. RabbitMQ 4.4 quorum, send reminder in 10 minutes, no direct cancel needed.
2. RabbitMQ 4.3 quorum, consumer hits 503 error, retry after ~2s.
3. RabbitMQ 4.2 classic, wait 30s between retries.
4. RabbitMQ 4.4, renewal reminder in 60 days, user can reschedule.

**Answers:** (1) native `x-opt-delivery-time`; (2) native quorum delayed retry; (3) TTL+DLX or DB scheduler; (4) DB scheduler (generally better for query/cancel/reschedule).

### Exercise B — Distinguishing Headers

Explain:

```text
x-delay = 15000
x-opt-delivery-time = 1790000000000L
expiration = "15000"
```

- Which belongs to the legacy plugin?
- Which belongs to 4.4 native quorum?
- Which property sets TTL and removes the message from the queue on expiry?
- Why can't all three be tossed into any random queue expecting identical behavior?

### Exercise C — Quorum Retry Count

On 4.3+ quorum, `delayed-retry-type=all`, min=1s, max=5s:

1. With repeated `basicReject(requeue=true)`, what delays are expected as failed count rises 1 → 6?
2. With repeated `basicNack(requeue=true)`, why doesn't the delay necessarily grow as returns repeat?
3. Why must the app enforce `maxAttempts`/deadlines instead of blindly relying on `delivery-limit`?

**Hint:** linear 1, 2, 3, 4, 5, 5 seconds by count; `nack` does not increment failed-delivery count in 4.3+.

### Exercise D — TTL Head-of-Line Blocking

A shared retry queue holds:

```text
M1 expiration=20_000ms
M2 expiration=2_000ms
```

What can delay M2 while sitting behind M1? Design three wait queues with queue-level TTLs of 2s, 5s, and 20s. Why is even that not an exact-time scheduler?

### Exercise E — Application Lease Failure

Worker A claims job `S1` with a 30s lease but hits a 50s GC pause; Worker B takes a new lease. Both A and B publish to RabbitMQ.

1. Which DB operation does a fencing token guard?
2. Why can't it guarantee blocking both `basicPublish` calls?
3. How do stable `eventId` and consumer idempotency prevent double side effects?
4. Should you generate a random new `eventId` when retrying after a confirm timeout?

### Exercise F — Cancelling a Reminder

A customer pays at minute 5; a reminder was scheduled for minute 15. The 4.4 native message is still sitting in quorum delayed storage.

1. What must the consumer read at minute 15?
2. Should it send the email merely because the message arrived?
3. If using a DB scheduler, in which status can the row still be cancelled cleanly?
4. If already published, what version check/consumer guard is required?

### Exercise G — Timezone Handling

A user requests a notification at 09:00 on 2026-12-01 in `Asia/Ho_Chi_Minh`. Compute the UTC instant for `dueAt`, and explain why native headers take `Long` epoch milliseconds rather than `"09:00"`.

**Hint:** 09:00 ICT (UTC+7) equals **02:00 UTC** the same day. Validate with `ZonedDateTime`/`Instant` at the business boundary.

### Exercise H — Legacy Plugin Offboarding

A team wants to upgrade RabbitMQ from 4.2 to 4.4 while currently using the Delayed Message Exchange plugin:

1. What is the maintenance status as of late 2026?
2. What happens to delayed messages still waiting if the plugin is disabled?
3. Where should initial delays move on 4.4 quorum targets to avoid the plugin?
4. Should 90-day business schedules all be moved into quorum storage?
5. How must pending scheduled items be migrated without loss or duplicate delivery?

### Exercise I — Build a Fault Matrix

Create a matrix with columns:

```text
Case | Strategy | Failure boundary | Durable owner
Publish outcome | Possible duplicate | Possible loss
Recovery | Observable evidence | Business invariant
```

Must include crash after DB claim, confirm UNKNOWN, TTL DLX target down, consumer ACK loss, and reschedule racing with a claimed worker.

### Exercise J — Writing an Acceptance Test for Native 4.4

1. Declare a fresh quorum queue.
2. Publish a message with `x-opt-delivery-time = now+8s` and `messageId`.
3. Await publisher confirm and verify no early delivery.
4. Once due, confirm the consumer receives the right `eventId`.
5. ACK after simulated commit.
6. Repeat with consumers offline past `dueAt`.
7. Log lateness without asserting exact 8,000 ms equality.

### Exercise K — Handling Overload

3 million reminders are scheduled within 5 minutes, while consumers handle only 2,000 messages/s. Propose admission control, batching, queue capacity, worker concurrency, retry budgets, backpressure, and SLO alerts. Why does raising prefetch from 20 to 2,000 **fail to increase downstream capacity**?

### Exercise L — Changing Policy Limits

A service once allowed scheduling 90 days out and later tightens to 30 days. Are previously created schedules still valid? Design versioned policies, audits, and a migration plan. Never bulk-delete existing schedules just because a new limit took effect.

## 21. Safe Implementation Checklist

- [ ] Identified whether the need is **initial delay**, **delayed retry**, **deferred message**, or **business schedule**.
- [ ] Verified RabbitMQ server version across all nodes, queue types, and protocol/client versions.
- [ ] For native initial delay: **RabbitMQ 4.4+ quorum queue** and `x-opt-delivery-time` typed as **`Long` epoch millis**.
- [ ] Never confused legacy plugin `x-delay` with native `x-opt-delivery-time`.
- [ ] Never assumed native 4.4 features work on classic queues or 4.3 brokers.
- [ ] For native retry: RabbitMQ 4.3+ quorum queue with matching `delayed-retry-type/min/max`.
- [ ] Understood linear backoff/delivery count and `reject` vs. `nack` differences in 4.3+.
- [ ] Permanent data/business errors are never retried endlessly under retry policies.
- [ ] For TTL+DLX: wait queue defines message TTL with zero consumers; DLX → target bindings are valid.
- [ ] Never used `x-expires` as a substitute for message TTL.
- [ ] Never mixed varying per-message TTLs in one FIFO wait queue without accounting for head-of-line blocking.
- [ ] Evaluated default DLX at-most-once transfer risk and quorum at-least-once prerequisites where needed.
- [ ] Avoided adopting the unmaintained Delayed Message Exchange plugin for new deployments.
- [ ] Maintained a migration/offboarding plan before disabling/upgrading any legacy plugin deployment.
- [ ] For cancellable/mutable long-horizon schedules: DB schedule rows + state machine + audit.
- [ ] Schedule rows commit atomically with business commands when required by contract.
- [ ] Multi-instance schedulers use `FOR UPDATE SKIP LOCKED` or proper lease/fencing.
- [ ] Lease-expired jobs are reclaimed safely, with consumer idempotency guarding duplicate publishes.
- [ ] Publishers use confirms/mandatory returns and retain outbox state on UNKNOWN outcomes.
- [ ] Never mark `PUBLISHED` prior to confirm ACK and routing validation.
- [ ] Never ACK source deliveries before durable retry handoff.
- [ ] Keep `eventId` stable across retries and scheduled republishes.
- [ ] Consumers check `dueAt`/`notBefore` and current business state before side effects.
- [ ] Validated timezones, UTC handling, clock skew, and business deadlines.
- [ ] Never promised hard real-time; defined SLOs for lateness and early violations.
- [ ] Enforced quotas, max lead time, and resource budgets on delayed backlogs and pending DB rows.
- [ ] Instrumented delayed counts, due lag, retries, publisher UNKNOWNs, DLQs, and consumer idempotency.
- [ ] Tested broker restarts, worker crashes, routing loss, duplicates, cancellation races, and queue overflow.
- [ ] Never purge/delete production queues or schedule rows to clean up status.
- [ ] Restricted sample credentials to local labs; production uses TLS, least privilege, and secret rotation.
- [ ] Excluded sensitive payloads and high-cardinality `eventId` from metric labels.

## 22. Summary and References

**Seven key points to remember:**

1. **Pick the right delay category before picking an API.** Initial delayed delivery differs from delayed retry and from cancellable/mutable business schedules.
2. **RabbitMQ 4.4 quorum queues support native initial delay** via `x-opt-delivery-time` (`Long` epoch millis in AMQP 0.9.1 or annotation in AMQP 1.0). Routing, replication, and publisher confirms happen **before** the deadline; delivery waits until due.
3. **RabbitMQ 4.3+ quorum queues support native delayed retry** after consumer returns, with linear backoff and `delayed-retry-type`. `basic.reject` differs from `basic.nack` on failed-delivery counts since 4.3.
4. **TTL+DLX is a traditional pattern**, not a precision clock. Account for head-of-line blocking, DLX routing, and default at-most-once transfers.
5. **The Delayed Message Exchange plugin is no longer maintained by RabbitMQ.** `x-delay` is not native 4.4; legacy deployments need a migration plan and must not disable the plugin while pending items remain.
6. **Durable DB-backed application schedulers** fit long-horizon, cancellable/editable, multi-tenant, audited workflows—yet claim/lease/confirm windows can still emit duplicates.
7. **No scheduler delivers exactly-once business effects by itself.** Stable `eventId`, outbox/idempotency, ACK-after-commit, and consumer checks of `dueAt`/business preconditions remain essential throughout.

Official documentation and related guides:

1. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): native delayed messages since 4.4, 4.3+ delayed retry, AMQP 1.0 deferred messages, backoff, and queue limits.
2. [RabbitMQ 4.4 Release Highlights — 2026-10-20](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release): distinguishing delayed messages, delayed retry, and deferred messages; future delivery times and replication.
3. [RabbitMQ 4.3 Release Highlights — 2026-04-23](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release): delayed retry, return semantics, and delivery count.
4. [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): per-queue/per-message TTL, expiry, and head-of-line behavior.
5. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): TTL expiry → DLX, routing, `x-death`, at-most-once transfers, and reliability.
6. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK/returns, confirms, and unknown outcomes.
7. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Java publisher properties, channels, confirms/returns, and consumer ACKs.
8. [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): queue capacity, overflow, `reject-publish`, and backpressure.
9. [RabbitMQ Delayed Message Exchange plugin — archived 2026-09-24](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange): unmaintained project status, limitations, and migration guidance.
10. [Spring AMQP — Delayed Message Exchange](https://docs.spring.io/spring-amqp/reference/amqp/delayed-message-exchange.html): Spring `setDelayed`/`setDelay` intended for the **legacy plugin**, not native 4.4.
11. [Spring AMQP — Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `QueueBuilder`, exchanges/queues/bindings, and `RabbitAdmin`.
12. [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publishing, message post-processors, confirms/returns, correlation data.
13. [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): ACK, requeue, concurrency/prefetch.
14. [PostgreSQL — SELECT / Locking Clauses](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED` for batch job claiming.
15. [PostgreSQL — Date/Time Types](https://www.postgresql.org/docs/current/datatype-datetime.html): `TIMESTAMPTZ` and timestamp handling.

When choosing between **application-managed scheduling** and **version-specific RabbitMQ delay features**, identify clearly who owns durable job state, when routing and confirms happen, when delivery becomes available, and how failures recover. Native 4.4 quorum delays simplify initial delays more safely than the legacy plugin; native 4.3 quorum retries cut down TTL retry loops; and database schedulers anchor long-lived stateful schedules. All three are truly reliable only alongside publisher confirms, idempotency, business deadlines, and failure-window testing.
