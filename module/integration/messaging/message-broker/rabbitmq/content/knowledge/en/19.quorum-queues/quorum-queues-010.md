# Poison Messages, Delivery Limits, and Reliable Dead-Lettering in Quorum Queues

## 1. The Problem: One Failing Message Can Destabilize the Whole Queue

Suppose `payment-worker` receives `PaymentCaptureRequested` events from RabbitMQ and calls PostgreSQL to record business state. One message arrives with an unsupported schema version; the consumer throws an exception, closes the channel, and the broker redelivers that message. Another consumer fails, then another. As that message cycles back endlessly, thousands of valid events wait behind it while logs and error rates spike.

Such a message is called a **poison message**: a message that repeatedly fails consumer processing or redelivery, threatening an infinite loop. RabbitMQ quorum queues provide a **delivery limit** to cap failed delivery attempts and a **dead-letter exchange (DLX)** to isolate messages off the main path once they exceed the limit.

Yet a harder question remains: **when a message leaves the source queue, how do you know it arrived safely at the target queue?** Default dead-lettering does not provide at-least-once handoff across every failure mode. For a quorum source queue, RabbitMQ supports **at-least-once dead lettering**, retaining the message at the source until targets confirm, with specific prerequisites and trade-offs.

```mermaid
flowchart LR
  P["Java / Spring publisher"] --> X{"Business exchange"}
  X --> Q[("Quorum work queue")]
  Q --> C["Consumer"]
  C -->|"Business COMMIT"| A["Consumer ACK"]
  C -->|"Error, controlled requeue"| Q
  Q -->|"delivery-limit / reject / expired"| DX{"Dead-letter exchange"}
  DX --> DLQ[("Terminal DLQ / parking")]
  DLQ --> R["Inspect, fix, controlled replay"]
```

### Learning Objectives

After this lesson, the learner will be able to:

1. Distinguish poison messages, transient errors, permanent errors, duplicates, and infrastructure failures.
2. Explain quorum queue `delivery-limit`, defaults per version, and what happens when exceeded.
3. Distinguish `x-delivery-count`, `x-acquired-count`, `redelivered`, and `x-death`, avoiding false inferences about business execution counts.
4. Understand the **RabbitMQ 4.3** change separating `basic.reject` from `basic.nack` for failure counters.
5. Declare quorum queues, DLXs, terminal queues, and policies for at-least-once dead lettering.
6. Write RabbitMQ Java Client and Spring AMQP consumers issuing ACK/NACK/REJECT cleanly without hot loops.
7. Practice failure cases: DLX target missing bindings, quorum loss, overflow, delivery limits, duplicates, and hazardous policy edits.
8. Design observability, retry budgets, idempotency, replay flows, and data-safe cluster operations.

This lesson belongs to the **Quorum queue** chapter of the **RabbitMQ** module for Java/Spring AMQP asynchronous messaging systems covering exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, retries, DLX, quorum, load limits, security, and cluster operations.

## 2. Classify Root Causes Before Deciding to Retry

A poison message is a **symptom of repeated failure**, not a single exception class. The same symptom can stem from invalid data or a temporary infrastructure outage—two cases demanding different strategies.

| Error category | Example | Worth retrying? | Recommended handling |
|---|---|---|---|
| Bad schema / unsupported version | Event missing `orderId`, unrecognized message type | Usually **no** for same payload | Reject without requeue, terminal DLQ, fix contract |
| Invalid business invariant | Order canceled, negative amount/bad currency | Only if state can validly change | Terminal or reconciliation, never endless retry |
| Transient resource error | PostgreSQL timeout, HTTP 503/429 | Yes, **bounded** | Backoff/jitter, circuit breaker, retry deadline |
| Consumer bug | Reproducible `NullPointerException` on same payload | Never hot-retry | Fix code, quarantine, replay post-deploy |
| Consumer crash / connection loss | DB committed yet ACK missed broker | Can redeliver | Inbox / idempotent consumer, ACK new delivery |
| External dependency returned `UNKNOWN` | Payment provider timed out post-request | Cannot assume unprocessed | Keep operation ID, query/reconcile before retry |
| Stale or duplicate event | `eventId` already completed earlier | Never rerun side effects | Dedupe/no-op, ACK |
| Out-of-order business prerequisites | `OrderPaid(v2)` arrives before `OrderCreated(v1)` | Can wait/park with deadline | Version guard, per-key reconciliation |

**Principle:** `delivery-limit` is a **broker guardrail**, not a complete business policy. It does not know whether a payment succeeded at the provider, does not track stock reservation deadlines, and does not know whether another consumer committed the DB before an ACK got lost.

### 2.1. Why Immediate Requeues Hurt

```text
T=0ms   Consumer A fails message → requeue
T=2ms   Consumer B gets it again → requeue
T=4ms   Consumer A gets it again → requeue
...
```

Such a hot loop burns CPU, network, log I/O, and queue leader resources without helping any dependency recover faster. In quorum queues, relentless returns/requeues can also impede log compaction and degrade valid message throughput.

Better practice is **capping transient errors with bounded retries + delay** and **routing unfixable errors to a terminal DLQ**. From RabbitMQ **4.3+**, quorum queues support native delayed retries; earlier releases rely on app schedulers or TTL+DLX after vetting handoff safety.

### 2.2. "Poison" Sometimes Stems from Upstream Data Errors

Consider a syntactically valid JSON message:

```json
{
  "eventId": "evt-pp-1001",
  "tenantId": "tenant-a",
  "operationId": "charge-op-1001",
  "eventType": "PaymentCaptureRequested",
  "schemaVersion": 2,
  "amountMinor": -250000
}
```

If the business contract requires `amountMinor > 0`, retrying against the payment provider solves nothing. Consumers must validate schemas/authorization, tag error categories, and isolate bad inputs. Even a capped broker delivery limit cannot substitute for proper input validation.

## 3. Delivery Limit: Broker Counter and Guarantee Scope

### 3.1. General Mechanism

Quorum queues track deliveries that fail to complete cleanly. Once a message exceeds **`delivery-limit`** per version semantics, the broker can:

- **Dead-letter** to the DLX if the source queue configures dead lettering.
- **Drop the message** from the source queue if no valid DLX exists.

Never design critical systems to quietly drop messages when limits trigger. Always establish a terminal DLQ/parking flow with routes, retention, alerts, and replay rules so business work never vanishes silently.

### 3.2. Version-Specific Defaults

| RabbitMQ | Default quorum delivery limit | Notes |
|---|---|---|
| 3.13.x | No equivalent default limit as in 4.x | Poison loops can run indefinitely without app limits |
| 4.0–4.2 | **20** | `basic.nack` requeues can count toward limit |
| 4.3+ (including current 4.4 docs) | **20** | Limit counts **failed `delivery-count`**; `basic.nack` requeues do not increment this counter |

