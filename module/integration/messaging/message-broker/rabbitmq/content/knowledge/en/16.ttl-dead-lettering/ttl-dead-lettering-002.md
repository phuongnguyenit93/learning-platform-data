# Queue TTL and How It Differs from Message Time-to-Live in RabbitMQ

## 1. Problem Statement: "Queue Expiration" vs. "Message Expiration"

An order-processing system using RabbitMQ has two different needs:

- **Temporary RPC reply queue:** when a client leaves and the queue is no longer used, automatically delete the **queue** to avoid thousands of orphaned queues.
- **Payment command with a processing deadline:** if an `AuthorizePayment` command has been waiting for over 30 seconds, do not execute it; instead, move the expired **message** to a DLQ for investigation.

Both needs are called TTL (*time to live*), yet they are **two separate timers with different targets**:

- **Queue TTL**, configured via `x-expires` or the `expires` policy, counts **the duration the queue goes unused** and then deletes the entire queue.
- **Message TTL**, configured via `x-message-ttl` / `message-ttl` policy or the `expiration` property on publication, counts **the time a message is retained in a queue** and then removes the message from the queue, or dead-letters it if a proper DLX exists.

Example:

~~~text
Queue A: lab.rpc.reply.123
  x-expires = 60000         # Delete the QUEUE if unused for at least 60 seconds.

Queue B: payments.commands
  x-message-ttl = 30000     # Each MESSAGE lives at most 30 seconds in the queue.
  x-dead-letter-exchange = payments.dlx
~~~

This lesson is part of the **TTL and dead lettering** chapter in the RabbitMQ module: building asynchronous messaging systems with exchange/queue/binding/routing in Java or Spring AMQP; applying publisher confirms, consumer acknowledgements, retry, dead-lettering, quorum queues, load limits, security, and cluster operations.

### Learning Objectives

After this lesson, you will be able to:

1. Accurately distinguish **queue TTL** from **message TTL** by target, start condition, and outcome.
2. Explain what an **unused** queue is, which actions renew the inactivity period, and when it gets deleted.
3. Configure `x-expires`, the `expires` policy, `x-message-ttl`, the `message-ttl` policy, and `BasicProperties.expiration` with the right data types and units.
4. Predict the effective TTL when **per-message TTL** and **per-queue message TTL** coexist.
5. Explain **why message TTL can dead-letter, whereas queue expiration does not dead-letter its contents**.
6. Avoid confusing message TTL with end-to-end business deadlines, consumer timeouts, or broker lifetime.
7. Identify the caveat of "expired yet still visible as Ready," especially for per-message TTL blocked behind unexpired messages.
8. Write Java Client and Spring AMQP labs featuring queue TTL, message TTL, DLX, publisher confirms, and result observation.
9. Control retry/delay, DLQ retention, idempotency, classic/quorum queues, alerting, and recovery.

> **Golden rule:** `x-expires=60000` **does not mean** messages inside the queue die automatically after 60 seconds. `x-message-ttl=60000` **does not mean** the queue is deleted after 60 seconds without a consumer.

## 2. Diagram of the Two "Clocks"

~~~mermaid
flowchart TB
    subgraph QTTL["QUEUE TTL — queue lease"]
      Q["Queue is no longer in use"] --> QT{"Unused >= x-expires?"}
      QT -->|"No"| QA["Queue still exists"]
      QT -->|"Yes"| QD["DELETE ENTIRE QUEUE<br/>and messages inside"]
    end
    subgraph MTTL["MESSAGE TTL — message retention time"]
      M["Message enqueued"] --> MT{"Residence time >= effective TTL?"}
      MT -->|"No"| MA["Message still valid"]
      MT -->|"Yes"| MD{"Valid DLX exists?"}
      MD -->|"Yes"| DLX["Dead-letter via another exchange"]
      MD -->|"No"| DROP["Discard message"]
    end
~~~

The two clocks are independent. For instance, if a queue has both `x-expires=120000` and `x-message-ttl=30000`, a message can expire after 30 seconds while the queue remains, and the queue can only be deleted when it satisfies the unused condition for `x-expires`.

### 2.1. Quick Comparison

| Attribute | Queue TTL | Message TTL |
| --- | --- | --- |
| What expires | **Queue** | **Message** inside the queue |
| x-argument name | `x-expires` | `x-message-ttl` |
| Policy key | `expires` | `message-ttl` |
| Per-message property | None | `expiration`, numeric string in milliseconds |
| When counted | When the queue is **unused** for a period | While the message is held in the queue |
| Queue with active consumer | Not unused; does not expire due to queue TTL | Messages can still expire if they remain in the queue |
| Queue without consumer | Can expire after sufficient unused time | Messages still expire per TTL even while the queue exists |
| Consequence | Queue is deleted along with all its messages | Only expired messages are removed/dead-lettered |
| DLX applies | **Does not** dead-letter contents when the whole queue expires | **Yes**, if a matching DLX is configured |
| Value `0` | **Invalid**, must be positive | **Valid**, expires almost immediately if not immediately deliverable |
| Scope | Queue declaration or policy | Queue declaration/policy or per publication |
| Use cases | Temporary queues, RPC replies, cleaning up unused queues | Expiring commands, transient notifications, retry delays |

## 3. How Does Queue TTL Define an "Unused Queue"?

According to RabbitMQ documentation, a queue is considered **unused** during the TTL window if all of the following hold simultaneously:

- **No online consumers** are attached to the queue.
- The queue has **not been redeclared** recently (redeclaring renews the lease).
- **No `basic.get` calls** have been made against the queue during that period.

Once a queue has remained unused for at least `x-expires` milliseconds, RabbitMQ guarantees the queue will be deleted, **but does not promise deletion at the exact millisecond mark**.

~~~mermaid
stateDiagram-v2
    [*] --> Present: queue.declare
    Present --> Used: Consumer subscribed
    Used --> Present: Last consumer leaves
    Present --> Present: queue.declare or basic.get renews lease
    Present --> Expired: Unused for at least x-expires
    Expired --> Deleted: Broker cleanup
    Deleted --> [*]
~~~

The diagram is a conceptual behavioral model. Renewing the lease does not mean the broker re-emits all queue metadata; it simply explains why a queue may **never reach the unused duration** if an application keeps polling it with `basic.get`.

### 3.1. Commonly Misunderstood Activities

| Activity | Can it keep the queue from becoming unused? | Why |
| --- | --- | --- |
| Consumer remains subscribed | **Yes** | The queue is actively in use |
| Calling `queueDeclare` again | **Yes** | Renews the inactivity lease |
| `basicGet(queue, ...)` | **Yes** | Counts as using the queue |
| Having Ready messages but no consumer | **Not sufficient** to keep the queue | Backlogged messages do not mean the queue is in use |
| Publisher sends messages to the queue | **Not treated the same** as consumer/redeclare/basic.get | Do not rely on publish activity as lease renewal |
| Publisher confirm ACK | **No** | That confirms a publication |
| Consumer just disconnected, queue is durable | Queue can still be deleted after sufficient unused TTL | Durability does not override expiration policy |

**Dangerous consequence:** A queue can hold **thousands of Ready messages** and still be deleted if there are no consumers and no redeclare/`basic.get` calls for long enough. Queue expiration **does not move those messages to a DLX**.

### 3.2. Timeline Example

~~~text
00:00  queue "rpc.reply.abc" declared, x-expires=60000
00:30  No consumer, no basic.get, no redeclare
00:45  Client redeclares the same queue -> lease renewed
01:15  Not yet 60s unused since the redeclare
01:45+ Queue becomes eligible for expiration (actual deletion may occur later)
~~~

Times shown here are `mm:ss` offsets on a timeline, not local wall-clock time.

### 3.3. Is Queue TTL Suitable for Durable Business Queues?

RabbitMQ documentation notes that queue expiration **is typically only appropriate for transient (non-durable) classic queues**. For a durable work queue holding commands or events to be processed, setting `x-expires` just to "self-clean" is a **dangerous** design: if consumers stop longer than the TTL, the queue can be deleted together with its backlog.

A durable queue **is not protected from a queue-deletion policy configured by an operator or application**. For temporary RPC reply queues, prefer exclusive/autoDelete queues or a lifecycle-appropriate TTL; do not copy that configuration over to `payments.commands`.

