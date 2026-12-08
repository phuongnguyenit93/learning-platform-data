# Delayed Messages and Time-Triggered Tasks on Alibaba Cloud

A customer places an order at **10:00** without completing payment. Business policy requires that after **30 minutes**, if the order remains `PENDING_PAYMENT`, the system automatically closes it and releases reserved inventory. In another scenario, an appointment reminder email goes out at **09:00 Vietnam time**; a third job runs **nightly** to aggregate revenue. All three involve time, yet their designs **differ fundamentally**: per-entity delayed messages, one-off tasks at an absolute timestamp, and recurring schedules (cron).

In distributed applications on Alibaba Cloud, a **delayed message** is held by a broker **until a target timestamp** or delay interval elapses before becoming eligible for consumer delivery. It **does not guarantee that the business operation finishes at that exact instant**: queuing delays, consumer speed, failovers, retries, quotas, and current business state all apply. A **scheduled/cron task** typically fires periodically; the trigger itself may not store individual records per `order_id`. For long-horizon schedules, frequent reschedules, or strict business guarantees, keep a **database storing deadlines + job state while using messages/triggers as wake-up signals**, rather than trusting an uncancelable timer alone.

This lesson belongs to the **Messaging and Event Processing** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, covering how to build and operate secure, scalable, observable, and cost-controlled cloud workloads across RAM, VPC, ECS, OSS, RDS, containers, serverless, messaging, and event integration. Examples cover **ApsaraMQ for RocketMQ 5.x**, **Simple Message Queue (SMQ, formerly MNS)**, **ApsaraMQ for RabbitMQ**, **EventBridge**, **Function Compute (FC)**, **CloudFlow**, and **RDS MySQL**.

> **Documentation baseline: 2026-11-29.** Limits and APIs below reflect 2026 Alibaba Cloud documentation, though **edition, SDK, region, product release, and instance quotas** govern actual capabilities. This content is instructional and does not authorize creating topics, sending messages, activating cron jobs, or modifying production data. Code and configs marked "LAB/illustrative" must be adapted to real accounts, endpoints, and credentials if executed in an isolated sandbox.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish delayed delivery, scheduled delivery, recurring cron, retry backoff, and visibility timeouts.
2. Explain why **due time does not equal start or completion time** and define deadline jitter.
3. Accurately compare **RocketMQ 5.x Delay topics**, **SMQ `DelaySeconds`**, **RabbitMQ native delay / TTL / DLX**, **EventBridge time triggers**, **FC timers / async delayed invocations**, and **CloudFlow Wait**.
4. Select the right mechanism for order timeouts, one-off reminders, recurring reports, retries, multi-step orchestrations, and long-horizon schedules.
5. Apply **outboxes, idempotency keys, optimistic locking/CAS, and version/generation tokens** to prevent lost timers and stale or duplicate execution.
6. Design **logical cancellation and rescheduling** even when a broker cannot revoke sent messages.
7. Architect retry policies, dead-letter handling, compensation, rate limiting, and backpressure.
8. Monitor message lifecycles, queue lag, trigger lag, scheduled backlogs, duplicate rates, and business deadline SLOs.
9. Forecast message volume, burst throughput, instance quotas, retention, and end-to-end cost.
10. Complete deadline calculation labs, workflow designs, race-condition testing, and Go/No-Go checklists without touching production.

## 2. Four Time Concepts Never to Conflate

| Concept | Meaning | Example |
|---|---|---|
| **Delay duration** | Wait a relative interval from send time | "Remind after 30 minutes" |
| **Delivery timestamp** | Absolute timestamp when the broker exposes the message | `"2026-11-29T03:30:00Z"` |
| **Recurring schedule** | Emits runs on a repeating calendar/interval pattern | "Daily at 09:00 Asia/Ho_Chi_Minh" |
| **Retry delay/backoff** | Wait after a processing failure before retrying | "1s, 2s, 4s, 8s" |

**Never conflate a delayed message with a cron job.** Across 100,000 orders created at different minutes, each order has its own deadline; a 1-minute cron sweeping RDS works only with proper indexing and contention controls. Conversely, a daily 09:00 revenue report needs **one recurring trigger**, not millions of pre-sent delayed messages.

### 2.1. A Single Task Involves At Least Four Timestamps

~~~mermaid
sequenceDiagram
  participant P as Producer
  participant B as Broker / Scheduler
  participant C as Consumer
  participant DB as Database
  P->>DB: Commit order + deadline
  P->>B: Publish delayed message
  Note over B: Scheduled, invisible
  Note over B: Time = dueAt, becomes Ready
  B->>C: Deliver when consumer capacity permits
  C->>DB: Check state/version, apply if still due
  DB-->>C: Commit or no-op
  C-->>B: ACK success
~~~

| Timestamp | Symbol | Role |
|---|---|---|
| Order created/committed | `t_created` | Starts the business timer |
| Message ACKed by broker | `t_published` | Starts delay countdown/storage depending on service |
| Due timestamp | `t_due` | Earliest time action is **permitted** |
| Consumer starts handling | `t_started` | Delayed in practice by broker, queue, and consumers |
| Transaction finishes | `t_completed` | True target of business SLOs |

**Activation latency:**

\[
L_{\mathrm{activation}}=t_{\mathrm{started}}-t_{\mathrm{due}}
\]

**Completion lateness relative to deadline:**

\[
L_{\mathrm{completion}}=t_{\mathrm{completed}}-t_{\mathrm{due}}
\]

Broker millisecond timestamp precision **never guarantees** consumer execution within 1 ms. If a queue backs up with 20,000 messages, delivery slips even though the broker unlocked the message on time.

### 2.2. UTC, Timezones, and Daylight Saving Time

- Persist deadlines as **UTC instants** (Unix epoch milliseconds or normalized `TIMESTAMP`).
- Store business IANA timezone identifiers like `Asia/Ho_Chi_Minh` for wall-clock schedules.
- Convert UTC to local time only at display or wall-clock boundary calculations.
- In DST-observing regions, explicitly specify rules for **skipped or repeated local hours**.
- Never rely on client device clocks for business deadlines; validate server-side and maintain NTP sync against clock skew.
- Keep order creation time, broker send time, and DB commit time distinct, as retries shift send times.

**Example:** 09:00 on 2026-11-29 in Vietnam (`UTC+07:00`) equals **02:00 UTC**. If a cron runner defaults to UTC, configure `02:00 UTC` or specify the timezone explicitly. Never hard-code `+07` offsets in regions observing DST.

## 3. Generic States of a Delayed Message

~~~mermaid
stateDiagram-v2
  [*] --> Created: Business transaction commits
  Created --> Scheduled: Broker ACK
  Scheduled --> Ready: dueAt elapsed
  Ready --> Inflight: Consumer receives
  Inflight --> Completed: Business commit + ACK
  Inflight --> RetryWait: Fail / timeout
  RetryWait --> Ready: Retry timer
  RetryWait --> DeadLetter: Retry exhausted
  DeadLetter --> Reconcile: Operator decision
  Completed --> [*]
~~~

This is a **conceptual model**, not an identical internal state machine for every product. Some brokers label `Scheduled` before `Ready`; SMQ exposes `Delayed / Visible / Invisible / Deleted`; RocketMQ tracks `Scheduled / Ready / Inflight / WaitingRetry / Commit`. Key invariants: **`Ready` ≠ Executed**, **premature ACK ≠ accurate business state**, and **timeout ≠ uncommitted**.

### 3.1. Two Completely Different Types of "Delay"

- **Initial delivery delay:** producer schedules ahead; consumers **cannot see the message** until `dueAt`.
- **Consumption retry delay:** consumer received and failed; broker **defers redelivery** per retry policy.

Never implement a 30-minute "unpaid check" by intentionally returning `FAILURE` in consumers to abuse retry backoff. Retries handle unexpected faults; business timeouts belong to intentional scheduling.

### 3.2. At-Least-Once, Duplicates, and Out-of-Order Execution

With producer retries, failovers, and lost ACKs, **a single business event can arrive multiple times**. Parallel consumers also mean earlier deadlines are not guaranteed to commit first. Enforce **database/business idempotency** rather than assuming unique broker message IDs or arrival ordering.

## 4. Comparing Alibaba Cloud Solutions

| Service | Timing model | Key units / limits (2026) | Best fit |
|---|---|---|---|
| **ApsaraMQ RocketMQ 5.x** | Absolute delivery timestamp on `Delay` topic | **7 days** Standard/Serverless Pro; **40 days** non-serverless Pro/Enterprise Platinum | High-volume one-off business deadlines with consumer groups |
| **Simple Message Queue (SMQ/MNS)** | Queue- or message-level `DelaySeconds` | **0–604,800 seconds (7 days)**; max 7-day queue retention | Simple queues, short workflow timeouts, lightweight workers |
| **ApsaraMQ RabbitMQ** | Native `delay` header, plugin-style `x-delay`, or TTL+DLX | Delay in milliseconds; **max depends on instance type** | AMQP apps and queue-based routing |
| **EventBridge** | Time-triggered custom event source (`Fixed Period` / 6-field cron) | Timezone-aware schedules routed to targets | Event routing and recurring schedules |
| **Function Compute time trigger** | Interval, custom time, cron expression | Defaults to UTC; timezone configurable | Periodic jobs executing directly in functions |
| **Function Compute async delayed invocation** | Header `x-fc-async-delay` | **(0, 3600) seconds** for async invocations | Short one-off function delays without a separate queue |
| **CloudFlow time schedule** | Cron / fixed recurring trigger | Workflows triggered via EventBridge | Multi-step periodic business workflows |
| **CloudFlow Wait** | Pause between two workflow states | Standard **1–300 s**, Express **1–20 s** | Short waits inside state-machine orchestrations |
| **RDS deadline table + dispatcher** | Any arbitrary future timestamp | Bounded by DB retention and dispatcher health | Long-horizon schedules, cancel/reschedule, audit/recovery |

**Note:** limits reflect 2026 documentation and may change; verify **instance edition, region, and account quotas** prior to deployment rather than treating tables as auto-config. Beyond 40 days—or when users frequently reschedule—keep a **durable external schedule store** and dispatch closer to `dueAt`.

### 4.1. Choose by Workload Problem, Not Product Name

~~~mermaid
flowchart TD
  S{"Timing pattern?"}
  S -->|"Per-order/user dueAt"| ONE["One-off delayed message"]
  S -->|"Periodic cron"| REC["EventBridge / FC timer / CloudFlow schedule"]
  S -->|"Wait step inside workflow"| WAIT["CloudFlow Wait if short enough"]
  ONE --> H{"dueAt inside broker window?"}
  H -->|"Yes"| BROKER["RocketMQ / SMQ / RabbitMQ"]
  H -->|"No"| DB["DB schedule + periodic dispatcher"]
  BROKER --> CAN{"Cancel/reschedule needed?"}
  CAN -->|"Yes"| CHECK["Versioned job state; consumer checks current version"]
  CAN -->|"No"| SIMPLE["Idempotent consumer + current-state validation"]
  DB --> CHECK
  REC --> SAFE["Timezone + no-overlap + idempotent run IDs"]
  WAIT --> SAFE
~~~

Never spawn millions of **per-order FC timer triggers** when product quotas and TTLs disallow it, nor send 1 million delayed messages in advance for a single daily report.

## 5. RocketMQ 5.x: Scheduled and Delayed Messages Share One Mechanism

According to **ApsaraMQ for RocketMQ 5.x — Scheduled and delayed messages** updated **2026-10-10**:

- Create a **topic** with **`MessageType=Delay`**; scheduled messages are only accepted on Delay topics.
- Pass **Unix timestamp milliseconds** in Java SDK via `setDeliveryTimestamp(...)`.
- The broker retains the message in scheduled storage until the specified instant, then transitions it to `Ready`.
- **Default granularity is 1,000 ms** even though the field accepts milliseconds; never treat it as a 1 ms real-time scheduler.
- **Sent delayed messages cannot be canceled or modified.**
- Timestamps in the **past or outside the scheduling window** may cause **immediate delivery**, creating high risk if unvalidated timers close future orders right away.

### 5.1. Scheduling Windows Differ by Edition

| RocketMQ 5.x instance type | Max scheduled interval |
|---|---:|
| Standard Subscription | **7 days** |
| Standard Pay-as-you-go | **7 days** |
| Standard Serverless | **7 days** |
| Professional **Serverless** | **7 days** |
| Professional Subscription / Pay-as-you-go | **40 days** |
| Enterprise Platinum Subscription / Pay-as-you-go | **40 days** |

**Never assume "every RocketMQ edition supports 40 days."** For a 45-day reminder, do not send it straight to the topic hoping the broker holds it cleanly; out-of-window timestamps can deliver immediately.

### 5.2. Absolute vs. Relative Timing in RocketMQ

- **Absolute:** `dueAt = Instant.parse("2026-11-29T03:30:00Z")` passed as `dueAt.toEpochMilli()`.
- **Relative:** `System.currentTimeMillis() + Duration.ofMinutes(30).toMillis()`.

For orders, **compute `dueAt` once when the order commits**, never recomputing `+30 minutes` on every publish retry. Recomputing on a 5-minute retry stretches order expiry to 35 minutes.

### 5.3. Java SDK 5.x: Building a Scheduled Message (Illustrative Sample)

~~~java
// RocketMQ 5.x Java SDK: excerpt compiled to explain the API.
// Use ONLY with a Producer configured with valid endpoints, RAM/credentials,
// Delay-type topic, and a LEGITIMATE LAB instance. Never publish to production.
import org.apache.rocketmq.client.apis.message.Message;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import java.nio.charset.StandardCharsets;
import java.time.Instant;

public final class OrderTimeoutPublisher {
    public static Message buildMessage(
            ClientServiceProvider provider,
            String delayTopic,
            String orderId,
            long timeoutVersion,
            Instant dueAt) {
        String body = "{\"eventType\":\"OrderTimeoutCheck\","
                + "\"orderId\":\"" + orderId + "\","
                + "\"timeoutVersion\":" + timeoutVersion + "}";

        return provider.newMessageBuilder()
                .setTopic(delayTopic)
                .setKeys("order-timeout:" + orderId + ":" + timeoutVersion)
                .setTag("ORDER_TIMEOUT")
                .setDeliveryTimestamp(dueAt.toEpochMilli())
                .setBody(body.getBytes(StandardCharsets.UTF_8))
                .build();
    }
}
~~~

This is strictly a **message builder**, not a full app with secure producers, outboxes, and error handling. **Never concatenate JSON strings** in production: use a proper serializer, validate `orderId` and payload bounds, enforce UTC `dueAt`, and check schema compatibility. The target topic must truly have `MessageType=Delay`; message keys aid tracing but **never enforce exactly-once execution**.

### 5.4. Range Validation *Before* Publishing

~~~java
// Java pseudocode: match business policy to your actual edition.
Duration remaining = Duration.between(Instant.now(clock), dueAt);
Duration window = Duration.ofDays(7); // illustrative Standard limit

if (remaining.isNegative() || remaining.isZero()) {
    // Trigger immediate state evaluation instead of publishing an expired timer.
    dispatchDueJobThroughOutbox(jobId);
} else if (remaining.compareTo(window.minusMinutes(1)) > 0) {
    // Outside safe scheduling window; retain in long-horizon DB job store.
    keepScheduledInDatabase(jobId, dueAt);
} else {
    // Publish via outbox dispatcher using absolute dueAt.
    enqueueDelayTopic(jobId, dueAt);
}
~~~

`window.minusMinutes(1)` is an **illustrative margin**, not an official buffer. Near the 7/40-day ceiling, account for clock skew, network retries, and broker publish delays by parking jobs in a **job store** rather than risking out-of-window sends.

### 5.5. Cancellation and Rescheduling Without Message Revocation

Suppose a buyer pays at 10:25 while the 10:30 timeout message remains in the broker. **You cannot—and need not—revoke that sent message in RocketMQ 5.x.** Upon delivery, the consumer must:

1. Load the order by `orderId` from the authoritative DB.
2. Verify `status=PENDING_PAYMENT`, `dueAt <= now`, and matching `timeoutVersion`.
3. Execute a **conditional update** inside a database transaction.
4. If the order is already `PAID` or the version changed, **ACK as no-op**.
5. Emit the resulting business event `OrderClosed` via outbox upon commit.
6. On transient DB failures, **withhold ACK** so the broker retries per policy.

**Never let a message payload blindly dictate "cancel now."** The payload merely asks the consumer to **check eligibility at `dueAt`**, never overriding authoritative DB state.

### 5.6. Consumer Modes and Retries

RocketMQ 5.x supports `PushConsumer` and `SimpleConsumer` with different retry semantics:

- `PushConsumer`: returning `ConsumeResult.FAILURE` triggers retries per **group configuration**, routing to DLQ after exhaustion if retention is enabled.
- `SimpleConsumer`: receives messages with an **`InvisibleDuration`** and calls `ack`; missing the ACK makes the message redeliverable once invisibility lapses.
- Effective retry interval = **processing time + retry wait + `Ready` queuing time**, not backoff settings alone.
- Use retry policies for **transient consumption faults**, not workflow pacing.
- RocketMQ 5.x dead-letter topics must be **Normal or FIFO** per docs; **never assign a `Delay` topic as a DLQ** and never loop back to the source topic.

## 6. SMQ (Formerly MNS): `DelaySeconds` and Message Visibility

**Simple Message Queue (SMQ)** keeps messages **`Delayed`** for `DelaySeconds` so consumers cannot pull them yet. Once elapsed, the message becomes **`Visible`**; upon delivery, it becomes **`Invisible`** for the visibility timeout. Consumers must call **`DeleteMessage` with `ReceiptHandle`** once done, or the message turns visible again.

### 6.1. Queue-Level vs. Message-Level Delay

Per **SMQ Delayed messages (2026-03-11)**:

| Field | Scope | Range | Meaning |
|---|---|---:|---|
| Queue creation `DelaySeconds` | All messages lacking positive override | **0–604,800 s** | Default queue delay |
| Send `DelaySeconds` | Specific message | **0–604,800 s** | If **`> 0`**, overrides queue delay |
| Queue retention | Queued messages | **Max 7 days** | Long-queued messages can expire before processing |
| Visibility timeout | Message currently checked out by consumer | Check active queue/API limits | Processing lease, not initial delivery delay |
| `NumberOfMessagesDelayed` | CloudMonitor metric | Count | Messages still awaiting delay |

**Common trap:** a message-level `DelaySeconds` **greater than 0** overrides the queue delay, whereas passing **0 or omitting it** falls back to the **queue-level delay** if positive. Do not pass `0` expecting to bypass a queue default; use a separate immediate queue or verify queue config.

### 6.2. Lifecycle

~~~mermaid
stateDiagram-v2
  [*] --> Delayed: SendMessage DelaySeconds>0
  Delayed --> Visible: Delay elapsed
  Visible --> Invisible: ReceiveMessage
  Invisible --> Deleted: DeleteMessage(ReceiptHandle)
  Invisible --> Visible: VisibilityTimeout expired
  Visible --> Expired: MessageRetentionPeriod expired
  Expired --> [*]
  Deleted --> [*]
~~~

**Visibility timeout is not pure retry backoff.** It acts as a temporary lease while a consumer processes work. If execution takes 60 s under a 30 s visibility timeout, a second worker picks up the message while worker 1 **is still running**, risking double execution. Extend leases via `ChangeMessageVisibility` before expiry with strict caps, graceful shutdowns, and idempotency.

### 6.3. Safe SMQ Consumer Pseudocode

~~~text
receive queue (long polling)
for each received message:
  parse and validate event schema, taskId, dueAt, version
  begin business transaction
    check idempotency and current job state
    if stale/canceled/not yet due: ACK no-op or reschedule as designed
    else apply conditional state transition and persist result
  commit
  DeleteMessage(receiptHandle)   # strictly after commit
on transient DB failure:
  do NOT delete; follow visibility/retry policy
on poison message:
  move to DLQ/quarantine using governed procedure, then ACK per policy
~~~

If the DB commit succeeds and **`DeleteMessage` times out**, SMQ redelivers the message. Only an **idempotent business transaction** stops duplicate side effects; no broker guarantees exactly-once business effects alone.

### 6.4. Retention and Time Windows

SMQ queue message retention caps at **7 days**. Never specify `DelaySeconds=604800` assuming another 7-day grace period remains after `dueAt`. Verify **how retention counts from enqueue vs. visibility**, keep safety margins, monitor message expirations, and never let critical logic ride near the edge.

## 7. RabbitMQ: Native Delays, Plugin-Style `x-delay`, and TTL/DLX

In 2026, **ApsaraMQ for RabbitMQ** supports **native delayed messages** using the millisecond `delay` header, alongside **`x-delayed-message` exchanges** and TTL + Dead-Letter Exchange (DLX) patterns. **Delayed messages (2026-03-11)** recommends native delays for new designs because they **avoid head-of-line blocking**.

### 7.1. Four Approaches

| Mechanism | Setup | Constraints |
|---|---|---|
| **Native delay (Alibaba)** | Header `delay` on message; broker holds until ready | Max delay varies by instance type; check header/API rules |
| **`x-delayed-message` exchange** | Declare `x-delayed-message` exchange, set `x-delay` | Useful for compatibility with legacy plugin-style code |
| **Queue-level TTL + DLX** | Queue `x-message-ttl` + DLX | Uniform TTL per queue; head-of-line blocking |
| **Message-level TTL + DLX** | Per-message `expiration` + DLX | Per-message TTL still suffers head-of-line blocking |

**Do not claim Alibaba Cloud RabbitMQ requires manual broker plugin installation**: managed ApsaraMQ supports plugin-compatible exchange semantics out of the box per 2026 docs.

### 7.2. Native Delay: Watch Instance Ceilings

- The `delay` header accepts a **non-negative integer in milliseconds**.
- Values **exceeding the instance maximum** may cause **immediate delivery like normal messages** per docs.
- **Never assume RabbitMQ's ceiling matches RocketMQ's 7/40 days**—check **Cluster limits** for your exact RabbitMQ edition.
- Use **`basic.consume` (push)** rather than `basic.get` (pull) for prompt delivery when messages turn ready: documentation notes `basic.get` may hit another node and observe extra delay.

### 7.3. Java AMQP Message (Illustrative Guide)

~~~java
// For RabbitMQ Java Client and ApsaraMQ for RabbitMQ LAB.
// exchange, routingKey, channel, and properties assume secure setup.
Map<String, Object> headers = new HashMap<>();
headers.put("delay", 30 * 60 * 1000); // native 30-minute delay, millis

AMQP.BasicProperties props =
    new AMQP.BasicProperties.Builder()
        .headers(headers)
        .deliveryMode(2)
        .messageId("order-timeout:" + orderId + ":" + version)
        .build();

channel.basicPublish("orders-exchange", "orders.timeout",
        props, jsonPayloadBytes);
// Still requires publisher confirms, reconnects, and outbox per architecture.
~~~

Exchanges and queues do not materialize from this snippet alone. Declare topology, vhosts, routing keys, credentials, and confirm `delay` header support on the target instance. `deliveryMode=2` and publisher confirms never replace business validation or backups.

### 7.4. Plugin-Style `x-delay`

~~~java
// Only for Exchanges explicitly declared as type x-delayed-message.
Map<String, Object> args = new HashMap<>();
args.put("x-delayed-type", "direct");
channel.exchangeDeclare("orders-delayed-exchange",
        "x-delayed-message", true, false, args);