Sources: [RabbitMQ — Quorum Queues: Poison Message Handling](https://www.rabbitmq.com/docs/quorum-queues) and [RabbitMQ 4.3 Highlights](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release).

Without checking your broker version, legacy advice claiming "`basic.nack(tag,false,true)` three times goes to the DLQ" can fail **dangerously** on RabbitMQ 4.3+.

### 3.3. Configuring the Limit

Via **policy** (well-suited for centrally governed queue sets):

```bash
# Example on lab vhost /qq-poison; never run casually in production.
rabbitmqctl set_policy -p /qq-poison qq-poison-limit \
  '^lab[.]poison[.]work[.]qq$' \
  '{"delivery-limit":3}' \
  --apply-to quorum_queues --priority 20
```

Via **queue argument at declaration**:

```java
Map<String, Object> args = Map.of(
    "x-queue-type", "quorum",
    "x-delivery-limit", 3
);
channel.queueDeclare("lab.poison.work.qq",
    true, false, false, args);
```

In the full examples below, we use **policies** so limits remain tunable without hardcoding operations into app code. When supplying both queue arguments and policies for the same key, understand your RabbitMQ release's precedence/property-equivalence rules and inspect **effective policy/arguments on the queue** directly.

`-1` can disable the limit on supported versions, yet is **strongly discouraged** because poison messages can loop forever. Use `-1` only for compatibility exceptions backed by strict alternative safeguards.

### 3.4. Do Not Infer Exact Callback Counts from Limit Values

A consumer holding `prefetch=20` while crash-looping causes **whole batches of Unacked deliveries to redeliver together**; if multiple messages cross the limit simultaneously, entire groups can get dead-lettered or dropped in one incident.

Furthermore:

- Producers can send duplicates sharing the same `eventId` across **distinct broker message instances**.
- `delivery-count` counts **broker deliveries of one queue message instance**, not every HTTP call or DB transaction inside your app.
- Replaying a message from the DLQ creates a fresh broker message instance lacking old broker counters.
- A Spring Retry interceptor can invoke the handler multiple times **within one AMQP delivery** unseen by the broker.

Never hard-assume `businessAttempts = x-delivery-count + 1`. If business rules cap total attempts, persist an **operation attempt ledger** in the DB or app metadata with strict reconciliation.

## 4. Crucial Change in RabbitMQ 4.3: `basic.reject` Differs from `basic.nack`

### 4.1. From 4.3 Onward: Acquired Is No Longer Failed

RabbitMQ 4.3 separates two quorum message counters:

- **`x-acquired-count`**: times a message was **assigned** to a consumer (acquisition does not prove callbacks ran or finished).
- **`x-delivery-count`**: number of **failed delivery attempts** recorded by the broker, which drives the quorum delivery limit.

Prior to 4.3, explicit returns/requeues could advance the limit counter; starting in **4.3**, returns **not marked as failed** do not consume the poison budget.

| AMQP 0-9-1 / broker scenario | `x-acquired-count` (4.3+) | `x-delivery-count` (4.3+) | Key point |
|---|---|---|---|
| `basic.reject(tag, true)` | Increments | **Increments** | Requeue marked as a failed delivery |
| `basic.reject(tag, false)` | Increments per acquisition rules | **Increments** | **Dead-letters immediately**, no limit wait |
| `basic.nack(tag, false, true)` | Increments | **Does NOT increment** | Explicit return; limit will not stop loops |
| `basic.nack(tag, false, false)` | Increments per acquisition rules | **Does NOT increment failure counter** | Yet **dead-letters immediately** via `requeue=false` |
| Channel/connection lost with Unacked | Increments | **Increments** | Treated as failed delivery by broker |
| Consumer timeout (per 4.3 semantics) | Increments | Does not increment | Not automatically treated as business failure |
| Partition causes broker to suspect consumer node loss | Increments | Does not increment | Never confuse acquired with business attempt |

Table derived from **When is delivery count incremented?** in [RabbitMQ quorum queue documentation](https://www.rabbitmq.com/docs/quorum-queues). On `basic.reject(tag,false)` and `basic.nack(...,false)`, the message **exits the main queue to dead-letter**, shifting retry decisions to **DLX/replay policies** rather than main queue counters.

### 4.2. Two Similar-Looking Calls with Different Poison Budgets

```java
// On RabbitMQ 4.3+:
channel.basicNack(tag, false, true);   // requeue, DOES NOT increment failed count
channel.basicReject(tag, true);        // requeue, DOES increment failed count

// These exit the queue immediately:
channel.basicNack(tag, false, false);  // dead-letter per DLX policy
channel.basicReject(tag, false);       // dead-letter per DLX policy
```

**Watch out:** if existing code uses `basicNack(requeue=true)` expecting `delivery-limit=20` to quarantine bad messages, **upgrading to 4.3 can turn it into an infinite loop**. Switch to `basicReject(tag,true)` if relying on broker failure budgets, or (usually better) implement a dedicated **bounded business retry policy**.

### 4.3. Why Still Enforce a Delay?

`basicReject(tag,true)` advances the failure counter, yet without backoff a fast consumer can burn through all attempts within milliseconds, spiking CPU and logs. On 4.3+, configure **quorum native delayed retry** for linear backoff, or use vetted schedulers/TTL+DLX patterns.

`delivery-limit` is a **last-resort circuit breaker**, never a substitute for backoff/jitter, rate limits, business deadlines, or dependency circuit breakers.

### 4.4. `redelivered` Is Not a Source of Business Truth

AMQP `redelivered=true` only tells you the broker believes the message was previously handed out; it never guarantees:

- The prior transaction committed (it might have rolled back).
- The message arrived only once.
- A duplicate publish carrying the same `eventId` has `redelivered=true` (fresh publishes carry `redelivered=false`).

Base consumer idempotency on **event/business operation identity** and transactional ledgers, never delivery tags or redelivery flags.

## 5. `x-death` Differs from `x-delivery-count`: Locating Where Failures Occurred

Dead-lettered messages gain history in the AMQP 0-9-1 `x-death` header, grouped by **queue/reason**.

Common reasons:

| `x-death.reason` | Meaning |
|---|---|
| `rejected` | Consumer rejected/NACKed without requeue |
| `expired` | Per-message/queue TTL expired in queue |
| `maxlen` | Exceeded queue length limit per overflow policy |
| `delivery_limit` | Exceeded quorum delivery limit |

Example message in terminal DLQ:

```text
x-death = [
  {queue: "lab.poison.work.qq",
   reason: "delivery_limit",
   count: 1,
   exchange: "lab.poison.work.x",
   routing-keys: ["work.execute"] }
]
```

`count=1` on the `delivery_limit` entry means the broker **dead-lettered the message once from that queue for that reason**, not that only one delivery failed. `x-delivery-count` seen prior to dead-lettering captures earlier failed deliveries; never substitute `x-death.count` for it.

In a TTL+DLX cycle:

```text
main queue: rejected → retry wait queue
wait queue: expired  → main queue
```

one retry round adds **two dead-letter entries across two queues**. Never sum `x-death.rejected(main) + x-death.expired(wait)` as business attempts—that double-counts and misses outbox/replay resets.

Headers `x-delivery-count`, `x-acquired-count`, and `x-death` are **operational telemetry** whose exact shape depends on broker version and routing path. To audit "how many times did we charge the provider," consult your **business operation ledger** and provider idempotency keys rather than broker headers.

## 6. Topology: Source Quorum Queue, DLX, and Terminal Queue

### 6.1. One Exchange for Work, One Exchange for Failures

Easy-to-inspect layout:

```mermaid
flowchart LR
    PROD["Publisher<br/>confirm + mandatory"] --> EX{"lab.poison.work.x<br/>direct"}
    EX -->|"work.execute"| WORK[("lab.poison.work.qq<br/>quorum, delivery-limit=3")]
    WORK --> CON["Java/Spring consumer<br/>manual ACK"]
    CON -->|"Success + DB commit"| ACK["ACK"]
    CON -->|"Transient failure"| WORK
    WORK -->|"rejected / delivery_limit"| DLX{"lab.poison.dead.x<br/>direct"}
    DLX -->|"failed"| DLQ[("lab.poison.failed.q<br/>durable terminal queue")]
    DLQ --> REVIEW["Inspect, fix,<br/>bounded manual redrive"]
```

All `lab.*` names target the **lab vhost** specifically:

| Type | Name | Role |
|---|---|---|
| Direct exchange | `lab.poison.work.x` | Normal producer publishing |
| Quorum queue | `lab.poison.work.qq` | Source queue with `delivery-limit` |
| Binding | `work.execute` | Routes messages into source |
| Direct dead-letter exchange | `lab.poison.dead.x` | Broker republishes dead-lettered messages |
| Terminal durable queue | `lab.poison.failed.q` | Holds messages for audit/replay |
| Binding | `failed` | Routes dead letters into terminal |

**A DLX is just a normal exchange, not an automatically provisioned queue.** Declaring `dead-letter-exchange` without creating the target exchange, queue, and binding makes dead-lettering fail or drop. Monitor routing health for critical messages rather than assuming `basicReject(false)` guarantees DLQ storage.

### 6.2. Events That Send a Message to the DLX

RabbitMQ dead-letters messages when:

- Consumer calls `basic.reject(tag,false)` or `basic.nack(tag,false,false)`.
- Message TTL expires while sitting in the queue.
- Queue length/overflow policies evict messages per configured semantics.
- Quorum message **exceeds `delivery-limit`**.

Exact routing depends on `dead-letter-exchange`, `dead-letter-routing-key`, bindings in the same vhost, permissions, and target queue availability. A misconfigured routing key leaves dead letters **with zero matching queues**.

### 6.3. Choosing Classic, Quorum, or Stream for the Terminal Queue

| Target | When suitable | Risks / trade-offs |
|---|---|---|
| Durable classic queue | Small DLQs, simple storage/replay needs | Safety depends on single node/storage; no Raft replication |
| Quorum queue | Critical terminal events needing majority fault tolerance | Higher replica/network/disk cost; if target loses majority, handoffs stall |
| RabbitMQ stream | Massive DLQ retention, multiple readers, offset replay | Segment/age/byte retention; different consumer semantics |

Target choice alone **never makes DLX handoff safe automatically**. A 3-member quorum target down to 1 online member cannot confirm publishes; **at-least-once** sources keep pending dead letters, whereas default **at-most-once** risks dropping them mid-transfer.

### 6.4. Separate the Terminal DLQ from Any Retry Wait Queue

A TTL retry wait queue looping back to main serves a different goal from a terminal DLQ:

```text
Retry wait queue:
  → recoverable transient errors
  → backoff, retry deadline, returns to main

Terminal DLQ:
  → needs operator review, data repair, or reconciliation
  → never auto-loops back to main endlessly
```

If the source's `dead-letter-exchange` always points to the **retry wait queue**, messages exceeding broker `delivery-limit` can route into **that exact same DLX** unless separated. Do not assume RabbitMQ automatically routes `reason=delivery_limit` elsewhere. Design explicit routing, retry budgets, or app-managed terminal publishing so poison messages never re-enter a loop.

## 7. Default Handoff Is At-Most-Once, Not an Atomic Queue Transfer

### 7.1. Broker Republishing During Dead-Lettering

Dead-lettering performs a **broker republish** from source queue to dead-letter exchange. Under **default at-most-once** strategy, the source can discard the message before every destination queue confirms persistence.

```mermaid
sequenceDiagram
    autonumber
    participant C as Consumer
    participant S as Source quorum queue
    participant X as Dead-letter exchange
    participant T as Target DLQ
    C-->>S: basic.reject(requeue=false)
    S->>X: Republish dead letter (default at-most-once)
    X--xT: Target unavailable / missing binding / no quorum
    Note over S: Source may already have removed message
    Note over T: No confirmed target copy
```

Critically, **the Raft-replicated source queue** can still lose messages on **the hop to the DLQ**. Source Raft safety does not cover internal republishing unless safer dead-lettering is enabled.

### 7.2. Causes of Republish Failures

1. DLX does not exist in the vhost.
2. Exchange exists yet lacks a binding matching `dead-letter-routing-key`.
3. Target quorum queue lost majority / leader is unavailable.
4. Target queue is full with `overflow=reject-publish`.
5. Network partitions or disk/storage alarms hit the cluster.
6. Permissions or policies were misapplied during deployment.

For unlosable payment/audit messages, **never conclude** `basicReject(false)` succeeding means the message safely entered the terminal DLQ.

### 7.3. Default DLX Still Has Valid Use Cases

For low-value telemetry or notifications, at-most-once dead-lettering can intentionally reduce backpressure when upstream retained logs provide an alternate replay source.

For payments, inventory reservations, or critical commands, evaluate **quorum source at-least-once DLX** or **application-managed republish with confirms before source ACK** plus idempotency; never lean on "RabbitMQ is durable so nothing gets lost."

## 8. How Does Quorum At-Least-Once Dead-Lettering Work?

### 8.1. Internal Dead-Letter Consumer and Publisher Confirms

Enabling `dead-letter-strategy=at-least-once` on a **source quorum queue** spawns an **internal dead-letter consumer** co-located on the source leader node. It pulls queued dead letters, **publishes to DLX target(s) using publisher confirms**, and only settles/removes them from the source once required targets confirm.

```mermaid
sequenceDiagram
    autonumber
    participant C as App consumer
    participant S as Source quorum queue
    participant I as Internal DL consumer
    participant X as Dead-letter exchange
    participant T as Target DLQ
    C-->>S: reject requeue=false / delivery-limit
    Note over S: Retain pending dead letter
    S->>I: Internal dead-letter delivery
    I->>X: Republish (internal confirms)
    X->>T: Route
    T-->>I: Publisher confirm ACK
    I-->>S: Acknowledge dead-letter handoff
    Note over S: Source may now release message
```

If a dead letter routes to **multiple queues**, RabbitMQ awaits confirms across targets per this mechanism; one failing target causes **the source to keep holding the pending dead letter**, even though another target already got it. Subsequent retries can deliver **duplicates** to already-confirming targets.

**At-least-once here guarantees delivery from source to target under supported operating conditions—not exactly-once.** Terminal DLQ consumers/replayers must stay idempotent.

### 8.2. Four Minimum Prerequisites

To enable at-least-once:

1. **Source queue type must be `quorum`**. Classic sources never gain this even when targeting quorum DLQs.
2. `dead-letter-strategy=at-least-once`.
3. `overflow=reject-publish`, **never** the default `drop-head`.
4. `dead-letter-exchange` declared, routable to targets, with required feature flags/versions met (docs also note the `stream_queue` feature flag on older upgraded clusters).

`dead-letter-routing-key` and `max-length`/`max-length-bytes` can be added to protect the source, keeping in mind that **pending DLX backlog still counts against queue length limits**.

### 8.3. Why Is `overflow=reject-publish` Mandatory?

With `drop-head`, a queue drops older messages to admit new ones, directly contradicting **retaining dead letters until target-confirmed**. RabbitMQ docs explicitly state that if the source uses `drop-head`, at-least-once **does not activate** and dead-lettering **falls back to at-most-once**, even if no `max-length` is set.

Thus an apparently safe policy:

```json
{
  "dead-letter-strategy": "at-least-once",
  "dead-letter-exchange": "lab.poison.dead.x"
}
```

is **missing** `"overflow": "reject-publish"`. Verify **effective policy** after deploy rather than trusting a lone `dead-letter-strategy` key.

### 8.4. When Targets Reject, the Source Must Hold Messages

If a quorum target loses majority or routing breaks, the internal dead-letter worker gets no confirms. The source holds pending messages, so:

- Pending dead letters pile up on the source.
- `max-length` or `max-length-bytes` can fill, causing **new publishers to hit `reject-publish` / backpressure**.
- Pending bodies consume **memory** in the internal worker (default prefetch 32 per current RabbitMQ docs), disk/Raft logs, and CPU.
- When the target recovers and internal retries fire, **the target can receive duplicates**.

This is an inherent trade-off between **never silently dropping dead letters** and **backpressure/resource growth**. When zero loss is required, you must tolerate **pausing ingress** when terminal destinations are down.

### 8.5. Hazardous Policy Changes Can Drop Pending Messages

RabbitMQ warns that switching:

```text
dead-letter-strategy: at-least-once → at-most-once
```

or indirectly flipping:

```text
overflow: reject-publish → drop-head
```

can cause **unconfirmed pending dead letters to be deleted from the source**. This is never a harmless performance tweak. Require a runbook, audit, zero-backlog verification, testing, and approvals before altering policies holding critical messages.

### 8.6. Persistent Delivery Mode Still Matters at the DLQ

A quorum source persists messages per queue design, yet upon dead-lettering, a message can **retain its original delivery mode**. If the target is a **durable classic queue** that must survive broker restarts, inbound publishers must send **persistent messages (`deliveryMode=2`)** and the target queue must be durable.

**Do not misunderstand:** "quorum source persisted it" does not upgrade a transient message into persistent on a classic DLQ. Durability must hold **across every hop**.

Official sources: [RabbitMQ — Quorum Queues, At-Least-Once Dead Lettering](https://www.rabbitmq.com/docs/quorum-queues) and [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx).

## 9. Proper Configuration via Policy (Lab Vhost Example)

### 9.1. Prerequisites Before Applying the Policy

Provision first:

```text
Vhost: /qq-poison
Cluster: at least 3 healthy broker nodes for 3-member quorum
Source exchange: lab.poison.work.x (direct, durable)
Source queue: lab.poison.work.qq (quorum, durable)
Binding: source work.execute
DLX exchange: lab.poison.dead.x (direct, durable)
Target queue: lab.poison.failed.q (durable; classic/quorum per SLA)
Binding: target failed
```

**Order matters:** create and verify the DLX + target binding **before** enabling dead-letter routing. If poison messages already hit the source before the target exists, at-least-once builds pending backpressure while at-most-once drops messages.

### 9.2. Sample Policy Command

```bash
# Apply strictly inside the lab vhost with a tight pattern.
rabbitmqctl set_policy -p /qq-poison lab-poison-safe \
  '^lab[.]poison[.]work[.]qq$' \
  '{"delivery-limit":3, "dead-letter-exchange":"lab.poison.dead.x", "dead-letter-routing-key":"failed", "dead-letter-strategy":"at-least-once", "overflow":"reject-publish", "max-length":10000}' \
  --apply-to quorum_queues --priority 50
```

Meaning of each key:

| Policy key | Lab value | Effect |
|---|---|---|
| `delivery-limit` | `3` | Very small broker failure budget for easy lab observation |
| `dead-letter-exchange` | `lab.poison.dead.x` | Broker error republish target |
| `dead-letter-routing-key` | `failed` | Routes to terminal DLQ |
| `dead-letter-strategy` | `at-least-once` | Internal confirms, source holds pending |
| `overflow` | `reject-publish` | Required for at-least-once operation |
| `max-length` | `10000` | Resource cap; **not** a strict exact count guarantee |

**Small limits like 3 and 10,000 are lab settings only.** Production sizing requires measuring throughput, peak backlogs, consumer capacity, replication headroom, `max-length-bytes`, disk alarms, and SLAs—never copy blindly.

### 9.3. Avoid Hardcoding Optional Arguments into Consumer Code

Quorum type and initial group size belong at topology declaration; runtime settings like `delivery-limit`, DLX, and `overflow` are usually better governed by **policies** where supported. Setting both optional arguments and policies on identical keys introduces precedence subtleties; inspect effective configuration in Management UI/CLI instead of guessing.

Java/Spring snippets below declare **source `x-queue-type=quorum`**, leaving at-least-once DLX to pre-applied policies so code never trips `PRECONDITION_FAILED` when policies evolve.

### 9.4. Post-Configuration Verification

```bash
# On lab broker with RabbitMQ CLI and appropriate rights:
rabbitmqctl list_policies -p /qq-poison
rabbitmqctl list_queues -p /qq-poison \
  name type messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p /qq-poison \
  source_name destination_name routing_key
rabbitmq-queues quorum_status --vhost /qq-poison lab.poison.work.qq
```

Confirm **three members and healthy quorum**, `type=quorum`, effective `overflow=reject-publish`, correct DLX/exchange/bindings, and target queue permissions/disk capacity. CLI field names vary across releases; Management UI and HTTP API confirm effective configuration as well.

### 9.5. Fail-Safe Policy Migration

When rolling out changes:

1. Snapshot effective policies/topology beforehand.
2. Verify the target DLQ routes and receives a test message.
3. Check feature flags if the broker upgraded from much older versions.
4. Apply **narrow** regex patterns rather than enabling broadly on untested quorum queues.
5. Watch pending dead letters, `max-length`, confirm latency, and broker alarms.
6. On rollback, **never** strip `at-least-once` or flip to `drop-head` while unconfirmed pending messages exist.
7. Reconcile source, DLQ, and business ledgers before closing the change.

## 10. Java RabbitMQ Client: Topology Setup and Poison Testing

### 10.1. Setup

Requires **Java 17+**, RabbitMQ Java Client 5.x, and RabbitMQ **4.3+** to demonstrate `basic.reject` vs. `basic.nack`. Earlier versions (4.2 and older) behave differently on delivery counters. Run strictly inside **`/qq-poison` on an isolated lab cluster**.

APIs like `ConnectionFactory`, `Channel`, and `AMQP.BasicProperties` come from RabbitMQ Java Client; this article assumes no specific existing repository layout.

### 10.2. Dual-Mode Lab Application

Save the code below into class `QuorumPoisonLab` inside a Java project including RabbitMQ Java Client:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QuorumPoisonLab {
    static final String WORK_X = "lab.poison.work.x";
    static final String WORK_Q = "lab.poison.work.qq";
    static final String WORK_KEY = "work.execute";
    static final String DEAD_X = "lab.poison.dead.x";
    static final String DEAD_Q = "lab.poison.failed.q";
    static final String DEAD_KEY = "failed";

    static ConnectionFactory factory() throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException(
                "Missing RABBITMQ_URI for /qq-poison"
            );
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);
        // Lab: easier failure window observation.
        factory.setAutomaticRecoveryEnabled(false);
        return factory;
    }

    static void declareTopology(Channel admin) throws Exception {
        admin.exchangeDeclare(
            WORK_X, BuiltinExchangeType.DIRECT, true
        );
        admin.exchangeDeclare(
            DEAD_X, BuiltinExchangeType.DIRECT, true
        );

        // Delivery-limit/DLX/overflow managed by section 9 policy.
        // Do not redeclare existing queues with mismatched args.
        admin.queueDeclare(
            WORK_Q, true, false, false,
            Map.of(
                "x-queue-type", "quorum",
                "x-quorum-initial-group-size", 3
            )
        );
        admin.queueDeclare(
            DEAD_Q, true, false, false,
            Map.of("x-queue-type", "classic")
        );
        admin.queueBind(WORK_Q, WORK_X, WORK_KEY);
        admin.queueBind(DEAD_Q, DEAD_X, DEAD_KEY);
    }

    static void publish(Channel channel, String value)
        throws Exception {
        // Lab sends one outstanding message at a time.
        String eventId = "evt-" + UUID.randomUUID();
        var props = new AMQP.BasicProperties.Builder()
            .messageId(eventId)
            .contentType("text/plain")
            .deliveryMode(2) // persistent even when entering classic DLQ
            .build();
        byte[] body = value.getBytes(StandardCharsets.UTF_8);

        channel.basicPublish(
            WORK_X, WORK_KEY, true, props, body
        );
        channel.waitForConfirmsOrDie(10_000);
        System.out.println("BROKER CONFIRM ACK " + eventId);
    }

    static void producer() throws Exception {
        try (Connection conn =
                 factory().newConnection("quorum-poison-publisher");
             Channel admin = conn.createChannel();
             Channel publisher = conn.createChannel()) {
            declareTopology(admin);
            publisher.confirmSelect();

            AtomicBoolean wasReturned = new AtomicBoolean();
            publisher.addReturnListener(r -> wasReturned.set(true));

            for (String type : List.of(
                    "OK", "BAD_SCHEMA", "ALWAYS_FAIL")) {
                wasReturned.set(false);
                // Only one publish before waitForConfirmsOrDie,
                // so boolean return corresponds to this exact attempt.
                publish(publisher, type);
                if (wasReturned.get()) {
                    throw new IllegalStateException(
                        "Published yet unroutable: " + type
                    );
                }
            }
        }
    }

    static Long headerCount(Map<String, Object> headers,
                            String key) {
        if (headers == null) return null;
        Object value = headers.get(key);
        return value instanceof Number n ? n.longValue() : null;
    }

    static void consumer() throws Exception {
        try (Connection conn =
                 factory().newConnection("quorum-poison-consumer");
             Channel admin = conn.createChannel();
             Channel channel = conn.createChannel()) {
            declareTopology(admin);

            channel.basicQos(1); // One unacked for clear lab observation.
            CountDownLatch successAndTerminal = new CountDownLatch(2);

            String tag = channel.basicConsume(
                WORK_Q,
                false, // manual ACK
                (consumerTag, delivery) -> {
                    long dt =
                        delivery.getEnvelope().getDeliveryTag();
                    String type = new String(
                        delivery.getBody(),
                        StandardCharsets.UTF_8
                    );
                    Map<String, Object> headers =
                        delivery.getProperties().getHeaders();
                    Long failed = headerCount(
                        headers, "x-delivery-count"
                    );
                    Long acquired = headerCount(
                        headers, "x-acquired-count"
                    );
                    System.out.printf(
                        "RECEIVED type=%s failed=%s acquired=%s redelivered=%s%n",
                        type, failed, acquired,
                        delivery.getEnvelope().isRedeliver()
                    );

                    if ("OK".equals(type)) {
                        // Production: commit business DB + inbox
                        // before calling basicAck.
                        channel.basicAck(dt, false);
                        successAndTerminal.countDown();
                    } else if ("BAD_SCHEMA".equals(type)) {
                        // Permanent: straight to DLX; no retry.
                        channel.basicReject(dt, false);
                        successAndTerminal.countDown();
                    } else if ("ALWAYS_FAIL".equals(type)) {
                        // RabbitMQ 4.3+: counts as FAILED attempt.
                        // If policy sets delayed-retry=failed,
                        // broker delays redelivery.
                        channel.basicReject(dt, true);
                    } else {
                        // Unknown event type is also a contract error.
                        channel.basicReject(dt, false);
                    }
                },
                cancelledTag -> System.err.println(
                    "Consumer cancelled: " + cancelledTag
                )
            );

            // Allow time for terminal workflow to run.
            if (!successAndTerminal.await(
                    30, TimeUnit.SECONDS)) {
                System.err.println(
                    "Did not see both OK and BAD_SCHEMA within timeout"
                );
            }
            System.out.println(
                "Open Management UI to check terminal DLQ;"
                + " stop consumer with Ctrl+C once lab finishes."
            );
            // Lab only: keep connection open for observation.
            new CountDownLatch(1).await();
            // channel.basicCancel(tag) when app receives stop signal.
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Use mode publish or consume"
            );
        }
        switch (args[0]) {
            case "publish" -> producer();
            case "consume" -> consumer();
            default -> throw new IllegalArgumentException(
                "Only publish/consume allowed"
            );
        }
    }
}
```

### 10.3. Running the Lab

1. Stand up a **three-node cluster** with quorum source group size 3, vhost `/qq-poison`, and full permissions.
2. Run `publish` mode **once** to declare topology and send the three messages (or start `consume` once policies exist to let it declare).
3. Apply the policy from Section 9 (if topology already exists) and add **native delayed retry** from Section 12 to avoid hot looping.
4. Run `consume` mode in another terminal and observe `x-delivery-count`/`x-acquired-count` logs.
5. After `ALWAYS_FAIL` crosses the limit, inspect `lab.poison.failed.q` in Management UI. `BAD_SCHEMA` enters the DLQ **immediately**.
6. Stop the consumer gracefully via your lab terminal's stop signal; never kill shared queues/services.

**Java note:** consumer mode parks the connection awaiting termination; production requires shutdown hooks/supervisors, cancellation, bounded retries, and async callback error handling rather than copying `new CountDownLatch(1).await()`.

### 10.4. Three Expected Observations

| Message type | Consumer action | Expected path |
|---|---|---|
| `OK` | `basicAck(dt,false)` | Does not enter DLQ |
| `BAD_SCHEMA` | `basicReject(dt,false)` | DLX → terminal, `x-death.reason=rejected` |
| `ALWAYS_FAIL` | `basicReject(dt,true)` | Requeue/failed count rises; upon exceeding limit → DLX, `x-death.reason=delivery_limit` |

**Avoid claiming callbacks execute exactly 4 or 5 times** purely from `delivery-limit=3` without inspecting version, headers, and state transitions. Learn how the broker caps **failed attempts** and routes outcomes rather than hardcoding exact callback counts across releases.

### 10.5. What If You Switch to `basicNack(dt,false,true)`?

On RabbitMQ 4.3+, `ALWAYS_FAIL` can **keep returning without incrementing `x-delivery-count`**, thus never tripping `delivery-limit`. Test only briefly under supervision in the lab vhost; never leave a hot consumer spinning indefinitely.

This is why RabbitMQ docs require apps upgrading from 4.2 or earlier to **review `basic.nack` semantics**, not just check whether `delivery-limit` policy is set.

## 11. Spring AMQP: Error Classification and Explicit ACK/REJECT Control

### 11.1. Declaring Topology with Spring Beans

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PoisonTopology {
    public static final String WORK_X = "lab.poison.work.x";
    public static final String WORK_Q = "lab.poison.work.qq";
    public static final String DEAD_X = "lab.poison.dead.x";
    public static final String DEAD_Q = "lab.poison.failed.q";

    @Bean
    Declarables declarePoisonQueues() {
        DirectExchange work =
            new DirectExchange(WORK_X, true, false);
        DirectExchange dead =
            new DirectExchange(DEAD_X, true, false);
        Queue source = QueueBuilder.durable(WORK_Q)
            .quorum()
            .withArgument("x-quorum-initial-group-size", 3)
            .build();
        Queue terminal = QueueBuilder.durable(DEAD_Q).build();

        return new Declarables(
            work, dead, source, terminal,
            BindingBuilder.bind(source).to(work)
                .with("work.execute"),
            BindingBuilder.bind(terminal).to(dead)
                .with("failed")
        );
    }
}
```

