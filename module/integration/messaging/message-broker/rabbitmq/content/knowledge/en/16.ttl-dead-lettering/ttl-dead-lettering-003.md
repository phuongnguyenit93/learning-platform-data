# When Are Expired Messages Removed?

Suppose a message `order.payment.remind` is placed into RabbitMQ at 10:00:00 with a **30-second TTL**. At 10:00:30, the application sees that the queue's message count has not dropped yet. Did RabbitMQ ignore the TTL? Could a consumer still receive that message? When does the message move through the dead-letter exchange (DLX), when does it vanish completely, and is there any way to guarantee removal happens at exactly 10:00:30.000?

These questions lead to an important distinction: **when a message expires**, **when the broker recognizes it has expired**, **when the message is no longer eligible for consumer delivery**, and **when it is actually cleaned up or dead-lettered** do not always coincide.

This lesson belongs to the **TTL and dead lettering** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. We will analyze queue-level and per-message TTL, removal mechanics in classic and quorum queues, head-of-queue effects, retries via DLX, and verification with RabbitMQ Java Client or Spring AMQP. These concepts tie directly to publisher confirms, consumer acknowledgements, data loss risk, load limits, queue durability, and cluster operations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain that TTL is measured from **how long a message resides in each queue**, rather than defaulting to when business data was created.
2. Distinguish **expired per TTL** from **physically cleaned up / forwarded through DLX**.
3. Determine when RabbitMQ is permitted to deliver a message, including TTL `0` and the delivery–expiration race.
4. Compare **per-queue message TTL** (`x-message-ttl`/`message-ttl`) with **per-message TTL** (`expiration` property).
5. Explain why an already-expired message can still appear in queue metrics when stuck behind an unexpired message.
6. Distinguish **message TTL** from **queue TTL** (`x-expires`/`expires`), especially regarding dead-letter behavior.
7. Design DLX configurations, dead-letter routing keys, and handling when the DLX target is unavailable.
8. Write Java Client / Spring AMQP examples, inspect `x-death`, and practice real-world TTL scenarios.
9. Diagnose queue depth, retention, time-sensitive jobs, and cases where TTL alone is insufficient to guarantee business deadlines.

## 2. Defining Terms Before Saying "Deleted"

RabbitMQ supports **time-to-live (TTL)** for messages in a queue: once a message has remained in a queue beyond its valid lifetime, it is **expired**. Under RabbitMQ semantics, an expired message **is not newly delivered to a consumer** via `basic.deliver` or returned via `basic.get-ok`.

However, handling expired messages involves multiple stages:

| Concept | Meaning | Observable Signal |
| --- | --- | --- |
| **Enqueue** | A message copy enters a specific queue | Queue `messages_ready` may increase |
| **TTL deadline** | Point at which the copy in the queue ceases to be valid | Calculated from queue residence time and effective TTL |
| **Logical expiration** | Message is no longer eligible for new delivery | `basic.get` will not return the expired message |
| **Expiration cleanup** | Queue processes/removes the expired entry | Queue depth changes, entry is removed |
| **Dead-lettering** | Message removed due to TTL is republished to DLX if configured | DLQ receives message; `x-death.reason=expired` |
| **Permanent discard** | Message is no longer in source or valid target queue | Requires reconciling source of truth, DLX, and retention |

**You cannot directly infer "past TTL = immediately removed from RAM/disk."** In certain situations, RabbitMQ keeps expired entries until suitable cleanup conditions occur. Conversely, not seeing a message in the original queue **does not prove it reached the DLQ**.

### An Illustrative Timeline

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as RabbitMQ Queue
    participant C as Consumer
    participant D as DLQ
    P->>Q: Publish M at 10:00:00, TTL=30s
    Note over Q: M is ready in the queue
    Note over Q: 10:00:30 - TTL deadline
    Note over Q,C: M expired: ineligible for new consumer delivery
    Note over Q: After deadline - queue detects/cleans entry
    Q-->>D: Dead-letter via DLX if valid config exists
    Note over D: M in DLQ has its own lifecycle
```

The diagram shows **causal relationships**, not a promise that the broker forwards to the DLQ at 10:00:30.000 sharp. Without a DLX, or when dead-letter forwarding has no valid destination, the message may be **discarded** instead of appearing in a DLQ.

## 3. When Does TTL Start Counting?

For a message copy in a queue, the message TTL lifetime is tied to **how long the message sits in that queue**. Do not assume TTL starts running from:

- When Order Service instantiates the event object.
- When the producer commits to the transactional outbox.
- When the HTTP request arrives.
- When the publisher begins calling `basic.publish` before the message reaches the queue.
- When a consumer begins executing its callback.

Example:

```text
09:00:00  Order Service commits outbox(eventId=evt-1)
09:05:00  Outbox worker finally manages to publish event
09:05:01  Message enters queue Q; Q's TTL = 30 seconds
09:05:31  Message in Q hits TTL deadline
```

If the business contract requires completion before **09:01:00**, the message is already past its business deadline **even though the queue TTL has not even run its 30 seconds**. In such cases, include absolute deadline metadata such as `expiresAt` rather than relying on TTL as the sole timing criterion.

### Each Queue Has an Independent TTL Lifecycle

One publish to a topic exchange can route the same content to multiple queues:

```mermaid
flowchart LR
    PUB["Publisher: evt-1"] --> E["orders.events"]
    E -->|"orders.created"| BILL[("billing.orders / TTL 30s")]
    E -->|"orders.created"| AUDIT[("audit.orders / TTL 10m")]
    E -->|"orders.created"| ANALYTICS[("analytics.orders / no TTL")]
    BILL -->|"Expires in Billing queue"| BD["Billing DLX or discard"]
    AUDIT -->|"Expires independently"| AD["Audit DLX or discard"]
```

If Billing has not processed after 30 seconds, the copy in `billing.orders` can expire; the copy in `audit.orders` can remain valid for 10 minutes; and the copy in `analytics.orders` with no TTL continues living under other policies.

**Expiring in one queue does not remove the same publication from all other queues.** Publisher confirms reflect the publishing path per broker semantics, not whether Billing or Audit consumers have processed the message.

## 4. Two Types of Message TTL and How They Combine

### 4.1. Per-Queue TTL: `message-ttl` or `x-message-ttl`

Sets a TTL for **all messages** in a queue, e.g., 60,000 ms = 60 seconds:

```bash
# Linux/bash; vhost / for illustration only.
rabbitmqctl set_policy -p / ttl_demo \
  '^ttl\.demo\.work$' \
  '{"message-ttl":60000}' \
  --apply-to queues
```

In queue declaration:

```java
Map<String, Object> arguments = new HashMap<>();
arguments.put("x-message-ttl", 60_000); // Integer: milliseconds.

channel.queueDeclare(
        "ttl.demo.work", true, false, false, arguments);
```

For production queues, **policies are usually preferred** because they can be changed without editing queue declaration code and redeploying. Hardcoding `x-arguments` on an existing queue can cause `406 PRECONDITION_FAILED` if redeclared with different parameters; check policies, operator policies, and updatability before making changes.

### 4.2. Per-Message TTL: `expiration` Property

The publisher specifies a lifetime for an individual message:

```java
AMQP.BasicProperties properties =
        new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .deliveryMode(2)
                .expiration("15000") // Numeric string: 15,000 ms.
                .build();