Map<String, Object> headers = new HashMap<>();
headers.put("x-delay", 30 * 60 * 1000);
AMQP.BasicProperties props =
        new AMQP.BasicProperties.Builder().headers(headers).build();

channel.basicPublish("orders-delayed-exchange",
        "orders.timeout", props, jsonPayloadBytes);
~~~

Never **mix native `delay` headers with plugin `x-delay` on the same message** unless version-specific docs define precedence. Standardize on one approach and verify on your instance.

### 7.5. TTL + DLX and Head-of-Line Blocking

~~~mermaid
flowchart LR
  P["Producer"] --> DELAYQ["delay.queue: x-message-ttl"]
  DELAYQ -->|"TTL expired"| DLX["dead-letter exchange"]
  DLX --> WORK["orders.timeout.work.queue"]
  WORK --> C["Idempotent consumer"]
~~~

Suppose message `A` has a **1-hour** TTL followed by message `B` with a **5-minute** TTL. Under FIFO head expiration, `B` waits behind `A` and **misses its 5-minute mark**. Thus TTL/DLX is **not an accurate multi-duration scheduler**.

### 7.6. TTL Differs from Delay

**RabbitMQ Message TTL** docs note for delayed messages:

\[
TTL_{\mathrm{actual}}=\min(TTL_{\mathrm{message}},TTL_{\mathrm{queue}})+\mathrm{delay}
\]

when both TTL values are set (verify unset rules in docs). Never confuse **TTL** (how long a message may live in a queue) with **delay** (wait before eligibility). The October 2026 RabbitMQ FAQ cites a **3-day max retention** within covered product tiers; inspect TTL and DLQ semantics on your instance before planning long schedules.

**DLXs** collect messages upon non-requeued NACK/reject, retry exhaustion, or TTL expiry. Never wire circular `DLQ → original queue → DLQ` loops; RabbitMQ imposes loop protections and routing limits.

## 8. EventBridge: Periodic Triggers and Multi-Target Routing

In **EventBridge**, a **Time Trigger custom event source** emits events via `Fixed Period` or `Custom Cron`; rules then **filter, transform, and route** to FC, RocketMQ, SMQ, HTTP webhooks, and other targets.

Per **Time-triggered custom event source (2026-07-17)**:

- Open EventBridge Console → **Event Buses** → select a **Custom Event Bus**.
- Go to **Event Sources → Add Event Source** and choose provider **Time Trigger**.
- Choose `Fixed Period` or `Custom Cron`.
- Cron syntax uses **6 fields**: `Second Minute Hour Day-of-month Month Day-of-week`.
- **Cron Execution Time Zone** defaults to **UTC**.
- Attach **event rules** and targets; one rule supports **up to 5 targets**, all in the same region per 2026 docs.

### 8.1. Cron Expressions and Timezones

| EventBridge cron (6 fields) | Meaning |
|---|---|
| `0 0 * * * *` | Top of every hour (00 min, 00 sec) |
| `*/10 * * * * *` | Every 10 seconds |
| `0 0 6,19 * * *` | 06:00 and 19:00 daily in configured timezone |
| `0 0 9 * * 1-5` | 09:00 Monday–Friday in configured timezone |

**Caution:** EventBridge cron uses 6 fields rather than standard 5-field Linux cron. Never paste `0 9 * * *` blindly into a 6-field field, and test DST transitions carefully before deploying schedules in DST regions.

### 8.2. EventBridge Is Not a Per-Order Cancelable Timer Store

A recurring custom source fires periodic ticks—it does not track **100,000 distinct per-order appointments**. To "sweep due jobs every 5 minutes," let EventBridge wake a **dispatcher** querying RDS via an index on `(status, due_at)` and publishing downstream events, keeping the **database as the source of truth for deadlines, cancellations, and versions**.

### 8.3. EventBridge Failures and DLQs

EventBridge enforces per-target delivery retries and DLQ configs. Never confuse **EventBridge delivery retries** with **downstream RocketMQ consumer retries**: those are two independent duplicate sources. Routing one event to multiple targets is never an ACID transaction—each target must be idempotent.

## 9. Function Compute: Recurring Time Triggers vs. Delayed Async Invokes

### 9.1. FC Time Triggers

Per **Function Compute — Time triggers (2026-03-19)**:

- **Interval:** runs every `n` minutes.
- **Select Custom Time:** picks timezone and date/time.
- **Custom Cron:** takes cron expressions defaulting to **UTC**.
- Supports `CRON_TZ` for FC-supported timezones.
- Trigger payload size caps at **128 KiB** in the documented model.
- Bind schedules to explicit **function versions/aliases** to control deployments cleanly.

For **09:00 daily in Vietnam** using UTC cron instead of an IANA timezone:

~~~text
# 09:00 Asia/Ho_Chi_Minh (UTC+7) = 02:00 UTC.
# FC cron expression in UTC, 6 fields:
0 0 2 * * *

# For regions with DST, evaluate CRON_TZ per Console/region
# behavior and verify across clock changes before production.
~~~

**Never write cron `09:00 UTC` and assume it means `09:00 Vietnam`.** For DST timezones, define skip/duplicate handling explicitly.

### 9.2. FC Asynchronous Delayed Invocations

**FC Asynchronous invocation (2026)** supports header `x-fc-async-delay` to delay execution by **(0, 3600) seconds**. Useful for short one-off deferred calls without deploying an MQ, yet:

- Applies strictly to **asynchronous invocations**.
- Never substitutes for millions of multi-day timers or recurring crons.
- Invocation retries and max message lifetimes follow async-invocation settings.
- HTTP `202` async acceptance never guarantees completion.
- Retries can run twice; design idempotently.

### 9.3. Never Confuse Interval Triggers with Async Retries

Time triggers **generate scheduled invocations**, while async retries **replay failed invocations**. If an hourly revenue job fails and retries, verify **`runId`/business date** so revenue is never double-counted.

## 10. CloudFlow: Scheduled Workflows and Bounded `Wait` States

**CloudFlow** (Serverless Workflow) orchestrates multi-step branching, retries, and state machines, supporting **recurring schedules** via EventBridge plus a **`Wait`** state for **brief** inter-step pauses.

Per **CloudFlow Wait (2026-03-11)**:

| Mode | Valid `Wait.Seconds` |
|---|---:|
| **Standard** | **1–300 seconds** |
| **Express** | **1–20 seconds** |

**Never place a 30-minute Wait inside a workflow capped at 300 s.** For multi-hour or multi-day waits, persist state and resume via schedules or event callbacks, respecting workflow execution duration limits.

### 10.1. Illustrative `Wait` State Machine

~~~yaml
# CloudFlow Standard-mode pseudoconfig per docs;
# illustrates a 12-second wait inside a LAB workflow.
Type: StateMachine
Name: demo-short-wait
SpecVersion: v1
StartAt: Wait1
States:
  - Type: Wait
    Name: Wait1
    Seconds: 12
    End: true
~~~

A workflow **does not know whether an order was paid** merely because `Wait` finished; explicitly query state and apply conditional transitions afterward.

### 10.2. Match CloudFlow to True Orchestration Needs

For flows like **reserve inventory → charge payment → wait 10s → reconcile → compensate**, CloudFlow shines. To expire 1 million unpaid orders after 30 minutes, RocketMQ/SMQ + idempotent consumers can be far simpler and cheaper than spawning a workflow instance per order—compare quotas and TCO carefully.

## 11. Standard Architecture: 30-Minute Order Timeout

### 11.1. Business Rules

- Orders start in `PENDING_PAYMENT`.
- `due_at_utc = created_at_utc + 30 minutes`, stored atomically alongside the order in RDS.
- Paying before deadline moves the order to `PAID`.
- At deadline, the worker transitions `PENDING_PAYMENT → EXPIRED` only if current state remains eligible.
- Inventory releases asynchronously via an **`OrderExpired` outbox event** and idempotent handlers.
- If a payment callback races with timeout expiration, **DB locks, transactions, and cutoff policy** decide—never broker delivery order.

### 11.2. Data Flow and Ownership

~~~mermaid
flowchart LR
  USER["Buyer / Checkout API"] --> API["Spring Boot on ECS / SAE / ACK"]
  API -->|"Order + outbox in same TX"| DB["RDS MySQL source of truth"]
  DB --> OUT["Outbox poller / CDC"]
  OUT -->|"Delay message for dueAt"| MQ["ApsaraMQ RocketMQ Delay topic"]
  MQ --> C["Timeout consumer"]
  C -->|"Read status/version, conditional TX"| DB
  DB --> EVENTS["Outbox: OrderExpired / OrderPaid"]
  EVENTS --> STOCK["Inventory release handler"]
  EVENTS --> NOTIFY["Notification handler"]
  C --> OBS["CloudMonitor / SLS / traces"]
  OUT --> OBS
~~~

**Never publish a message unprotected after `INSERT order`:**

- DB commits while publish fails → order never gets a timeout check.
- Publish succeeds while DB rolls back → orphan timer targets a nonexistent order.
- Timeout ACK triggers retry → duplicate timers emitted.
- Clock skew / out-of-window timestamp → immediate expiry!

Solution: **transactional outbox** persisting `order` + `outbox` inside one RDS transaction, reliable dispatcher publishing, and idempotent consumers validating authoritative state.

## 12. Transactional Outbox: Never Lose Schedules Between DB and MQ

### 12.1. Recommended Persistent State

~~~text
orders
  id
  status               PENDING_PAYMENT / PAID / EXPIRED / CANCELED
  version
  created_at_utc
  expires_at_utc
  payment_ref

scheduled_jobs
  job_id                business-unique identifier
  order_id
  generation            increment when rescheduled or canceled
  due_at_utc
  state                 SCHEDULED / DISPATCHED / DONE / CANCELED
  last_dispatched_at
  last_error
  updated_at_utc

outbox
  event_id              unique
  aggregate_id
  event_type            SCHEDULE_ORDER_TIMEOUT
  payload_json          only references/version, not PII
  desired_delivery_at
  published_at
  publish_attempts
~~~

In production, `scheduled_jobs` and `outbox` may be combined or simplified; separating them here clarifies **deadline ownership**, **dispatch attempts**, and **execution state**.

### 12.2. Two Writes in One Transaction

~~~sql
-- Illustrative MySQL lab schema; USE ONLY IN TEST DATABASES.
-- Tables and indexes assumed to exist already.
START TRANSACTION;

INSERT INTO orders
  (id, status, version, created_at_utc, expires_at_utc)
VALUES
  ('order-demo-001', 'PENDING_PAYMENT', 1,
   UTC_TIMESTAMP(3), DATE_ADD(UTC_TIMESTAMP(3), INTERVAL 30 MINUTE));

INSERT INTO outbox
  (event_id, aggregate_id, event_type, payload_json, desired_delivery_at)
VALUES
  ('evt-order-demo-001-timeout-v1', 'order-demo-001',
   'SCHEDULE_ORDER_TIMEOUT', '{"orderId":"order-demo-001","generation":1}',
   (SELECT expires_at_utc FROM orders WHERE id='order-demo-001'));

COMMIT;
~~~

This DML demonstrates atomicity—**never execute as-is in production**, never embed PII, and enforce proper indexes, isolation, and outbox batching. Calling `UTC_TIMESTAMP(3)` twice can differ by milliseconds; in production compute one deterministic `createdAt` and `dueAt` and reuse both.

### 12.3. Outbox Dispatcher Responsibilities

