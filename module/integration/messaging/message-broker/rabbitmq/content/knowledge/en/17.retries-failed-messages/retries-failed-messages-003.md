# Retrying via Queues with TTL and DLX in RabbitMQ

## 1. Problem: Handling Transient Errors Without Creating a Hot Loop

In an asynchronous messaging system, publishers send messages through an **exchange**, RabbitMQ routes them to a **queue** via bindings/routing keys, and Java/Spring AMQP consumers read and process tasks. Not every processing attempt succeeds: the database might time out, the payment service might return `503`, the inventory API might be temporarily overloaded, or a record might not yet satisfy processing preconditions.

An uncontrolled way to handle errors:

```java
// ANTI-PATTERN: repeated errors with no pause in between.
channel.basicNack(deliveryTag, false, true);
```

With `requeue=true`, RabbitMQ can immediately redeliver the message. If downstream is still failing, the same message cycles many times per second, driving up CPU, network, database requests, logs, and `redelivered` flags. Multiple consumers retrying simultaneously worsen the downstream incident.

A classic pattern is **retrying through a waiting queue with TTL and a dead-letter exchange (DLX)**:

```text
Business queue
   │ consumer hits transient error, basic.nack(requeue=false)
   ▼
Dead-letter exchange → Retry wait queue (TTL=5s)
                           │ message expires after wait period
                           ▼
                        DLX back to business exchange
                           │
                           ▼
                      Business queue → consumer retries
```

The message does not stay continuously `Unacked` on a sleeping consumer. During the wait, it sits in a broker-managed **retry queue**. For permanent errors or once the retry budget is exceeded, it must move to a **terminal DLQ/parking queue** for investigation rather than cycling indefinitely.

### Learning Objectives

After this lesson, you can:

1. Distinguish **immediate requeue**, **dead-letter**, **delayed retry**, **terminal DLQ**, and **business reconciliation**.
2. Fully declare exchanges, queues, bindings, `x-message-ttl`, `x-dead-letter-exchange`, and `x-dead-letter-routing-key`.
3. Understand the difference between `basic.nack(requeue=false)`, `basic.nack(requeue=true)`, and `basic.ack`, as well as message ownership when moving from a source queue to a retry queue.
4. Design a **finite retry budget**, classify transient vs. permanent errors, apply backoff and idempotency, and handle `UNKNOWN` scenarios.
5. Practice using RabbitMQ Java Client and Spring AMQP, observing `x-death`, TTL, returns/confirms, and queue states.
6. Recognize limitations: **head-of-line blocking**, message loss when DLX is unsafe, ordering shifts, RAM/disk pressure, queue migration, and security permissions.

This lesson belongs to the **Retries and Failed Messages** chapter of the RabbitMQ module, framed around Java/Spring AMQP applications with publisher confirms, consumer acknowledgements, quorum queues, load limiting, and cluster operations. Examples are designed for a **dedicated lab**, never modifying production queues directly.

## 2. Retry Is More Than "Reading the Message Again"

### 2.1. Five Distinct Actions

| Action | Illustrative Operation | Consequence |
|---|---|---|
| **ACK on success** | `basicAck(tag, false)` | Broker considers delivery complete; will not retry that instance |
| **Immediate requeue** | `basicNack(tag, false, true)` | Message is returned so broker can redeliver immediately |
| **Dead-letter on reject** | `basicNack(tag, false, false)` | Message leaves source queue via DLX if configured; if no valid DLX, may be lost |
| **Controlled republish** | Publish a message to retry/parking exchange then ACK source after confirm | Allows custom attempt metadata/routing; must handle publish ACK/return and crash windows |
| **Terminal park** | Send/route message to DLQ and halt auto-retries | Preserves evidence and opens investigation/replay flow; does not mean business succeeded |

In the **broker-managed DLX** model of this lesson, `basicNack(tag, false, false)` moves the message from the **main queue** into the **retry wait queue** via a DLX. After TTL expires, the retry wait queue dead-letters the message back to the main exchange. This only works when the topology is declared accurately; `nack` itself does not inherently mean "wait 5 seconds".

### 2.2. Classify Errors Before Retrying

| Error Example | Typical Classification | Recommended Action |
|---|---|---|
| DB timeout, short-lived connection pool saturation | Recoverable | Delayed retry, backoff, attempt limit |
| External API returns `429` with `Retry-After` | Temporary rate limit | Honor deadline/rate limit, do not blindly raise concurrency |
| API returns `503`, circuit breaker open | Transient | Wait before retrying, monitor provider status |
| JSON missing required field, unsupported schema | Permanent unless data fixed | Terminal DLQ immediately; no infinite retry |
| Invalid signature/token, unauthorized tenant | Permanent/security violation | Controlled reject/park; do not log secrets |
| Order not yet created when payment event arrives | Possible dependency gap | Wait/reconcile by orderId/version; no hot requeue |
| Payment provider timeout after possible charge | **Unknown outcome** | Query by business idempotency key; no blind charge |
| Operation past business deadline | Expired value | Mark expired/cancelled per contract; do not retry with new TTL |

HTTP codes alone cannot decide every case; an **error taxonomy** and business invariants are required. For instance, a `404` for a newly created record may be transient due to eventual consistency, whereas a `404` for a permanently deleted entity should not be retried.

### 2.3. Retries Must Have Stop Conditions

Each message type should define:

- `maxAttempts`: total **consumer processing attempts**, including the first.
- `maxElapsedTime` or `deadline`: time limit from business creation, never reset per DLX round.
- `backoff` and optionally **jitter** to prevent masses of messages returning simultaneously.
- `terminal action`: parking, manual review, compensating action, or cancellation per business contract.
- `idempotency key`: unchanged across retries and redeliveries.

For example, a warehouse intake command gets **3 attempts total**: attempt 1 fails → wait 5s; attempt 2 fails → wait 5s; attempt 3 fails → terminal DLQ. Never set `maxAttempts=3` and still let it loop endlessly just because `basic.nack(requeue=false)` keeps getting called after the third attempt.

## 3. Complete Forward and Return Diagram for TTL + DLX

### 3.1. Lab Topology: Fixed-TTL Retry Queue

```mermaid
flowchart TD
    P["Publisher / Outbox"] -->|"work.run"| MAINX{"lab.retry.main.x<br/>direct"}
    MAINX --> MAIN[("lab.retry.work.q<br/>main queue")]
    MAIN -->|"basic.deliver"| C["Business consumer<br/>manual ACK"]
    C -->|"Commit succeeded"| ACK["basic.ack"]
    C -->|"Transient error: nack(false,false)"| RETRYX{"lab.retry.wait.x<br/>DLX of main"}
    RETRYX -->|"wait.5s"| WAIT[("lab.retry.wait.5s.q<br/>message-ttl=5000")]
    WAIT -->|"expired → DLX"| MAINX
    C -->|"Budget exhausted / permanent<br/>confirm park then ACK"| PARKX{"lab.retry.failed.x"}
    PARKX -->|"failed"| DLQ[("lab.retry.failed.q<br/>terminal DLQ")]
```

Wiring parameters:

| Component | Lab Name | Key Configuration |
|---|---|---|
| Source exchange | `lab.retry.main.x` | `direct`, routing key `work.run` |
| Work queue | `lab.retry.work.q` | Durable; DLX = `lab.retry.wait.x`, dead-letter key = `wait.5s` |
| Retry exchange | `lab.retry.wait.x` | `direct`; binds `wait.5s` to retry wait queue |
| Wait queue | `lab.retry.wait.5s.q` | `x-message-ttl=5000`; DLX = `lab.retry.main.x`, key = `work.run` |
| Terminal exchange | `lab.retry.failed.x` | `direct`, routing key `failed` |
| Terminal queue | `lab.retry.failed.q` | Durable, **do not set short auto-TTL** if investigation is needed |

The main queue does **not** point its DLX to the terminal DLQ: in this topology, every `nack(requeue=false)` from main routes into the retry wait queue. Thus **the final attempt needs a different strategy** (e.g., publisher confirmed transfer to the terminal exchange followed by source ACK). Simply NACKing again on the final attempt sends the message back to retry.

### 3.2. Journey of a Message Through Two Retries

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant M as Main queue
    participant C as Consumer
    participant W as Retry wait queue (5s)
    participant F as Terminal DLQ
    P->>M: Publish eventId=evt-501
    M->>C: Deliver attempt 1
    C-->>M: basic.nack(requeue=false)
    M->>W: Dead-letter: reason=rejected
    Note over W: Wait 5s TTL
    W->>M: Expired → DLX routes back to main
    M->>C: Deliver attempt 2, x-death has rejection history
    C-->>M: basic.nack(requeue=false)
    M->>W: Dead-letter round 2
    Note over W: Wait another 5s TTL
    W->>M: Expired → returns to main
    M->>C: Deliver attempt 3
    C->>F: Publish terminal + publisher confirm
    C-->>M: ACK source after park is confirmed
```

**Important:** The diagram illustrates ideal topology semantics and a terminal-park workflow with publisher confirms. It does **not** prove default DLX is an atomic transaction or at-least-once dead-lettering. RabbitMQ can fail to forward messages if the DLX target is missing, lacks quorum, or has an invalid route. Reliability details are analyzed later.

### 3.3. ACK and Publish Confirm Cannot Replace Each Other

On the **original publisher**, confirm ACK means the broker accepted the publish under queue/exchange semantics, not that the consumer succeeded. On the **consumer**, `basic.ack` signals delivery completion; it is not an API to "schedule a retry".

When **the consumer itself publishes** a copy to the terminal queue, two independent events occur:

1. The broker confirms the **terminal publish** was routed/accepted.
2. The consumer ACKs the **source delivery** after the durable handoff finishes.

A connection drop in between can produce **two copies** (one in terminal, one redelivered at source). Hence a stable business `eventId` and dedup/idempotency are required; never promise end-to-end exactly-once from confirms + ACK alone.

## 4. RabbitMQ Mechanisms Behind the Retry Loop

### 4.1. `basic.nack(requeue=false)`: Triggering Dead-Lettering

In AMQP 0-9-1, when the consumer calls:

```java
channel.basicNack(deliveryTag, false, false);
```

RabbitMQ removes the delivery from the source queue via negative acknowledgement. **If the source queue has a DLX**, the broker republishes the message to the DLX. If the DLX/binding is invalid or the dead-letter target is unavailable, the message **may be lost** depending on queue type/dead-letter strategy.

Conversely:

```java
channel.basicNack(deliveryTag, false, true);
```

means **requeue**—it does not trigger DLX because `requeue=true` skips reject-for-dead-letter. The broker can redeliver rapidly, causing a hot loop; to wait 5 seconds in this topology, you must take the `requeue=false` branch to reach the wait queue.

### 4.2. `x-message-ttl` on the Wait Queue Is a Relative Timer

```java
channel.queueDeclare(
    "lab.retry.wait.5s.q",
    true, false, false,
    java.util.Map.of(
        "x-message-ttl", 5_000,
        "x-dead-letter-exchange", "lab.retry.main.x",
        "x-dead-letter-routing-key", "work.run"
    )
);
```

This queue has no consumer. Once a message sits in the queue longer than 5,000 ms, it is no longer deliverable; the broker marks it **expired** and dead-letters it back to the main exchange using routing key `work.run`.

**Do not treat TTL=5,000 ms as an exact 5,000 ms SLA.** RabbitMQ does not guarantee the message will appear in the main queue at millisecond 5,000: cleanup/dead-lettering can lag. For absolute deadlines like OTPs, always check an application-level `expiresAt`.

### 4.3. Two DLXs in One Loop Need Not Be the Same Exchange

- **Main queue DLX** runs on consumer reject: `main queue → lab.retry.wait.x → wait queue`.
- **Wait queue DLX** runs on message expiration: `wait queue → lab.retry.main.x → main queue`.

Both are **normal exchanges** requiring explicit declaration and bindings. RabbitMQ does not create a "default DLQ" merely when TTL is enabled, nor does `dead-letter-exchange` know whether a queue is for retry or parking.

### 4.4. `x-death`: Tracking Broker Dead-Letter History

After one round, RabbitMQ may populate the AMQP 0-9-1 header:

```text
x-death:
  {queue: "lab.retry.work.q", reason: rejected, count: 1, ...}
  {queue: "lab.retry.wait.5s.q", reason: expired, count: 1, ...}
