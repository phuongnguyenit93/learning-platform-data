# Dead Letter Exchange and Causes of Dead Lettering

## Learning Objectives

After this lesson, you will be able to:

- Explain **dead lettering** in RabbitMQ, distinguish a **Dead Letter Exchange (DLX)** from a **Dead Letter Queue (DLQ)**, and describe a message's lifecycle from the source queue to the error destination.
- Identify the four typical groups of causes: **consumer reject/NACK with `requeue=false`**, **message TTL expiration**, **queue exceeding length limits via message eviction**, and **quorum queue exceeding delivery limit**.
- Point out scenarios that **do not automatically trigger dead lettering**: `basicAck`, `basicNack(...,true)`, connection loss causing message requeue, publisher confirm NACK, and an exchange with no bindings.
- Design DLXs, routing keys, bindings, target queues, policies, permissions, and retention safely, avoiding messages **leaving the source queue yet getting lost en route to the DLQ**.
- Read and interpret **`x-death`** metadata, the `rejected`, `expired`, `maxlen`, and `delivery_limit` reasons, along with first/last death headers when supported.
- Practice with Java Client and Spring AMQP, comparing **default at-most-once dead lettering** with **at-least-once dead lettering for quorum queues** when configured and supported.
- Organize retry/delay/parking, attempt caps, idempotency, security, and monitoring so failed messages can be processed or investigated in a controlled manner.

## 1. What Problem Does Dead Lettering Solve?

Order Service emits `commerce.order.created.v1`, and Billing Service reads from queue `billing.jobs`. In a real system, not every message is processed successfully right away:

1. The JSON payload is invalid or `schemaVersion` is unsupported.
2. The Billing DB is temporarily unavailable.
3. The message sat in the queue longer than it remained useful.
4. The queue accumulated a backlog past resource limits.
5. A message in a **quorum queue** kept getting redelivered, exceeding the `delivery-limit` policy.

If you just **ACK everything** to empty the queue, you can lose business data without a trace. If you just **NACK with `requeue=true` indefinitely**, a poison message can hog resources and cause a hot loop. **Dead lettering** lets RabbitMQ forward a message removed from a source queue to another exchange to route it to an appropriate handler.

```mermaid
flowchart LR
    P["Order Publisher"] --> E{"Main exchange"}
    E --> Q[("Billing work queue")]
    Q --> C["Billing consumer"]
    C -->|"Success → basic.ack"| B["Business DB"]
    C -->|"Reject / NACK without requeue"| Q
    Q -->|"Dead letter"| X{"Dead Letter Exchange"}
    X --> D[("Dead Letter Queue / Parking")]
    D --> O["Investigate • fix • controlled replay"]
```

**Key point:** RabbitMQ dead-letters **from a source queue**, not as an "exchange-wide error state." The main exchange routes messages upon publish; **a DLX is the destination exchange for an internal broker republish after a queue decides to dead-letter**.

### 1.1. Dead Letter Exchange vs. Dead Letter Queue

| Component | Role | What Must Be Configured |
|---|---|---|
| **Source/work queue** | Holds messages and triggers the dead-letter condition | DLX name, optional dead-letter routing key via policy/arguments |
| **Dead Letter Exchange (DLX)** | Receives the message copy republished internally by the broker | Must exist/be active at dead-letter time; matching type (direct/topic/fanout...) |
| **DLX binding** | Selects target queue(s) from the routing key | Binding between DLX and DLQ must match |
| **Dead Letter Queue (DLQ)** | Queue actually holding messages needing investigation, retry, or parking | Durable/retention/limits/access/monitoring, optionally quorum per requirements |
| **Replay worker/operator** | Analyzes root causes and decides on reprocessing | Deduplication, backoff, max attempts, permissions, and audit |

**There is no special exchange type named "DLX" in the AMQP protocol.** A regular direct exchange becomes a DLX when referenced by a source queue's `dead-letter-exchange`; **a DLQ is also an ordinary RabbitMQ queue** and does not come with built-in recovery or infinite retention by itself.

### 1.2. One DLX Name Can Serve Multiple Source Queues

Example:

```text
Billing work ──rejected──┐
Inventory work ─rejected─┤
Email work ────expired───┼──> dlx.events (topic/direct)
Import work ───maxlen────┘         │
                                  ├──> dlq.billing
                                  ├──> dlq.inventory
                                  └──> dlq.operations
```

Each source queue can specify a different routing key to classify destinations. A shared DLX standardizes topology, yet increases requirements for **access control, capacity limits, and preventing one failure from clogging all DLQs**.

## 2. Four Dead-Letter Causes to Remember

RabbitMQ dead-letters a message when a **source queue decides to remove the message from normal processing** under one of its supported conditions.

| Category | Trigger Event | Common `x-death` `reason` Value | Notes |
|---|---|---|---|
| **Consumer rejects without requeue** | `basic.reject(requeue=false)` or `basic.nack(requeue=false)` | `rejected` | Permanent payload error, exceeded app retry policy |
| **Message TTL expires** | Message hits TTL inside the queue | `expired` | TTL may come from policy/`x-message-ttl` or per-message `expiration` |
| **Queue length limit** | Message evicted because queue exceeded `max-length` or `max-length-bytes` with suitable eviction policy | `maxlen` | E.g. `drop-head` overflow; not every overflow mode triggers DLX |
| **Quorum queue delivery limit** | Message redelivered / exceeded threshold per quorum queue `delivery-limit` | `delivery_limit` | Quorum queue feature; prevents infinite retries |

**Distinguish the condition from the outcome:** having a dead-letter cause **does not guarantee the DLQ receives the message**. Success also requires the DLX to exist, valid routing, an accepting target queue, and a safe transfer strategy.

### 2.1. Same Message, Different Paths

```mermaid
flowchart TD
    Q[("Source queue")]
    Q -->|"Deliver"| C{"Consumer processes"}
    C -->|"Success"| A["ACK → complete"]
    C -->|"Permanent error"| R["Reject / NACK requeue=false"]
    C -->|"Transient error"| T["Retry with backoff / requeue per policy"]
    Q -->|"TTL expired"| E["expired"]
    Q -->|"Length limit, drop-head"| M["maxlen"]
    Q -->|"Quorum delivery-limit"| L["delivery_limit"]
    R --> X{"DLX"}
    E --> X
    M --> X
    L --> X
    X --> D[("DLQ/parking")]
    D --> O["Investigate / fix / replay"]
    T --> Q
```

**Do not overlook:** a message sitting in a consumer's buffer and not yet ACKed **is not automatically reclaimed just because its TTL expired**. TTL is managed by the broker for messages residing in the queue; in-flight delivery state, ACK/requeue, and consumer timeouts are separate mechanisms.

## 3. Cause 1 — `basic.reject` or `basic.nack` with `requeue=false`

An AMQP 0-9-1 consumer receives a delivery with a channel-scoped tag:

```java
long tag = delivery.getEnvelope().getDeliveryTag();
```

If the message contract is permanently invalid or the application decides **not to continue processing it on the current queue**:

```java
channel.basicReject(tag, false);
// or:
channel.basicNack(tag, false, false);
```

Here:

- `basicReject(tag, false)` rejects **one** delivery without requeueing.
- `basicNack(tag, false, false)` rejects one delivery without requeueing.
- Setting `multiple=false` on `basicNack` affects only that delivery; `multiple=true` can NACK a batch of outstanding deliveries on the **same channel**.
- If the source queue has a valid DLX/binding, the broker attempts to route the message through the DLX.
- If **there is no DLX**, a message rejected without requeue is typically **discarded**, without creating a DLQ automatically.

### 3.1. Example Decisions by Error Type

| Error While Consuming | What Should You Do? | Reason |
|---|---|---|
| Malformed JSON / missing required field | Reject without requeue → parking/DLQ | Immediate retry will not fix bad data |
| Unsupported schema version | Parking + alert to upgrade consumer/contract | May need code fix and replay |
| Transient DB timeout | Retry **with delay, cap, and idempotency** | Avoid hot requeueing |
| API returns rate limit error | Backoff per API policy | Avoid retry storms |
| Business data already processed earlier | ACK (verified duplicate) | Not a failed processing attempt |
| Permanent error after max retries | Parking/DLQ + alert | Avoid keeping a poison message forever |

### 3.2. `requeue=true` Is Not Dead-Lettering

```java
channel.basicNack(tag, false, true);
```

This command requests **requeueing**. The message may be redelivered almost immediately, potentially to the very same consumer; it **does not** generate a dead-letter event simply by being a NACK. On permanent errors, hot requeueing burns CPU and slows all other messages.

### 3.3. Disconnecting Before ACK Is Not the Same as Reject

If a consumer dies before ACKing, RabbitMQ can requeue unacked deliveries and redeliver them when an eligible consumer is available. **That is not an application-sent `basic.reject(...,false)`**. On quorum queues, repeated failures/redeliveries can also affect delivery counts/limits; once the limit is reached, the message may then be dead-lettered under the **delivery limit cause**, not `rejected`.

### 3.4. ACK Does Not Trigger DLX

```java
channel.basicAck(tag, false);
```

ACK confirms delivery completion. If code ACKs a message despite a processing failure, RabbitMQ has no idea it needed dead-lettering. **Do not "ACK everything and hope the DLQ kept a copy"**: for recoverable messages, classify and handle errors before ACKing.

## 4. Cause 2 — Message TTL Expiration

**Time To Live (TTL)** limits how long a message can sit in a queue before becoming ineligible for normal delivery. RabbitMQ supports distinct TTL mechanisms:

1. **Per-queue message TTL** via policy or the `x-message-ttl` argument.
2. **Per-message TTL** via the AMQP `expiration` property set by the publisher (a millisecond numeric string).

TTL can affect multiple queues routed from the same publish **differently**, since each queue has its own policy.

### 4.1. Queue Message TTL

Test queue example:

```java
Map<String, Object> args = new HashMap<>();
args.put("x-message-ttl", 5_000);
args.put("x-dead-letter-exchange", "lab.dlx.exchange");
args.put("x-dead-letter-routing-key", "dead.expired");

channel.queueDeclare(
        "lab.dlx.expiring",
        true, false, false,
        args);
```

A message not delivered within the TTL can be marked **expired** by the queue and dead-lettered via the DLX. **TTL=5000 ms is not a promise that at millisecond 5,000 sharp the message has already arrived in the DLQ**.

### 4.2. Publisher Per-Message TTL

```java
AMQP.BasicProperties properties =
        new AMQP.BasicProperties.Builder()
                .messageId("evt-expiring-01")
                .deliveryMode(2)
                .expiration("5000") // millisecond string, not an int
                .build();
```

If the queue also has a TTL, the message is bound by the **earlier limit** under applicable rules. Do not confuse `expiration` with a Unix timestamp, UTC deadline, or DLQ retention length.

### 4.3. TTL Does Not Equal a Precision Timer

For classic queues, expired messages **can remain in the queue for some time before actually being removed/dead-lettered**, especially when sitting behind unexpired messages. The broker can process them when they reach the head of the queue or at other appropriate moments.

