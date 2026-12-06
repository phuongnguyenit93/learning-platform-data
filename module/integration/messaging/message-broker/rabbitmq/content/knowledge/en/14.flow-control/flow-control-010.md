# Queue Limits and Choosing an Overflow Policy

> **Chapter:** Flow Control  
> **Lesson:** Queue Limits and Choosing an Overflow Policy  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — building asynchronous messaging systems with RabbitMQ, understanding exchanges, queues, bindings, routing, and Java or Spring AMQP messaging; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

## 1. Learning Objectives and Practical Problem

In asynchronous systems, publishers can emit messages faster than consumers process them. For example, an Order service emits thousands of events per second while the Billing service hits a database outage, causing messages to pile up in the queue. Left unbounded and unmonitored, growing backlogs consume storage, stretch latency, and impact peer workloads.

RabbitMQ lets you set a **message count limit** (`max-length`), a **total message body size limit** (`max-length-bytes`), and choose an **overflow behavior** when limits are hit. The hard part is not picking a number, but **deciding what must be protected when a queue fills**: keep the newest data, protect waiting data, or route dropped messages to a separate handling path.

After this lesson, you can:

1. Explain `max-length`, `max-length-bytes`, `x-max-length`, `x-max-length-bytes`, and how to monitor `messages_ready`/`message_bytes_ready`.
2. Distinguish `drop-head`, `reject-publish`, and `reject-publish-dlx`, including effects on the source queue, publisher confirms, and DLXs.
3. Understand key differences between **classic queues** and **quorum queues**: supported modes, counted messages, overshoot, and interaction with at-least-once dead-lettering.
4. Configure limits via **RabbitMQ policies** (preferred operationally) and queue declaration arguments (used in labs); understand effective policies and precedence.
5. Select overflow behaviors by business requirements: telemetry that tolerates dropping old samples, orders/payments that must never silently vanish, or pipelines needing DLQ/quarantine inspection.
6. Practice with RabbitMQ Java Client and Spring AMQP, distinguishing **publisher confirm ACK/NACK** from **consumer acknowledgement**, **mandatory return**, and missing-exchange errors.
7. Read Management UI, CLI, and HTTP API, design pre-full alerts, and align queue limits with prefetch, rate limiting, retries, DLX, and backpressure.
8. Test full-queue scenarios safely while accounting for risks of modifying policies on queues holding live data.

**Acceptance criteria:** across three lab classic queues configured with `max-length=2`, publish three messages sequentially. Identify which messages remain in each queue and which are dropped/rejected/dead-lettered under each overflow policy. Explain why a **publish confirm ACK** does not guarantee "every published message stays in the queue," and why a **publisher NACK when one queue fills** does not necessarily mean no queue received the message.

> **Safety scope:** run all experiments solely on queues/exchanges prefixed with `lab.flow.010.` in a test vhost you control. Never alter policies on production queues, never purge/delete shared queues, and never send sensitive data.

## 2. What Happens When Queues Are Unbounded?

Suppose publishers average `λ` messages/second while consumers process and ACK `μ` messages/second. If `λ > μ` long enough, backlog grows.

In a simple model ignoring TTL, priorities, requeues, and bursts:

\[
B(t) \approx \max(0, B_0 + (\lambda-\mu)t)
\]

Where `B(t)` is queued messages and `B_0` is initial backlog. This is a **capacity-planning model**, not RabbitMQ's exact internal accounting; actual numbers depend on deliveries, Unacked, queue types, policies, and rate variance.

```mermaid
flowchart LR
    P["Publisher\narriving faster"] -->|"λ"| X{"Exchange"}
    X --> Q[("Queue\nReady grows")]
    Q -->|"μ"| C["Consumer\nslow DB/API"]
    Q -.->|"Limit hit"| O{"Overflow policy"}
    O --> D["drop-head\nevict oldest message"]
    O --> R["reject-publish\nreject new publishes"]
    O --> DL["reject-publish-dlx\nroute rejected publish to DLX\n(only where supported)"]
```

### 2.1 What Do Queue Limits Solve?

- Prevent **waiting** messages from growing unchecked past configured bounds.
- Enforce an explicit decision when one queue cannot retain every message.
- Act as a capacity and wait-time guardrail, surfacing congestion visibly.
- Integrate with retries, DLXs, and operational policies.

**Queue limits do not speed up consumers**, resolve DB locks directly, guarantee latency SLAs, or replace **rate limiting, load shedding, and producer-side durable storage**.

### 2.2 Do Not Equate "Queue Full" with "Broker Out of RAM/Disk"

A queue length limit is configured **per queue**. RabbitMQ also enforces **memory alarms**, **disk free alarms**, connection blocking, and internal flow control at node/broker level. A queue with `max-length=1000` does not guarantee the broker has RAM/CPU for 1,000 huge messages; conversely, a healthy broker will still reject publishes to a small queue that hit its own limit.

| Throttling Layer | Scope | Typical Action |
|---|---|---|
| Queue length limit | One specific queue | Drop/dead-letter old or reject/dead-letter new messages. |
| Consumer prefetch | Consumer Unacked deliveries | Caps messages delivered ahead of ACKs. |
| Producer rate limit | Sending application | Slows emission per capacity/SLO. |
| Publisher confirm/outstanding window | Publisher/channel | Caps unconfirmed publish attempts. |
| Broker memory/disk alarms | Node/connection | Can block publishers and raise publish/confirm latency. |
| Durable outbox/retry | Application layer | Retains work when broker rejects/times out or downstream lags. |

## 3. How Are `max-length` and `max-length-bytes` Calculated?

RabbitMQ offers two primary bounds:

| Policy Setting | Queue Argument | Unit | Meaning |
|---|---|---|---|
| `max-length` | `x-max-length` | Message count | Threshold on message count counted for the queue. |
| `max-length-bytes` | `x-max-length-bytes` | Bytes | Sum of **message body** lengths, excluding properties and storage overhead. |
| `overflow` | `x-overflow` | String | Action when limit hits: `drop-head`, `reject-publish`, `reject-publish-dlx` if supported by queue type. |

Both limits can be set **together**: whichever hits first triggers overflow. Use `max-length-bytes` when payload sizes vary wildly; use both to bound count and payload volume simultaneously.

### 3.1 Ready, Unacked, and Delayed Messages

A common testing pitfall:

- **Classic queues:** length limits normally count only **Ready messages**; already delivered **Unacked** messages do not count toward max-length.
- **Quorum queues:** likewise exclude consumer **Unacked** deliveries from this limit, yet include certain internal **delayed/pending** messages, such as delayed retries and messages awaiting **at-least-once dead-lettering**.
- `messages_ready` and `message_bytes_ready` show Ready counts. On quorum queues, reading only those two numbers may **miss** delayed/retained messages affecting the effective length limit.
- Never assume `max-length=1000` caps **Ready + Unacked** at 1000, nor that the queue uses exactly `max-length-bytes` bytes on disk.

For example, a classic queue with `max-length=2`, `Ready=2`, and `Unacked=5`: the limit is reached because two Ready messages exist; `Total=7` does not violate the setting. If a consumer pulls a Ready message, Ready drops, freeing space for a new publish even while Unacked remains high.

### 3.2 Body Bytes Differ from Disk Bytes

`max-length-bytes=1048576` caps **total body bytes** at ~1 MiB, not a hard cap on disk usage. Properties, indexes, metadata, WAL/segment files, replication, memory overhead, and queue-type internals can make disk usage substantially larger.

What if one message body alone exceeds the byte limit? Under `drop-head`, the broker may fail to retain it in the queue; under `reject-publish`, the broker can reject it rather than trying to evict others. Never design assuming every body fits under the limit without validating ingress payload sizes.

### 3.3 Which Metrics to Inspect?

CLI example (run on RabbitMQ node, targeting the right vhost):

```bash
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged \
  messages message_bytes_ready consumers
```

- `messages_ready`: Ready message count.
- `message_bytes_ready`: sum of Ready body bytes per metric.
- `messages_unacknowledged`: delivered, unacked count.
- `messages`: total backlog snapshot.
- `type`: classic/quorum; essential when interpreting limits.

**Never use `queueDeclarePassive(...).getMessageCount()` to infer Total:** that field reports Ready messages, excluding Unacked.

## 4. Three Overflow Policies and What Actually Happens

### 4.1 `drop-head` — Prioritize New Data, Evict Old Messages