```

After the second round, the broker compacts history by **(queue, reason) pair**, incrementing `count` rather than adding a new entry per trip. On the first arrival at the main queue, `x-death` may not exist yet.

A consumer can inspect the **`rejected` count from the main queue** to determine the next attempt, but understand this is **not** a complete business attempt ledger:

- A publisher might republish a new message or an operator might replay it, altering or erasing `x-death` history.
- Deliveries can fail via crash/connection loss and requeue without DLX rejection.
- Queue renames/migrations or consumer retry strategy changes give the same operation different histories.
- `x-death` does not tell you how many times the payment provider actually charged.

**In production, a business operation ID + durable retry budget** is the auditable source of truth when money is involved; `x-death` serves diagnostics and local control within a controlled DLX workflow.

### 4.5. Per-Message `expiration` May Be Stripped on Dead-Letter

RabbitMQ can record `x-death.original-expiration` and remove the original `expiration` property upon dead-lettering so the message does not re-expire in every downstream queue. Thus, in a **queue-level `x-message-ttl`** retry loop, each time a message **enters a wait queue** it receives that wait queue's TTL.

Do not infer from `expiration=null` in the terminal DLQ that the message never had a TTL before. Moreover, passing through a DLX **does not restore a business deadline**—carry `expiresAt` in a separate payload/header field when required by the domain.

## 5. Choosing Wait Times: Fixed, Increasing, and Deadlines

### 5.1. Single Fixed-TTL Retry Queue

The minimal topology applies `x-message-ttl=5000` to all messages in `wait.5s.q`. Every rejection waits **roughly at least the queue's TTL**, and potentially longer due to broker scheduling/backlog.

Pros:

- Easy to declare and observe (`Ready`, `x-death`, `expired`, routing).
- Decouples the consumer from `Thread.sleep(5000)` while holding an `Unacked` delivery.
- Works across many RabbitMQ AMQP 0-9-1 versions without delay plugins.

Limitations:

- Does not automatically increase backoff across attempts.
- No built-in `maxAttempts`: repeated rejections loop infinitely.
- Does not preserve processing order once a message leaves and re-enters queues.
- The DLX path can drop messages if the target rejects and the strategy lacks guarantees.
- Queues still consume memory/disk during error spikes; TTL does not make storage free.

### 5.2. Backoff Using TTL Buckets

When increasing delays are needed, create a **finite set of wait queues**:

```text
Attempt 1 fail  → retry.5s.q  (TTL=5,000 ms)
Attempt 2 fail  → retry.30s.q (TTL=30,000 ms)
Attempt 3 fail  → retry.2m.q  (TTL=120,000 ms)
Attempt 4 fail  → terminal.failed.q
```

Each wait queue has its own `x-message-ttl` and a **DLX back to the business exchange**. The consumer or a retry dispatcher chooses **which bucket** to use next. When the main queue has a single static `x-dead-letter-routing-key`, it **cannot dynamically** choose buckets by attempt; dynamic routing requires controlled republishing, appropriate policy/plugin routing, or another architecture.

Never create millions of queues per event/delay. Queue metadata, monitoring, queue leaders, and replication carry operational overhead, especially for quorum queues. A bounded set of 3–5 buckets is far more manageable than a queue per message, sized according to real SLAs.

### 5.3. Why Per-Message TTL in One Retry Queue Skews Delays

Suppose a single wait queue receives:

```text
Head  → A: expiration="120000" (2 minutes)
        B: expiration="5000"   (5 seconds)
Tail  → C: expiration="30000"  (30 seconds)
```

B logically **expires** after 5 seconds yet may not be dead-lettered by RabbitMQ immediately because A sits at the **head of the queue**. RabbitMQ does not guarantee scanning all expired messages across arbitrary queue positions on exact deadlines; per-message TTL suffers from **head-of-line blocking**.

Fixed queue-level TTL per bucket mitigates this surprise because messages in the same queue share the same relative wait; still, the broker is not a millisecond-accurate scheduler.

**Do not use a mixed per-message TTL queue as a strict-deadline scheduler** if the business demands exact delays. A durable scheduler with `next_attempt_at`, or a delayed-delivery feature supported by your RabbitMQ version, fits better.

### 5.4. Backoff and Jitter Must Be Explicitly Designed

An illustrative schedule for a temporarily overloaded API:

| Attempt # | When Attempt Fails | Proposed Wait | Next Attempt |
|---:|---|---:|---|
| 1 | Temporary DB/API error | 5 seconds | 2 |
| 2 | Still failing | 30 seconds | 3 |
| 3 | Still failing | 2 minutes | 4 |
| 4 | Still failing | No auto-retry | Terminal parking |

When computing backoff at the application tier:

\[
d_n = \min(d_{max}, d_{base} \times 2^{n-1}).
\]

When many messages fail simultaneously (e.g., provider outage), add bounded jitter and a **bounded dispatcher** to avoid a synchronized retry storm. A fixed-TTL queue has no built-in jitter; per-message jitter requires accepting per-message TTL trade-offs or using another scheduler.

### 5.5. Total Deadline Differs from Inter-Attempt Delay

A message spends time in several places:

```text
Outbox before publish
  + Ready in main queue
  + consumer processing time
  + Retry wait queue
  + Next Ready wait
  + retry processing time
```

If `maxElapsedTime=2 minutes` from business operation creation, the consumer must verify the **absolute deadline** (e.g., `businessExpiresAt`) before executing side effects. Dead-lettering for 5 seconds per loop and treating the TTL queue as a total clock misses time spent in the outbox, main queue, or consumer downtime.

## 6. ACK Signals, Queue TTL, and DLX in One Processing Cycle

### 6.1. From Main Queue to Retry Queue

On a transient error, the main consumer calls:

```java
channel.basicNack(deliveryTag, false, false);
```

Note the two boolean arguments:

- `multiple=false`: affects **this delivery only**; does not NACK earlier deliveries on the channel.
- `requeue=false`: requests **reject/dead-letter** rather than returning directly to the main queue.

If the main queue declares `x-dead-letter-exchange=lab.retry.wait.x`, the broker republishes the message to the wait exchange, which routes via `wait.5s` into the TTL queue.

**RabbitMQ does not send a publisher confirm back to the consumer confirming dead-letter success in standard setups.** Calling `basicNack` is not proof that the retry/terminal target stored the message. If the DLX is missing, misrouted, or the target is unavailable, messages can be lost in transit.

### 6.2. From Retry Wait Queue Back to Main

The wait queue has no consumers:

```text
RabbitMQ accepts message into retry wait queue
   → TTL clock runs on this queue
   → expired (when processing conditions trigger)
   → dead-letters to lab.retry.main.x with work.run
   → main queue receives a new message copy for redelivery
```

**Never attach a consumer to the retry wait queue** if its purpose is delay-by-expiration. If someone subscribes and ACKs messages before expiration, they vanish mid-wait and **never return to main**.

### 6.3. When Both Main and Wait Are Durable Queues

`durable=true` protects **queue declarations** across broker restarts; `deliveryMode=2` marks messages persistent in AMQP 0-9-1 and pairs with durable queues. However, durability **does not guarantee** every dead-letter republish succeeds. Quorum queue replication also does not replace checking dead-letter safety, proper DLX routing, and target health.

For high-value data, evaluate **quorum queues + at-least-once dead-lettering** where supported/properly configured, or **application-managed republishing with publisher confirms followed by source ACK** (still needing idempotency). Both involve trade-offs in cost and recovery semantics.

### 6.4. Why Retries Do Not Preserve Business Event Order

Suppose the main queue holds:

```text
M1 = OrderCreated(orderId=ORD-501, version=1)
M2 = OrderPaid(orderId=ORD-501, version=2)
```

M1 fails and moves to the 30-second wait queue. M2 is processed by another consumer while M1 waits. When M1 returns to the main queue, it arrives **after** M2 has already been ACKed.

Therefore:

- If per-`orderId` ordering is required, use **`aggregateVersion` + DB guards** and a wait/reconcile strategy for missing keys.
- With multiple consumer threads/instances, `prefetch=1` per consumer **does not** yield global ordering.
- For side effects, use inbox/idempotency to prevent duplication from publisher retries or consumer redeliveries.

### 6.5. When Should You Not Use TTL+DLX?

- Need **retry at an exact timestamp** rather than an approximate delay.
- Need **strict priority/ordering** where newer events must never overtake older ones.
- Millions of messages with widely varying delays, where per-message TTL queues risk head-of-line blocking.
- High safety requirements where the deployment lacks at-least-once dead-lettering and message loss is unacceptable.
- Hard-to-make-idempotent external side effects where "just try again" risks double charging.

In those cases, consider a durable scheduler, outbox/attempt table, provider status queries, or quorum native delayed retry if your broker version supports it.

## 7. RabbitMQ 4.3+ Has Native Delayed Retry for Quorum Queues

Starting in **RabbitMQ 4.3**, quorum queues offer **delayed retry** with linear backoff when messages are returned to the queue, differing from the **DLX + TTL loop** in this lesson. RabbitMQ 4.4 also supports delaying deliveries to a timestamp via `x-opt-delivery-time` for quorum queues. Consult [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) for your running version.

Example policy specifically for quorum queues (on supported RabbitMQ versions):

```bash
rabbitmqctl set_policy lab-qq-delayed-retry '^lab[.]critical[.]' \
  '{"delayed-retry-type":"all","delayed-retry-min":1000,"delayed-retry-max":30000}' \
  --priority 10 --apply-to quorum_queues
```

The native feature:

- Keeps messages inside quorum queue delivery mechanics instead of dead-lettering through a wait queue merely to pause.
- Provides linear backoff driven by `delivery-count` mechanisms and retry type configuration.
- Avoids several risks and overheads of traditional dead-letter loops.
- **Does not make retries exactly-once**, nor replace idempotency, business deadlines, and terminal failure policies.

To choose between native retry and TTL+DLX, first check your **RabbitMQ version, queue type, policies, client protocol, and corresponding caveats**. Do not apply `delayed-retry-type` to classic queues or older RabbitMQ releases expecting the broker to understand it. The command above is a **reference example**, not something to run blindly on a live cluster.

Official documentation: [RabbitMQ Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) and [Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx).

## 8. Declaring Java Client Topology: DLX Loop with a Separate Terminal Queue

Examples use **RabbitMQ Java Client 5.x, Java 17+**. Provide `RABBITMQ_URI` via environment/secrets, e.g., on a lab vhost. Never hardcode real usernames/passwords in code or logs.

### 8.1. Create Exchanges Before Queues

```java
import com.rabbitmq.client.BuiltinExchangeType;
import java.util.Map;

