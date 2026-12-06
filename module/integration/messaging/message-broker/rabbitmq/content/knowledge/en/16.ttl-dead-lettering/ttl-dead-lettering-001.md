# Queue-Level and Per-Message TTL in RabbitMQ

## 1. The Practical Problem: Is a Message That Arrives Too Late Still Valuable?

Suppose an e-commerce system publishes a `ReserveInventory` event via RabbitMQ. During database maintenance, the queue accumulates thousands of messages. Thirty minutes later, the consumer comes back online. Inventory reservation commands that were only valid for **two minutes** can now cause wrong side effects: reserving stock for a canceled order, sending an expired OTP, or triggering a notification that is no longer relevant.

RabbitMQ provides a **message time-to-live (TTL)** mechanism to limit how long a message is retained in a queue before expiring. There are two main ways to set it:

- **Queue-level message TTL:** applies a single expiration limit to all messages in the queue, via the `message-ttl` policy or the `x-message-ttl` declaration argument.
- **Per-message TTL:** the publisher sets the AMQP `expiration` property on individual messages, expressed in milliseconds as a **decimal numeric string**.

If both are in effect, RabbitMQ applies the **smaller TTL value**. When a message expires before delivery, it is no longer delivered as a valid message; the broker discards it or **dead-letters** it if the queue has a dead-letter exchange (DLX) and matching routing.

However, TTL is **not a precision timer for the entire business workflow**, does not replace business deadline checks, does not force a consumer currently processing a message to stop, and does not guarantee that the dead-lettered message will appear at the exact millisecond of expiration.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `x-message-ttl`, the `message-ttl` policy, the message property `expiration`, and queue expiration `x-expires`.
2. Explain how TTL is evaluated **per queue** and what happens when a single publish is routed to multiple queues.
3. Apply the rule that takes the shorter TTL when queue TTL and per-message TTL coexist.
4. Understand why an expired message may still temporarily occupy resources before being removed or dead-lettered, especially with per-message TTL.
5. Declare topologies, publish, and observe message TTL using **Java RabbitMQ Client** and **Spring AMQP**.
6. Design retry/DLQ flows, publisher confirms, acknowledgements, monitoring, and safe business deadline handling.

This lesson belongs to the **TTL and dead lettering** chapter of the RabbitMQ module: the concepts of exchange, queue, binding, routing, Java/Spring AMQP, quorum queues, consumer acknowledgements, and broker operations are applied to a specific topic.

## 2. Where Does TTL Sit on the Message Path?

```mermaid
flowchart LR
    P["Publisher<br/>may set expiration"] --> X{"Exchange<br/>routing key/binding"}
    X --> Q1[("orders.notifications.q<br/>message-ttl = 5 s")]
    X --> Q2[("orders.audit.q<br/>message-ttl = 60 s")]
    Q1 -->|"not yet expired"| C1["Notification consumer"]
    Q2 -->|"not yet expired"| C2["Audit consumer"]
    Q1 -.->|"expired"| DLX{"Dead-letter exchange"}
    DLX -.-> DQ[("Expired/parking queue")]
```

**Key point:** a single `basic.publish` can be routed by an exchange to **multiple queues**, and each queue evaluates the TTL of its message copy within **that queue's scope**.

For example, publishing event `evt-101` to `orders.events`:

- The notification queue has a 5-second TTL and no consumer for 7 seconds → the copy in that queue can expire and be discarded/dead-lettered.
- The audit queue has a 60-second TTL → the copy in the audit queue can still remain valid.
- The expiration of the copy in the notification queue **does not pull the copy in the audit queue along with it**.
- One queue having a DLX while the other does not → post-expiration handling also differs.

### 2.1. "Expired" Means Ineligible for Further Delivery, Not a Processing Confirmation

RabbitMQ does not deliver a message **already considered expired in the queue** to a consumer via `basic.deliver` or return it via `basic.get`. However, there is a timing boundary:

1. The broker delivers the message **before the TTL expiration point**.
2. The consumer starts processing afterward or is still processing when the actual business deadline has passed.
3. Queue TTL **does not automatically retract an already-delivered message**, does not roll back a database transaction, and does not automatically send `basic.nack` on behalf of the application.

Therefore, for commands with real deadlines, the consumer should check the **business deadline issued by an authoritative source** before committing side effects, even when the broker already applies message TTL.

### 2.2. Timestamps That Must Be Distinguished

```text
T0   Producer creates the event in the database/outbox
T1   Producer calls basic.publish
T2   RabbitMQ receives and routes the message copy into the queue
T3   Broker delivers the delivery to the consumer
T4   Consumer commits the business operation
T5   Consumer sends acknowledgement
```

Message TTL limits **the time a message is kept in the queue** awaiting delivery; it is not by default `T0 + TTL` or `T1 + TTL` across the entire system. If the outbox holds a message for 10 minutes before the publisher actually sends it, a 30-second TTL **does not automatically restore** a 30-second deadline measured from when the business event was created.

| Layer | Mechanism | What does it solve? |
|---|---|---|
| Producer/outbox | `expiresAt`/business deadline | Determines whether the event is still valid **from business creation** |
| RabbitMQ queue | `message-ttl`/`x-message-ttl` | Limits how long messages are kept **in that queue** |
| AMQP message | `expiration` | Publisher requests a specific lifetime for a **message** |
| Consumer | Deadline and business state checks | Prevents expired side effects, even when delivery is valid at the broker |
| Dead-letter workflow | DLX/DLQ/parking and monitoring | Investigates or handles messages removed due to TTL |

## 3. Queue-Level Message TTL: Applied to Every Message in a Queue

### 3.1. Setting with `x-message-ttl` at Declaration Time

Java RabbitMQ Client snippet:

```java
import java.util.Map;

channel.queueDeclare(
    "lab.ttl.orders.q",
    true,    // durable queue
    false,   // not exclusive
    false,   // not auto-delete
    Map.of("x-message-ttl", 30_000)
);
```

Here `30_000` is **30,000 milliseconds = 30 seconds**. The `x-message-ttl` value is a non-negative integer, not a string `"30s"`. The broker evaluates messages waiting in this queue against the configured limit.

If you declare an **existing** queue with a different set of arguments, RabbitMQ may return `PRECONDITION_FAILED` and close the channel due to queue property inequivalence. Do not try to change a hardcoded `x-message-ttl` value by redeclaring the old queue name with a new number; manage TTL via a **policy** when changes are needed on a live queue.

### 3.2. Setting via Policy: Suitable for Operations and Runtime Changes

RabbitMQ recommends using **policies** for properties that need operational tuning, because policies can be updated without modifying queue declaration code. Example using RabbitMQ CLI in a shell environment that supports the following quoting:

```bash
rabbitmqctl set_policy LAB_TTL '^lab[.]ttl[.]policy[.]' \
  '{"message-ttl":30000}' --apply-to queues
```

The command uses a narrow regex `^lab[.]ttl[.]policy[.]` to avoid accidentally changing the TTL of every queue in the vhost. In the Management UI, you can go to **Admin → Policies**, create a policy applied to queues, with the matching pattern and definition key **`message-ttl`** set to `30000`. The command must specify the right vhost if not using the default vhost, and be executed by an account with policy configuration permissions.

| Setting Method | Key Name | Value Type | Who Usually Manages It? |
|---|---|---|---|
| Queue declaration | `x-message-ttl` | Integer milliseconds | Application/provisioning at declaration time |
| User policy | `message-ttl` | Integer milliseconds | Operations/admin |
| Operator policy | `message-ttl` | Integer milliseconds | Platform/cluster operator |

When TTL is declared by multiple sources, check the **effective value** according to the policy/queue arguments and operator-policy rules of the RabbitMQ version in use; do not treat a single key in source code as the sole source of truth. When queue-level message TTL coexists with `expiration`, the effective limit is the **shorter** of the relevant message limits.

### 3.3. Example Impact When a Queue Already Holds Messages

Suppose:

```text
08:00:00   10,000 messages are already in the queue
08:01:00   Operator applies policy message-ttl = 10,000 ms
08:01:03   Ready count may not drop immediately
08:01:10+  Broker discards/forwards to DLX according to expiry inspection mechanics
```

This is a **qualitative illustration**, not a schedule guaranteed by the broker. When a policy is applied **retroactively** to a queue with existing messages, RabbitMQ has caveats regarding when expired messages are cleaned up. In particular, if a message has not reached the **head of the queue**, the reported message count may stay elevated for a period of time. Do not use a TTL policy as an "instant queue purge" without evaluating the impact on DLX, memory/disk, and replay.

### 3.4. Does Queue-Level TTL Apply Once Across All Routes?

No. If `orders.events` routes to `notifications.q` (5-second TTL) and `audit.q` (1-day TTL), a message can expire in notifications while still remaining in audit. If the publisher also sets `expiration="10000"` (10 seconds), the notification queue is capped at 5 seconds, whereas audit is capped at 10 seconds by the per-message TTL mechanism.

**Note:** durable queues, `deliveryMode=2` messages, and quorum replication do not disable TTL. Durable messages can still **expire and be dead-lettered/discarded as configured**.

## 4. Per-Message TTL: The `expiration` Property Set by the Publisher

### 4.1. The Correct Data Type Is a Millisecond Numeric String

In the Java Client (`com.rabbitmq.client.AMQP.BasicProperties`):

```java
import com.rabbitmq.client.AMQP;
import java.nio.charset.StandardCharsets;

AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
    .messageId("evt-otp-2001")
    .contentType("application/json")
    .deliveryMode(2)
    .expiration("15000") // 15,000 ms = 15 seconds
    .build();

channel.basicPublish(
    "lab.ttl.events.x",
    "otp.created",
    true, // mandatory: request return if there is no destination queue
    props,
    "{\"otpId\":\"otp-2001\"}".getBytes(StandardCharsets.UTF_8)
);
```

**Do not use** `.expiration("15s")`, `.expiration("2026-12-01T00:00:00Z")`, `.expiration("-100")`, or an epoch timestamp: RabbitMQ requires a **string representing a non-negative integer number of milliseconds**, not an absolute expiration date.

If the application receives TTL from a request, validate/bound it before constructing the property. For example:

```java
static String toExpiration(long ttlMillis) {
    long maxBusinessTtlMs = 15 * 60 * 1000L;
    if (ttlMillis < 0 || ttlMillis > maxBusinessTtlMs) {
        throw new IllegalArgumentException("TTL out of bounds");
    }
    return Long.toString(ttlMillis);
}
```

Do not trust a client-supplied TTL if the server enforces SLAs, retry limits, or security policies. The producer should decide the limit based on the **event type** and business deadline.

### 4.2. When Is Per-Message TTL Appropriate?

Suppose a shared queue receives multiple message types:

| Event | Desired TTL at Queue | Reason |
|---|---:|---|
| `OtpIssued` | 30 seconds | Old OTPs should not reach the user |
| `TemporaryOfferCreated` | 2 minutes | Promotional pricing may change |
| `InvalidateCache` | 10 seconds | An overly stale invalidation may lose meaning |
| `OrderCreated` for ledger recording | Do not set an overly short TTL | Auditable event, should not be dropped |

The numbers above are **hypothetical learning examples**, not recommendations for direct production use. In many cases, an OTP must also have its `expiresAt` checked at the verification service, even if the message is still delivered by the broker.

### 4.3. A Single Per-Message TTL Crossing Multiple Queues

The publisher sets `expiration="12000"`. A fanout exchange routes to two queues:

```text
queue A: no queue-level message-ttl → message TTL: 12,000 ms
queue B: message-ttl = 4,000 ms     → effective TTL: 4,000 ms
```

The two message copies may expire at different times due to **residence time in each queue**, queue policies, and routing/processing latency. There is no independent timer on the publisher that automatically deletes all copies of the same event across the broker.

### 4.4. Per-Message Expiration Is Not an Arbitrary RabbitMQ Header

In AMQP 0-9-1, `expiration` is a **message property**, not `headers.put("expiration", "15000")`. The broker does not automatically interpret a custom header such as `expiresAt` or `ttlSeconds` as a protocol TTL, unless a separate application/plugin handles it.

Distinguish between:

```java
// CORRECT: AMQP BasicProperties.expiration
new AMQP.BasicProperties.Builder()
    .expiration("15000")
    .build();

// DIFFERENT: business header, just metadata unless handled separately
new AMQP.BasicProperties.Builder()
    .headers(java.util.Map.of("businessDeadline", "2026-12-01T00:00Z"))
    .build();
```

**Queue-level TTL** and **per-message TTL** can be applied independently or together. Never replace the broker TTL mechanism with a custom header and expect RabbitMQ to expire messages automatically.

## 5. When Both Are Set: The Shorter Limit Wins

According to RabbitMQ, when per-queue message TTL and per-message `expiration` both apply, the broker chooses the **smaller limit** to determine how long a message can stay in the queue:

\[
TTL_{\text{effective}} = \min(TTL_{\text{queue}}, TTL_{\text{message}}).
\]

If one side **does not set a TTL**, the effective limit depends on the other side; if neither sets one, there is no message TTL limit from these two mechanisms (though the message can still be removed by other queue policies).

| Queue-level `x-message-ttl` | Per-message `expiration` | Effective TTL | Interpretation |
|---:|---:|---:|---|
| 30,000 ms | Not set | 30,000 ms | Queue decides |
| Not set | `"10000"` | 10,000 ms | Message decides |
| 30,000 ms | `"10000"` | **10,000 ms** | Per-message is shorter |
| 10,000 ms | `"30000"` | **10,000 ms** | Queue-level is shorter |
| 0 ms | `"30000"` | **0 ms** | Expires immediately upon reaching the queue if not delivered immediately |
| 30,000 ms | `"0"` | **0 ms** | Immediate message limit |
| Not set | Not set | Not set | Governed by other mechanisms: consumer, other TTL, max length, etc. |

**TTL = 0** does not mean "unlimited": it means the message expires upon entering the queue unless it can be delivered immediately to a consumer; it is not a `basic.return` to the publisher. If the queue has a valid DLX, the message may be dead-lettered.

### 5.1. A Timing Calculation Exercise

```text
Queue Q has message-ttl = 20,000 ms
Message A has expiration = "6000"
Message B has no expiration
Message C has expiration = "50000"
```

For copies arriving at the queue at `t=0` and not picked up by a consumer beforehand:

- A has an effective TTL of **6 seconds**.
- B has an effective TTL of **20 seconds**.
- C has an effective TTL of **20 seconds**, not 50 seconds.

These numbers are **thresholds after which messages are no longer eligible for delivery**, not an exact schedule of when counters drop or when the DLQ receives the messages. If A sits behind an unexpired message at the head of the queue, the broker may not discard A right at 6,000 ms in some situations.

### 5.2. Time in Queue Is Not Processing Time

Suppose the TTL is 8 seconds and the broker delivers the message to a consumer after 7.9 seconds. The consumer takes 10 seconds to run a DB transaction, then ACKs. Exceeding 8 seconds **after the broker has already delivered the message** does not automatically turn the delivery into a dead letter or cancel the consumer's transaction.

If the business requirement states "the command must complete within 8 seconds of creation," you need a **business deadline** checked at commit time or before external side effects, along with controlled cancellation/reconciliation. Message TTL alone is not enough to guarantee an end-to-end SLA.

## 6. When Does a Message Expire, and When Does It Actually Leave the Queue?

This is the biggest source of confusion when using message TTL: **the moment a message is no longer eligible for delivery** and **the moment the broker cleans it up from the queue / forwards it via DLX** do not necessarily coincide.

### 6.1. The Rule: "Expired Means Not Delivered"

RabbitMQ guarantees that a message whose TTL has expired is not returned as a newly deliverable message via `basic.deliver` or `basic.get`. The broker attempts to clean up messages near expiration; however, expiry check delays, queue state, and storage structure can cause **resource cleanup and dead-lettering** to occur later.

For example:

```text
12:00:00.000  Message P enters the queue with TTL 2,000 ms
12:00:02.000  P reaches the end of its allowable queue wait time
12:00:02.xxx  Broker may clean up P / publish to DLX, depending on queue state
```

Do not build a scheduler that expects an `expired-event` to appear at `12:00:02.000` sharp merely by setting TTL.

### 6.2. Head-of-Line Blocking with Per-Message TTL

Consider a queue **with no consumer**, receiving in order:

```text
Head of queue
    │
    ├── A: expiration = "60000"  (60 seconds)
    ├── B: expiration = "1000"   (1 second)
    └── C: expiration = "2000"   (2 seconds)
Tail of queue
```

After 3 seconds:

- **B and C have exceeded their TTL** and are no longer valid for delivery.
- **A has not yet expired** and remains at the head of the queue.
- Under how classic/quorum queues evaluate expiry/dead-lettering, B and C may **not yet be removed or dead-lettered**, because they are still behind A.
- Expired messages behind the head may still contribute to **queue depth / resource usage** until the queue advances to them.

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant Q as Queue
    participant D as Dead-letter queue
    P->>Q: A, TTL=60s
    P->>Q: B, TTL=1s
    P->>Q: C, TTL=2s
    Note over Q: After 3s: B,C expired but A is still at head
    Note over Q: B,C may remain in queue statistics
    Q->>D: B,C when broker processes expiry/dead-letter
```

**This is crucial for retry delays built with per-message TTL:** if you place a message with a 60-second delay **ahead of** a message with a 1-second delay in the same retry queue, the second message may **not be released right after 1 second**. That is a limitation of per-message TTL when used as a delay scheduler on a FIFO queue.

### 6.3. Classic vs. Quorum Differences and Retroactive Policies

According to RabbitMQ documentation:

- For **quorum queues**, expired messages are dead-lettered when they **reach the head of the queue**.
- For **classic queues**, dead-lettering of expired messages occurs in certain situations, including when messages **reach the head of the queue** or when the queue is notified of a relevant policy change.
- When TTL is applied **retroactively** to a queue that already has messages, discarding expired copies can be delayed and depends on inspection events in the queue.

Therefore, do not infer from `messages_ready` or DLQ depth at a single instant that "the broker does not know the message TTL has expired yet." Observe trends, queue type, policies, and dead-letter reasons. If the urgent goal is **reclaiming disk/memory**, you need a dedicated queue cleanup/retention runbook rather than expecting per-message TTL to act as an instant reclaim tool.

### 6.4. TTL When a Message Is Requeued After a Consumer Error

Suppose the broker delivers a message before it expires; the consumer has not ACKed yet and the channel closes. The message can be requeued/redelivered. RabbitMQ **preserves the message's original expiration timestamp when requeued**, rather than automatically granting a fresh full TTL as if it were just published.

```text
t=0 s:  message enters queue, TTL=10 s
t=6 s:  broker delivers to consumer, Unacked
t=8 s:  connection drops, message may be requeued
t=10 s: TTL threshold measured from original queue entry
```

Do not interpret `requeue` as "receiving a new 10-second TTL." Likewise, a message **delivered before expiry** does not have its processing canceled by RabbitMQ while the consumer holds it; the application remains responsible for transactions/ACKs. To enforce strict deadlines, the consumer must check the **business `expiresAt`** and business state during processing/retry.

### 6.5. Race Between Expiry and Delivery

A message may be written by the broker to the consumer's socket **just before** it expires; by the time the callback actually receives and processes it, wall-clock time has passed the threshold. This does not mean RabbitMQ violated TTL: the delivery decision could have happened before the deadline.

**Practical rule:** TTL helps the broker avoid storing and delivering overly stale messages in the queue; to guarantee "do not perform an action after the deadline," add an **application-level deadline guard**, typically within the same transaction/state machine that protects the side effect.

## 7. Distinguishing Message TTL from Queue Expiration `x-expires`

The phrase "queue TTL" in docs/conversations is easily misunderstood. There are **two completely different things**:

| Property | `x-message-ttl` / policy `message-ttl` | `x-expires` / policy `expires` |
|---|---|---|
| What expires | **Messages in the queue** | **The queue itself** |
| Meaning | How long a message is kept at most before discard/dead-letter | How long a queue can exist when **unused** |
| Unit | Milliseconds | Milliseconds |
| Value `0` | Allowed: message expires on queue arrival if not immediately deliverable | **Invalid**: queue expiration requires a positive integer |
| On expiration | Message is discarded or dead-lettered if DLX is valid | Queue is **deleted**; its messages are not automatically dead-lettered upon queue deletion |
| Practical use | Work queues, notifications, contract-based timeout/retry | Temporary queues for reply/RPC or short lifecycles |
| Note | Can differ across each queue receiving a copy | Queue counts as used when an online consumer exists; other operations also renew the idle period |

### 7.1. Example of `x-expires` for Comparison Only

```java
channel.queueDeclare(
    "lab.rpc.temporary.reply.q",
    false, false, false,
    java.util.Map.of("x-expires", 1_800_000) // 30 minutes unused
);
```

The queue can be deleted after a period of non-use: e.g., no consumers, not recently redeclared, and no `basic.get` renewing the lease per RabbitMQ semantics. Deleting the queue **does not dead-letter all messages** currently inside it.

Do not use `x-expires` as a way to say "each message only lives 30 minutes"; for that, use `x-message-ttl` or the `message-ttl` policy.

### 7.2. Auto-Delete, Exclusive, and Expiration Are Also Different

- `autoDelete=true`: the queue can be deleted when the **last consumer** unsubscribes after the queue has had at least one consumer, per broker semantics.
- `exclusive=true`: the queue is bound to the owning connection and has its own lifecycle.
- `x-expires`: the queue is deleted because it went unused long enough.
- `x-message-ttl`: **the queue stays intact**; only expired messages are discarded/dead-lettered.

These mechanisms can coexist, yet they solve **different lifecycle problems**. The chapter name `ttl-dead-lettering` should not lead learners to assume queue deletion and message dead-lettering are the same operation.

## 8. Message TTL and Dead-Letter Exchange (DLX)

### 8.1. Where Do Expired Messages Go?

If a message expires in a queue, RabbitMQ **removes the message from that queue**. If the queue is configured with a valid DLX and the message has a routing path to a dead-letter target, the broker can **republish** the message to this exchange:

```mermaid
flowchart TD
    P["Publisher"] --> X{"Business exchange"}
    X -->|"valid routing key"| Q[("Main queue<br/>effective TTL")]
    Q -->|"message still valid"| C["Consumer"]
    Q -->|"message expired"| D{"Valid DLX configured?"}
    D -->|Yes| DX{"Dead-letter exchange"}
    DX -->|"dead-letter-routing-key / binding"| DLQ[("Expired / parking queue")]
    D -->|No| DROP["Message discarded"]
    DX -->|"no target route"| DROP