Spring `Declarables` require `RabbitAdmin` or provisioning automation to execute declarations. Never run both the Java Client lab and Spring beans inside **the same vhost** if one declares target `x-queue-type=classic` explicitly while the other leaves default queue type differing; argument mismatch triggers `PRECONDITION_FAILED`. Pick one topology owner and check default queue type (DQT) per version.

### 11.2. Spring Boot Config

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
```

`manual` lets the app send `basicAck`/`basicReject`/`basicNack` explicitly per outcome. `prefetch=1` keeps the lab easy to observe and stops a crash from requeueing dozens of Unacked deliveries in bulk; production must tune throughput, DB pool latency, concurrency, and load bounds.

### 11.3. Listener Separating Permanent vs. Retryable Faults

`BusinessProcessor`, `ValidatedWork`, `PermanentWorkException`, and `RetryableWorkException` below are **application abstractions you define**:

```java
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PoisonWorkListener {
    private final BusinessProcessor processor;

    public PoisonWorkListener(BusinessProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        queues = PoisonTopology.WORK_Q,
        ackMode = "MANUAL"
    )
    public void handle(Message message, Channel channel)
        throws Exception {
        long tag = message.getMessageProperties()
            .getDeliveryTag();

        try {
            // Must validate eventId/tenant/schema.
            ValidatedWork work =
                ValidatedWork.from(message.getBody());
            // BusinessProcessor should invoke @Transactional service:
            // INSERT inbox + UPDATE business + COMMIT.
            processor.processIdempotently(work);
            channel.basicAck(tag, false);
        } catch (PermanentWorkException invalid) {
            // Do not repeat bad data: broker routes to DLX.
            channel.basicReject(tag, false);
        } catch (RetryableWorkException temporary) {
            // RabbitMQ 4.3+: records failed attempt toward delivery-limit.
            // Policy delayed-retry=failed spaces out redeliveries.
            channel.basicReject(tag, true);
        }
    }
}
```

This is a **design sketch**, not standalone compilable code until those abstractions exist. Crucially, **business commits precede ACK**. If `processIdempotently` committed yet ACK got lost, the broker redelivers: the next run detects the inbox marker and ACKs cleanly as a no-op.

### 11.4. Does Spring `AcknowledgeMode.AUTO` Behave Differently?

Under Spring container `AcknowledgeMode.AUTO`, returning normally makes the container ACK; throwing exceptions invokes error handlers, `defaultRequeueRejected`, retry interceptors, and exception mappings to choose reject/requeue. Never assume the container **always sends `basic.reject`** rather than `basic.nack` across all exceptions and Spring AMQP releases.

If you **rely on RabbitMQ 4.3+ native quorum delivery limits**, inspect **actual wire AMQP settlements** on your framework version. Manual mode calling `basicReject(tag,true)` is **explicit and unambiguous** in the lab.

`AmqpRejectAndDontRequeueException` directs Spring error handling not to requeue; it is not a mechanism to advance failure counters across multiple retries. With `MANUAL`, send explicit channel settlements and never settle one delivery twice.

### 11.5. Exceptions Outside Those Two Classified Types

If `processor.processIdempotently` throws an unexpected exception:

- Never ACK as success.
- Never default to a tight infinite `catch(Exception) → basicNack(requeue=true)`.
- Use supervisor/container policies to halt, recover channels, or classify errors into retryable vs. permanent.
- Alert on the exception alongside redacted correlation IDs.
- For `UNKNOWN` DB commit states, retain the operation ID and let idempotent retries/reconciliation resolve it.

Letting an unhandled exception escape a listener callback **is not a retry design**. Understand your exact Spring version's listener container behavior, channel lifecycle, default requeue settings, and exception handling.

### 11.6. One Business Operation Can Retry Multiple Times Within One Delivery

Spring Retry or a custom `RetryTemplate` might retry DB work three times **inside one listener invocation**, and only then call `basicReject(tag,true)`. The broker records **one failed delivery**, unaware of those three inner DB attempts.

If business rules cap payment charges at three attempts, **never** set `delivery-limit=3` alongside 3× Spring Retry, as that multiplies external API calls. Enforce an explicit **business retry budget / operation ledger** plus provider idempotency keys to cap external side effects.

## 12. Delayed Retries: Native Quorum 4.3+ vs. TTL+DLX

### 12.1. Native Quorum Queue Delayed Retry

Since **RabbitMQ 4.3**, quorum queues support delayed retries with **linear** backoff, holding messages inside the same queue in a delayed state rather than bouncing through a separate retry wait queue.

Example policy:

```bash
# Applied on the same lab vhost/queue; watch policy priority.
rabbitmqctl set_policy -p /qq-poison lab-poison-safe \
  '^lab[.]poison[.]work[.]qq$' \
  '{"delivery-limit":3, "dead-letter-exchange":"lab.poison.dead.x", "dead-letter-routing-key":"failed", "dead-letter-strategy":"at-least-once", "overflow":"reject-publish", "max-length":10000, "delayed-retry-type":"failed", "delayed-retry-min":1000, "delayed-retry-max":5000}' \
  --apply-to quorum_queues --priority 50