Therefore:

- Do not treat a TTL queue as a **millisecond-precision timer**.
- When building retries with TTL, accept **delays caused by head-of-line and scheduling**.
- If you need accurate timers or many independent deadlines, consider a dedicated scheduler or delayed-message mechanism and measure in a real environment.
- When monitoring, "already expired" messages can still affect queue counts temporarily.

### 4.4. In-Flight Messages and TTL

Once a message has been **delivered to a consumer** by the broker, it is unacked, awaiting ACK/NACK. A queue's message TTL is not the consumer's business processing timeout; RabbitMQ has a separate **consumer acknowledgement timeout** depending on version and queue type.

**Never design on the assumption:** "if the callback runs past 5 seconds, TTL will snatch the message away from the consumer and move it to the DLQ immediately." If callbacks can run too long, you need worker/transaction timeouts, ACK/NACK/recovery handling, and idempotency.

### 4.5. TTL on the DLQ Needs Separate Consideration

Setting a short TTL on a **DLQ/parking queue** can expire error evidence before operations investigates. Conversely, having no retention or size cap can let the DLQ fill the disk.

You should define:

- Minimum duration failed messages must be retained.
- Spike error load and DLQ size limits.
- Backup/export/redaction policies before retention expires.
- Who is authorized to replay and stop conditions for retries.

**Do not treat an unmonitored DLQ as permanent storage.**

## 5. Cause 3 — Queue Exceeding `max-length` / `max-length-bytes`

A source queue can cap the count of queued messages or their total body bytes:

```java
Map<String, Object> args = new HashMap<>();
args.put("x-max-length", 2);
args.put("x-overflow", "drop-head");
args.put("x-dead-letter-exchange", "lab.dlx.exchange");
args.put("x-dead-letter-routing-key", "dead.maxlen");

channel.queueDeclare(
        "lab.dlx.limited",
        true, false, false,
        args);
```

Suppose there is **no consumer**, queue `lab.dlx.limited` has `x-max-length=2`, and the publisher sends A, B, and C sequentially. With the `drop-head` policy:

```text
After A: Queue ready = [A]
After B: Queue ready = [A, B]
After C: Queue ready = [B, C]
         A is evicted because length was exceeded.
         If DLX/binding are valid, A is dead-lettered: reason=maxlen.
```

**Distinguish "the queue evicts a stored message" from "the broker rejects a new publish."** Overflow modes have different semantics.

### 5.1. Overflow Modes Are Not Uniform

| Overflow Mode | General Behavior | What Must Not Be Inferred |
|---|---|---|
| `drop-head` | Evicts the oldest message at the head to make room for the new one; evicted messages can dead-letter if DLX is configured | Does not mean the source queue still holds A |
| `reject-publish` | Rejects new publishes once the limit condition is reached | Does **not** by default dead-letter the new message from the queue |
| `reject-publish-dlx` | Some versions/queue types have extended semantics for rejecting publishes and forwarding to DLX | Must verify version and policy; do not assume universally |

With **publisher confirms**, publishes rejected due to overflow can produce NACKs or other outcomes depending on queue/target capabilities; the publisher must handle confirms/returns rather than trusting `basicPublish` returning without exception.

> If the business requirement is **never drop messages**, you cannot set `x-max-length=2` + `drop-head` and hope the DLQ handles everything. When there is a risk of loss along the dead-letter path or DLQ exhaustion, design backpressure, rejection handling, outbox persistence, and failure-path testing.

### 5.2. Queue Limits Are Resource Policies, Not Retry Counters

`x-max-length` caps queue length, whereas a quorum queue's `delivery-limit` tracks how many times a message was redelivered / failed acknowledgement. The two mechanisms do not replace each other.

A message never delivered to any consumer can still dead-letter with **`maxlen`**. Conversely, a poison message can be redelivered repeatedly on an almost-empty queue.

### 5.3. Limits in Examples Are Intentionally Low

The lab uses `2` to make behavior easy to observe. In production, queue sizes and retention must be sized based on:

- Actual publish rate and processing throughput.
- Message size, overhead, and disk/memory headroom.
- Consumer availability and recovery times.
- Zero-loss business requirements and upstream backpressure.
- DLQ handling and replay capability.

Limit values should only be tuned after measuring and evaluating the impact of the overflow mode.

## 6. Cause 4 — Quorum Queue Exceeding `delivery-limit`

Quorum queues are built on replication and provide a **delivery limit** policy to keep failing messages from being redelivered endlessly.

A failure sequence might look like:

```text
Quorum queue holds poison message P
  → Delivered to consumer A
  → A loses connection before ACK
  → Requeue / redeliver P
  → Delivered to consumer B
  → B NACKs P with requeue=true
  → ... continues
  → Exceeds configured delivery-limit threshold
  → P is dead-lettered with reason=delivery_limit
    (if source queue has a DLX) or discarded per policy
```

### 6.1. Difference from Consumer Reject

| Cause | Who / Which Rule Decides? | `x-death.reason` |
|---|---|---|
| `basicReject(tag,false)` | Application explicitly rejects without requeue | `rejected` |
| `basicNack(tag,false,true)` repeatedly until threshold | Quorum queue enforces delivery limit | `delivery_limit` |
| Consumer crashes before ACK repeatedly | Broker requeues; quorum queue tracks unsuccessful deliveries | Can eventually hit `delivery_limit` |

**Do not say "every `basicNack(...,true)` goes through the DLX."** Initially the message stays in the source queue; only when an actual dead-letter condition triggers does the DLX path run.

### 6.2. Configuring via Policy When Needed

**Illustrative** policy example for a separate quorum queue (do not apply to another lab queue using classic):

```bash
rabbitmqctl set_policy -p rabbitmq_lab qq-poison '^lab[.]quorum[.]jobs$' \
  '{"delivery-limit":5,"dead-letter-exchange":"lab.dlx.exchange","dead-letter-routing-key":"dead.quorum"}' \
  --apply-to queues
```

**Conditions for the policy to take effect:**

1. Queue `lab.quorum.jobs` is genuinely a **quorum queue**, created with `x-queue-type=quorum` or matching default queue type.
2. Exchange `lab.dlx.exchange` exists and has a binding for `dead.quorum` to a parking queue.
3. Permissions and configuration on the source queue are valid.
4. The broker supports the policy/delivery-limit semantics in the running version.

Do not assume `delivery-limit=5` means **exactly five callback invocations** under every requeue/crash pattern: how unsuccessful deliveries are counted, metadata, and policy precedence depend on version and queue semantics. To distinguish attempted deliveries accurately, consumers should track application event ID state alongside broker metrics.

### 6.3. Do Not Self-Heal With an Infinite Delivery Limit

Setting `delivery-limit` very high simply turns the problem into a prolonged retry storm. For permanent data errors, park the message and fix the schema; for transient errors, apply bounded retries with backoff and observability.

**Quorum queues do not create exactly-once consumer processing.** If a consumer commits to the DB and the ACK is lost, the message can still redeliver; applications still need idempotency by event ID and transactions.

## 7. Scenarios That Do **Not** Trigger Dead Lettering

To avoid debugging in the wrong direction, consult this comparison table:

| Scenario | Automatically Dead-Letters? | Why? |
|---|:---:|---|
| `basicAck(tag,false)` | **No** | Consumer confirmed completion |
| `basicReject(tag,true)` | **Not immediately** | Requests requeue rather than removal from source queue |
| `basicNack(tag,false,true)` | **Not immediately** | Requeues; quorum may later hit delivery-limit |
| Consumer/channel disconnects while unacked | **Not by default** | Normal redelivery; quorum delivery-limit may apply later |
| Broker publisher confirm `basic.nack` | **Not a DLX event** | Negative confirmation on publisher→broker side, unlike consumer reject |
| Publish to existing exchange with no matching binding | **No** | Message never entered a source queue; `mandatory/basic.return` detects unroutable publishes |
| Publish to nonexistent exchange | **No** | Can trigger a `404 NOT_FOUND` channel error |
| Queue manually deleted or purged | **Not by default** | Not a dead-letter/recovery mechanism for deleted data |
| Queue hits `x-expires` (queue TTL) | **Not like message TTL** | Whole queue expires/deletes; messages inside are not dead-lettered by default |
| Message processing runs very slowly | **Not solely due to callback wall-clock time** | Consumer timeout/ACK/recovery differ from message TTL |
| Source queue hits `maxlen` `drop-head` | **Possibly** | Message evicted due to limit, `reason=maxlen` |
| Quorum queue exceeds `delivery-limit` | **Possibly** | Message dead-lettered if DLX applies |

**Quick sanity check:** "Did the message **ever enter a source queue** and get removed by a dead-letter condition?" If it **never entered a queue**, investigate exchange, bindings, returns, and publisher confirms before checking the DLX.

## 8. Path From Source Queue to DLX and DLQ

For a message to dead-letter to the right place, every step must hold:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant E as Main Exchange
    participant Q as Source Queue
    participant C as Consumer
    participant X as Dead Letter Exchange
    participant D as DLQ / Parking
    P->>E: basic.publish
    E->>Q: Route per binding
    Q-->>C: basic.deliver
    C->>Q: basic.reject(requeue=false)
    Note over Q: Check DLX config and reason
    Q->>X: Broker internal republish
    X->>D: Route by dead-letter routing key
    Note over D: Message present only if target actually accepts
```

### 8.1. Mandatory Verification Points

1. **DLX already exists** when dead-lettering occurs: referencing a DLX name on a source queue does not create the exchange.
2. **DLX is in the same vhost:** an identical name in another vhost has no effect.
3. **Target binding matches the routing key:** for direct exchanges, binding key must equal routing key; for topic exchanges, it must match the pattern.
4. **Target queue exists:** an exchange and binding do not guarantee the target queue is available if it was deleted or lost quorum.
5. **Permissions:** the user has permissions to declare the source and route dead letters per broker rules.
6. **Retention and storage:** DLQ durability, persistent messages, queue type, replicas, and disk fit business needs.
7. **Monitoring:** dead-letter source and DLQ need dedicated metrics and alerts.

### 8.2. Dead-Letter Routing Key

A source queue can be configured with:

```text
dead-letter-exchange    = lab.dlx.exchange
dead-letter-routing-key = dead.rejected
```

The broker then uses the configured override routing key when sending the message via the DLX. Without an override, RabbitMQ typically uses the message's original routing keys per protocol/queue semantics; **do not rely on an undocumented routing key**, especially when the main exchange is topic/fanout and the DLX is direct.

Example:

```text
Source queue: lab.dlx.work
Main publish key: work
DLX: lab.dlx.exchange (direct)
Configured dead-letter key: dead.rejected