channel.exchangeDeclare(
    "lab.retry.main.x", BuiltinExchangeType.DIRECT, true
);
channel.exchangeDeclare(
    "lab.retry.wait.x", BuiltinExchangeType.DIRECT, true
);
channel.exchangeDeclare(
    "lab.retry.failed.x", BuiltinExchangeType.DIRECT, true
);
```

Then declare the main queue with its DLX pointing **out to the retry exchange**:

```java
channel.queueDeclare(
    "lab.retry.work.q", true, false, false,
    Map.of(
        "x-queue-type", "classic",
        "x-dead-letter-exchange", "lab.retry.wait.x",
        "x-dead-letter-routing-key", "wait.5s"
    )
);
channel.queueBind(
    "lab.retry.work.q", "lab.retry.main.x", "work.run"
);
```

The retry wait queue has `x-message-ttl` and a DLX pointing **back to the main exchange**:

```java
channel.queueDeclare(
    "lab.retry.wait.5s.q", true, false, false,
    Map.of(
        "x-queue-type", "classic",
        "x-message-ttl", 5_000,
        "x-dead-letter-exchange", "lab.retry.main.x",
        "x-dead-letter-routing-key", "work.run"
    )
);
channel.queueBind(
    "lab.retry.wait.5s.q",
    "lab.retry.wait.x",
    "wait.5s"
);
```

Finally, create the **terminal DLQ**, with no DLX returning to main:

```java
channel.queueDeclare(
    "lab.retry.failed.q", true, false, false,
    Map.of("x-queue-type", "classic")
);
channel.queueBind(
    "lab.retry.failed.q", "lab.retry.failed.x", "failed"
);
```

These snippets are **topology fragments sharing an open channel**, not standalone programs without a `channel` and connection factory. The complete lab in section 10 combines these steps into a runnable program with assertions.

### 8.2. Why Not Declare `x-message-ttl` on the Main Queue?

Setting a short TTL on the main queue can cause messages to expire **before consumers can process them** during a backlog, dead-lettering them as `expired`. That is completely different from **retrying after a consumer's transient failure** and can cause lost work.

In this example:

- The main queue **has no retry-wait TTL**; if business retention is needed, that is a separate decision.
- The retry queue has a **5-second** TTL, holding messages only after the main consumer rejects them.
- The terminal DLQ has no short TTL so investigation/replay remains possible; DLQ retention must be explicitly managed.

### 8.3. Adjusting Topology with Policies in Real Environments

In RabbitMQ, optional arguments like `x-dead-letter-exchange`, `x-dead-letter-routing-key`, and `x-message-ttl` can be managed via **policies**:

```bash
# CLI example on a LAB broker/vhost with a narrow pattern.
rabbitmqctl set_policy lab-main-dlx '^lab[.]retry[.]work[.]q$' \
  '{"dead-letter-exchange":"lab.retry.wait.x","dead-letter-routing-key":"wait.5s"}' \
  --apply-to queues

rabbitmqctl set_policy lab-wait-ttl '^lab[.]retry[.]wait[.]5s[.]q$' \
  '{"message-ttl":5000,"dead-letter-exchange":"lab.retry.main.x","dead-letter-routing-key":"work.run"}' \
  --apply-to queues
```

**These are alternatives to hardcoded `x-` arguments, not commands to run simultaneously expecting policies to override queue arguments.** Queue arguments declared directly take precedence over user policies for the same property; operator policies follow separate rules. If a queue already exists with different arguments, `queueDeclare` throws `PRECONDITION_FAILED` and closes the channel. Use explicit migrations/provisioning—never delete a production queue as a quick fix.

In production, prefer policies when SREs need to adjust TTL/DLX without redeclaring queues; restrict policy modification to audited operator roles, scope regexes tightly per vhost, and separate queue types/versions.

## 9. Managing Attempt Counts and Terminal Decisions

### 9.1. Standardized Attempt Definition

Suppose `MAX_ATTEMPTS=3`:

```text
First consumer processing  : attemptNo=1, x-death rejected(main)=0
After 1st reject + wait    : attemptNo=2, x-death rejected(main)=1
After 2nd reject + wait    : attemptNo=3, x-death rejected(main)=2
Attempt 3 still fails      : terminal park, do not enter wait again
```

Distinguish carefully:

- `rejected` on the **main queue**: broker dead-lettered the message from main due to consumer negative ack without requeue.
- `expired` on the **retry wait queue**: broker dead-lettered the message back to main upon TTL expiration.
- `delivery_limit` on **quorum queues**: a distinct mechanism depending on queue type and config.

Never blindly sum `x-death.count` across all entries. One retry cycle creates **two dead-letter events** yet represents only **one consumer retry**; adding `rejected+expired` double-counts.

### 9.2. Safe Helper to Read `x-death` by Queue and Reason

Java 17 example reading RabbitMQ AMQP 0-9-1 metadata:

```java
import com.rabbitmq.client.AMQP;
import java.util.List;
import java.util.Map;

static int rejectedCount(
    AMQP.BasicProperties props, String mainQueue
) {
    Map<String, Object> headers = props.getHeaders();
    if (headers == null) return 0;

    Object value = headers.get("x-death");
    if (!(value instanceof List<?> entries)) return 0;

    for (Object obj : entries) {
        if (!(obj instanceof Map<?, ?> death)) continue;
        if (!mainQueue.equals(
                String.valueOf(death.get("queue"))
            )) continue;
        if (!"rejected".equals(
                String.valueOf(death.get("reason"))
            )) continue;

        Object rawCount = death.get("count");
        if (rawCount instanceof Number count) {
            return Math.toIntExact(count.longValue());
        }
    }
    return 0;
}
```

This helper only interprets **broker-supplied dead-letter history** in the lab workflow. Production needs schema/property controls, header size limits, and a durable attempt ledger or business operation state, especially when operators can replay or publishers republish events.

### 9.3. When Attempts Are Exhausted, Do Not NACK into the Same DLX

If the main queue's DLX points exclusively to `lab.retry.wait.x`, this code is **wrong**:

```java
if (attemptNo >= MAX_ATTEMPTS) {
    channel.basicNack(tag, false, false);
    // Still goes to WAIT QUEUE because of main's static DLX!
}
```

To route to the terminal queue upon exhaustion, use a **dedicated exit path**:

- **Application-managed terminal republish:** publish `failed` to the terminal exchange, await publisher confirm + check mandatory return, and only then ACK the source.
- **Dead-letter strategy designed for terminal:** use routing/policies/schedulers that separate message classes if matching queue semantics.
- **Built-in quorum `delivery-limit`** for certain poison-message workloads with an appropriate terminal DLX; do not equate it to business API call counts when requeue/republish behavior differs.

In the lab code, we use the first approach so publish/ACK boundaries and duplicate possibilities remain explicit.

### 9.4. Recording Final Failure Metadata

Terminal messages should carry auditable metadata:

```json
{
  "eventId": "evt-501",
  "operationId": "op-501",
  "failureCategory": "TEMPORARY_EXHAUSTED",
  "attemptNo": 3,
  "firstSeenAt": "2026-11-28T03:00:00Z",
  "traceId": "trace-501"
}
```

These are **illustrative business metadata fields**, not fields added automatically by RabbitMQ. Never log full payloads containing payment accounts, PII, or secrets. Keep event ID and business operation ID stable across retry loops; if creating a separate attempt ID for the terminal publish, use it to correlate publisher confirms, **never overwrite the business event ID**.

### 9.5. Every Handoff Has a Failure Window

Suppose the consumer receives M1 on main, publishes to terminal successfully, and crashes before ACKing main. RabbitMQ can redeliver M1 while the terminal DLQ **already holds a copy**. Practical targets are typically **at-least-once handoff + idempotent processing/parking**.

Conversely, if the consumer **ACKs main before the terminal publish is confirmed** and publishing then fails, M1 vanishes from main with nothing in terminal. That is why you must **publish and confirm before ACK**, while never pretending it is a distributed transaction.

## 10. Complete Java Client: Retry Twice Then Terminal Park

This program intentionally uses **one main consumer with prefetch 1**, one initial publisher, and a **separate channel/connection for terminal publishing** for clarity. It simulates four business events:

| Event | Lab Failure Mode | Expected Outcome |
|---|---|---|
| `evt-ok` | `OK` | Succeeds immediately, ACK |
| `evt-flaky` | `FLAKY_TWO` | Fails attempts 1 and 2, two TTL retries, succeeds on attempt 3 |
| `evt-bad` | `PERMANENT` | Permanent failure, publishes terminal then ACKs on attempt 1 |
| `evt-stuck` | `ALWAYS_FAIL` | Fails all 3 attempts, two TTL retries, then terminal |

**Note:** `simulateBusiness` does not write to a database; this exercises **message delivery paths and retry routing**. In production, replace it with controlled transactions/idempotency, business deadline checks, and real error taxonomy handling.

### 10.1. Java 17+ Program (RabbitMQ Java Client Only)

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.Delivery;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public final class TtlDlxRetryLab {
    static final String MAIN_X = "lab.retry.main.x";
    static final String MAIN_Q = "lab.retry.work.q";
    static final String WAIT_X = "lab.retry.wait.x";
    static final String WAIT_Q = "lab.retry.wait.5s.q";
    static final String FAIL_X = "lab.retry.failed.x";
    static final String FAIL_Q = "lab.retry.failed.q";

    static final String MAIN_KEY = "work.run";
    static final String WAIT_KEY = "wait.5s";
    static final String FAIL_KEY = "failed";
    static final int MAX_ATTEMPTS = 3;

    static final class PermanentFailure extends Exception {
        PermanentFailure(String message) { super(message); }
    }

    static final class TransientFailure extends Exception {
        TransientFailure(String message) { super(message); }
    }

    static void declareTopology(Channel admin) throws Exception {
        admin.exchangeDeclare(
            MAIN_X, BuiltinExchangeType.DIRECT, true
        );
        admin.exchangeDeclare(
            WAIT_X, BuiltinExchangeType.DIRECT, true
        );
        admin.exchangeDeclare(
            FAIL_X, BuiltinExchangeType.DIRECT, true
        );

        admin.queueDeclare(
            MAIN_Q, true, false, false,
            Map.of(
                "x-queue-type", "classic",
                "x-dead-letter-exchange", WAIT_X,
                "x-dead-letter-routing-key", WAIT_KEY
            )
        );
        admin.queueDeclare(
            WAIT_Q, true, false, false,
            Map.of(
                "x-queue-type", "classic",
                "x-message-ttl", 5_000,
                "x-dead-letter-exchange", MAIN_X,
                "x-dead-letter-routing-key", MAIN_KEY
            )
        );
        admin.queueDeclare(
            FAIL_Q, true, false, false,
            Map.of("x-queue-type", "classic")
        );

        admin.queueBind(MAIN_Q, MAIN_X, MAIN_KEY);
        admin.queueBind(WAIT_Q, WAIT_X, WAIT_KEY);
        admin.queueBind(FAIL_Q, FAIL_X, FAIL_KEY);
    }

    static int countRejectedFromMain(AMQP.BasicProperties p) {
        Map<String, Object> headers = p.getHeaders();
        if (headers == null) return 0;
        Object history = headers.get("x-death");
        if (!(history instanceof List<?> entries)) return 0;

        for (Object obj : entries) {
            if (!(obj instanceof Map<?, ?> m)) continue;
            if (!MAIN_Q.equals(String.valueOf(m.get("queue")))) {
                continue;
            }
            if (!"rejected".equals(
                String.valueOf(m.get("reason"))
            )) {
                continue;
            }
            Object count = m.get("count");
            if (count instanceof Number number) {
                return Math.toIntExact(number.longValue());
            }
        }
        return 0;
    }

    static void simulateBusiness(
        String mode, int attempt
    ) throws PermanentFailure, TransientFailure {
        if ("PERMANENT".equals(mode)) {
            throw new PermanentFailure(
                "Invalid schema/permission"
            );
        }
        if ("ALWAYS_FAIL".equals(mode)) {
            throw new TransientFailure("Database still timing out");
        }
        if ("FLAKY_TWO".equals(mode) && attempt <= 2) {
            throw new TransientFailure(
                "Temporary database timeout"
            );
        }
        if (!"OK".equals(mode) && !"FLAKY_TWO".equals(mode)) {
            throw new PermanentFailure("Unsupported failure mode");
        }
        // Production: execute DB transaction + inbox, commit
        // before returning to caller for consumer ACK.
    }

    static void publishInitial(
        Channel publisher, AtomicBoolean returned,
        String eventId, String mode
    ) throws Exception {
        returned.set(false); // Single outstanding publish in LAB.
        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("text/plain")
                .deliveryMode(2)
                .build();
        String body = eventId + "|" + mode;

        publisher.basicPublish(
            MAIN_X, MAIN_KEY, true, props,
            body.getBytes(StandardCharsets.UTF_8)
        );
        publisher.waitForConfirmsOrDie(5_000);
        if (returned.get()) {
            throw new IllegalStateException(
                "MAIN_X failed to route event=" + eventId
            );
        }
        System.out.println("PUBLISHED " + eventId);
    }

    static void publishTerminal(
        Channel parking, AtomicBoolean returned,
        Delivery delivery, int attempt, String category
    ) throws Exception {
        returned.set(false); // LAB: serial consumer, one park at a time.

        String eventId = delivery.getProperties().getMessageId();
        // Do not alter business eventId across retries.
        // Do not copy x-death from source as an app-set header.
        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .correlationId(UUID.randomUUID().toString())
                .contentType("text/plain")
                .deliveryMode(2)
                .headers(Map.of(
                    "final-attempt", attempt,
                    "failure-category", category
                ))
                .build();

        parking.basicPublish(
            FAIL_X, FAIL_KEY, true, props,
            delivery.getBody()
        );
        // Do not ACK source before receiving publish confirm.
        parking.waitForConfirmsOrDie(5_000);
        if (returned.get()) {
            throw new IllegalStateException(
                "Terminal message was not routed to DLQ"
            );
        }
        System.out.println(
            "PARKED " + eventId + " attempt=" + attempt
        );
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);
        // LAB: disable background channel recovery while observing
        // broker x-death and confirm state.
        factory.setAutomaticRecoveryEnabled(false);

        // Use an EMPTY LAB VHOST because queue names are fixed.
        try (Connection adminConn =
                 factory.newConnection("retry-lab-admin");
             Connection pubConn =
                 factory.newConnection("retry-lab-publisher");
             Connection consumerConn =
                 factory.newConnection("retry-lab-consumer");
             Connection parkConn =
                 factory.newConnection("retry-lab-parking");
             Channel admin = adminConn.createChannel();
             Channel publisher = pubConn.createChannel();
             Channel source = consumerConn.createChannel();
             Channel parking = parkConn.createChannel()) {

            declareTopology(admin);
            source.basicQos(1);
            publisher.confirmSelect();
            parking.confirmSelect();

            AtomicBoolean initialReturned = new AtomicBoolean();
            AtomicBoolean parkingReturned = new AtomicBoolean();
            publisher.addReturnListener(
                r -> initialReturned.set(true)
            );
            parking.addReturnListener(
                r -> parkingReturned.set(true)
            );

            CountDownLatch completed = new CountDownLatch(4);
            AtomicInteger successes = new AtomicInteger();
            AtomicInteger parked = new AtomicInteger();
            AtomicReference<Exception> fatal =
                new AtomicReference<>();

            source.basicConsume(
                MAIN_Q, false, // manual ACK
                (consumerTag, delivery) -> {
                    long tag =
                        delivery.getEnvelope().getDeliveryTag();
                    String eventId =
                        delivery.getProperties().getMessageId();
                    int attempt =
                        countRejectedFromMain(
                            delivery.getProperties()
                        ) + 1;

                    try {
                        String body = new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8
                        );
                        if (eventId == null || eventId.isBlank() ||
                            !body.startsWith(eventId + "|")) {
                            throw new PermanentFailure(
                                "Missing ID/mismatched payload"
                            );
                        }
                        String mode = body.substring(
                            eventId.length() + 1
                        );
                        System.out.printf(
                            "RECEIVED %s attempt=%d mode=%s%n",
                            eventId, attempt, mode
                        );

                        try {
                            simulateBusiness(mode, attempt);
                            // In production: ACK AFTER COMMIT.
                            source.basicAck(tag, false);
                            successes.incrementAndGet();
                            completed.countDown();
                            System.out.println("SUCCESS " + eventId);
                        } catch (PermanentFailure bad) {
                            publishTerminal(
                                parking, parkingReturned,
                                delivery, attempt, "PERMANENT"
                            );
                            source.basicAck(tag, false);
                            parked.incrementAndGet();
                            completed.countDown();
                        } catch (TransientFailure retryable) {
                            if (attempt < MAX_ATTEMPTS) {
                                System.out.println(
                                    "WAIT 5s for " + eventId
                                );
                                // Main DLX sends to retry wait queue.
                                source.basicNack(tag, false, false);
                            } else {
                                publishTerminal(
                                    parking, parkingReturned,
                                    delivery, attempt, "EXHAUSTED"
                                );
                                source.basicAck(tag, false);
                                parked.incrementAndGet();
                                completed.countDown();
                            }
                        }
                    } catch (Exception transferOrAckFailure) {
                        // Do not ACK when terminal transfer is UNKNOWN.
                        // Main thread will close consumer connection;
                        // broker may requeue unacked message.
                        // Do not infinitely hot-requeue here.
                        fatal.compareAndSet(
                            null, transferOrAckFailure
                        );
                    }
                },
                consumerTag -> { }
            );

            publishInitial(
                publisher, initialReturned, "evt-ok", "OK"
            );
            publishInitial(
                publisher, initialReturned, "evt-flaky",
                "FLAKY_TWO"
            );
            publishInitial(
                publisher, initialReturned, "evt-bad",
                "PERMANENT"
            );
            publishInitial(
                publisher, initialReturned, "evt-stuck",
                "ALWAYS_FAIL"
            );

            long deadline = System.nanoTime() +
                TimeUnit.SECONDS.toNanos(60);
            while (completed.getCount() > 0 &&
                   fatal.get() == null &&
                   System.nanoTime() < deadline) {
                Thread.sleep(200);
            }

            if (fatal.get() != null) {
                throw new IllegalStateException(
                    "Uncertain whether handoff/ACK completed",
                    fatal.get()
                );
            }
            if (completed.getCount() != 0) {
                throw new IllegalStateException(
                    "Timeout: inspect DLX, queues, and consumer"
                );
            }

            System.out.printf(
                "SUCCESS=%d, PARKED=%d, FAILED_QUEUE_READY=%d%n",
                successes.get(), parked.get(),
                admin.queueDeclarePassive(FAIL_Q)
                    .getMessageCount()
            );
            if (successes.get() != 2 || parked.get() != 2) {
                throw new IllegalStateException(
                    "Unexpected outcome"
                );
            }
        }
    }
}
```

