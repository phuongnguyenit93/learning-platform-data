# Queue Length Limits Combined With TTL and Dead Lettering

During a flash sale, a notification service generates 1,000 messages/second while consumers only process 600 messages/second. RabbitMQ can buffer the difference in a queue for later processing. However, if the publisher keeps sending at high speed, the queue grows endlessly, consuming more memory/disk and causing notifications to arrive too late. Setting `max-length=1000` stops unbounded queue growth, but **which messages get evicted?** If older messages are dropped, do they move to a DLQ? If a message exceeds its TTL before the queue fills up, does its failure history record `expired` or `maxlen`? And what happens when a queue is already full while publishers have confirms enabled?

This problem combines **three distinct mechanisms**:

- **Queue length limit**: bounds the number of messages or total body bytes queued waiting in the queue.
- **Message TTL**: defines how long a message is allowed to wait before expiring.
- **Dead lettering**: routes messages leaving a queue due to expiry, length limits, or rejection through a **dead-letter exchange (DLX)** when configured properly.

Together, they **do not guarantee end-to-end delivery**, **do not replace admission control**, and **cannot automatically place every expired message into a durable DLQ** if the target topology is unsafe.

This lesson belongs to the **TTL and Dead Lettering** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**: building asynchronous messaging systems with RabbitMQ in Java/Spring AMQP, mastering exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations. All examples target **AMQP 0-9-1**; behaviors specific to queue types or versions are noted explicitly.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `max-length`, `max-length-bytes`, **message TTL**, and **queue TTL**.
2. Accurately compare the three overflow modes: `drop-head`, `reject-publish`, and `reject-publish-dlx`.
3. Explain **ready vs. unacknowledged**, and why `max-length=100` does not cap total in-flight work across the system at 100.
4. Understand how TTL and length limits trigger dead-lettering with **`x-death.reason=expired`** or **`maxlen`**.
5. Design exchanges/bindings/DLQs to prevent losses from missing DLX routes, full DLQs, bad permissions, or dead-letter cycles.
6. Choose separate policies for **droppable data** vs. **must-deliver business commands**.
7. Apply limits via **policies/operator policies** and know when to use `x-arguments` in labs.
8. Write and run RabbitMQ Java Client/Spring AMQP examples featuring **publisher confirms, manual consumer ACKs, and `x-death` inspection**.
9. Build tests for overflow, expiry, partial routing, quorum queues, and overload mitigation runbooks.

## 2. The Big Picture: Full Queue, Expiring Messages, Evicted Messages

~~~mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| E{"Main Exchange"}
    E --> Q[("orders.work.q<br/>max-length + message TTL")]
    Q -->|"deliver"| C["Consumer<br/>manual ACK"]
    C -.->|"ACK after commit"| Q
    Q -->|"maxlen / expired / rejected"| D{"Dead-letter exchange"}
    D --> F[("orders.failed.q<br/>monitoring + replay")]
    E -.->|"Publisher confirm ACK/NACK"| P
~~~

In this diagram, ACK/confirm arrows represent **logical client–broker signals**, not RPC calls sent to the queue object directly. Publisher confirms and consumer ACKs are **two independent confirmation layers**.

A message can exit along several paths:

| Condition | Possible Outcome | Meaning |
| --- | --- | --- |
| Room available, within TTL | Message sits in Ready or is delivered to consumer | Waiting / processing |
| Consumer ACKs after success | Broker completes delivery | Does **not** prove DB commit unless code ACKs post-commit |
| **TTL expires while waiting** | Message evicted or dead-lettered if valid DLX exists | `reason=expired` |
| **Queue full, `drop-head`** | Message at head evicted/dead-lettered to admit new message | `reason=maxlen` if dead-lettered |
| **Queue full, `reject-publish`** | New publish attempt may be rejected; publisher confirm **NACK** | Publisher must hold event source for retry/throttling |
| **Queue full, `reject-publish-dlx`** | Newly published message is rejected and dead-lettered per **classic queue** config | Does not apply identically to quorum queues |
| Consumer rejects/nacks with `requeue=false` | Message dead-lettered if DLX available | `reason=rejected` |

**When multiple conditions collide, never assume an absolute ordering between `expired` and `maxlen`.** The actual reason depends on when RabbitMQ evaluates the message, TTL mode, queue state, queue type, and internal scheduling. Isolate trigger conditions whenever testing a specific reason.

## 3. What Do Queue Length Limits Actually Count?

RabbitMQ supports two length bounds, used individually or together:

- `max-length`: maximum **N messages** within scope.
- `max-length-bytes`: total length of **message bodies** in bytes. This is not total memory of AMQP properties, indexes, internal structs, or broker RAM.

On **classic queues**, length limits count **ready messages** (awaiting delivery), **excluding** messages already delivered to consumers and still unacknowledged. On **quorum queues**, limits also count certain additional states such as **delayed messages** and **dead-lettered messages awaiting target confirmation via at-least-once dead lettering**. Consumer `unacknowledged` messages are **not** counted toward length limits per documentation.

| Message State | Classic max-length | Quorum max-length | Must Still Monitor? |
| --- | --- | --- | --- |
| Ready | **Counted** | **Counted** | Yes |
| Delivered, **unacknowledged** | No | No | **Yes** |
| Quorum delayed retry (where supported) | Not applicable as quorum | May be **counted** | Yes |
| Quorum awaiting at-least-once DLX confirm | Not applicable | **Counted** | Yes |
| ACKed, deleted | No | No | Per business audit |

Example: **classic `max-length=3`** with consumer **`prefetch=20`**:

~~~text
Consumer holds 20 unacked messages.
Queue holds 3 ready messages.

max-length=3 is still satisfied,
yet total unfinished work is 23 messages.
~~~

**Never treat `max-length` as a promise that "the system never holds more than N tasks".** Queue length limits do not replace **prefetch, consumer concurrency, worker pools, outboxes, or downstream in-flight work caps**.

## 4. Message Count Budget vs. Byte Budget

Suppose a queue receives highly uneven message body sizes:

| Message | Body Size |
| --- | ---: |
| A | 2 KiB |
| B | 2 KiB |
| C | 2 MiB |
| D | 256 KiB |

`max-length=4` admits all four messages by count, totaling roughly **2.26 MiB** of body bytes. Swapping one body to 20 MiB still leaves only four messages while drastically altering memory/disk pressure.

Therefore, configure **both count and byte budgets** when payload sizes vary widely:

~~~text
max-length       = 1000 messages
max-length-bytes = 10485760 bytes (10 MiB message body)
~~~

Whichever effective limit is hit first triggers the `overflow` policy per queue type. **Neither limit equals JVM heap limits, RabbitMQ memory alarms, or persistent volume capacity.**

### Initial Backlog Estimation Formula

Given a steady arrival rate `λ_in` and completion ACK rate `μ`, if `λ_in > μ` for duration `T` seconds:

\[
B_{\text{growth}} \approx (\lambda_{\mathrm{in}}-\mu)T
\]

For example, **600 messages/second arriving**, **400 messages/second completed**, sustained for **60 seconds**:

\[
B_{\text{growth}} \approx 200 \times 60 = 12\,000\;\text{messages}
\]

With `max-length=1000`, the queue cannot absorb 12,000 excess messages: the broker will **drop/dead-letter or reject** per policy well before the burst ends. Any system requiring **zero lost business outcomes** needs matching **admission control, outboxes, and scaling capacity**.

## 5. `drop-head`: Accept New Messages, Evict the Head

This is the default overflow behavior whenever a length limit is set without overriding mode: RabbitMQ evicts or dead-letters messages **at the head of the queue** (oldest under queue semantics) to make room for incoming arrivals.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as work.q, max-length=3
    participant DLX as Dead-letter exchange
    P->>Q: Publish M1
    P->>Q: Publish M2
    P->>Q: Publish M3
    P->>Q: Publish M4 (exceeds limit)
    Q->>DLX: Dead-letter M1 (reason=maxlen) if DLX set
    Note over Q: Ready holds M2, M3, M4
    Q-->>P: Publisher confirm may ACK M4
~~~

**Upside:** retains freshest updates and sheds potentially stale state. Fits **telemetry/snapshots/best-effort notifications** when contracts allow dropping older items.