1. Poll unpublished outbox rows carrying `desired_delivery_at`.
2. Check `dueAt` against the edition's **7/40-day broker window**.
3. Outside the window, keep `SCHEDULED` until lookahead pulls it closer to `dueAt`.
4. Inside the window, publish with `eventId`, `orderId`, `generation`, and `dueAt`.
5. Record `published` only after **broker ACK**.
6. If recording `published` fails after ACK, subsequent redelivery causes a **duplicate**, absorbed safely by idempotent consumers.
7. Claim jobs via worker leases / `SKIP LOCKED` so concurrent dispatchers stay safe without single-point singletons.
8. Run reconciliation sweeps for **`SCHEDULED` jobs past `dueAt` never published** rather than trusting the broker as sole memory.

**Outbox binds intent to DB commits** without promising end-to-end exactly-once—consumer deduplication remains essential.

## 13. Correct Consumer Logic: Close Orders via Conditional Transitions

### 13.1. Never Treat Broker Messages as Unconditional Commands

When `OrderTimeoutCheck` arrives 30 minutes later, consumers **must read the latest order state** from RDS:

| DB state at consume time | Action |
|---|---|
| `PENDING_PAYMENT` and `now >= expiresAt`, matching `generation` | Transition to expired/closing per rules |
| `PAID` | **ACK no-op**; never refund or release stock |
| `EXPIRED` | **ACK no-op**; already handled |
| `CANCELED` | **ACK no-op**; user already cancelled |
| `PENDING_PAYMENT` yet `now < expiresAt` | Early delivery; do not close—reschedule or defer |
| Stale `version`/`generation` | **ACK no-op**; timer superseded or canceled |
| Transient DB error | Withhold success ACK so broker retries |
| Uncertain payment gateway status | **Reconcile** or move to intermediate state; never guess |

**When payment callbacks lag**, a DB still showing `PENDING_PAYMENT` might be paid at the gateway. Incorporate `payment_attempt_id`, `paid_at`/settlement records, and explicit **grace/cutoff policies** instead of cancelling blindly upon timer arrival.

### 13.2. Conditional SQL Transition

~~~sql
-- RDS MySQL: illustrative DML for LAB DB with schema/indexes present.
-- Only 1 row transitions when expired and still unpaid.
UPDATE orders
SET status = 'EXPIRED',
    version = version + 1
WHERE id = 'order-demo-001'
  AND status = 'PENDING_PAYMENT'
  AND expires_at_utc <= UTC_TIMESTAMP(3)
  AND version = 1;
-- Check affected_rows = 1 -> transition succeeded.
-- affected_rows = 0 -> re-read state and return ACK no-op or retry.
~~~

One conditional `UPDATE ... WHERE` prevents two racing timeout workers from double-transitioning when isolation and indexing are right, yet still needs an `OrderExpired` **outbox insert in that exact transaction** plus an idempotent inventory handler downstream.

### 13.3. Never ACK Before Transaction Commits

~~~mermaid
sequenceDiagram
  participant MQ as RocketMQ / SMQ
  participant C as Timeout consumer
  participant DB as RDS
  MQ->>C: Deliver timer event
  C->>DB: Begin transaction + check current state
  alt Still pending and due
    C->>DB: Conditional UPDATE and INSERT outbox
    DB-->>C: Commit succeeds
    C-->>MQ: ACK success
  else Already paid/canceled/stale generation
    DB-->>C: No-op, no mutation
    C-->>MQ: ACK success
  else DB connection fails
    DB-->>C: Error
    C-->>MQ: Failure / no ACK, allow retry
  end
~~~

**Typical crash window:** DB commits, process crashes before ACK → broker redelivers → consumer reads `EXPIRED` and ACKs as no-op without **releasing inventory twice**. That achieves **effectively-once business results** atop at-least-once brokers.

### 13.4. Payment Racing Timeout Expiration

Suppose a payment callback and timeout check collide at 10:30. Define an explicit **business cutoff**:

- Payments confirmed by the provider and accepted **prior to `expiresAt`** win per policy.
- Payments confirmed after `expiresAt` trigger **refund/reconciliation** rather than flipping an `EXPIRED` order to `PAID`.
- Uncertain states route to **`PAYMENT_RECONCILING`** instead of premature cancellation.
- Protect transitions with unique `paymentAttemptId`, outboxes, and verifiable locks.
- Explicitly test "payment succeeded, webhook arrived late"—a common production blind spot.

**Never treat a timeout message as authoritative payment timing.** Anchor payment truth on the payment ledger and verifiable state transitions.

## 14. Idempotency Keys, Generation Tokens, and Rescheduling

### 14.1. Logical Timer Cancellation

A user reschedules an appointment from 15:00 to 17:00 after the 15:00 delayed message was already sent. Because RocketMQ cannot revoke sent messages:

1. In DB, increment `schedule_generation` from `7` to `8`.
2. Persist the new `due_at_utc` keeping state `SCHEDULED`.
3. Insert a new outbox event carrying `generation=8`.
4. At 15:00, `generation=7` arrives → consumer reads active `generation=8` → **ACK no-op**.
5. At 17:00, `generation=8` arrives → validates match and executes.

~~~mermaid
sequenceDiagram
  participant U as User
  participant DB as Schedule DB
  participant B as Broker
  participant C as Consumer
  U->>DB: Reschedule 15:00 -> 17:00
  DB->>DB: Increment generation 7 -> 8
  DB->>B: Publish new timer generation=8
  B->>C: Old timer generation=7 at 15:00
  C->>DB: Read active generation=8
  C-->>B: ACK old no-op
  B->>C: New timer generation=8 at 17:00
  C->>DB: Conditional execute if due and status active
  C-->>B: ACK success
~~~

**Generation validation must execute inside the mutating transaction**, never as an unlocked `SELECT` followed by an unconditional `UPDATE`, which lets concurrent workers read stale generations and double-execute.

### 14.2. Side-Effect Idempotency Keys

| Side effect | Suggested business key | Uniqueness condition |
|---|---|---|
| Expire order | `orderId + timeoutGeneration` | Single transition from pending |
| Send reminder email | `reminderId + generation + channel` | Delivery ledger / unique constraint |
| Charge payment | `paymentAttemptId` | Provider idempotency + ledger |
| Release inventory | `reservationId + releaseEventType` | Unique release ledger / atomic state |
| Build daily report | `reportName + businessDate + version` | Upsert / atomic output swap |
| DLQ redrive | `eventId + recoveryAttempt` | Recovery ledger prevents repeat effects |

**MQ message IDs are NOT business idempotency keys**: retries or republishes assign distinct broker IDs. Mint deterministic business keys inside the originating transaction and back them with unique indexes.

### 14.3. Idempotent SQL Ledger Example

~~~sql
-- LAB MySQL pseudocode inside ONE transaction.
-- Tables and unique indexes pre-created.
START TRANSACTION;

-- Claim effect if never processed (UNIQUE on effect_key).
INSERT INTO processed_effects(effect_key, processed_at_utc)
VALUES ('order-demo-001:expire:v1', UTC_TIMESTAMP(3));

-- Proceed with business transition/outbox ONLY if INSERT succeeded.
-- On duplicate key, rollback/no-op and ACK.
-- If downstream SQL fails, rollback ledger row too.
-- ... UPDATE orders ... INSERT INTO outbox ...

COMMIT;
~~~

In production, separate **duplicate-key violations** from deadlocks and connection errors. Rolling back the ledger row on failure ensures legitimate retries can proceed later.

## 15. Beyond the Broker Window: DB Scheduler + Lookahead Dispatcher

A **90-day** renewal reminder exceeds RocketMQ's 7/40-day cap, SMQ's 7-day cap, and typical RabbitMQ limits. Never chain artificial 7-day hops without an authoritative **job state** table.

### 15.1. Two-Tier Architecture

~~~mermaid
flowchart TD
  APP["App creates reminder due in 90 days"] --> DB["RDS scheduled_jobs: dueAt UTC + generation"]
  EB["EventBridge cron every 5 min"] --> DISP["Dispatcher on FC / SAE / ECS"]
  DB --> DISP
  DISP --> RANGE{"dueAt within broker scheduling window?"}
  RANGE -->|"No"| DB
  RANGE -->|"Yes"| MQ["RocketMQ Delay topic or SMQ"]
  MQ --> C["Consumer when eligible"]
  C --> VALID["DB latest state check + idempotency"]
  VALID --> EXEC["Email / workflow action"]
~~~

**The database holds durable schedule truth**, EventBridge/FC timers wake the dispatcher periodically, and MQ handles near-due fan-out and delivery. Broker outages trigger dispatcher retries; a 1-hour cron hiccup recovers automatically on the next sweep. Never hold 90-day obligations inside JVM process memory.

### 15.2. Indexed Job Polling Query

~~~sql
-- RDS MySQL: illustrative SELECT on test table.
-- Index must cover (state, due_at_utc), optionally dispatch deadlines.
SELECT job_id, generation, due_at_utc
FROM scheduled_jobs
WHERE state = 'SCHEDULED'
  AND due_at_utc <= DATE_ADD(UTC_TIMESTAMP(3), INTERVAL 6 DAY)
ORDER BY due_at_utc
LIMIT 500;
~~~

**Six days** is an example lookahead safely inside a 7-day broker cap to buffer clock skew, retries, queue lag, and outages (use a wider horizon for 40-day Pro/Platinum tiers). Handle already-overdue jobs **immediately** through the checker rather than feeding past timestamps to the broker.

### 15.3. Multi-Dispatcher Concurrency

- Use **row leases/claims** or `SELECT ... FOR UPDATE SKIP LOCKED` (on supported RDS versions) so dispatchers do not duplicate claims needlessly.
- Persist `lease_until`, retry attempts, broker ACKs, and correlation IDs.
- Expired leases allow takeover by healthy workers, potentially generating duplicate publishes.
- Rely on **outbox + unique generation keys** so consumers tolerate duplicates.
- Sweep for **`SCHEDULED` jobs past `dueAt` yet unpublished** to catch missed timers.
- Throttle dispatcher throughput to **MQ and consumer ceilings**, alerting on due backlogs.

### 15.4. When Naive DB Polling Breaks

Across 50 million widely scattered schedules, scanning an unindexed table every 5 seconds destroys RDS. Use **indexed range scans**, bucket/status partitioning, or specialized schedulers—never unindexed `WHERE due_at <= NOW()` full scans.

## 16. Time-Based Workflows with DST and Business Calendars

### 16.1. One-Off Local-Time Reminders

Clinic appointment at 09:00 local time:

1. Persist `appointment_local_date/time` plus `timezone=Asia/Ho_Chi_Minh`.
2. Compute and store the **UTC `Instant`** upon creation.
3. Save `appointmentId`, `generation`, and `dueAtUtc`.
4. Reschedules bump `generation` while keeping history intact.
5. At `dueAt`, verify appointment status and UTC target.
6. In DST-observing regions, explicitly specify behavior for nonexistent or ambiguous local times.
7. Send with an idempotency key and persist delivery logs.

### 16.2. Recurring Schedules Do Not Backfill History Automatically

Cron `0 0 2 * * *` runs daily at 02:00 UTC. After a 3-day function outage, schedulers **do not automatically backfill three missed business dates** cleanly for accounting. For financial reporting:

- Track each expected **`businessDate`** in `report_runs`.
- Each cron tick inspects dates still **not `DONE`**.
- Enforce `UNIQUE(report_type, business_date, version)`.
- Verify source watermarks/completeness before publishing.
- Cap backfill rates instead of dumping dozens of dates concurrently.
- Keep manual ad-hoc reruns (e.g., "rerun October") in a dedicated workflow rather than mutating production cron rules.

### 16.3. Overlap Policies

If a 5-minute cron takes 8 minutes per run, **two executions overlap**. Define policy upfront:

- **Skip if running:** drop the overlapping tick when periodic sweeps catch up automatically.
- **Queue next:** enqueue at most one follow-up without unbounded buildup.
- **Allow concurrency:** safe only when runs are strictly partitioned/idempotent by `runId`.
- **Singleton lease + fencing:** one active leader holds a fenced lease so stalled workers cannot commit past expiry.