`drop-head` is the default behavior **when a length limit is set** without specifying another overflow mode. When a new publish arrives at the limit, RabbitMQ drops the **oldest message at the head of the queue** to make room; if a valid DLX exists, evicted messages can be dead-lettered.

Example classic test queue, `max-length=2`, zero consumers:

```text
Publish M1 → Ready [M1]
Publish M2 → Ready [M1, M2]
Publish M3 → evicts M1 from source queue, Ready [M2, M3]
```

**Publisher confirm:** the publisher can receive confirm ACKs for M1, M2, and M3; ACK confirms the broker processed the publish, **not that M1 will stay in the queue forever**. That is the difference between *publish durability* and *overflow retention policy*.

Trade-offs:

- Suits **real-time telemetry/latest-value**, snapshot states, or cache invalidations when business logic genuinely accepts dropping older samples.
- Unsuitable for "every order must be processed once" workloads without alternative storage/recovery.
- Without a valid, routable DLX, evicted messages can **vanish from the source queue with no copy saved elsewhere**.
- Never assume `drop-head` always drops only one message: under byte limits, one large message can evict multiple smaller older messages.

### 4.2 `reject-publish` — Protect Existing Backlog, Reject New Publishes

Once the queue reaches its limit, the broker rejects new messages targeting that queue. With **publisher confirms**, RabbitMQ returns a **publisher confirm NACK** for the rejected publish.

```text
Publish M1 → Ready [M1] → confirm ACK
Publish M2 → Ready [M1, M2] → confirm ACK
Publish M3 → Queue rejects M3 → publisher confirm NACK
```

Trade-offs:

- Preserves existing Ready messages rather than silently evicting them.
- Fits workloads where older queued data **cannot be discarded**, such as previously accepted jobs.
- Publishers **must handle NACKs**: keep events in a durable outbox, retry with backoff, or return rejection/429 upstream per contract. If publishers ignore confirm NACKs, the system still **loses work**.
- NACKs do not magically throttle producers synchronously: the application must implement backpressure.

**Fanout/topic multi-queue warning:** if **one** queue rejects because it is full, the broker can send a **NACK for the entire publish**, even if **another queue still accepted** its copy. If the publisher blindly retries to the exchange, the queue that already accepted it receives a **duplicate**. Thus consumers on every fanout/topic queue need idempotency.

### 4.3 `reject-publish-dlx` — Reject New Publishes and Dead-Letter Them

This policy rejects new messages when the queue is full, while attempting to **dead-letter the newly rejected message** to the configured DLX. Unlike `drop-head`, it does not favor new messages by evicting old ones from the source queue.

```text
Source Ready [M1, M2], max-length=2
Publish M3 → REJECTED at source
             → publisher confirm NACK
             → M3 dead-lettered to DLX if routable
Source Ready remains [M1, M2]
```

**Critical limitation:** `reject-publish-dlx` **is not supported on quorum queues** per RabbitMQ documentation; select it only where supported by queue type and version (typically classic queues). Never apply it to quorum queues assuming it works.

In a **classic queue** lab, this fits scenarios requiring:

- Preserving older messages instead of replacing them with newer ones.
- Routing rejected messages somewhere inspectable for replay and alerting.
- Informing the publisher via NACK that the source queue rejected the message, **even though** dead-lettering occurs.

**Having a DLQ does not guarantee 100% data retention.** The DLX and target queue must exist, route validly, allow permissions, and successfully forward. Dead-lettering has its own reliability semantics/limits rather than acting as an atomic transaction with the source publish.

### 4.4 Behavior Matrix

| Criterion | `drop-head` | `reject-publish` | `reject-publish-dlx` |
|---|---|---|---|
| When full | Evicts old, accepts new | Rejects new | Rejects new and attempts to dead-letter new |
| Older messages in source | Can be evicted | Kept preferentially | Kept preferentially |
| Newer message in source | Usually accepted if within limit | Rejected when full | Rejected when full |
| Publisher confirm | Typically ACKs new message | NACKs rejected message | NACKs rejected message |
| Can trigger dead-letter | Yes, on eviction with valid DLX | Does not dead-letter merely from overflow | Yes, with valid DLX |
| Classic queue | Supported | Supported | Supported |
| Quorum queue | Supported (mind dead-letter strategy) | Supported (can overshoot limit) | **Unsupported** |
| Primary trade-off | Loses old backlog without DLX | Producer must retain/retry rejected data | DLX adds another forwarding hop to monitor |

Never pick a policy just because its name sounds "safer"; choose by **data contract**: which data may drop, who owns rejected data, and how recovery works.

## 5. Choosing Overflow Policies by Business Workload

| Workload | Priority | Recommended Starting Choice | Reason |
|---|---|---|---|
| Real-time dashboard telemetry, old samples expendable | Latest values | `drop-head` + sensible TTL | Stale samples lose value; avoid multi-hour backlogs. |
| Sensor alerts / audit logs requiring every event | Never silently lose events | `reject-publish` + durable producer outbox | Preserves old messages; upstream holds new ones until accepted. |
| Orders / payments / fulfillment | Accepted tasks must finish or hand off safely | `reject-publish` + confirms + outbox + consumer idempotency | Protects queued work; controlled rejection defends resources. |
| Deferrable analytics needing inspection of excess items | Quarantine/replay space | Classic `reject-publish-dlx` + monitored DLX | Protects existing backlog while parking excess items for review. |
| Quorum queue needing at-least-once dead-lettering | Prevent lost dead-letters if DLQ fails | `reject-publish` + DLX + `dead-letter-strategy=at-least-once` | Quorum lacks `reject-publish-dlx`; at-least-once strategy has specific rules. |
| Long-retention / high-throughput event streams | Time/size-based log retention | Evaluate **RabbitMQ Streams** or an event store | Queue overflow doesn't replace log/retention architecture. |

These are **starting points**, not rigid mandates. For example, fire-alarm telemetry must not be dismissed as "expendable old samples" simply because someone labels it telemetry. Protect critical events before optimizing queue RAM.

### 5.1 A Helpful Decision Question

> **When the producer sends M3 into a queue holding at most two messages, does the business want to keep M1/M2 or M3? If M3 is rejected, who owns storing and re-emitting M3?**

The answer must address **producer retries/outbox**, **consumer SLAs**, **DLX/replay**, and **operations**—not stop at one `overflow` parameter.

## 6. Configuring Limits via Policy — Operationally Recommended

RabbitMQ recommends **policies** for queue limits: they apply and change dynamically without embedding hardcoded arguments in queue-declaration code. In labs, choose patterns **matching only your lab queues**; never use broad `.*` regexes on shared vhosts.

### 6.1 Message-Count Policy

```bash
rabbitmqctl set_policy -p / lab-flow-010-reject \
  '^lab\.flow\.010\.policy\.q$' \
  '{"max-length":2,"overflow":"reject-publish"}' \
  --apply-to queues
```

Breakdown:

- `-p /`: test vhost (substitute your assigned vhost).
- `lab-flow-010-reject`: policy name.
- Regex matches **exactly one** defined queue.
- `max-length=2`: limits to two messages per queue semantics.
- `overflow=reject-publish`: rejects new publishes at limit and can send publisher NACK.
- `--apply-to queues`: target entity type.

Applying a policy to a queue already holding messages can immediately alter retention/overflow; test on lab queues first, and never lower limits on live production queues holding critical events without a rollback/replay plan.

### 6.2 Total Body-Bytes Policy

```bash
rabbitmqctl set_policy -p / lab-flow-010-bytes \
  '^lab\.flow\.010\.bytes\.q$' \
  '{"max-length-bytes":1048576,"overflow":"reject-publish"}' \
  --apply-to queues
```

Limiting **both message count and bytes**:

```bash
rabbitmqctl set_policy -p / lab-flow-010-both \
  '^lab\.flow\.010\.bounded\.q$' \
  '{"max-length":5000,"max-length-bytes":10485760,"overflow":"reject-publish"}' \
  --apply-to queues
```

Whichever limit hits first triggers overflow. Sample real body sizes before picking byte caps; never rely solely on average payload sizes if huge outliers occur.

### 6.3 Inspecting Policies and Effective Configuration

```bash
rabbitmqctl list_policies -p /
rabbitmqctl list_operator_policies -p /

rabbitmqctl list_queues -p / \
  name type arguments policy operator_policy \
  messages_ready message_bytes_ready
```