## 4. Configuring Queue TTL with `x-expires`

RabbitMQ AMQP 0-9-1 optional queue argument:

~~~java
Map<String, Object> args = new HashMap<>();
args.put("x-expires", 60_000);

channel.queueDeclare(
    "lab.reply.tmp",
    true,   // durable: illustrates the lease; do not use for business queues
    false,  // exclusive
    false,  // autoDelete
    args
);
~~~

In this example, the queue can be deleted after being unused for at least 60,000 ms (60 seconds). A separate durable queue is used **for illustration only**, as RabbitMQ 4.x no longer accepts non-durable, non-exclusive classic queues as before. For actual RPC reply queues, prefer exclusive/server-named queues matching the lifecycle; for durable business queues, generally avoid setting `x-expires`. Make sure to import `java.util.Map` and `java.util.HashMap`; the full lab later uses isolated queue names.

### 4.1. Units and Valid Values

- `x-expires`/`expires`: **positive integer in milliseconds**.
- `60000` equals **60 seconds**.
- `0` is **invalid** for queue expiration.
- The queue is not deleted "on the dot at 60,000 ms," but becomes **eligible for deletion** after this unused period.
- The queue exists again only after **being redeclared**; consumers or publishers targeting a deleted queue name do not automatically restore the full intended topology.

### 4.2. Queue TTL vs. Queue `autoDelete`

| Mechanism | When Deleted? | When to Use |
| --- | --- | --- |
| `autoDelete=true` | When the last consumer leaves, after the queue has had at least one consumer per semantics | Queues tied to consumer lifecycle |
| `exclusive=true` | Bound to the owning connection and deleted when the connection closes | Private RPC reply/session queues |
| `x-expires=60000` | After at least 60 seconds unused | Cleaning up forgotten temporary queues |
| `durable=true` | Queue metadata survives broker restarts | Long-lived work queues (unless deleted by policy) |

These mechanisms can coexist; they do **not** replace one another. Exclusive/server-named queues are often ideal for reply queues, but unsuitable for retaining payment commands while consumers are offline.

## 5. Queue Expiration via Policy Instead of Hardcoding

If you have broker administration rights, RabbitMQ recommends using **policies** for TTL so it can be tuned flexibly without forcing all applications to redeploy and redeclare queues.

Unix shell example in a lab vhost, targeting **only** queues with a specific prefix:

~~~bash
rabbitmqctl set_policy "lab-reply-expiry" \
  "^lab[.]reply[.]" \
  '{"expires":60000}' \
  --apply-to queues \
  --priority 5
~~~

Meaning:

- `expires` is the policy key for **queue TTL** (not `message-ttl`).
- Regex `^lab[.]reply[.]` matches only the intended queues.
- `--apply-to queues` avoids applying to exchanges/streams.
- Policy priority resolves ties when multiple policies match, per RabbitMQ's precedence rules.
- Administrative permissions must be restricted; never change a broad `.*` policy in production without assessing affected queues.

### 5.1. Why Do Hardcoded x-Arguments Cause Operational Errors?

When a queue already exists, redeclaring it with a different `x-expires` or `x-message-ttl` can cause `PRECONDITION_FAILED` depending on equality checks, queue type, and version. Deleting the queue to change arguments can **wipe out the backlog**.

Policies can be changed at runtime, though changing TTL retroactively also has unintended impacts on existing messages. Use canary testing, inspect the effective policy, and evaluate cleanup timing.

## 6. Message TTL: How Long Each Message Is Retained in a Queue

Unlike queue TTL, message TTL measures how long a message may **be held in a queue before delivery**. There are two common ways:

1. **Per-queue message TTL**: all messages in the queue are governed by `x-message-ttl` or the `message-ttl` policy.
2. **Per-message TTL**: the publisher supplies the `expiration` property on `basic.publish`; different messages can have different lifetimes.

RabbitMQ guarantees **an expired message is never delivered to a consumer via `basic.deliver` or returned via `basic.get-ok`**. However, physical cleanup/dead-lettering can be delayed; see the **head-of-line** section.

### 6.1. Per-Queue Message TTL: `x-message-ttl`

~~~java
Map<String, Object> args = new HashMap<>();
args.put("x-message-ttl", 30_000); // 30s

channel.queueDeclare(
    "lab.payments.pending",
    true, false, false, args
);
~~~

Each message routed into this queue can wait at most 30 seconds under the effective TTL. The queue **stays intact** if messages expire.

### 6.2. Per-Message TTL: `expiration` Property

~~~java
AMQP.BasicProperties props =
    new AMQP.BasicProperties.Builder()
        .deliveryMode(2)
        .contentType("application/json")
        .messageId("evt-1001")
        .expiration("10000") // AMQP expiration must be a STRING
        .build();

channel.basicPublish(
    "payments.events", "payment.authorize",
    props, body
);
~~~

- `"10000"` means **10,000 ms = 10 seconds**.
- It is a **digits-only string** in `BasicProperties`; not integer `10000`, `"10s"`, or an ISO timestamp.
- The property applies to this publication; each queue that receives the routed publication tracks the message's TTL in that queue's context.
- `deliveryMode=2` selects persistent delivery, **and does not disable TTL**.
- The `expiration` field is not a consumer ACK timeout, HTTP request timeout, or dead-letter retry count.

## 7. When Multiple Message TTLs Apply: The Lower Threshold Takes Effect

A message can be sent to a queue that already has `x-message-ttl` while the message itself carries the `expiration` property.

**RabbitMQ picks the lower TTL value.**

| Queue message TTL | Publication `expiration` | Effective message TTL in queue |
| --- | --- | --- |
| `30000` | None | 30 seconds |
| None | `"10000"` | 10 seconds |
| `30000` | `"10000"` | 10 seconds |
| `5000` | `"10000"` | 5 seconds |
| `0` | `"10000"` | May expire immediately if not delivered instantaneously |
| Not configured | None | No TTL from these two mechanisms |

### 7.1. Example of One Publish via Fanout to Two Queues

~~~mermaid
flowchart LR
    P["Publisher message<br/>expiration=20000"] --> E["Fanout exchange"]
    E --> A["Queue A<br/>x-message-ttl=5000"]
    E --> B["Queue B<br/>x-message-ttl=60000"]
    A --> AC["A: effective TTL 5s"]
    B --> BC["B: effective TTL 20s"]
~~~

**Message TTL is evaluated per queue.** The same publication can expire in Queue A after 5 seconds while remaining valid in Queue B. Expiration in A does not automatically delete B's copy.

### 7.2. Does Queue TTL Participate in the Minimum Calculation?

**No.** `x-expires` measures queue inactivity, not message lifetime. If the queue is deleted due to `x-expires`, all messages inside vanish because of queue deletion; that is an **independent queue deletion outcome**, not `min(message TTL, queue TTL)` in the sense of message expiration.

## 8. Does TTL Reset on NACK/Requeue?

When a message has been enqueued and is later **requeued** due to `basicNack(...,true)` or channel closure, RabbitMQ preserves the message's **original expiry timestamp** according to TTL documentation.

Example:

~~~text
00:00 Message M enters queue, x-message-ttl=10000 (10s)
00:03 Consumer receives M
00:08 Consumer NACKs with requeue=true
00:10 M reaches its original expiry limit
~~~

NACK/requeue **does not grant another 10-second cycle starting at 00:08**. If you want a 10-second retry delay, use a dedicated retry/DLX queue or quorum delayed-retry rather than abusing requeue to reset TTL.

### 8.1. What About a Message Delivered to a Consumer Before TTL?

Message TTL applies to the time **a message sits in the queue before delivery**. It **is not a deadline for a handler that has already received the delivery**. If a consumer has received the message and takes a long time processing it, the broker does not automatically abort the business transaction merely because the queue deadline elapsed.

You need:

- Consumer-side processing timeouts if the business requires them.
- A business deadline in the event payload (e.g., `expiresAtUtc`) checked **before commit**.
- Manual consumer ACK after transaction, with idempotent handling on redelivery.
- Never treat `x-message-ttl` as a mechanism to cancel an in-flight HTTP call or database query.