**Risk:** if `M1` is a **payment command**, dropping `M1` while returning a confirm ACK for `M4` violates reliability expectations. A publisher confirm ACK for a newer message **never notifies the publisher that an older message was just drop-headed**.

If **no valid DLX is configured**, evicted messages can be **discarded outright**. If a DLX exists, eviction performs **dead-lettering**: verify target queue, storage, routing, and forwarding guarantees. `drop-head` does not mean RabbitMQ automatically guarantees the old message lands safely in a DLQ.

## 6. `reject-publish`: Refuse Excess Publishes and Signal the Publisher

With `overflow=reject-publish`, once the queue reaches its limit, the broker **rejects new publishes** to that queue instead of drop-heading existing messages.

~~~mermaid
sequenceDiagram
    participant P as Publisher with confirms
    participant B as RabbitMQ
    participant Q as work.q, max-length=3
    P->>B: Publish M1, M2, M3
    B->>Q: Enqueue
    P->>B: Publish M4 while queue is full
    B-->>P: Publisher confirm NACK for rejected attempt
    Note over P: Keep M4 in outbox and apply backoff
~~~

**Never confuse publisher confirm `basic.nack` with consumer `basicNack`.** One reports the outcome of a publish attempt; the other instructs the broker whether to requeue or dead-letter a delivered message.

Publisher applications should:

1. Enable **publisher confirms** and cap outstanding unconfirmed attempts.
2. On receiving **NACK**, record reason/error class if signaled and preserve `eventId`/outbox entry.
3. On **timeout/connection drop**, record **UNKNOWN** because the broker may still have accepted it; never assume definite rejection.
4. Retry with **exponential backoff + jitter** to avoid a retry storm while the queue remains full.
5. Rely on **idempotent consumers**: a lost confirm ACK followed by retry can deliver duplicates.

### One Publish Routing to Multiple Queues

An exchange can route **one message** to both Queue A and Queue B. If **A rejects** due to overflow while **B accepts**, the publisher may still receive a **publisher confirm NACK** for that publish attempt. Queue B is not necessarily rolled back.

~~~text
                         /--> Queue A: reject-publish (full)
Publish E1 --> exchange
                         \--> Queue B: accepts E1

Publisher confirm = NACK (at least one queue rejected)
Queue B may still contain E1.
~~~

Retrying `E1` after receiving that NACK **can duplicate `E1` in B** even though A never received it. When fanning out to multiple consumer groups, maintain **per-`eventId` state tracking, per-consumer-group idempotency, and reconciliation**; a single `sent=false` boolean cannot represent mixed outcomes across queues.

## 7. `reject-publish-dlx`: Reject New Publishes and Dead-Letter Them

On **classic queues supporting this mode**, `reject-publish-dlx` differs from `reject-publish` in that new messages **rejected when the queue is full** are also **dead-lettered via the DLX**.

| Mode | Existing Messages in Source | New Message When Full | Publisher Confirm | DLX |
| --- | --- | --- | --- | --- |
| `drop-head` | Oldest may be evicted from head | May be admitted | New message may be ACKed | **Old** message may dead-letter (`maxlen`) |
| `reject-publish` | Retained | Rejected | NACK when confirms enabled | Does not route new message to DLX by default |
| `reject-publish-dlx` (**classic**) | Retained | Rejected and sent to DLX | NACK when confirms enabled | **New** message enters DLX if config/target supports it |

**Critical warning:** **quorum queues do not support `reject-publish-dlx`** per current RabbitMQ documentation; quorum queues support **`drop-head` and `reject-publish`**. Never write a shared configuration expecting classic and quorum queues to share identical overflow behavior.

Even when a rejected message is sent to a DLX, **never treat NACK + DLX as a completed end-to-end transaction**. The DLX might fail to route, target queues might be full, or a node could fail. If business events must not be lost, still maintain a durable source of truth and terminal reconciliation.

## 8. TTL: Bounds Retention Time, Does Not Guarantee On-Time Processing

RabbitMQ supports **message TTL** in two ways:

- **Per-queue message TTL**: `x-message-ttl` in queue declaration or `message-ttl` in policy, measured in **milliseconds**.
- **Per-message expiration**: `BasicProperties.expiration` on publish, formatted as a **string representation of milliseconds**.

When both are set, the broker applies the **shorter effective expiration** per TTL semantics. When TTL elapses in the queue, the message is discarded or **dead-lettered with `reason=expired`** if a valid DLX exists.

~~~mermaid
flowchart TD
    Q[("work.q<br/>message-ttl = 10000 ms")] --> D{"Message still ready?"}
    D -->|"Delivered to consumer before TTL"| C["Consumer processes<br/>Queue TTL does not abort active transaction"]
    D -->|"TTL expires while waiting"| E["Dead-letter reason=expired<br/>or discard if no DLX"]
    E --> X{"DLX"}
    X --> F[("expired.q")]
~~~

**`TTL=10s` does not mean "business work always finishes within 10 seconds".** A message delivered to a consumer at second 9 might take 30 seconds to execute; queue TTL never aborts an in-flight transaction. When deadlines matter, consumers must **check the business deadline before executing side effects** and enforce expiry handling.

### Queue TTL Is a Different Mechanism

`x-expires` / policy `expires` sets how long a queue remains **unused** before the queue itself is deleted. When **an entire queue expires**, messages inside are **not automatically dead-lettered**. This lesson uses **message TTL**, never queue expiration, for producing expired DLQ messages.

## 9. Combining TTL and Length Limits: Which Triggers First?

Suppose `work.q` has:

~~~text
max-length = 3
message-ttl = 10000 ms
overflow = drop-head
DLX = failures.x
~~~

Only with **no consumers** and publishing five messages **faster than the TTL** can you isolate `maxlen` first. Waiting longer than the TTL between publishes can let early messages **expire** before the queue ever hits `max-length`. In that case, history shows `expired`, not a missing `maxlen`.

| Test Sequence | Conditions | Expected Result in Isolated Lab |
| --- | --- | --- |
| Send M1–M5 rapidly, no consumer, before TTL | Exceeds `max-length=3` | M1/M2 may dead-letter with `maxlen` |
| Wait >10s after batch, still no consumer | M3/M4/M5 sit past TTL | They may dead-letter with `expired` |
| Wait 12s then send M4/M5 | M1–M3 may expire first | Not guaranteed to see two `maxlen` items |
| Consumer drains immediately on publish | Ready stays low, unacked high | Insufficient ready depth to trigger ready drop-head |
| No DLX configured | Maxlen/expired evicts messages | No evidence saved in any DLQ |

**There is no universal precedence rule that "length limit beats TTL" or vice versa.** In reality, whichever condition the broker processes first triggers dead-lettering. Always log `x-death.reason` and count DLQ messages by reason instead of guessing from `publishedAt` and queue size.

## 10. Do Expired Messages Disappear at the Exact Millisecond?

RabbitMQ **will not deliver an already-expired message** to consumers. However, the exact timing of **removal from storage/dead-lettering** depends on queue type and position:

- On **classic queues**, a message with a shorter per-message TTL sitting **behind** an unexpired message waits until it reaches the head of the queue or an eligible cleanup event runs.
- On **quorum queues**, expired messages also follow queue ordering points; priority-enabled versions may sweep TTL per priority level.
- **Retroactively applied TTL** policies on an already-populated queue may not immediately drop every expired message from stats.
- **Requeuing** does not grant a brand-new TTL window by default; RabbitMQ preserves expiry across requeues per TTL rules.

Thus `messages_ready` can temporarily include expired messages waiting to be swept; never take a single queue-depth snapshot as proof that **TTL is broken** or assume DLQ arrival occurs precisely at millisecond 10,000.

## 11. Dead-Lettering: Causes and `x-death` History

In AMQP 0-9-1, RabbitMQ dead-letters messages for four main reasons:

| `x-death.reason` | Trigger |
| --- | --- |
| `rejected` | Consumer `basic.reject` or `basic.nack` with `requeue=false` |
| `expired` | Message TTL elapsed |
| `maxlen` | Queue length/byte limit evicted message |
| `delivery_limit` | Quorum queue exceeded failed delivery limit per version semantics |