In Management UI: **Admin / Policies** shows policies; **Queues and Streams → select queue** shows active policy, operator policy, arguments, and metrics. Available CLI columns vary by broker version—check your node's tools.

**A queue normally applies only the single highest-priority matching regular policy**, rather than merging all matching regular policies. Check priorities and regexes whenever other policies exist so you don't accidentally wipe out unrelated keys (TTL, DLX, delivery-limit).

### 6.4 Operator Policies — Operations Safety Guardrails

Operator policies enforce guardrails on `max-length`/`max-length-bytes` and permitted attributes:

```bash
rabbitmqctl set_operator_policy -p / lab-flow-010-guardrail \
  '^lab\.flow\.010\.' \
  '{"max-length":10000,"max-length-bytes":20971520}' \
  --apply-to queues
```

When regular and operator policies both specify a numeric threshold, RabbitMQ typically enforces the **more conservative value** (e.g., the smaller limit). For `overflow`, operator policy precedence follows specific rules. Never assume "smaller always wins" for every key—verify parameter semantics.

**Privilege note:** `set_policy`/`set_operator_policy` require administrative rights. Run only on authorized lab vhosts; never ask users to apply operator guardrails across all of production just for an exercise.

### 6.5 Declaration Arguments and Precedence Rules

Declaring a queue via Java Client:

```java
Map<String, Object> args = Map.of(
    "x-queue-type", "classic",
    "x-max-length", 2,
    "x-max-length-bytes", 1024 * 1024,
    "x-overflow", "reject-publish"
);

channel.queueDeclare(
    "lab.flow.010.argument.q",
    true, false, false, args);
```

Key caveats:

- Queue arguments are **locked on declaration** for many attributes; changing them on an existing queue triggers `406 PRECONDITION_FAILED` for inequivalent arguments.
- **Regular policies vs. x-arguments:** for many keys, x-arguments win; when numeric length limits are set in both, the **smaller effective bound** can apply. Applications cannot override operator policies.
- **Quorum queues** have specific precedence differences—notably, policy `overflow` takes precedence over client arguments; always verify effective config instead of assuming uniform precedence across queue types.
- **Operator policies** enforce guardrails regardless of client x-arguments or regular policies.
- **Never use x-arguments to try converting queue types in place**: classic and quorum differ fundamentally in storage; migrate with dedicated topology/consumer plans.