### 8.2. TTL Equal to 0

`x-message-ttl=0` allows a message to be delivered immediately if a consumer is ready to receive it upon arrival at the queue; otherwise, the message expires. This is not `mandatory` and **does not emit `basic.return` when the message expires**; with a properly configured DLX, the message may be dead-lettered.

## 9. Message Expires While the Queue Remains: What Is DLX's Role?

Message TTL expiration is one of the **dead-letter events** supported by RabbitMQ. When a queue has a dead-letter exchange, the broker can republish expired messages through the DLX using the configured routing key.

~~~mermaid
flowchart LR
    PUB["Publisher persistent message"] --> MAIN["Work queue<br/>message TTL=30000"]
    MAIN -->|"Not expired, consumer present"| C["Consumer"]
    MAIN -->|"Expired"| CHECK{"DLX configured?"}
    CHECK -->|"Yes"| DLX["payments.dlx"]
    DLX --> DLQ["payments.expired.dlq"]
    CHECK -->|"No"| DROP["Discard message"]
~~~

### 9.1. Queue Expiration Is Completely Different

When **the entire queue** is deleted due to `x-expires`/`expires`:

~~~text
Queue Q unused >= x-expires
  => RabbitMQ deletes queue Q
  => all remaining messages inside are also deleted
  => remaining messages are NOT individually dead-lettered
~~~

This is stated **explicitly** in the RabbitMQ DLX Guide. **Do not use queue TTL to implement delayed retries**, because queue TTL does not forward contents to a DLX when the queue is deleted.

### 9.2. Dead-Letter Event Table

| Event | Can Dead-Letter? | Common `x-death.reason` |
| --- | --- | --- |
| Per-message expiration | Yes, if a valid DLX route exists | `expired` |
| Per-queue message TTL expiration | Yes, if a valid DLX route exists | `expired` |
| Consumer `basicNack(tag,false,false)` | Yes | `rejected` |
| Consumer `basicReject(tag,false)` | Yes | `rejected` |
| Queue length overflow with drop/head | Yes, if DLX is properly configured | `maxlen` |
| Quorum delivery limit exceeded | Yes, if DLX is configured | `delivery_limit` |
| **Queue itself expires due to `x-expires`** | **No** | No `x-death` for deleted contents |
| `basicNack(...,requeue=true)` | No (this is a requeue) | Does not produce a dead-letter event |

## 10. Why Can Expired Messages Still Appear in Queue Statistics?

An important detail in the RabbitMQ TTL Guide: **"expired"** and **"physically cleaned up / dead-lettered"** do not necessarily happen simultaneously.

### 10.1. Head-of-Line Expiration

With per-message TTL, an expired message **in the middle of a queue** can sit behind an unexpired message, waiting until it reaches the head of the queue to be deleted/dead-lettered.

~~~text
Queue:
  [A: expires after 60s]  [B: expires after 5s]  [C: expires after 5s]

After 10 seconds with no consumer:
  A has not expired yet.
  B and C have exceeded their TTL.
  B/C may not be cleaned up yet because they sit behind A.

RabbitMQ guarantees B/C will not be delivered once expired,
but Ready/bytes metrics may still count uncleaned entries.
~~~

According to current documentation:

- **Quorum queues** dead-letter expired messages when they reach the head of the queue.
- **Classic queues** dead-letter expired messages when they reach the head of the queue or when the queue receives notification of a policy change affecting it.
- With TTL applied **retroactively** to a queue with an existing backlog, discarding can be delayed until messages reach the head of the queue.
- After a policy change, expired messages may continue consuming resources and appearing in queue statistics.

### 10.2. Do Not Use Ready Count as Proof That Messages Have Not Expired

A dashboard showing `messages_ready=1000` when 400 messages are past TTL **does not prove RabbitMQ will still deliver those 400 messages**. They may simply be waiting for cleanup behind unexpired messages.

Conversely, do not use "the DLQ hasn't grown yet" as proof that TTL has not elapsed, because dead-lettering may not have fired yet if expired messages are stuck behind the head.

### 10.3. Why Can a Newly Applied TTL Policy Cause Load Spikes?

Lowering a `message-ttl` policy from one hour to 10 seconds on a queue with a large backlog can immediately render many messages expired **under the retention rule**, while cleanup/dead-lettering proceeds per queue mechanics and can produce a burst at the DLX/DLQ as messages are swept.

You should:

- Measure queue Ready, Unacked, bytes, and DLQ depth.
- Control consumer traffic and retention.
- Test the policy in a lab vhost / canary queue.
- Budget disk/network capacity for dead-letter bursts.
- Never expect the broker to free disk/RAM instantaneously after lowering TTL.

## 11. TTL and Consumer Delivery: Not a Replacement for Business Deadlines

Three kinds of limits are commonly confused:

| Limit | Target | Configured Via | Who Enforces It? |
| --- | --- | --- | --- |
| Queue TTL | Unused queue | `x-expires`/`expires` | RabbitMQ |
| Message TTL | Time-in-queue before delivery | `x-message-ttl`/`expiration` | RabbitMQ |
| Business deadline | Until when the operation is valid | Payload/header `deadlineUtc` | **Application** |
| Consumer processing timeout | How long the handler may run | App/runtime config | **Application** |
| Consumer ack timeout | Delivery unacked too long | Broker config/policy per version | RabbitMQ |

For example, `AuthorizePayment` is sent at 11:00:00 with a 15-second message TTL; the consumer receives it at 11:00:14 and performs a 10-second transaction. Broker TTL **does not interrupt** the transaction at 11:00:15. If the business requires completion before the deadline, the consumer must compare `deadlineUtc` **right before the side effect**.

### 11.1. Expiration Race

RabbitMQ may write a delivery to the socket while the message is still valid, yet by the time the Java callback receives the body, wall-clock deadline has passed. This is not a contract violation by the broker; preventing an expired message from being delivered after expiry detection is bounded by network timing.

Therefore, if **deadlines carry financial impact**, always validate the business deadline in the consumer; do not rely on TTL as the final gatekeeper.

### 11.2. Message Expiration Is Not a Global Lifetime

A publication fanned out to multiple queues can remain longer in another queue; when dead-lettered, the message is **republished to a target exchange**, changing its queue and routing context. If a system-wide deadline is needed, pass an immutable `expiresAtUtc` inside the event rather than relying on a single queue's TTL.

## 12. Configuring DLX for Message TTL

To retain expired messages for inspection, declare a dead-letter exchange and a valid routing target.

~~~mermaid
flowchart LR
    P["Publisher"] --> X["payments.exchange"]
    X --> MAIN["payments.pending<br/>message TTL=30000"]
    MAIN -->|"Expired"| DX["payments.dlx"]
    DX --> DLQ["payments.expired.dlq"]
    DLQ --> OBS["Observability / manual inspection"]
~~~

A queue can be configured with a DLX via:

- **Policy**: `dead-letter-exchange` and `dead-letter-routing-key`.
- **Queue declaration**: `x-dead-letter-exchange` and `x-dead-letter-routing-key`.

RabbitMQ recommends using **policies** in production because they can be modified without redeploying or migrating queues. When both x-arguments and a policy configure DLX, x-arguments **take precedence**.

### 12.1. Prefix-Based TTL + DLX Policy

Unix shell CLI example on a lab vhost:

~~~bash
rabbitmqctl set_policy "lab-payment-expiry" \
  "^lab[.]payments[.]pending$" \
  '{"message-ttl":30000,"dead-letter-exchange":"lab.payments.dlx","dead-letter-routing-key":"expired"}' \
  --apply-to queues \
  --priority 10
~~~

Before applying:

1. Create DLX exchange `lab.payments.dlx`.
2. Create durable DLQ `lab.payments.expired.dlq`.
3. Bind the DLQ to the DLX with key `expired`.
4. Verify configure/read/write permissions and the effective policy.
5. Only then publish test events.

**Never** apply a `.*` policy across an entire vhost unless you understand every affected queue.

### 12.2. DLX Is Not an Absolute Delivery Guarantee

A RabbitMQ DLX performs an internal broker republish and can fail if the target exchange does not exist, the binding is wrong, the target queue is unavailable, or quorum is lost. By default, dead-letter transfers do not always use internal publisher confirms, so **at-least-once cannot be assumed by default** across all queue types.