### 10.2. Expected Output

After two wait-queue TTL rounds for the retryable events:

```text
PUBLISHED evt-ok
PUBLISHED evt-flaky
PUBLISHED evt-bad
PUBLISHED evt-stuck
RECEIVED evt-ok attempt=1 mode=OK
SUCCESS evt-ok
RECEIVED evt-flaky attempt=1 mode=FLAKY_TWO
WAIT 5s for evt-flaky
RECEIVED evt-bad attempt=1 mode=PERMANENT
PARKED evt-bad attempt=1
RECEIVED evt-stuck attempt=1 mode=ALWAYS_FAIL
WAIT 5s for evt-stuck
RECEIVED evt-flaky attempt=2 mode=FLAKY_TWO
WAIT 5s for evt-flaky
RECEIVED evt-stuck attempt=2 mode=ALWAYS_FAIL
WAIT 5s for evt-stuck
RECEIVED evt-flaky attempt=3 mode=FLAKY_TWO
SUCCESS evt-flaky
RECEIVED evt-stuck attempt=3 mode=ALWAYS_FAIL
PARKED evt-stuck attempt=3
SUCCESS=2, PARKED=2, FAILED_QUEUE_READY=2
```

**Log order is illustrative**, not a strict guarantee from RabbitMQ; scheduling and callback timing may vary. What must be verified:

1. `evt-flaky` runs **three attempts** and eventually succeeds.
2. `evt-stuck` runs **three attempts** and is parked, without an infinite loop.
3. `evt-bad` is parked immediately due to permanent failure.
4. Wait queue has `expired` in `x-death`; main queue has `rejected` for retryable messages.
5. Terminal DLQ holds two messages, with no consumer reading them in the lab.

### 10.3. Intentional Limitations of the Code

- Intended only for an **empty lab vhost**, as exchange/queue names are fixed. If queues already exist with different arguments, `PRECONDITION_FAILED` can close the channel.
- `simulateBusiness` performs no real transaction. In production, business operations must be idempotent, ACK after commit, and validate deadlines.
- The code uses one main consumer and one terminal publisher worker. If multiple consumers share a `parking` channel, manage thread safety/correlation properly; never share one AMQP Channel arbitrarily across publisher threads.
- `AtomicBoolean returned` is only valid for **a single outstanding publish awaiting confirm on each publisher channel**. High-throughput async production needs unique attempt/correlation IDs, return callbacks, and confirm sequence tracking.
- If a terminal publish reaches the broker but the confirm is lost, the source message may redeliver after connection close, creating a **terminal duplicate**. Idempotency is needed for manual replay/parking ledgers.
- If the consumer callback throws an unclassified error (e.g., schema/driver/library bug), the code stops the lab instead of endlessly calling `nack(requeue=true)`; production needs supervisors, circuit breakers, metrics, and a retry taxonomy.
- **5 seconds is the wait queue TTL**, not an exact guaranteed redelivery time or business deadline.
- Only message IDs are printed; never log credentials or sensitive full payloads. When switching to real JSON, validate schema, tenant, and payload size.

### 10.4. Inspect `x-death` Before Drawing Conclusions

In the Management UI, view a message in the **main queue right as it returns** and inspect its `x-death` header. To avoid interfering with lab delivery/ACKs, run a separate pass without a main consumer during observation or use controlled logging inside the consumer. Do not poll with `basic.get` and ACK while another consumer needs that message to complete the experiment.

For `evt-flaky` on its third attempt, a plausible history is:

```text
x-death:
  lab.retry.work.q      reason=rejected count=2
  lab.retry.wait.5s.q   reason=expired  count=2
```

If you read `count=4` by summing both entries, you **miscounted consumer attempts**. In this example, attempts = `rejected(main)+1` = `3`.

## 11. Spring AMQP: Declaring TTL Queues and DLX

Spring Boot and Spring AMQP can declare topology via `Declarables`/`QueueBuilder`, while using `RabbitTemplate` for initial publishing and terminal parking. The example requires a Spring AMQP version where `CorrelationData.getFuture()` returns a `CompletableFuture` of `CorrelationData.Confirm`.

### 11.1. Topology Configured as Spring Beans

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RetryTtlTopology {
    public static final String MAIN_X = "lab.retry.main.x";
    public static final String MAIN_Q = "lab.retry.work.q";
    public static final String WAIT_X = "lab.retry.wait.x";
    public static final String WAIT_Q = "lab.retry.wait.5s.q";
    public static final String FAIL_X = "lab.retry.failed.x";
    public static final String FAIL_Q = "lab.retry.failed.q";

    @Bean
    public Declarables retryDeclarables() {
        DirectExchange mainX =
            new DirectExchange(MAIN_X, true, false);
        DirectExchange waitX =
            new DirectExchange(WAIT_X, true, false);
        DirectExchange failX =
            new DirectExchange(FAIL_X, true, false);

        Queue main = QueueBuilder.durable(MAIN_Q)
            .deadLetterExchange(WAIT_X)
            .deadLetterRoutingKey("wait.5s")
            .build();

        Queue wait = QueueBuilder.durable(WAIT_Q)
            .ttl(5_000)
            .deadLetterExchange(MAIN_X)
            .deadLetterRoutingKey("work.run")
            .build();

        Queue failed = QueueBuilder.durable(FAIL_Q).build();

        return new Declarables(
            mainX, waitX, failX,
            main, wait, failed,
            BindingBuilder.bind(main).to(mainX).with("work.run"),
            BindingBuilder.bind(wait).to(waitX).with("wait.5s"),
            BindingBuilder.bind(failed).to(failX).with("failed")
        );
    }
}
```

These beans must be processed by `RabbitAdmin` or deployment topology provisioning. If you already ran the Java program from section 10 on the **same vhost**, queues with the same names may exist with different arguments (e.g., explicit `x-queue-type=classic`), causing `PRECONDITION_FAILED` depending on default queue type/policies. Use a **dedicated lab vhost or deliberate migration**, never redeclaring differing properties in production.

### 11.2. Spring Boot Config for Publisher Confirms and Manual ACK

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 1
        concurrency: 1
        max-concurrency: 1
```

`prefetch=1` makes the lab easy to observe; it is **not** a requirement that every production consumer use 1. Spring `AcknowledgeMode.MANUAL` means the listener is responsible for ACK/NACK, unlike `AcknowledgeMode.AUTO` where the Spring container ACKs after the listener completes.

**Careful:** `concurrency=1` on a single pod does not mean the entire queue has only one consumer across multiple pods. When retries affect per-orderId ordering, use a version guard or an appropriate partitioning/SAC strategy.

### 11.3. Terminal Publisher with Correlated Confirms