**Defining a cron never gives you a distributed lock.** Stateful reports and cleanups need durable leases or unique `run_id` rows.

## 17. Retries, Backoff, Poison Messages, and Dead-Letter Queues

### 17.1. Separating Recoverable Errors

| Failure | Handling |
|---|---|
| Transient RDS connection timeout | Retry with jittered backoff; withhold ACK |
| HTTP 429 from email/SMS gateway | Throttle/slow consumers; bounded retries |
| Malformed order payload | **Poison message**; stop infinite retries |
| Order already `PAID` / `CANCELED` | **No-op success**; not a retry error |
| Uncertain payment state | Reconcile or schedule targeted follow-up check |
| Duplicate event published | Absorbed by idempotency ledger |
| Severe clock skew | Pause dispatchers, alert, fix NTP/clock drift |
| MQ permission denied | Infrastructure error; DLQ/alert rather than spinning |
| Unsupported new schema version | Quarantine and verify compatibility |
| Message `dueAt` already in past | Check policy and authoritative state before running |

### 17.2. Retry Backoff Is Not a Business Scheduler

**Exponential backoff:**

\[
d_n=\min(d_{\max},d_0\cdot2^n)+jitter
\]

With retry index `n`, base `d_0`, and cap `d_max` (e.g., `d_0=1s`, `d_max=60s`), random jitter prevents synchronized retries. This governs **dependency failures**, never replacing `dueAt = createdAt + 30min`.

RocketMQ 5.x `PushConsumer` follows group/SDK retry intervals; `SimpleConsumer` uses `InvisibleDuration`. RabbitMQ uses queue retries/DLXs; EventBridge uses target retry policies. **Never assume "16 retries = 16 minutes" across products.**

### 17.3. Dead-Letter Queues/Topics

~~~mermaid
flowchart LR
  MQ["Scheduled/normal message"] --> C["Consumer"]
  C -->|"Transient failure"| RT["Retry policy"]
  RT --> C
  C -->|"Permanent/schema error"| DLQ["DLQ / quarantine"]
  RT -->|"Attempts exhausted"| DLQ
  DLQ --> A["Ops triage + runbook"]
  A -->|"Approved replay"| REPLAY["Controlled re-drive"]
  REPLAY --> C
~~~

**DLQ hygiene:** include `eventId`, `taskId`, `dueAt`, `generation`, `errorCode`, `attempts`, `firstFailure`, `lastFailure`, and correlation IDs—never unneeded PII. Only replay after fixing root causes and confirming **business state remains eligible**. When redriving 100,000 messages, **rate-limit** strictly and rely on idempotency.

### 17.4. RocketMQ 5.x DLQ Topic Types

Per 2026 docs, **dead-letter topics** must use **Normal or FIFO** topics—never **`Delay` or `Transaction` topics**. **Never route dead letters back to the origin topic**, avoiding infinite loops and silent discards.

### 17.5. RabbitMQ DLX

RabbitMQ DLXs catch non-requeued NACK/rejects, expired TTLs, and exhausted retries per policy. Same `vhost` and proper exchange/queue bindings are mandatory; missing a DLX drops expired/exhausted messages. Audit dead-letter paths rather than assuming automatic retention.

## 18. Message Schema for Delayed Jobs

Carry **references + deadline + version** rather than cloning customer profiles into broker logs:

~~~json
{
  "schemaVersion": 1,
  "eventType": "OrderTimeoutCheck",
  "eventId": "evt-order-demo-001-v1",
  "taskId": "order-timeout:order-demo-001",
  "aggregateId": "order-demo-001",
  "generation": 1,
  "dueAtUtc": "2026-11-29T03:30:00Z",
  "issuedAtUtc": "2026-11-29T03:00:00Z",
  "traceId": "trace-demo-001"
}
~~~

This is an **illustrative app contract**, not a built-in RocketMQ or SMQ schema.

### 18.1. Fields and Invariants

| Field | Purpose |
|---|---|
| `schemaVersion` | Ensures consumers parse multi-day-old scheduled events cleanly |
| `eventType` | Routes to the right handler |
| `eventId` | Tracing and outbox uniqueness |
| `taskId` | Long-horizon idempotency and tracking |
| `aggregateId` | Key for querying authoritative DB state |
| `generation` | Rejects stale timers after rescheduling |
| `dueAtUtc` | Guards against premature execution |
| `issuedAtUtc` | Separates producer latency from broker queuing lag |
| `traceId` | Links HTTP requests, outbox, MQ, and consumers |

**Never include `customer_email`, `card_number`, OAuth tokens, or AccessKeys** when `orderId` suffices—scheduled payloads linger across brokers, traces, DLQs, and backups far longer than HTTP requests.

### 18.2. Schema Evolution

Messages scheduled 20 days earlier in v1 may fire after consumers upgrade to v2. Maintain **backward-compatible parsers**, optional fields, and mixed-version tests—never drop v1 deserialization while legacy scheduled messages remain inflight.

## 19. SLOs: Quantifying "On Time"

### 19.1. Three SLO Tiers

| SLO | Example | Measurement |
|---|---|---|
| **Eligible-on-time** | 99.9% become eligible within 5 s of `dueAt` | Broker schedule/traces where available |
| **Start-on-time** | 99% begin handling within 10 s | `startedAt - dueAt` |
| **Business-complete-on-time** | 99.9% expired orders finish within 30 s | `completedAt - dueAt` + RDS state |

Figures above are **hypothetical app SLOs**, not Alibaba Cloud SLAs. A punctual broker still misses business SLOs if consumers crash. Always anchor `dueAt` to synced UTC authoritative clocks.

### 19.2. Essential Metrics

- `scheduled_total`, `scheduled_backlog`, `due_but_not_dispatched`.
- `message_published_total`, `publish_failure_total`, `publish_retry_total`.
- `ready_queue_depth`, `consumer_lag`, `inflight`, `consumer_concurrency`.
- `activation_delay_ms` (p50/p95/p99) and `completion_delay_ms` (p50/p95/p99).
- `duplicate_event_total`, `stale_generation_noop_total`, `already_paid_noop_total`.
- `poison_message_total`, `retry_attempts`, `DLQ_depth`, `DLQ_oldest_age`.
- `RDS_update_conflict_total`, row locks/deadlocks, DB pool saturation.
- `FC_invocations`, `throttles`, `errors`, `async_queue_age` for FC consumers.
- Email/SMS provider `delivery_error` and verified business completion counts.

### 19.3. Where to Observe on Alibaba Cloud

| Product | Telemetry sources |
|---|---|
| RocketMQ 5.x | Message Trace (preset delay time, delivery timestamp, retries/ACK), consumer-group lag, topic metrics, DLQ policies |
| SMQ/MNS | CloudMonitor `NumberOfMessagesDelayed`, visible/invisible counts, message traces, log management |
| RabbitMQ | Console ready/delayed counts, connections, queue metrics, DLX counters, push consumer logs |
| EventBridge | Source/rule delivery successes/errors, retry and DLQ telemetry |
| Function Compute | Logs, traces, CloudMonitor invocations/errors/concurrency/throttling |
| CloudFlow | Execution status/history, retries, time-trigger logs |
| RDS | `scheduled_jobs`/outbox age, pending orders, affected rows, slow SQL, locks |
| SLS / ARMS | Structured logs, end-to-end traces, custom metrics |

**Never assume every custom metric listed above ships built-in.** Many require **application instrumentation** exported to SLS/ARMS/Prometheus. Use broker message IDs for traces, while correlating retries and duplicate publishes by **business task ID**.

## 20. Backpressure and Thundering Herds on Synchronized Deadlines

A campaign schedules **1 million reminders** for exactly 09:00 while the Email API caps at **5,000 requests/s**. Unthrottled consumers trigger 429 storms and retries delaying completion for hours.

### 20.1. Capacity Math

\[
T_{\min} \approx \frac{N}{R_{\mathrm{effective}}}
\]

At `N = 1,000,000` and sustainable `R = 5,000/s`:

\[
T_{\min}=200\ \mathrm{seconds}
\]

You **cannot finish 1 million emails in 10 seconds** behind a 5,000/s provider ceiling no matter how precise the broker's millisecond scheduler is. At 100 ms compute per job:

\[
C \approx R\times W=5000\times0.1=500\ \mathrm{inflight\ jobs}
\]

This **Little's Law** steady-state estimate excludes retries, queuing, and shard skew—proving extra worker threads cannot outrun downstream rate caps.

### 20.2. Controlled Jitter Spreading

If the business allows "deliver within 5 minutes after 09:00," spread the 1 million reminders evenly across **300 seconds**:

\[
R_{\mathrm{avg}}\approx 1{,}000{,}000/300=3333.3\ \mathrm{msg/s}
\]

Leave headroom for retries. **Only apply jitter when business SLAs permit**—never stagger security alerts, payment expirations, or reservation releases arbitrarily.

### 20.3. Guardrails

1. Rate-limit consumers to downstream quotas.
2. Cap worker concurrency, enforce per-tenant fairness and per-provider quotas.
3. Batch calls where downstream APIs support batching.
4. Apply **schedule jitter** to noncritical reminders, never hard deadlines.
5. Wire circuit breakers, retry budgets, and isolated DLQs/quarantines.
6. Monitor **oldest `dueAt`** and `due_but_unprocessed`.
7. Autoscale consumers by backlog only after clearing **RDS/Email API bottlenecks**.
8. Plan graceful degradation during extended downstream outages.

## 21. Reliability and High-Availability Architecture

### 21.1. Independent Failure Domains

~~~mermaid
flowchart TB
  API["Order API"] --> DB["RDS primary + HA/backup"]
  DB --> O["Outbox dispatcher N replicas"]
  O --> MQ["RocketMQ / SMQ broker"]
  MQ --> C["Consumer group on ECS/ACK/SAE/FC"]
  C --> DB
  C --> EXT["Email / SMS / payment provider"]
  MQ --> DLQ["DLQ / alerts"]
  O --> MON["CloudMonitor / SLS / ARMS"]
  C --> MON
  DLQ --> MON
  DB --> MON
~~~

| Failure point | Symptom | Defense |
|---|---|---|
| RDS TX fails | Order/outbox unsaved | Retry TX or return API error |
| RDS commits, publish fails | Timer missing in MQ | Outbox dispatcher retries |
| Producer misses broker ACK | Uncertain send | Safe retry + consumer dedupe |
| Broker down at `dueAt` | Delayed delivery | Alert + backlog drain reconciliation |
| Consumer crashes before DB commit | No state change | Redelivery/retry |
| Consumer crashes after commit before ACK | Duplicate message | Conditional `UPDATE` + idempotency ledger |
| Past-due jobs while consumer down | Missed SLAs | `dueAt` lag alert + rate-capped catch-up |
| Delayed payment callback | Timer risks wrong expiry | Reconciliation state machine |
| Stale cache/Redis read | Wrong timeout decision | Query authoritative RDS |
| Full/expired DLQ | Recovery impossible | DLQ alerts + archive policy |
| Regional outage | Triggers/queues/DB down | Defined RTO/RPO, backups, DR failover |

### 21.2. Business-Level RTO and RPO

- **RTO:** how fast scheduled job processing resumes after an outage.
- **RPO:** how many jobs/events/transitions may be lost; pairing outbox with RDS lets you rebuild un-dispatched schedules from backups/replication within DB RPO.
- **Deadline SLO:** maximum allowed delay past `dueAt`, distinct from MQ uptime SLA.
- **Retention:** broker storage lifetime before purging—never a substitute for backups.
- **Replay plan:** re-driving `PENDING` work without double-emailing or double-charging.