channel.basicPublish(
        "orders.events",
        "orders.created",
        true,
        properties,
        jsonBytes);
```

**Important regarding data types:** queue `x-message-ttl` is an integer in milliseconds; `expiration` in AMQP 0-9-1 message properties must be a **string representing non-negative milliseconds**, e.g., `"15000"`, not `"15s"` or an ISO 8601 timestamp.

### 4.3. When Both Are Effective

RabbitMQ chooses the **lower value**:

\[
\operatorname{effectiveTTL}(M,Q)
= \min(\operatorname{messageTTL}(Q),\operatorname{expiration}(M))
\]

If only one is declared, that value applies. If neither is set, messages do not expire from this TTL mechanism, though they can still be removed by overflow, queue deletion/purge, consumer ACK/reject, or other rules.

| Queue TTL | Message `expiration` | Effective TTL | Remarks |
| ---: | ---: | ---: | --- |
| 60,000 ms | None | 60,000 ms | Queue applies to all messages |
| None | 15,000 ms | 15,000 ms | Publisher decides |
| 60,000 ms | 15,000 ms | **15,000 ms** | Shorter value wins |
| 5,000 ms | 15,000 ms | **5,000 ms** | Queue enforces lower cap |
| None | None | No message TTL | No TTL-based expiration |
| 0 ms | 60,000 ms | **0 ms** | TTL of 0 has special rules |

If an **operator policy** exists, RabbitMQ may enforce an even lower cap to protect resources. Never assume a producer-requested TTL can override broker limits.

## 5. TTL Equal to 0 Does Not Mean "Broker Must Reject Publish"

According to RabbitMQ documentation, setting a queue's message TTL to `0` requests that a message remain valid only if it **can be immediately delivered to a consumer**; otherwise, the message expires upon arriving at the queue. This differs from the `immediate` publishing flag (RabbitMQ does not support the `immediate` flag on the server).

Consequences:

- If a consumer is ready and the broker can deliver immediately, the message **may be delivered**.
- If the message cannot be delivered immediately, it **may expire**.
- `mandatory=true` does not turn every message expired from TTL=0 into a `basic.return`: `mandatory` concerns **routing to a queue**, whereas TTL=0 concerns **message survival inside the queue**.
- If the queue has a valid DLX, expired messages may be dead-lettered.
- Never use TTL=0 as an API to "prove the consumer finished," because delivery does not equal business commit.

**TTL=0 exercises** should be run in a lab environment and measured across multiple attempts. A recently registered consumer does not guarantee its processing thread is always ready to accept a delivery at the exact instant of arrival.

## 6. Expiration Does Not Mean Immediate Cleanup

This is the core answer to **"When are expired messages removed?"**

RabbitMQ guarantees that an expired message **will not be newly delivered** to a consumer or returned by `basic.get`. The broker strives to clean up expired messages at or shortly after the deadline, yet **removal from the queue/statistics and forwarding to a DLX can be delayed** depending on queue structure.

### 6.1. When a Message Reaches the Head of the Queue

In queue-position-dependent TTL cleanup, removal occurs when a message reaches the **head of the queue** — the point evaluated for delivery or expiration. If unexpired messages sit in front of an expired message, it may not be cleaned up right away.

```text
Current time: 10:00:20

Head of queue                                     Tail of queue
┌────────────────┬────────────────┬────────────────┐
│ M1 TTL=10 min  │ M2 TTL=5 sec   │ M3 TTL=5 sec   │
│ Still valid    │ Expired        │ Expired        │
└────────────────┴────────────────┴────────────────┘

No consumer attached.
M2/M3 may still occupy resources and appear in statistics
until RabbitMQ has a chance to clean up those entries.
```

Once M1 is consumed or removed, M2/M3 reach a cleanable position and are discarded/dead-lettered. This is why **queue depth is not a real-time counter of unexpired messages**.

### 6.2. Classic Queues

According to current TTL documentation, classic queues dead-letter expired messages in situations such as:

- **The message reaches the head of the queue**.
- **The queue is notified of a policy change** affecting it.

When per-message TTL is used on a queue with existing messages, expired entries can persist **past their deadline**, stuck behind unexpired messages, still counted in queue statistics and still using resources. This is especially visible when there are no consumers or when long and short TTL messages are interleaved.

### 6.3. Quorum Queues

Current TTL documentation describes quorum queues as **dead-lettering expired messages when they reach the head of the queue**. In environments with message priorities or release-specific optimizations, cleanup behavior may have different optimizations; do not extrapolate one priority-queue observation into a promise for every queue type. Check the documentation for the **exact RabbitMQ release** you run.

Quorum replication protects queue data via consensus; it **does not turn TTL into a millisecond-exact timer**. If a quorum/leader loses availability, queue progress and dead-letter forwarding can also be affected.

### Timing Summary Table

| Situation | Expired Under TTL? | Newly Delivered to Consumer? | May Still Appear in Queue/Statistics? |
| --- | --- | --- | --- |
| M in queue within TTL | No | Yes, if deliverable | Yes |
| M expired at head of queue | Yes | **No** | Likely cleaned up / dead-lettered soon |
| M expired behind unexpired message | Yes | **No** | **Possibly yes**, depending on queue type and cleanup |
| New TTL policy applied to queue with backlog | Possibly, under new TTL | Expired messages are not newly delivered | May remain until cleanup runs |
| M delivered before deadline, unacked | No longer in ready state for queue TTL evaluation | Already delivered | Governed by delivery/ACK lifecycle |
| M in two queues with different TTLs | Evaluated independently per queue | Each queue decides | May remain in the other queue |

Do not predict that `messages_ready` will drop by **exactly the number of expired messages** after a single `sleep(TTL)`; lab tests should observe across multiple intervals and recognize cleanup is asynchronous and position-sensitive.

## 7. What About Messages Delivered Before TTL?

Suppose a queue has a 10-second TTL:

```text
10:00:00.000  Message M enters queue, TTL=10s
10:00:09.900  RabbitMQ delivers M to Consumer A, autoAck=false
10:00:10.000  TTL deadline based on queue residence time
10:00:35.000  Consumer A finishes business transaction
10:00:35.010  Consumer A sends basic.ack
```

**Message TTL is not a "callback processing timeout."** M was delivered while still valid; RabbitMQ does not terminate A's processing thread at 10:00:10 just because the original queue TTL elapsed. Unacknowledged deliveries are governed by **consumer acknowledgements**, heartbeats, acknowledgement timeouts (per queue/version), and connection/channel conditions.

### When M Is Requeued

RabbitMQ **preserves the original expiration timestamp** when a message is requeued, such as via `basic.nack(..., requeue=true)` or channel closure. Requeueing does not restart the TTL clock from zero.

For example, M is received after 9.9 seconds in a 10-second TTL queue; 20 seconds later the consumer crashes, causing M to be requeued. Since the original deadline has passed, the queue can treat M as **expired** instead of redelivering it indefinitely. When using retries/requeues, design delays and recovery paths appropriately.

### Race Between Expiration and Delivery

RabbitMQ docs note a **natural race condition**: a message can expire **after the broker writes the delivery to the socket, yet before it reaches consumer code**. Thus:

- The broker guarantees it will not intentionally deliver a message **already expired at delivery evaluation time**.
- Still, a consumer **can receive a message past the deadline by its own clock** due to networking and scheduling.
- The application must check `businessDeadline` / **`expiresAt`** before applying side effects when business deadlines are strict.

Never describe TTL as a service-level guarantee that "no callback ever runs after the deadline" or "business logic never processes late."

## 8. TTL and Business Deadlines Are Not the Same Mechanism

A promotional email is valid only until 18:00 today, whereas the producer/outbox might retry for hours. Merely setting `expiration="60000"` when publishing at 19:00 gives the message a 60-second TTL **even though the email must no longer be sent**.

For this requirement, use:

```json
{
  "eventId": "evt-discount-1001",
  "eventType": "promotion.notify",
  "schemaVersion": 1,
  "expiresAt": "2026-11-28T11:00:00Z",
  "recipientRef": "customer/12345"
}
```

Assume `expiresAt` is the UTC instant matching the contract (18:00 Vietnam time corresponds to 11:00Z on the illustrative date). The application:

1. **Producer:** reads a synchronized clock and calculates remaining time until the deadline. If already expired, marks `EXPIRED_BEFORE_PUBLISH` and **does not publish**.
2. **Publisher:** if still valid, can set per-message TTL ≤ remaining milliseconds, respecting queue/operator policy limits.
3. **Consumer:** checks `expiresAt` **once more** right before executing irreversible business actions.
4. **Retry:** never resets the absolute deadline when republishing the same event.
5. **Reconciliation:** distinguishes events legitimately expired under the business contract from events lost to incidents.

These are **two complementary layers of protection**: TTL helps the broker drop overly stale queued messages; `expiresAt` keeps the system honoring the business deadline across outbox, queue, network, and consumer.

## 9. Do Expired Messages Automatically Go to a Dead-Letter Queue?

**No.** RabbitMQ requires a **dead-letter exchange** configured on the **source queue**. When a message expires and the queue processes it for removal, the broker can republish it to the DLX with a routing key. A DLX is an **exchange**, not a queue; it needs a binding to at least one matching queue to store the message.

```mermaid
flowchart LR
    PUB["Publisher"] --> EX["main.events"]
    EX --> MAIN[("main.work / TTL 5s")]
    MAIN -->|"Message expired"| DLX["main.dlx / direct exchange"]
    DLX -->|"routing key: expired"| DLQ[("main.expired / DLQ")]
    MAIN -.->|"No DLX"| DROP["Discard"]
    DLX -.->|"Wrong binding/target failure"| RISK["Risk of loss during dead-lettering"]