The **`x-death`** header is an **array of AMQP field tables**, **compacted per `(queue, reason)` pair**, not a per-delivery log. Combining TTL and `max-length` yields metadata like:

~~~json
{
  "x-death": [
    {
      "queue": "lab.drop.q",
      "reason": "expired",
      "count": 1,
      "exchange": "lab.main.x",
      "routing-keys": ["drop"]
    }
  ],
  "x-first-death-queue": "lab.drop.q",
  "x-first-death-reason": "expired",
  "x-last-death-queue": "lab.drop.q",
  "x-last-death-reason": "expired"
}
~~~

This is **illustrative JSON**, not the exact raw wire structure. Real `x-death` entries include fields like `time`, and wire values use AMQP types rather than JSON strings.

### Caveats When Analyzing Causes

- `x-death.queue` is the **source queue that evicted the message**, not the target DLQ.
- `x-death.reason=expired` and `maxlen` can form **two separate entries** if the same message traversed multiple queues/hops.
- `x-death.count` counts **dead-letter events from the same queue with the same reason**, not publishes or consumer invocations.
- `redelivered=true` from NACK requeue or consumer crash does not prove dead-lettering occurred.
- `x-first-death-*` records the first event, `x-last-death-*` the latest; neither replaces the compacted `x-death` list.
- In RabbitMQ 4.0+, **do not copy client-supplied `x-death` into fresh application republishes** expecting the broker to append seamlessly to that history.

## 12. Right-Sizing to Requirements: Loss Tolerance vs. Must-Deliver

Choose policies from **business contracts**, never broker defaults:

| Message Class | Droppable When Stale / Aged? | Reference Design |
| --- | --- | --- |
| 1-second telemetry snapshots | Yes, if only latest state matters | `drop-head` + count/byte limits, optional DLX for audit |
| Background analytics jobs | Can delay, shouldn't drop casually | Outbox/`reject-publish`, retry rate limit, dedicated queue |
| Time-sensitive promo emails | Can expire per SLA | TTL + DLX/audit, consumer deadline check |
| Invoice / payment commands | **Must never drop silently** | `reject-publish` + outbox + publisher confirms + idempotent consumer |
| Legal / compliance events | Usually require durable retention/audit | Transactional outbox, replication, retention/DR, audit store |

`max-length` and TTL are **guardrails**, not zero-loss guarantees. Whenever messages are business-critical, explicitly handle publish rejections, DLX errors, expirations, and quorum loss.

## 13. DLX and DLQ Need Dedicated Topology, Permissions, and Capacity

For evicted messages to actually reach a DLQ, all links must hold:

1. Source queue configures a **DLX** (policy `dead-letter-exchange` or queue argument `x-dead-letter-exchange`).
2. The DLX exchange **exists** and routes via the expected routing key.
3. Target queue is **declared** and bound properly.
4. Permissions of the source-declaring identity satisfy RabbitMQ checks: **read** on source queue and **write** on DLX, alongside configure permissions.
5. Target queue stays **available and accepting writes**, without quorum loss, disk alarms, or overflow rejections.
6. DLQ has its own **capacity/TTL/retention/alerts**, avoiding infinite dead-letter loops.

~~~mermaid
flowchart LR
    E{"main.x"} -->|"work"| Q[("work.q<br/>length+TTL")]
    Q -->|"maxlen / expired"| DLX{"dead.x"}
    DLX -->|"failed"| F[("failed.q<br/>monitor & replay")]
    F -.->|"Operator investigates"| R["Terminal handling workflow"]
~~~

If the DLX is missing or unroutable, **never assume evicted messages landed in the DLQ**. Default dead-lettering across many topologies runs **at-most-once forwarding**; account for source-to-target loss windows and evaluate quorum at-least-once DLX for critical data.

## 14. Policies, `x-arguments`, and Operator Policies

RabbitMQ recommends **policies** for operational bounds because they can be adjusted without recreating queues. Common keys:

| Policy Key | Corresponding `x-argument` | Unit |
| --- | --- | --- |
| `max-length` | `x-max-length` | Messages |
| `max-length-bytes` | `x-max-length-bytes` | Body bytes |
| `overflow` | `x-overflow` | `drop-head` / `reject-publish` / `reject-publish-dlx` per queue type |
| `message-ttl` | `x-message-ttl` | Milliseconds |
| `dead-letter-exchange` | `x-dead-letter-exchange` | Exchange name |
| `dead-letter-routing-key` | `x-dead-letter-routing-key` | Routing key |

### The Two Mechanisms Are Not Interchangeable Arbitrarily

- **Client `x-arguments`** are fixed at queue declaration. Redeclaring an existing queue with different arguments triggers **`PRECONDITION_FAILED`** and closes the channel.
- **User policies** update at runtime; if both policy and queue args specify DLX, **queue args win**. When both policy and queue args set `max-length`/`bytes` (or TTL), the **smaller limit** applies per RabbitMQ rules.
- **Operator policies** enforce administrative ceilings applications cannot override; verify **effective** values via UI/API/CLI.
- Policies **do not make switching queue types or renaming active queues risk-free**. Backups/migrations/replays need separate design.

Example policy on a **dedicated lab vhost**:

~~~bash
# Example syntax for Bash-like shells; PowerShell/cmd requires different quoting.
rabbitmqctl set_policy -p limits-lab work-bounds '^lab\.policy\.work\.q$' '{"max-length":1000,"max-length-bytes":10485760,"overflow":"reject-publish","message-ttl":30000,"dead-letter-exchange":"lab.dead.x","dead-letter-routing-key":"dead"}' --apply-to queues
~~~

Never run this on production queues. **If a source queue already declared the same key via `x-arguments`**, a policy may not override it as you expect; verify effective values after applying.

## 15. Java Client: Lab Topology Comparing Both Overflow Modes