**Regional failover never preserves deadlines automatically**: MQ, DB, consumers, read replicas, TLS/secrets, and EventBridge schedules must fail over in coordination without dual active writers causing double effects.

## 22. Security: Deferred Execution Is Still Privileged Execution

### 22.1. Defense Layers

| Layer | Requirement |
|---|---|
| **RAM / STS** | Workloads can publish/subscribe solely to exact scoped topics/queues, never wildcards |
| **VPC / SG / private endpoint** | Restrict network ingress; disable unnecessary public MQ endpoints |
| **TLS / auth** | Manage secrets via Secrets Manager/RAM roles with periodic rotation |
| **EventBridge rules** | Whitelist trusted sources/targets; block unrestricted public HTTP forwards |
| **Function execution roles** | Grant minimum permissions for RDS, OSS, MQ, CloudMonitor |
| **Payload schema** | Validate `eventType`, `taskId`, `generation`, `dueAt`, origin against spoofing |
| **PII / secrets** | Send references only; omit payment tokens and credentials |
| **Audit** | ActionTrail control plane, MQ traces, RDS logs, retained SLS logs |
| **Replay permissions** | Require operator approval and rate caps for DLQ redrives |
| **Resource hygiene** | Enforce tags, region/env boundaries, owners, and cleanup rules |

**Treat message payloads as untrusted input**: never construct shell commands or dynamic SQL from payload fields like `action="delete"`. Validate task enums, parameterize SQL, and enforce data-layer authorization.

### 22.2. Replays and User Opt-Outs / Deletions

If a user closes their account while a "30-day reminder" sits inside the broker, consumers must check **current consent/account status** before sending. On GDPR/deletion requests, purge PII in source stores and neutralize pending timers indirectly via **tombstones/generation invalidation**—never claim messages already queued in an uncancelable broker were deleted.

### 22.3. Webhook and Scheduled Event Spoofing

HTTP endpoints receiving EventBridge triggers need authentication, request signatures, mTLS where supported, or controlled API gateways. Never let anonymous public POSTs trigger payments or refunds via a `taskId`. In multi-tenant apps, validate `tenant_id` from trusted context and scope DB updates by tenant.

## 23. TCO and Cost of Delayed Scheduling

### 23.1. Potential Cost Drivers

| Component | Cost driver |
|---|---|
| **RocketMQ** | Edition/instance, publish+consume calls, storage/retention, trace/quota fees |
| **SMQ** | Send/receive/delete API calls, queue requests, long polling, storage/retention |
| **RabbitMQ** | Instance tier, message rate/capacity, storage/retention, connections/queues |
| **EventBridge** | Event scheduling/routing deliveries per billing mode, rules/targets |
| **FC** | Invocations, GB-s execution duration, async retries, logs |
| **CloudFlow** | State transitions and execution mode pricing |
| **RDS** | `scheduled_jobs`/outbox storage, indexed polling scans, connections, backup/PITR |
| **ECS / SAE / ACK consumers** | Always-on vs. scale-to-zero compute, networking, monitoring |
| **SLS / ARMS / CloudMonitor** | Log ingest, indexing, retention, APM traces, alarms |
| **Network** | Cross-region/public egress, NAT gateways, VPC transfers |
| **Operations** | Retry storms, DLQ triage, on-call hours, DR drills |

Do not invent one flat USD/message figure across editions, regions, and SKUs—check live pricing sheets and actual account meters.

### 23.2. TCO Formula

\[
TCO_{\mathrm{scheduled\ jobs}} =
C_{\mathrm{publish}}
+C_{\mathrm{storage}}
+C_{\mathrm{delivery}}
+C_{\mathrm{compute}}
+C_{\mathrm{database}}
+C_{\mathrm{network}}
+C_{\mathrm{monitoring}}
+C_{\mathrm{operations}}
\]

A **30-minute timeout check** costs more than "one message": publish + consumer delivery + RDS TX + follow-up outbox event + notifications + retries + traces/logs. At 1M messages/day, a 10% single-retry rate adds at least 100,000 extra consumer attempts.

### 23.3. Volume-Based Traffic Estimate

Assume **100,000 orders/day**, all scheduling a timeout check:

- Initial publishes: **100,000/day**.
- Consumer attempts (zero failures): **100,000/day**.
- With 2% hitting **one retry**: **+2,000 attempts/day**.
- Outbox dispatcher batches/updates: dependent on batch size and index efficiency, avoiding 100,000 full-table scans.
- **Over 30 days:** **3,000,000 initial messages**, **3,060,000 consumer attempts**, excluding payment, inventory, logs, and DLQs.

This is a **traffic model**, not a price quote. If only 2% of orders actually expire unpaid, delivering all 100,000 checks incurs **98% no-op deliveries**—often an intentional cost-for-simplicity trade-off, whereas ultra-high volumes may favor a **cancelable DB job store**.

### 23.4. Common Surprise Cost Spikes

- Payload parsing bug triggering millions of retries.
- Infinite TTL/DLX ↔ target queue loops in RabbitMQ.
- Minute-level cron running unindexed full scans on RDS.
- 100,000 messages firing at 09:00 causing consumer autoscaling to exhaust RDS connections.
- Unmonitored DLQ growth driving up storage and logging charges.
- **Duplicate recurring triggers** left active after region migration or alias rollout.
- Multi-target EventBridge rules multiplying delivery counts.
- Application exceptions triggering paid async retries in Function Compute.

**FinOps guardrails:** resource tags, daily volume budgets, max retry caps, DLQ age alerts, per-task emission counters, and unique business task IDs.

## 24. Decision Matrix for Real-World Workloads

| Workload | Starting choice | Why | When to switch designs |
|---|---|---|---|
| Cancel unpaid orders after 30 min | **RocketMQ Delay + RDS outbox** | Independent per-order deadlines with consumer scaling | Exceeds broker window or needs frequent cancellation |
| Hundreds of 5-min delayed jobs | **SMQ `DelaySeconds`** | Lightweight queue with polling/FC triggers | Needs richer routing or multi-group pub/sub |
| AMQP multi-queue app | **RabbitMQ native delay** | Uses AMQP routing without TTL head-of-line issues | Exceeds instance max delay or lacks native header |
| Migrating RabbitMQ plugin apps | **`x-delayed-message` exchange** | Preserves compatibility | Want simpler native delay configs |
| 90-day renewal reminder | **RDS job store + EventBridge dispatcher + MQ** | Long horizon with cancellation/rescheduling | Fully managed long-horizon scheduler meets full contract |
| Daily 09:00 revenue report | **FC Time Trigger / EventBridge cron** | Single recurring schedule | Multi-step pipeline → CloudFlow |
| Workflow with 12 s wait | **CloudFlow Wait** | Built-in state machine tracking | 30-min wait exceeds 300 s cap |
| Run function 120 s later | **FC async delay** | Short single call without queue setup | Exceeds `(0, 3600)` s or needs complex workflows |
| Exponential API fault retry | **Broker/consumer retry policy** | Fault recovery | Never hijack retry backoff as business timer |
| Recurring subscription billing | **RDS billing schedule + job dispatch + payment idempotency** | Strict audit, rescheduling, invoices | Dedicated subscription billing platform |
| SMS at exact local wall-clock time | **Schedule DB + timezone + dispatcher** | Handles DST, timezones, user opt-outs | Uniform global rule → cron |
| Expire OSS objects by age | **OSS lifecycle rules** (if purely time-based) | Built-in storage cleanup | Expiry depends on DB business rules → job consumer |
| Midnight ETL job | **EventBridge/FC/CloudFlow cron** | Periodic invocation | Late data / backfills need `report_runs` tracking |

**Key takeaway:** lock in **business correctness, deadline SLOs, cancellation rules, scheduling horizon, recovery, and complexity** before optimizing bills. Picking the "cheapest broker" without idempotency gets very expensive during incidents.

### 24.1. Event-Driven vs. Scheduled Behavior

`OrderCreated` publishes immediately for prompt consumption. `OrderTimeoutCheck` schedules to `dueAt` so consumers check eligibility later. An hourly sweep emits `HourlySweep` while scanning overdue rows in DB. Hybrid architectures combine:

- **Immediate events** for notifications and cache updates.
- **Delayed one-offs** for per-order timeouts.
- **Periodic reconciliation** catching dropped or expired events.
- **Daily report schedules** tracked by `businessDate` and watermarks.
- **External provider callbacks** arriving asynchronously relative to all timers.

## 25. Lab Runbook: Deploying RocketMQ Delay in a Sandbox

**This describes preparation and verification without executing live cloud mutations.** Only authorized operators may provision resources.

### 25.1. Preparation

1. Verify **account, region, VPC, and edition**.
2. Confirm the **7- or 40-day scheduling window** on the exact instance.
3. Create a **`MessageType=Delay`** topic on ApsaraMQ RocketMQ 5.x.
4. Create an owned consumer group with retry, DLQ, and max-retry policies.
5. Scope RAM/ACL publisher/consumer rights strictly to that topic and group.
6. Connect via VPC private endpoints and supported authentication from ECS/SAE/ACK/FC.
7. Prepare **lab RDS**: `orders`, `scheduled_jobs`/outbox, and unique effect tables.
8. Wire `traceId`/`correlationId`, structured logging, and consumer lag alerts.
9. Set strict lab budgets, rate caps, and cleanup schedules.

### 25.2. Three Test Messages

| Message | Due time | Expected result |
|---|---|---|
| `order-lab-A:v1` | Now + 30 seconds | Consumer ACKs no-op if order is already `PAID` |
| `order-lab-B:v1` | Now + 45 seconds | Consumer transitions `PENDING → EXPIRED` once |
| `order-lab-C:v1` | Now + 60 seconds | After bumping `generation` to 2, `v1` ACKs as no-op |

Inspect **Message Traces**: publish timestamp, preset delivery timestamp, ready/delivery times, consumer outcomes, and retries. Never trust a bare `println("received")` as proof of business accuracy.

### 25.3. Mandatory Tests

- **Clock skew:** ±30 s skew check ensuring out-of-window timestamps never slip to the broker.
- **Future max:** 7d/40d + 1 minute → producer validator must **reject or defer to DB**, never triggering immediate expiry.
- **Past timestamps:** `dueAt` already elapsed → route through controlled checker instead of unguarded past-timestamp sends.
- **Payment race:** order moves to `PAID` prior to `dueAt`; timeout ACKs as no-op.
- **Consumer crash:** crash after DB commit before ACK → redelivery causes zero double inventory release.
- **Lost publish ACK:** dispatcher retries safely; ledger prevents double effects.
- **DLQ:** malformed payload quarantines cleanly without infinite loops.
- **Burst:** 10,000 timers sharing one `dueAt`; measure p95/p99 and rate caps.
- **Cancel/reschedule:** stale `generation` produces zero side effect.
- **Recovery:** stop consumers 10 minutes, restart, verify rate-limited backlog drain.

### 25.4. Go / No-Go Criteria

**Go** requires all semantics checks passing, verified topic type/edition, least-privilege credentials, authoritative state and version checks, outbox reconciliation, DLQ/runbooks, alerts, and budget limits. **No-Go** on any failure causing a **paid order to expire**, duplicate monetary/inventory effects, silent expiry, out-of-window immediate delivery, or unowned DLQ redrive permissions.

## 26. Lab 1 — Deadline Math and Broker Selection

### 26.1. Scenario Dataset

Suppose an app schedules five jobs at **2026-11-29 10:00 ICT (`03:00 UTC`)**:

| Job | Due | Time until due | Goal |
|---|---|---|---|
| A — order timeout | 10:30 ICT same day | 30 minutes | Expire only if unpaid |
| B — email reminder | 09:00 ICT next day | 23 hours | Skip if user opted out |
| C — annual renewal | 10:00 ICT in 90 days | 90 days | Must allow reschedule/cancel |
| D — cleanup | Daily 02:00 ICT | Recurring | Skip if prior run is active |
| E — short wait | After 12 seconds | 12 seconds | Workflow Step 2 after Step 1 |