Quorum queues offer **at-least-once dead-lettering** when properly configured (strategy, overflow/policy, and release-specific prerequisites); this carries overhead and can produce duplicates at the target DLQ. Unconfirmed dead-lettered messages may continue consuming resources on the source queue.

### 12.3. TTL and Durable Delivery

A `deliveryMode=2` message in a durable queue can still expire under TTL — persistence only ensures survival across restarts **while still valid**. If the DLQ must preserve messages across restarts, use a durable target queue and matching delivery mode.

## 13. `x-death` Headers When a Message Expires

With AMQP 0-9-1, RabbitMQ records dead-letter history in the `x-death` header. When a message's TTL expires, typical fields include:

| Field | Meaning |
| --- | --- |
| `queue` | Queue the message left |
| `reason` | `expired`, `rejected`, `maxlen`, or `delivery_limit` |
| `count` | Number of death events compacted per queue/reason pair |
| `exchange` | Exchange prior to the relevant dead-letter event |
| `time` / appropriate metadata | Timestamp per version/protocol |
| `routing-keys` | Relevant routing keys |
| `original-expiration` | Initial expiration value when present, for tracing |

In addition, there are `x-first-death-queue`, `x-first-death-reason`, `x-first-death-exchange`, and `x-last-death-*` headers in RabbitMQ 4.x.

When dead-lettering, RabbitMQ **strips the AMQP 0-9-1 publication `expiration` property** so the message does not **repeat that same TTL in every subsequent target queue**; the original value may be preserved in death history metadata. Therefore, do not expect `getExpiration()` on the DLQ copy to still hold the old TTL intact.

### 13.1. `x-death` Is Not a Business Processing Counter

- `basicNack(requeue=true)` does not create a dead-letter event.
- Application republishing creates a new broker message with its own history.
- `x-death.count` does not prove how many times a consumer committed or wrote to a database.
- `x-death.reason=expired` only describes **message expiration** in a queue; it does not record queue deletion from `x-expires`.
- The broker can compact multiple death events per queue/reason pair to keep headers from growing indefinitely.

Deduplication must still rely on a business event ID and a transactional inbox, not on `x-death` as a primary key.

## 14. Comparing Configuration Cases Across a Timeline

Suppose:

~~~text
11:00:00  Queue Q is declared:
          x-expires=120000          (120s unused)
          x-message-ttl=30000       (30s message residence)
          DLX=payments.dlx

11:00:05  Message A enters Q, expiration="10000" (10s)
11:00:15  A reaches its message TTL limit (if undelivered)
11:00:35  Message B enters Q, no expiration
11:01:05  B reaches its 30s message TTL limit (if undelivered)
11:02:00+ Q may be deleted if unused for 120s since last use
~~~

**Note:** When Q is deleted depends on whether the queue has consumers, redeclarations, and `basic.get` calls. Publishing B into Q is not equivalent to `queueDeclare` or `basicGet` under RabbitMQ's lease criteria; do not treat publish timestamps as an automatic reset of queue TTL.

### 14.1. Notable Outcomes

- A can be dead-lettered after expiring even though queue Q remains.
- B can be dead-lettered after 30s even though queue Q remains.
- If Q is deleted due to queue TTL while still containing messages, **those remaining messages are not dead-lettered**.
- An online consumer keeps Q in use, yet messages waiting in Q still have TTL and can expire.
- Because cleanup is not instantaneous, observing DLQ growth can lag behind the logical TTL point.

### 14.2. Do Not Put `x-expires` on Queues Holding Unfulfilled Obligations

For example, queue `payments.commands` has 500 commands while Billing workers are down for more than 2 minutes. If the queue has `x-expires=120000` and receives no redeclare/`basic.get`, the entire queue could vanish along with all 500 commands **with no DLQ fallback**. Therefore, only apply queue TTL to genuinely ephemeral resources, or protect remaining messages via another durable source.

## 15. Java Client: Declaring Two Independent Queues for Verification

A lab program can create:

- `lab.ttl.message.<random>`: **durable classic queue**, `x-message-ttl=3000` and DLX routed to DLQ.
- `lab.ttl.queue.<random>`: **durable classic queue solely to demo expiration**, `x-expires=12000`, **no consumer**, and no polling.
- `lab.ttl.dead.<random>`: durable DLQ with no message TTL.
- `lab.ttl.dlx.<random>`: durable direct exchange, bound to the DLQ with key `expired`.

### 15.1. Observation Rules

1. Send `M` to the message-TTL queue and wait for publisher confirm.
2. After more than 3 seconds, read the DLQ with `basicGet`; this is a **different queue**, so it does not renew the queue-expiration demo's lease.
3. Send `Q` to the queue-TTL demo and wait for confirm.
4. Do not register a consumer and do not redeclare or call `basic.get` on the queue-TTL demo.
5. After more than 12 seconds, inspect this queue in Management UI/CLI, **avoiding continuous polling via `queueDeclare`/`basicGet`**.
6. Verify: message M can appear in the DLQ; when queue Q is deleted, message Q **does not appear in the DLQ due to queue expiration**.

These are **two separate test paths**; do not use the same queue both to test message TTL and to try proving queue TTL while polling it repeatedly.

## 16. Complete Java Client Lab: Message TTL → DLQ, Queue TTL → Delete

Java 11+, `com.rabbitmq:amqp-client` dependency, RabbitMQ at `localhost:5672`, lab credentials via environment variables. The program does not delete business queues or alter vhost-wide policies.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

public final class QueueVsMessageTtlLab {
    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String pass = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || pass == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(pass);

        String suffix =
            UUID.randomUUID().toString().replace("-", "");
        String messageQueue = "lab.ttl.message." + suffix;
        String queueLease = "lab.ttl.queue." + suffix;
        String dlq = "lab.ttl.dead." + suffix;
        String dlx = "lab.ttl.dlx." + suffix;