```

**A DLX is not a queue.** It is a normal exchange (direct, topic, fanout, etc.) used to route dead-lettered messages to bound queues. A message can be lost if the DLX does not exist, no binding matches, or the destination is unavailable; the reliability of the dead-letter path depends on queue type and configuration.

### 8.2. Configuration via Policy Is Preferred in Production

Two commonly used policy keys:

```json
{
  "dead-letter-exchange": "orders.dead.x",
  "dead-letter-routing-key": "expired"
}
```

In Java Client, you can declare them directly with optional arguments for a **lab**:

```java
channel.queueDeclare(
    "lab.ttl.orders.q",
    true, false, false,
    java.util.Map.of(
        "x-message-ttl", 10_000,
        "x-dead-letter-exchange", "lab.ttl.dead.x",
        "x-dead-letter-routing-key", "expired"
    )
);
```

**Production should prefer policies** over hardcoded queue arguments for attributes that require operational changes. When both queue arguments and a policy define a DLX, queue declaration arguments can take precedence over the policy. You must manage `configure` permission on the queue, `read` on the source queue, and `write` on the corresponding DLX; the broker checks permissions per its rules when the queue is declared.

### 8.3. `x-death`: Explaining the `expired` Reason

When RabbitMQ dead-letters an AMQP 0-9-1 message, the broker updates the `x-death` history header with fields such as:

| History Field | Meaning |
|---|---|
| `queue` | The queue the message left |
| `reason` | `expired`, `rejected`, `maxlen`, or `delivery_limit` depending on the cause |
| `count` | Number of dead-letter occurrences for the corresponding queue/reason pair |
| `time` | First recorded timestamp per AMQP 0-9-1 semantics |
| `exchange`, `routing-keys` | Exchange and routing keys involved in the dead-lettering |
| `original-expiration` | Original `expiration` value of the message, if any |

Illustrative metadata example:

```text
messageId = evt-otp-2001
x-death[0].queue = lab.ttl.orders.q
x-death[0].reason = expired
x-death[0].count = 1
x-death[0].original-expiration = "15000"  (if present)
```

Entries in `x-death` can be compacted per queue/reason pair to prevent the header from growing unboundedly; do not assume each dead-lettering creates an extra separate array element. AMQP 1.0 has a different metadata representation, so this `x-death` example applies to **AMQP 0-9-1**.

**Distinguishing TTL from consumer rejection:** if a consumer explicitly calls

```java
channel.basicNack(deliveryTag, false, false);
```

the message can be dead-lettered with `reason=rejected`, **not** `expired`. Only when the broker removes a message due to queue/message TTL is `reason=expired` the corresponding signal. Both cases can land in the **same DLQ**, so you must inspect `x-death.reason` instead of concluding "TTL is too short" just because a message appeared in the DLQ.

### 8.4. Why Might `expiration` Disappear After Dead-Lettering?

RabbitMQ **strips the original TTL property from the message when dead-lettering** to avoid having the message immediately expire again upon entering the target queue **just because of the previous TTL**. The original per-message TTL value can be recorded in `x-death.original-expiration`.

This has two consequences:

1. A message that expired in the source queue can sit in the DLQ **without its own message TTL**, allowing operators to investigate.
2. If you need a TTL on the **DLQ**, configure a separate TTL/retention for the DLQ and understand the consequences of it expiring a second time.

Do not rely on `expiration` still present on a message in the DLQ to decide whether TTL was previously applied; inspect `x-death` and the source queue's policies.

### 8.5. Does a DLX Need Its Own Safety Mechanisms?

**Yes.** Dead-lettering is a form of **broker-performed republishing** and can also fail. With default settings in some queue types/versions, at-most-once dead-lettering can lose messages when the target is unavailable. Quorum queues support **at-least-once dead-lettering** using internal publisher confirms when properly configured.

Do not claim "simply having `x-dead-letter-exchange` guarantees every expired message is durably stored in the DLQ." You must verify that the target DLX exists, vhost/bindings are correct, the target queue has durability/replication, permissions are in place, and dead-letter strategy, capacity policies, and metrics are configured.

### 8.6. A Warning About Creating DLX Loops

If a queue expires a message and the DLX routes it **back to the original queue** without a stopping condition, it can create a resource-consuming cycle. RabbitMQ has mechanisms to detect dead-letter cycles and may drop messages in certain cases to avoid infinite loops.

For retries, you must design a **maximum attempt count, backoff, and terminal DLQ**; do not treat DLX + TTL as a complete retry workflow, and do not equate `expired` messages with messages that failed consumer processing.

## 9. Java Client Lab: Queue TTL, Per-Message TTL, and the Shorter Limit

The following program uses **Java 17+** and `com.rabbitmq:amqp-client` (5.x API). It creates an **isolated topology with a random suffix**, consisting of three source queues and one DLQ. The publisher then sends four messages, waits for them to expire, and reads them back in the DLQ to inspect `x-death`.

### 9.1. Verifiable Topology

```text
lab.ttl.events.x.<id>      direct exchange
  ├── key=queue.only   → lab.ttl.queue.q.<id>
  │                      x-message-ttl = 2500 ms
  ├── key=message.only → lab.ttl.permsg.q.<id>
  │                      no queue-level message TTL set
  └── key=combined     → lab.ttl.both.q.<id>
                         x-message-ttl = 4500 ms

Each source queue:
  x-dead-letter-exchange    = lab.ttl.dead.x.<id>
  x-dead-letter-routing-key = expired

lab.ttl.dead.x.<id> (direct)
  └── key=expired      → lab.ttl.expired.q.<id> (no TTL set)