```

### Key Points to Remember

- **TTL expiration is one of several dead-letter reasons**, alongside `basic.reject/basic.nack(requeue=false)`, overflow, and quorum delivery limit.
- **No DLX:** expired messages are removed from the source queue without appearing in any DLQ.
- **DLX exists without target queue:** forwarding may be unroutable and messages can be lost.
- **DLX exchange missing at expiry time:** forwarding can fail; with default at-most-once, messages can be dropped.
- **Messages do not land in a DLQ just because TTL expired**; verify the destination queue actually receives them.
- **Queue TTL (`x-expires`) deletes the whole queue without dead-lettering individual messages inside**.

### Inspecting `x-death`

When RabbitMQ dead-letters a message, it attaches metadata like `x-death` (AMQP 0-9-1) showing the reason:

```text
x-death[0].reason = expired
x-death[0].queue  = main.work
x-death[0].count  = 1
```

The example illustrates common fields; `x-death` is a structured header list that can contain multiple entries and death details per queue/reason. RabbitMQ also sets `x-first-death-*` and `x-last-death-*`. In AMQP 0-9-1, the original `expiration` value can be saved in `original-expiration`; the old TTL property itself is stripped on dead-lettering so the message does not expire again under the same TTL in the target queue.

**Do not read `x-death` as a millisecond-accurate cleanup timer.** It is dead-letter history metadata; combine logs, metrics, and business timestamps for reconciliation.

## 10. Default Dead-Lettering Does Not Guarantee Lossless Forwarding

A common misconception is:

> "Having `x-dead-letter-exchange` guarantees expired messages will be in the DLQ."

That is **incorrect**. Under RabbitMQ's default dead-lettering mechanism, republishing to the DLX typically happens **without internal publisher confirms**. The message may be removed from the source queue before the target confirms durable storage. If the target queue is unavailable, lacks quorum, or has no matching route, dead-lettering has a **data-loss window**.

| Condition | What Can Happen | Action |
| --- | --- | --- |
| DLX does not exist when message expires | Message has no valid exchange to forward to | Provision and test DLX before sending traffic |
| DLX exists but binding is wrong | Message misses intended DLQ | Verify dead-letter routing key and bindings |
| Target DLQ is a quorum queue lacking majority | Target cannot confirm persistence | Monitor quorum health; choose appropriate safety strategy |
| DLQ has length/overflow limits | Target may reject or discard per policy | Check max-length/bytes and load levels |
| Classic source queue uses default dead-lettering | Loss window during unconfirmed republish | Maintain replay/outbox source, alerts, reconciliation |
| Quorum source queue uses valid at-least-once DLX | Source retains dead-letter pending target confirm | Trades resources; duplicates possible at target |

### At-Least-Once Dead-Lettering on Quorum Queues

With a **quorum source queue**, RabbitMQ can support **at-least-once dead-lettering**: an internal dead-letter consumer retains the source message until publishes to target queue(s) are confirmed internally. This is the right option when losing messages during DLX forwarding is unacceptable.

Deployment requirements to verify per RabbitMQ release:

- **Source queue** is a **quorum queue** supporting the feature.
- Valid `dead-letter-exchange` and matching routing key/bindings.
- Policy `dead-letter-strategy=at-least-once`.
- Overflow policy `reject-publish`, not `drop-head`, as required by the mechanism.
- Sufficient resources and permissions; target queues able to confirm messages.
- Monitor pending dead-letter counts, memory, and retries of the internal consumer.

**Lab-reference** policy example, applied after topology is provisioned:

```bash
rabbitmqctl set_policy -p / critical_expiration \
  '^ttl\.critical\.work$' \
  '{"message-ttl":60000,"dead-letter-exchange":"ttl.critical.dlx","dead-letter-routing-key":"expired","dead-letter-strategy":"at-least-once","overflow":"reject-publish"}' \
  --apply-to quorum_queues