### 26.2. Architecture Questions

1. Can Jobs A and B fit inside RocketMQ Standard 7-day and SMQ 7-day limits?
2. Does Job C fit inside RocketMQ Professional/Enterprise Platinum's 40-day window?
3. Should Job D use one delayed message or a recurring time trigger?
4. Can Job E use CloudFlow Wait Standard or Express?
5. If RabbitMQ TTL/DLX handles mixed delay durations, how does head-of-line blocking arise?
6. With FC async delay, does Job B (23 hours) fit within `(0, 3600)` seconds?
7. How do Jobs A, B, and C achieve cancellation via state/generation?
8. Why is sending `deliveryTimestamp = now + 8 days` to RocketMQ Standard an emergency risk?
9. Which product metrics belong in cost estimation?
10. Convert A, B, and D to UTC.

### 26.3. Answer Hints

- A/B: **yes**, within RocketMQ Standard and SMQ windows; consumers still check live DB state.
- C: **no**, exceeds both 7- and 40-day caps; use DB job store + lookahead dispatcher.
- D: recurring **cron** (EventBridge/FC/CloudFlow) protected by daily `runId`/lease.
- E: 12 seconds fits **Standard (1–300 s)** and **Express (1–20 s)**.
- B fails direct FC async delay because 23 hours (`82,800` s) > `3,600` s.
- D at 02:00 ICT equals **19:00 UTC the previous calendar day** (`UTC+7`).

**Never provision production cloud resources for this exercise.** It focuses on time semantics, product windows, and correctness invariants.

## 27. Lab 2 — Payment vs. Timeout Race Timeline

### 27.1. Simulated Timeline

| ICT time | Event | RDS status / generation |
|---|---|---|
| 10:00:00 | Order `o-501` created, due 10:30 | `PENDING, gen=1` |
| 10:10:00 | Delayed timeout `v1` published | `PENDING, gen=1` |
| 10:25:00 | Payment succeeds and DB commits | `PAID, gen=1` |
| 10:30:02 | Consumer receives timeout `v1` | `PAID, gen=1` |
| 10:30:03 | Consumer ACKs no-op | `PAID, gen=1` |
| 10:31:00 | MQ redelivers same message due to uncertain ACK | `PAID, gen=1` |

**Questions:** May the worker transition `PAID → EXPIRED`? No—status guard blocks it. Why did the message arrive twice? Uncertain ACK. What is the idempotency invariant? **Never mutate a `PAID` order** regardless of duplicate timeout deliveries.

### 27.2. Rescheduling

Appointment `a-77` shifts from 15:00 to 17:00:

~~~json
{
  "scheduleId": "a-77",
  "state": "SCHEDULED",
  "generation": 8,
  "dueAtUtc": "2026-11-29T10:00:00Z"
}
~~~

Meanwhile the broker holds stale `generation=7` for **08:00 UTC**. Upon arrival, the consumer sees DB `generation=8` and ACKs as no-op; only `generation=8` executes after **10:00 UTC**.

### 27.3. Tabletop Recovery Drills

Walk through responses for:

1. Order commits to DB, followed by a 20-minute publisher outage.
2. Broker ACK returns, yet dispatcher fails before writing `published_at`.
3. Consumer crashes after DB commit before broker ACK.
4. Payment succeeds at gateway, yet webhook arrives past `dueAt`.
5. Operator accidentally emits a timestamp past the 7-day window.
6. Uncapped DLQ redrive triggers 429 floods downstream.

Document **possible lost/duplicate states, idempotency key placement, recovery timeline, alerts, and rollback/compensation plans**.

## 28. Lab 3 — Cron, Timezones, Burst Capacity, and Cost

### 28.1. Cron Timezones

Tuition-reminder job running **daily at 09:00 Vietnam time**:

~~~text
Desired business time: 09:00 Asia/Ho_Chi_Minh
Equivalent UTC time: 02:00 UTC
EventBridge custom Cron six fields (timezone=UTC):
0 0 2 * * *

Function Compute UTC cron example:
0 0 2 * * *

Before deployment:
- Confirm timezone setting of the specific trigger
- Confirm cron syntax has six fields
- Confirm version/alias and retry semantics
- Test DST if schedules are in other locales
~~~

**Illustrative schedule only**, never an instruction to activate live crons. Alternatively configure **EventBridge timezone=`Asia/Ho_Chi_Minh` with `0 0 9 * * *`** where supported—never mix UTC conversion *and* local timezone settings simultaneously or runs shift by 7 hours.

### 28.2. Burst Math

Sending **1.2 million alerts** inside a 10-minute window with **3,000/s** downstream throughput:

\[
T_{\min}=1{,}200{,}000/3{,}000=400\ \mathrm{s}=6\ \mathrm{min}\ 40\ \mathrm{s}
\]

With zero retries, 400 s meets the 10-minute SLO. If 25% retry **once**, total attempts reach **1.5 million**, raising minimum time to **500 s ≈ 8 min 20 s**—leaving only a 100 s safety margin; a 30% downstream dip breaks SLA.

### 28.3. Traffic Volume Calculation

With **100,000 delayed messages/day** over **30 days** (1 publish + 1 consume each, 2% retrying once):

- Publishes: **3,000,000/month**.
- Initial deliveries: **3,000,000/month**.
- Retry attempts: **60,000/month**.
- Total consume attempts: **3,060,000/month**.
- With 1 outbox insert + 1 published update per message, at least **2 DB write operations/message** before indexes and replication.
- If 20% expire unpaid and emit `OrderExpired`, add **600,000 downstream events/month** before notification traffic.

**Never quote a total TCO bill** without exact RocketMQ/SMQ SKUs, provisioned tiers, compute, and observability rates.

## 29. Lab 4 — Read-Only Audit of an Existing Scheduled System

With read-only **LAB** access:

1. **RocketMQ Console:** verify `MessageType=Delay`, edition, consumer group, and scheduling window.
2. Inspect **Message Trace** on a test record: send timestamp, preset `dueAt`, delivery timestamp, retry attempts, and result.
3. **SMQ Console:** check queue `DelaySeconds`, retention, `NumberOfMessagesDelayed`, and visibility timeout.
4. **RabbitMQ Console:** review exchange type, delay headers/protocols, DLX bindings, retry rules, and instance delay/TTL caps.
5. **EventBridge:** list Time Trigger sources, cron timezones, rules/targets, and retry settings.
6. **FC:** read time triggers, cron expressions, aliases, and async invocation configs without modifying anything.
7. **CloudFlow:** inspect workflow histories, `Wait.Seconds` steps, and error logs.
8. **RDS:** with metadata read access, inspect `SCHEDULED` counts, outbox age, and due backlogs via authorized dashboards.
9. **CloudMonitor / SLS:** check p95/p99 activation lag and application errors.
10. **Billing:** confirm resource owners, regions, active windows, and billing meters.

**Never create/delete topics or queues, send production test messages, pause groups, redrive DLQs, or trigger failovers** during a read-only audit.

### Result Report Template

~~~text
Module: CLOUD_PROVIDERS_ALIBABA
Lesson: Delayed message and time-triggered tasks
Service / Environment / Region / Instance Edition:
Business task type / owner / SLO:
Time semantics: relative delay / UTC dueAt / timezone cron:
Message service, topic/queue type, max scheduling window:
Deadline stored in RDS? generation/version?
Producer outbox/ACK semantics:
Consumer group, concurrency, idempotency key:
Retry backoff, visibility timeout, DLQ:
Cancel/reschedule strategy:
Scheduled backlog, due-but-not-dispatched:
Message trace / actual delivery lateness p95,p99:
Business completion lag p95,p99:
RTO/RPO and retention/recovery:
Security: RAM / VPC / TLS / payload PII:
Cost: MQ, RDS, consumer compute, events, logs:
Out-of-window and immediate-delivery safeguards:
Test evidence, incidents, Go/No-Go, reviewers:
~~~

## 30. Troubleshooting: Messages "Not Running on Time"

| Symptom | Possible cause | Verification step |
|---|---|---|
| RocketMQ timer runs **immediately** | Past timestamp or outside window | Check producer range validator, topic type, ms vs. s |
| RocketMQ delayed publish rejected | Topic is not `Delay` or missing ACL/quota | Verify topic `MessageType` and producer logs |
| Past `dueAt` yet consumer receives nothing | Broker `Ready` backlog or consumer outage/lag | Check Message Trace and consumer-group lag |
| RocketMQ message invisible before `dueAt` | Sitting in scheduled storage (expected) | Check preset delivery timestamp in traces |
| Cannot cancel sent RocketMQ message | Broker lacks revocation API | Rely on `generation` checks + RDS job state |
| SMQ message invisible | `DelaySeconds` remaining or checked out (`Invisible`) | Check queue delay, `NumberOfMessagesDelayed`, visibility |
| SMQ `DelaySeconds=0` still delays | Positive queue-level `DelaySeconds` overrides 0/omitted | Review queue defaults and priority rules |
| SMQ runs job twice | Visibility expired before worker finished | Check `ReceiptHandle`, `ChangeMessageVisibility`, idempotency |
| RabbitMQ short TTL arrives late | TTL/DLX head-of-line blocking | Review queue ordering/TTL; move to native delay |
| RabbitMQ delayed message delivers immediately | Native `delay` exceeds instance max | Verify Cluster limits and header value |
| RabbitMQ `basic.get` observes lag | Pull hits different broker node | Switch to `basic.consume` push mode |
| EventBridge cron fires at wrong hour | UTC vs. local timezone or 5/6-field confusion | Inspect cron timezone and emitted timestamps |
| FC timer runs duplicate/overlapping jobs | Runtime exceeds interval, retries, or alias overlap | Add `runId`/lease and pin aliases |
| CloudFlow `Wait` rejected as invalid | Exceeded Standard/Express `Seconds` limit | Check `Wait.Seconds` and workflow mode |
| "Paid order got expired anyway" | Blind timeout consumer or webhook race | Check DB status/`paidAt` and reconciliation state |
| Orders never expire | Outbox stuck, MQ expired, consumer stopped | Inspect outbox age and overdue reconciler |
| Resend sends duplicate emails | Missing idempotency key/ledger | Verify unique effect keys and provider logs |
| DLQ grows continuously | Poison payload, schema mismatch, DB outage | Check error codes and payload `schemaVersion` |
| Retry storm sparks 429s | Consumer concurrency exceeds downstream cap | Add rate caps, jitter, and circuit breakers |
| Every 09:00 job lags badly | Synchronized thundering herd | Stagger with jitter (where legal) and right-size capacity |
| Messages vanish after retention | Queue/broker expiry | Verify retention, DLQs, and DB schedule recovery |
| Unexplained cost spike | Retry loops, double crons, unindexed scans, log volume | Inspect delivery attempts, FC invocations, and billing |
| Spoofed webhook/timer action | Unauthenticated producer or public webhook | Enforce RAM, VPC, request signatures, and nonces |
| Lost jobs after region outage | Lacked durable schedule DB or RTO plan | Check DB snapshots, outbox, regional failover runbook |
| Deploy breaks older timers | Inflight v1 events rejected by v2 parser | Restore backward-compatible parsing |

### 30.1. Fast Timestamp-Based Triage Procedure