```

Four messages:

| ID | Source | Message expiration | Queue TTL | Effective TTL |
|---|---|---|---|---|
| `QUEUE_ONLY` | `queue.only` | None | 2,500 ms | 2,500 ms |
| `PER_MESSAGE` | `message.only` | `"1200"` | None | 1,200 ms |
| `BOTH_SHORT` | `combined` | `"1500"` | 4,500 ms | 1,500 ms |
| `BOTH_LONG` | `combined` | `"9000"` | 4,500 ms | 4,500 ms |

**There is no consumer on the source queues.** If a consumer receives and ACKs them before expiration, they will not necessarily move to the DLQ, defeating the test.

### 9.2. Complete Java Code

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class QueueAndMessageTtlLab {

    static void publish(
        Channel channel,
        String exchange,
        String routingKey,
        String eventId,
        Long messageTtlMillis
    ) throws Exception {
        AMQP.BasicProperties.Builder builder =
            new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("text/plain")
                .deliveryMode(2);

        // Only add expiration when the publisher wants a per-message TTL.
        if (messageTtlMillis != null) {
            if (messageTtlMillis < 0) {
                throw new IllegalArgumentException("TTL must be >= 0");
            }
            builder.expiration(Long.toString(messageTtlMillis));
        }

        channel.basicPublish(
            exchange, routingKey,
            true, // mandatory; do not confuse return with expired
            builder.build(),
            eventId.getBytes(StandardCharsets.UTF_8)
        );
        // Confirms the broker processed the publish; DOES NOT wait for TTL or consumer.
        channel.waitForConfirmsOrDie(5_000);
        System.out.printf(
            "PUBLISHED %s, key=%s, messageTtl=%s%n",
            eventId, routingKey, messageTtlMillis
        );
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_URI");
        }

        String suffix = UUID.randomUUID()
            .toString().substring(0, 8);
        String exchange = "lab.ttl.events.x." + suffix;
        String deadExchange = "lab.ttl.dead.x." + suffix;
        String queueOnly = "lab.ttl.queue.q." + suffix;
        String perMessage = "lab.ttl.permsg.q." + suffix;
        String both = "lab.ttl.both.q." + suffix;
        String expiredQueue = "lab.ttl.expired.q." + suffix;

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);
        AtomicInteger unroutable = new AtomicInteger();

        try (Connection connection =
                 factory.newConnection("ttl-lab-" + suffix);
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                exchange, BuiltinExchangeType.DIRECT, true
            );
            channel.exchangeDeclare(
                deadExchange, BuiltinExchangeType.DIRECT, true
            );

            // Source queue 1: queue-level TTL only.
            channel.queueDeclare(
                queueOnly, true, false, false,
                Map.of(
                    "x-message-ttl", 2_500,
                    "x-dead-letter-exchange", deadExchange,
                    "x-dead-letter-routing-key", "expired"
                )
            );

            // Source queue 2: per-message TTL set by publisher only.
            channel.queueDeclare(
                perMessage, true, false, false,
                Map.of(
                    "x-dead-letter-exchange", deadExchange,
                    "x-dead-letter-routing-key", "expired"
                )
            );

            // Source queue 3: queue TTL + per-message TTL.
            channel.queueDeclare(
                both, true, false, false,
                Map.of(
                    "x-message-ttl", 4_500,
                    "x-dead-letter-exchange", deadExchange,
                    "x-dead-letter-routing-key", "expired"
                )
            );

            // Dead-letter queue without TTL to preserve lab evidence.
            channel.queueDeclare(
                expiredQueue, true, false, false, null
            );
            channel.queueBind(
                queueOnly, exchange, "queue.only"
            );
            channel.queueBind(
                perMessage, exchange, "message.only"
            );
            channel.queueBind(
                both, exchange, "combined"
            );
            channel.queueBind(
                expiredQueue, deadExchange, "expired"
            );

            channel.confirmSelect();
            channel.addReturnListener(returned -> {
                unroutable.incrementAndGet();
                System.err.println(
                    "UNROUTABLE key=" + returned.getRoutingKey()
                );
            });

            publish(
                channel, exchange,
                "queue.only", "QUEUE_ONLY", null
            );
            publish(
                channel, exchange,
                "message.only", "PER_MESSAGE", 1_200L
            );
            publish(
                channel, exchange,
                "combined", "BOTH_SHORT", 1_500L
            );
            publish(
                channel, exchange,
                "combined", "BOTH_LONG", 9_000L
            );
            if (unroutable.get() != 0) {
                throw new IllegalStateException(
                    "Routing error occurred; cannot evaluate TTL"
                );
            }

            // Poll DLQ with a finite deadline because expiry cleanup/forwarding
            // is not a precision timer.
            long deadline = System.nanoTime() +
                TimeUnit.SECONDS.toNanos(20);
            int observed = 0;

            while (observed < 4 &&
                   System.nanoTime() < deadline) {
                GetResponse item =
                    channel.basicGet(expiredQueue, false);
                if (item == null) {
                    Thread.sleep(200);
                    continue;
                }

                String eventId = item.getProps().getMessageId();
                Map<String, Object> headers =
                    item.getProps().getHeaders();
                Object xDeath = headers == null
                    ? null : headers.get("x-death");

                System.out.println(
                    "DEAD-LETTERED " + eventId +
                    " x-death=" + xDeath +
                    " expirationNow=" + item.getProps().getExpiration()
                );
                // Ack only after reading/logging in the LAB.
                channel.basicAck(
                    item.getEnvelope().getDeliveryTag(), false
                );
                observed++;
            }

            System.out.println("SOURCE QUEUES:");
            System.out.println("  " + queueOnly);
            System.out.println("  " + perMessage);
            System.out.println("  " + both);
            System.out.println("DLQ: " + expiredQueue);
            System.out.println("Dead-lettered count=" + observed);

            if (observed != 4) {
                throw new IllegalStateException(
                    "Did not see all 4 messages within lab deadline; " +
                    "check DLX/queue state/metrics"
                );
            }
        }
    }
}
```

### 9.3. How to Read the Output

Representative output (appearance order may vary):

```text
PUBLISHED QUEUE_ONLY, key=queue.only, messageTtl=null
PUBLISHED PER_MESSAGE, key=message.only, messageTtl=1200
PUBLISHED BOTH_SHORT, key=combined, messageTtl=1500
PUBLISHED BOTH_LONG, key=combined, messageTtl=9000
DEAD-LETTERED PER_MESSAGE x-death=[...] expirationNow=null
DEAD-LETTERED BOTH_SHORT x-death=[...] expirationNow=null
DEAD-LETTERED QUEUE_ONLY x-death=[...] expirationNow=null
DEAD-LETTERED BOTH_LONG x-death=[...] expirationNow=null
Dead-lettered count=4
```

The `x-death` value and message order can vary by version and scheduling timing. What you need to verify is `x-death.reason=expired`, `x-death.queue` matching the corresponding source queue, and the effective TTL of each message. `expirationNow=null` indicates the broker stripped the `expiration` property when dead-lettering, not that the message previously lacked a TTL.

**The program ACKs the messages read from the DLQ**, so the Management UI may show the DLQ empty after the program finishes. To observe via the UI instead of code, remove the poll/ACK section or run another lab and use **Get messages with requeue** appropriately. Do not confuse an empty queue after ACK with a non-working DLX.

### 9.4. Limitations of the Lab

1. Each run creates a **randomly named topology**, durable for observability. Clean up the lab queues/exchanges listed in the output when finished; **do not delete production queues**.
2. The 20-second duration is only a **test timeout**, not an SLA guaranteeing RabbitMQ dead-letters messages within 20 seconds.
3. Each queue should only be declared once with the same arguments. In production, use policies instead of scattering hardcoded `x-message-ttl`/DLX across code.
4. There is no consumer on the source queue. If another app subscribes to the lab queue and ACKs, messages **do not wait for TTL expiration**.
5. `mandatory=true` helps detect exchange routing errors at publish time. It **does not** emit `basic.return` when a message **later** expires in a queue.
6. `deliveryMode=2` and durable queues serve persistence, **not preventing TTL from removing messages**. Publisher confirms only confirm the broker handled the publish; they do not wait for message expiry or DLQ delivery.

## 10. Spring AMQP: Configuring TTL with QueueBuilder and MessageProperties

Spring AMQP centralizes RabbitMQ configuration in Spring Boot. As with the Java Client, there are two separate layers:

- Queue builder `.ttl(5000)` or a broker policy for **queue-level message TTL**.
- `MessageProperties.setExpiration("1200")` for **per-message TTL**.

### 10.1. Spring Topology Configuration for a Queue with TTL and DLX

Java 17+ example with Spring Boot RabbitMQ starter and Spring AMQP:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TtlLabTopology {
    public static final String EVENTS_X =
        "lab.spring.ttl.events.x";
    public static final String SOURCE_Q =
        "lab.spring.ttl.source.q";
    public static final String DEAD_X =
        "lab.spring.ttl.dead.x";
    public static final String DEAD_Q =
        "lab.spring.ttl.expired.q";

    @Bean
    public Declarables ttlTopology() {
        DirectExchange events = new DirectExchange(
            EVENTS_X, true, false
        );
        DirectExchange dead = new DirectExchange(
            DEAD_X, true, false
        );
        Queue source = QueueBuilder.durable(SOURCE_Q)
            .ttl(5_000) // queue-level x-message-ttl
            .deadLetterExchange(DEAD_X)
            .deadLetterRoutingKey("expired")
            .build();
        Queue expired = QueueBuilder.durable(DEAD_Q).build();

        return new Declarables(
            events,
            dead,
            source,
            expired,
            BindingBuilder.bind(source)
                .to(events).with("job.created"),
            BindingBuilder.bind(expired)
                .to(dead).with("expired")
        );
    }
}
```

The system needs `RabbitAdmin` or appropriate topology provisioning to declare the beans; the application user must have matching permissions. If `SOURCE_Q` already exists with a different TTL/arguments, automatic redeclaration can cause `PRECONDITION_FAILED`: choose a **new lab queue** or use migration/policy instead of overwriting.

### 10.2. Publisher Setting Per-Message TTL and Tracking Confirms/Returns

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class TtlLabPublisher {
    private final RabbitTemplate template;

    public TtlLabPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CompletableFuture<String> publishJob(
        String eventId, String json, long ttlMillis
    ) {
        if (ttlMillis < 0 || ttlMillis > 60_000) {
            throw new IllegalArgumentException(
                "Invalid TTL for lab job"
            );
        }

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType("application/json");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setExpiration(Long.toString(ttlMillis));
        Message message = new Message(
            json.getBytes(StandardCharsets.UTF_8), props
        );

        CorrelationData correlation = new CorrelationData(
            UUID.randomUUID().toString()
        );
        CompletableFuture<String> result = new CompletableFuture<>();

        // Register before publishing so early confirms are not missed.
        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null || confirm == null) {
                result.complete("UNKNOWN");
            } else if (!confirm.isAck()) {
                result.complete("NACKED");
            } else if (correlation.getReturned() != null) {
                result.complete("UNROUTABLE");
            } else {
                result.complete("BROKER_CONFIRMED");
            }
        });

        try {
            template.send(
                TtlLabTopology.EVENTS_X,
                "job.created",
                message,
                correlation
            );
        } catch (RuntimeException sendError) {
            // Frame may have reached the broker before the exception.
            result.complete("UNKNOWN");
        }
        return result;
    }
}
```

Spring Boot configuration for publisher confirms and returns (in supported versions):

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Example call:

```java
publisher.publishJob(
    "evt-lab-501",
    "{\"eventId\":\"evt-lab-501\"}",
    1_500
).thenAccept(System.out::println);
```

Queue `lab.spring.ttl.source.q` has a 5,000 ms TTL; this individual message has a 1,500 ms TTL, so the effective limit is **1,500 ms**. If no consumer reads it before the deadline, the message can expire and be dead-lettered to `lab.spring.ttl.expired.q`.

**Warning about the name `BROKER_CONFIRMED`:** it does not mean the message was processed by a consumer or moved into the DLQ. If the producer receives an ACK immediately and the message expires 1.5 seconds later, those are two completely separate events. If the future never completes due to connection loss, the outcome may be uncertain; production requires timeouts, a durable outbox, and consumer idempotency.

### 10.3. Spring Consumer Receiving the Message Before TTL Expires