```

**Do not apply this blindly to production queues.** Parameters and constraints can differ between releases; verify support and applicability in your environment. If the target cannot accept messages, the source quorum queue may **retain pending dead-lettered messages**, making quota/byte limits an operational concern. Internal retries after uncertain outcomes can create **duplicates in the DLQ**; DLQ/replay consumers still require idempotency.

### Do Not Recklessly Switch At-Least-Once Back to At-Most-Once

If operations currently has pending dead letters in a quorum queue under the at-least-once strategy, switching the policy to at-most-once or applying an incompatible overflow mode can alter how pending messages are retained. Before any change:

1. Snapshot queue settings, pending dead-letter counts, and target health.
2. Verify whether a valid replay/backup source exists.
3. Test the new policy on a lab cluster with the same RabbitMQ version.
4. Set safe resource limits, monitoring, and a rollback plan.

## 11. Message TTL vs. Queue TTL (`x-expires`)

These two settings are often mixed up because both are called TTL:

| Property | **Message TTL** | **Queue TTL** |
| --- | --- | --- |
| Purpose | Limits how long messages stay in the queue | Deletes the queue after a period of non-use |
| Policy key | `message-ttl` | `expires` |
| Queue declaration argument | `x-message-ttl` | `x-expires` |
| Unit | Milliseconds | Milliseconds |
| Value `0` | Has special meaning for message TTL | **Invalid**: queue expires must be positive |
| Evaluation trigger | Message stays in queue for the full lifetime | Queue goes unused for the full lifetime |
| Outcome | Message expires and can dead-letter if DLX exists | **Entire queue is deleted** |
| Dead-letters contained messages | **Yes**, when TTL expires and DLX is configured | **No**: expired queue does not dead-letter contents |
| Appropriate use | Message retention limits, carefully designed delayed retry | Temporary / unused RPC reply queues |

RabbitMQ deems a queue "unused" when it has **no online consumers**, has not been redeclared recently, and has had no `basic.get` during the evaluation window per release rules. After that time, the broker **guarantees the queue will be deleted**, but does not promise deletion right at the threshold second.

```java
Map<String, Object> args = new HashMap<>();
args.put("x-expires", 180_000); // Queue unused for 3 minutes.
channel.queueDeclare(
        "rpc.reply.temporary", false, false, false, args);
```

This example is for temporary queues with a matching lifecycle; do not apply `x-expires` to business queues meant to persist if you don't want them deleted while consumers are offline. A queue with no consumers **is not automatically an empty queue**; if queue TTL deletes the whole queue, remaining messages **are not individually dead-lettered**.

## 12. Changing the TTL of a Queue That Already Holds Data

Suppose queue `billing.notifications` already holds hundreds of thousands of messages. Initially it had no TTL; operations adds a policy:

```bash
rabbitmqctl set_policy -p / billing_ttl \
  '^billing\.notifications$' \
  '{"message-ttl":30000}' \
  --apply-to queues
```

This is a **change that can affect existing backlogged messages**, not just future publications. Entries in the backlog can become expired under the new policy.

**Do not assume the entire backlog will vanish immediately**:

- Entries past the threshold become **ineligible for new delivery**.
- Entries behind unexpired messages may not yet be cleaned up, particularly with varying per-message TTLs.
- Classic queues can process expired entries when they reach the head or upon policy-change notification.
- Quorum queues have their own mechanics; check your version and queue type.
- Queue statistics may continue reflecting expired entries awaiting cleanup.
- With a DLX, the change can trigger a massive **dead-letter wave**, loading the target exchange/queue.

### Checklist Before Changing Production Policies

1. Audit **message samples/backlog age** without exposing sensitive payloads.
2. Estimate how many messages might expire and whether replay is needed if business events must still be processed.
3. Verify DLX, target queue, quorum availability, max-length/overflow, and broker resources.
4. Scope the policy regex narrowly to avoid accidentally hitting critical queues.
5. Prepare a rollback and alerts watching expired/dead-letter rates.
6. Monitor `messages_ready`, `messages_unacknowledged`, and target backlogs over multiple intervals; do not expect instant disappearance.
7. Assess burst load if expired messages are swept en masse.

**Do not use a new TTL policy as a "safe purge" tool.** If the real goal is freeing space by deleting data, obtain business sign-off, a backup/replay plan, change management approval, and understand that TTL cleanup is not a synchronous delete command.

## 13. Per-Message TTL Behind a Long-Lived Message

A frequently misunderstood example:

```text
Queue Q has no consumers, three messages enqueued in order:

M1: enqueued 10:00:00, expiration="600000" (10 minutes)
M2: enqueued 10:00:01, expiration="2000"   (2 seconds)
M3: enqueued 10:00:02, expiration="1000"   (1 second)

At 10:00:05:
  M1 is still valid.
  M2 and M3 are past their deadlines.

This does NOT mean M2/M3 will necessarily
move to the DLQ at 10:00:03.
```

In head-cleanup cases, M2/M3 can stay queued behind M1. Only when M1 is delivered/removed (or the queue processes them under other conditions) can RabbitMQ sweep M2/M3. This is the **head-of-line effect** in expiration.

### How This Affects Using TTL for Retry Delays

If a retry queue contains messages with **different TTLs**, a short-lived message can sit behind a long-lived one. Then it **will not necessarily be dead-lettered when its TTL finishes**. Therefore, a single retry queue mixing different per-message expirations **is not equivalent to a delayed-message scheduler with exact timing guarantees**.

Strategies:

- **Retry buckets**: one fixed TTL per queue (e.g., 10s, 1m, 5m), routing retries by bucket; still subject to operational lag.
- **Version-appropriate delayed retry capability**: on RabbitMQ releases supporting delayed retry on quorum queues, consult release docs and compare safety/resources against DLX cycles.
- **Job store + application scheduler**: durably store `nextAttemptAt` and dispatch when due, ideal when strict business timing is required.
- **Refuse TTL for exact schedules**: if a transaction must execute at a tightly constrained time, use a proper scheduler and consumer deadline checks.

## 14. Retrying via TTL + DLX: Expiration Is Only an Intermediate Step

Common pattern:

```mermaid
flowchart LR
    PUB["Publisher"] --> MAIN_EX["jobs.exchange"]
    MAIN_EX --> MAIN_Q[("jobs.work")]
    MAIN_Q -->|"Consumer hits transient error"| RETRY_EX["jobs.retry.dlx"]
    RETRY_EX --> RETRY_Q[("jobs.retry.10s / message TTL 10s")]
    RETRY_Q -->|"TTL expires"| MAIN_EX
    MAIN_Q -->|"Max attempts exceeded / permanent error"| FAIL_DLX["jobs.failed.dlx"]
    FAIL_DLX --> FAIL_Q[("jobs.failed")]