Binding dead.rejected → lab.dlx.rejected
```

### 8.3. Headers and Body Can Be Carried Along

Dead-lettering does not mean RabbitMQ automatically decrypts the message body, fixes schemas, or strips sensitive data. The message retains its body, properties, and headers (with updates such as `x-death`, routing metadata, and expiration). Therefore:

- Do not republish bad payloads straight back into business queues before fixing or approving replay.
- Do not treat a DLQ as public; restrict read/configure access.
- Carry an event ID / trace ID to correlate with the outbox and consumer.
- Do not trust client-supplied headers as absolute security proof.

### 8.4. Distinguishing Internal DLX From Application Publishing Directly to DLQ

An application can manually publish a message to a retry/parking exchange, but that is **a new application publish**, requiring publisher confirms/returns and careful ACK timing on the original message. Do not call every app-level republish to an error queue **broker dead-lettering**.

If a consumer publishes a retry message and ACKs the original before confirm, work can be lost; if the retry publish is confirmed but the original ACK is lost, duplicates can occur. **Idempotency and safe publishing remain necessary.**

## 9. Configuring DLX: Policy vs. Queue Arguments

RabbitMQ lets you configure the dead-letter exchange and dead-letter routing key via **policies** or optional arguments at queue declaration time.

### 9.1. Queue Arguments: Explicit and Easy for Labs, Hard to Change Later

```java
Map<String, Object> arguments = new HashMap<>();
arguments.put("x-dead-letter-exchange", "lab.dlx.exchange");
arguments.put("x-dead-letter-routing-key", "dead.rejected");

channel.queueDeclare(
        "lab.dlx.work",
        true, false, false,
        arguments);
```

Advantage: the Java example builds its own topology without depending on pre-installed operator policies. Disadvantage:

- Optional arguments are part of the **queue declaration**; redeclaring the same name with inequivalent arguments can fail with `PRECONDITION_FAILED`.
- Changing the DLX name/route typically requires migration or queue lifecycle management; never casually delete a queue holding data.
- Client-declared x-arguments usually have **higher precedence than user policies**; setting a policy will not necessarily override hardcoded queue values.

Thus **labs use arguments to be self-contained**, while production often prefers **infrastructure-managed policies** to adjust error routing without modifying code across all services.

### 9.2. Sample Policy

Example run from a shell with `rabbitmqctl` and admin permissions on the right vhost:

```bash
rabbitmqctl set_policy -p rabbitmq_lab dlx-billing \
  '^billing[.]jobs$' \
  '{"dead-letter-exchange":"lab.dlx.exchange","dead-letter-routing-key":"dead.rejected"}' \
  --apply-to queues
```

This policy applies to the queue named `billing.jobs` matching the regex in vhost `rabbitmq_lab`, **unless superseded by higher-precedence arguments or policies**.

**Notes:**

1. Do not apply this policy to the source queue of the Java lab later, as that lab hardcodes `x-dead-letter-exchange`/`x-dead-letter-routing-key`.
2. Create the target exchange and binding/queue before relying on the policy.
3. Inspect the actual effective policy and x-arguments in Management UI/CLI.
4. Avoid overly broad regexes that accidentally send every queue to an unintended DLQ.
5. Manage policies through controlled configuration management with audit and rollback.

### 9.3. Configuring DLX Does Not Create Target Topology

This code:

```java
args.put("x-dead-letter-exchange", "lab.dlx.exchange");
```

**does not declare** exchange `lab.dlx.exchange`. If the exchange does not exist **at dead-letter time**, the broker cannot route as intended; messages can be dropped/lost per queue semantics and transfer strategy.

Do not check only at source-queue startup — **continuously monitor DLX/DLQ**, because an operator might alter or delete bindings or target queues while the system is running.

### 9.4. User Permissions for DLX

RabbitMQ checks permissions related to dead-letter configuration when declaring a queue: the user needs permissions covering the source queue and DLX, including **read permission on the source queue** and **write permission on the dead-letter exchange**, alongside configure permission for the declaration. Check broker config for exact permission regexes and operations.

A correctly named topology will still fail at declaration or runtime if the service lacks permissions. Never grant `.*` across the entire vhost just for quick testing. Pre-provision DLXs/queues with an infrastructure account and grant **least privilege** to producers/consumers.

## 10. `x-death` Metadata: Origin and Reason for Removal

RabbitMQ records dead-lettering history in message headers to aid diagnostics. When a message is dead-lettered by a source queue, metadata can contain:

- `x-death`: list of dead-letter hops/events, **grouped by queue and reason**.
- `x-first-death-queue`, `x-first-death-exchange`, `x-first-death-reason`: trace of the first death.
- `x-last-death-queue`, `x-last-death-exchange`, `x-last-death-reason`: trace of the most recent death when supported by the broker.

### 10.1. Illustrative Example

```json
{
  "headers": {
    "x-first-death-queue": "lab.dlx.work",
    "x-first-death-exchange": "lab.dlx.main",
    "x-first-death-reason": "rejected",
    "x-last-death-queue": "lab.dlx.work",
    "x-last-death-exchange": "lab.dlx.main",
    "x-last-death-reason": "rejected",
    "x-death": [
      {
        "queue": "lab.dlx.work",
        "reason": "rejected",
        "count": 1,
        "exchange": "lab.dlx.main",
        "routing-keys": ["work"]
      }
    ]
  }
}
```

This is a **simplified JSON representation** for explanation; RabbitMQ Java Client returns headers as AMQP types (`List`, `Map`, `LongString`, timestamps), not necessarily JSON, and fields can vary by version and reason.

### 10.2. `x-death` Is Not an Unbounded Array

RabbitMQ can **compact/merge** repeated dead-letter events sharing the same `queue + reason` pair, incrementing `count` instead of appending a new entry each time. Entries are typically ordered with the most recent death first.

Therefore:

- `x-death.length` does **not** equal the total retry count.
- An entry's `count` relates only to **that queue/reason pair**, not all business attempts.
- If a message passes across multiple queues or dies for multiple reasons, multiple entries may exist.
- Never use `x-death` as the **sole** source of truth for application retry counts when consumers may **republish new messages** or headers are not preserved.
- Do not treat externally supplied headers as trustworthy guarantees; manage retry state and event IDs independently when needed.

### 10.3. Why Does `reason` Matter?

For example, `count=3` with `reason=expired` means something very different from `count=3` with `reason=rejected`:

| Reason | Hypothesis | Investigation Focus |
|---|---|---|
| `rejected` | Consumer decided to reject from queue | Parsing/schema, business validation, exception handlers |
| `expired` | Unsuitable TTL or consumer backlog | TTL, wait duration, retry delay structure |
| `maxlen` | Queue evicted messages due to capacity | Throughput, max-length policy, source backpressure |
| `delivery_limit` | Quorum queue stopped prolonged retries | Consumer crash loop, nack/requeue, recovery, delivery-limit |

**Do not conclude "expired = consumer timed out while running"**; the message may never have been delivered at all.

### 10.4. Reading Headers Safely in Java Client

```java
Map<String, Object> headers = response.getProps().getHeaders();
if (headers != null) {
    Object deaths = headers.get("x-death");
    System.out.println("x-death=" + deaths);
    System.out.println(
            "first reason=" + headers.get("x-first-death-reason"));
    System.out.println(
            "last reason=" + headers.get("x-last-death-reason"));
}
```

Here `response` is a `GetResponse` from `basicGet` in the inspector lab later. The code **does not blindly cast** `x-death` to a concrete Java class; in production apps, validate types/nulls, header size limits, and broker version differences.

### 10.5. Original TTL and Metadata Upon Dead-Lettering

RabbitMQ can **strip the original per-message expiration** on dead-lettering so the message does not immediately expire again in the target queue; historical information can be preserved in metadata such as `original-expiration` or related version-dependent attributes.

Thus, never infer from `BasicProperties.getExpiration()==null` in the DLQ that the message originally **had no TTL**. Inspect `reason`/headers, source queue configuration, and producer logs.

### 10.6. Do Not Arbitrarily Forge `x-death` to Control Retries

In newer RabbitMQ releases, the broker normalizes and manages dead-letter metadata; client-submitted `x-death` headers are not a reliable way to "simulate N prior retries."

To count retries for a **business event** across application republishes, use:

- An immutable `eventId`.
- An explicit `attempt` field in application-managed outbox/retry state.
- Next retry timestamp and failure cause.
- Consumer idempotency key / unique constraint.

**Never make routing metadata the sole contract governing money, invoicing, or shipping.**

## 11. Delivery Guarantees on DLX → DLQ Transfer

Dead lettering has a critical reliability boundary: a message leaves the source queue, yet **the DLX or target queue may fail to accept it**.

### 11.1. Default At-Most-Once Dead Lettering

In the common default dead-letter strategy, the broker forwards the message to the DLX **without keeping the source message until receiving publisher confirms from all target queues**. The result can be **message loss** if:

- The DLX does not exist.
- The DLX routes to no queues.
- The target queue was deleted or is unavailable.
- A quorum DLQ lost quorum and cannot accept publishes.
- The forwarding mechanism suffers errors or interruptions.

```mermaid
flowchart LR
    S[("Source queue")] -->|"dead-letter removes from source"| X{"DLX"}
    X -->|"No route/target unavailable"| L["Message may be lost"]
    X -->|"Valid route"| D[("DLQ")]
```

**Do not infer from a `basicReject(tag,false)` log that the message is definitely inside the DLQ.** The consumer only knows it sent a reject; DLQ state depends on the broker's dead-letter step.

### 11.2. At-Least-Once Dead Lettering with Quorum Source Queues

RabbitMQ supports **at-least-once dead-lettering** under defined conditions for **quorum queues**: the source queue retains responsibility for dead-lettered messages until targets confirm the publish via supported internal mechanics.

In principle:

- **The source queue must be a quorum queue** configured with the matching strategy.
- Policy/config requires `dead-letter-strategy=at-least-once` and a compatible overflow mode such as `reject-publish` per RabbitMQ documentation.
- The DLX must exist and route to target queue(s).
- Target queues must be available to accept messages; otherwise dead-lettered messages stay retained on the source queue and retry internally.
- **Duplicates can occur in the DLQ** if confirmation/forwarding signals are interrupted, so DLQ consumers must be idempotent.
- Certain versions have specific prerequisites/feature flags; verify documentation and your live broker.

**Illustrative policy config** example — do not run on classic queues:

```bash
rabbitmqctl set_policy -p rabbitmq_lab qq-safe-dlx \
  '^lab[.]quorum[.]jobs$' \
  '{"dead-letter-exchange":"lab.dlx.exchange","dead-letter-routing-key":"dead.quorum","dead-letter-strategy":"at-least-once","overflow":"reject-publish"}' \
  --apply-to queues