The hands-on lab uses **Java 11+** and the **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`). Requires a broker at `localhost:5672`, an existing `limits-lab` vhost, and `RABBITMQ_USER` / `RABBITMQ_PASSWORD` environment variables. Use a lab account permitted to declare/publish/consume; never use a production vhost.

We create **two distinct source queues** to avoid overlapping effects:

| Queue / Exchange | Configuration | Purpose |
| --- | --- | --- |
| `lab.limit.drop.q` | Classic, durable, `max-length=3`, `message-ttl=12000ms`, `drop-head`, DLX | Observe `maxlen` first, then `expired` |
| `lab.limit.reject.q` | Classic, durable, `max-length=3`, `reject-publish` | Observe publisher confirm NACKs |
| `lab.limit.dead.q` | Classic, durable, no TTL in lab | Store dead letters for inspection |
| `lab.limit.main.x` | Direct exchange | Route publishes by `drop` and `reject` |
| `lab.limit.dead.x` | Direct exchange | Receive dead letters from `drop.q` on key `dead` |

~~~mermaid
flowchart LR
    P["Publisher"] --> E{"lab.limit.main.x"}
    E -->|"drop"| Q1[("lab.limit.drop.q<br/>maxlen=3 TTL=12s")]
    E -->|"reject"| Q2[("lab.limit.reject.q<br/>maxlen=3 reject-publish")]
    Q1 -->|"maxlen / expired"| DX{"lab.limit.dead.x"}
    DX -->|"dead"| D[("lab.limit.dead.q")]
    Q2 -.->|"publisher confirm NACK when full"| P
~~~

### `LimitTtlLabTopology.java`

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.Map;

final class LimitTtlLabTopology {
    static final String MAIN = "lab.limit.main.x";
    static final String DEAD = "lab.limit.dead.x";
    static final String DROP_Q = "lab.limit.drop.q";
    static final String REJECT_Q = "lab.limit.reject.q";
    static final String DEAD_Q = "lab.limit.dead.q";

    private LimitTtlLabTopology() {}

    static void declare(Channel ch) throws IOException {
        ch.exchangeDeclare(MAIN, BuiltinExchangeType.DIRECT, true);
        ch.exchangeDeclare(DEAD, BuiltinExchangeType.DIRECT, true);

        ch.queueDeclare(
            DROP_Q, true, false, false,
            Map.of(
                "x-max-length", 3,
                "x-message-ttl", 12_000,
                "x-overflow", "drop-head",
                "x-dead-letter-exchange", DEAD,
                "x-dead-letter-routing-key", "dead"));

        ch.queueDeclare(
            REJECT_Q, true, false, false,
            Map.of(
                "x-max-length", 3,
                "x-overflow", "reject-publish"));

        ch.queueDeclare(DEAD_Q, true, false, false, null);
        ch.queueBind(DROP_Q, MAIN, "drop");
        ch.queueBind(REJECT_Q, MAIN, "reject");
        ch.queueBind(DEAD_Q, DEAD, "dead");
    }
}
~~~

Because this is a **self-contained lab**, it uses `x-arguments`. Once declared, never run another version redeclaring the same name with changed arguments: RabbitMQ will reject with **`PRECONDITION_FAILED`**. In production, prefer policies and planned migrations.

**Before each lab run, make sure all three queues are empty** by using a fresh test vhost/queues or draining prior test messages. Never delete/purge queues carrying real data.

## 16. Java Client: Publisher With Confirms for Both `drop` and `reject`

This example publishes **five messages with unique `messageId`s**, waiting for confirmation **per attempt** to observe each send outcome clearly.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

public final class LimitTtlPublisherDemo {
    public static void main(String[] args) throws Exception {
        String mode = args.length == 0 ? "drop" : args[0];
        if (!mode.equals("drop") && !mode.equals("reject")) {
            throw new IllegalArgumentException(
                "Usage: LimitTtlPublisherDemo drop|reject");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("limits-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection conn = factory.newConnection();
             Channel ch = conn.createChannel()) {
            LimitTtlLabTopology.declare(ch);
            AtomicInteger returned = new AtomicInteger();
            ch.addReturnListener(message -> {
                returned.incrementAndGet();
                System.err.printf(
                    "RETURN key=%s id=%s reason=%s%n",
                    message.getRoutingKey(),
                    message.getProperties().getMessageId(),
                    message.getReplyText());
            });
            ch.confirmSelect();

            String runId = UUID.randomUUID().toString();
            for (int i = 1; i <= 5; i++) {
                String eventId = runId + "-M" + i;
                var props = new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .deliveryMode(2) // persistent
                    .contentType("text/plain")
                    .build();

                ch.basicPublish(
                    LimitTtlLabTopology.MAIN,
                    mode,
                    true, // mandatory to catch unroutable returns
                    props,
                    eventId.getBytes(StandardCharsets.UTF_8));

                boolean ack = ch.waitForConfirms(5_000L);
                System.out.printf(
                    "PUBLISH %s mode=%s confirm=%s%n",
                    eventId, mode, ack ? "ACK" : "NACK");
            }

            System.out.println("Publisher returns=" + returned.get());
        }
    }
}
~~~

### Expectations With Initially Empty Queues and No Consumers

| Mode | M1 | M2 | M3 | M4 | M5 |
| --- | --- | --- | --- | --- | --- |
| `drop` | Initially ACKed; later **dead-lettered (`maxlen`)** | Initially ACKed; later `maxlen` | ACKed, stays ready until TTL | ACKed, stays ready until TTL | ACKed, stays ready until TTL |
| `reject` | ACK | ACK | ACK | **NACK** (full) | **NACK** (full) |

These expectations assume an **isolated lab**: the drop queue TTL is long enough to finish all 5 publishes before expiration, no competing consumers exist, and no extra policies interfere. On broker/connection timeout, `waitForConfirms` throws an exception leaving the **outcome uncertain**; never treat every exception as a confirmed `NACK`.

**Limitation:** waiting synchronously per message fits labs, not high-throughput production workloads. In production, use async confirms or bounded batches/windows, outboxes for retries, and idempotent consumers.

## 17. Java Client: Inspector Reading Dead-Letter Causes From the DLQ

The inspector pulls messages from **`lab.limit.dead.q`** after `maxlen`/`expired` occur and traverses `x-death` safely. AMQP field tables can contain `LongString`, `Long`, `Date`, `List`; do not force-cast every field to `String`.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.util.List;
import java.util.Map;

public final class LimitTtlDeadLetterInspector {
    private static void printHistory(AMQP.BasicProperties props) {
        Map<String, Object> headers = props.getHeaders();
        if (headers == null) {
            System.out.println("No headers");
            return;
        }
        System.out.printf(
            "first=%s/%s last=%s/%s%n",
            headers.get("x-first-death-queue"),
            headers.get("x-first-death-reason"),
            headers.get("x-last-death-queue"),
            headers.get("x-last-death-reason"));

        Object history = headers.get("x-death");
        if (!(history instanceof List<?>)) {
            System.out.println("No x-death");
            return;
        }
        for (Object item : (List<?>) history) {
            if (!(item instanceof Map<?, ?>)) {
                continue;
            }
            Map<?, ?> entry = (Map<?, ?>) item;
            System.out.printf(
                "queue=%s reason=%s count=%s time=%s"
                + " exchange=%s routing-keys=%s%n",
                entry.get("queue"),
                entry.get("reason"),
                entry.get("count"),
                entry.get("time"),
                entry.get("exchange"),
                entry.get("routing-keys"));
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("limits-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection conn = factory.newConnection();
             Channel ch = conn.createChannel()) {
            int inspected = 0;
            while (inspected < 10) { // Lab safety cap.
                GetResponse response = ch.basicGet(
                    LimitTtlLabTopology.DEAD_Q, false);
                if (response == null) {
                    break;
                }
                inspected++;
                System.out.println(
                    "DLQ messageId="
                    + response.getProps().getMessageId());
                printHistory(response.getProps());

                // Lab explicitly deletes message AFTER inspection.
                // Never use ACKs like this to auto-wipe production DLQs.
                ch.basicAck(
                    response.getEnvelope().getDeliveryTag(), false);
            }
            System.out.println("Inspected=" + inspected);
        }
    }
}
~~~

**Run the inspector only after messages arrive in the DLQ**, and do not run another consumer on the source queue while testing length/TTL. The inspector performs **consuming + ACKing**, which **removes messages from the DLQ**. If you need non-destructive inspection, use an isolated lab snapshot queue or audited tooling; never blindly ACK away production DLQ messages.

## 18. Lab A — `drop-head` Followed by `expired` in the Same Queue

### Setup

1. Start with **empty test queues** and ensure no source consumer is running.
2. Run `LimitTtlPublisherDemo drop` to publish M1–M5 rapidly, well within the 12-second TTL.
3. Immediately check queue length and dead-letter queue counts.
4. Wait **more than 12 seconds**, recheck the DLQ, then run the inspector.

~~~text
# Publisher terminal, compiled with RabbitMQ Java Client.
java LimitTtlPublisherDemo drop

# After waiting for TTL, read the lab DLQ:
java LimitTtlDeadLetterInspector
~~~

~~~bash
rabbitmqctl list_queues -p limits-lab name messages_ready messages_unacknowledged consumers
~~~

### Expected Before TTL

| Message | State in Source `lab.limit.drop.q` | Reason If Dead-Lettered |
| --- | --- | --- |
| M1 | Displaced by M4 when queue exceeds 3 | `maxlen` |
| M2 | Displaced by M5 when queue exceeds 3 | `maxlen` |
| M3 | Remains ready | Not dead-lettered yet |
| M4 | Remains ready | Not dead-lettered yet |
| M5 | Remains ready | Not dead-lettered yet |

### Expected After TTL

| Message | Observed in `lab.limit.dead.q` | `x-death.reason` |
| --- | --- | --- |
| M1, M2 | Entered DLQ during overflow | `maxlen` |
| M3, M4, M5 | Exceeded queue TTL and forwarded via DLX | `expired` |

With valid topology, delivery timing, and DLX, the inspector can read **5 messages**: **2 `maxlen`** and **3 `expired`**. Those figures represent expected lab behavior rather than pre-executed output; in real environments, record actual observations instead of hard-asserting exact counts if timing, policies, or stale messages interfere.

**Takeaway:** one queue can emit **two distinct dead-letter reasons**. `max-length` does not prevent remaining messages from hitting TTL; TTL does not prevent length eviction during a sudden burst.

## 19. Lab B — `reject-publish` and Publisher Responsibility

Repeat against the second queue, starting empty:

~~~text
java LimitTtlPublisherDemo reject
~~~

### Expectations

- Publisher receives ACK for the initial attempts while room remains.
- Once Ready hits **3**, further attempts can receive **confirm NACK**.
- `lab.limit.reject.q` holds M1–M3; M4–M5 **are not routed into `lab.limit.dead.q`** merely because the source queue uses `reject-publish`.
- If the publisher ignores NACKs and drops M4/M5, the pipeline **loses business events**.

### Elevating the Lab to Reliable Production Architecture

~~~text
DB transaction: insert order + outbox(E4)

Outbox relay:
  publish E4 with confirms
  NACK capacity exceeded:
      state=RETRYABLE
      nextAttemptAt=now + backoffWithJitter
      keep eventId unchanged
  ACK:
      state=BROKER_CONFIRMED
  TIMEOUT:
      state=UNKNOWN, do not blindly assume failure

Consumer:
  processOnce(eventId) inside DB transaction
  ACK delivery after commit
~~~

`BROKER_CONFIRMED` does not prove the consumer committed; **losing a confirm and retrying** can create duplicates in queues that previously accepted E4. Handle uncertain states explicitly and keep idempotency intact.

### When to Use `reject-publish`

For **orders, billing, inventory**, or any "must deliver" events, prefer rejecting and propagating backpressure to producers rather than silently `drop-head`ing. Even then, `reject-publish` **does not replace outboxes, publisher confirms, bounded retries, or monitoring**.

## 20. Lab C — Byte Limits and Payload Size Effects

A queue with just three message bodies might occupy a few kilobytes or tens of megabytes. Create a **separate lab queue** (never modifying an active queue holding data):

~~~java
channel.queueDeclare(
    "lab.limit.bytes.q", true, false, false,
    java.util.Map.of(
        "x-max-length-bytes", 1024,
        "x-overflow", "drop-head",
        "x-dead-letter-exchange", "lab.limit.dead.x",
        "x-dead-letter-routing-key", "dead"));
~~~

After binding `lab.limit.main.x` to the byte-limited queue with key `bytes`, publish **600-byte** fixed-body messages with `messageId` and publisher confirms. Since two message bodies exceed 1,024 bytes, the broker applies overflow rules per queue semantics. Compare against three **100-byte** messages.

**Never assume every byte-limit setup always retains exactly one message:** a single message can exceed the limit on its own, and queue type/version/overflow/batching affect results. Measure real numbers, especially on quorum queues, inspecting `message_bytes_ready` alongside `messages_ready`.

### Measuring Byte Counts Accurately

~~~bash
rabbitmqctl list_queues -p limits-lab name messages_ready message_bytes_ready messages_unacknowledged
~~~

`max-length-bytes` counts **body length**, excluding metadata/internal overhead. Thus 1,024 bytes of message bodies still consume more than 1,024 bytes of actual broker RAM/disk.

## 21. Spring AMQP: Configuring Confirms, Returns, and Listener Bounds

With Spring Boot 3 / Spring AMQP 3.x (Java 17+), **`RabbitTemplate`** publishes messages with **correlated publisher confirms**, while **`@RabbitListener`** consumes from the source queue.

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: limits-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 5
~~~

| Setting | Purpose |
| --- | --- |
| `publisher-confirm-type: correlated` | Ties ACK/NACK outcomes to publish attempts via `CorrelationData` |
| `publisher-returns: true` + `mandatory: true` | Detects exchanges failing to route to any queue when supported |
| `acknowledge-mode: auto` | **Spring container** ACKs after the listener completes cleanly |
| `prefetch: 5` | Caps pre-fetched unACKed deliveries, bounding in-flight work at consumers |
| `concurrency/max-concurrency` | Caps container-managed consumer count |

**Spring `AUTO` differs from AMQP `autoAck=true`**: Spring AUTO typically ACKs after listener success; Java Client AMQP autoAck immediately considers messages accepted before processing. Never manually ACK inside a listener while the container is also configured to auto-ACK the same delivery.

### Spring Publisher Confirm Handling

Example sending into `lab.limit.reject.q` created by the Java topology. This snippet shows **one publish attempt**, not a full outbox relay:

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class BoundedSpringPublisher {
    private final RabbitTemplate template;

    public BoundedSpringPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishOnce(String eventId, String payload)
            throws Exception {
        CorrelationData attempt =
            new CorrelationData(UUID.randomUUID().toString());

        template.convertAndSend(
            "lab.limit.main.x", "reject", payload,
            message -> {
                var props = message.getMessageProperties();
                props.setMessageId(eventId);
                props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                return message;
            },
            attempt);

        // Future timeout = UNKNOWN, does not mean broker rejected.
        var confirm = attempt.getFuture().get(5, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker NACK, reason=" + confirm.getReason());
        }
        if (attempt.getReturned() != null) {
            throw new IllegalStateException(
                "Unroutable: "
                + attempt.getReturned().getReplyText());
        }
        // Only proves broker confirmed the attempt; does NOT
        // prove the consumer committed business state.
    }
}
~~~

### Spring Consumer: Commit Before Container ACK

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class CapacityWorkListener {
    private final IdempotentWorkService service;

    public CapacityWorkListener(IdempotentWorkService service) {
        this.service = service;
    }

    @RabbitListener(queues = "lab.limit.reject.q")
    public void receive(Message message) {
        String eventId =
            message.getMessageProperties().getMessageId();
        String body = new String(
            message.getBody(), StandardCharsets.UTF_8);

        // Assumes service enforces DB transaction + unique eventId.
        // On errors, configure explicit exception/retry policy.
        service.applyOnce(eventId, body);
        // Spring AUTO ACKs after method returns cleanly.
        // Service must COMMIT before returning.
    }
}
~~~

`IdempotentWorkService` is a **hypothetical business service you implement**; the snippet highlights commit vs. ACK boundaries. Spring exception handling, retry/delayed retry, DLX, and ACK modes must be tuned to your real system rather than assuming exceptions automatically wait and retry safely.

## 22. Spring AMQP: Inspecting `x-death` in the DLQ Intentionally

To print dead-letter reasons during lab experiments, Spring `MessageProperties` exposes `x-death`:

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("dlq-inspector-lab") // NEVER enable unconditionally in prod.
public class SpringDeadLetterInspector {
    @RabbitListener(queues = "lab.limit.dead.q")
    public void inspect(Message message) {
        var props = message.getMessageProperties();
        List<Map<String, ?>> deaths = props.getXDeathHeader();

        System.out.println("id=" + props.getMessageId());
        if (deaths != null) {
            for (Map<String, ?> death : deaths) {
                System.out.printf(
                    "source=%s reason=%s count=%s time=%s%n",
                    death.get("queue"),
                    death.get("reason"),
                    death.get("count"),
                    death.get("time"));
            }
        }
        // Container AUTO ACKs when method returns cleanly.
        // This REMOVES the message from the lab DLQ.
    }
}
~~~

**Never enable this listener unconditionally in production**: it **consumes and ACKs DLQ messages** right after logging, potentially erasing evidence needed for investigation. For production DLQ inspection, build a proper **parking workflow + audit trail + role-based replay**.

## 23. Lab D — Per-Message Expiration and `original-expiration`

Instead of queue-level `x-message-ttl`, publishers can attach a **per-message TTL**:

~~~java
var props = new com.rabbitmq.client.AMQP.BasicProperties.Builder()
    .messageId("event-ttl-demo")
    .deliveryMode(2)
    .expiration("3000")
    .build();
channel.basicPublish(
    "lab.limit.main.x", "drop", true,
    props,
    "ttl-demo".getBytes(java.nio.charset.StandardCharsets.UTF_8));
~~~

In `lab.limit.drop.q` with **queue TTL 12,000 ms**, this message carries **expiration 3,000 ms**, so the **tighter expiration applies**. Provided it is **not consumed** and not evicted by `maxlen`, it should dead-letter with:

~~~text
x-death[queue=lab.limit.drop.q, reason=expired]
original-expiration=3000  (when that property was set)
~~~

RabbitMQ **strips the original `expiration` on dead-lettering**, preventing immediate re-expiration upon entering the DLQ. `original-expiration` shows the initial per-message TTL property, **not the queue policy TTL**.

**Isolate test conditions:** test per-message TTL on an **empty queue** without publishing enough extra messages to trigger `max-length`; otherwise `maxlen` could evict the message before TTL elapses.

### Comparison With `x-expires`

Declaring an unused lab queue with `x-expires=3000` deletes the **queue** once unused long enough; **messages inside disappear with the queue rather than dead-lettering**. Never substitute queue TTL for message TTL as a retry timer or audit path.

## 24. Lab E — Fanout One Message: One Queue Accepts, One Queue Rejects

To test **partial routing under `reject-publish`**, declare a **dedicated fanout exchange** and two queues:

~~~java
channel.exchangeDeclare(
    "lab.partial.fanout.x",
    com.rabbitmq.client.BuiltinExchangeType.FANOUT, true);

channel.queueDeclare(
    "lab.partial.full.q", true, false, false,
    java.util.Map.of(
        "x-max-length", 1,
        "x-overflow", "reject-publish"));

channel.queueDeclare(
    "lab.partial.ok.q", true, false, false, null);

channel.queueBind(
    "lab.partial.full.q", "lab.partial.fanout.x", "");
channel.queueBind(
    "lab.partial.ok.q", "lab.partial.fanout.x", "");
~~~

### Test Sequence

1. Ensure both test queues are empty with no consumers.
2. Publish **M0 only to `lab.partial.full.q`** via the **default exchange** using queue name as routing key; wait for confirm ACK. Now the full queue sits at limit 1.
3. Publish **E1** to `lab.partial.fanout.x` with publisher confirms.
4. Observe: `full.q` may **reject** E1; `ok.q` can still **accept** E1.
5. Publisher may receive a **confirm NACK** for E1 because at least one queue rejected.
6. Inspect `messageId` in `ok.q` and test idempotency by retrying **the same `eventId`** in another lab to see duplicate exposure.

~~~mermaid
flowchart TB
    P["Publisher E1"] --> F{"Fanout exchange"}
    F --> A[("full.q<br/>maxlen=1 reject-publish")]
    F --> B[("ok.q<br/>has room")]
    A --> N["E1 rejected"]
    B --> Y["E1 may be stored"]
    N -.->|"Publisher confirm NACK"| P
~~~

**Never conclude "NACK means E1 exists in zero queues".** That is a major reason independent consumer groups handling fanned-out events require per-group idempotency.

## 25. Quorum Queues: Length Limits and Dead Lettering Track More State

Quorum queues use replication/consensus, fitting node-fault-tolerant flows. However, their **overflow semantics are not identical to classic queues**:

| Feature | Classic Queue | Quorum Queue |
| --- | --- | --- |
| `max-length` / `max-length-bytes` | Supported | Supported |
| `drop-head` | Supported | Supported |
| `reject-publish` | Supported | Supported |
| `reject-publish-dlx` | **Supported** on compatible classic queues | **Unsupported** |
| Consumer `unacknowledged` | Not counted toward length | Not counted toward length |
| Delayed / pending at-least-once DLX messages | Not same quorum mechanism | **May count toward length limit** |
| Strict hard cap under concurrent publishes | Mechanism/situation-dependent | Can **overshoot** cap due to in-flight channel notification lag |
| At-least-once dead-lettering | Not same source quorum mechanism | Supported with matching version/policy |

### Reaching Quorum Threshold Does Not Mean Strictly N Items at Every Instant

When a quorum queue enforces `reject-publish`, the broker notifies publishing channels asynchronously while messages may already be **in flight**. Thus the cap can be **exceeded briefly** before rejections take effect. Never treat quorum `max-length` as an **exact transactional quota counter** for customer limits.

### At-Least-Once Dead Lettering From a Source Quorum Queue

With a properly configured **source quorum queue**, RabbitMQ can retain dead-lettered messages at the source until **internal target publisher confirms** arrive. Key conditions include:

1. `dead-letter-strategy=at-least-once`.
2. `overflow=reject-publish` (never `drop-head`).
3. Valid `dead-letter-exchange`; working target queue and bindings.
4. Required version/feature flag conditions satisfied (e.g., `stream_queue` if disabled per version docs).
5. Memory/disk headroom, monitoring **internal dead-letter consumer** and target queues.

Illustrative policy for a **source quorum** in a lab vhost (never run in production):

~~~bash
rabbitmqctl set_policy -p limits-lab qq-dead-letter '^lab\.qq\.source$' '{"max-length":1000,"overflow":"reject-publish","dead-letter-exchange":"lab.qq.dead.x","dead-letter-routing-key":"failed","dead-letter-strategy":"at-least-once"}' --apply-to queues
~~~

Declare `lab.qq.source` as an actual **quorum queue** (`x-queue-type=quorum`) alongside its target topology **before testing**. Setting `dead-letter-strategy` does not convert a classic queue into a quorum queue; changing queue types requires migration.

### Important Operational Consequence

When the target DLQ is unavailable, messages awaiting **at-least-once dead-letter confirmation** still occupy capacity on the source quorum queue. The source queue may continue rejecting new publishes under `reject-publish` **even when `messages_ready` looks near zero**. Always monitor pending DLX transfers and target queue health, not `ready` counts alone.

**At-least-once DLX does not mean "zero duplicates"**: if transfer succeeded while confirmation got lost, the system can resend. DLQ consumers/repair tools require idempotency and auditing.

## 26. DLQs Also Need Capacity Policies Without Creating Error Loops

An **unbounded** DLQ can grow indefinitely when source queues keep drop-heading, expiring TTLs, or rejecting messages. Conversely, setting `max-length=100` + `drop-head` directly on a **DLQ holding critical evidence** can silently delete events needed for investigation.

### Design Patterns by Data Criticality

| Data Class | Source Queue | Target Queue | Contract When Target Full |
| --- | --- | --- | --- |
| Best-effort telemetry | `drop-head` + short TTL | Short-retention DLQ or no DLQ | Loss tolerated per SLO |
| Expirable notifications | TTL + DLX | Bounded parking queue, audit summary | Record expired state, no late sends |
| Critical business commands | `reject-publish` + outbox | Durable/quorum DLQ or durable error store | Backpressure, operator triage, no silent drops |
| Quorum source needing safe error forwarding | `reject-publish` + at-least-once DLX | Highly available target + monitoring | Source may block on target failure; needs runbook |

If a DLQ itself configures a DLX looping unconditionally back to the source, you risk creating a **dead-letter cycle** or retry storm. RabbitMQ detects certain rejection-free cycles, yet **never replaces a business retry budget**. Use a terminal parking queue, verified DLX routes, and **controlled** replay workflows.

## 27. Designing for SLOs: Count Limits Are Not Latency Limits

Suppose consumers complete `250 messages/second` and the Ready queue holds `2,500 messages`. A naive FIFO **wait-for-turn** estimate for a new message is:

\[
W_{\mathrm{wait}}\approx\frac{B_{\mathrm{ready}}}{\mu}
=\frac{2500}{250}=10\;\text{seconds}
\]

This is **not a guaranteed p95/p99 latency**: uneven message costs, prefetch, multiple consumers, priorities, retries, database locks, and network latency skew real execution. If an SLA demands **completion within 5 seconds**, setting `message-ttl=5000` is insufficient because a message delivered before TTL can still finish late.

### Three Distinct Budgets to Separate

| Budget | Purpose | Control Mechanism |
| --- | --- | --- |
| **Queue capacity budget** | Bound queued count/bytes | `max-length`/`max-length-bytes`, monitoring |
| **Queue retention budget** | Bound how long messages wait queued | Message TTL + DLX |
| **Business completion deadline** | Avoid executing/confirming stale business actions | Trusted timestamps/deadlines + consumer checks + SLA |

Critical pipelines also need a **retry budget** and **outbox retention budget**. When a source broker rejects publishes, work **has not disappeared from the outbox**; event age keeps growing before ever entering the queue. Always measure **end-to-end age** from event creation, not merely time spent inside the current queue.

### When Is Admission Control Required?

If arrival rate `λ_in` exceeds completion throughput `μ` over duration `T`:

\[
\Delta B\approx(\lambda_{\mathrm{in}}-\mu)\,T
\]

With `λ_in=500 msg/s`, `μ=350 msg/s`, and `T=40s`, theoretical backlog growth is roughly **6,000 messages**. If the queue caps at 1,000 messages, decide **how to handle the unabsorbable excess** ahead of time: throttle/reject clearly, persist to durable outbox, scale predictably, split priority lanes, or shed best-effort traffic.

**There is no magic trio of "small max-length + short TTL + DLX" that simultaneously accepts unbounded input, loses zero messages, and finishes everything on time** when downstream capacity falls short.

## 28. Processing Order and Unavoidable Side Effects

Even FIFO queues diverge across **publish order**, **dispatch order**, and **business completion order** whenever:

- Some messages **expire** while waiting, leaving gaps in sequence.
- `drop-head` evicts older items to make room.
- `reject-publish` rejects a message while later messages enter once space opens.
- Consumers use high prefetch, run concurrently, and ACK out of order.
- NACK requeues or consumer crashes trigger redeliveries.
- DLX forwards through new routes, or DLQ replays reintroduce older items.

Event example:

~~~text
Order #101:
  CREATED  -> PAYMENT_AUTHORIZED -> SHIPPED

If CREATED is drop-headed/expired while SHIPPED still processes,
projections relying purely on arrival order corrupt state.
~~~

For consistent business event streams:

1. Key by `aggregateId` and check `version/sequence` in consumers before mutating state.
2. Separate queues/workloads by SLO and failure policy; never let low-value snapshots displace urgent commands.
3. Enforce **consumer idempotency** by `eventId` (unique key + transaction).
4. Provide reconciliation/compensation when events are dropped or delayed.
5. Never use `x-death.count` as a business event sequence number.

Queue length and TTL **bound capacity and retention**, without replacing domain invariants.

## 29. Monitoring: Watch Source Queue, DLQ, and Publisher Together

| Metric / Event | Question to Answer |
| --- | --- |
| Source `messages_ready` | How many messages wait for delivery? |
| `message_bytes_ready` | Is ready body size nearing `max-length-bytes`? |
| `messages_unacknowledged` | How many messages do consumers hold outside the ready quota? |
| Publish attempts, confirm ACK/NACK/UNKNOWN | Is the broker rejecting publishes or dropping connections? |
| `basic.return` on `mandatory=true` | Are messages unroutable due to binding/routing gaps? |
| Dead-letter events by `queue/reason` | How many messages hit `expired`/`maxlen`/`rejected`? |
| DLQ `ready`/`unacked` and oldest age | Are dead letters piling up or held by another consumer? |
| Queue TTL vs. message expiration age | Are expired messages stalled behind longer-lived items? |
| ACK throughput, processing p95/p99 | Is downstream falling behind ingress rate? |
| Disk/memory alarms, broker flow control | Is RabbitMQ running low on resources? |
| Quorum leader/membership/majority health | Are source/target queues healthy? |
| Pending at-least-once DLX in quorum | Is source filling because the target DLQ refuses writes? |
| Outbox `PENDING`/`RETRYABLE`/`UNKNOWN`/`EXHAUSTED` | Are events awaiting broker confirmation? |

### Never Jump to False Conclusions From One Metric

| Observed Metric | Conclusion You **Must Not Infer** |
| --- | --- |
| Ready dropped | All messages processed successfully |
| DLQ contains messages | Source guaranteed safe target persistence in every case |
| Publisher confirm ACK | No older message was just drop-headed |
| Publisher confirm NACK | Event entered zero queues |
| `x-death.reason=expired` | Consumer timed out or business missed deadline |
| `messages_ready=0` | Quorum source has zero pending at-least-once dead letters |
| `max-length=100` | System holds at most 100 unfinished tasks |

### Structured Log Example

~~~json
{
  "service": "notification-worker",
  "eventId": "evt-523",
  "sourceQueue": "lab.limit.drop.q",
  "deadLetterReason": "maxlen",
  "firstDeathQueue": "lab.limit.drop.q",
  "lastDeathReason": "maxlen",
  "publisherConfirm": "ACK",
  "consumerOutcome": "NOT_DELIVERED_TO_WORKER",
  "traceId": "trace-example-001"
}
~~~

This is a **composite application/inspector log illustration**, not a RabbitMQ-emitted native payload. `publisherConfirm=ACK` here **is not an ACK from the DLQ**; it reflects the initial publish confirmation prior to head eviction from incoming traffic.

**Never place `eventId`, `deliveryTag`, or raw `x-death` into per-message metric labels** due to high cardinality. Keep IDs in logs/traces and aggregate metrics by queue, reason, vhost, and service.

## 30. Runbook When Queues Hit Length Limits or TTL/DLX Spikes

### Detection Phase

1. Check **queue type**, RabbitMQ version, and effective policies/arguments.
2. Read `messages_ready`, `message_bytes_ready`, `messages_unacknowledged`, publish/s, and consumer ACK/s.
3. Identify the **active overflow mode**: `drop-head`, `reject-publish`, or `reject-publish-dlx`.
4. Check publisher confirms: **ACK**, **NACK**, timeouts/UNKNOWN — never conflate them with consumer ACKs.
5. Inspect DLQ headers/logs by **`x-death.queue` + `reason`** to separate `maxlen` from `expired`.
6. Check DLX, target queue, quorum health, TTL, and account permissions.

### Pressure Relief Phase

1. If downstream has headroom, scale consumers **with caps**, tracking CPU/DB/API load and unacked counts.
2. If downstream is saturated, **throttle admission**, stop non-essential bursts, hold in outbox, and back off retries.
3. If `drop-head` is active on critical data, trigger incident triage; **never hot-edit production policies** without assessing impact on queued backlog.
4. If quorum source at-least-once DLX is blocked, inspect the **DLQ target** rather than just staring at source ready counts.
5. If DLQs grow from poison/expired messages, avoid auto-replaying everything before fixing the root cause.

### Recovery and Reconciliation Phase

1. Verify critical events against **DB/outbox**, not queue counters alone.
2. Let relays retry NACK/UNKNOWN attempts with backoff and bounded outstanding confirms.
3. Confirm consumer idempotency so retries/failovers create no duplicate side effects.
4. Reconcile `expired`/`maxlen`/`rejected`/`delivery_limit` counts per queue and time window.
5. Track message age, p95/p99 end-to-end latency, DLQ aging, and audited replay logs.
6. Write a postmortem covering peak ingress, consumer capacity, effective policies/overflow, time-to-detect, dropped counts, DLX faults, and preventive actions.

## 31. Troubleshooting by Symptom

| Symptom | Likely Cause | Next Check |
| --- | --- | --- |
| Queue shows only 3 ready while apps wait on many tasks | Consumers hold high unacked count / high prefetch | `messages_unacknowledged`, worker pool |
| Publisher sees all ACKs, yet old messages vanish | Source uses `drop-head` | Inspect DLQ / `x-death.reason=maxlen` |
| Publisher gets NACKs when ready fills up | `reject-publish` or another limit policy | Check effective overflow, outbox retries |
| E1 NACKed yet one consumer still processed E1 | E1 fanned out to multiple queues, only one rejected | Check fanout/multiple bindings, idempotency |
| DLQ only shows `expired`, zero `maxlen` | TTL hit before full or limit not reached | Inspect timeline, consumer count, TTL |
| DLQ only shows `maxlen`, zero `expired` | Messages evicted before TTL elapsed | Isolate test, lengthen TTL |
| 3s per-message TTL yet `original-expiration` missing | TTL came from queue policy or other metadata | Check publish properties and source |
| Queue past TTL yet message count stays nonzero | Lazy expiry/head-of-queue, retroactive TTL | Check queue-type docs, recheck after drain |
| Policy updated yet effective value unchanged | Client `x-arguments` or operator policy takes priority | Inspect effective args/policy; never redeclare blindly |
| Channel closed with `PRECONDITION_FAILED` | Existing queue redeclared with mismatched arguments | Diff `x-arguments`, design migration |
| Quorum source full while ready is near zero | Pending at-least-once DLX or delayed messages | Check target health, pending DLX |
| Quorum rejects `reject-publish-dlx` | Mode is classic-only | Use `reject-publish` + compatible DLX |
| DLQ empty despite source dead-lettering | Missing/unroutable DLX, down target, wrong strategy | Inspect DLX/bindings/permissions/logs |
| DLQ causes a loop | Dead-letter cycle / bad replay | Stop replay, bound retries, isolate parking |
| Memory/disk alarm | Queues/DLQs/bodies too large or disk tight | Capacity, alarms, quotas, scale/retention |

## 32. Design Exercises: Choosing Mechanisms From Requirements

### Case A — Price Snapshots Every 500 ms

Users only care about the newest snapshot; shedding stale snapshots is acceptable.

Draft design: `drop-head` with small `max-length` and short TTL; omit per-snapshot DLQ storage if audit cost outweighs contract value. Monitor **drop rate/snapshot age** and protect the broker against bursts.

### Case B — Payment Commands Must Be Executed

Silent loss on queue overflow is unacceptable. Draft design: `reject-publish`, outbox committed alongside the payment command, publisher confirms, bounded retries + jitter, idempotent consumer, durable DLQ/error store with operator triage; never fake-ACK on DB errors.

### Case C — Promotional Notifications Valid Only for 30 Seconds

Draft design: `message-ttl=30000`, `max-length-bytes` sized to memory budget, DLX classifying `expired`/`maxlen`; consumer **verifies business deadline** before sending so an email delivered at second 29 is not sent minutes late.

### Case D — Quorum Queue Holding Critical Failed Messages

Draft design: quorum source with `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, fault-tolerant DLX/target, and monitoring for pending internal DLX transfers. When the target loses quorum, the source may block new publishes; keep an outbox and recovery runbook instead of raising limits infinitely to mask outages.