```

### Example Processing Cycle

1. Message M arrives at `jobs.work`; consumer receives it with manual ACK.
2. External service call fails transiently.
3. Application rejects/nacks without requeue so the source queue dead-letters to `jobs.retry.10s` via DLX (with matching topology configured).
4. In the retry queue, the message waits out its TTL.
5. Once the message expires **and the queue processes it for dead-lettering**, it returns to the main exchange/queue.
6. Consumer receives it again, checking `eventId` and retry count per contract.

**A 10-second TTL is an approximate minimum queue wait**, not a promise that the retry callback starts at `T+10.000s`. Total elapsed time can grow due to enqueueing, cleanup, DLX routing, consumer scheduling, prefetch, resource alarms, and cluster failover.

### Specific Risks

| Risk | How It Appears | Mitigation |
| --- | --- | --- |
| Early retry / hot loop | `basic.nack(requeue=true)` redelivers immediately | Use a bounded delay policy or job scheduler |
| Late retry | TTL expired yet entry not cleaned/dead-lettered yet | Never use TTL as a precision SLA clock |
| Loss during queue hop | DLX target lacks quorum / misrouted | Test target, outbox/replay, suitable at-least-once DLX |
| Duplicate delivery | Lost ACK/confirm, dead-letter retry | Consumer idempotency and stable event ID |
| Dead-letter cycle | Message bounces indefinitely between queues | Clear DLX keys, attempt caps, avoid rejection-free cycles |
| TTL/properties altered on DLX | Message arrives with altered TTL metadata | Rely on `x-death` and business state, not auto-repeating TTL |
| Broken business ordering | V2 sits in retry queue while V3 executes | Version gate / per-aggregate pause when strict order needed |
| TTL too short for load | Messages expire before consumers read them | Capacity planning, backpressure, backlog age alerts |

### RabbitMQ Protects Against Some Dead-Letter Cycles

RabbitMQ detects certain dead-letter cycles lacking rejections and may **drop** messages to avoid infinite loops. Even so, never rely on that mechanism as a retry budget. For critical events, design **max attempts, DLQ/quarantine, retention, and replay paths**.

### Where to Enforce Retry Limits?

You can inspect `x-death`/reason when release structure and semantics fit, or use durable attempt state in a job store. Do not assume every return trip increments the exact same counter identically across all broker versions and queue types. Retry decisions should rely on **event ID, error class, budget, and business deadline**, rather than merely counting callback invocations.

## 15. `expired` Events Differ from `rejected`/`maxlen`/`delivery_limit`

Not every message in a DLQ got there via TTL. There are multiple dead-letter causes:

| `x-death.reason` | Event | What to Investigate |
| --- | --- | --- |
| `expired` | Message TTL in queue elapsed | Queue/publisher TTL, head-of-line, backlog |
| `rejected` | Consumer `basic.reject` or `basic.nack(requeue=false)` | Error handler, poison message, retry policy |
| `maxlen` | Queue exceeded length limit; entry evicted per overflow | `max-length`/bytes, ingress rate, overflow strategy |
| `delivery_limit` | Quorum message exceeded redelivery/attempt limit per release semantics | Poison message, crash loop, delivery count |

If **queue TTL** causes a queue to be deleted, messages inside **are not dead-lettered**; do not expect `reason=expired` records per message merely from `x-expires`.

## 16. Java Client Example: Observing a 1.5-Second Message TTL

The lab program below creates:

- Direct exchange `ttl.lab.input` and source queue `ttl.lab.work`.
- DLX `ttl.lab.dead` and target queue `ttl.lab.expired`.
- Source queue with `x-message-ttl=10000` (10 seconds).
- One message with per-message `expiration="1500"` (1.5 seconds), making the effective TTL **1.5 seconds**.
- No consumer on the source queue; the program polls the dead-letter queue with a bounded loop to observe.

This is a **dedicated vhost demo**, intentionally declaring `x-arguments` to make the mechanics explicit. Production should use policies and topology management rather than changing queue arguments by redeclaration.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;

public final class MessageExpiryLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // In production: TLS, credentials/vhost, and least privilege.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            String inputExchange = "ttl.lab.input";
            String sourceQueue = "ttl.lab.work";
            String deadExchange = "ttl.lab.dead";
            String deadQueue = "ttl.lab.expired";

            channel.exchangeDeclare(
                    inputExchange, BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(
                    deadExchange, BuiltinExchangeType.DIRECT, true);

            channel.queueDeclare(deadQueue, true, false, false, null);
            channel.queueBind(deadQueue, deadExchange, "expired");

            Map<String, Object> queueArgs = new HashMap<>();
            queueArgs.put("x-message-ttl", 10_000);
            queueArgs.put("x-dead-letter-exchange", deadExchange);
            queueArgs.put("x-dead-letter-routing-key", "expired");
            channel.queueDeclare(
                    sourceQueue, true, false, false, queueArgs);
            channel.queueBind(sourceQueue, inputExchange, "work");

            channel.confirmSelect();
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId("expiry-lab-001")
                            .contentType("application/json")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2)
                            .expiration("1500")
                            .build();
            byte[] body = "{\"eventId\":\"expiry-lab-001\"}"
                    .getBytes(StandardCharsets.UTF_8);

            channel.basicPublish(
                    inputExchange, "work", true, properties, body);
            channel.waitForConfirmsOrDie(5_000L);
            System.out.println("Publish confirmed; waiting for expiry");

            boolean found = false;
            for (int attempt = 0; attempt < 30; attempt++) {
                GetResponse response = channel.basicGet(deadQueue, false);
                if (response != null) {
                    Object death = response.getProps().getHeaders()
                            .get("x-death");
                    System.out.println("DLQ body: " + new String(
                            response.getBody(), StandardCharsets.UTF_8));
                    System.out.println("x-death: " + death);
                    channel.basicAck(
                            response.getEnvelope().getDeliveryTag(), false);
                    found = true;
                    break;
                }
                Thread.sleep(200L);
            }
            if (!found) {
                System.out.println(
                        "No DLQ message within observation window; "
                        + "inspect source queue, DLX binding and broker.");
            }
        }
    }
}
```

### What the Program Proves — and What It Does Not

- With an empty source queue and no consumer, the 1.5-second message can expire and move to the DLQ; actual timing depends on broker entry cleanup.
- `waitForConfirmsOrDie` proves the broker confirmed the publish; it **does not** prove the message stayed in the source queue or reached the DLQ.
- If other messages sit in front of the test message, observation can take longer. Use a clean lab vhost/queue for clarity.
- Not finding a message in the DLQ within the observation window does not prove TTL failed; inspect topology, source queue, policies, and logs.
- `basicGet(deadQueue,false)` fetches the message with manual ACK; after printing, the program ACKs to clean up the lab delivery.
- Never run this program against a production queue holding live data; a `basicGet`/ACK on the DLQ can remove investigation data.

### Modifying the Code to Test Two TTLs

Change `expiration("1500")` to `expiration("20000")`. With the queue TTL still at 10,000 ms, the effective TTL becomes **10 seconds**. With `expiration("0")`, the message can only be delivered immediately (if a matching consumer is ready); otherwise it expires. **Do not demand the test finish at the exact calculated instant**: this tests TTL and dead-letter logic, not a real-time scheduler benchmark.

## 17. Spring AMQP: Configuring TTL and Dead-Lettering in Applications

Spring AMQP provides `QueueBuilder`, `DirectExchange`, `BindingBuilder`, and `RabbitTemplate` to declare topologies and send messages. This example uses a distinct **`ttl.spring`** prefix so it does not redeclare the Java lab queues with differing argument sets.