```java
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class TerminalParkingPublisher {
    private final RabbitTemplate template;

    public TerminalParkingPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void park(
        Message source, int attempt, String category
    ) throws Exception {
        MessageProperties properties = new MessageProperties();
        properties.setMessageId(
            source.getMessageProperties().getMessageId()
        );
        properties.setContentType(
            source.getMessageProperties().getContentType()
        );
        properties.setDeliveryMode(
            MessageDeliveryMode.PERSISTENT
        );
        properties.setHeader("final-attempt", attempt);
        properties.setHeader("failure-category", category);

        // Do not blindly copy x-death/expiration to the new message.
        Message outgoing = new Message(
            source.getBody(), properties
        );
        CorrelationData data = new CorrelationData(
            UUID.randomUUID().toString()
        );

        template.send(
            RetryTtlTopology.FAIL_X,
            "failed", outgoing, data
        );

        CorrelationData.Confirm confirm =
            data.getFuture().get(5, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Terminal publisher NACK: " +
                confirm.getReason()
            );
        }
        if (data.getReturned() != null) {
            throw new IllegalStateException(
                "Terminal message did not route to queue"
            );
        }
        // Only now may the caller consider ACKing the source.
    }
}
```

**Why all three must be enabled:** `publisher-confirm-type: correlated` provides correlated broker confirms, `publisher-returns: true` enables returned messages, and `template.mandatory: true` causes the broker to return unroutable messages. A publish that is **ACKed yet returned** must not be considered a successful handoff to terminal.

With multiple asynchronous publishes, never use a shared boolean `returned` flag across attempts; `CorrelationData` ties results to each individual message. In the synchronous example, `getFuture().get(5s)` enforces a deadline to avoid holding the consumer `Unacked` forever.

### 11.4. Spring Manual ACK Listener and Retry Budget

This conceptual example integrates a business transaction service with the listener. `BusinessJobService.process` is an **application-implemented service** that must commit/be idempotent before returning, not a built-in Spring class.

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.List;
import java.util.Map;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RetryAwareListener {
    private final BusinessJobService business;
    private final TerminalParkingPublisher parker;

    public RetryAwareListener(
        BusinessJobService business,
        TerminalParkingPublisher parker
    ) {
        this.business = business;
        this.parker = parker;
    }

    private static int rejectedCount(Message message) {
        Object raw = message.getMessageProperties()
            .getHeaders().get("x-death");
        if (!(raw instanceof List<?> history)) return 0;
        for (Object item : history) {
            if (!(item instanceof Map<?, ?> m)) continue;
            if (!RetryTtlTopology.MAIN_Q.equals(
                String.valueOf(m.get("queue"))
            )) continue;
            if (!"rejected".equals(
                String.valueOf(m.get("reason"))
            )) continue;
            if (m.get("count") instanceof Number count) {
                return Math.toIntExact(count.longValue());
            }
        }
        return 0;
    }

    @RabbitListener(
        queues = RetryTtlTopology.MAIN_Q,
        ackMode = "MANUAL"
    )
    public void handle(Message msg, Channel channel)
        throws Exception {
        long tag = msg.getMessageProperties().getDeliveryTag();
        int attempt = rejectedCount(msg) + 1;

        try {
            // Example application service API:
            // ensures DB transaction, inbox/idempotency.
            business.process(msg, attempt);
            channel.basicAck(tag, false);
        } catch (PermanentJobException terminal) {
            parkThenAck(msg, attempt, "PERMANENT", channel, tag);
        } catch (RetryableJobException temporary) {
            if (attempt < 3) {
                // NACK without requeue => main DLX => wait queue.
                channel.basicNack(tag, false, false);
            } else {
                parkThenAck(msg, attempt, "EXHAUSTED", channel, tag);
            }
        }
    }

    private void parkThenAck(
        Message msg, int attempt, String category,
        Channel sourceChannel, long sourceTag
    ) throws Exception {
        // If park throws, DO NOT ACK source delivery.
        // Supervisor/container must handle failure and stop/
        // recover channel in a controlled way, avoiding hot retry.
        parker.park(msg, attempt, category);
        sourceChannel.basicAck(sourceTag, false);
    }
}
```

`BusinessJobService`, `PermanentJobException`, and `RetryableJobException` are **application abstractions you must provide**. Do not copy the listener assuming it compiles without implementing those three types. Back them with a real service having transaction management, validation, business operation keys, correlation, and real deadlines.

**When terminal publishing fails:** the listener throws an exception **without calling ACK**. Under `MANUAL`, do not assume the Spring container will hold the delivery forever or close the channel as desired across all configurations. Production needs **listener supervision/error handlers, container pause/stop, connection recovery, and bounded retries** per the running Spring AMQP version's semantics; never default to hot-retrying via `basicNack(requeue=true)` in an endless loop.

### 11.5. Do Not Accidentally Stack Two Retry Layers

Spring AMQP has retry interceptors/backoff on the listener container, while the topology above uses **broker-managed TTL+DLX** retries. If you enable both Spring Retry (multiple immediate handler calls) **and** DLX retries, each layer's `maxAttempts` multiplies:

```text
Spring Retry 3 attempts per delivery
× 3 deliveries via DLX cycle
= up to 9 business handler invocations
```

If the goal is 3 business attempts total, standardize on **one total counter** and clearly define each layer's role. Sometimes 1–2 quick local retries for very brief exceptions followed by broker delay for longer glitches makes sense, provided you compute total budget/latency/circuit-breaking rather than letting defaults interact accidentally.

### 11.6. When to Use Spring `AmqpRejectAndDontRequeueException`

With a listener container in `AcknowledgeMode.AUTO`, throwing `AmqpRejectAndDontRequeueException` tells the container **not to requeue**, potentially triggering the DLX if the queue is configured. However:

- In the **MANUAL** listener above, **call `basicNack` explicitly** to control ACK/NACK; do not confuse throwing an exception with issuing the AMQP command you want.
- With AUTO, terminal routing after budget exhaustion still needs explicit design; you cannot throw the same exception forever and expect the message to switch DLX by attempt.
- If a method already ACKed and then throws an exception causing the listener container to NACK/ACK again, you risk **double acknowledgement/unknown delivery tag**.

Pick a single appropriate acknowledgement model, test it against your exact Spring Boot/Spring AMQP version, and do not turn unbounded exception throws into an implicit retry policy.

## 12. DLX and Quorum Queue Reliability During Cluster Failures

### 12.1. Why DLX Does Not Automatically Guarantee At-Least-Once

Dead-lettering is an **internal broker republish**, not an atomic "pointer move" between two arbitrary queues. Under default **at-most-once** DLX behavior, RabbitMQ can remove the message from the source queue before confirming the target queue durably received it.

Example:

```mermaid
sequenceDiagram
    autonumber
    participant C as Main consumer
    participant M as Main queue
    participant X as DLX
    participant W as Retry queue
    C-->>M: basic.nack(requeue=false)
    M->>X: Broker republishes to DLX
    Note over W: Target queue cannot accept / lost quorum / wrong binding
    X--xW: Republish fails
    Note over M: Default DLX strategy may already have removed source message
```

**Failure paths exist in both directions:** main → retry queue on `reason=rejected`, and retry queue → main on `reason=expired`. Securing only the forward hop while leaving the TTL return hop at-most-once still leaves a message-loss window.

Real-world causes:

- DLX does not exist in the right vhost.
- Routing key/binding mismatch: the message enters the exchange yet has **no target queue**.
- Target is a quorum queue that **lost majority** or rejects publishes due to queue limits.
- Node or connection/storage failure during internal broker republishing.
- Operator changes queue type, policies, vhost permissions, or deletes the target queue before migration finishes.

Never write in an SLA that "`basicNack(false,false)` succeeded so the message is guaranteed to be in the retry queue" without designing DLX reliability.

### 12.2. Quorum At-Least-Once Dead-Lettering Requires Dedicated Configuration

RabbitMQ quorum queues can retain **messages being dead-lettered** in the source queue until destination queues confirm receipt, via an internal dead-letter consumer using publisher confirms. On supported versions, key prerequisites include:

1. Source queue is a **quorum queue** (not classic).
2. `dead-letter-strategy=at-least-once`.
3. `overflow=reject-publish` (do not use `drop-head` with this mechanism).
4. Valid **`dead-letter-exchange`** and declared route to the target.
5. Required RabbitMQ version and feature flags satisfied.

Example **policy** for a quorum source queue (only on a verified cluster/version):

```bash
rabbitmqctl set_policy lab-quorum-dlx '^lab[.]critical[.]work[.]q$' \
  '{"dead-letter-exchange":"lab.critical.wait.x","dead-letter-routing-key":"wait","dead-letter-strategy":"at-least-once","overflow":"reject-publish","max-length":50000}' \
  --apply-to quorum_queues
```

**Note:** This command does not apply to the classic queues in the Java lab in section 10. Quorum queues require migration, replication/quorum health, and dedicated resource limits. Read [RabbitMQ — Quorum Queues, At-Least-Once Dead Lettering](https://www.rabbitmq.com/docs/quorum-queues) before using.

With at-least-once enabled:

- The source queue **retains** pending dead-letters until the target confirms, reducing loss risk during DLX handoff.
- If the target is unroutable or rejects messages, messages **accumulate in the source**, pressuring queue/memory/disk limits.
- The broker may retry internal republishes and **the destination can see duplicates**, so consumers must remain idempotent.
- Switching policy from at-least-once back to at-most-once or misconfiguring `overflow` can drop unconfirmed pending DLX messages; have a policy-change runbook.
- Destination queues need matching protection. A retry loop involves **multiple dead-letter hops across multiple queues**, not just one.

### 12.3. Comparing Three Handoff Strategies

| Approach | Mechanism | Guarantees and Caveats |
|---|---|---|
| Classic queue + default DLX | At-most-once broker republish | Simple, but unavailable DLX target can drop messages |
| Quorum + at-least-once DLX | Internal target confirms while source retains pending | Safer during DLX outages, yet incurs pending backlog and duplicates; needs matching policy |
| Consumer app republish + confirms then ACK source | App publishes anew and verifies route/acceptance before ACK | Achieves at-least-once handoff under proper operations; still has crash/duplicate window, must handle UNKNOWN |

Choose based on **message criticality**, queue type, RabbitMQ version, workload, and SLA. An auditable payment/audit event may require outbox + inbox + reconciliation rather than relying solely on queue TTL. For low-value telemetry, at-most-once DLX may be acceptable when low cost is prioritized.

### 12.4. TTL Does Not Protect Against Queue-Limit Drops

The retry wait queue can grow very large during a multi-hour downstream outage. `x-max-length`, `max-length-bytes`, overflow, message TTL, and disk alarms interact:

- `drop-head` can evict older messages for newer ones, depending on queue type/policy.
- `reject-publish` can reject publishes/republishes, affecting DLX safety and publisher confirms.
- A 5-second TTL does not strictly cap queue depth to `arrivalRate × 5` if the broker/cluster slows down or the target is unavailable.
- At-least-once dead-letter sources hold pending messages, which still **count toward queue resource limits**.

For prolonged outages, use bounded ingress/outbox dispatchers, rate limits, consumer capacity, broker headroom, and terminal/reconciliation plans. Never "solve" backlogs with short TTLs/queue limits if dropping events violates business requirements.

### 12.5. RabbitMQ Can Detect and Drop Dead-Letter Cycles

RabbitMQ detects **dead-letter cycles**. If a message returns to the same queue **without any rejection across the entire cycle**, the broker may drop the message to prevent an infinite loop.

In this lesson's retry loop, the main consumer explicitly issues `nack(requeue=false)` yielding `reason=rejected`, so the cycle includes a rejection. However, having a rejection **is not a license for infinite retries**. Once attempts hit the cap, you must terminal-park; altering topology can create different cycles with different RabbitMQ handling.

## 13. Idempotency, Business Deadlines, and Business Data

### 13.1. TTL+DLX Does Not Prove Exactly-Once Business Effects

A consumer may partially process a message, **COMMIT** to the database, and lose its ACK due to a closed connection. RabbitMQ then redelivers the message. A publisher can also emit **two message copies** because a publisher confirm was lost.

```mermaid
sequenceDiagram
    autonumber
    participant Q as Main queue
    participant C1 as Consumer A
    participant DB as DB
    participant C2 as Consumer B
    Q->>C1: Deliver evt-501
    C1->>DB: COMMIT business effect
    C1--xQ: ACK lost
    Q->>C2: Redeliver evt-501
    C2->>DB: Inbox: eventId already processed?
    DB-->>C2: Yes, do not repeat business effect
    C2-->>Q: ACK new delivery