```

**Never skip checking:** the source is a quorum queue; the DLX and target exist; the policy is actually effective; config/resource alarms do not trap dead-letter backlogs on the source indefinitely. Whenever prerequisites fail or the policy reverts to at-most-once, actual guarantees change accordingly.

### 11.3. At-Least-Once Does Not Mean Exactly-Once at the DLQ

If the source broker published a message to the target but the confirmation was lost in transit, at-least-once can retry. The target queue can see duplicate copies of the same event. To prevent double side effects:

- Store `eventId` or a business event identifier.
- Persist processing state in a DB with a unique key.
- ACK after processing/replay state commits.
- When replaying back to the main exchange, enforce publisher confirms and idempotency as usual.

### 11.4. Quorum Source Can Retain Extra Resources

When the DLQ is unavailable and at-least-once dead lettering is active, the source quorum queue must hold messages awaiting transfer. If the DLQ stays down for long:

- Disk/replication and backlog can grow.
- Queue limits and overflow strategy affect the ability to accept new publishes.
- Configure **alerts for dead-letter lag and source storage pressure**, rather than watching DLQ depth alone.

**Conclusion:** a safer strategy requires **target design, monitoring, capacity, and duplicate tolerance** — not just toggling a flag.

## 12. Dead-Letter Cycles and Retry Loops

An error-prone topology:

```text
Work queue --DLX--> Retry queue
Retry queue --TTL/DLX--> Work queue
```

This can be useful for delayed retries, yet can also create an **infinite loop** if a message always fails:

```mermaid
flowchart LR
    W[("Work queue")] -->|"Consumer reject"| X{"Retry DLX"}
    X --> R[("Retry queue TTL")]
    R -->|"TTL expired → DLX main"| M{"Main exchange"}
    M --> W
```

### 12.1. RabbitMQ Detects Certain Dead-Letter Cycles

RabbitMQ has **dead-letter cycle detection** and can drop a message if it loops back to the same queue **without a proper rejection in the cycle**. Therefore, you cannot rely on a self-looping DLX topology to keep messages retrying forever.

### 12.2. Retries Need State, Deadlines, and a Stopping Point

A safe design typically includes:

1. **Separating transient errors from permanent errors**.
2. Retrying with backoff/jitter and an attempt limit.
3. Preserving `eventId` across all attempts.
4. Once retries are exhausted → **terminal parking/DLQ** (never looping back to source).
5. Alerts, ownership, and an SLA for handling parking.
6. Controlled replay after fixing the root cause, rather than endlessly pushing an entire DLQ back.

### 12.3. Limitations of Delayed Retry via TTL

When using a TTL retry queue, account for:

- TTL is not an exact timer.
- Head-of-line expiration can skew intended delays.
- When moving messages to a retry queue via **consumer republishing**, manage confirms/returns and safe source ACKs.
- When using **broker dead lettering**, verify transfer safety per queue type and strategy.
- DLQ/parking TTL must not accidentally delete messages before operators inspect them.

Never overload a single queue as a **reliable work queue**, a **retry scheduler**, and a **parking audit log** without clearly defining retention and safety contracts.

## 13. Java Client Lab — Three Causes Across Three Source Queues

We will create a **self-contained** topology in the `rabbitmq_lab` vhost:

```mermaid
flowchart LR
    P["Java publisher"] --> M{"lab.dlx.main<br/>direct"}
    M -->|"work"| W[("lab.dlx.work")]
    M -->|"expiring"| E[("lab.dlx.expiring<br/>TTL=3000ms")]
    M -->|"limited"| L[("lab.dlx.limited<br/>max-length=2")]
    W -->|"reject, requeue=false"| X{"lab.dlx.exchange<br/>direct"}
    E -->|"expired"| X
    L -->|"maxlen / drop-head"| X
    X -->|"dead.rejected"| D1[("lab.dlx.rejected")]
    X -->|"dead.expired"| D2[("lab.dlx.expired")]
    X -->|"dead.maxlen"| D3[("lab.dlx.overflow")]
```

**Design point:** the same DLX receives from three queues, yet each source queue **overrides a different dead-letter routing key**, separating messages by lab category. A real-world DLQ can receive multiple different `reason` values; routing keys are not synonymous with the broker-recorded `reason` in `x-death`.

### 13.1. Environment Prerequisites

- Java 17+ and a broker-compatible `com.rabbitmq:amqp-client` dependency.
- RabbitMQ AMQP 0-9-1 on `localhost:5672`, vhost `rabbitmq_lab`.
- User `lab_student` with matching permissions on the `lab.dlx.` prefix.
- Password passed via `RABBITMQ_PASSWORD`; never hardcode it.
- If RabbitMQ runs in container `rabbitmq-lab`, use `docker exec` for CLI inspection.

**Practice only on a dedicated lab vhost.** Source queues declared with fixed arguments can conflict if the same names already exist from a prior lab with different policies/x-arguments.

### 13.2. Full Publisher and Topology

The class below creates the exchanges, source queues, and DLQs, binds every route, and publishes **two work events**, **one TTL event**, and **three limited events**:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

public class DlxLabPublisher {
    private static final String MAIN = "lab.dlx.main";
    private static final String DLX = "lab.dlx.exchange";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(MAIN, BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(DLX, BuiltinExchangeType.DIRECT, true);

            // 1. Consumer rejection route.
            channel.queueDeclare(
                    "lab.dlx.work", true, false, false,
                    sourceArgs("dead.rejected", null, null));

            // 2. Message TTL 3000 ms; run no consumer on this queue.
            channel.queueDeclare(
                    "lab.dlx.expiring", true, false, false,
                    sourceArgs("dead.expired", 3_000, null));

            // 3. Max-length 2, drop-head; the 3rd incoming message evicts
            // the oldest message from the source queue.
            channel.queueDeclare(
                    "lab.dlx.limited", true, false, false,
                    sourceArgs("dead.maxlen", null, 2));

            channel.queueDeclare(
                    "lab.dlx.rejected", true, false, false, null);
            channel.queueDeclare(
                    "lab.dlx.expired", true, false, false, null);
            channel.queueDeclare(
                    "lab.dlx.overflow", true, false, false, null);

            channel.queueBind("lab.dlx.work", MAIN, "work");
            channel.queueBind("lab.dlx.expiring", MAIN, "expiring");
            channel.queueBind("lab.dlx.limited", MAIN, "limited");

            channel.queueBind(
                    "lab.dlx.rejected", DLX, "dead.rejected");
            channel.queueBind(
                    "lab.dlx.expired", DLX, "dead.expired");
            channel.queueBind(
                    "lab.dlx.overflow", DLX, "dead.maxlen");

            AtomicInteger returned = new AtomicInteger(0);
            channel.addReturnListener(
                    (code, reason, exchange, key, properties, body) -> {
                        returned.incrementAndGet();
                        System.err.printf(
                                "RETURN code=%d exchange=%s key=%s %s%n",
                                code, exchange, key, reason);
                    });
            channel.confirmSelect();

            send(channel, "work", "work-ok-01", false);
            send(channel, "work", "work-bad-01", true);

            send(channel, "expiring", "ttl-01", false);

            send(channel, "limited", "limited-01", false);
            send(channel, "limited", "limited-02", false);
            send(channel, "limited", "limited-03", false);

            channel.waitForConfirmsOrDie(10_000);
            if (returned.get() != 0) {
                throw new IllegalStateException(
                        "Unexpected unroutable message count="
                                + returned.get());
            }
            System.out.println(
                    "Six test publishes acknowledged by the broker");
        }
    }

    private static Map<String, Object> sourceArgs(
            String deadKey, Integer messageTtl,
            Integer maxLength) {
        Map<String, Object> result = new HashMap<>();
        result.put("x-dead-letter-exchange", DLX);
        result.put("x-dead-letter-routing-key", deadKey);

        if (messageTtl != null) {
            result.put("x-message-ttl", messageTtl);
        }
        if (maxLength != null) {
            result.put("x-max-length", maxLength);
            result.put("x-overflow", "drop-head");
            result.put("x-queue-type", "classic");
        }
        return result;
    }

    private static void send(
            Channel channel, String routingKey,
            String eventId, boolean shouldReject)
            throws java.io.IOException {

        String body = """
                {"eventId":"%s","schemaVersion":1,
                 "shouldReject":%s}
                """.formatted(eventId, shouldReject);

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("utf-8")
                        .messageId(eventId)
                        .deliveryMode(2) // Persistent
                        .build();

        channel.basicPublish(
                MAIN, routingKey, true, properties,
                body.getBytes(StandardCharsets.UTF_8));
    }
}
```

**Why is `x-queue-type=classic` set on the limited queue?** This lesson tests classic queue max-length/drop-head semantics. The queue type of the other source queues may be decided by the vhost's default queue type; in production, explicitly choose the appropriate queue type and test beforehand. Never change `x-queue-type` on an existing queue by redeclaring it.

### 13.3. Predictions Before Running the Consumer

With empty queues and no other consumers:

| Queue | State After Publish | Prediction |
|---|---|---|
| `lab.dlx.work` | Holds two messages | `work-ok-01`, `work-bad-01` ready |
| `lab.dlx.expiring` | Holds newly published `ttl-01` | After ~3s TTL can dead-letter |
| `lab.dlx.limited` | Three messages published, max-length=2 | Typically keeps `limited-02`, `limited-03` |
| `lab.dlx.overflow` | Receives dead letter from limited source | Likely holds `limited-01` with `reason=maxlen` |
| `lab.dlx.expired` | Initially empty; receives after TTL expires | Likely holds `ttl-01` with `reason=expired` |
| `lab.dlx.rejected` | No consumer rejection yet | Initially empty |

**TTL timing is not absolute.** Also, if you run the publisher multiple times without resetting/draining the lab queues, stats accumulate and `limited` will evict older messages. Do not use leftover data from previous runs to misdiagnose topology issues.

### 13.4. Consumer: Manual ACK on Valid, Reject to Dead-Letter

The class below reads only from `lab.dlx.work`, demonstrating **consumer rejection**. It intentionally leaves `lab.dlx.expiring` and `lab.dlx.limited` unconsumed so those two queues trigger TTL and `maxlen` respectively:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class DlxLabRejectConsumer {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        CountDownLatch observed = new CountDownLatch(2);

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {
            channel.basicQos(2);
            String consumerTag = channel.basicConsume(
                    "lab.dlx.work", false,
                    (tag, delivery) -> {
                        long deliveryTag =
                                delivery.getEnvelope().getDeliveryTag();

                        boolean reject;
                        try {
                            JsonNode root =
                                    MAPPER.readTree(delivery.getBody());
                            if (root == null || !root.isObject()
                                    || !root.path("eventId").isTextual()
                                    || root.path("eventId").asText().isBlank()
                                    || !root.path("schemaVersion").isInt()
                                    || root.path("schemaVersion").intValue() != 1
                                    || !root.path("shouldReject").isBoolean()) {
                                throw new IllegalArgumentException(
                                        "Invalid event contract");
                            }
                            reject = root.path("shouldReject").booleanValue();
                        } catch (JsonProcessingException
                                 | IllegalArgumentException invalid) {
                            // Permanently malformed payload: reject/parking.
                            channel.basicReject(deliveryTag, false);
                            System.err.println(
                                    "REJECT invalid contract: "
                                            + invalid.getMessage());
                            observed.countDown();
                            return;
                        }

                        if (reject) {
                            channel.basicReject(deliveryTag, false);
                            System.out.println(
                                    "REJECT event="
                                    + delivery.getProperties().getMessageId());
                        } else {
                            // Demo: treat validation/logging as complete.
                            // Production: DB transaction COMMIT before ACK.
                            channel.basicAck(deliveryTag, false);
                            System.out.println(
                                    "ACK event="
                                    + delivery.getProperties().getMessageId());
                        }
                        observed.countDown();
                    },
                    tag -> System.err.println(
                            "Broker cancelled consumer " + tag));

            boolean completed = observed.await(30, TimeUnit.SECONDS);
            System.out.println("Two lab deliveries handled: " + completed);
            if (channel.isOpen()) {
                channel.basicCancel(consumerTag);
            }
        }
    }
}
```

**Expected paths:**

- `work-ok-01` is ACKed; does not go through DLX.
- `work-bad-01` hits `basicReject(tag,false)`; the broker attempts to dead-letter it via routing key `dead.rejected` to `lab.dlx.rejected`.
- When a message violates the schema, the same reject branch applies.

**Do not confuse this example with real financial processing:** it only validates JSON and logs without writing to a DB. In production, ACK must come **after transaction commit**, and duplicates/redeliveries must be handled by `eventId`.

**Do not catch an exception from `basicAck` itself and then send `basicReject` for the same delivery.** The ACK may have already reached the broker or the channel may be closed; rejecting the same tag can cause protocol errors or target the wrong tag.

### 13.5. Observing with RabbitMQ CLI

With the broker in container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
```