### 17.1. Topology Beans for Learning Environments

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SpringTtlTopology {
    @Bean
    DirectExchange inputExchange() {
        return new DirectExchange("ttl.spring.input", true, false);
    }

    @Bean
    DirectExchange expiryExchange() {
        return new DirectExchange("ttl.spring.dlx", true, false);
    }

    @Bean
    Queue workQueue() {
        return QueueBuilder.durable("ttl.spring.work")
                .ttl(10_000)                       // x-message-ttl, 10s
                .deadLetterExchange("ttl.spring.dlx")
                .deadLetterRoutingKey("expired")
                .build();
    }

    @Bean
    Queue expiredQueue() {
        // No TTL on the DLQ: time is needed for investigation/replay.
        return QueueBuilder.durable("ttl.spring.expired").build();
    }

    @Bean
    Binding workBinding(
            @Qualifier("workQueue") Queue work,
            @Qualifier("inputExchange") DirectExchange input) {
        return BindingBuilder.bind(work).to(input).with("work");
    }

    @Bean
    Binding expiryBinding(
            @Qualifier("expiredQueue") Queue expired,
            @Qualifier("expiryExchange") DirectExchange dlx) {
        return BindingBuilder.bind(expired).to(dlx).with("expired");
    }
}
```

With an appropriate `RabbitAdmin`, the beans can be provisioned on RabbitMQ. **Production should prefer managing TTL/DLX via policy** and avoid arbitrarily altering `x-arguments` on existing queues, since redeclaring with different attributes can return `406 PRECONDITION_FAILED`.

Additionally, the queue type can depend on the **vhost default queue type** and RabbitMQ version. The configuration above targets a lab vhost whose queue type is known; do not assume this yields a quorum queue with at-least-once dead-lettering. If quorum is required, declare/provision the right topology from the start.

### 17.2. Sending a Message with Per-Message `expiration`

```java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SpringExpiryPublisher {
    private final RabbitTemplate rabbitTemplate;

    public SpringExpiryPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishLabEvent(String eventId) {
        String json = "{\"eventId\":\"" + eventId + "\"}";

        rabbitTemplate.convertAndSend(
                "ttl.spring.input",
                "work",
                json.getBytes(StandardCharsets.UTF_8),
                message -> {
                    message.getMessageProperties()
                            .setMessageId(eventId);
                    message.getMessageProperties()
                            .setContentType("application/json");
                    message.getMessageProperties()
                            .setContentEncoding("UTF-8");
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    message.getMessageProperties()
                            .setExpiration("1500");  // 1.5 seconds
                    return message;
                });
    }
}
```

`RabbitTemplate.convertAndSend(...)` sends the message, yet returning from the call does not prove the broker confirmed it or that the message will be successfully dead-lettered. For important events, configure **correlated publisher confirms + returns**, maintain a transactional outbox, and classify `ACK/NACK/RETURNED/UNKNOWN` as covered in the publisher confirms lessons. TTL replaces no part of the publishing reliability pipeline.

### 17.3. Observing the DLQ with a Spring Listener

In the lab, **do not register a consumer on source queue `ttl.spring.work`**, so the message waits long enough to expire.

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ExpiredMessageObserver {

    @RabbitListener(
            queues = "ttl.spring.expired",
            ackMode = "AUTO")
    public void onDeadLetter(Message message) {
        Object history =
                message.getMessageProperties().getHeaders().get("x-death");

        String eventId =
                message.getMessageProperties().getMessageId();

        System.out.println(
                "Observed DLQ message eventId=" + eventId);
        System.out.println("x-death=" + history);

        // Demo: normal return makes the Spring container ACK
        // the DLQ delivery. Production: persist investigation/replay
        // record before ACK; do not swallow exceptions.
    }
}
```

**Spring `ackMode="AUTO"`** differs from AMQP `autoAck=true`: the Spring container typically ACKs **after the listener succeeds**, not immediately when the broker delivers. In production, an observer should not simply log and ACK without durable storage or a retention strategy for dead-letter investigation.

If you want to view the message still sitting in the DLQ via Management UI or `rabbitmqctl`, **leave this listener disabled temporarily**; while active, the DLQ can quickly return to depth 0 as messages are consumed and ACKed.

## 18. How Do Producer Confirms and Consumer Acknowledgements Interact with TTL?

A single message can:

1. Be published by the producer and **confirm-ACKed** by the broker.
2. Sit in the queue until its TTL expires.
3. Be processed for expiry by the queue and **dead-lettered** or discarded.
4. **Never receive a consumer delivery** on the source queue.

There is no contradiction here: publisher confirms and message TTL answer **two different questions**.

| Mechanism | Question It Answers | What It Does Not Answer |
| --- | --- | --- |
| Publisher confirm ACK | Did the broker accept the publish attempt? | Will a consumer process it before deadline? |
| `mandatory` + `basic.return` | Did the publish route to at least one queue per mandatory rules? | Will the message not expire later? |
| Message TTL | Is the message waiting in the queue still eligible for new delivery? | Did the consumer complete side effects? |
| Consumer manual ACK | Has the current delivery been acknowledged by the consumer? | Did the producer confirm all publish attempts? |
| DLX | Does a message removed for TTL/reject/limit have a forwarding route? | Did every target store it safely? |
| Quorum replication | Does the queue replicate and recover via majority? | Are expired messages kept forever? |
| Business deadline | Is the operation still allowed by contract? | Does the broker kill consumer threads? |

### Consumer Processing After Delivery

A consumer receives M with manual ACK before the TTL deadline. Its callback then makes an HTTP call taking 45 seconds, while the queue TTL was only 10 seconds. The broker **does not automatically issue `basic.nack` on the consumer's behalf** just because the queue's TTL clock elapsed during processing. If the callback fails, apply a dedicated ACK/NACK/retry policy; if the broker revokes the consumer due to a consumer acknowledgement timeout, that is **a separate mechanism from TTL**.

### When Should Messages Not Be Allowed to Expire?

Do not put an ultra-short TTL on events requiring **at-least-once business processing with unbounded wait tolerance**. An `OrderCreated` event lost before consumers come online can leave Billing's state permanently incomplete. For critical events:

- Keep the source event in an **outbox/event log** long enough to replay.
- Use durable/quorum queues and control queue limits.
- Set message TTL based on **business retention policy** rather than merely making queue depth look clean.
- Add a DLQ with protection and reconciliation policies.
- If an event truly has a business cutoff, mark it legitimately expired in a separate record instead of confusing it with unrecoverable data loss.

## 19. Practical Observation: Is It Normal for Messages to Remain After TTL?

Yes, it can be normal when cleanup is pending. What needs investigation is not merely total message count, but **per-message lifecycle and effective policies**.

### Useful Metrics and Signals

| Signal | Meaning | Careful Interpretation |
| --- | --- | --- |
| `messages_ready` | Messages reported as ready by the queue | May include expired entries awaiting cleanup in applicable cases |
| `messages_unacknowledged` | Deliveries sent to consumers but not yet ACKed | Do not mistake these for messages waiting on TTL |
| TTL policy / queue arguments | Effective limits on the queue | Also check per-message `expiration` and operator policies |
| DLQ depth | Messages arrived at target queue and not yet consumed | DLQ depth 0 does not prove no expirations occurred |
| Dead-letter rate / reason | Forwarding rate and reasons like `expired` | Depends on enabled metrics and observability tools |
| Queue memory / disk | Broker resources in use | Expired entries may release space slowly if uncleaned |
| Consumer count / delivery rate | Is the queue advancing toward the head? | Zero consumers can delay cleanup of trailing expired entries |
| Quorum health / leader availability | Can the queue process and replicate? | Lack of majority differs from TTL not yet elapsed |
| Publisher returns / confirms | Did the broker accept and route the publish? | Does not say whether the message remains past TTL |