        try (Connection connection =
                 factory.newConnection("ttl-comparison-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                dlx, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(dlq, true, false, false, null);
            channel.queueBind(dlq, dlx, "expired");

            Map<String, Object> ttlArgs = new HashMap<>();
            ttlArgs.put("x-queue-type", "classic");
            ttlArgs.put("x-message-ttl", 3_000);
            ttlArgs.put("x-dead-letter-exchange", dlx);
            ttlArgs.put("x-dead-letter-routing-key", "expired");

            channel.queueDeclare(
                messageQueue, true, false, false, ttlArgs);

            // Durable queue TTL only to demonstrate whole-queue deletion.
            // Do not use x-expires for real payment/order work queues.
            Map<String, Object> leaseArgs = new HashMap<>();
            leaseArgs.put("x-queue-type", "classic");
            leaseArgs.put("x-expires", 12_000);
            // Attach DLX to verify: whole-queue expiry DOES NOT DLX.
            leaseArgs.put("x-dead-letter-exchange", dlx);
            leaseArgs.put("x-dead-letter-routing-key", "expired");

            channel.queueDeclare(
                queueLease, true, false, false, leaseArgs);

            channel.confirmSelect();

            AMQP.BasicProperties persistent =
                new AMQP.BasicProperties.Builder()
                    .deliveryMode(2)
                    .contentType("text/plain")
                    .build();

            channel.basicPublish(
                "", messageQueue, true, persistent,
                "MESSAGE-TTL-M".getBytes(StandardCharsets.UTF_8));

            channel.basicPublish(
                "", queueLease, true, persistent,
                "QUEUE-TTL-Q".getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(10_000L);
            System.out.println("CONFIRMED, suffix=" + suffix);

            // With no consumer, M typically expires at queue head
            // and is dead-lettered via DLX after about 3 seconds.
            Thread.sleep(5_000L);

            GetResponse dead = channel.basicGet(dlq, false);
            if (dead != null) {
                System.out.println(
                    "DLQ BODY=" + new String(
                        dead.getBody(), StandardCharsets.UTF_8));
                System.out.println(
                    "DLQ x-death=" +
                    dead.getProps().getHeaders().get("x-death"));
                channel.basicAck(
                    dead.getEnvelope().getDeliveryTag(), false);
            } else {
                System.out.println(
                    "DLQ has no message yet; check cleanup/timing.");
            }

            // DO NOT passiveDeclare, basicGet, or redeclare
            // queueLease while waiting for it to expire!
            Thread.sleep(10_000L);

            System.out.println(
                "CHECK queue lease with rabbitmqctl/UI: "
                + queueLease);
            System.out.println(
                "If expired: queue disappears; Q not dead-lettered.");
            System.out.println(
                "Lab DLQ queue: " + dlq);
        }

        // Each run uses new names. Clean up only in lab,
        // checking for unACKed messages before deleting.
    }
}
~~~

### 16.1. What the Program Can Observe

Assuming no other broker policy interferes, message M sits at the **head** of the message-TTL queue, so it is typically dead-lettered after about 3 seconds. Queue-lease Q has no consumer/redeclare/`basic.get` and after over 12 seconds unused becomes **eligible** for deletion.

Do not claim RabbitMQ must delete Q right at `12,000 ms` or that the DLQ message appears right at second 3; these operations have scheduling/cleanup timing.

### 16.2. Do Not Use `queueDeclarePassive` to Poll Queue TTL

`queueDeclarePassive(...)` checks queue state and can blur verification and lease behavior depending on version, while also throwing `NOT_FOUND` and **closing the channel** if the queue has already been deleted. The safe approach in a lab is to view the **Management UI/CLI** externally, or check **once** after the wait interval and treat channel closure as an expected outcome.

If RabbitMQ still shows the queue after 12 seconds, do not jump to a wrong conclusion: `rabbitmq.com/docs/ttl` states the broker **does not guarantee immediate deletion** upon reaching the unused threshold.

### 16.3. A Note on Demo `x-arguments`

The example uses x-arguments to teach the API; production should prefer broker policies for TTL/DLX. When changing arguments of an existing queue, redeclaring can fail with `PRECONDITION_FAILED`. Lab queues use a fresh UUID to prevent name/argument collisions.

## 17. Java Client: Per-Message Expiration and the Lower Bound

Suppose a queue has `x-message-ttl=10000`. The publisher creates two messages:

~~~java
AMQP.BasicProperties shortLived =
    new AMQP.BasicProperties.Builder()
        .messageId("evt-short")
        .expiration("2000") // lower than queue TTL: 2s
        .deliveryMode(2)
        .build();

AMQP.BasicProperties longLived =
    new AMQP.BasicProperties.Builder()
        .messageId("evt-long")
        .expiration("30000") // queue TTL 10s wins
        .deliveryMode(2)
        .build();

channel.basicPublish("", "lab.ttl.short", shortLived,
    "short".getBytes(StandardCharsets.UTF_8));

channel.basicPublish("", "lab.ttl.short", longLived,
    "long".getBytes(StandardCharsets.UTF_8));
~~~

This snippet assumes queue `lab.ttl.short` was already declared with `x-message-ttl=10000`. The messages will have effective TTLs of **2 seconds** and **10 seconds**, respectively. With differing per-message TTLs, an expired message can still sit behind an unexpired one; **do not design deadlines that depend on physical DLX cleanup speed**.

## 18. Spring AMQP: `QueueBuilder.ttl()` vs. `QueueBuilder.expires()`

Spring AMQP has two methods whose names are easily confused:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;

Queue messageExpiring = QueueBuilder
    .durable("lab.spring.ttl.messages")
    .ttl(30_000)                  // x-message-ttl: 30s for MESSAGES
    .deadLetterExchange("lab.spring.ttl.dlx")
    .deadLetterRoutingKey("expired")
    .build();

Queue unusedQueue = QueueBuilder
    .durable("lab.spring.ttl.temporary")
    .expires(120_000)             // x-expires: delete QUEUE if unused 120s
    .build();
~~~

This is a bean/Java configuration snippet; to use it in Spring Boot, declare them as `@Bean` methods in a `@Configuration` class along with matching DLX/bindings.

| Spring Method | RabbitMQ Optional Argument | Effect |
| --- | --- | --- |
| `QueueBuilder.ttl(30000)` | `x-message-ttl` | Messages expire after waiting at most 30s in queue |
| `QueueBuilder.expires(120000)` | `x-expires` | Queue deletes itself after 120s unused |
| `deadLetterExchange("name")` | `x-dead-letter-exchange` | Republishes expired/rejected messages to DLX |
| `deadLetterRoutingKey("expired")` | `x-dead-letter-routing-key` | Sets the routing key for the DLX |
| `QueueBuilder.durable(...)` | `durable=true` | Preserves queue metadata across broker restarts unless deleted by TTL |

**Production note:** When DLX/TTL policies are managed on the broker, do not simultaneously hardcode conflicting x-arguments in Spring Boot. Infrastructure policies must have a clear owner and migration plan.

## 19. Spring Boot: Complete Topology and Message Expiration

This Spring Boot example with `spring-boot-starter-amqp` creates three queues for the lab:

- `lab.spring.payments.pending`: **5-second message TTL**, dead-lettered to a DLQ.
- `lab.spring.payments.expired`: durable DLQ, no automatic TTL.
- `lab.spring.rpc.reply.temporary`: **30-second queue TTL**, solely for observing the unused lifecycle.

### 19.1. Declaring the Topology

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TtlTopologyConfiguration {

    @Bean
    DirectExchange paymentDlx() {
        return new DirectExchange(
            "lab.spring.payments.dlx", true, false);
    }

    @Bean
    Queue paymentPendingQueue() {
        return QueueBuilder
            .durable("lab.spring.payments.pending")
            .ttl(5_000) // message TTL
            .deadLetterExchange("lab.spring.payments.dlx")
            .deadLetterRoutingKey("expired")
            .build();
    }

    @Bean
    Queue paymentExpiredQueue() {
        return QueueBuilder
            .durable("lab.spring.payments.expired")
            .build();
    }

    @Bean
    Binding expiredBinding(
            Queue paymentExpiredQueue,
            DirectExchange paymentDlx) {
        return BindingBuilder.bind(paymentExpiredQueue)
            .to(paymentDlx)
            .with("expired");
    }

    @Bean
    Queue temporaryRpcReplyQueue() {
        // Durable for demo only; do not set x-expires
        // on a business work queue.
        return QueueBuilder
            .durable("lab.spring.rpc.reply.temporary")
            .expires(30_000) // unused queue TTL
            .build();
    }
}
~~~

**Important:** Spring `RabbitAdmin` can redeclare beans upon connect/reconnect. Redeclaring a queue with queue TTL renews its inactivity lease, which can prevent the queue from being deleted at the expected time. When testing `x-expires`, prevent the application from repeatedly inspecting/redeclaring the queue during the wait period.

### 19.2. Sending a Message with Per-Message TTL

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;

@Service
public class ExpiringPaymentPublisher {
    private final RabbitTemplate rabbit;