## 33. Security and Safe Operations

- **Dedicated vhosts** for applications vs. labs; publisher identities need appropriate `write`, consumers need `read`, and topology administrators need `configure`/`read`/`write` per RabbitMQ's permission model.
- Protect connections with **TLS** over untrusted networks; inject credentials via secret managers/environment variables and **never hardcode passwords** in source files.
- Apply **rate limiting and quotas** per tenant/event class; do not let untrusted callers inject arbitrary `priority`, `TTL`, or routing keys to subvert retention.
- Validate **message size**, schema, content type, and payloads; avoid retaining unredacted PII/tokens in DLQs lacking retention/ACL controls.
- Restrict access to DLQs and backups; enforce **audit trails, dry runs, idempotency, and rate limits** on replays.
- Verify storage/RPO/RTO, quorum member placement, memory/disk alarms, and failure drills in staging first.
- Never purge/delete production queues to clean up labs; never simulate node loss, swap DLXs, or shrink `max-length` suddenly on live data without a tested plan.

## 34. Pre-Production Checklist

- [ ] Classified **droppable** vs. **must-deliver** messages per routing key/business contract.
- [ ] Calculated expected peak backlog and chose evidence-based count/byte caps.
- [ ] Distinguished `max-length`, `max-length-bytes`, and `messages_unacknowledged`.
- [ ] Chose the right `overflow`: `drop-head` / `reject-publish` / `reject-publish-dlx` (**classic only**).
- [ ] Verified queue type/version behavior; accounted for quorum counting and overshoot.
- [ ] Configured message TTL for retention bounds plus **deadline checks** when SLAs require strict cutoffs.
- [ ] Avoided using `x-expires` in place of message TTL; understood queue expiry does not dead-letter contents.
- [ ] Provisioned real DLX/bindings/target queue, permissions, and tested every routing key.
- [ ] Classified `x-death.reason=expired` vs. `maxlen` per source queue.
- [ ] Accounted for default dead-lettering's at-most-once risk; evaluated quorum at-least-once DLX where needed.
- [ ] Where quorum at-least-once DLX is enabled, paired with `overflow=reject-publish` and target monitoring.
- [ ] Enabled publisher confirms, handled ACK/NACK/**UNKNOWN** timeouts, and checked mandatory returns independently.
- [ ] Addressed partial fanout rejections via idempotency and reconciliation.
- [ ] Backed critical events with a transactional outbox or durable source to retry unconfirmed publishes.
- [ ] Consumers manually ACK post-commit or use Spring AUTO with transactional idempotency.
- [ ] Bounded retries with backoff, jitter, `maxAttempts`, deadlines, and zero infinite hot requeues.
- [ ] Defined DLQ retention, size budget, age/ingress alerts, and operator replay workflows.
- [ ] Built dashboards covering ready, unacked, `message_bytes_ready`, confirms, DLX, quorum, and resource alarms.
- [ ] Tested overflow-before-TTL, TTL-before-overflow, byte limits, missing DLX, and unavailable targets in staging.
- [ ] Audited effective policies/operator policies without blindly redeclaring existing queues.
- [ ] Enforced vhost/ACL/TLS/secrets, protected sensitive DLQ payloads, and secured replay actions.

## 35. Self-Assessment Questions and Exercises

1. How do `max-length` and `max-length-bytes` differ in units and scope?
2. A classic queue has `max-length=3` with 20 unacked messages and 3 ready messages. Does this violate the limit?
3. When a source uses `drop-head`, publishing M4 evicts M1. Can M4's publisher still receive an ACK?
4. How does `x-death.reason=maxlen` differ from `expired` in terms of trigger event?
5. In a queue with both 10s TTL and `max-length=3`, why can you not always assume the first message hits `maxlen`?
6. How does `reject-publish` differ from `reject-publish-dlx`? Do quorum queues support both?
7. Why does a publisher NACK during fanout to one full queue not imply other queues rejected the message?
8. Does `max-length-bytes=1024` guarantee RabbitMQ consumes under 1,024 bytes of RAM for the queue?
9. Compare per-message `expiration="3000"` against queue policy `message-ttl=10000`.
10. Why cannot queue TTL (`x-expires`) replace message TTL to move remaining messages into a DLQ?
11. A message is delivered to a consumer at second 9 of a 10s TTL and finishes processing at second 20. Does the broker abort the transaction automatically?
12. Is `x-death.queue` the source or destination of dead-lettering? By what key is `count` compacted?
13. If a DLX has no binding to a target queue, what must you fix before calling dead-lettering reliable?
14. Why can a quorum queue using at-least-once DLX become full even when `ready=0`?
15. When a quorum queue with `reject-publish` slightly exceeds `max-length`, is the broker necessarily broken?
16. Why can `drop-head` fit telemetry yet endanger payment commands?
17. Write isolated tests for **maxlen before TTL** and **TTL before maxlen** using separate queues or a clean lab reset.
18. When a publisher confirm times out after publishing, may the system generate a fresh `eventId` and retry?
19. Design retention/ACL/replay policies for a DLQ holding invoice data containing PII.
20. Write a short runbook for spiking publisher NACKs when a quorum source's `ready` count is low yet the target DLQ lost quorum.

## 36. Official References

- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`, `max-length-bytes`, ready vs. quorum delayed/pending messages, and overflow modes.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): queue message TTL, per-message TTL, queue expiration, and expired message handling.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): `maxlen`/`expired`, `x-death`, policies, routing, and safety.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): reject/overflow, overshoot, at-least-once dead lettering, and configuration prerequisites.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): operator limits, queue limits, message sizes.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/parameters): runtime policies and precedence with `x-arguments`.
- [RabbitMQ — Publisher Confirms & Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): multi-layer ACK/NACK signals, timeouts, delivery tags.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms, publisher blocking, and resource bounds.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): why unacknowledged/in-flight work needs separate bounds.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `queueDeclare`, `basicPublish`, `waitForConfirms`, `basicGet`, `basicAck`.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `CorrelationData`, `@RabbitListener`, acknowledgements, queue builders.

### Remember

**Queue length limits, TTL, and dead lettering solve three separate questions: how many messages may wait, how long they may wait, and where evicted messages go.** On classic queues, length limits primarily count **ready** messages, excluding **unacknowledged** deliveries; on quorum queues, they also count certain delayed/pending-DLX messages, and `reject-publish-dlx` **is unsupported**. `drop-head` can drop older messages while newer publishes still confirm ACK; `reject-publish` returns NACKs so applications can apply backpressure/retries, though multi-queue publishes can still be partially accepted. TTL bounds only **queue wait time**, not transaction completion deadlines. When a DLX exists, use `x-death.reason=expired` or `maxlen` to diagnose causes, but **never treat the header as proof that messages landed safely in a DLQ**. For critical data, combine **outbox + confirms + post-commit consumer ACKs + idempotency**, well-chosen policies, reliable DLQs, load caps, metrics, and recovery runbooks.