```

This **updates policy `lab-poison-safe`** to keep existing DLX keys while adding delayed retry settings. Creating a separate policy with matching pattern/priority yet omitting DLX keys can drop prior settings via precedence; always check **effective policy**.

### 12.2. Meaning of the Four Retry Types

| `delayed-retry-type` | Meaning |
|---|---|
| `disabled` | Default: no automatic retry delay |
| `all` | Delays every eligible return/requeue |
| `failed` | Delays returns **counted as failed deliveries** |
| `returned` | Delays returns **not incrementing the failed counter** |

Since this lab's consumer calls `basicReject(tag,true)`, `failed` fits properly. If a consumer calls `basicNack(tag,false,true)`, `returned` or `all` matches 4.3 delay typing, yet **`nack` still does not advance `delivery-limit`**. Never pair `returned` expecting poison limits to terminate automatically.

### 12.3. Linear Backoff and Timing Limits

RabbitMQ documentation describes delay as:

\[
delay = \min(minDelay \times deliveryCount, maxDelay).
\]

For instance, `minDelay=1000ms` and `maxDelay=5000ms` produce roughly 1, 2, 3, 4, 5 seconds before capping, depending on the message's failed count/return semantics. **This is linear, not exponential backoff**, and not a business deadline.

Quorum delayed retry:

- Is not a hard real-time timer; queue load, leader recovery, and scheduling affect exact wakeups.
- Still counts toward queue resource limits.
- Eliminates TTL+DLX bounce loops needed solely to pause retries.
- Does not classify permanent errors or replace terminal DLQs.
- Requires verifying broker version and Management UI delayed/deferred counters.

### 12.4. TTL+DLX on Older RabbitMQ Versions

Prior to 4.3, a widespread pattern was:

```text
Main quorum work queue
    → reject/nack(requeue=false)
    → wait queue x-message-ttl=5000
    → wait queue DLX back to main exchange