    public ExpiringPaymentPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void publish(String eventId, String payload) {
        MessageProperties props = new MessageProperties();
        props.setContentType(
            MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding("utf-8");
        props.setMessageId(eventId);
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setExpiration("2000"); // string milliseconds

        Message message = new Message(
            payload.getBytes(StandardCharsets.UTF_8), props);

        rabbit.send(
            "", "lab.spring.payments.pending", message);
    }
}
~~~

Because the queue message TTL is `5000 ms` and the publication `expiration="2000"`, the **effective TTL is 2000 ms**. With no consumer, the message expires and is dead-lettered if the DLX topology is healthy; **the queue is not deleted**.

### 19.3. Publisher Confirms Do Not Replace Business Deadlines

The Spring code above illustrates message TTL and does not yet verify broker receipt. For critical operations, enable `spring.rabbitmq.publisher-confirm-type=correlated`, use `CorrelationData`, mandatory returns, and a durable outbox. A publisher ACK does not stop a message from hitting TTL while sitting in the queue. The consumer must check `deadlineUtc` in the payload if the business effect has an independent deadline.

## 20. Delayed Retry: Must Use Message TTL, Not Queue TTL

A classic retry strategy routes messages through a **retry queue** with `x-message-ttl` and then DLX back to the work queue.

~~~mermaid
flowchart LR
    PUB["Publisher"] --> W["Work queue"]
    W --> C["Consumer"]
    C -->|"NACK requeue=false"| DX1["Work DLX"]
    DX1 --> R["Retry queue<br/>message TTL=10000"]
    R -->|"Message expires"| DX2["Retry DLX"]
    DX2 --> W
~~~

In this pattern:

1. The consumer hits a transient error and NACKs with `requeue=false`.
2. The work queue dead-letters to the retry exchange/queue per policy.
3. The message stays in the retry queue for 10 seconds.
4. When the **message expires**, the broker dead-letters it back to the work exchange/queue.
5. The consumer retries within its retry budget and idempotency rules.

**Never use `x-expires=10000` on a retry queue to implement a delay.** When the queue hits its unused TTL, the broker deletes **both the queue and its messages**, without dead-lettering remaining messages. The retry queue needs to stay alive throughout the delay.

### 20.1. Illustrative Topology

~~~text
Exchange: orders.work
Binding:  key order.command -> orders.work.queue

Work queue:
  x-dead-letter-exchange = orders.retry.exchange
  x-dead-letter-routing-key = retry.10s

Retry exchange:
  retry.10s -> orders.retry.10s

Retry queue:
  x-message-ttl = 10000
  x-dead-letter-exchange = orders.work
  x-dead-letter-routing-key = order.command
~~~

Production additionally needs an attempts budget, parking-lot DLQ, monitoring, queue durability, and cycle prevention. Never configure an unbounded retry loop without a termination condition.

### 20.2. Difference Between Delay and Exact Scheduling

If the same retry queue holds:

~~~text
A: TTL 60s, enqueued first
B: TTL 5s,  enqueued second
~~~

B can logically expire at second 5 yet not be physically dead-lettered because it **sits behind A**. Thus, a single retry queue mixing different per-message TTLs can experience delayed release.

Ways to mitigate:

- Use **multiple bucketed retry queues** with fixed `x-message-ttl` (5s/30s/5m).
- With quorum queues on supported versions, evaluate **native delayed retry** per RabbitMQ docs.
- For exact timing requirements, use a scheduler/job table/outbox and verify `notBefore` in the consumer.
- Avoid using queue TTL to implement delayed retries in any form.

### 20.3. Dead-Lettering Can Lose or Duplicate Messages

A DLX is an internal broker republish. The default mechanism may not guarantee data survival across target failures. Quorum queues offer an at-least-once DLX option under the right prerequisites, though retries can create duplicates at the target queue. Event IDs and idempotency remain the application's responsibility.

### 20.4. RabbitMQ 4.3+ Native Delayed Retry

RabbitMQ 4.3 supports native delayed retry for quorum queues; documentation recommends considering it because it avoids routing messages through multiple queues and eliminates certain risks of at-most-once dead-letter cycles. Do not assume quorum native delayed retry configuration applies to classic queues. Verify version, delivery counters, and policies.

## 21. TTL Does Not Preserve Business Event Ordering

~~~text
A: OrderCreated, enqueued 00:00, TTL=30s
B: OrderPaid,    enqueued 00:01, TTL=5s
~~~

B can expire earlier than A, then be dead-lettered or await cleanup. If the consumer relies on business version ordering, an expired message can create a **missing predecessor** in projections. Never rely on TTL to automatically enforce causal ordering.

Mitigations:

- Carry `aggregateId`/`aggregateVersion` and a version guard.
- Handle expired/aborted business events via a dedicated business flow.
- Do not treat arrival order in a DLQ as publish or commit order.
- Copies of one publication in multiple queues have independent TTLs; one subscriber expiring says nothing about another subscriber.
- With priority queues/quorum queues, understand expiration scanning across priority levels; do not promise a single exact cleanup order across all versions.

## 22. Queue TTL, Durability, and Backlog Loss Risk

A durable queue with `x-expires` can still be legitimately deleted under the unused policy even while holding persistent messages:

~~~text
00:00 payments.commands durable, x-expires=60000, no consumer yet
00:10 Publisher sends 500 persistent commands
01:05 Queue becomes unused >= 60s; RabbitMQ deletes queue
01:30 Consumer restarts: queue is already gone
~~~

Therefore, **never set `x-expires` on a critical business work queue** just to clean up "queues without consumers." To retain order/payment events across downtime, the queue must survive offline consumers, and the system must have a transactional outbox/reconciliation.

### 22.1. Spring Redeclaration Can Mask Data Loss

If a queue expires via TTL and Spring `RabbitAdmin` redeclares the queue bean with the same name, the Management UI may display a **new, empty** queue. Seeing the queue name present during an inspection does not prove old messages were preserved. Check queue deletion events, message IDs, publisher confirms, outbox, and DLQ.

### 22.2. When to Choose Other Temporary Queue Types?

| Mechanism | When to Use | Pitfall |
| --- | --- | --- |
| Direct Reply-To | Supported RPC response pattern | Not a durable work queue |
| Exclusive server-named queue | Connection-scoped RPC session | Connection closes → queue is deleted |
| Auto-delete queue | Temporary subscription tied to consumer lifecycle | Queue lost when last consumer leaves |
| `x-expires` | Cleaning up unused/orphaned queues | Queue TTL deletes all messages, no DLX |
| Durable queue without `x-expires` | Work queues that must preserve backlog offline | Needs DLQ/retention and capacity planning |

## 23. Classic/Quorum Queues and Storage Do Not Disable TTL Semantics

| Aspect | Classic | Quorum |
| --- | --- | --- |
| Message TTL | Yes | Yes |
| Expired-message DLX | At head or policy-change event | When reaching queue head per docs |
| Storage | Disk-backed per classic semantics | Replicated log/quorum |
| Default DLX | Not at-least-once by default | Can enable at-least-once when prerequisites met |
| Delayed retry | TTL retry queues/DLX or scheduler | Native delayed retry in supported versions |
| Queue TTL for business queues | Usually inappropriate | Also inappropriate for business backlog retention |
| Message ordering | FIFO with concurrency/priority/requeue exceptions | Priority/return semantics per version |

Quorum replication **does not prevent legitimate queue/message deletion from TTL**. With at-least-once DLX, expired messages can continue consuming resources on the source until the target confirms; storage/quorum health and disk alarms still require monitoring.

### 23.1. Business Deadlines Are Independent of Broker Cleanup

A consumer that received a message before TTL can still be processing it. The deadline passing while the handler runs does not abort the transaction. For payments/bookings, check `deadlineUtc`/operation state in the database before executing side effects rather than using queue TTL as a business timeout.

## 24. Publisher Confirms, Consumer ACK, and Message TTL Are Three Independent Layers

A persistent message enters a durable queue, the publisher receives confirm ACK, yet the message expires under TTL before any consumer receives it. This **does not violate publisher confirms**: the broker accepted the publication, and then the queue applied its retention policy.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as Durable queue
    participant DLX as Dead-letter exchange
    participant D as Dead-letter queue
    participant C as Consumer
    P->>Q: Publish M (persistent, TTL=5000)
    Q-->>P: Publisher confirm ACK
    Note over Q: No consumer, TTL elapsed
    Q->>DLX: Republish expired M
    DLX->>D: Route M, x-death=expired
    Note over C: No basic.deliver M from source queue
~~~

| Mechanism | What It Tells You | What It Does Not Guarantee |
| --- | --- | --- |
| Publisher confirms | How far the broker accepted the publication | Message won't expire afterward |
| Mandatory returns | Whether the publication routed to a queue per semantics | Consumer received/processed it |
| Message TTL | How long the broker may retain the message in the queue | Business deadline or exact DLX cleanup time |
| DLX | How an expired/rejected message leaves the source queue | At-least-once across all queue types/failure modes |
| Consumer manual ACK | Handler settled the delivery | No duplicate side effects if transaction/ACK race occurs |
| Outbox/inbox | Publisher recovery and idempotent processing | Whether TTL settings match business requirements |

### 24.1. An Event With a Deadline That No Consumer Receives

If a payment command expires and the DLX fails, the business workflow can stall. For critical commands, you need:

- An outbox at the producer as the authoritative source.
- A business deadline/operation ID in the DB.
- A DLQ with proper retention, transfer guarantees, and monitoring.
- A reconciliation job detecting commands with no outcome.
- Consumer idempotency when replaying the same event ID.
- A plan to handle expired commands instead of retrying forever.

**Do not treat TTL as an automatic "Expired" event notifier** unless a DLQ/consumer/job explicitly produces that event.

## 25. Observing via Management UI and CLI

In the RabbitMQ Management UI (typically `http://localhost:15672` in labs):

1. Select the right **virtual host**.
2. Open **Queues and Streams**, inspect `x-expires`, `x-message-ttl`, DLX arguments, and queue type.
3. Inspect **effective policies**: `expires` differs from `message-ttl`.
4. Check consumer count; if an online consumer exists, the queue is not unused.
5. Check bindings between DLX and DLQ.
6. Open the DLQ and inspect `x-death` and `x-first-death-reason` headers.
7. Compare Ready/Unacked against message TTL and potential delayed cleanup.
8. Check broker logs/management audit for queue deletion/redeclare events if a queue vanishes or turns unexpectedly empty.

Reference CLI commands for a Compose service named `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues name durable auto_delete consumers messages_ready messages_unacknowledged
docker compose exec rabbitmq rabbitmqctl list_policies
docker compose exec rabbitmq rabbitmqctl list_exchanges name type durable
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmq-diagnostics status
~~~

Actual fields/commands and vhost options vary by version; check help output. When testing queue TTL, **do not repeatedly call `basic.get`/`queue.declare` on that queue**: monitoring operations can renew the queue's inactivity lease and invalidate the test.

### 25.1. Suggested Metrics

| Metric | Why It Matters |
| --- | --- |
| Queue count by temporary prefix | Detects orphaned queues and cleanup behavior |
| Ready/Unacked, queue bytes | Tracks backlog and storage; uncleaned expired entries may still count |
| Expired-message DLX count | Number of messages routed via DLX with `reason=expired` |
| DLQ Ready and oldest age | Detects unprocessed expired events |
| Publisher confirm ACK/NACK/UNKNOWN | Separates publish outcomes from expirations |
| Consumer ACK/reject | Separates processed messages from expired ones |
| Queue deletion/redeclare events | Diagnoses queue TTL deleting backlogs |
| Disk/memory alarms | Delayed cleanup and DLX increase resource pressure |
| Business expired operations | Count of workflows past deadline in the database |

Metric names are **suggestions**, not all built-in RabbitMQ metrics. Log message IDs/death metadata with PII controls, and do not stuff event IDs into high-cardinality Prometheus labels.

## 26. Verifiable Hands-On Labs

### 26.1. Lab A — Queue TTL: Deleting a Queue When Unused

1. Set up a dedicated lab broker/vhost; never use production.
2. Create a **uniquely named queue** with `x-expires=10000`, **no consumer**.
3. Publish a persistent message to it and wait for publisher confirm.
4. Do not call `basic.get` or redeclare the queue during the wait period.
5. After more than 10 seconds, check the queue name via CLI/UI outside the publisher flow, avoiding continuous polling.
6. Accept that deletion can happen **later than 10 seconds**, as the broker does not guarantee exact cleanup timing.
7. Once the queue disappears, verify the message inside **is not in the DLQ solely from queue expiration**.
8. Record findings; do not clean up other queues in the environment.

### 26.2. Lab B — A Queue With a Consumer Does Not Become Unused

1. Create another queue with `x-expires=5000`.
2. Subscribe a consumer and keep the subscription online for more than 5 seconds.
3. Observe that the queue still exists, even when empty.
4. Cancel the consumer and avoid further redeclares/`basic.get`.
5. After at least 5 seconds unused plus cleanup time, observe that the queue can be deleted.
6. Note the difference between an "empty queue" and an "unused queue."

### 26.3. Lab C — Message TTL: Expiry and DLX

1. Create queue `lab.ttl.messages` with `x-message-ttl=3000` and a DLX bound to a DLQ.
2. Do not attach any consumer to the source queue.
3. Publish a persistent message with an event ID using publisher confirms.
4. Wait past 3 seconds plus scheduling time.
5. Verify the message appears in the DLQ with `x-death.reason=expired`.
6. Confirm the **source queue still exists**.
7. Ensure the DLQ is not deleted by `x-expires` if audit retention is desired.
8. If missing from DLQ, inspect queue head, policies, DLX binding, and broker logs.

### 26.4. Lab D — Per-Message TTL Shorter Than Queue-Wide TTL

1. Create a queue with `x-message-ttl=10000` and a DLX.
2. Publish A with `expiration="2000"`.
3. Publish B with `expiration="30000"`.
4. By the min rule, A's effective TTL is 2 seconds and B's is 10 seconds.
5. Observe and record theoretical DLX times versus actual cleanup times.
6. Try reversing enqueue order: a short-TTL message behind a long-TTL message can see delayed cleanup.
7. Do not assert that the DLX callback fires at millisecond 2,000 sharp.

### 26.5. Lab E — Requeue Does Not Reset TTL

1. Queue with 10-second message TTL, manual-ACK consumer, and DLX.
2. Send a message with a stable event ID.
3. Consumer receives at around second 3 and calls `basicNack(requeue=true)` at second 8.
4. Observe the message does not receive "another fresh 10 seconds" from requeue time.
5. When the expired message reaches cleanup, the DLQ can receive it.
6. Avoid hot loops; bound NACKs and log receive/requeue events.
7. Use a business deadline in the payload if the domain requires aborting work after an absolute timestamp.

### 26.6. Lab F — Retroactive TTL Policy Change

1. Create a canary queue with a small backlog and no production DLX.
2. Send messages with staggered enqueue times.
3. Apply a `message-ttl` policy smaller than the age of existing messages.
4. Observe that expired messages may **not be cleaned up immediately** if sitting behind an unexpired queue head.
5. Optionally run a lab consumer so the queue advances to the head and cleans up.
6. Record Ready/Unacked/DLQ changes; delete the lab policy when done.
7. Never apply broad policies across hundreds of production queues as an experiment.

### 26.7. Results Recording Sheet

| Case | Configuration | Queue Still Exists? | DLQ Has Message? | Explanation |
| --- | --- | --- | --- | --- |
| Unused queue TTL | `x-expires=10000` | Likely no | **No** from queue expiration | Queue deleted |
| Queue TTL with consumer | `x-expires=5000` | Yes | Does not trigger DLX automatically | Queue still in use |
| Message TTL + DLX | `x-message-ttl=3000` | Yes | Yes if DLX works | Only message expires |
| Short per-message TTL | `expiration="2000"` | Yes | Yes upon cleanup | Min TTL |
| Requeue | Original TTL 10s | Yes | Depends on expiry time | Does not reset expiry |
| Retroactive policy | Reduced `message-ttl` | Yes | May be delayed | Head-of-line |

## 27. Troubleshooting by Symptom

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Queue disappears after downtime | `x-expires` policy/x-argument, `autoDelete`, `exclusive`, or admin delete | Queue arguments, policies, audit |
| Queue vanished but DLQ is empty | **Queue TTL does not dead-letter contents** | Check `expires` vs. `message-ttl` |
| Queue persists despite low `x-expires` | Online consumer, redeclare, or continuous `basic.get` | Consumer count, client activity |
| Queue unused past TTL yet still visible | Cleanup is not instantaneous | Keep observing; do not poll the queue |
| Messages vanish from queue while queue stays | `message-ttl`, consumer ACK, max-length, purge | TTL policy, DLX/death reason, ACK logs |
| Messages expired yet Ready remains high | Head-of-line / retroactive policy | Queue head, per-message TTL, cleanup timing |
| DLQ stays flat after message TTL | Misbound DLX, unavailable target, expired entries not at head | Topology, broker logs, queue type |
| `x-death.reason=expired` yet `expiration` property null | Broker stripped `expiration` during DLX | Check `x-death` and `original-expiration` |
| Spring queue disappears then reappears empty | `RabbitAdmin` redeclare after TTL | Connection/redeclare logs |
| 10s retry is inaccurate | TTL cleanup/head-of-line/scheduler | Use retry buckets / native delayed retry |
| Consumer still processes past deadline | TTL does not abort already-delivered messages | Validate `deadlineUtc` in consumer |
| Queue arguments change closes channel | `PRECONDITION_FAILED` on mismatched redeclare | Policy vs. x-arguments, queue migration |
| DLQ fills disk | Expiry burst and missing retention/consumer | DLQ age, message size, disk alarms |
| Quorum queue DLX fails to forward | Target unavailable/no quorum | Quorum health, source DLX pending |
| Producer ACKed yet consumer never saw message | Expired after ACK, routing, or consumer ACK | Confirms, TTL, DLX, bindings |

### 27.1. "Lost Event" Investigation Runbook

1. Locate `eventId` in the producer/outbox.
2. Check publisher confirms ACK/NACK/UNKNOWN and routing key.
3. Determine whether the queue was **deleted** or merely **empty of messages**.
4. Inspect `expires`/`x-expires` and consumer count/redeclare/`basic.get`.
5. Inspect `message-ttl`/`x-message-ttl` and publication `expiration`.
6. Inspect DLX exchange/binding/DLQ and `x-death.reason`.
7. Check consumer ACK, TTL races, broker restarts, and classic/quorum queue state.
8. Reconcile business deadline/operation state; replay only with idempotency.

## 28. Anti-Patterns That Easily Lose Data

| Anti-Pattern | Risk | Alternative |
| --- | --- | --- |
| Setting `x-expires` on a payment work queue | Queue and backlog deleted when consumers go offline | Durable queue with no queue TTL |
| Using `x-expires` for delayed retry | Deletes the retry queue without DLXing messages | `x-message-ttl` + DLX |
| Confusing `QueueBuilder.expires()` and `ttl()` | Deletes the wrong thing | Write explicit config unit tests |
| Polling `basic.get` every second to check queue TTL | Renews inactivity lease | Monitor via CLI/UI outside queue operations |
| Treating TTL as millisecond-accurate | Cleanup can lag | Business deadline and scheduler |
| Using `expiration="10s"` | Invalid AMQP format | Milliseconds string `"10000"` |
| Assuming persistent messages never expire | Messages still expire per policy | Distinguish storage from retention |
| Assuming only empty queues are deleted by queue TTL | Queues with Ready messages can still be deleted | Understand "unused" |
| Assuming `durable` overrides `x-expires` | Durability does not block queue deletion | Never put queue TTL on work queues |
| Changing vhost-wide policy untested | Retroactive expiry and DLQ bursts | Prefix scoping / canary / rollback |
| Hardcoding DLX in app alongside broker policy | Hard-to-govern precedence rules | Single topology owner |
| Omitting DLX when expired commands need tracking | Silent workflow loss | DLQ + reconciliation |
| Treating `x-death.count` as global retry attempts | Miscounts logical retries | Business attempt state |
| Mixing wildly different per-message TTLs in one retry queue | Head-of-line delay | Buckets / native delay |
| Forgetting DLQ durability and broker storage health | Failure evidence lost across issues | Quorum/retention/monitoring |
| Ignoring deadlines in consumer | Handler proceeds past business expiration | Validate deadline before side effects |

## 29. Review Questions

1. How does `x-expires` differ from `x-message-ttl`?
2. Is queue TTL measured from queue creation or from when the queue becomes unused?
3. What three conditions jointly define an "unused" queue?
4. Can `basic.get` and redeclaration affect a queue's TTL?
5. If a queue holds 100 Ready messages and has no consumer, can it still be deleted by queue TTL?
6. Does queue expiration dead-letter those 100 messages?
7. Is `x-expires=0` valid? What about `x-message-ttl=0`?
8. What type and unit is the Java Client `expiration` property?
9. Queue message TTL is 30 seconds, publication `expiration` is 10 seconds: what is the effective TTL?
10. Does one publication routed to two queues with different TTLs expire simultaneously in both?
11. On `basicNack(requeue=true)`, does the original expiry timestamp reset?
12. Does TTL automatically abort a consumer taking too long to process a message?
13. Why can expired messages still appear in queue statistics?
14. What head-of-line effect impacts DLX when messages have different TTLs?
15. Why is seeing no DLQ growth insufficient proof that messages have not expired?
16. What is the usual `x-death.reason` when message TTL expires?
17. Why does a dead-lettered message no longer carry its initial `expiration` property?
18. If Spring `RabbitAdmin` redeclares a queue, can the queue expiration lease change?
19. How does `QueueBuilder.ttl()` differ from `expires()`?
20. Why shouldn't queue TTL be used for a payment command queue with a backlog?
21. Should a delayed retry queue use `x-message-ttl` or `x-expires`?
22. Why might a TTL retry queue not act as an exact scheduler?
23. Does TTL replace publisher confirms?
24. Why do `durable` + `persistent` + `confirm` still not stop messages from expiring under TTL?
25. With quorum at-least-once dead-lettering, how does an unavailable target affect the source queue?
26. If a queue vanishes and reappears empty, what should you investigate?
27. For business deadlines, what must the application do beyond RabbitMQ TTL configuration?
28. How do you test queue TTL without accidentally renewing its lease?

## 30. Production Checklist

- [ ] Distinguished queue lease/inactivity from message residence TTL.
- [ ] `x-expires` applied only to genuinely ephemeral queues holding no unfulfilled business obligations.
- [ ] Aware that a queue **need not be empty** to be deleted when unused.
- [ ] Never using queue TTL for delayed retries.
- [ ] Verified `x-expires > 0` and units in milliseconds.
- [ ] Verified `x-message-ttl >= 0` and `expiration` as a numeric millisecond string.
- [ ] Understood that when queue-wide and per-message TTL both apply, the **lower** value wins.
- [ ] Understood that TTL is preserved on requeue; original expiry does not reset.
- [ ] Accounted for delayed cleanup / head-of-line with per-message TTL.
- [ ] Business deadline stored in payload/DB whenever events have absolute cutoffs.
- [ ] Consumers check deadline/operation state before business side effects.
- [ ] DLX/DLQ configured whenever expired commands or evidence must be kept.
- [ ] Verified DLX target existence, bindings, and permissions.
- [ ] Understood that **queue expiration does not dead-letter contents**.
- [ ] Appropriate DLQ retention, disk budget, and consumer/reconciliation process in place.
- [ ] Outbox/inbox/idempotency present for retries and lost publisher confirms.
- [ ] Never confusing `x-death` with logical retry count.
- [ ] Tested policy precedence, queue arguments, and TTL change migrations.
- [ ] Checked whether Spring `RabbitAdmin` auto-redeclare interferes with queue leases.
- [ ] Selected classic/quorum queues and dead-letter safety matching the failure model.
- [ ] Designed delayed retries using TTL buckets or native delayed retry.
- [ ] Monitoring configured for expiry events, queue deletions, DLQ depth, and oldest age.
- [ ] Broker resource alarms and queue retention alerts configured.
- [ ] Never testing canary TTL changes on production queues without a rollback plan.
- [ ] Practiced both outcomes: message expires while queue remains; queue expires and contents do not DLX.

## 31. Conclusion

**Queue TTL and message TTL are two distinct tools:**

1. **Queue TTL** (`x-expires` or `expires` policy) deletes the **queue when unused long enough**. The queue need not be empty; upon deletion, messages inside **are not dead-lettered**.
2. **Message TTL** (`x-message-ttl`, `message-ttl` policy, or `expiration` property) caps how long **a message waits in the queue**. Expired messages are not delivered and can be dead-lettered if a valid DLX exists.
3. When both queue-wide and per-message TTL apply, RabbitMQ picks the **lower value**. Queue TTL does not enter that minimum calculation.
4. Requeue does not automatically reset the original expiry, and physical cleanup can lag due to head-of-line blocking.
5. **Never use queue TTL as a retry delay**; use message TTL/DLX or delayed retry native to the queue type/version.
6. Publisher confirms, consumer acknowledgements, persistent messages, and quorum replication do not disable TTL.
7. For critical business flows, use outbox/inbox, business deadlines, and reconciliation rather than expecting broker TTL to replace the entire workflow.

A sound RabbitMQ design knows **which object is expiring**, what data gets deleted, whether a DLX exists, when to retry, and what evidence must be kept for investigation.

### Official References

- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [Spring AMQP — Configuring the Broker (QueueBuilder)](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