Once the sources have dead-lettered successfully, you should see:

```text
Queue                  Expected in a clean lab
lab.dlx.rejected       1 (work-bad-01)
lab.dlx.expired        1 (ttl-01, after TTL)
lab.dlx.overflow       1 (limited-01)
```

These are **expected results**, not live measurements. If queues hold leftover data or the broker has not processed TTL yet, counts may differ.

### 13.6. Inspector Reading `x-death` Across DLQs

The example below reads **at most one message per DLQ**, prints its metadata, and **requeues** it so lab evidence is preserved:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.Map;

public class DlxLabInspector {
    private static final String[] DEAD_QUEUES = {
            "lab.dlx.rejected",
            "lab.dlx.expired",
            "lab.dlx.overflow"
    };

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {
            for (String queue : DEAD_QUEUES) {
                GetResponse response = channel.basicGet(queue, false);
                if (response == null) {
                    System.out.println(queue + " is empty");
                    continue;
                }

                long tag = response.getEnvelope().getDeliveryTag();
                System.out.println("QUEUE=" + queue);
                System.out.println(
                        "MESSAGE_ID=" + response.getProps().getMessageId());
                System.out.println(
                        "BODY=" + new String(
                                response.getBody(), StandardCharsets.UTF_8));

                Map<String, Object> headers =
                        response.getProps().getHeaders();
                if (headers != null) {
                    System.out.println(
                            "x-death=" + headers.get("x-death"));
                    System.out.println(
                            "first-death-reason="
                            + headers.get("x-first-death-reason"));
                    System.out.println(
                            "last-death-reason="
                            + headers.get("x-last-death-reason"));
                }

                // Lab only: requeue to keep the message in the DLQ.
                // May alter ordering and redelivery metadata.
                channel.basicNack(tag, false, true);
            }
        }
    }
}
```

**Never run this inspector in a loop as a production monitoring worker.** Polling with `basicGet` is inefficient for sustained traffic, and repeated `basicNack(...,true)` causes churn and reordering. In production, use Management API/metrics for counts and a **restricted investigation tool**, avoiding printing sensitive payload bodies to logs.

### 13.7. `x-death` Reason Verification Table

| Message ID | Source Queue | Expected Cause | `x-death.reason` |
|---|---|---|---|
| `work-bad-01` | `lab.dlx.work` | Consumer reject without requeue | `rejected` |
| `ttl-01` | `lab.dlx.expiring` | 3-second TTL expired while queued | `expired` |
| `limited-01` | `lab.dlx.limited` | Dropped from head due to `x-max-length=2` | `maxlen` |

If any reason differs from expected, check **queue declarations, policy precedence, competing consumers, TTL timing, max-length, routing, and broker state** before blaming the Java library.

## 14. Spring AMQP — Configuring DLX and Error-Handling Listeners

Spring Boot with `spring-boot-starter-amqp` provides `Declarables`, `QueueBuilder`, `RabbitTemplate`, and `@RabbitListener`. Keep these clearly separated:

- **Broker topology:** source queue with dead-letter exchange/routing key, DLX, and bound parking queue.
- **Listener acknowledgement:** Spring container or application ACKs/NACKs according to mode.
- **Publisher:** verifies publishes reached the broker via confirms/returns, **and does not automatically receive future dead-letter outcomes**.
- **Recovery path:** a consumer reading the parking queue, investigating/replaying in a controlled way; never attach a `@RabbitListener` to a DLQ that blindly retries forever.

### 14.1. Dedicated Topology for the Spring Lab

To avoid conflicting with the Java lab's queue arguments, we use the prefix `lab.spring.dlx.*`:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SpringDlxTopology {

    @Bean
    Declarables dlxDeclarations() {
        DirectExchange main = new DirectExchange(
                "lab.spring.dlx.main", true, false);
        DirectExchange dead = new DirectExchange(
                "lab.spring.dlx.exchange", true, false);

        Queue work = QueueBuilder
                .durable("lab.spring.dlx.work")
                .deadLetterExchange("lab.spring.dlx.exchange")
                .deadLetterRoutingKey("work.rejected")
                .build();

        Queue parking = QueueBuilder
                .durable("lab.spring.dlx.parking")
                .build();

        return new Declarables(
                main, dead, work, parking,
                BindingBuilder.bind(work)
                        .to(main).with("order.created"),
                BindingBuilder.bind(parking)
                        .to(dead).with("work.rejected")
        );
    }
}
```

**Reading the topology:** all `order.created` messages enter `lab.spring.dlx.work`; if the queue dead-letters them, they are sent through `lab.spring.dlx.exchange` with routing key `work.rejected` to `lab.spring.dlx.parking`.

**Note:** the routing key override `work.rejected` is a **source queue configuration**, which does not mean every message in parking has `x-death.reason=rejected`. If TTL or max-length is added to the source later, `reason` can be `expired` or `maxlen` even though it still uses the same dead-letter routing key. **Always inspect `x-death` to distinguish causes.**