Policy rules can vary by **RabbitMQ version, queue type, and key**; consult [RabbitMQ Policies](https://www.rabbitmq.com/docs/policies) for exact cases.

## 7. Quorum Queues: Important Exceptions

Never mechanically assume classic queue behavior applies to quorum queues.

### 7.1 Supported Overflow Modes

Per RabbitMQ documentation:

- Quorum queues support **`drop-head`** and **`reject-publish`**.
- Quorum queues **do not support `reject-publish-dlx`**.
- Under `reject-publish`, quorum queues **can briefly overshoot the limit by a few messages** because publisher channels are notified asynchronously while in-flight messages are already en route. Never treat `max-length` as an exact instantaneous ceiling.

For instance, a quorum queue with `max-length=1000` and `overflow=reject-publish` receiving concurrent publishes may exceed 1000 slightly before rejections stabilize. Never size capacity down to zero spare bytes at 1000.

### 7.2 Delayed Retries and Dead-Letter Pending Affect Limits

Quorum queues also count **delayed messages** and **messages awaiting at-least-once dead-letter transfer** toward length control, while consumer Unacked deliveries are excluded similarly. Thus a quorum queue with low Ready can still hit its limit if delayed/retained backlogs are high.

When diagnosing, inspect queue metrics, DLX pending, delayed retries, and resource alarms—not `messages_ready` alone.

### 7.3 At-Least-Once Dead-Lettering Requires `reject-publish`

To retain dead-lettered messages in a quorum queue until the target queue confirms receipt, RabbitMQ provides `dead-letter-strategy=at-least-once`, subject to queue type, broker version/feature flags, and topology conditions. Illustrative policy:

```bash
rabbitmqctl set_policy -p / lab-flow-010-quorum-dlx \
  '^lab\.flow\.010\.quorum\.q$' \
  '{"max-length":2000,
    "overflow":"reject-publish",
    "dead-letter-exchange":"lab.flow.010.quorum.dlx",
    "dead-letter-strategy":"at-least-once"}' \
  --apply-to quorum_queues
```

**Critical requirement:** quorum at-least-once dead-lettering requires `overflow=reject-publish`. With `drop-head`, the broker falls back to `at-most-once`; switching from `at-least-once` to `at-most-once` while dead-lettered messages await confirmation risks losing them. Verify version/feature flag requirements and target queues before enabling.

**Limitations:** at-least-once dead-lettering consumes extra resources, builds retained messages if the DLQ fails, and can push the source queue into `max-length`. Never treat it as a "zero data loss under any cluster fault" guarantee. Publishers still must handle NACKs at limit, consumers still need idempotency, and ops still need alerts.

### 7.4 Quorum Delivery Limit Differs from Queue Length Limit

`delivery-limit` caps failed/redelivered attempts per version semantics; it is **distinct** from `max-length` backlog caps. A message dead-lettered for exceeding `delivery-limit` differs in cause from Ready-queue overflow. When investigating DLQs, inspect `x-death`/headers, delivery-limit, TTL, and overflow together.

## 8. Overflow and Publisher Confirms: Four Misconceptions to Avoid

### 8.1 Confirm ACK Does Not Mean Messages Stay in the Queue Forever

With `drop-head` and `max-length=2`, the broker can ACK all three publishes, yet immediately after the third publish, **the first message was evicted**. Publisher confirm confirms **publish acceptance**, not infinite retention overriding queue policies.

### 8.2 Confirm NACK Can Coexist with Partial Routing Success

With a topic exchange routing to queues A and B:

```text
Publish order.created
  ├── Queue A: space available → accepts message
  └── Queue B: full, reject-publish → rejects message

Publisher: receives confirm NACK for this publish
```

If the producer retries the event to the whole exchange, Queue A **receives a second copy**. Consumers on A must deduplicate by `eventId`; achieving reliable multi-queue fanout needs tailored recovery/idempotency. Never assume NACK means zero queues received the message.

### 8.3 `basic.return(NO_ROUTE)` Is Not Overflow NACK

- `basic.return` with `mandatory=true` indicates **no queue matched** per routing/alternate-exchange semantics.
- `basic.nack` under `reject-publish` indicates **a target queue is full**, even when exchange and bindings are completely valid.
- Publishing to a **missing exchange** closes the channel with `404 NOT_FOUND`—a protocol error, not normal overflow return.
- Consumer `basic.nack` is a **consumer rejecting a delivery**, not a publisher confirm NACK.

Each signal requires separate metrics and handling; never lump every error under "RabbitMQ full."

### 8.4 Retries Must Keep Event ID and Payload Stable

When a publisher gets NACK or times out awaiting confirm, typical data preservation looks like:

```text
Business DB transaction
  → insert publisher_outbox(eventId, payload, PENDING)
  → publisher sends
  → confirm ACK and routed → mark CONFIRMED
  → NACK / timeout / connection close → keep PENDING/UNKNOWN
  → retry with backoff using SAME eventId
  → consumer dedupes eventId inside business transaction
```

**An outbox alone does not eliminate duplicates:** if the broker accepted a publish yet the confirm or DB outbox update was lost, retrying re-inserts the event into the queue. Hence critical queues require idempotent consumers regardless of overflow policy.

## 9. Java 17 Lab: Three Queues with the Same Limit, Three Outcomes

This lab uses **RabbitMQ Java Client** and **Maven** to publish to **classic** queues with `x-max-length=2`. Distinct queue names let you observe each overflow strategy without purging other queues.

### 9.1 Topology and Run Modes

```mermaid
flowchart TB
    P["Java Publisher\nPublisher confirms enabled"] -->|"default exchange"| D[("lab.flow.010.drop.q\nmax=2, drop-head")]
    P -->|"default exchange"| R[("lab.flow.010.reject.q\nmax=2, reject-publish")]
    P -->|"default exchange"| X[("lab.flow.010.reject-dlx.q\nmax=2, reject-publish-dlx")]
    D -->|"evicted head message"| DLX{"lab.flow.010.dlx"}
    X -->|"new rejected message"| DLX
    DLX --> DLQ[("lab.flow.010.dead.q")]
    P -->|"fanout multi-route test"| E{"lab.flow.010.multi"}
    E --> R
    E --> O[("lab.flow.010.other.q\nunbounded demo")]
```

| Resource | Queue Type | Length Limit | Overflow | DLX |
|---|---|---:|---|---|
| `lab.flow.010.drop.q` | classic | 2 | `drop-head` | `lab.flow.010.dlx` |
| `lab.flow.010.reject.q` | classic | 2 | `reject-publish` | Not configured in lab |
| `lab.flow.010.reject-dlx.q` | classic | 2 | `reject-publish-dlx` | `lab.flow.010.dlx` |
| `lab.flow.010.dead.q` | classic | No length limit in lab | Default | — |
| `lab.flow.010.other.q` | classic | No length limit in lab | Default | — |

All messages are synthetic JSON. Never use personal data. Practice solely on a test vhost.

**Commands:**

| Mode | Purpose |
|---|---|
| `setup` | Declare exchanges, bindings, and queues. Does not delete existing data. |
| `demo-drop` | Publish M1/M2/M3 to `drop-head` queue, awaiting confirm each time. |
| `demo-reject` | Publish M1/M2/M3 to `reject-publish` queue, awaiting confirm each time. |
| `demo-reject-dlx` | Publish M1/M2/M3 to `reject-publish-dlx` queue, awaiting confirm each time. |
| `demo-multi` | Publish one message to the fanout exchange bound to reject (must be full) and other queues; shows partial routing success. |
| `inspect` | Print Ready and consumer subscription counts via passive declaration. |
| `drain <alias>` | **Consume/ACK** messages from that specific lab queue after observation to print bodies — use only when intentionally verifying. |

### 9.2 Environment Setup

- RabbitMQ AMQP listener at `127.0.0.1:5672` (or a test broker you manage).
- Java 17+, Maven 3.9+, RabbitMQ `configure/read/write` permissions in the test vhost.
- RabbitMQ Management Plugin if viewing UI/HTTP API.
- Ensure **no queue with the same name and different arguments exists**, avoiding `406 PRECONDITION_FAILED`.
- Ensure no stray consumers read these lab queues mid-test, or Ready drops before hitting limits.
- Ensure no shared-environment operator policy overrides lab x-arguments; verify effective policies upfront.

**Warning:** after one run, queues remain full. Re-running produces different results, which is expected. Use `drain` solely to empty **your own** lab queues after capturing required evidence.

### 9.3 Maven Project Structure

```text
rabbitmq-overflow-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── QueueOverflowLab.java
```

**`pom.xml`**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>rabbitmq-overflow-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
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

Dependency versions are illustrative; real projects should use managed versions verified for compatibility/security. The lab uses classic queues because quorum queues do not support `reject-publish-dlx`.

### 9.4 Complete `QueueOverflowLab.java` Code

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QueueOverflowLab {

    private static final String PREFIX = "lab.flow.010.";
    private static final String DROP = PREFIX + "drop.q";
    private static final String REJECT = PREFIX + "reject.q";
    private static final String REJECT_DLX = PREFIX + "reject-dlx.q";
    private static final String DEAD = PREFIX + "dead.q";
    private static final String OTHER = PREFIX + "other.q";
    private static final String DLX = PREFIX + "dlx";
    private static final String MULTI = PREFIX + "multi";

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank()
                ? fallback : value;
    }

    private static ConnectionFactory connectionFactory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "guest"));
        cf.setPassword(env("RABBITMQ_PASS", "guest"));

        // Explicitly manage each lab run.
        cf.setAutomaticRecoveryEnabled(false);
        return cf;
    }

    private static Map<String, Object> limitedArgs(
            String overflow, boolean withDeadLetter) {

        Map<String, Object> args = new HashMap<>();
        args.put("x-queue-type", "classic");
        args.put("x-max-length", 2);
        args.put("x-overflow", overflow);

        if (withDeadLetter) {
            args.put("x-dead-letter-exchange", DLX);
            args.put("x-dead-letter-routing-key", "overflow");
        }
        return args;
    }

    private static void setup(Channel channel) throws Exception {
        channel.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);
        channel.queueDeclare(
                DEAD, true, false, false, null);
        channel.queueBind(DEAD, DLX, "overflow");

        channel.queueDeclare(
                DROP, true, false, false,
                limitedArgs("drop-head", true));

        channel.queueDeclare(
                REJECT, true, false, false,
                limitedArgs("reject-publish", false));

        channel.queueDeclare(
                REJECT_DLX, true, false, false,
                limitedArgs("reject-publish-dlx", true));

        channel.queueDeclare(
                OTHER, true, false, false, null);

        channel.exchangeDeclare(
                MULTI, BuiltinExchangeType.FANOUT, true);
        channel.queueBind(REJECT, MULTI, "");
        channel.queueBind(OTHER, MULTI, "");

        System.out.println("Lab topology ready.");
    }

    private static AMQP.BasicProperties properties(String messageId) {
        return new AMQP.BasicProperties.Builder()
                .deliveryMode(2)
                .contentType("application/json")
                .contentEncoding("UTF-8")
                .messageId(messageId)
                .build();
    }

    // Send one publish per channel so confirm results
    // cannot mix across messages. Not optimized for throughput.
    private static void sendOne(
            Connection connection,
            String exchange,
            String routingKey,
            String id,
            int sequence) throws Exception {

        try (Channel channel = connection.createChannel()) {
            channel.confirmSelect();

            AtomicBoolean returned = new AtomicBoolean(false);

            channel.addReturnListener(message -> {
                returned.set(true);
                System.err.println("BASIC.RETURN id="
                        + message.getProperties().getMessageId()
                        + ", reason=" + message.getReplyText());
            });

            String json = """
                    {"eventId":"%s","sequence":%d}
                    """.formatted(id, sequence).trim();

            channel.basicPublish(
                    exchange,
                    routingKey,
                    true, // mandatory: if unroutable, broker returns
                    properties(id),
                    json.getBytes(StandardCharsets.UTF_8));

            try {
                // true = publisher confirms ACKed;
                // false = publisher NACK occurred.
                boolean ack = channel.waitForConfirms(5_000);

                String result = ack ? "ACK" : "NACK";
                System.out.println("PUBLISH " + id
                        + " -> publisher confirm " + result
                        + ", returned=" + returned.get());

                if (!ack) {
                    System.out.println(
                            "DO NOT treat as successful publish. "
                            + "Producer must retain/retry event safely.");
                }

            } catch (TimeoutException e) {
                System.err.println("PUBLISH " + id
                        + " -> UNKNOWN, confirm timeout; "
                        + "do not assume message lost.");
            }
        }
    }

    private static String queueFor(String mode) {
        return switch (mode) {
            case "demo-drop", "drop" -> DROP;
            case "demo-reject", "reject" -> REJECT;
            case "demo-reject-dlx", "reject-dlx" -> REJECT_DLX;
            case "dead" -> DEAD;
            case "other" -> OTHER;
            default -> throw new IllegalArgumentException(
                    "Unknown queue alias: " + mode);
        };
    }

    private static void publishThree(
            Connection connection, String mode) throws Exception {

        String queueName = queueFor(mode);
        System.out.println("Publishing M1..M3 to " + queueName);

        for (int i = 1; i <= 3; i++) {
            String id = mode + "-M" + i;
            // Default exchange routes by exact queue name.
            sendOne(connection, "", queueName, id, i);
        }
    }

    private static void demoMulti(Connection connection)
            throws Exception {

        System.out.println(
                "Before demo-multi, fill REJECT with demo-reject.");
        System.out.println(
                "Fanout routes to REJECT and OTHER.");
        sendOne(connection, MULTI, "", "multi-M4", 4);

        System.out.println(
                "Inspect both queues: publisher may get NACK "
                + "even though OTHER received a copy.");
    }

    private static void inspect(Channel channel) throws Exception {
        String[] queues = {
                DROP, REJECT, REJECT_DLX, DEAD, OTHER
        };

        for (String queueName : queues) {
            // Passive declare is read-only; does not create queue.
            AMQP.Queue.DeclareOk info =
                    channel.queueDeclarePassive(queueName);

            System.out.printf(
                    "%s: Ready=%d, Consumers=%d%n",
                    info.getQueue(),
                    info.getMessageCount(),
                    info.getConsumerCount()
            );
        }

        System.out.println(
                "Ready is NOT Total; see UI/CLI/API for "
                + "Unacked, message_bytes_ready and policies.");
    }

    // Has side effects: use ONLY on LAB queues
    // after capturing evidence and wanting to inspect payloads.
    private static void drainLabQueue(Channel channel, String alias)
            throws Exception {

        String queueName = queueFor(alias);

        // Guard: queueFor returns only PREFIX-scoped names.
        if (!queueName.startsWith(PREFIX)) {
            throw new IllegalStateException("Not a lab queue");
        }

        int count = 0;
        while (count < 100) {
            GetResponse delivery = channel.basicGet(
                    queueName, false);

            if (delivery == null) {
                break;
            }

            String body = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);

            System.out.println("DRAIN " + queueName + " -> " + body);

            // ACK removes delivery from queue.
            channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
            count++;
        }

        System.out.println(
                "Drained and ACKed " + count + " lab messages");
    }

    private static void usage() {
        System.out.println("""
                Usage:
                  QueueOverflowLab setup
                  QueueOverflowLab demo-drop
                  QueueOverflowLab demo-reject
                  QueueOverflowLab demo-reject-dlx
                  QueueOverflowLab demo-multi
                  QueueOverflowLab inspect
                  QueueOverflowLab drain drop|reject|reject-dlx|dead|other
                """);
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 1 || args.length > 2) {
            usage();
            return;
        }

        String mode = args[0];

        if (mode.equals("drain")) {
            if (args.length != 2) {
                usage();
                return;
            }
        } else if (args.length != 1) {
            usage();
            return;
        }

        try (Connection connection =
                     connectionFactory().newConnection();
             Channel channel = connection.createChannel()) {

            switch (mode) {
                case "setup" -> setup(channel);

                case "demo-drop",
                     "demo-reject",
                     "demo-reject-dlx" ->
                        publishThree(connection, mode);

                case "demo-multi" -> demoMulti(connection);

                case "inspect" -> inspect(channel);

                case "drain" -> drainLabQueue(channel, args[1]);

                default -> usage();
            }
        }
    }
}
```

### 9.5 Java Code Analysis

- `setup` creates **three classic queues** covering all three overflow strategies. `reject-publish-dlx` requires a target DLX and binding to observe dead-lettered messages.
- `sendOne` opens **one channel per publish** with `channel.confirmSelect()`, then `channel.waitForConfirms(5_000)`. This is slow yet avoids sequence/correlation confusion in the lab. Production should use async/batched confirms.
- `waitForConfirms(5_000)` returns `true` when confirms ACK, `false` on NACK, or throws `TimeoutException` if unsettled in time. Timeout is **`UNKNOWN`**, not a guaranteed NACK.
- `mandatory=true` distinguishes **unroutable** (`basic.return`). Because the lab uses the default exchange to existing queues, returns normally stay false.
- `demo-multi` publishes to a **fanout exchange** with two bindings; when `REJECT` is full, publishing can NACK even though `OTHER` still accepts the message.
- `inspect` uses passive declare, printing only Ready and consumer count. **Never** treat it as Total or disk usage.
- `drain` performs **real consumption/ACK** on the lab queue—it is not read-only. Never run it before recording your evidence.
- `demo-drop` receiving ACKs for all three publishes does not promise retaining M1. `demo-reject` gets NACK for the excess message; real publishers retain events to retry while the lab just logs.
- Messages use delivery mode 2 and durable queues, yet lack full publisher outboxes and consumer inboxes. This code illustrates overflow, **not a loss-proof production publisher**.

### 9.6 Why Pick Classic Queues for This Lab?

Quorum queues do not support `reject-publish-dlx`, include retained/delayed semantics, and can briefly overshoot `reject-publish` limits under concurrency. Using quorum for all three demo queues would break equivalent behavior across modes. After mastering classic behavior, test quorum on **separate lab queues** using only `drop-head` or `reject-publish` and observe overshoot under concurrent sends.

## 10. Running the Lab and Expected Outcomes

### 10.1 Setting Environment Variables

Defaults connect to `127.0.0.1:5672`, vhost `/`, `guest/guest`. Default RabbitMQ restricts `guest` to loopback. For dedicated test accounts:

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

In production, use TLS, secret managers, and least-privilege vhost permissions; never embed passwords in source code. Commands below assume your working directory contains `pom.xml`.

### 10.2 Setup Topology

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=setup
```