A simple listener:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class TtlLabConsumer {
    @RabbitListener(queues = "lab.spring.ttl.source.q")
    public void consume(Message message) throws Exception {
        // Lab: this is when the application receives the delivery.
        // Production must validate the deadline and business transaction.
        String eventId =
            message.getMessageProperties().getMessageId();
        System.out.println("RECEIVED " + eventId);
    }
}
```

If the listener is running and the broker delivers the message **before TTL expires**, the method can process it normally. With Spring `AcknowledgeMode.AUTO` under typical container configuration, the broker receives the consumer ACK **after the listener completes successfully**. This is not AMQP `autoAck=true`.

**Do not run the source listener** during tests where you want messages to expire into the DLQ; if the listener processes quickly, no message stays in the queue to hit TTL. You can separate sender and receiver into two profiles/apps to toggle the listener deliberately.

### 10.4. When to Avoid Hardcoding TTL in Spring Beans

Queue builders are convenient for learning or immutable topologies. In production, if SRE needs to change the limit from 5 seconds to 15 seconds while the queue already exists:

1. Do not change `.ttl(5000)` to `.ttl(15000)` in an app and immediately redeclare the old queue.
2. Prefer the `message-ttl` policy for runtime administration, and do not declare conflicting hardcoded `x-message-ttl` values.
3. Use a migration if queue arguments or queue type must change, avoiding channel closure from inequivalent declarations.
4. Document who is authorized to change TTL and the business impact when messages are backlogged.

When a message's own `expiration` is shorter than a new policy, increasing queue TTL **does not extend** that message beyond its per-message limit. Conversely, a shorter TTL policy can shorten the lifetime of existing messages, subject to retroactive cleanup caveats.

## 11. Management UI Lab: Verifying Both Levels of TTL

### 11.1. Safe Preparation

Run only in a **dedicated RabbitMQ lab/vhost**; do not delete/purge production queues and do not lower the TTL of queues holding real business events. Management UI is typically at `http://localhost:15672` when the management plugin is enabled; paths and permissions may vary by environment.

Prepare:

1. A user with appropriate `configure`, `write`, and `read` permissions in the lab vhost.
2. A direct exchange `lab.ui.ttl.events.x` (type `direct`, durable).
3. A DLX `lab.ui.ttl.dead.x` (type `direct`, durable).
4. A DLQ `lab.ui.ttl.expired.q`, durable, with **no TTL set** for observation.
5. A binding from the DLX to the DLQ with routing key `expired`.
6. The source queues below, each bound to the main exchange with its own routing key.

| Source queue | Routing key | Required arguments |
|---|---|---|
| `lab.ui.ttl.queue.q` | `queue` | `x-message-ttl=5000` + DLX + DLX routing key |
| `lab.ui.ttl.permsg.q` | `permsg` | DLX + DLX routing key, **no** `x-message-ttl` |
| `lab.ui.ttl.combined.q` | `combined` | `x-message-ttl=3000` + DLX + DLX routing key |

On the source queues, declare:

```text
x-dead-letter-exchange     = lab.ui.ttl.dead.x
x-dead-letter-routing-key  = expired
```

To observe independently, **do not run consumers** on these source queues. When using UI Publish message, different RabbitMQ versions may display Message Properties in different fields; enter `expiration` in the **expiration property** rather than creating a custom header named `expiration`.

### 11.2. Test A — Queue-Level TTL Only

1. Select exchange `lab.ui.ttl.events.x`.
2. Publish message `id=QUEUE-A` with routing key `queue`, **without setting expiration**.
3. Enable `mandatory` if the UI offers that option, or use a Java publisher with a return callback to verify routing.
4. Observe `lab.ui.ttl.queue.q`: initially there is one Ready message.
5. After roughly 5 seconds, observe the message being removed/dead-lettered and `lab.ui.ttl.expired.q` receiving it.

**Expected:** TTL is determined by the queue; `x-death.reason=expired`. Do not expect the DLQ count to increment at exactly 5.000 seconds.

### 11.3. Test B — Per-Message TTL Only

1. Publish `id=PER-B` with key `permsg`.
2. Set **Basic property** `expiration = "2000"`.
3. Ensure queue `lab.ui.ttl.permsg.q` does not have an unintended queue-level `message-ttl` from a policy.
4. After the message expires, inspect the DLQ and `x-death`.

**Expected:** The message expires in the queue per the 2-second `expiration` property. The queue name does not need to mention TTL, and the broker does not need a consumer to evaluate expiry.

### 11.4. Test C — Both TTLs, Smaller Value Wins

1. Source `lab.ui.ttl.combined.q` has `x-message-ttl=3000`.
2. Publish `id=SHORT-C` with `expiration="1000"`.
3. Publish `id=LONG-C` with `expiration="10000"`.
4. Observe the timeline via logs/metrics and `x-death`.

**Expected:** `SHORT-C` has an effective TTL of **1 second**; `LONG-C` is capped at **3 seconds** by the queue TTL. This illustrates the `min(queueTTL, messageTTL)` rule.

**Measurement caveat:** queues are FIFO and the broker cleans up expired entries upon appropriate events; DLQ arrival time and observed order can lag behind the TTL mark, especially for messages behind the head of the queue.

### 11.5. Test D — TTL 0

Create a **new lab queue** with `x-message-ttl=0` and DLX pointing to `lab.ui.ttl.dead.x`. Without starting a consumer, publish a message.

**Expected:** the message is considered expired upon entering the queue if it cannot be delivered immediately; it may be dead-lettered. The publisher can still receive a confirm ACK and **will not receive a mandatory return**, because the exchange routed it to the queue; expiring after routing is not `NO_ROUTE`.

Do not adopt TTL 0 in production simply because queue Ready stays near 0: that may mean messages **are being dropped**.

### 11.6. Test E — Two Queues Receiving the Same Publish with Different TTLs

Create a fanout exchange `lab.ui.ttl.fanout.x`, binding two new queues:

```text
notification queue  : message-ttl = 1000
audit queue         : message-ttl = 10000
```

Publish **one message** through the fanout exchange, without per-message expiration and with no consumer. Watch the two queues separately:

- The copy in the notification queue expires first.
- The copy in the audit queue can remain longer.
- If only one queue has a DLX, only that queue has a declared dead-letter path.

**Expected:** TTL applies to **the message copy in each queue**, not a global timer deleting the event from all queues simultaneously.

### 11.7. Test F — Head-of-Line Blocking of Per-Message TTL

On a new lab queue **with no queue-level TTL** and a valid DLX:

1. Publish `A` with `expiration="15000"`.
2. Immediately afterward, publish `B` with `expiration="1000"`.
3. Do not register any consumer.
4. After 2–3 seconds, observe that B is past its TTL yet **may not have appeared in the DLQ** while A remains at the head.
5. Wait for A to reach expiry or let the broker advance to the head under lab conditions, then observe B's handling.

**Expected:** Do not use B's dead-letter timestamp to claim the broker ignored the 1-second TTL. Per-message TTL can experience **head-of-line retention/delayed cleanup**. Only conclude that an expired message will not be newly delivered by the broker as a valid delivery past its expiry mark.

### 11.8. Test G — Changing Policy When a Queue Already Has a Backlog

Create a new queue `lab.ttl.policy.test.q` without a fixed `x-message-ttl`, containing a few Ready messages. Create a policy with a pattern **matching only the test queue**:

```bash
rabbitmqctl set_policy LAB_TEST_TTL '^lab[.]ttl[.]policy[.]test[.]q$' \
  '{"message-ttl":1000}' --apply-to queues
```

Observe how messages already in the queue are affected by the new policy as the broker evaluates expiry. Check `Ready`, DLQ, publish/deliver rates, and logs; do not assume counters update instantaneously.

**Caution:** do not attach a hardcoded `x-message-ttl` to a queue and expect another policy to easily alter it as desired. Check the queue's effective arguments; changing the policy of a queue holding real data changes the **data retention/deletion policy**.

### 11.9. Test H — `x-expires` Differs from Message TTL

On a **separate temporary queue**, set `x-expires=5000` (5 seconds unused), with no consumer and without repeatedly redeclaring/getting. Observe that the queue can be **deleted** after the idle period, unlike a queue with `x-message-ttl=5000`, which remains intact after its messages expire.

Do not do this on a queue with data you need to keep; **queue deletion does not dead-letter all contents**.

### 11.10. Lab Observation Record Table

| Test | What to Measure | Expected | Do Not Over-Conclude |
|---|---|---|---|
| A: Queue TTL | Queue/DLQ depth, `x-death` | Message expires per queue | DLQ increments at the exact millisecond |
| B: Per-message | Expiration property, `x-death` | Message expires per property | Custom headers are understood as TTL by broker |
| C: Both | Effective TTL | **Smaller value** | The two TTL values are added together |
| D: TTL 0 | Return/confirm, DLQ | Can expire immediately when undeliverable | `basic.return` is guaranteed |
| E: Fanout to two queues | Depth per queue | Copies expire independently | One queue's expiry removes all copies |
| F: HOL blocking | Source/DLQ over time | Expired messages behind head may persist before cleanup | Broker must dead-letter right at expiry |
| G: Retroactive policy | Effective TTL/Backlog | Can affect queued messages | Counts drop synchronously right away |
| H: `x-expires` | Does the queue still exist | Queue deleted when unused long enough | Queue deletion dead-letters contents |

**UI Note:** if you use Get messages and choose ACK/remove during the experiment, the message is gone and the broker can no longer process its TTL. For expiration tests, do not poll/ACK the source before expiry; if you only need to inspect DLQ contents, choose a read mode safe for lab data.

## 12. Using TTL for Delayed Retry: Possible, With Conditions

### 12.1. Common Retry Queue Pattern

A traditional design when a consumer encounters a transient error:

```mermaid
flowchart LR
    X{"Business exchange"} --> Q[("Main work queue")]
    Q --> C["Consumer"]
    C -->|"retryable error"| RX{"Retry exchange"}
    RX --> RQ[("Retry wait queue<br/>message-ttl = 30 s")]
    RQ -->|"expired → DLX"| X
    C -->|"permanent error / budget exhausted"| PARK[("Terminal DLQ")]
```

Conceptual configuration:

```text
Main queue:
  receives messages from the business exchange

Retry queue:
  x-message-ttl = 30000
  x-dead-letter-exchange = <business exchange>
  x-dead-letter-routing-key = <main routing key>
```