### 14.2. Manual ACK Listener Container

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class DlxListenerFactoryConfig {
    @Bean
    SimpleRabbitListenerContainerFactory dlxManualFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        return factory;
    }
}
```

With `MANUAL`, the listener is responsible for ACKing/NACKing/rejecting each processed delivery. `prefetch=5` allows up to ~5 unacked deliveries per consumer under standard RabbitMQ per-consumer QoS, which **does not mean five concurrent DB threads per consumer**.

**Do not confuse:** Spring `AcknowledgeMode.AUTO` normally ACKs upon successful listener return; it **differs from AMQP `autoAck=true` / Spring `NONE`**. Here `MANUAL` is chosen so ACK and reject calls are explicit.

### 14.3. SQL: Recording Markers to Prevent Duplicate Processing

PostgreSQL example:

```sql
CREATE TABLE processed_order_events (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE billing_order_audit (
    order_id VARCHAR(120) PRIMARY KEY,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

On one database with a shared transaction manager:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record OrderCreatedEvent(String eventId, String orderId) {}

@Service
class DlxBillingService {
    private final JdbcTemplate jdbc;

    DlxBillingService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void process(OrderCreatedEvent event) {
        int inserted = jdbc.update(
                """
                INSERT INTO processed_order_events
                    (consumer_group, event_id)
                VALUES ('billing', ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """, event.eventId());

        if (inserted == 0) {
            return; // Event already processed; do not create a second audit row.
        }

        jdbc.update(
                """
                INSERT INTO billing_order_audit (order_id)
                VALUES (?)
                """, event.orderId());
        // DB error → rolls back processed_order_events marker too.
    }
}
```

**Scope limitation:** `billing_order_audit` merely simulates a DB side effect rather than real invoicing or billing. For side effects outside the DB, use an outbox, idempotency keys, and separate reconciliation. The unique constraint on `order_id` catches cases where two different event IDs attempt to process the same order.

### 14.4. Listener Classifying Payloads and Handling ACKs

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

class InvalidOrderPayloadException extends RuntimeException {
    InvalidOrderPayloadException(String reason) {
        super(reason);
    }
    InvalidOrderPayloadException(String reason, Throwable cause) {
        super(reason, cause);
    }
}

@Component
class DlxOrderListener {
    private final ObjectMapper mapper;
    private final DlxBillingService billing;

    DlxOrderListener(ObjectMapper mapper, DlxBillingService billing) {
        this.mapper = mapper;
        this.billing = billing;
    }

    @RabbitListener(
            queues = "lab.spring.dlx.work",
            containerFactory = "dlxManualFactory")
    public void consume(Message message, Channel channel) throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        OrderCreatedEvent event;

        try {
            event = parse(message);
        } catch (InvalidOrderPayloadException invalid) {
            // Contract error cannot be fixed by immediate requeue.
            channel.basicReject(tag, false);
            return;
        }

        try {
            billing.process(event); // Transaction commits before returning.
        } catch (DataAccessException dbFailure) {
            // Lab only: send DB error to parking for investigation.
            // Production: retry transient failures with delay, cap, backoff;
            // permanent errors require alerts/manual remediation.
            channel.basicReject(tag, false);
            return;
        }

        // Success or verified duplicate → ACK on matching channel/tag.
        channel.basicAck(tag, false);
    }

    private OrderCreatedEvent parse(Message message) {
        var props = message.getMessageProperties();
        if (!"application/json".equals(props.getContentType())) {
            throw new InvalidOrderPayloadException("Unsupported contentType");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new InvalidOrderPayloadException("Invalid body length");
        }

        JsonNode root;
        try {
            root = mapper.readTree(body);
        } catch (JsonProcessingException ex) {
            throw new InvalidOrderPayloadException("Malformed JSON", ex);
        }

        if (root == null || !root.isObject()
                || !root.path("eventId").isTextual()
                || root.path("eventId").asText().isBlank()
                || !root.path("orderId").isTextual()
                || root.path("orderId").asText().isBlank()
                || !root.path("schemaVersion").isIntegralNumber()
                || !root.path("schemaVersion").canConvertToInt()
                || root.path("schemaVersion").intValue() != 1) {
            throw new InvalidOrderPayloadException("Invalid event contract");
        }
        return new OrderCreatedEvent(
                root.path("eventId").asText(),
                root.path("orderId").asText());
    }
}
```

**Listener flow:**

1. Receive delivery and tag on the **current channel**.
2. Parse/validate the message before starting a transaction.
3. Invalid payload → `basicReject(tag,false)`; the source queue attempts to route to the DLX.
4. Database error in this **lab sample** → park for investigation to avoid a hot requeue loop; production should separate transient vs. permanent errors and use delayed retries.
5. Transaction succeeds or duplicate already handled → `basicAck(tag,false)`.
6. If the **ACK is lost after DB commit**, RabbitMQ can redeliver; the DB unique key prevents a second side effect.

**Never put `basicAck` inside a `finally` block**: that would ACK failed messages too. Also never wrap `basicAck` in `catch(Exception) { basicReject(tag,false); }` because the ACK may have already reached the broker before the exception was observed; rejecting an old tag can fail or affect the wrong state.

### 14.5. Using Spring `AUTO` Instead of `MANUAL`

In a Spring listener container using `AcknowledgeMode.AUTO`, throw `AmqpRejectAndDontRequeueException` for unrecoverable errors:

```java
throw new org.springframework.amqp.AmqpRejectAndDontRequeueException(
        "Unsupported schema; dead-letter this delivery");
```

The container normally rejects/nacks with `requeue=false` per its error handling; **the source queue must actually have a DLX** for a parking path to exist. This is an **alternative model**, not to be mixed into the `MANUAL` example above. With retry interceptors, fatal exception handlers, or converter failures, verify exact semantics for your Spring AMQP version and configuration.

### 14.6. Spring Boot Publisher Confirms Do Not Notify Future DLX Events

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

The publisher can use `RabbitTemplate` with `CorrelationData(eventId)` to learn whether the initial publish to the main exchange was ACKed or returned if unroutable. **However**, once the source queue accepts the message, a consumer later rejecting it for a schema mismatch and the broker dead-lettering it to a DLQ are **subsequent events** that do not emit a new publisher confirm back to Order Service.

For Order Service to know whether Billing ultimately succeeded or failed, use dedicated **business outcome events, status queries, or tracing**; never treat publisher ACK as end-to-end workflow status.

### 14.7. Receiving `x-death` Metadata in Spring

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class ParkingObserver {
    @RabbitListener(queues = "lab.spring.dlx.parking")
    public void observe(Message message) {
        Object deaths =
                message.getMessageProperties().getHeaders().get("x-death");
        String eventId =
                message.getMessageProperties().getMessageId();

        System.out.println(
                "PARKED eventId=" + eventId + " x-death=" + deaths);
    }
}
```

**Note:** if this observer is enabled, the container may **ACK and remove messages from the parking queue** right after logging. This is only a header-reading API example, **not an evidence-preservation tool**. Production observers must **durably persist investigation records before ACKing**, or else omit automatic consumers on parking and rely on review/manual replay tools.

## 15. Delayed Retry, DLQ, and Business State

Dead lettering is only **a queue-forwarding mechanism**, not a complete retry policy.

### 15.1. Separating Three Outcome Categories

| Classification | Examples | Handling Approach |
|---|---|---|
| **Success** | DB commits invoice, or duplicate event already processed | ACK original message |
| **Transient error** | DB/HTTP timeout, rate limit | Retry with delay/backoff and attempt limit |
| **Permanent error** | Malformed JSON, unfixable missing field, business contract violation | Reject without requeue, parking/DLQ, alert |

Do not lump all exceptions together as "broker errors," and do not push every failed message back into an unbounded retry loop.

### 15.2. Bounded Retry Diagram

```mermaid
flowchart LR
    W[("Work queue")] --> C["Consumer"]
    C -->|"Success"| A["ACK"]
    C -->|"Permanent error"| P[("Parking DLQ")]
    C -->|"Transient failure"| S{"Attempts / deadline"}
    S -->|"Attempts left, safe delayed retry"| R[("Retry store/queue")]
    S -->|"Exhausted"| P
    R -->|"Delay elapsed"| W
    P --> O["Investigate • fix • manual replay"]
```

**The pattern above illustrates a general topology.** If the application manually republishes retry messages, it must coordinate confirms/returns with ACKing the original message and tolerate duplicates; if the broker uses DLX via TTL/requeue, transfer safety depends on queue type/strategy and can encounter dead-letter cycles.

### 15.3. Retry Counters and `x-death`

If a message cycles Work → Retry → Work using dead-lettering on both hops, `x-death` can record history grouped by `queue+reason`. Still:

- A fresh application-level retry publish may not retain all prior metadata.
- `x-death` does not prove a business operation ran N times.
- A message can expire multiple times without ever reaching a consumer.
- Never use `x-death` entry counts as the sole condition for charging money, sending emails, or breaking retry loops.

**Production should store authoritative retry state**: `eventId`, `attempt`, `status`, `nextAttemptAt`, `lastError`, `deadline`, and an idempotency key.

### 15.4. DLQ and Pending Business Obligations

Suppose a failed Billing message enters parking. That does not mean Order Service's invoicing requirement is finished. You need a tracking workflow:

```text
ORDER_CREATED
    ↓
BILLING_PENDING
    ↓ retry/transient
BILLING_SUCCEEDED
    or
BILLING_BLOCKED_IN_PARKING → alert → manual repair/replay
```

A system requiring every invoice to eventually be generated must establish an **accountable, deadline-driven DLQ backlog process**, rather than stopping at "we configured a DLX."

## 16. Operating DLX/DLQ: Metrics, Alerts, and Security

### 16.1. Don't Just Count "How Many Messages Are in the DLQ"

An empty DLQ can mean two opposite things:

1. No failed messages were dead-lettered.
2. Messages were dead-lettered yet **were lost because the DLX/binding/target queue was unavailable**.

Therefore, monitor **the source queue, the dead-letter path, and the DLQ**:

| Metric / Event Group | Purpose |
|---|---|
| Source `messages_ready` | Undelivered backlog |
| Source `messages_unacknowledged` | Deliveries awaiting ACK; may indicate stuck consumers |
| Reject/NACK with `requeue=false` | Events explicitly removed from the work path by consumers |
| TTL expirations | Detects expired messages, mismatched TTLs, or prolonged backlogs |
| Max-length/overflow events | Detects message eviction due to queue bounds |
| Quorum `delivery_limit` events | Detects poison messages / crash loops |
| DLX publish/routing errors | Reveals unroutable/failed dead letters via logs/broker monitoring |
| DLQ `messages_ready` | Parking backlog awaiting investigation or replay |
| Oldest DLQ message age | Measures SLA for resolving blocked work |
| Retry rate, attempts per event | Detects retry storms |
| Consumer business outcomes | Tracks whether invoices/jobs **actually completed** |
| Broker memory/disk alarms, quorum health | Assesses whether source/DLQ can keep accepting messages |

**Never set a single alert like "DLQ > 1000."** For a critical failed payment command, **even 1 message in the DLQ** may need immediate attention. Classify severity by event type, backlog age, and SLO.

### 16.2. Observation Commands on the Lab Broker

Example with container `rabbitmq-lab` and vhost `rabbitmq_lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_policies -p rabbitmq_lab
```

In production, use the **RabbitMQ Management API / Prometheus exporter** over time instead of repeatedly running admin CLI commands. Never grant `administrator` permissions to an application just to read queue depths.

### 16.3. Log Fields Worth Keeping

```json
{
  "service": "billing-service",
  "eventId": "evt-order-9001-001",
  "sourceQueue": "billing.jobs",
  "deadLetterExchange": "billing.dlx",
  "deadLetterRoutingKey": "dead.rejected",
  "deadLetterReason": "rejected",
  "schemaVersion": 1,
  "errorCategory": "INVALID_PAYLOAD",
  "traceId": "trace-lab-01",
  "occurredAt": "2026-11-28T09:00:00Z"
}
```

This is an **illustrative application log**, not a log RabbitMQ automatically emits with all these fields. Every rejection should correlate with an event ID, trace, and business error; when reading the DLQ, inspect `x-death` to see the broker reason.

**Minimize sensitive data:** avoid logging full message bodies containing emails, phone numbers, card numbers, credentials, tokens, or health data unnecessarily. DLQs and outboxes can hold payloads just as sensitive as main queues.

### 16.4. Permissions and Environment Isolation

- Separate test/staging/production vhosts; never share parking queues across environments.
- Producers need only `write` on target publish exchanges; consumers need `read` on their queues; ops manages `configure`/policies via change control.
- DLQs may warrant **tighter read permissions** than source queues since they retain unfiltered failed payloads.
- Use TLS across untrusted networks; pull credentials from secrets managers or environment variables.
- Do not allow arbitrary users or workers to replay all financial messages without audit, idempotency, and authorization.
- Define clear DLQ ownership: who triages, who fixes, who approves replays, and who confirms completion.

### 16.5. Pre-Change Checks for DLX

Deployment checklist:

1. DLX and target DLQ exist in the right vhost.
2. DLX binding matches the actual routing key.
3. Source queue applies the right policy or arguments without unintended precedence overrides.
4. Target queue durability/type/quorum fits retention goals without an overly short TTL.
5. Consumers reject intentionally: `requeue=false` for errors meant for parking.
6. Publishers/clients use confirms and returns to protect initial publishing.
7. DLQs are monitored with a clear retry/replay plan and owner.
8. Missing DLX, missing DLQ, unavailable target, and policy changes have been tested in a **lab**.
9. If using at-least-once DLX from a quorum queue, verify the **source retains messages when target is down** and check version prerequisites.
10. Topology changes do not disrupt active queues holding live backlogs.

## 17. Troubleshooting: Why Aren't Messages Reaching the DLQ?

| Symptom | Possible Cause | Verification Step |
|---|---|---|
| Consumer logs reject, yet DLQ is empty | Source queue has no DLX | Inspect effective queue arguments/policy |
| `x-dead-letter-exchange` set, yet DLQ is empty | DLX does not exist | Run `list_exchanges`, check vhost/name |
| DLX exists, yet DLQ is empty | Mismatched binding/routing key | Inspect `list_bindings` and `x-dead-letter-routing-key` |
| Consumer calls `basicNack(...,true)` | Requeueing instead of dead-lettering | Separate permanent errors cleanly |
| Consumer uses Spring `NONE` | No manual ACK/reject occurring as expected | Check acknowledge mode / container factory |
| Consumer uses Spring `AUTO` but catches exception and returns | Listener returns normally, so container ACKs | Throw appropriate exception or use `MANUAL` reject |
| Message TTL has not elapsed yet | Not enough time passed or consumers exist | Check `x-message-ttl`/expiration and publish timestamp |
| Message passed TTL yet hasn't moved | Delayed cleanup / head-of-line | Check queue type, wait/observe; TTL is not an exact timer |
| Overflow did not generate `maxlen` | `reject-publish` instead of `drop-head`, or limit not reached | Inspect overflow mode and publisher confirms |
| Quorum message not entering DLQ | Delivery limit not reached yet or no DLX | Check quorum policy, delivery counters, and logs |
| `delivery_limit` appears unexpectedly | Repeated consumer crashes/requeues | Inspect consumer failures, retry policy, quorum limit |
| Message in DLQ but `x-death` won't parse as JSON | Java AMQP headers are `List/Map/LongString` | Print types safely and parse AMQP headers properly |
| `x-death.count` doesn't match HTTP retry count | Count groups by queue/reason; app republish differs from broker DLX | Track retry state separately by event ID |
| DLQ message vanished after running Spring observer | `AUTO` listener ACKed right after logging | Do not attach a consuming observer unless persisting audit first |
| Source loses messages when DLQ goes down | Default dead-lettering does not wait for target confirmation | Evaluate quorum at-least-once DLX and capacity |
| DLX creates a cycle and messages vanish | `Work→Retry→Work` lacks a stopping condition | Enforce max attempts and terminal parking |
| Queue declaration fails with `PRECONDITION_FAILED` | New arguments inequivalent to existing queue | Use policies/migrations; never delete data queues |
| Producer receives ACK yet Billing misses event | Unroutable to Billing or dead-lettered later | Check routing/returns, source/DLQ, and business status |
| Quorum DLQ stops accepting due to lost quorum | Target cannot accept messages | Check replica health, storage, and source strategy |
| DLQ fills disk | Missing retention/owner, prolonged failures | Incident response, expand capacity per policy, triage/replay |

### 17.1. Tracing a Specific Event

Suppose a customer asks: "Has Billing processed `evt-1001` yet?" Do not search only for a reject log:

```text
1. Look up event ID in Order outbox / publish logs
2. Check publisher ACK/return/timeout
3. Verify main exchange + binding to Billing queue
4. Look up consumer delivery and DB transaction result
5. If reject/NACK/expired/maxlen/delivery_limit:
   check DLX/parking + x-death reason
6. If already in DLQ:
   check triage/replay status and attempt count
7. Verify Billing DB / final business outcome
```

**An accurate answer** specifies which steps are confirmed and which are not, never equating "broker ACK" with "Billing completed."

## 18. Test Matrix for DLX and Dead-Letter Causes

| ID | Scenario | Expected Verification |
|---|---|---|
| T1 | Consumer receives valid message, calls `basicAck` | Message completes, never dead-letters merely from ACK |
| T2 | Consumer calls `basicReject(tag,false)`, valid DLX | Source removes message; DLQ receives it with `reason=rejected` |
| T3 | Consumer calls `basicNack(tag,false,false)`, valid DLX | Dead-lettered with `reason=rejected` |
| T4 | Consumer calls `basicReject(tag,true)` | Requeued, not dead-lettered immediately |
| T5 | Consumer calls `basicNack(tag,false,true)` | Requeued, may redeliver quickly |
| T6 | Consumer disconnects while unacked | Normally requeued/redelivered; not immediately `rejected` |
| T7 | Queue has `TTL=3000ms`, no consumers | Message expires and can arrive in DLQ with `expired` |
| T8 | Per-message `expiration="3000"` | Expires per TTL semantics and queue config |
| T9 | Queue TTL 5000ms, message expiration 2000ms | Shorter limit applies where applicable |
| T10 | Classic queue has expired message blocked behind head | Do not assume deadline equals exact DLQ arrival timestamp |
| T11 | Queue `max-length=2`, `drop-head`, publish A/B/C | A can dead-letter with `maxlen` |
| T12 | `reject-publish` when queue full | New publish can be rejected; do not assume it lands in DLQ |
| T13 | DLX not yet created when source queue is declared | Source declaration succeeds; later dead letters can be lost |
| T14 | DLX exists with no target binding | Message misses DLQ; fix routing |
| T15 | DLQ deleted mid-operation | Loss/non-delivery observed per transfer strategy |
| T16 | Consumer rejects without requeue, source has no DLX | Message discarded; no auto-created error queue |
| T17 | DLX uses direct key `dead.rejected` | Matching binding receives it regardless of main routing key |
| T18 | Source lacks dead-letter routing key override | Original routing keys / fallback path apply per config |
| T19 | `x-death` has multiple entries for same/different queue-reason | Never use array length as total attempt count |
| T20 | Client republishes same `eventId` as a new message | Consumer still needs idempotency despite `redelivered=false` |
| T21 | Quorum queue below delivery limit | Can redeliver; not yet `reason=delivery_limit` |
| T22 | Quorum queue exceeds delivery limit with DLX | Dead-lettered with `reason=delivery_limit` if valid |
| T23 | Quorum at-most-once DLX, target down | Risk of message loss on dead-letter path |
| T24 | Quorum at-least-once DLX meeting prerequisites, target down | Source retains responsibility and retries transfer |
| T25 | At-least-once DLX target receives yet confirm lost | Duplicate possible in DLQ; DLQ consumer must be idempotent |
| T26 | TTL retry Work→Retry→Work unbounded | Risk of loop / cycle detection / drop; add parking |
| T27 | Spring MANUAL parse error then `basicReject(false)` | Dead-letters if source has valid DLX/binding |
| T28 | Spring AUTO throws `AmqpRejectAndDontRequeueException` | Container can reject without requeue per policy |
| T29 | Spring listener logs parking message and returns under AUTO | Parking message gets ACKed and vanishes |
| T30 | Admin sets source policy when x-arguments already exist | Effective config may still follow higher-priority x-arguments |
| T31 | Consumer ACKs before DB commit and DB rolls back | Message loses retry chance; DLX cannot save it |
| T32 | Consumer commits DB then ACK is lost | Message can redeliver; duplicate handling must be safe |
| T33 | DLQ TTL shorter than incident response time | Evidence can expire before operators inspect |
| T34 | Queue purged/deleted | Not an automatic dead-letter trigger |
| T35 | Publish to real exchange with no matching binding | Never entered source queue; `basic.return` applies instead |

**Run destructive tests T13–T16, T23–T26, and queue deletions only in an isolated test environment.** Never deliberately take down production DLQs or quorum brokers, nor delete valuable business messages "to see what happens."

## 19. Extended Lab — Quorum `delivery-limit`

Section 13 used a classic queue to observe `maxlen`. To see the fourth cause, create a **dedicated quorum source queue in a lab cluster**:

```java
// Snippet executed after creating connection/channel/DLX
// and confirming the broker/vhost supports quorum queues.
Map<String, Object> quorumArgs = new HashMap<>();
quorumArgs.put("x-queue-type", "quorum");
quorumArgs.put("x-delivery-limit", 5);
quorumArgs.put("x-dead-letter-exchange", "lab.dlx.exchange");
quorumArgs.put("x-dead-letter-routing-key", "dead.quorum");

channel.queueDeclare(
        "lab.quorum.jobs", true, false, false, quorumArgs);
channel.queueDeclare(
        "lab.dlx.quorum.parking", true, false, false, null);
channel.queueBind(
        "lab.dlx.quorum.parking",
        "lab.dlx.exchange",
        "dead.quorum");
```

**This is a fragment**, not a standalone Java class. It assumes `lab.dlx.exchange` already exists (as in Section 13) and `Map`/`HashMap` are imported.

### 19.1. Suggested Test Sequence

1. Use a separate publisher to publish one message with `eventId=qq-poison-01` to `lab.quorum.jobs` via a valid route, using confirms and mandatory returns.
2. Have a **manual-ACK** consumer receive the message and deliberately NACK with `requeue=true` in the isolated lab.
3. Observe delivery count and message attributes across cycles.
4. Once the broker enforces delivery limit, inspect DLQ `lab.dlx.quorum.parking` and `x-death.reason`.
5. Compare with a message **immediately rejected with `requeue=false`**: expected reason is `rejected`, not `delivery_limit`.

**Do not intentionally crash brokers or spam connections to "burn through" delivery-limit.** Test with one lab consumer and rate limiting to avoid hot loops.

### 19.2. Delivery Limit Does Not Replace Business Retry Count

An event may be:

- Received and requeued several times by consumers.
- Retried by the publisher as a **new message** carrying the same event ID.
- Dead-lettered and later replayed by an operator.

Quorum delivery limit belongs to the **message inside the source quorum queue**, while business `attempt` belongs to the **event/workflow**. They can differ. Production must track broker reasons, business event IDs, retry counts, completion status, and parking state together.

### 19.3. At-Least-Once Dead-Lettering on a Quorum Source

To test **safer** message forwarding when a target DLQ is temporarily unavailable, run only on an authorized lab cluster with compatible configuration:

1. Configure the source as a quorum queue.
2. Apply policy `dead-letter-strategy=at-least-once` and `overflow=reject-publish` per supported version.
3. Verify the DLX and target exist and have received messages normally.
4. Simulate target unavailability inside the test environment.
5. Observe the source retaining responsibility / pending transfer, disk pressure, and target receipt after recovery.
6. Check for duplicates upon recovery; DLQ consumers must be idempotent.

Never claim "at-least-once DLX can never lose data" if an operator changes policies, deletes queues, the broker suffers unrecoverable disk loss, or the cluster hits storage exhaustion. Guarantees hold **within verified assumptions and prerequisites**.

## 20. Practice Exercises With Answers

### Exercise 1 — Choosing the Reason

A consumer receives JSON missing `orderId` and calls:

```java
channel.basicReject(tag, false);
```

**Question:** if the source has a DLX configured, what is `x-death.reason` typically?

**Answer:** `rejected`. The message is forwarded via the DLX if exchange, binding, and target are valid.

### Exercise 2 — NACK Yet Empty DLQ

A consumer calls:

```java
channel.basicNack(tag, false, true);
```

**Question:** why doesn't the DLQ receive the message immediately?

**Answer:** `requeue=true` puts the message back into the queue rather than rejecting without requeue. On quorum sources, repeated unsuccessful deliveries may later hit `delivery-limit`, which is a separate case.

### Exercise 3 — TTL Is Not a Callback Deadline

A queue has `x-message-ttl=5000`. A consumer already received a message, processes it for 15 seconds, and has not ACKed yet.

**Question:** is the message guaranteed to be in the DLQ by second 5?

**Answer:** No. The message is in-flight at the consumer; message TTL is not a timer that reclaims active deliveries. Use separate timeout, ACK, and recovery policies.

### Exercise 4 — Queue Limited to Two Items

A classic queue has `x-max-length=2`, `overflow=drop-head`, no consumers. Publisher sends A, B, and C.

**Answer:** Source typically keeps B and C; A is evicted due to length and can move to the DLQ with `reason=maxlen` if the DLX works.

### Exercise 5 — Replacing `drop-head` With `reject-publish`

**Question:** Can you guarantee message C when the queue is full will appear in the DLQ with `reason=maxlen`?

**Answer:** No. This mode **rejects new publishes**; the publisher must inspect confirms and store the event for retry. Do not assume DLX holds messages the queue never accepted.

### Exercise 6 — DLX Exists, DLQ Remains Empty

`lab.dlx.exchange` is a direct exchange; the source dead-letters with key `dead.rejected`, while the DLQ is only bound with `dead.expired`.

**Answer:** Routing mismatch. Fix the binding/key; never expect the broker to auto-create bindings just because the source has `x-dead-letter-exchange`.

### Exercise 7 — Counting Retries From `x-death`

A message's `x-death` contains two entries:

```text
queue=retry.5s  reason=expired   count=3
queue=work      reason=rejected  count=3
```

**Question:** can you conclude "the application processed the message exactly twice" because there are two entries?

**Answer:** No. Entries are grouped by queue/reason, not callback or transaction counts. Rely on business retry state and event IDs for verification.

### Exercise 8 — Source and Target Do Not Share the Same Guarantee

The source queue is quorum, the DLQ is also quorum, yet the source uses **default at-most-once dead-lettering**.

**Question:** merely because both queues are quorum, can you conclude DLX→DLQ forwarding is at-least-once?

**Answer:** No. You must configure the **at-least-once dead-letter strategy on the source quorum queue** meeting prerequisites, rather than inferring it from the target queue type.

### Exercise 9 — Replaying From Parking Back to Work

An operator wants to push 100 parked messages back to the main exchange after a schema fix.

**Prompt:** name at least three safeguards.

**Suggested answer:** validate payload/schema and event ID; publish with confirms and mandatory returns; rate-limit and bound retries; log audit entries; never ACK/delete from the DLQ before confirming target receipt; ensure the work consumer is idempotent; replay a small canary subset first.

### Exercise 10 — Dead-Letter Cycle

`Work DLX→Retry`, `Retry TTL→Work`, and the consumer always rejects on Work. No max attempts exist.

**Answer:** Can produce a prolonged retry loop and risk broker cycle detection/dropping under matching conditions. You need an attempt budget, backoff, terminal parking, and monitoring.

### Exercise 11 — Spring `AUTO` vs. `MANUAL`

A `@RabbitListener` uses `AUTO`; the method catches every exception and returns normally.

**Question:** will RabbitMQ receive an automatic reject without requeue?

**Answer:** Typically no; the container considers the listener successful and ACKs. To park failures, throw an appropriate exception for the error handler or reject manually in `MANUAL` mode.

### Exercise 12 — Transient DB Failure

Billing DB drops for 10 minutes. A worker keeps calling `basicNack(...,true)`, spiking redelivery rates and CPU.

**Suggestion:** retry with delay/backoff/jitter and caps, monitor, and park past deadlines; control producer rate and consumer prefetch; preserve event IDs and idempotency on retry/replay.

### Exercise 13 — DLQ Has Only One Message

The DLQ holds one unprocessable payment event for over 30 minutes.

**Question:** can you ignore it because it is below the "DLQ > 500" alert threshold?

**Answer:** No. Alerting must consider **event criticality, message age, and deadlines/SLO**, not just queue depth.

### Exercise 14 — Missing Source Queue

A publisher sends an event to an existing exchange whose routing key matches no binding. Consumers never see it, and the DLQ stays empty.

**Answer:** The message never entered a source queue, so it could not be dead-lettered. Use `mandatory/basic.return`, publisher confirms, and topology checks.

### Exercise 15 — Updating Policy While Queue Holds Data

Operations wants to switch DLX from `dlx-old` to `dlx-new`. The source queue was created by the app with `x-dead-letter-exchange=dlx-old`.

**Question:** is running a new `set_policy` enough?

**Answer:** Not necessarily. Queue x-arguments can override user policies. Inspect effective config and plan a migration; never delete/purge a production queue "for a quick update."

### Exercise 16 — Duplicate Risk Under At-Least-Once DLX

The target DLQ receives a message, yet the internal confirmation back to the source quorum queue is interrupted. The source retries forwarding.

**Answer:** The DLQ can receive a duplicate. Enforce event ID / unique key deduplication in the parking/replay worker, and never market this strategy as exactly-once.

## 21. Quick Review Questions

**Q1.** Is a DLX a special queue named "dead letter"?

**Answer:** No. A DLX is an **exchange** receiving messages forwarded by the broker from a source queue; a DLQ is a **target queue** bound to the DLX.

**Q2.** Name four common causes of dead lettering.

**Answer:** Consumer reject/NACK with `requeue=false`, message TTL expiration, queue evicting messages due to length/overflow rules, and quorum queue exceeding its delivery limit.

**Q3.** Does `basicAck(tag,false)` move a message to the DLQ?

**Answer:** No. ACK confirms delivery completion; messages are never dead-lettered simply from ACK.

**Q4.** Does `basicNack(tag,false,true)` immediately produce `x-death.reason=rejected`?

**Answer:** No. `requeue=true` puts it back in the queue; on quorum queues, hitting delivery limit later can produce `delivery_limit`.

**Q5.** If a source queue has no DLX configured, where does `basicReject(tag,false)` send the message?

**Answer:** The message can be discarded; RabbitMQ does not auto-create a DLQ.

**Q6.** Does declaring `x-dead-letter-exchange` automatically create that exchange?

**Answer:** No. The exchange and target bindings must already exist or be provisioned by infrastructure.

**Q7.** What does `x-dead-letter-routing-key` affect?

**Answer:** It overrides the routing key used by the broker when dead-lettering via the DLX, directing it to the matching target.

**Q8.** Is message TTL a timeout for the consumer callback?

**Answer:** No. An already-delivered unacked message is not automatically dead-lettered upon TTL expiry like a callback timeout; use separate timeouts and ACK/recovery handling.

**Q9.** What does `expiration="3000"` mean?

**Answer:** A per-message TTL of **3,000 milliseconds** encoded as an AMQP string, not a Unix timestamp.

**Q10.** Why doesn't a 3-second TTL guarantee the message appears in the DLQ at second 3 sharp?

**Answer:** Expired message handling depends on queue type, head-of-line position, and scheduling; dead-lettering also depends on routing and target readiness.

**Q11.** With `x-max-length=2` and `drop-head`, which message can be dead-lettered after publishing A, B, C?

**Answer:** A, evicted to make room for C; reason is typically `maxlen` if DLX works.

**Q12.** Does `reject-publish` send newly rejected publishes into the DLQ?

**Answer:** No. It rejects new publishes; the publisher must observe confirms and retry or persist to an outbox.

**Q13.** Is `x-death` an exact count of how many times application code processed a message?

**Answer:** No. Broker history aggregates by queue/reason and does not cover every republish or application attempt.

**Q14.** What does `x-death.reason=delivery_limit` indicate?

**Answer:** A quorum queue hit its unsuccessful deliveries threshold per version semantics, rather than an immediate first-attempt reject without requeue.

**Q15.** Does default DLX transfer guarantee messages are safely persisted in the DLQ?

**Answer:** No. At-most-once dead lettering can lose messages if the DLX or target does not accept them.

**Q16.** Can you achieve at-least-once dead lettering simply by making the DLQ a quorum queue?

**Answer:** No. The at-least-once strategy must be configured **on the source quorum queue** and satisfy broker, overflow, and routing prerequisites.

**Q17.** Does at-least-once dead lettering prevent duplicates in the DLQ?

**Answer:** No. When transfer/confirm outcomes are uncertain, the target can receive duplicates; DLQ consumers need idempotency.

**Q18.** If a publisher sends to an exchange with no matching binding, will a DLX rescue the message?

**Answer:** No. The message never entered a source queue; use `mandatory/basic.return`, confirms, and topology tests.

**Q19.** Will setting a new policy definitely override an `x-dead-letter-exchange` hardcoded on a queue?

**Answer:** No. Client queue arguments can take precedence over user policies; verify effective policies/arguments.

**Q20.** Should you call `basicReject(tag,false)` on every transient DB error?

**Answer:** Not if automated recovery is the goal. Classify errors, use delayed retry with backoff and attempt caps, and reserve parking for exhausted retries or manual intervention.

**Q21.** What risk arises if a Spring `@RabbitListener` observer on a DLQ only logs the body?

**Answer:** An `AUTO` container can ACK and delete the message from the DLQ before investigation; persist evidence durably or use read-only inspection tools.

**Q22.** Why must you also monitor the source queue when using at-least-once DLX?

**Answer:** When the target is unavailable, the source retains messages awaiting transfer, increasing storage pressure and backlog even while DLQ depth stays flat.

**Q23.** Is a `Work→Retry→Work` dead-letter cycle safe without bounds?

**Answer:** No. It can cause retry storms, exhaust retention or delivery limits, or trigger broker cycle detection drops; enforce deadlines, max attempts, and parking.

**Q24.** Does RabbitMQ automatically fix schema-invalid JSON during dead-lettering?

**Answer:** No. Message bodies are not transformed to newer schemas; operators/workers must repair data or deploy compatible consumers before replaying.

## 22. References

Verify behaviors against your actual **RabbitMQ version, queue type, AMQP client**, and **Spring AMQP** release; dead-letter, overflow, and TTL semantics differ between classic and quorum queues.

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): four dead-lettering causes, policy/arguments, dead-letter routing, cycle detection, and transfer safety.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): queue message TTL, per-message expiration, head-of-line behavior, and expiry timing.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`, `max-length-bytes`, and `drop-head`/`reject-publish` overflow.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limits, at-least-once dead lettering, overflow prerequisites, replication, and operational caveats.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/parameters): configuring policies and precedence against client-supplied arguments.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basicAck`, `basicNack`/`basicReject`, delivery tags, and publisher confirms.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): failures, retransmission, durability, and duplicates/idempotency.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): message returns, missing exchanges, unroutable publishes, and publisher flow.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicPublish`, `basicConsume`, return callbacks, acknowledgements, and recovery.
- [Spring AMQP — Dead Lettering and Listener Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `AmqpRejectAndDontRequeueException`, fatal errors, and container error handlers.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publisher confirms, returns, and `CorrelationData`.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): manual/AUTO/NONE ACK, retry/error handling, and prefetch.

### 22.1. Lookup Checklist by Question

| What to Verify | Read First |
|---|---|
| Why a message entered the DLQ | RabbitMQ DLX + `x-death` metadata |
| How soon TTL-expired messages move | RabbitMQ TTL docs + queue metrics |
| Whether queue limit drops or rejects publishes | RabbitMQ Queue Length Limit |
| Quorum `delivery-limit` and at-least-once transfer | RabbitMQ Quorum Queues |
| Spring listener throws exception yet still requeues | Spring error handling + ACK mode |
| Publisher ACKed yet DLQ has no message | RabbitMQ Publishers + DLX topology |
| Choosing durability and replay strategy | RabbitMQ Reliability, Quorum Queues, application outbox |

## 23. Summary

A **Dead Letter Exchange (DLX)** is an exchange receiving messages dead-lettered by a **source queue**; a **Dead Letter Queue (DLQ)** is a queue to which the DLX routes them. The four core causes are **consumer reject/NACK with `requeue=false`, message TTL expiration, queue length limit eviction (e.g., `drop-head`), and quorum queue exceeding `delivery-limit`**. `basicAck`, NACK with `requeue=true`, disconnecting before ACK, or a publish unroutable to any queue **are not automatic dead-letter events**.

For reliable deployments, configure **source queue → DLX → binding → DLQ** consistently, choose deliberately between policies and queue arguments, verify permissions, `x-death` reasons, TTL/overflow, storage limits, and avoid dead-letter cycles. **Default dead-lettering can lose messages en route to the DLQ**; quorum source at-least-once dead-lettering reduces that risk under supported conditions, yet still requires tolerating duplicates and monitoring both source and target.

With RabbitMQ Java Client or Spring AMQP, **ACK after successful transactions**, **reject without requeue on permanent errors**, apply **delayed retries with backoff and caps** for transient errors, and preserve `eventId` and idempotency during replay. A complete system tracks **dead-letter reasons, DLQ growth/age, transfer safety, source backlogs, recovery time, and final business outcomes**. The goal of a DLX is not merely to "shove failed messages into another queue," but to ensure unfinished work is **detected, investigated, and recovered safely**.