```

Thus every event requires an immutable ID:

```json
{
  "eventId": "evt-501",
  "operationId": "payment-op-501",
  "tenantId": "tenant-demo",
  "businessCreatedAt": "2026-11-28T03:00:00Z",
  "businessExpiresAt": "2026-11-28T03:10:00Z"
}
```

`eventId` and `operationId` must stay identical across TTL retries, consumer redeliveries, outbox republishes, and manual DLQ replays of the **same business intent**. Never use delivery tags, publish sequence numbers, or random per-attempt IDs as the sole deduplication key.

### 13.2. Inbox + Business Update in the Same Transaction

PostgreSQL lab example:

```sql
CREATE TABLE IF NOT EXISTS processed_events (
    tenant_id TEXT NOT NULL,
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, consumer_name, event_id)
);

CREATE TABLE IF NOT EXISTS orders (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    status TEXT NOT NULL,
    paid_transition_count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, order_id)
);
```

When a consumer handles an `OrderPaid` event:

```text
BEGIN DB TRANSACTION
  INSERT processed_events(tenant,consumer,eventId)
    ON CONFLICT DO NOTHING
  If INSERT = 0:
    → event already processed, check payload conflict then COMMIT, ACK
  If INSERT = 1:
    → UPDATE orders ... WHERE status='PENDING'
    → if business UPDATE is invalid: ROLLBACK inbox as well
COMMIT DB
Then consumer basic.ack on the exact channel
```

**Important:** The SQL operations and inbox marker must share **the same DB transaction**. "Check Redis cache, charge payment API, then write inbox" has race/crash windows and does not achieve exactly-once. For external payment providers, use **provider idempotency keys, an operation state machine, and reconciliation**, because a local DB transaction does not cover HTTP side effects.

### 13.3. Retries Can Violate Business Deadlines

If a `ReserveInventory` command is valid only until `expiresAt`, passing through a 5-second TTL wait queue repeatedly can return it **after the deadline**. RabbitMQ only tracks wait-queue message TTL; it has no awareness of business operation deadlines.

Consumers should check expiration against a trusted clock:

```java
import java.time.Clock;
import java.time.Instant;

static void validateDeadline(
    Instant businessExpiresAt, Clock clock
) {
    if (!clock.instant().isBefore(businessExpiresAt)) {
        throw new IllegalStateException(
            "Operation past deadline: do not retry"
        );
    }
}
```

If expired, transition the business state to `EXPIRED` or a terminal state via transaction/reconciliation. Never call `basicNack` forever just because downstream DB returned an error; if the request is expired, further retries can cause wrong side effects.

### 13.4. Retries Alter Completion Order

```text
orderId=ORD-1, v1 → error → retry wait 30s
orderId=ORD-1, v2 → main queue → consumer commits immediately
```

When v1 returns, business state may already be at v2. If events have causal dependencies, use **aggregate version guards**, ordered per-key partitioning, gap reconciliation, or an out-of-order-tolerant state machine, rather than assuming queue TTL preserves order.

### 13.5. Where Should Retry Budget Live?

| Source | Pros | Limitations |
|---|---|---|
| Broker `x-death` | Available with dead-letter cycles, shows queue/reason/count | Lost/changes semantics on republish/replay/migration, excludes non-DLX calls |
| App header `attemptNo` | Easy to read and route to retry buckets | Header may be missing/re-sent, not an atomic ledger |
| DB attempt table per `operationId` | Auditable, durable TTL/replay/deadline policies | Adds DB I/O and transaction/concurrency logic |
| Quorum native delivery-count/limit | Poison-message protection per queue policy | Not "payment API call count" and varies by return/requeue method |

For high-risk payments/inventory, choose a **durable source of truth** for the business retry budget. Broker `x-death` remains valuable operationally, yet it does not cover every duplicate or retry from other sources.

### 13.6. Distinguish Business Retries from Transport Reconnect/Recovery

When a publisher or consumer loses its TCP connection:

- The broker may have accepted the publish while the confirm was lost; state is `UNKNOWN`.
- The broker may or may not have received the consumer ACK; the delivery may be redelivered.
- Java Client/Spring AMQP may automatically reopen connections/channels as configured.

**Never generate a new business event ID during recovery.** Reconnect restores transport; business retries rely on idempotency/attempt ledgers and actual business state. On quorum queues, leader transitions or majority outages are infrastructure causes, not a reason to spin up unbounded consumer threads.

## 14. Management UI Lab: Observing the Real Retry Loop

### 14.1. Setup and Safety Rules

Run only on a **dedicated RabbitMQ lab/vhost** with the Management UI (usually `http://localhost:15672` when the management plugin is enabled). The user needs appropriate `configure`, `write`, and `read` permissions. Never create TTL/DLX loops, purge queues, alter policies, or disrupt networks on a production cluster.

Prepare components per sections 8/10:

```text
lab.retry.main.x    → lab.retry.work.q
lab.retry.wait.x    → lab.retry.wait.5s.q
lab.retry.failed.x  → lab.retry.failed.q
```

Verify **bindings in the exact vhost**:

```text
main.x (work.run) → work.q
wait.x (wait.5s) → wait.5s.q
failed.x (failed) → failed.q
```

Also inspect effective optional queue arguments:

```text
work.q:
  x-dead-letter-exchange = wait.x
  x-dead-letter-routing-key = wait.5s

wait.5s.q:
  x-message-ttl = 5000
  x-dead-letter-exchange = main.x
  x-dead-letter-routing-key = work.run

failed.q:
  no TTL/DLX returning to main
```

If running both Java Client and Spring AMQP code on the **same vhost**, do not run both consumers simultaneously when expecting deterministic counts, as they act as **competing consumers**; each message goes to only one worker, altering single-consumer log output.

### 14.2. Experiment A — Immediate Success

1. Start exactly one manual-ACK main consumer.
2. Publish event `evt-ok|OK` with `messageId=evt-ok` via `main.x` and key `work.run`.
3. Verify the consumer sees attempt 1, completes simulated work, and ACKs.
4. Watch `work.q` go Ready → Unacked → done, while `wait.5s.q` and `failed.q` do not increment for this event.

**Conclusion:** A successful message **does not** pass through a DLX. DLX is an error/expiry path, not a mandatory hop for every message.

### 14.3. Experiment B — Two Transient Failures

1. Publish `evt-flaky|FLAKY_TWO`.
2. The consumer handles attempt 1 and calls `basicNack(tag,false,false)`.
3. Observe main queue decrement and retry wait queue `Ready` increment during the wait; the retry wait queue has no consumers.
4. After TTL expires, the broker dead-letters back to main; the consumer receives attempt 2.
5. Repeat a second time, then attempt 3 succeeds and ACKs.

Expected `x-death` broker history:

```text
reason=rejected, queue=lab.retry.work.q, count=2
reason=expired, queue=lab.retry.wait.5s.q, count=2
```

**Conclusion:** One failed attempt produces two dead-letter events over a full cycle. **Never add both counts to infer total attempts**.

### 14.4. Experiment C — Permanent Failure

1. Publish `evt-bad|PERMANENT`.
2. Consumer classifies it as a schema error unfixable by retry.
3. Terminal publisher sends to `failed.x`, awaits broker confirm, and checks return.
4. Consumer then ACKs source.
5. Observe `failed.q` contains `evt-bad` with app-written headers like `final-attempt=1`.

**Conclusion:** There is no reason to send permanent errors around TTL loops multiple times unless a business policy defines a specific automated data-fix/replay mechanism.

### 14.5. Experiment D — Exhausting All 3 Attempts

1. Publish `evt-stuck|ALWAYS_FAIL`.
2. The first two failures visit the wait queue and return to main.
3. On attempt 3, the consumer **does not NACK to the wait DLX again**, instead publishing to terminal and ACKing.
4. Verify logs show 3 attempts, terminal `final-attempt=3`, and no attempt 4.

**Conclusion:** Auto-looping TTL queues **have no built-in stop condition**; the application or a native broker feature must enforce the retry budget.

### 14.6. Experiment E — Immediate Requeue Can Cause a Hot Loop

On a **completely separate test queue**, have a consumer receive a deliberately failing message and call `basicNack(tag,false,true)`. Observe `redelivered`, delivery/nack rates, and logs surging rapidly as the consumer immediately reprocesses the same message.

**Run only very briefly in an isolated lab** and stop the consumer; never test on a shared cluster. Then switch to the TTL/DLX retry model or a backoff supervisor and compare redelivery rates.

**Conclusion:** `requeue=true` is not "retry after 5 seconds" and does not use a DLX. Misconfiguration can worsen a database outage.

### 14.7. Experiment F — DLX Without a Destination Route

Do not modify/delete `wait.x` used by section 10's lab. Instead, create a **separate test queue** whose DLX points to a test exchange/binding matching no destination queue, send a **worthless test message**, and NACK with `requeue=false`.

Observe the source queue, broker logs/metrics, and DLQ:

- The main consumer **rejected** the message.
- That **does not guarantee** the wait queue received a copy.
- With the default dead-letter strategy, **message loss** can occur.

**This is purely a routing failure-injection test**—never delete a production DLX to "test". When high reliability is needed, design verified quorum at-least-once dead-lettering or application-confirmed handoffs.

### 14.8. Experiment G — Head-of-Line Blocking with Mixed Per-Message TTLs

Create an auxiliary retry queue **without queue-level `x-message-ttl`**, with a DLX back to main:

```text
Publish A (expiration="30000") first
Publish B (expiration="1000") second
```

After 2 seconds, B has expired logically yet **may not dead-letter yet** because it sits behind unexpired A at the queue head. Observe B returning to main well past 1 second. Use distinct message IDs so main lab retry counters are not polluted.

**Conclusion:** Mixed per-message TTLs inside one FIFO queue may not be suitable for delay scheduling.

### 14.9. Experiment H — Premature Source ACK Before Terminal Publish

In an **intentionally broken consumer on a dedicated lab queue**:

```java
source.basicAck(tag, false);    // INTENTIONALLY WRONG
// Simulate process crash here, before sending to terminal.
publishToTerminal(message);
```

If the broker processes the ACK and the consumer dies before the terminal publish, the message is **neither in main nor in terminal**. This is the risk of **lost work** due to premature ACK.

In correct code: **publish terminal → publisher confirm + no return → consumer ACK**. The reverse crash window can create duplicates, requiring idempotency.

### 14.10. Experiment I — Retry Messages Stuck Longer Despite Short TTL

Under broker storage pressure or large backlogs, observe:

- A 5-second TTL is an expiration condition in the wait queue, **not a hard SLA timer**.
- Messages may not dead-letter immediately due to cleanup/queue-head behavior.
- If the DLX target fails, republishing can fail.

Test with **permitted small loads**; never intentionally fill disks or trigger memory alarms on a shared broker. Use `rabbitmq-diagnostics alarms`, queue metrics, and logs to identify causes instead of arbitrarily increasing retry workers.

### 14.11. Lab Results Summary Table

| Case | Expected Main Behavior | Wait Queue | Terminal DLQ | Lesson |
|---|---|---|---|---|
| A | ACK attempt 1 | No | No | No retry on success |
| B | NACK then redelivered twice; ACK attempt 3 | Two TTL waits | No | Transient retries with delay |
| C | Publish terminal then ACK | No | Yes, attempt 1 | Permanent errors do not retry |
| D | NACK twice, terminal attempt 3 | Two TTL waits | Yes, attempt 3 | Finite retry budget |
| E | `nack(requeue=true)` | Bypasses TTL | Not by default | Hot requeue |
| F | NACK with broken DLX | Uncertain receipt | Uncertain receipt | Dead-lettering is not automatically safe |
| G | Mixed per-message TTL | Delays may skew | Depends on DLX | Head-of-line blocking |
| H | ACK before terminal publish | No | May be missing | Data loss from premature ACK |
| I | Broker pressure/target failure | May be delayed or stuck | Depends on workflow | TTL is not an SLA timer |