The message is **published to the retry queue** and waits for TTL; then the broker dead-letters it back to the main exchange when the message is cleaned up and routable. This is a **relative delay** pattern rather than a scheduler firing at an exact deadline.

### 12.2. Why Not Use Arbitrary Per-Message TTLs in One Retry Queue?

If a retry queue receives in sequence:

```text
Job A: retry after 5 minutes
Job B: retry after 10 seconds
Job C: retry after 30 seconds
```

Job B/C can reach TTL while A is still at the head of the queue. The broker may not dead-letter B/C immediately due to head-of-line behavior. **As a result, short delays can be stretched behind earlier messages**, leading to unpredictable retry latency.

Better options depending on requirements:

- **Retry buckets:** separate queues with fixed queue-level TTLs, e.g., 5 seconds, 30 seconds, 2 minutes. Limit the number of buckets; do not create a queue per message.
- **Durable scheduler:** store `next_attempt_at` in a database/job store and publish when due with load control.
- **Native delayed retry on quorum queues**, if your RabbitMQ version supports it and the workload fits the requirements; current RabbitMQ docs describe this feature for quorum queues.
- **Suitable delay plugin**, if your version/deployment actually supports it, with its own reliability and lifecycle evaluation.

Do not assume every RabbitMQ release supports the exact same delayed retry/quorum API; verify **version, queue type, and policies** before deploying.

### 12.3. Retry Budget and Message ID Must Be Durable

Example `PaymentCaptured` event:

```json
{
  "eventId": "evt-pay-501",
  "paymentOperationId": "payop-501",
  "retryAttempt": 2,
  "nextAttemptAt": "2026-12-01T10:00:00Z"
}
```

These fields are examples of a business contract, **not RabbitMQ auto-enforced headers**. Each attempt must have a `maxAttempts`/total retry duration cap; if exceeded, move to a terminal DLQ/reconciliation. Do not change `eventId` or the payment idempotency key on each retry of the **same operation**.

When using DLX for retries, `x-death` can record queue/reason/count, but a header number should not be the sole source of truth enforcing the entire retry budget if operators can republish or the app recreates messages. For critical business flows, store attempt state/operation ID in an authoritative source.

### 12.4. TTL Does Not Preserve Ordering for Dependent Events

If `OrderCreated(v1)` enters a 30-second retry queue while `OrderPaid(v2)` in the main queue continues processing, v2 can commit before v1. Even though both route through one main queue eventually, **moving v1 aside into a retry queue creates a gap**.

If the business requires per-order version ordering:

1. Include `aggregateVersion` in the event, issued by an authoritative source.
2. Check `currentVersion = incomingVersion - 1` inside the transaction.
3. On a gap, pause/park/reconcile **that key**, rather than hot-retrying the entire queue.
4. Keep an inbox/idempotency store to tolerate publisher duplicates and consumer redeliveries.

**TTL retry is a timing-coordination tool, not a solution for ordering or exactly-once effects.**

### 12.5. A Dead-Letter Cycle Can Drop Messages

If a DLX loops back to the same queue or cycles across queues without a stopping condition, RabbitMQ can detect the loop and drop certain messages to break the cycle; additionally, dead-letter republishing can fail when the destination queue does not accept them.

For production, verify:

- Exchange and bindings from the retry queue return to the right main queue.
- Retry count, delay intervals, overall deadline, terminal DLQ, and manual redrive.
- Dead-letter safety guarantees appropriate for the queue type/cluster.
- Prolonged downstream failures and circuit breakers/admission control.
- Monitoring of `expired`/dead-letter/retry rates and actual business ACK rate.

Do not design a system where messages loop indefinitely through TTL/DLX just to "avoid disappearing from Ready" while consumers keep failing and the broker overloads.

## 13. Business Deadlines: When TTL Alone Cannot Prevent Late Side Effects

### 13.1. Why Must `expiresAt` Also Be Carried?

A system issues an OTP at `T0=10:00:00`, requiring validity until `T0+30 seconds`. The outbox dispatcher stalls and **only publishes at 10:02:00**. If the publisher then sets per-message `expiration="30000"`, the broker could keep the message another 30 seconds — even though the OTP expired long ago.

Therefore, two concepts are needed:

```json
{
  "eventId": "evt-otp-501",
  "otpRequestId": "otp-501",
  "createdAt": "2026-12-01T10:00:00Z",
  "expiresAt": "2026-12-01T10:00:30Z"
}
```

- `expiresAt` is the **absolute business deadline**, issued by an authoritative source and durably stored.
- AMQP `expiration` is the **number of milliseconds allowed in the queue**, typically computed from the **remaining time** at publish, not necessarily equal to the original business TTL.

Do not let HTTP clients arbitrarily specify an `expiresAt` longer than the SLA or alter tenant context. If timestamps originate across systems, standardize clock/skew handling and use an authoritative time source when deciding final side effects.

### 13.2. Producer Safely Computing Remaining TTL

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