### CLI Commands

```bash
# Inspect queue configuration and statistics in a specific vhost.
rabbitmqctl list_queues -p / \
  name type durable arguments \
  messages_ready messages_unacknowledged consumers

# Policies currently applied to the vhost.
rabbitmqctl list_policies -p /

# Inspect exchanges and bindings to the DLQ.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key

# Node health, disk/memory, and cluster status.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Exact syntax and columns can vary across RabbitMQ releases and account permissions. You can use the Management HTTP API or Prometheus exporter when enabled, but **do not use queue depth figures as proof that business processing completed**.

### How to Safely Verify a Specific Event

Suppose `eventId=evt-1001` has a 5-minute limit:

1. Check the producer outbox: when was the event committed, which publish attempts ran, and what confirms/returns arrived?
2. Check actual queue settings and **vhost**; do not assume a queue has TTL just because its name contains `ttl`.
3. Check whether the source queue has consumers, head-of-line backlog, and its queue type.
4. Check DLQ/observability for `x-death.reason=expired` (if a DLX exists).
5. Reconcile subscriber DB: was the event already processed before expiring?
6. Classify as `PROCESSED`, `EXPIRED_AND_ROUTED_TO_DLQ`, `EXPIRED_AND_DISCARDED`, `PENDING_CLEANUP`, or `UNKNOWN` based on evidence.
7. Replay only if the business contract still permits it and the consumer is idempotent.

Never put `eventId` or sensitive payload bodies into high-cardinality **metrics labels**. Use logs, traces, and DB audits with proper retention and access controls.

## 20. Runbook: "TTL Is 60 Seconds, Yet the Message Is Still There After 2 Minutes"

### Step 1 — Verify You Are Reading the Right Queue

Check vhost, queue name, and queue type. One exchange can fan out to multiple queues, so the copy you see may reside in a queue **with no TTL configured**.

### Step 2 — Inspect Effective TTL

Check the `message-ttl` policy, `x-message-ttl` argument, and message `expiration` if valid evidence is available. All units are **milliseconds**; `"60000"` is 60 seconds, not 60 minutes.

### Step 3 — Measure From Enqueue Time

Do not measure from `createdAt` in the business payload if publishing stalled for 3 minutes in the outbox. Find out when the message copy actually entered the queue.

### Step 4 — Distinguish Ready from Unacked

A message delivered to a consumer with `autoAck=false` may be **unacknowledged**; in that case the issue is consumer callback/ACK behavior, not an uncleaned ready message under TTL.

### Step 5 — Check the Head of Queue

If using per-message TTL with mixed values, expired messages may sit behind still-valid ones. Do not expect all of them to vanish simultaneously from metrics at the deadline.

### Step 6 — Inspect the DLX

If the source queue decreased while the DLQ did not increase, check **DLX existence, bindings, dead-letter routing key, target queue, and quorum availability**. Default dead-lettering has a forwarding loss window; reconcile against the source of truth.

### Step 7 — Check Recent Policy Changes

If TTL was recently changed on a queue with an existing backlog, there may be an expiry wave or uneven cleanup. Monitor across multiple timestamps; never run purge on production to "force" a check.

### Step 8 — Check the Source of Truth

If a mandatory event has no outcome at the subscriber, inspect the outbox/replay source. **An expired message does not automatically mean the business event may be skipped.** Decisions must follow the business contract.

### Step 9 — Make Safe Changes

If TTL is too short relative to p99 queue latency, raise the TTL or consumer capacity **via planned policy changes**, after reviewing security and retention. If the goal is running jobs on schedule, use a dedicated scheduler and store `expiresAt`/`nextAttemptAt` durably.

### Step 10 — Re-Verify

Generate a new lab event ID, log the enqueue timestamp, observe DLQ `x-death`, confirm subscribers skip expired messages, and verify critical events are not lost on failure.

## 21. Quick Explanation Table for Confusing Observations

| Observation | Is RabbitMQ Failing TTL? | Common Cause |
| --- | --- | --- |
| M passed TTL yet queue depth remains high | **Not necessarily** | Expired entry awaiting cleanup behind queue head |
| Source queue empty, DLQ empty | **Inconclusive** | No DLX, wrong routing, DLQ consumed, discarded |
| Consumer receives message after app-clock deadline | **Not necessarily** | Broker sent delivery before deadline; network/scheduling race |
| Consumer processes longer than TTL yet still ACKs | **Does not contradict TTL** | Queue TTL is not a processing timeout |
| Message requeued and immediately expires | **Can be correct** | Requeue preserves original expiry time |
| Queue deleted via `x-expires`, nothing in DLQ | **Expected semantics** | Queue TTL deletes whole queue, does not dead-letter contents |
| Per-message TTL 2s, queue TTL 10s, expires around 2s | **Correct** | Lower TTL wins |
| Message has `expiration="20000"` yet expires in 5s | **Can be correct** | Queue has `x-message-ttl=5000` / operator limit |
| Confirm ACK received, then message expires | **Correct** | Publish confirm does not prevent future TTL |
| DLQ receives multiple copies of same event ID | **Possible under at-least-once** | Retry/republish after unknown outcome; requires dedup |
| TTL=0 yet consumer sometimes receives message | **Expected mechanism** | Can deliver immediately when consumer is ready |
| DLX enabled yet message lost when target lacks quorum | **Can happen** | Default dead-lettering does not wait for target confirm |

## 22. Hands-On Labs

### Lab A — 2-Second Message TTL

1. In a lab vhost, create a source queue and a DLQ connected via a direct DLX.
2. Configure the source queue with `x-message-ttl=2000`.
3. Publish a persistent JSON event with no source consumer attached.
4. Observe the source queue and DLQ after 1s, 2s, 3s, and 5s.
5. Verify `x-death.reason=expired` once the message reaches the DLQ.

**Question:** Does the DLQ entry appear at exactly 2,000 ms after enqueue? Why shouldn't exact timing be promised?

### Lab B — Per-Message TTL Shorter Than Queue TTL

1. Queue with `x-message-ttl=10000`.
2. Publish M1 with `expiration="1500"` and M2 with `expiration="20000"`.
3. Keep no consumer on the source during the observation phase.
4. Compare theoretical deadlines: M1 1.5 seconds; M2 10 seconds.
5. Verify that cleanup timing may not coincide with exact deadlines.

### Lab C — Short-Lived Message Behind Long-Lived Message

1. Create a classic lab queue with no queue-wide TTL.
2. Publish M1 with a 10-minute expiration, then M2 with a 2-second expiration.
3. Do not let any consumer receive M1.
4. Check queue statistics and DLQ after 5 seconds.
5. Next, consume M1 so M2 reaches the head and observe removal/dead-lettering.

**Checkpoint:** expired messages may remain counted in queue statistics until cleaned up.

### Lab D — Changing TTL Policy on a Queue With Backlog

1. Create a lab queue with a few hundred synthetic events and no TTL.
2. Stop consumers; record Ready counts and enqueue timestamps.
3. Add a short TTL policy with a regex **matching only the lab queue**.
4. Observe the queue moving expired entries and generating dead-letter traffic.
5. Analyze differences among logical expiration, cleanup, and DLQ ingress.

Never apply a short TTL policy to a production queue as a test.

### Lab E — TTL Equal to 0

1. On a new lab queue, set message TTL to 0.
2. Publish first with no consumer, then with a consumer already registered.
3. Enable `mandatory=true` and publisher confirms to observe returns/ACKs.
4. Explain why TTL=0 does not turn message expiry into a `basic.return`.
5. Repeat several times to see how behavior depends on immediate deliverability.

### Lab F — Consumer Receives Before TTL, ACKs After TTL

1. Set a 5-second TTL and a manual-ACK consumer with `prefetch=1`.
2. Consumer receives within the first second, simulates 8 seconds of work, then ACKs.
3. Verify TTL **does not abort the processing thread**.
4. In a separate lab, drop the connection before ACK to observe requeue and the original expiry time.
5. Reconcile business effects and idempotency on redelivery.

### Lab G — Missing DLX or Wrong Binding

1. Create a lab source queue with a short TTL, initially **with no DLX configured**.
2. Let a message expire and verify there is no target queue preserving it.
3. Create **another** source queue with a DLX but an incorrect binding.
4. Observe the outcome and RabbitMQ logs.
5. Fix the topology so new messages dead-letter properly.

Do not alter DLX/bindings on production queues holding live data.

### Lab H — Queue TTL vs. Message TTL

1. Create a non-durable classic lab queue `x-expires=3000` containing a message **with no message TTL**.
2. Ensure no consumer, no redeclare, and no `basic.get` during the observation window.
3. Observe the queue deleting itself after the unused period.
4. Verify queue contents **are not dead-lettered** merely from queue expiration.
5. Compare with another queue using `x-message-ttl=3000`.

### Lab I — Retry Delay via TTL and DLX

1. Create `work`, `retry.10s`, and `failed` with clear DLX/bindings.
2. Have the consumer hit a transient error and forward to the retry queue per policy.
3. Measure the elapsed time from entering the retry queue to returning to work.
4. Enforce attempt limits and duplicate protection.
5. Explain why mixing differing TTLs in one retry queue can produce head-of-line effects.

### Lab J — Quorum At-Least-Once Dead-Lettering

1. Use a lab cluster with a quorum source queue and provisioned DLQ target.
2. Enable the at-least-once DLX policy meeting release prerequisites.
3. Make the target temporarily unavailable under approved lab procedures.
4. Monitor source pending dead letters and the target upon recovery.
5. Verify that at-least-once forwarding **does not mean exactly-once**, and target duplicates still need handling.

Never deliberately break quorum in production.

## 23. Self-Check Questions

1. Does a message's TTL in RabbitMQ start when the producer creates the event or when the copy enters the queue?
2. How do "message has expired" and "message has been cleaned up from the queue" differ?
3. Does RabbitMQ guarantee an expired message will still be returned via `basic.get`?
4. Why can an expired message remain in `messages_ready`?
5. When a classic queue uses per-message TTL, what conditions typically trigger cleanup/dead-lettering of expired entries?
6. At what position do quorum queues dead-letter expired messages?
7. If one publish routes to three queues with different TTLs, does the message die in all three simultaneously?
8. What is the effective TTL for `x-message-ttl=5000` and `expiration="2000"`?
9. Why must `expiration` be a numeric string while `x-message-ttl` is an integer?
10. Is message TTL equal to 0 equivalent to a mandatory return?
11. Consumer receives delivery before deadline and processes for 40 seconds: does a 10-second TTL abort the callback?
12. Does requeue reset a message's original expiry timestamp?
13. Why might a consumer receive a message from the socket past the deadline even though the broker does not deliver expired messages?
14. Does publisher confirm ACK guarantee a message will not expire later in the queue?
15. Do TTL-expired messages automatically enter a DLQ when no DLX is configured?
16. When the queue itself is deleted by `x-expires`, are its messages individually dead-lettered?
17. Does default dead-lettering have a message-loss window if the target lacks quorum?
18. How does quorum at-least-once dead-lettering differ from the default mechanism?
19. Why can retrying through one queue with mixed per-message TTLs introduce unpredictable delays?
20. How can you prove whether an expired event was already processed or still has a replay source?
21. Why must lowering a TTL policy on a queue with an existing backlog be treated as a risky change?
22. If an event is already past its business deadline yet only just entered the queue, will message TTL save you automatically?
23. Does `x-death.reason=expired` mean consumer NACK?
24. Why doesn't a DLQ depth of 0 prove no messages ever expired?
25. When should you use an application job scheduler/deadline instead of treating TTL as an exact scheduling tool?

## 24. Official References

- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): per-queue/per-message TTL, value 0, expiration timing, head-of-queue, and queue TTL.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter reasons, routing, `x-death`, forwarding loss risk, and DLX safety.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum replication, at-least-once dead-letter strategy, and source/target constraints.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): message/queue TTL and classic queue characteristics.
- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority): interaction between message priorities and expired message cleanup by queue type.
- [RabbitMQ — Queue Length](https://www.rabbitmq.com/docs/maxlength): overflow and capacity limits, distinct from TTL.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): independence among publisher confirms, consumer ACK/NACK, and TTL.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publishing messages, message properties, and callbacks.
- [Spring AMQP — RabbitListener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): consumer containers, ACK modes, and delivery handling.

## 25. Key Takeaways

**Messages expired under TTL are no longer eligible for new RabbitMQ consumer deliveries, yet they are not guaranteed to be physically cleaned up or dead-lettered at the exact deadline millisecond.** RabbitMQ tries to remove expired messages promptly, though cleanup timing can depend on queue position (especially **head-of-queue**), queue type, policy changes, and broker state. Expired entries awaiting cleanup can still occupy resources and count in queue statistics.

**Per-queue `message-ttl` and per-message `expiration` take the smaller value; each queue evaluates TTL independently.** Deliveries sent before the deadline are not aborted while the consumer processes them; requeues preserve the original expiry time. TTL does not replace business deadlines, consumer acknowledgement timeouts, or an exact scheduler.

**When a message expires, it reaches a DLQ only if the source queue has a DLX and valid routing/target.** Default dead-lettering can drop messages; quorum at-least-once dead-lettering reduces that risk under supported prerequisites but can still produce duplicates. **Queue TTL `x-expires` deletes the whole unused queue and does not dead-letter messages inside**, unlike message TTL. To guarantee work is not lost, combine publisher confirms, replay/outbox sources, safe DLXs, idempotent consumers, load limits, monitoring, and reconciliation with business systems — never just a TTL number.