**Note:** Management UI samples periodically, so queue state can change before a page refresh; never use a single `Ready=0` snapshot as proof that messages were processed or retried properly.

## 15. Observing, Alerting, and Troubleshooting a Real Retry Incident

### 15.1. Monitor All Three Queues as One Pipeline

| Queue | Metrics to Watch | Typical Interpretation |
|---|---|---|
| `lab.retry.work.q` (main) | `messages_ready`, `messages_unacknowledged`, deliver/ACK/NACK/redelivery rates | Pending/in-flight business workload, consumer capacity |
| `lab.retry.wait.5s.q` (delay) | `messages_ready`, queue depth/bytes, expired/dead-letter rate, queue age | Transient errors waiting, retry waves, and DLX return health |
| `lab.retry.failed.q` (terminal) | Depth, oldest message age, reason/categories, manual replay rate | Non-self-healing errors needing action or controlled cleanup |

Broker metrics **alone do not prove** jobs committed to the database or a provider processed a payment. Cross-check business commits, API outcomes, outbox/inbox, and the retry attempt ledger.

### 15.2. Recommended Application Metrics

```text
consumer_attempt_total{service,job_type,attempt}
consumer_success_total{service,job_type}
consumer_retry_scheduled_total{service,reason,bucket}
consumer_retries_exhausted_total{service,job_type}
consumer_permanent_failure_total{service,job_type}
consumer_business_duplicate_total{service}
consumer_processing_latency_seconds{service,job_type}

publisher_confirm_ack_total{exchange}
publisher_confirm_nack_total{exchange}
publisher_confirm_unknown_total{exchange}
publisher_return_no_route_total{exchange}

retry_wait_queue_depth{queue}
retry_oldest_age_seconds{queue}
terminal_dlq_depth{queue}
terminal_dlq_oldest_age_seconds{queue}
dlx_unroutable_or_failure_total{source_queue}
```

These are **illustrative instrument names**, not guaranteed built-in names from RabbitMQ/Prometheus exporters. Avoid arbitrarily adding `eventId`, `operationId`, or `tenantId` as time-series labels if cardinality is high; record IDs in structured logs/traces with access control and retention.

### 15.3. Signals Warranting Alerts

| Signal | Possible Cause | First Response |
|---|---|---|
| `retry.wait` growing steadily | Prolonged downstream transient error or retry flood | Check DB/provider, shed source load, circuit breaker |
| Retry queue empty while main receives nothing back | Broken DLX return path, TTL not elapsed, or another consumer took messages | Verify DLX binding, TTL/effective policies, logs |
| Terminal DLQ spikes after deploy | New schema/auth causing permanent errors, retry budget too low | Isolate release, inspect error category, no blind replay |
| `x-death.rejected(main)` rising too fast | Errors unblocked or delay too short | Tune retry budget/backoff, watch business deadlines |
| `x-death.expired(wait)` not incrementing | Wrong wait queue TTL/policy, wait queue has a consumer, or slow cleanup | Check effective `message-ttl`, consumer count, queue state |
| Publisher confirm latency rising, pending full | Broker storage/replication or resource alarms | Bounded publishing, disk/memory/quorum health |
| Quorum source has many pending dead letters | Target exchange/queue not confirming | Check at-least-once DLX, target routing/quorum, reject-publish limits |
| Duplicate business operations appear | Publisher retry, consumer redelivery, terminal replay lacking idempotency | Check inbox/operation key, ACK after commit, provider reconciliation |
| Retried messages exceed business SLA | Queue backlog/outbox delay/long backoff | Business deadline guard, terminal state, and age alerts |

### 15.4. Observation Commands on a Lab Broker

In environments with RabbitMQ CLI and appropriate permissions, inspect:

```bash
rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
rabbitmqctl list_exchanges name type
rabbitmqctl list_bindings source_name destination_name routing_key
rabbitmq-diagnostics alarms
```

If using a non-default vhost, supply the corresponding vhost flags for your CLI version and run under authorized permissions. These are **illustrative practice commands for learners**, not instructions to run automatically on external machines or production clusters.

In the Management UI, inspect exchange routes/bindings, queue arguments/policies, queue type, consumer count, Ready/Unacked, dead-letter rates, connections in `flow`/`blocked` state, and node alarms.

### 15.5. Runbook When Retries Loop Endlessly

1. **Identify message/operation:** event ID and business operation ID; never expose payloads containing PII/secrets in public logs.
2. **Inspect attempt history:** `x-death` for the exact source queue/reason and the business retry ledger. Was it republished/replayed outside the workflow?
3. **Classify current error:** DB timeout, provider rate limit, invalid schema, authorization, business deadline.
4. **Verify topology:** `main → wait → main` through the right exchanges/keys/bindings/vhost, with a separate terminal route.
5. **Determine real wait duration:** TTL policy, queue backlog, confirm latency, queue storage/leader/disk alarms.
6. **Break automatic loop cleanly:** pause consumers/ingress or trip circuit breaker, never infinitely `basicNack(requeue=true)`.
7. **Preserve data needing processing:** use outbox/inbox, DLQ/parking with retention and access control; never purge to make dashboards look clean.
8. **Fix root cause:** schema, DB capacity, provider quota, bindings, quorum health, or migration.
9. **Replay in bounded batches:** preserve business IDs, idempotency, measure success/duplicate rates; do not dump the entire DLQ back to main at once.
10. **Final reconciliation:** identify operations committed, terminated, still UNKNOWN, or missing; close the incident only after business state is verified.

### 15.6. Retry Storms and Thundering Herd

Suppose downstream goes down for 10 minutes while **50,000 messages** enter a 5-second TTL retry queue and repeatedly cycle back to main. Even with a 5-second loop, the system can generate massive bursts of retry work simultaneously.

Mitigations:

- Open a **circuit breaker** for the failing dependency instead of letting all workers call it together.
- Apply rate limits/quotas per tenant/job type, bounded consumer concurrency, and prefetch.
- Use longer backoff/jitter or a durable scheduler when needed.
- Pause outbox dispatchers or throttle new ingress when capacity is insufficient.
- Monitor queue bytes, free disk, memory alarms, `connection.blocked`, and publisher confirms—not just queue count.

Quorum queue replication improves durability/availability given a majority, yet **does not add downstream database throughput**. Adding replicas or raising max in-flight publishes does not resolve an API provider's `429`.

## 16. Security, Isolation, and Terminal DLQ Replay Process

### 16.1. Retry Queues Can Retain Sensitive Data Longer Than Expected

Messages in main queues, wait queues, terminal DLQs, logs, traces, and outboxes may contain:

- User IDs, emails, payment references.
- Session tokens/JWTs or credentials if payload design was flawed.
- PII fields or tenant data.
- Downstream error details, sometimes echoing request content.

Therefore:

- Do not log raw bodies in return/consumer failure callbacks without scrubbing.
- Enforce TLS, secrets managers, and least-privilege RabbitMQ `read`/`write`/`configure` permissions.
- Give terminal DLQs explicit retention, quotas, restricted view/replay access, and data deletion workflows per legal policies.
- Never trust `x-death` or self-reported `tenantId` in payloads as authorization proof.

### 16.2. A Shared Vhost Does Not Isolate Tenants if Routing Code Is Wrong

If a multi-tenant system shares one vhost/queue, consumers must obtain tenant context from a trusted source and verify the tenant before applying business operations. Inbox keys may need:

```text
(tenant_id, consumer_name, event_id)
```

If an operator replays tenant A's DLQ to a routing key consumed by tenant B, RabbitMQ can still route it successfully by binding. **Routing success does not imply correct tenant**; version/business validation must still run on replay.

### 16.3. A Controlled Redrive Process

To replay terminal messages after fixing the root cause:

1. **Review:** confirm the root cause is resolved and categorize which events are eligible for replay.
2. **Select:** filter by business operation ID/event ID, reason, version, tenant, and deadline.
3. **Validate:** check current business state, idempotency keys, and whether TTL/deadlines are still meaningful.
4. **Publish:** use a rate/in-flight-bytes-bounded dispatcher with publisher confirms and mandatory returns; do not load the entire DLQ into RAM.
5. **Acknowledge source DLQ:** only after safe handoff or updating corresponding audit state; tolerate duplicates if ACKs are lost.
6. **Observe:** track processed/duplicate/failed counts; never equate an empty queue to business completion.
7. **Audit:** who ran it, when, why, how many messages, and reconciliation outcomes.

A redrive tool **must not** infinitely loop terminal messages back to main while the dependency is still failing. If the cause is an incompatible schema, fix the contract or perform a verified data transformation first.

### 16.4. DLX Cycles Do Not Create a Transactional Audit Trail

`x-death` explains broker-level dead-lettering, while transaction ledgers/inbox/outbox explain **business side effects**. They complement each other:

```text
Broker trace       : main rejected → wait expired → main
Consumer logs      : attempt 1 FAILED, attempt 2 FAILED
Business DB        : operation state PENDING/COMPLETED/FAILED
Terminal ledger    : failure category + reviewed/replayed
Provider reference : external side effect reconciled
```

During a payment dispute, full `x-death` records cannot substitute for payment provider references or database transaction records.

## 17. Common Misconceptions and Self-Assessment Questions

### 17.1. Counter-Example Table