static String remainingTtl(
    Instant businessExpiresAt,
    Clock clock
) {
    long remainingMs = Duration.between(
        clock.instant(), businessExpiresAt
    ).toMillis();

    if (remainingMs <= 0) {
        // Do not publish an already-expired task just for
        // RabbitMQ to immediately dead-letter it; record expired
        // status in the business workflow if required by contract.
        throw new IllegalStateException(
            "Business deadline already passed"
        );
    }
    // Example: application policy caps at 30 seconds.
    return Long.toString(Math.min(remainingMs, 30_000L));
}
```

When using this helper in production, also guard against unreasonable input dates, avoid overflow for distant timestamps, validate deadlines, and transition **already-expired outbox events** to a terminal/reconciliation state. Setting `expiration` from remaining TTL mitigates dispatcher delay but **still does not replace a consumer deadline guard**.

### 13.3. Consumer Checking Right Before Applying Side Effects

For an application updating **a single PostgreSQL database**, you can enforce a time condition at the DB level to prevent transitioning an expired job:

```sql
-- Minimal schema for the Spring JDBC example below (LAB DB).
CREATE TABLE IF NOT EXISTS scheduled_jobs (
    job_id TEXT PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'PENDING',
    expires_at TIMESTAMPTZ NOT NULL,
    executed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS processed_events (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

```sql
-- Fragment: executed inside an application-controlled transaction.
UPDATE scheduled_jobs
SET status = 'EXECUTED',
    executed_at = statement_timestamp()
WHERE job_id = :job_id
  AND status = 'PENDING'
  AND expires_at > statement_timestamp();
```

**Only when the UPDATE affects exactly one row** may the consumer consider the transition applied. If 0 rows are affected, distinguish whether the job already completed, expired, was canceled, does not exist, or has a mismatched tenant; do not treat every case as the same successful ACK. In PostgreSQL, `CURRENT_TIMESTAMP` is the **transaction start time**; `statement_timestamp()` is used in this example to evaluate against the start of the SQL statement. If a transaction or remote call extends past the deadline, final verification/reconciliation per the business contract is still needed — SQL does not create a hard real-time guarantee.

Spring JDBC service example with a transactional inbox:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DeadlineAwareJobService {
    private final JdbcTemplate jdbc;

    public enum Outcome { APPLIED, EXPIRED, DUPLICATE }

    public DeadlineAwareJobService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Outcome applyOnce(String eventId, String jobId) {
        int inserted = jdbc.update(
            "INSERT INTO processed_events " +
            "(consumer_name,event_id) VALUES (?,?) " +
            "ON CONFLICT DO NOTHING",
            "deadline-job-consumer", eventId
        );

        if (inserted == 0) {
            // Production: verify payload/tenant match on duplicate ID.
            return Outcome.DUPLICATE;
        }

        int executed = jdbc.update(
            "UPDATE scheduled_jobs " +
            "SET status='EXECUTED', executed_at=statement_timestamp() " +
            "WHERE job_id=? AND status='PENDING' " +
            "AND expires_at>statement_timestamp()",
            jobId
        );
        if (executed == 1) {
            return Outcome.APPLIED;
        }

        int expired = jdbc.update(
            "UPDATE scheduled_jobs SET status='EXPIRED' " +
            "WHERE job_id=? AND status='PENDING' " +
            "AND expires_at<=statement_timestamp()",
            jobId
        );
        if (expired == 1) {
            return Outcome.EXPIRED;
        }

        // Job missing, canceled, or processed by another event ID:
        // roll back inbox marker as well; requires reconciliation.
        throw new IllegalStateException(
            "Unable to classify outcome for job=" + jobId
        );
    }
}
```

**Conditions for running this example:** this is a **service pattern** assuming `processed_events` and `scheduled_jobs` tables with matching schemas, a shared DB transaction manager, and a separate listener calling the service through a Spring proxy. It is not a complete standalone program without table/bean declarations and an error policy. For external side effects outside the DB (email/payment HTTP), a SQL UPDATE **cannot roll back remote side effects**; use idempotency keys, outbox, and reconciliation states.

When a listener uses properly configured Spring `AcknowledgeMode.AUTO`, it should return **after the service transaction has committed**, at which point the container ACKs the delivery. If the broker loses the ACK and redelivers the message, the inbox detects the duplicate. If the job has expired, recording `EXPIRED` in the DB prevents repeating side effects; handling of expired copies in a DLQ/parking queue must follow the business contract.

### 13.4. Do Not Use TTL to Cancel an Already-Started Task

For critical tasks:

1. Check the deadline **before starting**.
2. If the task is long-running, re-check/enforce invariants **before transaction commit** or before remote side effects per contract.
3. If an external API call has an uncertain outcome, use **idempotency keys/reconciliation**, not expired events as an excuse to resend arbitrary requests.
4. Once the broker has delivered before the deadline, subsequent TTL expiration **does not cancel the callback** or roll back side effects.

TTL is a **stale-message filter inside the broker**, not a hard real-time SLA enforcement engine.

## 14. Monitoring TTL, DLQ, and Broker Resources

### 14.1. Metrics That Must Be Viewed Together

| Metric / Observation | Meaning | Interpretation Trap |
|---|---|---|
| `messages_ready` on source queue | Messages queued awaiting delivery | May include messages whose per-message TTL expired but remain uncleaned behind the head |
| `messages_unacknowledged` | Delivered messages awaiting consumer ACK | Do not automatically expire just because a queue TTL timer elapses after delivery |
| Publish/route rate | Does ingress exceed consumer capacity? | Publisher confirm ACK does not prove the consumer finished |
| Deliver/consumer ACK rate | How many messages reached consumers and were ACKed | ACK alone does not prove DB committed properly |
| Expired/dead-letter counts by reason | How many messages the broker removed due to TTL | Depends on exporter/queue/version; not every metric shares the same name |
| DLQ depth and message age | Are expired/failed messages piling up? | Empty DLQ could mean no DLX, already ACKed, or dead-letter failure |
| `x-death.reason=expired` | Evidence the broker dead-lettered due to TTL | `x-death` is not the authoritative business deadline |
| Queue policy/effective arguments | Which TTL is actually in effect? | `x-message-ttl` in source code is not the whole broker config |
| Memory/disk alarms, queue bytes | Is the broker under retention/backlog pressure? | TTL policy does not guarantee instant reclamation |
| Quorum leader/member health | Does the queue still have majority; is DLX target ready? | Durable queue does not mean dead-letter target always succeeds |
| Outbox age/business deadline misses | Were events held too long before publishing? | RabbitMQ message TTL does not count time spent in the outbox |

Suggested application-level metrics:

```text
job_expired_before_publish_total{event_type}
job_expired_before_commit_total{event_type}
publisher_ttl_config_error_total{service}
dead_letter_expired_total{source_queue}
dead_letter_missing_route_total{source_queue}
dlq_oldest_message_age_seconds{queue}
consumer_business_deadline_rejection_total{service}
```

These are **illustrative custom instrumentation names**, not a guarantee that RabbitMQ exposes them built-in. Avoid putting `eventId`/`userId`/`tenantId` into time-series labels if it causes high cardinality; use structured logging with access control and masking.

### 14.2. Why Is `Ready` Still High After TTL Has Elapsed?

Possible causes:

- Messages with short per-message TTL sit **behind a long-TTL message at the head of the queue** (head-of-line).
- The TTL policy was just changed **retroactively**, and the queue has not finished cleaning up.
- The queue holds a large volume of messages; cleanup/dead-lettering is lagging.
- You are looking at a **different queue or vhost** from where TTL was configured.
- The actual lifetime is longer than expected due to a miscalculated `expiration` string or non-matching queue policy.
- Consumers have pulled many messages (Unacked), so `Ready`/DLQ do not reflect business deadlines of in-flight tasks.

The first step is to inspect **effective arguments/policies, routing, queue type, message positions, `x-death`, and dead-letter rate**, rather than immediately raising TTL or purging the queue.

### 14.3. Troubleshooting Matrix

| Symptom | Hypothesis | How to Check |
|---|---|---|
| Messages do not expire | TTL mistakenly placed in `x-expires` or custom header; wrong policy pattern | Check effective `message-ttl`, `BasicProperties.expiration` |
| Messages expire sooner than expected | Queue TTL shorter than per-message TTL, operator policy, TTL=0 | Compute `min(queue,message)`, inspect all policy sources |
| Messages expire late into DLQ | Head-of-line blocking or asynchronous cleanup | Inspect head of queue, publish order, and metrics |
| TTL elapsed yet consumer still processes | Broker delivered **before expiry** | Inspect delivery timeline and business deadline guard |
| DLQ has no expired messages | No DLX configured, wrong binding/vhost/permissions, discarded, or already consumed | Check DLX target, `x-death`, broker logs |
| `PRECONDITION_FAILED` on queue declare | Changed `x-message-ttl`/DLX arguments on existing queue | Use policy/migration/new lab queue |
| Publisher confirm ACK, DLQ has expired message | Broker accepted publish and message expired afterward | Expected semantics, not a faulty broker ACK |
| Publisher gets no mandatory return when TTL=0 | Message routed to queue, then expired | Returns apply only to unroutable publishes |
| 5-second retry delayed behind 5-minute retry message | Different per-message TTLs in the same retry queue | Use retry buckets or a deadline-aware scheduler |
| Source queue loses messages after policy update | New policy shortened TTL; messages discarded/dead-lettered | Check policy audit changes and DLQ |
| DLQ constantly full | TTL too short, low consumer capacity, unrealistic business deadlines | Adjust SLA/consumer capacity, add admission control |

### 14.4. Runbook for Changing TTL in Production

1. **Identify scope:** vhost, queue, queue type, user/operator policies, arguments, and Ready/Unacked counts.
2. **Assess business impact:** will a shorter TTL discard unrecoverable events? Does the DLQ have enough retention/capacity?
3. **Verify DLX routing:** target exchange/binding/quorum, permissions, dead-letter strategy; test first in staging.
4. **Apply bounded policy change:** use a specific regex, rollout/rollback plan, and audit who made the change.
5. **Observe post-change:** expired rate, Ready/Unacked, DLQ growth, memory/disk, consumer success/error.
6. **Do not treat purge/expiry as reconciliation:** if backlog drops due to expiration, the business work may still be incomplete.
7. **Protect data:** message bodies, `x-death`, and dead-lettered payloads can contain PII/secrets; enforce least privilege, TLS, and retention.

A very short TTL can make a backlog dashboard "look cleaner" while turning overload into a **high job-drop rate**. Track **business outcomes**, not just queue depth.

## 15. Common Misconceptions About Message TTL

| Misconception / Flawed Design | Fact to Remember |
|---|---|
| "`x-message-ttl` makes the queue disappear after N seconds." | It limits **how long messages stay in the queue**; `x-expires` deletes unused queues. |
| "`expiration` is a Unix timestamp or `'30s'` string." | AMQP 0-9-1 `expiration` is a **string representing non-negative milliseconds**, e.g., `"30000"`. |
| "TTL=0 means unlimited." | TTL=0 means messages expire on arrival at the queue if they cannot be delivered immediately; unlike `prefetch=0`. |
| "Queue TTL 60s and message TTL 20s add up to 80s." | The effective limit is **20 seconds**, the shorter value. |
| "`expiration` always wins even when queue policy is stricter." | If queue TTL is shorter, the broker uses **queue TTL**. |
| "If a message expires in queue A, all other queues delete their copies too." | TTL is evaluated **per queue**; copies routed to other queues are independent. |
| "Dead-lettering happens at the exact millisecond TTL expires." | Expiry cleanup/dead-lettering can lag, especially for per-message TTL behind an unexpired head message. |
| "Any expired message is guaranteed to land in the DLQ." | Only when DLX/bindings match and republishing succeeds; otherwise messages can be discarded/lost. |
| "`basic.return` notifies that a message expired." | Mandatory returns primarily reflect **unroutable publishes**, not subsequent TTL expiry. |
| "Publisher confirm ACK means the message stays in the queue until consumed." | Confirm says the broker handled the publish; the message can **expire or be consumed afterward**. |
| "If TTL expires while the consumer is processing, the broker aborts the transaction." | TTL does not stop an already-delivered delivery; the consumer must check business deadlines if needed. |
| "Requeue starts a brand-new TTL." | RabbitMQ **preserves the original expiry timestamp** on requeue, rather than granting a full new duration. |
| "A queue with per-message TTL is a perfect delay scheduler." | It suffers from **head-of-line blocking**; short delays can get stuck behind long delays. |
| "The DLQ continues reusing the original per-message expiration." | The broker strips `expiration` on dead-lettering and may save `original-expiration` in `x-death`; the target queue needs its own retention. |
| "Redeclaring a queue with a different `x-message-ttl` updates it in place." | Can trigger `PRECONDITION_FAILED`; use policies or controlled migration. |
| "Durable/persistent messages never expire." | Durability and TTL solve **two different problems**; expired messages are still discarded/dead-lettered. |
| "Quorum queues don't need DLX verification." | Dead-letter republishing still needs healthy routes/targets; safety depends on strategy/queue type. |
| "Streams can use classic queue `x-message-ttl` identically." | RabbitMQ **streams are append-only logs with their own retention**; do not mechanically apply queue TTL/ACK semantics. |
| "Short TTLs solve overload without losing work." | Backlog may shrink **because messages were dropped**, not because business work completed. |
| "One TTL in RabbitMQ satisfies all data retention policies." | Retention/PII in DLQs, backups, logs, outbox, streams, and downstream storage must be managed separately. |

### 15.1. Distinguishing Time Limits in a System

```text
Business deadline         : Is the event still allowed to execute?
Publisher per-message TTL : How long does a message live in each queue?
Queue-level message TTL   : Default/capped residence limit for the queue?
Queue x-expires           : How long unused before the queue is deleted?
Stream retention          : How long are records kept in the stream?
DLQ retention             : How long are failed/expired messages kept for investigation?
Outbox retention          : How long are unsent/sent events stored?
```

No single RabbitMQ setting replaces all seven. Sensitive or regulated data requires **end-to-end retention design**, not just a queue TTL.

### 15.2. Quorum and Stream: Feature Limits to Check by Version

Quorum queues support message TTL and dead-letter mechanisms as documented by RabbitMQ. However, dead-letter timing on expiry still follows the **reaching the head of the queue** rule, and at-most-once vs. at-least-once dead-lettering affects safety when targets are unavailable.

RabbitMQ streams follow a different model: records are retained according to stream **retention** (e.g., supported size/age limits), and readers can replay by offset. Do not treat AMQP 0-9-1 per-message `expiration` and queue `x-expires` as appropriate TTL contracts for stream-native workloads. When scheduled work is needed, compare schedulers, quorum delayed retry on supported versions, or TTL queues matched to your SLA.

## 16. Self-Assessment: Scenarios, Answers, and Design Exercise

### 16.1. Knowledge Check Questions

**Q1.** A queue has `x-message-ttl=12000`, and the publisher sets `expiration="3000"`. The message is not delivered to any consumer. What is the effective TTL?

**Answer:** **3,000 ms** (3 seconds), because RabbitMQ picks the smaller limit.

**Q2.** A queue has no TTL, and the publisher sets `expiration="8000"`. A consumer receives the delivery after 7 seconds and takes 10 more seconds to process. Does the broker automatically roll back the transaction past 8 seconds?

**Answer:** No. The message was delivered before the deadline; TTL does not cancel an in-flight delivery/transaction. Use a business deadline guard if required.

**Q3.** A message with TTL=1 second sits behind another message with TTL=60 seconds in a queue with no consumers. After 2 seconds, the DLQ is still empty. Does this prove TTL is not working?

**Answer:** No. The expired message behind the head may not have been dead-lettered yet due to **head-of-line cleanup**, though it is no longer eligible for new delivery past expiry.

**Q4.** A fanout exchange sends the same message to queue A (2-second TTL) and queue B (60-second TTL). A expires and is dead-lettered. Does B automatically expire along with A?

**Answer:** No. Each queue handles its message copy and TTL independently.

**Q5.** Does `x-expires=5000` mean each message is discarded after waiting 5 seconds?

**Answer:** No. It controls the **lifecycle of the queue when unused**. Use `x-message-ttl` or `expiration` to set message lifetime.

**Q6.** Why must per-message `expiration` be a string `"15000"` instead of Java integer `15000`?

**Answer:** Because AMQP 0-9-1 `BasicProperties.expiration` is encoded as a **string of milliseconds**, whereas `x-message-ttl` in queue declaration is an integer argument.

**Q7.** A producer publishes a message with TTL 0; the exchange routes it to a queue with no consumer. Is the publisher guaranteed to receive `basic.return`?

**Answer:** No. Routing had a destination; the broker can expire/dead-letter the message after routing; `mandatory`/return does not report expiry events.

**Q8.** A publisher receives a confirm ACK for a message with a 2-second TTL. After 3 seconds the queue is empty. Did RabbitMQ send a false confirmation?

**Answer:** No. Publisher confirm ACK reports that the broker handled the publish; TTL can remove the message when it later expires. Check returns/routing and `x-death` to see whether it went to the DLQ.

**Q9.** When a message is dead-lettered due to TTL, the `expiration` property may vanish on the DLQ copy. Where should you look to find out why?

**Answer:** Check `x-death.reason=expired`, source queue, count, `original-expiration` if present, along with the source queue's effective policies/arguments.

**Q10.** A message is requeued after a consumer loses its connection. Is it granted a brand-new full per-message TTL from scratch?

**Answer:** Not by default. RabbitMQ preserves the original expiry timestamp when a message is requeued. Consumers still need idempotency and a business deadline guard.

**Q11.** A single retry queue receives message A with a 2-minute delay and then B with a 5-second delay. Does per-message TTL guarantee B returns to the main queue after 5 seconds?

**Answer:** No. B can be stuck behind unexpired A. Consider fixed TTL buckets, a durable scheduler, or quorum delayed retry where supported by your version.

**Q12.** A message exceeds its TTL and has no DLX. Is it automatically moved to a default DLQ?

**Answer:** There is no auto-created "default DLQ"; the message can be discarded. You must explicitly provision exchanges, queues, bindings, permissions, and DLX policies.

**Q13.** Why does increasing queue TTL to 1 hour not allow a message with `expiration="1000"` to live for 1 hour?

**Answer:** The 1-second per-message TTL is shorter than the queue TTL; the `min` rule still caps it at 1 second.

**Q14.** A queue has a DLX configured, but the DLX does not exist when the message expires. Can you guarantee the message is safely preserved?

**Answer:** No. Dead-letter republishing can fail or the message can be discarded. Verify topology, target health, and appropriate dead-letter safety mechanisms.

**Q15.** Can message TTL be used to automatically purge all PII copies in databases, logs, and DLQs?

**Answer:** No. TTL governs the message copy inside the queue; each storage system, log, and DLQ has its own retention and requires an end-to-end data policy.

### 16.2. Design Exercise: OTP and Payment Notifications

A service produces two event types:

```json
{
  "eventType": "OtpIssued",
  "eventId": "evt-otp-808",
  "userReference": "ref-808",
  "expiresAt": "2026-12-01T10:00:30Z"
}
```

```json
{
  "eventType": "PaymentRecorded",
  "eventId": "evt-payment-909",
  "paymentOperationId": "payop-909"
}
```

Requirements:

1. An OTP becomes invalid 30 seconds after business creation, but the outbox can delay publishing by up to 2 minutes.
2. Payment events must be stored/reconciled and must never be dropped simply because a consumer is slow.
3. Both message types travel via RabbitMQ; publisher retries and consumer redeliveries may occur.
4. SRE must be able to adjust notification TTL without deleting production queues.
5. Every discarded message must have an investigation workflow appropriate for data sensitivity.

**Design:**

- Should you use a **single shared queue** with a queue-level TTL or split queues by retention/SLA?
- Should the OTP's `expiration` be computed at event creation or at dispatch time from the outbox?
- What must the consumer check before sending the OTP to the SMS/email provider?
- Should a short TTL be placed on the payment recording queue?
- What policies, permissions, and retention does the DLX/parking queue need?
- How will you distinguish `publisher confirm ACK`, `x-death.reason=expired`, and consumer `basic.ack` in metrics?

**Hint:** separate topologies by criticality and SLA; OTPs store `expiresAt` from an authoritative source, publishers compute `remaining TTL` at dispatch, and consumers re-check deadline and state right before side effects; payment events use durability/quorum, an inbox, and reconciliation rather than short TTLs. Use policies for attributes needing runtime tuning, give DLQs dedicated retention and permissions, and monitor expired OTP counts **before publish, in broker, and before commit**, rather than lumping them into one vague error.

## 17. Production Checklist, References, and Conclusion

### 17.1. Message TTL Deployment Checklist

- [ ] Clearly distinguish **message TTL** from **queue expiration** `x-expires`.
- [ ] Queue-level TTL configured via `message-ttl` policy or `x-message-ttl`; millisecond unit understood.
- [ ] Per-message TTL uses **`BasicProperties.expiration`** as a numeric string of milliseconds, not a custom header or timestamp.
- [ ] Verified `min(queueTTL, messageTTL)` and related user/operator policies.
- [ ] Implemented **business `expiresAt`** checks for outbox delays or deliveries sent before expiry.
- [ ] Accounted for **head-of-line blocking** with per-message TTL and the fact that dead-lettering is not an exact timer.
- [ ] Analyzed retroactive impact and prepared a rollback plan if changing policies on queues with existing backlogs.
- [ ] When using TTL=0, confirmed it means **discarding messages that cannot be delivered immediately**, not unbounded TTL.
- [ ] TTL is not used to mask backlogs of **must-not-lose** events.
- [ ] Source queues have appropriate DLX/bindings/permissions/target queues if expired messages require investigation.
- [ ] DLQs have dedicated retention/quotas, access control, and dashboards; data is not kept unboundedly by default.
- [ ] Evaluated at-most-once dead-letter risk and quorum queue at-least-once when higher assurance is required.
- [ ] Publishers enable confirms and handle `mandatory` returns; do not confuse confirms/returns with expiry.
- [ ] Consumers ACK after commit and are idempotent on redelivery; do not assume TTL cancels running tasks.
- [ ] Retries use backoff and attempt caps rather than mixing arbitrary per-message delays in one queue.
- [ ] Queue parameters, queue types, and policies verified against the **running RabbitMQ version**.
- [ ] Tested in an isolated lab: queue TTL, per-message TTL, min TTL, TTL=0, multiple queues, HOL, retroactive policy, `x-expires`.
- [ ] Metrics distinguish `Ready`, `Unacked`, `expired`, `rejected`, DLQ, business timeouts, and outbox age.
- [ ] Tenant identity, routing, user permissions, PII/credentials, logs, and TLS are properly controlled.

### 17.2. Official Documentation by Version

- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): per-queue message TTL, per-message `expiration`, TTL=0, policies, retroactive expiry, queue `x-expires`.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter reasons, `x-death`, `original-expiration`, DLX routing, safety, and dead-letter strategies.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): optional arguments, queue durability, routing, message ordering, and queue management.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): policy/operator policy configuration, regex/vhost scope, and effective precedence rules.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): TTL, replication, DLX reliability, and delayed retry per supported version.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher acceptance, consumer acknowledgements, and failure windows.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): message/byte limits and overflow policy effects.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): sending messages with properties, returns, correlated publisher confirms.
- [Spring AMQP — Declarables and QueueBuilder](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): declaring topologies via Spring and managing arguments.

RabbitMQ documentation pages may reflect newer releases than the broker in your environment. When deciding to use native delayed retry, quorum at-least-once DLX, or changing policies on queues holding live data, check against your **actual deployed version and configuration**, test in staging, and prepare a rollback plan.

### 17.3. Knowledge Summary Diagram

```mermaid
flowchart TD
    P["Publisher / Outbox"] -->|"AMQP expiration (optional)"| X{"Exchange"}
    X --> Q[("Queue receiving via binding")]
    POL["Queue message-ttl<br/>policy or x-message-ttl"] --> Q
    Q --> M{"Message undelivered<br/>and effective TTL elapsed?"}
    M -->|"No"| C["Consumer<br/>checks business expiresAt"]
    C -->|"Safe processing then commit"| ACK["Consumer ACK"]
    M -->|"Yes"| ROUTE{"Valid DLX + route exists?"}
    ROUTE -->|Yes| DLQ[("DLQ / parking<br/>separate retention")]
    ROUTE -->|No| DROP["Message discarded"]
```

The arrows above describe **logical decisions**, not a promise that the broker performs cleanup/dead-lettering at the exact moment TTL expires; head-of-line delays can occur behind unexpired messages.

### 17.4. Conclusion

**Message TTL in RabbitMQ has two main scopes**: queue-level via `message-ttl`/`x-message-ttl`, and per-message via the `expiration` property. When both apply, the **shorter limit** governs, evaluated on **each queue's message copy**. Once expired, a message is no longer eligible for new delivery by the broker, though **removal from the queue and dead-lettering may not be instantaneous**.

TTL is not synonymous with `x-expires`, does not guarantee tasks complete before a deadline, does not roll back a consumer that has already received a delivery, and does not replace reliable retry/DLQ pipelines. For RabbitMQ deployments with Java or Spring AMQP, combine **layer-appropriate TTL**, **business deadlines/idempotency**, **publisher confirms**, **consumer ACKs after commit**, **proper DLX/retention**, and **queue/cluster monitoring** so stale messages never produce wrong side effects while critical events retain clear recovery paths.