1. Look up the **business task ID**, `dueAtUtc`, and current `generation` in DB.
2. Check **producer request, broker ACK, and publish outcome**.
3. Confirm **topic/queue type, delay value, max window, timezone, and ms vs. s units**.
4. Locate whether the message sits in **`Scheduled`, `Ready`, `Inflight`, `RetryWait`, or `DLQ`**.
5. Measure **`t_ready`, `t_delivery`, `t_started`, and `t_completed`** from traces.
6. Inspect **consumer lag, concurrency, error logs, and downstream rate limits**.
7. If stale or canceled, confirm no-op was the **intended business outcome**, not a broker bug.
8. Sweep **un-dispatched due outbox rows** and run approved reconciliation.
9. Check security/PII logs and audit trails for any replays.
10. Document timeline, root cause, data impact, compensations, cost, and regression tests.

## 31. Misconceptions to Eliminate

| Misconception | Reality |
|---|---|
| "Delayed messages execute to the exact millisecond." | Timestamp precision differs from end-to-end consumption latency behind queues/lag. |
| "`Ready` means the business work is finished." | Consumers must still pull, commit DB state, and ACK. |
| "Any RocketMQ 5.x topic supports scheduled delivery." | Topic must be `MessageType=Delay`. |
| "Every RocketMQ edition supports 40 days." | Standard/Serverless Pro cap at 7 days; Pro/Platinum non-serverless allow 40 days (2026). |
| "Out-of-range RocketMQ timestamps reject safely." | Docs warn out-of-window or past timestamps can deliver **immediately**. |
| "Sent RocketMQ delayed messages can be canceled." | Revocation is unsupported; use generation and state checks. |
| "SMQ 7-day delay guarantees another 7 days of retention afterward." | Retention and delay follow separate expiry rules—check bounds. |
| "SMQ `DelaySeconds=0` bypasses queue defaults." | Positive queue-level delays govern when message-level delay is 0 or omitted. |
| "SMQ visibility timeout is an initial delay." | Visibility only starts when a consumer calls `ReceiveMessage`. |
| "Alibaba Cloud RabbitMQ requires manually installing delay plugins." | Managed ApsaraMQ RabbitMQ supports native and compatible delays in 2026. |
| "RabbitMQ TTL/DLX schedules mixed delays accurately." | Head-of-line blocking delays shorter TTLs behind longer ones. |
| "RabbitMQ needs no max-delay validation." | Values above instance max can deliver immediately. |
| "EventBridge fixed-period triggers create per-order schedules." | Triggers emit periodic events; per-order timers require a DB job table. |
| "FC time triggers default to `09:00 Vietnam` automatically." | UTC is default; convert or configure timezone explicitly. |
| "FC async delay handles 2-day schedules." | `x-fc-async-delay` is limited to `(0, 3600)` seconds per docs. |
| "CloudFlow Standard `Wait` holds 90 days." | `Wait` caps at 1–300 s (Standard) and 1–20 s (Express). |
| "Broker retry is best for 30-minute payment waits." | Business timers use delayed scheduling; retries handle failures. |
| "Unique MQ message IDs stop double payments." | Business idempotency keys and ledger/provider controls are mandatory. |
| "DB insert followed by MQ send is atomic." | Exposes a dual-write gap; use a transactional outbox. |
| "Consumer ACK before DB commit is fast and safe." | Crashing after ACK causes silent business data loss. |
| "Producer ACK timeout guarantees the broker never stored it." | Broker may have persisted it; retry safely with dedupe. |
| "Once paid, payment/timeout races don't matter." | Check authoritative state and callback cutoffs explicitly. |
| "Rescheduling only needs sending a new delayed message." | Stale timer still fires; enforce `generation` fencing. |
| "More workers deliver 1M emails in 1 second." | Downstream provider throughput limits dictate minimum duration. |
| "DLQs retain messages forever." | Retention/configs vary; monitor and build recovery workflows. |
| "Deploying a duplicate cron adds free HA." | Causes double runs without single-leader leases. |
| "Stopping consumers deletes pending future jobs." | Messages stay `Scheduled`/`Ready` and run once consumers restart. |
| "MQ delivery success metrics prove business completion." | Track DB business state and end-to-end completion SLOs. |

## 32. Self-Assessment Questions

1. How does delayed delivery differ from retry backoff and recurring cron?
2. How do `t_due`, `t_started`, and `t_completed` relate?
3. Why doesn't millisecond broker precision guarantee 1 ms business execution?
4. Which RocketMQ 5.x topic type accepts scheduled messages?
5. What are RocketMQ Standard vs. Pro/Platinum max delays per October 2026 docs?
6. What happens if RocketMQ `deliveryTimestamp` exceeds the window?
7. Why can't RocketMQ cancel sent delayed messages, and how do consumers handle cancellations?
8. Why can SMQ `DelaySeconds=0` still experience a delay?
9. Contrast SMQ `Delayed`, `Visible`, `Invisible`, and `Deleted`.
10. Why does an overly short visibility timeout cause concurrent duplicate runs?
11. How does RabbitMQ's native `delay` header differ from plugin-style `x-delay`?
12. Why does RabbitMQ TTL/DLX exhibit head-of-line blocking?
13. Why prefer `basic.consume` over `basic.get` for RabbitMQ native delayed messages?
14. How many fields does EventBridge cron take, and what is its default timezone?
15. What UTC cron expression fires an FC time trigger at 09:00 Vietnam time?
16. What range of seconds does FC `x-fc-async-delay` allow?
17. What are the pause limits on CloudFlow Standard vs. Express `Wait` states?
18. Why shouldn't a 90-day reminder go straight into RocketMQ's 7/40-day window?
19. How does a transactional outbox resolve DB commit vs. broker publish races?
20. Why can an outbox still publish duplicate messages?
21. How does the system recover safely when a consumer crashes after DB commit before ACK?
22. Why must `OrderTimeoutCheck` inspect live DB state before expiring an order?
23. When a successful payment webhook arrives late, what state-machine rule is needed?
24. How do `generation` tokens neutralize obsolete timers after rescheduling?
25. Why is MQ `messageId` inadequate as a business idempotency key?
26. What metadata belongs in a DLQ, and why never bulk-replay blindly?
27. If 1M messages come due in 1 second ahead of a 5,000/s downstream API, what is the minimum processing time?
28. When 5-minute jitter is permitted, how does it tame burst peaks?
29. A 5-minute cron takes 8 minutes to run—how do you prevent overlap hazards?
30. How do DST transitions cause skipped or double runs in local-time schedules?
31. Which metrics validate true deadline SLOs rather than mere broker delivery?
32. When a RocketMQ topic returns `TOO_MANY_REQUESTS`, which quotas and metrics should you inspect?
33. List at least six cost components of a delayed-messaging architecture.
34. How do outboxes and DB reconcilers safeguard RPO during a regional outage?
35. When is RabbitMQ native delay preferable to TTL/DLX?
36. Should a system rely purely on broker retention to hold 180-day obligations?
37. Why keep payloads stripped down to `orderId`/`generation`/`dueAt` instead of full customer details?
38. A user revokes marketing consent while a reminder waits in the broker—what must the consumer do?
39. What is missing from a design claiming "scheduled tasks get exactly-once because MQ has ACKs"?
40. What Go/No-Go evidence is mandatory prior to production deployment?

## 33. Official Alibaba Cloud Documentation

All links below were checked against documentation through **2026-11-29**. Before production rollout, re-verify **region, edition, topic/queue settings, feature availability, SDK versions, and billing SKUs** for your account. These documents **do not guarantee exact business completion timestamps**.

1. [ApsaraMQ RocketMQ 5.x — Scheduled and delayed messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/scheduled-and-delayed-messages): Delay topic, millisecond timestamps, 7/40-day caps, out-of-window immediate delivery, cancellation limits (2026-10-10).
2. [RocketMQ 5.x — Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries): Push vs. SimpleConsumer, retry policies, and `InvisibleDuration` (2026-06).
3. [RocketMQ 5.x — Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages): Normal/FIFO dead-letter topics; no Delay/Transaction or source-topic targets.
4. [RocketMQ 5.x — Message traces](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces): scheduled `dueAt` and actual delivery/consume timelines.
5. [RocketMQ 5.x — Message sending retry and throttling](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sending-retry-and-throttling): producer retries, broker flow control, errors 530/215.
6. [RocketMQ 5.x — SLA and idempotency best practices](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/use-cases/best-practices-for-cloud-message-queue-rocketmq-5-x-based-on-sla): uncertain resends and business keys.
7. [RocketMQ 5.x — Usage limits](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/usage-limits): message types, quotas, retries.
8. [SMQ/MNS — Delayed messages](https://www.alibabacloud.com/help/en/mns/developer-reference/delayed-messages): `DelaySeconds` 0–604,800, overrides, lifecycle, monitoring.
9. [SMQ/MNS — Message visibility](https://www.alibabacloud.com/help/en/mns/developer-reference/visible-messages): visibility timeout post-`ReceiveMessage`.
10. [SMQ/MNS — Change message visibility](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility): extending invisibility via `ReceiptHandle`.
11. [SMQ/MNS — Queue model limits](https://www.alibabacloud.com/help/en/mns/product-overview/limits): retention, message sizes, batching, long polling.
12. [SMQ/MNS — Message trace](https://www.alibabacloud.com/help/en/mns/user-guide/message-track): `dueAt`/delivery state and consumption sessions.
13. [SMQ/MNS — Delayed message count](https://www.alibabacloud.com/help/en/mns/support/what-do-the-message-count-number-of-active-messages-and-number-of-delayed-messages-indicate): visible and delayed backlog metrics.
14. [RabbitMQ — Delayed messages](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/delayed-messages): native delays, `x-delay`, TTL/DLX, head-of-line blocking (2026-03).
15. [RabbitMQ — Message TTL](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/message-ttl): queue/message TTL interaction with delays.
16. [RabbitMQ — Dead-letter exchange](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/dead-letter-exchange): DLX routing, retries, loop guards (2026-09).
17. [RabbitMQ — FAQ](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/support/rabbitmq-faq): retention, TTL, purging, prefetch (2026-10).
18. [EventBridge — Time-triggered custom event source](https://www.alibabacloud.com/help/en/eventbridge/user-guide/create-a-custom-event-source-of-the-time-trigger-type): fixed period, 6-field cron/timezone (2026-07).
19. [EventBridge — Manage event rules](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-event-rules): patterns, target routing, max 5 same-region targets.
20. [EventBridge — Retry and DLQ policies](https://www.alibabacloud.com/help/en/eventbridge/retry-policies-and-dead-letter-queues): event delivery retries and dead-letter targets.
21. [Function Compute — Time triggers](https://www.alibabacloud.com/help/en/functioncompute/time-triggers): interval/custom/cron, UTC default, `CRON_TZ` (2026-03).
22. [Function Compute — Async invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation): header `x-fc-async-delay`, retries, message lifetimes.
23. [Function Compute — Retry error handling](https://www.alibabacloud.com/help/en/functioncompute/error-handling-1-2): sync vs. async and retry billing.
24. [CloudFlow — Time-based scheduling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/timing-scheduling): recurring workflows via EventBridge (2026-09).
25. [CloudFlow — Wait state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/wait-wait): Standard 1–300 s, Express 1–20 s.
26. [CloudFlow — Workflow scheduling architecture](https://www.alibabacloud.com/help/en/serverless-workflow/latest/introduction-to-workflow-scheduling): event triggers, sync/async workflow modes.

**Conclusion:** Delayed messages are not clocks that force business tasks to finish on a millisecond boundary, and **once sent to a broker they generally cannot be revoked**. Reliable time-based execution on Alibaba Cloud comes from picking the **right primitive—per-entity delayed messages, recurring crons, or brief workflow waits—while mastering scheduling windows, UTC/timezones, retention, and retries**, keeping **deadlines and generations inside an authoritative DB**, and combining **transactional outboxes, conditional transitions, idempotency, reconciliation + DLQs**, deadline-to-completion p99 monitoring, and burst/TCO planning. The real goal is **consistent, recoverable business state**, not merely delivering a message to a consumer.