```

Advantage: introduces delays across older releases. Trade-off: demands **multiple dead-letter hops** rather than staying inside one quorum queue. Every hop requires evaluating **DLX handoff safety**, protecting against unavailable targets (using at-least-once quorum sources on critical hops), maintaining retry budgets, and tracking `x-death` by queue/reason.

**Avoid confusion:** `basicReject(tag,false)` when the source DLX points to terminal goes straight to terminal, not any wait queue. Splitting "transient retry" from "permanent terminal" under TTL+DLX requires dedicated routing/app republishing, whereas 4.3+ offers native delayed retry + terminal DLX.

### 12.5. Choosing an Approach

| Criterion | Native delayed retry (quorum 4.3+) | TTL+DLX retry cycle |
|---|---|---|
| Availability | RabbitMQ 4.3+ | Many RabbitMQ versions |
| Needs separate wait queue | No | Yes |
| Republishes via DLX every retry | No | Yes |
| Transfer loss risk across queues | Zero inter-queue handoffs per delay | Must vet **DLX safety** on every hop |
| Backoff | Linear via `min`/`max` config | Fixed TTL buckets or app scheduler |
| Poison terminal | `delivery-limit` + DLX | Separate budget/terminal routing |
| Trade-offs | 4.3 return vs. failed rules, intra-queue delay | Extra topology, `x-death` math, HOL/TTL caveats |

On greenfield 4.3+ clusters, **prefer evaluating native delayed retry** for transient errors paired with **at-least-once terminal dead-lettering** for poison/exhausted budgets. On 4.2 or multi-bucket retry topologies, migrate deliberately with fault injection rather than flipping policies wholesale.

## 13. Failure Matrix: Which Paths Keep Data vs. Which Can Lose It?

### 13.1. Never Conflate Different Types of "ACK"

Systems contain at least three independent acknowledgements:

1. **Publisher confirm:** tells the producer how the broker handled a publish attempt.
2. **Consumer ACK:** tells the broker a **delivery** completed per consumer contract.
3. **Internal DLX publisher confirm:** under at-least-once DLX, tells the source broker whether **target queues** confirmed receiving the dead letter.

None of these proves an HTTP payment charged **once** or PostgreSQL committed a business mutation. Keep broker transfers, consumer deliveries, and business transactions clearly distinct.

### 13.2. Dead-Lettering Fault Matrix

| Fault | At-most-once DLX (default) | At-least-once DLX (quorum source + proper config) |
|---|---|---|
| Valid exchange/binding, healthy target | Usually forwards | Transfers, awaits confirms, releases source |
| DLX exchange does not exist | May drop source message | Source holds pending; worker retries once fixed |
| Exchange fails to route to queue | May lose message | Source holds pending until valid route/confirm |
| Quorum target lost majority | Risk of loss on republish | Source holds pending awaiting target recovery |
| Target hits `max-length` + `reject-publish` | May lose message | Source holds pending; may block new ingress |
| One of multiple targets fails to confirm | Does not prove all targets got it | Source waits; already-confirmed targets may see duplicates on retry |
| Source policy changed at-least → at-most | N/A | **Unconfirmed pending messages may be deleted** |
| Source `overflow` changed to `drop-head` | No retention guarantee | **Falls back to at-most-once**, risking pending loss |
| Broker confirmed publish, consumer ACK lost | Can redeliver | Can redeliver; requires idempotency |

**Core trade-off:** at-most-once avoids dead-letter pileups at the source at the risk of dropping messages; at-least-once prevents handoff drops at the cost of **pending buildup, duplicates, and backpressure**. Align choice with business SLA and target DLQ operations.

### 13.3. Target Quorum Loss Is Independent of Source Quorum Loss

Source and target can be two quorum queues in **the same RabbitMQ cluster** hosted on different member sets. If the target loses majority while the source stays healthy:

```text
Source work.qq: 2/3 available  → still commits writes
Target failed.qq: 1/3 available → cannot confirm publishes
```

With at-least-once DLX, the source refuses to retire pending dead letters despite holding its own majority. Monitor **membership, leader, and online status of both source and terminal targets**, never just cluster node count.

### 13.4. What If the Target Received It Yet Confirm Was Lost?

The internal worker cannot tell whether the target persisted it, so it retries the dead letter:

```text
Source dead letter X
  → Target receives X
  → Confirm lost
  → Internal worker retries X
  → Target holds a second copy of X
```

At-least-once permits duplicates. If a terminal replay tool reads both copies and sends them back to main, the main consumer needs **stable `eventId`/`operationId`** and a transactional inbox to avoid double business effects.

### 13.5. "DLQ Ready=0" Can Mean Several Things

An empty terminal queue never proves zero poison errors:

- No messages failed yet.
- Source is holding them pending due to a broken target route.
- Messages were dropped under at-most-once.
- Another consumer already consumed/ACKed the DLQ.
- Terminal queue expired via TTL or overflowed/purged.
- An operator replayed or deleted messages before auditing.

To diagnose, cross-check **source dead-letter rates/pending counts, DLX topology, terminal queue depth/age, app error categories, publisher confirms, and business operation state**.

## 14. Protecting Business Effects: Quorum + DLX Still Require Idempotency

### 14.1. Scenario: DB Committed Yet Consumer Has Not ACKed

```mermaid
sequenceDiagram
    autonumber
    participant Q as Quorum work queue
    participant A as Consumer A
    participant DB as PostgreSQL
    participant B as Consumer B
    Q->>A: Deliver evt-order-401
    A->>DB: BEGIN + INSERT inbox + UPDATE order
    DB-->>A: COMMIT OK
    A--xQ: basic.ack lost due to connection close
    Q->>B: Redeliver evt-order-401
    B->>DB: Check inbox/eventId
    DB-->>B: Already processed, no-op
    B-->>Q: ACK new delivery
```

If A lacks an inbox or branches on `redelivered=false`, business state mutates twice. Quorum replication, publisher confirms, and reliable dead-lettering **do not span a transaction across RabbitMQ and PostgreSQL**.

### 14.2. Simple Transactional Inbox

PostgreSQL DDL example:

```sql
CREATE TABLE IF NOT EXISTS processed_events (
    tenant_id TEXT NOT NULL,
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash CHAR(64) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, consumer_name, event_id)
);

CREATE TABLE IF NOT EXISTS business_operations (
    tenant_id TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    result TEXT NOT NULL,
    PRIMARY KEY (tenant_id, operation_id)
);
```

Consumer algorithm:

```text
BEGIN a PostgreSQL transaction
  validate tenant/schema/eventId
  INSERT processed_events(... eventId ...)
    ON CONFLICT DO NOTHING
  If duplicate eventId:
    compare fingerprint/operation identity
    if match → COMMIT no-op then consumer ACK
    if mismatch → ROLLBACK, quarantine
  If new event:
    INSERT business_operations(... operationId ...)
      ON CONFLICT DO NOTHING
    if operation already exists:
      reconcile aggregate/result/amount
      COMMIT event marker, skip applying side effect twice
    if new operation:
      conditional UPDATE business state
      if invalid → ROLLBACK entire transaction
COMMIT
consumer basicAck matching deliveryTag/channel
```

**Writing the processed marker and updating business state in separate transactions is broken**: crashing mid-way leaves a phantom marker or duplicate update. Likewise, calling a payment gateway inside a PostgreSQL transaction **never rolls back HTTP side effects**. Provider idempotency keys and reconciliation stay mandatory.

### 14.3. Never Use Broker Delivery Count as the Sole Business Retry Budget

Consider a payment provider timeout:

```text
AMQP delivery #1:
  app retries provider call 3 times
  then basic.reject(requeue=true)

AMQP delivery #2:
  app retries provider call 3 more times
```

The broker only counts one or two failed deliveries while the provider received **up to six HTTP requests**. If the developer mints a fresh `paymentOperationId` per attempt, double charging is likely.

Business policies must track:

- Stable `eventId` and `operationId`.
- Total attempts per operation, max elapsed duration, and deadline.
- Distinct `FAILED`, `UNKNOWN`, and `CONFIRMED` external dependency states.
- Provider-supported idempotency keys plus status lookup/reconciliation.
- Terminal action and safe manual replay paths.

### 14.4. Producer Outbox Paired with Publisher Confirms

Producers must record **business state + outbox row in one DB transaction**, then let a dispatcher publish with confirms and mandatory returns. If a confirm times out, state remains `PENDING/UNKNOWN`; the dispatcher retries with **the same event ID**, even if the message already reached the broker.

```text
Producer DB transaction:
  UPDATE business state
  INSERT outbox(eventId, payload)
COMMIT

Dispatcher:
  publish persistent event
  await broker confirm + no mandatory return
  mark outbox CONFIRMED
```

An outbox can emit a duplicate if confirm ACK arrives yet the DB status update fails; the consumer inbox ensures duplicates **do not repeat business effects**. Never label this pattern an exactly-once distributed transaction.

### 14.5. TTL Limits and Replay Horizon

If a terminal DLQ retains messages for 60 days while the inbox dedup table purges after 7 days, replaying a 30-day-old DLQ entry tricks the consumer into treating it as new. Keep **processed event markers / operation tombstones** longer than the replay window, or block/reconcile replays past supported horizons.

Never rotate message IDs or operation IDs when replaying the same business intent merely to bypass unique constraints. Genuine business corrections require explicit new contracts, versions, and state transitions distinct from replaying old events.

## 15. Metrics, Alerts, and Poison Message Monitoring

### 15.1. Monitor Three Places: Source, Target, and Business

| Component | Signal / metric | Meaning |
|---|---|---|
| Source quorum | Ready/Unacked, pending dead-letters, delivered/redelivered | Backlog, poison loops, handoff progress |
| Source members | Leader/online Raft members, majority status | Whether broker can still commit |
| Delivery limit | Exceeded counts, `x-delivery-count`, `x-acquired-count` samples | True processing errors vs. explicit returns |
| Internal DLX worker | Retries, failed target confirms, pending bodies | Whether at-least-once DLX is jammed |
| Terminal DLQ | Depth, oldest message age, reason breakdown | Items needing manual intervention |
| Publisher | Confirm ACK/NACK/timeout, mandatory returns, blocked | Whether client publishes validly |
| Consumer | Success, permanent, transient, retry loops, callback latency | What the app does with deliveries |
| PostgreSQL | Business commits, inbox duplicates, ledger conflicts | Whether side effects duplicated or missed |
| Storage/cluster | Disk/memory alarms, quorum leaders, network partitions | Why source or target stopped accepting writes |

No single broker metric proves **business succeeded**. `messages_ready=0` never suffices; check consumer DB commits, idempotency outcomes, and external provider reconciliation.

### 15.2. Illustrative Application Metrics

```text
consumer_processing_total{service,event_type,outcome}
consumer_retryable_error_total{service,error_category}
consumer_permanent_error_total{service,error_category}
consumer_poison_redelivery_total{queue}
consumer_business_duplicate_total{service}
consumer_business_commit_latency_seconds{service}

publisher_confirm_ack_total{exchange}
publisher_confirm_nack_total{exchange}
publisher_confirm_unknown_total{exchange}
publisher_return_unroutable_total{exchange}