| Misconception | Reality |
|---|---|
| "`basicNack(tag,false,true)` uses the TTL retry queue." | `requeue=true` puts the message back into the same queue without triggering reject DLX; it can redeliver immediately. |
| "`basicNack(tag,false,false)` always guarantees the message lands in the retry queue." | It requests negative acknowledgement without requeue; default broker DLX can drop messages when targets fail to accept. |
| "Just declaring `x-message-ttl` tells the broker how to return to the main queue." | You need **wait queue DLX + dead-letter routing key + exchange binding** to return to main. |
| "DLX is a special type of queue." | DLX is a **normal exchange**. It requires bindings to destination queues. |
| "A main queue with a static DLX automatically picks wait.5s/wait.30s by attempt." | A queue's fixed DLX routing key cannot pick buckets dynamically; use app logic/scheduler/specialized features. |
| "5-second TTL means the message returns at exactly 5,000 ms." | Expiry cleanup/dead-lettering can lag; it is not a hard real-time scheduler. |
| "Having a retry queue eliminates the need for max attempts." | Messages can cycle infinitely; **retry budgets** and terminal paths are mandatory. |
| "Once attempts are exhausted, just NACK false to go to the terminal DLQ." | If main's DLX points to the wait queue, the final attempt still goes to wait. A **separate terminal route** is required. |
| "Summing all `x-death.count` entries equals business attempts." | One cycle generates `rejected(main)` + `expired(wait)`; adding both double-counts. |
| "`redelivered` confirms the DB operation ran once." | Redelivery flags do not prove business commits; publisher retries also produce duplicate messages with `redelivered=false`. |
| "Publisher confirm ACK means the consumer finished processing." | Confirm pertains to broker publish, not consumer ACK or DB commit. |
| "Quorum queue replication automatically makes DLX at-least-once." | Requires `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, and matching prerequisites. |
| "At-least-once DLX never produces duplicates." | Internal broker republish retries can duplicate if ACKs/confirms are uncertain. |
| "ACKing source before publishing terminal is safer." | If the subsequent publish fails, the message can be lost permanently. |
| "Publisher confirms followed by source ACK form an atomic transaction." | A crash window exists between the two steps; consumers/parking must be idempotent. |
| "Per-message TTL mixing 1s/1m delays in one queue is always accurate." | Short-TTL messages behind long-TTL messages suffer head-of-line delays. |
| "Infinite retries guarantee at-least-once." | Retries can exhaust resources and run past business deadlines; enforce clear safe bounds. |
| "Empty terminal DLQ means all failures were resolved." | Could mean broken DLX, discarded messages, premature ACKs, or failed parking workflow. |
| "More consumers help a failing dependency recover faster." | Raising concurrency while a DB/provider is failing causes retry storms and overload. |
| "All RabbitMQ versions behave identically for native quorum delayed retry." | Check versions: native quorum delayed retry starts in 4.3; TTL+DLX remains a distinct pattern. |

### 17.2. Knowledge Check Questions and Answers

**Q1.** Consumer receives M1 from the main queue and hits a DB timeout. Does calling `basicNack(tag,false,true)` place M1 into the 5-second TTL retry wait queue?

**Answer:** No. `requeue=true` can redeliver the message immediately. To enter the wait queue in this lesson's topology, use `requeue=false` so the main queue dead-letters M1 via `wait.x`.

**Q2.** Once a message enters wait queue `x-message-ttl=5000`, which exchange/queue returns it to main?

**Answer:** When the TTL expires, the **wait queue** dead-letters via DLX `lab.retry.main.x` with routing key `work.run`. The main exchange binding routes the message back to `lab.retry.work.q`. The consumer never sleeps for 5 seconds.

**Q3.** Why are there two `reason` pairs in `x-death` after one retry?

**Answer:** `reason=rejected` at the main queue when the consumer negatively ACKs without requeue; `reason=expired` at the wait queue when TTL expires. Those are two broker dead-letter events in one cycle.

**Q4.** `x-death` shows `rejected(main)=2` and `expired(wait)=2`. Which attempt is this when the message returns to main?

**Answer:** Typically **attempt 3** in the lab (`2` prior rejections + current attempt). Do not add both to get 4 attempts. Do not assume non-DLX business attempts are captured here.

**Q5.** Main queue DLX points to `wait.x`. On attempt 3 it still fails, and the consumer calls `basicNack(tag,false,false)`. Will the message reach the terminal DLQ?

**Answer:** Not automatically. It will still dead-letter to **wait.x** per its fixed configuration. For terminal handling, choose a separate route, such as publishing to terminal with confirms and then ACKing source.

**Q6.** The terminal publisher gets a confirm ACK, yet `mandatory=true` triggers `basic.return(NO_ROUTE)`. Can the source be ACKed?

**Answer:** No. The broker can confirm a publish even if the message did not route to any terminal queue. Classify `ACK+RETURN=UNROUTABLE`, repair topology/recover, and never treat it as a successful handoff.

**Q7.** The consumer publishes to terminal successfully and crashes before ACKing main. Can duplicate terminal copies appear?

**Answer:** Yes. The main message can redeliver while terminal already holds the earlier copy. Stable event IDs/operation IDs and idempotent parking/replay procedures are needed.

**Q8.** If the wait queue has no DLX back to main, what happens when the message TTL expires?

**Answer:** The message may be discarded upon expiration without returning to main. Queue TTL alone **does not create a retry path**.

**Q9.** Why might a retry queue with `expiration=60s` on A and `expiration=5s` on B behind it fail to return B after 5 seconds?

**Answer:** **Head-of-line blocking** can occur; the broker expires messages per queue semantics rather than maintaining per-position precision timers.

**Q10.** A quorum queue has at-least-once dead-lettering enabled and the target queue loses quorum. Is the message completely risk-free with zero broker pressure?

**Answer:** No. The source retains messages awaiting confirms, increasing resource usage; when the target recovers, duplicate republishes can occur. Quotas, node health, DLX routing, and idempotency are still needed.

**Q11.** A service has Spring retries of 3 times per delivery and TTL/DLX returns up to 3 deliveries. How high can total handler invocations go?

**Answer:** Up to **9** if each layer runs its maximum 3 attempts. Unify budget definitions and limit retries per layer.

**Q12.** `OrderCreated(v1)` enters a 30-second retry; `OrderPaid(v2)` is processed first. Does RabbitMQ fix commit ordering automatically?

**Answer:** No. Aggregate version guards/ordered per-key processing, gap handling, and reconciliation are needed.

**Q13.** The payment provider times out after possibly charging. Can you generate a new payment operation ID and retry via TTL?

**Answer:** Unsafe. Keep the **business idempotency key**, query the provider, or reconcile the unknown outcome. TTL only delays the call; it does not prove no side effect happened.

**Q14.** A source message was ACKed, yet the terminal queue is empty. What should you inspect?

**Answer:** Terminal publisher confirms/returns, routing/bindings/vhost, ACK timing, application logs, DLX safety, and whether a terminal consumer/TTL/overflow already removed the message. Never conclude from `Ready=0` alone.

**Q15.** Why should you not treat a 5-second retry queue TTL as a guarantee that the operation finishes within 5 seconds?

**Answer:** It is only the wait duration inside the delay queue before returning, excluding outbox time, main queue time, consumer processing, and business deadlines. A separate deadline guard is required.

### 17.3. Scenario Design Exercise

You must process `ChargeInvoice`:

```json
{
  "eventId": "evt-invoice-778",
  "invoiceId": "INV-778",
  "paymentOperationId": "payop-778",
  "tenantId": "tenant-a",
  "amountMinor": 225000,
  "businessExpiresAt": "2026-12-01T18:00:00Z"
}
```

The system uses RabbitMQ, PostgreSQL, and a payment provider supporting idempotency keys that occasionally times out. Requirements:

1. Ensure one payment operation **never double-charges** even if publisher confirms are lost or consumers redeliver.
2. Wait 5s, 30s, and 2m for transient errors; stop retrying after 4 attempts.
3. Route schema/permanent errors to the terminal DLQ immediately.
4. If the payment provider times out **after receiving the request**, never re-charge under a different operation ID.
5. Each tenant has distinct quotas and replay permissions; the DLQ must not expose payment details.

Draw the exchanges/queues/bindings topology, explain bucket selection, design the ACK/handoff workflow, attempt state table, and terminal redrive/reconciliation procedure.

**Hints:**

- Persist `paymentOperationId` from the business source in an outbox within the same DB transaction; consumers maintain an inbox/operation state and provider idempotency key.
- Distinguish `UNKNOWN` response timeouts from confirmed non-execution failures—**reconcile before retry**.
- Use fixed TTL buckets with DLX back to main, or quorum native delayed retry on supported brokers; keep queue counts bounded.
- Keep `eventId` stable and store an attempt ledger in the DB if auditing across replays is required.
- For permanent/exhausted errors, terminal publish with confirms + returns, ACK source after safe handoff; enforce retention, masking, and rate-limited replay on the terminal DLQ.
- Validate `businessExpiresAt` before side effects; never rely on queue TTL to invalidate operations.

## 18. Implementation Checklist, References, and Summary

### 18.1. Topology and Queue Policy Checklist

- [ ] Main exchange, main queue, binding, and routing key declared on the **correct vhost**.
- [ ] Main queue DLX points to retry exchange; dead-letter routing key matches the wait queue binding.
- [ ] Wait queue has `message-ttl`/`x-message-ttl` in **milliseconds** and no consumer reading/ACKing early.
- [ ] Wait queue DLX returns to the **main exchange** with the proper routing key; both forward and return routes verified.
- [ ] Separate **terminal DLQ** exists without looping back into retries, with review/redrive procedures.
- [ ] Production favors policies for altering TTL/DLX; never redeclare existing queues with mismatched arguments causing `PRECONDITION_FAILED`.
- [ ] Queue type (classic/quorum), replication, durability/persistence, storage, and version compatibility verified.
- [ ] Evaluated **default at-most-once DLX vs. at-least-once quorum dead-lettering**, including `overflow=reject-publish` and target-unavailable behavior.
- [ ] Sensible queue limits/retention/quotas in place without silently dropping critical events.

### 18.2. Consumer and Retry Semantics Checklist

- [ ] Consumer uses manual ACK or proper Spring AUTO semantics, **ACKing after business commit**.
- [ ] Transient failures NACK **`requeue=false`** to reach wait DLX, never infinitely hot-requeuing.
- [ ] Permanent errors terminate immediately; ambiguous errors (payment timeout) have a **reconciliation** flow.
- [ ] Defined `maxAttempts`, max elapsed time, backoff/jitter, and terminal action.
- [ ] Do not treat `x-death` as the entire business attempt ledger; distinguish queue/reason/count accurately.
- [ ] When budget is exhausted, the consumer **does not** NACK into the static retry DLX again.
- [ ] When app publishes to terminal, uses **publisher confirms + mandatory returns**, ACKing source only after confirmed handoff.
- [ ] On handoff failure/UNKNOWN, do not blindly ACK; pause/stop/recover cleanly to prevent retry storms.
- [ ] Stable `eventId`/`operationId`, transactional inbox/idempotency, and business deadline guards.
- [ ] Duplicate handling covers publisher retries, redeliveries, and manual terminal replays.
- [ ] Do not confuse `prefetch` with business concurrency; monitor Unacked and never ACK `multiple=true` when earlier tasks are uncommitted.
- [ ] For domains requiring ordering, enforce `aggregateVersion`, per-key scheduling/reconciliation when predecessors sit in retry queues.

### 18.3. Operations and Security Checklist

- [ ] Dashboards separate main Ready/Unacked, wait Ready/age/expired, and terminal DLQ depth/age.
- [ ] Alerts on retry failures, exhausted, permanent, `x-death` counts, publisher confirms/returns, and DLX routing failures.
- [ ] Monitor node memory/disk alarms, network, and quorum leader/replica health as backlogs grow.
- [ ] Circuit breakers/admission control active during prolonged downstream outages; never blindly scale workers.
- [ ] Terminal messages have access controls, retention, audit trails, and rate-limited replay processes.
- [ ] Never log raw bodies/credentials/sensitive payloads in callbacks or DLQ dashboards.
- [ ] Tenant routing/authorization validated by the application; inbox keys include tenant when required.
- [ ] Tested in a **dedicated lab**: success, transient, permanent, exhausted, hot requeue, broken DLX route, HOL, premature ACK, and overload.
- [ ] Runbooks include rollback, reconciliation, and incident closure criteria based on business outcomes, not just `Ready=0`.

### 18.4. Official References to Consult

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): `rejected`/`expired` reasons, DLX routing, `x-death`, dead-letter cycles, at-most-once safety, and delayed retry pattern.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): queue message TTL, per-message `expiration`, head-of-line, retroactive TTL, and `x-expires`.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): native delayed retry from RabbitMQ 4.3, at-least-once DLX, delivery-limit, quorum replication/majority.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer ACK/NACK, publisher confirms, outcomes, and retries.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): network failures, publisher confirm timeouts, duplicates/redeliveries, and message durability.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): user/operator policies, precedence, vhost, patterns, and runtime updates.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): max length/bytes and overflow impact.
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener ack modes, concurrency, error handling.
- [Spring AMQP — RabbitTemplate / Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): CorrelationData, publisher confirms, returns, and send APIs.

In current RabbitMQ documentation, native quorum delayed retry is worth considering on supported broker versions. Nevertheless, **this lesson focuses on the TTL+DLX pattern**, which is valuable for understanding the distinction between reject, dead-lettering, message TTL, return-to-queue routing, and terminal failure handling. Always verify exact semantics against your **deployed broker version and queue type**, especially during upgrades or migrations.

### 18.5. Conclusion

**Retrying via queues with TTL and DLX** decouples **wait time** from the consumer: the consumer NACKs without requeue on transient errors, the broker dead-letters the message to a **TTL wait queue**, and that queue dead-letters it back to the main exchange upon expiration. This avoids hot requeues, yet it **does not automatically choose backoff, enforce a retry budget, or guarantee lossless delivery**.

A sufficiently reliable design requires:

```text
Transient error
  → retry budget/deadline check
  → main basic.nack(requeue=false)
  → DLX → TTL wait queue
  → expired → DLX back to main
  → idempotent reprocessing

Permanent / exhausted error
  → publish terminal with confirms/returns
  → ACK source after handoff
  → DLQ review / reconcile / bounded replay
```

Ultimately, **acknowledgements and retries do not guarantee business-level exactly-once**. When a database/provider commits yet the ACK is lost, messages can still be redelivered. Maintain **business event/operation IDs**, protect side effects with **transactional inbox/outbox, idempotency, deadlines, and reconciliation**, and monitor main/wait/DLQ pipelines and the broker cluster so retries aid recovery—rather than turning transient errors into lost data or infinite loops.