Expected:

```text
Lab topology ready.
```

If `406 PRECONDITION_FAILED` occurs, a queue with the same name and different arguments already exists. Never auto-delete queues holding others' data; inspect the vhost and rename lab queues in code if needed.

### 10.3 Testing `drop-head` with Three Publishes

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=demo-drop

mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=inspect
```

Assuming `DROP` starts empty with no consumers, effective policy matches code, and broker confirms succeed:

```text
PUBLISH demo-drop-M1 -> publisher confirm ACK
PUBLISH demo-drop-M2 -> publisher confirm ACK
PUBLISH demo-drop-M3 -> publisher confirm ACK

lab.flow.010.drop.q: Ready=2
lab.flow.010.dead.q: Ready=1  (because M1 was dead-lettered)
```

Remaining in source queue: **M2, M3**. Evicted M1 is dead-lettered via DLX and arrives in `DEAD` under normal setup.

**Warning:** if the DLX is missing or bindings changed, M1 can be lost rather than reaching the DLQ. Publisher confirm ACK for M3 **does not** confirm the DLQ stored M1.

To inspect bodies after saving evidence:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args="drain drop"
```

`drain` **ACKs and removes messages from the lab queue**. It is not a non-destructive "peek."

### 10.4 Testing `reject-publish` with Three Publishes

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=demo-reject

mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=inspect
```

Assuming `REJECT` starts empty:

```text
PUBLISH demo-reject-M1 -> publisher confirm ACK
PUBLISH demo-reject-M2 -> publisher confirm ACK
PUBLISH demo-reject-M3 -> publisher confirm NACK

lab.flow.010.reject.q: Ready=2
```

Source queue holds **M1 and M2**; M3 is rejected and excluded from the source queue. This is not `NO_ROUTE`: exchange and queue both exist. With no consumer running, M1/M2 stay Ready.

If a real publisher fails to keep M3 in an outbox or handle NACK, M3 is **lost from business flow**. The lab only logs; production needs durable retry/backoff.

### 10.5 Testing `reject-publish-dlx` with Three Publishes

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=demo-reject-dlx

mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=inspect
```

Assuming `REJECT_DLX` starts empty:

```text
PUBLISH demo-reject-dlx-M1 -> publisher confirm ACK
PUBLISH demo-reject-dlx-M2 -> publisher confirm ACK
PUBLISH demo-reject-dlx-M3 -> publisher confirm NACK

lab.flow.010.reject-dlx.q: Ready=2
lab.flow.010.dead.q: Ready increases by 1 (M3)
```

Source holds **M1/M2** while rejected **M3** is dead-lettered if the DLX/binding target works. Since `DEAD` is shared in the demo, running `drop-head` earlier means the DLQ holds both **M1 from drop** and **M3 from reject-dlx**. Observe the **delta**, not an absolute count of 1.

### 10.6 Scenario: One Queue Rejects, Peer Queue Still Receives

After `demo-reject` fills `REJECT`, run:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=demo-multi

mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=inspect
```

Assuming `REJECT` stays full and `OTHER` has no consumer draining messages:

```text
Fanout:
  lab.flow.010.reject.q: already full -> does not receive multi-M4
  lab.flow.010.other.q: space available -> can receive multi-M4

PUBLISH multi-M4 -> publisher confirm NACK
```

**Conclusion:** a publisher-side NACK can reflect **one rejecting queue**, even while another queue accepted the message. Retrying to the whole exchange delivers another copy to `OTHER`. That is why every consumer needs idempotency.

### 10.7 Equivalent PowerShell Commands

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueOverflowLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.QueueOverflowLab" "-Dexec.args=demo-drop"

mvn -q compile exec:java "-Dexec.mainClass=demo.QueueOverflowLab" "-Dexec.args=demo-reject"

mvn -q compile exec:java "-Dexec.mainClass=demo.QueueOverflowLab" "-Dexec.args=demo-reject-dlx"

mvn -q compile exec:java "-Dexec.mainClass=demo.QueueOverflowLab" "-Dexec.args=demo-multi"

mvn -q compile exec:java "-Dexec.mainClass=demo.QueueOverflowLab" "-Dexec.args=inspect"

mvn -q compile exec:java "-Dexec.mainClass=demo.QueueOverflowLab" "-Dexec.args=drain drop"
```

**Note:** arguments containing spaces like `"-Dexec.args=drain drop"` must be quoted as shown in PowerShell.