quorum_dead_letter_pending{queue}
terminal_dlq_depth{queue}
terminal_dlq_oldest_age_seconds{queue}
dead_letter_handoff_failure_total{source_queue,reason}
business_operation_unknown_total{service}
```

These are **proposed metric names**, not claims that RabbitMQ/Prometheus exporters ship all of them by default. Avoid high-cardinality labels like unbounded `eventId`, `operationId`, or `tenantId` in Prometheus; keep those inside access-controlled structured logs/traces.

### 15.3. Meaningful Alerts

| Signal | Likely cause | First action |
|---|---|---|
| Redeliveries spike yet failed count stays flat (4.3+) | App uses `basic.nack(requeue=true)` expecting `delivery-limit` | Check settlement; switch to bounded retry/`basic.reject` as needed |
| Terminal DLQ surges right after deploy | Schema mismatch, bug, overly tight limit | Inspect release, sample reason/fingerprint, halt replay |
| Source pending DLX grows, target Ready stays 0 | DLX missing binding, target unavailable/lost quorum | Verify exchange/binding/vhost/target confirms |
| Queue hits full when terminal target is down | At-least-once source retains pending, `reject-publish` | Restore target, throttle ingress, adjust headroom if sensible |
| Dead-lettered messages vanish despite healthy source | At-most-once dead lettering or policy fallback | Check effective strategy/overflow, logs, incident review |
| Messages dropped at delivery limit | Missing DLX route or wrong policy | Declare/verify terminal route and audit |
| Confirm latency jumps, rising `UNKNOWN` | Disk alarms, leader failover, replication lag | Check quorum health/flow, bound publishes |
| Consumer DB commits yet redelivers | Lost consumer ACK, closed connection | Rely on inbox/no-op dedup; never repeat side effects |
| DLQ replay triggers double charge | Missing operation identity/idempotency | Halt replay, reconcile provider, fix business guard |

### 15.4. CLI Inspection

```bash
# On LAB RabbitMQ broker with vhost permissions:
rabbitmqctl list_policies -p /qq-poison
rabbitmqctl list_queues -p /qq-poison \
  name type messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p /qq-poison \
  source_name destination_name routing_key
rabbitmq-queues quorum_status --vhost /qq-poison lab.poison.work.qq
rabbitmq-diagnostics alarms
```

Both quorum source and quorum target (if used) need **member majority**; losing majority stalls client confirms and internal DLX worker confirms alike. Check logs, alarms, partitions, and real membership rather than cluster node counts alone.

### 15.5. Why Can a Terminal DLQ Grow Unboundedly?

If a bad release introduces widespread schema incompatibility, tens of thousands of messages pour into the DLQ. At-least-once dead-lettering prevents handoff drops yet **cannot fix bugs**. Use admission control to pause faulty producers, roll back bad releases, rate-limit replays, enforce retention, and audit data rather than merely adding cluster nodes until alerts quiet down.

## 16. Runbook: Triage, Recovery, and Controlled Redrive of the Terminal DLQ

### 16.1. When Spotting a Repeating Error Message

1. Pull `eventId`, `operationId`, `tenantId`, and `schemaVersion` from authorized logs/traces without pasting raw PII payloads into public tickets.
2. Classify the failure as **permanent**, **transient**, or **`UNKNOWN` external side effect** rather than guessing from a stack trace alone.
3. Inspect `redelivered`, `x-delivery-count`, and `x-acquired-count` per broker version; if using `basic.nack` on 4.3+, verify why failed counts aren't incrementing.
4. Confirm effective `delivery-limit`, DLX, and `dead-letter-strategy` on the source queue.
5. Verify the terminal target queue exists, bindings/keys/vhost align, and quorum/space/permissions are healthy.
6. For transient failures, throttle ingress and use bounded delayed retries without hot-looping.
7. For permanent failures, quarantine to terminal and fix the producer schema or consumer bug before replaying anything.
8. If an external provider returned `UNKNOWN`, **reconcile by operation ID** before issuing another side effect.
9. Record remediation audit trails, fixed release versions, and verification results.

**Never call `basicAck` just to shrink Unacked** if the business transaction failed to commit or the message has not been safely handed off per SLA. A "clean" queue chart never replaces business correctness.

### 16.2. When At-Least-Once DLX Gets Stuck

Symptoms:

```text
Source quorum: rising pending dead letters
Terminal target: Ready stays flat
Publishers: hitting reject-publish or confirm latency spikes
```

Procedure:

1. Verify the DLX exists and routes the right key to the terminal queue.
2. Inspect target queue type, leader, online quorum members, length/overflow limits, and storage alarms.
3. Check broker logs for internal republish errors, target confirms, and routing failures.
4. Verify the source runs `at-least-once` + `reject-publish`; never switch to `drop-head` to "drain faster" by losing data.
5. Recover the target or fix bindings/policies under approved change control.
6. Watch pending DLX fall, terminal depth rise, duplicates appear, and business handoffs settle.
7. Close the incident only after reconciling critical event/operation IDs, never merely because source depth dropped.

**Duplicate deliveries upon target recovery are expected under at-least-once.** If operators see two copies of one event in the DLQ, never purge one by eye; rely on identity validation and idempotent replay tooling.

### 16.3. When the Target Queue Loses Quorum

A 3-member quorum target down to 1 online member **cannot confirm new publishes**. An at-least-once source holds pending dead letters and may eventually hit full limits.

Priorities:

- Restore members/network so the target regains majority.
- Never force a minority leader or delete/redeclare the target to silence alarms.
- Never reset source policies in ways that drop pending messages.
- If a node died permanently, follow version-matched quorum membership/DR runbooks.
- Throttle publisher ingress and watch source/target disk headroom.

With a classic target, failure modes differ yet the principle remains: **require confirms** and avoid dropping unconfirmed messages.

### 16.4. When `delivery-limit` Is Too Low

Suppose the app uses `@Retryable(maxAttempts=3)` inside the listener alongside `delivery-limit=3`. Business handlers run **more than three times**; during a DB blip, healthy messages get exiled to terminal too early.

Fix:

1. Establish **a single authoritative attempt source**—either broker failed deliveries or a business operation ledger.
2. Audit Spring Retry / Java loops, DB timeouts, provider retries, and broker redeliveries together.
3. Match backoff/limits to business deadlines.
4. Validate any broker policy edits in a lab matching your exact RabbitMQ/Spring versions.
5. Maintain terminal inspection/replay flows for exhausted messages.

Never set `delivery-limit=-1` by default just to "cure" exhausted messages. Fix classification, retry policies, and hot-loop guards instead.

### 16.5. Controlled Redrive

```mermaid
flowchart TD
  DLQ[("Terminal DLQ")] --> SELECT["Select event by reason, tenant, age"]
  SELECT --> CHECK{"Schema/business state/deadline<br/>and idempotency guard valid?"}
  CHECK -->|No| HOLD["Hold / manual reconciliation"]
  CHECK -->|Yes| PUB["Republish rate-limited,<br/>mandatory returns + confirms"]
  PUB --> CF{"Confirm ACK and no return?"}
  CF -->|No / UNKNOWN| RETRY["Retain source DLQ delivery<br/>or durable replay ledger"]
  CF -->|Yes| ACK["ACK delivery from DLQ"]
  ACK --> TRACK["Track business outcome<br/>and duplicate/no-op"]
```

For a redrive tool reading the DLQ with manual consumer ACK:

```text
Consume terminal delivery (manual ACK)
  → validate tenant, schema, operation ID, and deadline
  → publish to main exchange with same eventId / business operationId
  → await publisher confirm + mandatory returns
  → ACK terminal delivery
```

Crashing **after publish confirm yet before DLQ ACK** redelivers the terminal item and republishes a second copy—an **at-least-once handoff** requiring main consumer inbox/ledger deduplication. ACKing the DLQ before publishing risks **losing the message** on crash—avoid doing so.

**Never load every DLQ message into RAM and blast republishes.** Enforce batch sizes, rate limits, in-flight byte caps, per-tenant quotas, audit approvals, and circuit breakers. Replay only after fixing the root bug or dependency; otherwise you regenerate the same poison loop.

### 16.6. Data Corruption and Tenant Isolation

DLQ payloads may hold PII, payment references, or order identities. Never paste full message bodies into chat/tickets or share broker credentials. Enforce least-privilege read/replay accounts, TLS, audit trails, and bounded retention.

Never trust unverified `tenantId` or routing keys sent by publishers as authorization. Consumers and redrive tools must verify tenant ownership before applying side effects or replaying across tenant queues.

## 17. Practice Labs: Eleven Tests for Poison / Delivery-Limit / DLX Safety

### 17.1. Lab Preparation

Execute solely inside **`/qq-poison` on an isolated lab cluster**. Stopping nodes, breaking bindings, changing DLX strategies, or filling queues risks data loss and **must never touch production or shared brokers**.

Preparation:

- RabbitMQ **4.3+** to verify counters and native delayed retry (note behavioral differences if testing 4.2).
- Quorum source `lab.poison.work.qq` on a healthy three-member cluster.
- DLX/terminal queue/bindings matching Section 6 names.
- Policy `lab-poison-safe` setting `delivery-limit=3`, `at-least-once`, `reject-publish`, DLX, and native delayed retry where suitable.
- Java producer/consumer from Section 10 or equivalent Spring listener.
- Management UI, CLI, and access to broker logs/metrics.
- A log sheet recording event IDs, `x-death` reasons, and business outcomes per test.

**Note:** use dedicated test source/target queues when intentionally breaking topology. Never delete a terminal DLQ holding important messages even in labs unless confirmed disposable.

### 17.2. Test A — Healthy Message

1. Publish `OK` with persistent delivery mode and `messageId`.
2. Consumer succeeds and calls `basicAck(tag,false)`.
3. Inspect source Ready/Unacked and terminal DLQ.

**Expected:** message does not enter DLQ and does not repeat. In real apps, ACK **strictly after business DB commit**.

### 17.3. Test B — Permanent Bad Schema

1. Publish `BAD_SCHEMA`.
2. Consumer classifies it as unfixable and calls `basicReject(tag,false)`.
3. Check terminal queue and `x-death` header.

**Expected:** dead-letters immediately with `reason=rejected`; **does not wait for `delivery-limit`**. The at-least-once internal worker confirms target delivery before releasing the source.

### 17.4. Test C — Always Fail with `basicReject(requeue=true)`

1. Publish `ALWAYS_FAIL` via the Java lab client.
2. Consumer calls `basicReject(tag,true)` on every attempt.
3. Observe `x-delivery-count`/`x-acquired-count` headers, native delayed retry pauses, and queue depth.
4. Once `delivery-limit` trips, inspect terminal DLQ and `x-death.reason=delivery_limit`.

**Expected:** failed delivery count climbs on RabbitMQ 4.3+, and exceeding the limit dead-letters rather than requeueing forever. Exact callback totals/timings reflect broker version/scheduling; record observed counts instead of hardcoding.

### 17.5. Test D — Comparing `basicNack(requeue=true)`

On a **dedicated short-lived lab queue under close supervision**, swap the consumer action to:

```java
channel.basicNack(tag, false, true);
```

**Expected on RabbitMQ 4.3+:** acquired count rises while failed delivery count stays unchanged due to explicit return; **`delivery-limit` never stops** this loop. Without a delayed-retry policy, it spins hot. Stop the consumer promptly rather than letting it burn endlessly.

### 17.6. Test E — Missing DLX When Exceeding Limit

Create a **fresh test quorum source** with `delivery-limit=2` and **no DLX configured**, send a disposable message, and exceed the limit.

**Expected:** the message gets **dropped** with no copy saved at any terminal queue. This is why RabbitMQ docs urge configuring a DLX alongside quorum poison limits. Never run this test on real work queues.

### 17.7. Test F — Broken DLX Binding Under At-Most-Once

Create another **test quorum source** using `dead-letter-strategy=at-most-once`, pointing to an exchange whose routing key **matches zero queues**. Send a test message and reject without requeue.

**Expected:** zero messages confirmed in target; the source may discard the message. This at-most-once loss mode cannot be cured by adding more source quorum replicas.

### 17.8. Test G — Broken DLX Binding Under At-Least-Once

Create a **dedicated test** quorum source meeting all at-least-once prerequisites with a **non-matching DLX binding**:

1. Reject a test message.
2. Observe source pending dead letters and broker logs.
3. Add the valid binding to a healthy target queue.
4. Watch internal retries forward the message to the target.

**Expected:** source preserves pending rather than dropping silently; once routing is fixed, the target receives it. Duplicates remain possible if a target previously persisted it before its confirm got lost.

### 17.9. Test H — Target Quorum Loses Majority

Strictly on an **isolated lab cluster**, configure a 3-member quorum terminal target. Take two target members offline while keeping the source in quorum (may require differing member sets):

1. Reject one source message.
2. Observe target fails to confirm while source pending grows.
3. Restore target majority and let the internal worker retry.
4. Check terminal records and source resource footprint.

**Expected:** at-least-once preserves pending handoffs under supported conditions while inducing **backpressure**. Never force a minority leader; recover proper quorum.

### 17.10. Test I — Source Cap and `reject-publish`

Create a test source with small `max-length`, `overflow=reject-publish`, at-least-once DLX, and an unavailable target. Publish a handful of messages with confirms:

**Expected:** pending dead letters occupy the queue cap; new publishers get rejected or blocked per broker/limit rules. This is **intended resource protection**, not a bug to undo via `drop-head`.

### 17.11. Test J — Hazardous Policy Change (Dry-Run + Simulation)

Never flip at-least-once to at-most-once on a source holding valuable data. In a **lab simulation using dummy events**:

1. Build a pending dead letter by taking the target offline intentionally.
2. Record queue depths, message IDs, and effective policy.
3. Consult docs on switching strategy or `overflow` to `drop-head`.
4. Strictly with disposable test data, apply the policy change and observe whether pending messages survive or disappear.

**Expected:** proves **unconfirmed pending dead letters can be deleted** on strategy fallback. Production edits require preflight `pending=0` or safe draining/audits.

### 17.12. Test K — High Prefetch and Batch Consumer Crashes

On a dedicated lab queue, set `prefetch=10`, hold multiple Unacked test messages, and intentionally kill the **lab consumer process**. Observe redeliveries, counters, and limits.

**Expected:** multiple unacked deliveries all record failures on session/channel drop and advance toward `delivery-limit` together. With tight limits, **healthy messages can get sent to terminal** during batch crashes. Weigh throughput/prefetch against blast radius instead of tuning limits for a single isolated message.

### 17.13. Lab Sign-Off Table

| Case | What to verify | Conclusion |
|---|---|---|
| A | ACK, DLQ stays unchanged | Happy path |
| B | Terminal `reason=rejected` | Permanent errors exit immediately |
| C | Failed count increments, `delivery_limit` | Poison cap on 4.3+ |
| D | `basicNack` skips failed counter | Never rely on limit to stop explicit returns |
| E | Message dropped without DLX | Poison data-loss risk |
| F | At-most-once wrong binding | DLX unsafe when target unreachable |
| G | At-least-once wrong binding → pending | Protects message at backlog cost |
| H | Target quorum lost → pending | Source/target availability coupled |
| I | Source limit reached, `reject-publish` | Data safety causes ingress backpressure |
| J | Risky policy fallback | Never alter strategy while pending > 0 |
| K | Crash under high prefetch | Can dead-letter entire unacked batch |

**Evaluate using real event IDs and headers.** Management UI samples on intervals and may miss brief Ready states. Never rely solely on a queue-depth snapshot to prove `delivery-limit` or at-least-once handoffs.

## 18. Self-Assessment Questions and Answers

### 18.1. Poison Messages and Counting Mechanics

**Q1.** Is a poison message always malformed JSON?

**Answer:** No. Causes include bad payloads, invalid business state, code bugs, consumer crashes, or transient outages; what defines a poison message is **repeatedly failing/requeueing without completing**, disrupting main processing. Classify errors before deciding to retry.

**Q2.** What is the default quorum queue `delivery-limit` in RabbitMQ 4.0+?

**Answer:** Per current RabbitMQ docs, **20**. RabbitMQ 3.13 had no equivalent default limit. Always inspect broker version and effective policy rather than assuming identical defaults across releases.

**Q3.** Does `delivery-limit=3` guarantee the service calls the payment provider at most three times?

**Answer:** No. It caps **failed broker deliveries** per version rules, unaware of Spring Retry loops or HTTP retries inside a single delivery. Use a business operation ledger and provider idempotency keys.

**Q4.** From RabbitMQ 4.3, does `basicNack(tag,false,true)` increment broker `delivery-count`?

**Answer:** **No**, under "explicit returns do not mark failure." It advances acquisition counts without approaching the delivery limit; relying on it to break poison loops risks infinite looping.

**Q5.** Which Java Client call in 4.3+ marks a failed delivery while requeueing?

**Answer:** `channel.basicReject(tag, true)`. It logs a failed delivery and pairs with quorum native delayed retry `delayed-retry-type=failed`, though still does not replace business retry budgets.

**Q6.** Does `basicReject(tag,false)` wait for `delivery-limit` before entering the DLQ?

**Answer:** No. It requests **immediate reject without requeue**, forwarding directly via the configured DLX (or dropping if none exists). Permanent schema failures need not burn the broker retry budget.

**Q7.** Does `x-acquired-count` equal to 7 prove the business handler executed seven times?

**Answer:** No. It counts **broker deliveries handed to consumers**, not whether callbacks executed, transactions committed, or HTTP calls fired.

**Q8.** A terminal message shows `x-death.reason=delivery_limit` with `count=1`. Did it fail only once?

**Answer:** No. It was **dead-lettered once from that queue for that reason**. Earlier failed deliveries before tripping the limit are tracked separately.

### 18.2. Reliable Dead-Lettering

**Q9.** A quorum source holds Raft majority; does default DLX republishing automatically give at-least-once guarantees?

**Answer:** No. Default dead-lettering is **at-most-once**; the source can retire the message before the target confirms receipt. Enable `at-least-once` strategy on the quorum source with all mandatory settings.

**Q10.** What is the single most commonly forgotten prerequisite for at-least-once dead-lettering?

**Answer:** `overflow=reject-publish`. Leaving `drop-head` causes RabbitMQ to silently fall back to **at-most-once**, even when `dead-letter-strategy=at-least-once` is set.

**Q11.** What does an at-least-once source do when a quorum target loses majority?

**Answer:** It holds **pending dead letters** and retries internal republishes until the target confirms under supported conditions. Backlog counts against queue caps, risking `reject-publish` and resource pressure.

**Q12.** If the target received a dead letter yet its confirm got lost, can two copies land in terminal?

**Answer:** Yes. Internal dead-letter workers retry, producing **duplicates**. At-least-once is not exactly-once; terminal replay must preserve event IDs and rely on downstream idempotency.

**Q13.** Is switching a source policy from `at-least-once` to `at-most-once` always safe while dead letters are pending?

**Answer:** No. Unconfirmed pending dead letters **may be discarded**. Flipping `overflow` to `drop-head` triggers the same fallback; check pending=0 and plan changes carefully.

**Q14.** A quorum source holds transient-mode messages targeting a durable classic queue. Will terminal messages always survive a broker restart?

**Answer:** No. RabbitMQ preserves **original delivery mode** when dead-lettering; a durable target does not turn transient messages persistent. Publish persistent messages upfront when both source and target require restart survival.

**Q15.** The DLX exchange exists yet has no binding to the target queue. Does `basicReject(false)` prove safe DLQ persistence?

**Answer:** No. Unbound routing fails; at-most-once drops it, whereas at-least-once holds pending and retries/logs. Verify exchanges, routing keys, bindings, vhosts, and target health.

### 18.3. Retries, Operations, and Business Logic

**Q16.** Does RabbitMQ 4.3 native delayed retry require a separate TTL wait queue?

**Answer:** No. It retains returned messages inside the quorum queue with linear delay/backoff. TTL+DLX is a distinct pattern adding extra inter-queue hops and DLX safety concerns.

**Q17.** Does `delayed-retry-type=failed` delay `basicNack(requeue=true)` on 4.3+ as a failed attempt?

**Answer:** No under 4.3 classification: `basic.nack` does not mark a failure, falling under **returned** rather than **failed**. Choose `all` or `returned` if explicitly delaying returns, while still managing retry budgets separately.

**Q18.** Why can `prefetch=100` send an entire group of messages to the DLQ during crash loops?

**Answer:** Each crash requeues dozens of Unacked deliveries simultaneously, advancing failure counters across the batch until healthy messages hit the limit together. Quorum docs warn that large prefetch amplifies batch discard/dead-letter blast radius.

**Q19.** If a producer receives publisher confirm ACK, did the consumer definitely commit to the DB?

**Answer:** No. Publisher confirms cover broker ingress only; consumers commit transactions separately, ACK after commit, and guard against redelivery via inboxes. Quorum replication never merges broker and DB into one distributed transaction.

**Q20.** An operator replays old terminal events using newly generated `eventId`s to bypass inbox unique constraints. Is that safe?

**Answer:** Not for the same business operation. It defeats deduplication and repeats side effects. Preserve original event/operation IDs on retries of the same intent; new business corrections require explicit new contracts and state transitions.

### 18.4. Log Analysis Exercise

After upgrading RabbitMQ 4.2 → 4.3, logs record:

```text
eventId=evt-999
consumer failures=153
x-acquired-count=154
x-delivery-count=0
queue policy delivery-limit=20
settlement=basic.nack(requeue=true)
```

**Question:** Why hasn't the message moved to the DLQ? What are the ways to fix it?

**Guided answer:** 4.3 no longer counts explicit `basic.nack` returns as failures, leaving `x-delivery-count=0` below 20. Fix by switching to `basic.reject(requeue=true)` (paired with native delayed retry `failed`), or implementing an application retry budget + terminal reject branch. Inspect the root exception, idempotency, and circuit breakers too—lowering `delivery-limit` to 1 will not help while `x-delivery-count` stays 0.

### 18.5. Payment Design Exercise

A service handles `ChargeInvoice`:

```json
{
  "eventId": "evt-charge-881",
  "tenantId": "tenant-a",
  "invoiceId": "INV-881",
  "paymentOperationId": "payop-881",
  "businessExpiresAt": "2026-12-01T10:00:00Z"
}
```

Requirements:

1. No double charges if publisher confirm or consumer ACK gets lost.
2. Retry HTTP 429/503 with backoff without exceeding deadline.
3. Route invalid schemas and auth conflicts to terminal immediately.
4. On provider timeouts post-request, reconcile `UNKNOWN` status before retrying.
5. Guarantee at-least-once terminal DLQ handoff and audited manual replay.
6. Never silently drop payment events when the terminal target goes down.
7. Emit metrics detecting pending DLX buildup, broker `reject-publish`, and business outcomes.

**Hint:** producer transactional outbox + confirms/returns, stable `paymentOperationId`, quorum source with `delivery-limit` guardrail, native delayed retry `failed` (4.3+), at-least-once DLX + `reject-publish`, durable terminal queue, transactional inbox + payment operation ledger, and provider idempotency/reconciliation. Enforce deadlines **before firing side effects**, never substituting TTL or delivery counts for business deadlines.

## 19. Mistakes and Anti-Patterns to Avoid

| Anti-pattern | Why it is wrong? | Alternative |
|---|---|---|
| `basicNack(requeue=true)` on 4.3 expecting `delivery-limit` to halt | Explicit returns skip failed counter | `basicReject(requeue=true)` or bounded app retry |
| Tight `basicReject(requeue=true)` without delay | Hot-loops before hitting limit | Native delayed retry/backoff, circuit breakers |
| Setting `delivery-limit=-1` by default | Poison can loop forever | Finite limit + DLX/alerts |
| Missing DLX | Exceeding limit drops messages | Terminal DLX/queue with retention |
| Enabling at-least-once alongside `drop-head` | Silently falls back to at-most-once | `overflow=reject-publish` |
| Seeing `dead-letter-strategy=at-least-once` and skipping effective checks | Policy precedence or queue type may override | Inspect effective config/type |
| Assuming source reject succeeded when target lacks binding/quorum | Target never confirmed handoff | At-least-once pending + repair target |
| Flipping at-least → at-most with pending backlog | Unconfirmed pending messages may be wiped | Drain/reconcile under change plan |
| Low source `max-length` expecting zero ingress blocking | Pending dead letters count toward limits | Size headroom, alerts, rate limits |
| Reading `x-death.count=1` as one business attempt | Counts dead-letter events per queue/reason | Business attempt ledger |
| Treating `x-acquired-count` as HTTP call count | Acquisition never proves handler/provider execution | App metrics and operation ledger |
| ACKing before DB COMMIT | Crash drops business effect | ACK post-commit |
| Enabling AMQP `autoAck` for payments | Crash post-delivery never requeues | Manual ACK / appropriate Spring `AUTO` |
| Treating publisher confirm ACK as consumer finished | Independent ACKs | Business completion/reconciliation |
| Ignoring mandatory returns | Unroutable publishes still confirm | Correlate confirm + return |
| Minting new event/operation IDs during DLQ replay | Bypasses dedupe, duplicates effects | Preserve IDs, idempotent redrive |
| Stacking 3× Spring Retry and 3× broker limit unknowingly | Multiplies total external calls | Unified budget/reconciliation |
| Raising prefetch sharply on flaky consumers | Crashes batch-redeliver/dead-letter many messages | Bounded prefetch, supervisor |
| Purging DLQs to quiet alerts | Destroys evidence and lost business work | Review, retention, controlled cleanup |
| Deleting queues/topology in production for tests | Real data loss risk | Isolated lab vhosts/clusters |

**Table summary:** broker delivery limits and at-least-once DLX are strong guardrails, yet **never constitute a full business retry or transaction engine**. Document boundaries in contracts and test against your **live broker version**.

## 20. Production Checklists, References, and Conclusion

### 20.1. Version and Counter Checklist

- [ ] Verified exact **RabbitMQ broker version** across the cluster, not just Java Client/Spring AMQP versions.
- [ ] Know default quorum `delivery-limit` on your release (**20 in RabbitMQ 4.0+**).
- [ ] Audited effective `delivery-limit`, policy priority, and optional queue arguments.
- [ ] On upgrades to 4.3+, audited `basic.nack` vs. `basic.reject` across all poison-handling consumers.
- [ ] Never use `x-acquired-count` as handler execution count.
- [ ] Never use `x-death.count` as DB/API call count.
- [ ] Never rely on `redelivered` for business deduplication.
- [ ] Application owns attempt budgets whenever domain rules cap external calls.

### 20.2. Dead-Letter Handoff Checklist

- [ ] Source queue declared `x-queue-type=quorum`, durable/non-exclusive, with proper members/majority.
- [ ] DLX exchange created beforehand with valid bindings/routing key to terminal queue.
- [ ] Target type, durability, members, and disk capacity match business SLA.
- [ ] Critical sources enable `dead-letter-strategy=at-least-once`.
- [ ] Source explicitly configures **`overflow=reject-publish`**, never `drop-head` or silent fallback.
- [ ] Broker feature flags and release prerequisites for at-least-once DLX verified.
- [ ] `max-length`/`max-length-bytes` capacity planned accounting for pending dead letters.
- [ ] Publishers send persistent messages whenever durable classic targets must survive restarts.
- [ ] Monitoring tracks pending/unconfirmed DLX, target confirms/routing, ages, and duplicate risk.
- [ ] Strictly prohibit switching at-least-once → at-most-once or overflow → `drop-head` while pending > 0.
- [ ] Lab-tested target unavailable, broken binding, full target, and target quorum loss.

### 20.3. Consumer and Retry Checklist

- [ ] Consumers classify **permanent**, **transient**, **`UNKNOWN`**, and **duplicates**.
- [ ] Permanent failures reject without requeue straight to terminal.
- [ ] Transient errors enforce bounded backoff, deadlines, and circuit breakers without hot loops.
- [ ] When using native delayed retry, verified broker **4.3+** and matching `delayed-retry-type` for settlement.
- [ ] If using TTL+DLX, vetted safety per hop and tracked `x-death` by queue/reason.
- [ ] On 4.3+, consumers relying on broker failure budgets actually issue `basic.reject`/failed settlements rather than explicit `basic.nack` returns.
- [ ] Prefetch and concurrency keep crash blast radius bounded, with supervisors halting outage loops.
- [ ] Consumers ACK **strictly post-DB commit** paired with transactional inbox / unique operation ledger.
- [ ] Producers pair confirms, mandatory returns, and outboxes, keeping original event IDs on `UNKNOWN` retries.
- [ ] Payment/HTTP calls use provider idempotency keys and reconciliation rather than treating RabbitMQ confirms as external transactions.

### 20.4. Operations and Security Checklist

- [ ] Dashboards cover source Ready/Unacked, DLQ depth/age, DLX pending/handoff, alarms, and quorum health.
- [ ] Alerts fire on rising failure counts/consumer errors, unroutable target DLQs, and source `reject-publish`.
- [ ] Runbooks exist for pending buildup during target quorum loss.
- [ ] Policy-change runbooks snapshot before/after effective policies and reconcile messages.
- [ ] Redrives run in rate-limited batches with publisher confirms before ACKing terminal source deliveries.
- [ ] Manual replays preserve event/operation IDs, tenant isolation, business deadlines, and audit logs.
- [ ] Logs/tickets omit raw sensitive payloads; RabbitMQ/DB follow least privilege.
- [ ] Never purge/delete queues or force-reset quorum to silence poison alerts.
- [ ] All fault injections stay inside authorized lab vhosts/clusters.

### 20.5. Official References

Sources below govern protocol/broker semantics; always verify against **your environment's exact RabbitMQ and Spring AMQP versions**:

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): poison handling, `delivery-limit`, header counts, 4.3+ behaviors, dead-letter strategies, at-least-once prerequisites/caveats, native delayed retry.
- [RabbitMQ — Quorum Queues 4.2](https://www.rabbitmq.com/docs/4.2/quorum-queues): pre-4.3 `basic.nack` / failed-count behavior.
- [RabbitMQ — Quorum Queues 4.3](https://www.rabbitmq.com/docs/4.3/quorum-queues): acquired vs. delivery counts and native delayed retry.
- [RabbitMQ — RabbitMQ 4.3 Release Highlights](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release): explains unlimited returns and split counters.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): `rejected`, `expired`, `maxlen`, `delivery_limit` reasons, `x-death`, at-most-once safety, and internal confirms.
- [RabbitMQ — At-Least-Once Dead Lettering](https://www.rabbitmq.com/blog/2022/03/29/at-least-once-dead-lettering): failure scenarios, policy rules, and backpressure trade-offs.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.reject`, `basic.nack`, publisher confirms, and mandatory return behavior.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network faults, duplicates, ACK loss, and recovery.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): scopes, priorities, operator policies, and live edits.
- [RabbitMQ — Queue Length Limits](https://www.rabbitmq.com/docs/maxlength): `max-length`, `reject-publish`, overflow, and practical limits.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): prefetch/Unacked and crash impact.
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): manual vs. Spring AUTO ACK and container lifecycle.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): error handlers, reject/requeue, and exceptions.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): confirms/returns, `CorrelationData`, and publishing APIs.