### 10.8 Acceptance Matrix

| Mode and Precondition | Source Ready After 3 Publishes | Source Retains | M3 Publisher Confirm | DLQ Delta |
|---|---:|---|---|---|
| `drop-head`, empty queue pre-test | 2 | M2, M3 | Usually ACK | +1: M1 if DLX succeeds |
| `reject-publish`, empty queue pre-test | 2 | M1, M2 | NACK | +0 absent other flows |
| `reject-publish-dlx`, empty queue pre-test | 2 | M1, M2 | NACK | +1: M3 if DLX succeeds |
| Fanout to full REJECT + open OTHER | REJECT keeps M1/M2 | OTHER gets multi-M4 | NACK | None from REJECT policy alone |

Table assumes classic queues, zero consumers, x-argument limit=2, and no interfering policies. On quorum queues, never expect `reject-publish-dlx` or strict limits under concurrent sends.

## 11. Spring AMQP: Queue Limits, Correlated Confirms, and Handling NACKs

In Spring Boot applications, two configuration patterns apply:

- **Production:** operations apply RabbitMQ policies for `max-length`/`overflow`, while the app declares stable topology; inspect effective policies and operator policies.
- **Lab:** declare a `Queue` bean with fixed arguments to see overflow clearly.

### 11.1 Declaring a Queue with Arguments in the Lab

```java
import java.util.Map;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OverflowLabTopologyConfig {

    @Bean
    Queue boundedSpringQueue() {
        return new Queue(
                "lab.flow.010.spring.reject.q",
                true,  // durable
                false, // exclusive
                false, // autoDelete
                Map.of(
                    "x-queue-type", "classic",
                    "x-max-length", 2,
                    "x-overflow", "reject-publish"
                )
        );
    }
}
```

When `RabbitAdmin`/`AmqpAdmin` is enabled on the right connection factory, Spring declares queue beans per lifecycle. In projects disabling auto-declaration, pre-provision queues before starting publishers.

**Note:** if a queue with the same name already exists with differing arguments, redeclaring causes `406 PRECONDITION_FAILED` and closes the channel. Dynamic limit tuning in production should use policies instead of repeatedly altering x-arguments in code.

### 11.2 Enabling Correlated Publisher Confirms and Mandatory Returns

`application.yml` example:

```yaml
spring:
  rabbitmq:
    host: 127.0.0.1
    port: 5672
    virtual-host: /
    username: lab-admin
    password: ${RABBITMQ_PASS}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`${RABBITMQ_PASS}` must be supplied via Spring Boot secrets/env config; **never** commit real passwords into repositories. Production requires TLS, secret managers, and least privilege.

- `publisher-confirm-type=correlated` correlates ACK/NACK with logical events.
- `publisher-returns=true`, `mandatory=true` detects unroutable messages.
- Confirm ACK is not consumer ACK and does not guarantee retention if `drop-head` evicts messages.

### 11.3 Handling Confirms and `UNKNOWN` Outcomes

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class BoundedQueuePublisher {

    private final RabbitTemplate template;

    public BoundedQueuePublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishFromOutbox(
            String eventId, String payloadJson) throws Exception {

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(
                MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding("UTF-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
                payloadJson.getBytes(StandardCharsets.UTF_8), props);

        CorrelationData correlation = new CorrelationData(eventId);

        // Default exchange; queue name is routing key.
        template.send(
                "",
                "lab.flow.010.spring.reject.q",
                message,
                correlation);

        try {
            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(5, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                // One cause is queue full with reject-publish.
                // Outbox record must stay for backoff retry.
                throw new IllegalStateException(
                        "PUBLISH NACK: " + confirm.getReason());
            }

            if (correlation.getReturned() != null) {
                throw new IllegalStateException(
                        "UNROUTABLE: "
                        + correlation.getReturned().getReplyText());
            }

            System.out.println(
                    "Broker confirmed eventId=" + eventId);

        } catch (TimeoutException e) {
            // Timeout = uncertain whether broker received it.
            // Retry with same event ID; never generate a new UUID.
            throw new IllegalStateException(
                    "Publish result UNKNOWN: " + eventId, e);
        }
    }
}
```

This illustrates `CorrelationData` in Spring AMQP with correlated confirms. It omits DB outbox tables, claim/lease logic, retry budgets, connection shutdown handling, and durable state transitions. High-throughput publishers should bound outstanding confirms and avoid heavy DB I/O on callback threads.

### 11.4 Consumer Prefetch Differs from Ready Limits

Listener configuration:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FlowListenerConfig {

    @Bean("boundedConsumerFactory")
    SimpleRabbitListenerContainerFactory boundedFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        return factory;
    }
}
```

With `@RabbitListener(queues="lab.flow.010.spring.reject.q", containerFactory="boundedConsumerFactory")`, prefetch bounds consumer **Unacked** deliveries while `max-length` bounds **Ready/delayed** per queue type. These two parameters do not combine into a single hard cap on total messages.

**Never enable autoAck** merely to keep Unacked at 0 for important business work; Spring `AcknowledgeMode.AUTO` ACKs after listener success, whereas Java Client `autoAck=true` tells the broker not to wait for app ACKs. Consumers must still commit before ACKing and handle redeliveries idempotently.

## 12. Observing Overflow via Management UI, CLI, and HTTP API

### 12.1 Management UI

In RabbitMQ Management UI (typically `http://127.0.0.1:15672`), select the right vhost → **Queues and Streams** → open the lab queue.

| Field | Meaning |
|---|---|
| **Queue type** | Classic vs. quorum; tells which overflow modes are supported. |
| **Arguments / regular policy / operator policy** | Confirms effective limits, overflow, and DLX config. |
| **Ready** | Messages awaiting delivery; used with limits per queue semantics. |
| **Unacked** | Delivered, awaiting consumer ACK; not added directly into Ready limit. |
| **Total** | Snapshot total backlog; can exceed max-length due to Unacked. |
| **Message bytes ready** | Total Ready body bytes; differs from actual disk usage. |
| **Publish/confirm/return rates** | Shows producer send volume and ACK/NACK/NO_ROUTE outcomes. |
| **DLQ depth** | Tracks evicted/dead-lettered messages needing attention. |
| **Consumer count / ack rate** | Consumption capacity and backlog drain speed. |

Note: Ready dropping does not prove consumers processed those messages. It could stem from TTL, eviction, reject/dead-lettering, purging, or other policies. Always correlate publisher logs, DLQs, and business commits.

### 12.2 CLI

```bash
rabbitmqctl list_policies -p /
rabbitmqctl list_operator_policies -p /

rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged \
  messages message_bytes_ready consumers

rabbitmqctl list_queues -p / \
  name arguments policy operator_policy
```

If RabbitMQ runs inside Docker container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged \
  messages message_bytes_ready
```

CLI columns/formats vary by version; verify against your test broker. Never compare a same-named queue from a different vhost.

### 12.3 HTTP API

URL-encode vhost `/` as `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.flow.010.reject.q"
```

Abbreviated JSON excerpt:

```json
{
  "name": "lab.flow.010.reject.q",
  "vhost": "/",
  "type": "classic",
  "messages_ready": 2,
  "messages_unacknowledged": 0,
  "messages": 2,
  "arguments": {
    "x-queue-type": "classic",
    "x-max-length": 2,
    "x-overflow": "reject-publish"
  }
}
```

This is an excerpt, not a full response. Similarly inspect policies:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/policies/%2F"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/operator-policies/%2F"
```

HTTP `401/403` errors indicate Management API permissions, not queue overflow.

### 12.4 Four Mandatory Evidence Layers During Testing

1. **Effective configuration:** queue type, max-length/max-length-bytes, overflow, DLX, and policies.
2. **Broker state:** Ready, Unacked, Total, bytes ready, DLQ depth.
3. **Publisher outcomes:** ACK/NACK, mandatory return, timeout/UNKNOWN, attempts, and event IDs.
4. **Business/downstream:** consumer processing/dedupe, transaction state, outbox pending, and SLAs.

**Queue Ready=0 does not prove all messages finished business processing.** Consumers may hold them Unacked, messages may have dropped/expired, or ACKs occurred after durable handoff to an outbox.

## 13. Capacity Planning: Choosing Limits by Rate, Bytes, and SLA

### 13.1 Do Not Size by "Average Messages per Day"

Measure these before picking limits:

- `λ_peak`: peak publish rate and burst profile.
- `μ_sustained`: consumer throughput **ACKed after business completion**, not raw `basic.consume` delivery rate.
- `T_burst`: duration when `λ > μ`.
- `T_recovery`: time needed for downstream DB/services to recover.
- `S_body`: p50/p95/p99 body sizes and largest outliers.
- `RPO/RTO/SLO`: data-loss tolerance and max acceptable processing delay.
- **Queue type:** classic/quorum, replication, retained dead-letter messages, and disk headroom.

Estimation model:

\[
B_{\mathrm{growth}}
\approx \max(0,\lambda_{\mathrm{peak}}-\mu_{\mathrm{sustained}})
 \times T_{\mathrm{burst}}
\]

This is a **preliminary sizing tool**, not a guarantee RabbitMQ holds that exact count. For byte limits, use size distributions rather than multiplying by one fixed average; disk footprints always include metadata/overhead/replication beyond body bytes.

When choosing `max-length` and `max-length-bytes`, reserve **headroom** for bursts, retries, failovers, and recovery windows. On quorum queues, `reject-publish` can slightly overshoot under concurrent in-flight publishes.

### 13.2 Reference Alert Thresholds

| Level | Suggested Signal | Action |
|---|---|---|
| Early watch | Ready nears ~70% of limit, backlog age rises | Check consumer ACK rate, DB/API latency, publish rate, outbox. |
| High warning | Ready or body bytes hit ~85% of limit | Throttle upstream, inspect prefetch/concurrency, capacity, DLQ. |
| Critical | Near ~95%, publisher NACKs or dead-letter surge | Backpressure/circuit breakers, durable retries, escalate incident. |
| Recovery | Ready drops while outbox retries/duplicates climb | Reconcile event IDs, consumer idempotency, SLAs, message loss. |

70/85/95% are **illustrative thresholds**, not RabbitMQ defaults. Backlog growth slope and time-to-full usually matter more than raw ratios alone.

### 13.3 Queue Limits Are Only the Last Line of Defense

```mermaid
flowchart TD
    A["Producer API"] --> G{"Capacity gate / rate limit"}
    G -->|"Accepted"| O[("Durable publisher outbox")]
    O --> P["Publish worker\nbounded in-flight confirms"]
    P --> Q[("RabbitMQ\nbounded queue")]
    Q --> C["Consumer\nprefetch + concurrency"]
    C --> D["Database / downstream"]
    G -->|"Over budget"| L["429 / 503 / defer\nRetry-After per contract"]
    Q -.->|"Overflow NACK"| B["Keep outbox\nretry backoff + jitter"]
    B --> P
```

Proactive throttling should start **before queues fill**:

1. API ingress applies token buckets/capacity gates when business contracts allow rejecting or deferring.
2. Publishers bound **outstanding confirms** and concurrent batches.
3. Outboxes hold unconfirmed events on NACK/timeout/disconnect.
4. Consumer prefetch keeps workers fed without hoarding thousands of Unacked when DB slows.
5. Retries use **exponential backoff + jitter** to avoid retry storms.
6. DLQs/replays enforce quotas; never dump all failed messages back into the source queue simultaneously.

**Never run this as a production producer:**

```java
while (true) {
    channel.basicPublish(exchange, routingKey, properties, body);
    // No confirm waits, no in-flight cap, no backoff.
}
```

It overloads brokers/connections and provides zero knowledge of individual publish outcomes.

## 14. Changing Policies and Safe Rollouts

### 14.1 Pre-Change Checklist

- [ ] Know the exact **vhost, queue name, type**, and policy regex.
- [ ] Verify active policies/operator policies and client x-arguments.
- [ ] Capture Ready/Unacked/Total, message bytes, DLQ depth, and publish/confirm/ACK rates.
- [ ] Know which data may drop; ensure durable retry/replay exists for critical data.
- [ ] Verify producers **actually handle publisher NACKs** before enabling `reject-publish`.
- [ ] Verify target DLQ bindings, permissions, retention, and monitoring if dead-lettering is needed.
- [ ] Assess impact of lowering `max-length` on existing backlog, especially with `drop-head`.
- [ ] For quorum queues, verify at-least-once DLX, compatible overflow, and pending dead-letter counts.
- [ ] Test in staging with matching queue type and broker version, including bursts and downstream outages.
- [ ] Have a rollback plan, change window, and approval from the data-owning domain.

### 14.2 Incremental Rollout

**Prefer narrow policies** applied only after verifying regex matches. Moving from `drop-head` to `reject-publish` with producers lacking outbox/backoff risks losing new work; upgrade producers beforehand or in lockstep.

Sharply lowering limits on queues holding backlog **can trigger immediate eviction or rejection**, depending on mode and timing. Never set limits below current Ready on production queues without knowing which messages will be affected. Never treat purging as standard maintenance.

For quorum queues using `dead-letter-strategy=at-least-once`, switching to `drop-head`/`at-most-once` can drop dead-lettered messages still awaiting confirmation per strategy-switch semantics. Double-check before changing.

### 14.3 Post-Rollout Monitoring

| Symptom | What to Check |
|---|---|
| Sharp rise in publish NACKs | Queue full, slow consumers, publisher retrying too aggressively. |
| `drop-head` causes sudden DLQ spike | Old data evicted under overload; check business loss budget. |
| DLQ stays flat under `reject-publish` | `reject-publish` does not auto-dead-letter; differs from `reject-publish-dlx`. |
| Low Ready yet publisher still gets NACKs (quorum) | Delayed/at-least-once DLX pending, effective policy, in-flight overshoot. |
| Messages sitting unaddressed in DLQ | DLQ retention, manual redrive, dead-letter routing, alerts, access control. |
| Disk/memory alarm despite low max-length | Body limit ignores broker overhead, replication, and logs. |
| Growing pending outbox retries | Publisher holding rejected events while downstream remains down. |
| Subscribers process an event twice | Partial routing + publisher retry or redelivery; check unique event ID/inbox. |

## 15. Common Pitfalls and Diagnostics

| Misconception / Symptom | Root Cause | Resolution |
|---|---|---|
| "`max-length=100` means Total can't exceed 100." | Unacked excluded from Ready limit; quorum also counts delayed/pending. | Inspect Ready, Unacked, queue type, and retained messages. |
| "`max-length-bytes` caps disk usage." | Counts body bytes only, excluding metadata/replication. | Monitor disk usage and broker alarms separately. |
| "`Drop-head` + confirm ACK guarantees zero lost events." | Publish ACK never promises retention past policy limits. | Use only for expendable data, or verify DLX/replay. |
| "`Reject-publish` automatically throttles producers." | Broker returns NACKs; app must react. | Durable outbox, rate limits, backoff, metrics. |
| "NACK means zero queues received it." | One queue rejected while another accepted a copy. | Per-queue consumer idempotency, stable event IDs. |
| "`basic.return` signals a full queue." | Return means unroutable; overflow NACK is separate. | Classify returns, NACKs, and channel closes separately. |
| "Quorum supports `reject-publish-dlx` like classic." | Mode is unsupported. | Use `drop-head`/`reject-publish` and valid quorum DLX strategies. |
| "Queue limits are strictly enforced on quorum." | In-flight overshoot occurs under `reject-publish`. | Keep capacity headroom and producer backpressure. |
| "Having a DLX guarantees zero lost messages." | Dead-letter forwarding has limits and target dependencies. | Verify DLX/bindings, target availability, at-least-once quorum where needed. |
| "Just edit `x-max-length` in code and redeclare." | Mismatched queue arguments fail redeclaration. | Use policies or controlled migration; handle 406. |
| "My regular policy overrides everything." | Operator policies/client args and per-key precedence exist. | Inspect effective arguments/policies/operator policies. |
| "Raising consumer prefetch enlarges queue limits." | Prefetch bounds Unacked, not Ready capacity. | Size concurrency and queue limits independently. |
| "Quorum Ready is low so it can't be full." | Delayed retries/dead-letter pending also count. | Check retained/delayed metrics and DLX health. |
| "Empty queue means all events succeeded." | Could be dropped/TTL/early ACK/outbox pending. | Reconcile business DB, outbox, and DLQ. |
| "Retries should generate a fresh UUID." | Breaks deduplication after partial routing success. | Keep stable event ID + consumer inbox. |
| "When full, just purge." | Deletes Ready data without fixing load/throughput. | Diagnose capacity, backpressure, policies; require audit and approval. |