### 20.6. Decision Diagram

```mermaid
flowchart TD
    IN["Consumer receives delivery"] --> V{"Payload/tenant/schema valid?"}
    V -->|"No"| P["basicReject(requeue=false)"]
    V -->|"Yes"| B{"Business operation committed?"}
    B -->|"Yes, valid duplicate"| ACK["basicAck"]
    B -->|"Not yet"| DO["Process inside transaction/idempotency"]
    DO --> RESULT{"Outcome"}
    RESULT -->|"DB commit success"| ACK
    RESULT -->|"Permanent"| P
    RESULT -->|"Transient, budget left"| RETRY["basicReject(requeue=true)<br/>native delayed retry on 4.3+"]
    RESULT -->|"UNKNOWN external"| REC["Operation reconciliation / hold"]
    RETRY --> IN
    RETRY -->|"Exceeds delivery-limit"| DLX{"DLX at-least-once?"}
    P --> DLX
    DLX -->|"Prerequisites met"| HOLD["Source holds pending<br/>awaits target confirms"]
    DLX -->|"Default at-most-once"| RISK["Target unavailable<br/>drop risk"]
    HOLD --> TARGET[("Terminal DLQ")]
    TARGET --> MANUAL["Review, bounded replay<br/>keep event/operation ID"]
```

This diagram outlines **one reference strategy**: for errors unsuitable for requeueing or brokers below 4.3, adjust retry/scheduler paths accordingly. The `UNKNOWN external` branch must reconcile with the external provider before triggering new charges or retries.

### 20.7. Conclusion

**Poison messages** are never solved merely by "requeueing until success." Quorum queues provide `delivery-limit` to shield brokers, yet **failed delivery** semantics changed sharply in RabbitMQ **4.3**: explicit `basic.nack` returns no longer advance `x-delivery-count` toward the limit, whereas `basic.reject` marks failed attempts. Consumers must match settlement calls, backoff, and business retry budgets **to the live broker version**.

**A dead-letter exchange does not guarantee messages reach the terminal queue automatically.** Default dead-letter republishing is **at-most-once**. Enabling at-least-once transfer from a **quorum source** demands `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, valid DLX/bindings, and matching version/feature flags. When targets go down, the source holds pending messages causing backpressure; upon recovery, terminal queues can see duplicates. Never flip `overflow` to `drop-head` while unconfirmed pending dead letters sit on the source.

Ultimately, **quorum replication, poison delivery limits, and at-least-once DLX solve distinct slices of the messaging pipeline**. End-to-end business safety still demands persistent publishers + confirms/returns, consumer ACKs after database commit, transactional inboxes/outboxes, stable operation IDs, idempotency, deadlines, and reconciliation. Pairing those layers with lab-verified failover and topology testing lets your RabbitMQ/Java/Spring AMQP system **preserve critical messages, isolate poison events, and recover safely under control**.