## 16. Practical Exercises and Acceptance Criteria

### Exercise A — Choosing the Right Policy

Given three workloads:

1. Live sensor temperature readings for a dashboard; old readings expire quickly and another archive stores history.
2. Order events that Fulfillment must process or hold durably.
3. Deferrable analytics jobs where rejected messages should be inspected in a dedicated queue.

Select overflow mode, producer confirm/retry policy, DLX, and monitoring for each workload. Explain why `drop-head` must not be chosen for orders without compensation.

**PASS:** clearly justifies expendable data rules, durable storage, and NACK/DLQ handling.

### Exercise B — Testing All Three Modes

1. `setup` creates the lab queues.
2. Run `demo-drop`; record Ready/confirms and which message lands in the DLQ.
3. Run `demo-reject`; record ACK/NACK and remaining source messages.
4. Run `demo-reject-dlx`; record publisher NACK and DLQ delta.
5. Use `inspect`/Management UI to verify queue types, arguments, and body bytes.
6. After capturing evidence, run `drain` on lab queues to verify final payloads.

**PASS:** observation table matches `drop-head = M2/M3`, `reject = M1/M2`, `reject-dlx = M1/M2 and M3 in DLQ` under Section 10's preconditions.

### Exercise C — Partial Routing Success

1. Ensure `lab.flow.010.reject.q` is full.
2. Run `demo-multi`.
3. Observe confirm NACK.
4. Verify `lab.flow.010.other.q` still received the message despite `reject` rejecting it.
5. Explain why retrying with the same event ID sends a duplicate to `OTHER` and why consumers need unique keys.

**PASS:** never infers from a publish NACK that zero queues received the message.

### Exercise D — Policy-Based Byte Limits

On a **separate lab queue**, apply:

```bash
rabbitmqctl set_policy -p / lab-flow-010-payload-budget \
  '^lab\.flow\.010\.bytes\.q$' \
  '{"max-length-bytes":1048576,"overflow":"reject-publish"}' \
  --apply-to queues
```

Publish varying body sizes; record `message_bytes_ready` and when rejections begin. Explain why body bytes differ from disk bytes and how a single huge message fills the queue despite a low message count.

**PASS:** measures body bytes and effective policies rather than relying on message counts alone.

### Exercise E — How Do Quorum Queues Differ from Classic?

1. List overflow modes supported by quorum queues.
2. Explain why `reject-publish-dlx` cannot be used on quorum.
3. Why can quorum `reject-publish` overshoot briefly?
4. Name delayed/at-least-once DLX pending messages that count toward quotas.
5. Describe the risk of changing quorum dead-letter strategy while messages await transfer.

**PASS:** avoids blindly applying classic semantics to quorum queues.

### Exercise F — Capacity + SLA

For a service with publish bursts exceeding consumer throughput, outlier payload sizes, and DLQ retention needs, build a decision table covering:

- `max-length` and `max-length-bytes` derived from workload measurements.
- Queue type, overflow, DLX, publisher confirms/returns.
- Producer max outstanding + retry backoff.
- Consumer prefetch/concurrency and transaction throughput.
- Threshold alerts, oldest age, NACKs, DLQ depth, and outbox backlog.
- Incident plan when broker nodes/quorum leaders change.

**PASS:** does not cap solely by a single Ready number while ignoring business latency and retry paths.

### Lab Report Template

```text
Date/time:
RabbitMQ version / node / vhost:
Queue type:
Queue name:
Arguments:
Regular policy / operator policy:
Effective max-length:
Effective max-length-bytes:
Effective overflow:
DLX + target queue:
Pre-publish: Ready=..., Unacked=..., Total=..., bodyBytesReady=...
Published message IDs / sequences:
Publisher confirm per publish:
basic.return if any:
Post-publish: Ready=..., Unacked=..., Total=..., bodyBytesReady=...
Messages remaining in source:
DLQ delta and message IDs:
Partial routing success observed?:
Consumer duplicate risk?:
Target business SLA:
Durable source for retries:
UI/CLI/API/log evidence:
Result PASS/FAIL:
```

## 17. Knowledge Check

1. What two quantities do `max-length` and `max-length-bytes` limit?
2. Does `max-length-bytes` include AMQP properties and all disk overhead?
3. If both limits are set, which triggers overflow?
4. Do classic queues count Unacked toward `max-length`?
5. Do quorum queues count delayed retries and retained at-least-once dead-letter messages?
6. What is the default overflow mode when a queue has a length limit without an explicit mode?
7. With `drop-head`, `max-length=2`, sending M1/M2/M3 with no consumers, which remain?
8. Why can the publisher get ACK for M1 even though `drop-head` later evicts M1?
9. Under `reject-publish`, what signal can the publisher receive if confirms are enabled?
10. What risk arises if producers ignore NACKs?
11. Does `reject-publish` automatically forward rejected messages to a DLX?
12. How does `reject-publish-dlx` differ from `reject-publish`?
13. Do quorum queues support `reject-publish-dlx`?
14. Why can quorum `reject-publish` briefly overshoot its limit?
15. When a publish routes to two queues and one is full, can the publisher get NACK while the other queue still receives it?
16. Why do consumers need idempotency when publishers retry after partial routing success?
17. How does `basic.return(NO_ROUTE)` differ from an overflow confirm NACK?
18. What error does a missing exchange typically cause?
19. Why are policies operationally preferred over hardcoded x-arguments?
20. Can operator policies enforce resource-protection limits?
21. With operator policy, regular policy, and x-arguments all present, can you guess effective settings from one field alone?
22. Why is lowering `max-length` on a queue with existing backlog risky?
23. Does prefetch manage Ready or Unacked?
24. Is `Total=0` proof all business work finished?
25. If a DLX exists, is every evicted/rejected message guaranteed to reach the DLQ?
26. Which overflow mode does quorum at-least-once dead-lettering require?
27. Does a publisher confirm timeout mean the message was definitely lost?
28. Should retries generate a fresh `eventId` each time?
29. Which metrics warn before a queue fills?
30. For critical payment events, is `drop-head` a safe default?

**Suggested answers:** (1) Message count and total body bytes. (2) No. (3) Whichever hits first. (4) No; Ready is primarily counted. (5) Yes. (6) `drop-head`. (7) M2/M3. (8) Confirms confirm publishing, not infinite retention. (9) Publisher confirm NACK. (10) Losing new events without durable retries. (11) No. (12) Attempts to dead-letter rejected messages. (13) No. (14) Messages in-flight when publisher channels are notified. (15) Yes. (16) Open queues can receive a second copy. (17) No-route differs from full/rejecting queue. (18) Channel `404 NOT_FOUND`. (19) Easily changed without redeclaring. (20) Yes. (21) No; precedence varies by key/queue type. (22) Can evict/drop existing data. (23) In-flight Unacked. (24) No. (25) No, DLX forwarding can fail too. (26) `reject-publish` plus other compatible config. (27) No, `UNKNOWN`. (28) No, keep stable ID. (29) Ready ratio, body-bytes ratio, rates, pending age, NACKs, DLQ, outbox. (30) No; use data-preserving policies and idempotent retries.

## 18. References

- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength) — `max-length`, `max-length-bytes`, Ready, three overflow modes, quorum caveats, and policy/x-argument examples.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies) — regular/operator policies, precedence, queue-type rules.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — `reject-publish` overshoot, lack of `reject-publish-dlx`, at-least-once dead-lettering, delivery limit.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — overflow/TTL/reject dead-lettering, DLX config, and reliability bounds.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — publisher ACK/NACK, consumer ACK/NACK, confirmation semantics.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — queue metrics, node/connection states, resource alarms.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms) — cluster-wide memory/disk alarms and blocking publishers.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — queue declarations, confirms, returns, consumer APIs.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — Unacked deliveries issued to consumers.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `RabbitTemplate`, `CorrelationData`, confirms/returns, queue declarations.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox) — durable producer retries when broker confirmation is missing.

> **Takeaway:** **`max-length`/`max-length-bytes` protect a queue's backlog, while `overflow policy` decides which data drops or who must retry.** `drop-head` favors fresh data, `reject-publish` protects existing backlog and requires producers to handle NACKs, and `reject-publish-dlx` also dead-letters rejected new messages yet **is unsupported on quorum queues**. Combine with **publisher confirms, transactional outboxes, consumer idempotency, DLQs, prefetch, and backpressure**; never treat one queue limit as a substitute for end-to-end reliability engineering.
