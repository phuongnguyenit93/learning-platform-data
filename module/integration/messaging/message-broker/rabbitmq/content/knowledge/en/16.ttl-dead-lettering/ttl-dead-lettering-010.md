# Dead-Lettering Loops and How to Design Finite Paths in RabbitMQ

## 1. Context: Messages Looping Forever Without Completing

The Order Service emits an `order.created` event to RabbitMQ. The Billing Consumer hits a transient database error and rejects the message to send it into a retry queue. The retry queue waits 5 seconds and dead-letters the message back to the work queue. Billing fails again and dead-letters it again.

~~~text
orders.work.queue
    -- consumer reject, requeue=false -->
orders.retry.5s
    -- message TTL expires -->
orders.work.queue
    -- consumer reject, requeue=false -->
orders.retry.5s
    -- message TTL expires -->
... repeats infinitely if there is no stopping point
~~~

Such a loop can exist even when every exchange, binding, and queue is declared validly. No `PRECONDITION_FAILED` exception is thrown, and the original publisher already received a confirm ACK long ago. Yet the application still never finishes processing the order.

Problems this can create:

- Unbounded business latency.
- Messages bouncing back and forth across two queues and two exchanges.
- Increased disk writes, network traffic, quorum replication, and DLX republishing.
- Poison messages consuming consumer capacity; other queues getting impacted by resource alarms.
- Too many attempts at an operation that cannot succeed.
- Difficulty distinguishing transient failures, permanent data errors, and a topology accidentally routing back to itself.
- If dead-lettering runs in at-most-once mode and the destination becomes unavailable, messages can even be **lost** between hops.

This lesson belongs to the **TTL and Dead Lettering** chapter of the RabbitMQ module, connecting exchanges, queues, bindings/routing, Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retries, DLX, quorum queues, load limits, security, and cluster operations.

### Learning Objectives

After completing this lesson, you will be able to:

1. Accurately describe what a **dead-letter cycle** is, distinct from consumer `basicNack(requeue=true)`.
2. Explain RabbitMQ's mechanism to **detect and drop certain cycles** and the critical "no rejections anywhere in the cycle" condition.
3. Understand the default exchange, original routing keys, `x-dead-letter-routing-key`, and how self-loops form.
4. Model a topology as a **directed graph** and identify self-loops, two-queue cycles, and multi-queue cycles.
5. Design a **finite acyclic path** with retry stages and a parking-lot DLQ.
6. Design a **looping retry path** with bounded attempts enforced by a state machine/idempotency.
7. Distinguish `x-death`, `x-first-death-*`, and `x-last-death-*` from a business retry counter.
8. Apply Java Client, Spring AMQP, TTL, publisher confirms, and manual consumer ACKs in a way that avoids hot loops.
9. Understand default DLX limitations, the **at-least-once dead-lettering** option, and **native delayed retry** on quorum queues.
10. Test and operate finite flows with metrics, alerts, runbooks, and rollbacks.

> **Core Principle:** A reliable retry workflow must enforce **verified bounds at the topology design level or application state level**. Never treat the broker's automatic dead-letter cycle detector as a retry budget or a no-message-loss guarantee.

## 2. What Is Dead-Lettering Actually?

RabbitMQ can **republish a message from its current queue to a dead-letter exchange (DLX)** in the following situations:

| Cause | Event | Common `reason` Value |
| --- | --- | --- |
| Consumer rejection | `basicReject(tag,false)` or `basicNack(tag,false,false)` | `rejected` |
| Message expiration | Message exceeds `x-message-ttl`/`expiration` before delivery | `expired` |
| Queue overflow | Message dropped due to configured queue length/byte limit | `maxlen` |
| Quorum delivery limit | Quorum message exceeds delivery limit per version semantics | `delivery_limit` |

**Queue TTL `x-expires` is not a message dead-letter trigger:** if **an entire queue** is deleted due to unused TTL, messages inside the queue are not dead-lettered. Never use queue TTL to create a retry delay.

A DLX is simply an **ordinary exchange**, with an exchange type, bindings, and routing keys. A DLX is not a "magical error queue" automatically created by the broker. If the target exchange or binding does not exist, dead-lettered messages may be lost depending on queue type/strategy.

### 2.1. DLX Differs from Consumer Requeue

~~~java
channel.basicNack(deliveryTag, false, true);
~~~

`requeue=true` puts the **current delivery back into the queue**; it does not produce a dead-letter event or pass through the DLX.

~~~java
channel.basicNack(deliveryTag, false, false);
~~~

`requeue=false` rejects the delivery; if the queue has a DLX, the broker routes the message to the configured exchange. Thus a `work → retry → work` loop is a **DLX cycle**, whereas a poison message repeatedly hitting `nack(requeue=true)` is a **redelivery/hot requeue loop**. Both require budgets, though tracking and bounding them differ.

### 2.2. Loops Can Occur Even Without a Consumer

~~~text
Queue Q (x-message-ttl=2000)
  x-dead-letter-exchange = ""
  no x-dead-letter-routing-key set

Publisher uses default exchange:
  routing key = Q
~~~

When the message's TTL expires, the broker dead-letters via the default exchange with the **original routing key Q**. Because the default exchange routes directly by queue name, the message can return **to Q itself** without any consumer rejection. This is the exact example RabbitMQ uses to explain automatic dead-letter cycle detection.

## 3. Topology Graph: Queues Are Vertices, Dead-Letter Routes Are Edges

Represent each **queue** as a vertex. A directed edge `A → B` exists if a message dead-lettered from `A` through its DLX/routing key can be routed to `B`.

Example:

~~~mermaid
flowchart LR
    PUB["Publisher"] --> X["orders.exchange"]
    X --> W["orders.work"]
    W -->|"rejected"| DX["orders.dlx"]
    DX --> R["orders.retry.5s"]
    R -->|"expired"| RX["orders.route"]
    RX --> W
~~~

**Cycle:** `orders.work → orders.retry.5s → orders.work`. Even though RabbitMQ traverses exchanges in between, a cycle is defined by whether **the same message can return to the same queue**.

### 3.1. Common Cycle Forms

| Form | Graph | Cause |
| --- | --- | --- |
| Self-loop | `Q → Q` | Default-exchange DLX retaining routing key equal to queue name |
| Two-queue cycle | `work → retry → work` | Reject and TTL dead-lettering back and forth |
| Multi-stage cycle | `A → B → C → A` | Changed policies/bindings routing across multiple queues |
| Fanout cycle | `A → {B,C} → A` | Fanout DLX or broad topic bindings creating return paths |
| Application-level loop | `consumer → republish → work` | App publishes a new message after error, bypassing RabbitMQ DLX cycle detection |

**Having a cycle in the DLX graph does not prove "every message will loop infinitely".** For a message to traverse a cycle, it must hit dead-letter conditions at every hop. Still, a cyclic topology creates **structural risk**, especially when TTL/retry keeps triggering without a terminal path.

### 3.2. Do Not Inspect Only Queue Names

To know where a DLX from queue `A` actually leads, check every step:

1. What effective `dead-letter-exchange` does `A` have?
2. Is there an effective `dead-letter-routing-key`? If not, the broker uses the message's routing keys.
3. Is the DLX `direct`/`topic`/`fanout`/`headers` or the default exchange?
4. What bindings or alternate exchange does the DLX have?
5. Do the target queues have their own DLXs?
6. Is there message TTL, length limits, or consumer rejection on target queues?
7. Are there multiple destinations for the same routing key (fanout/topic)?

A DLX named `orders.dlx` **does not mean** messages definitely land in `orders.dlq`. You must verify bindings, effective policies, and the vhost.

## 4. How the Default Exchange Creates a Self-Loop

In AMQP 0-9-1, the **default exchange** has empty name `""`. Every queue is automatically bound to the default exchange using its queue name as the routing key.

Suppose a queue named `lab.loop.q` is declared:

~~~java
Map<String, Object> args = new HashMap<>();
args.put("x-message-ttl", 1000);
args.put("x-dead-letter-exchange", "");
// Intentionally DO NOT set x-dead-letter-routing-key.

channel.queueDeclare(
    "lab.loop.q", true, false, false, args
);
~~~

Publisher sends:

~~~java
channel.basicPublish(
    "",                       // default exchange
    "lab.loop.q",             // routing key matches queue name
    MessageProperties.PERSISTENT_BASIC,
    "cycle-test".getBytes(StandardCharsets.UTF_8)
);
~~~

~~~mermaid
flowchart TD
    P["Publish to default exchange"] --> Q["lab.loop.q<br/>TTL=1s"]
    Q -->|"expires"| E["Default exchange<br/>routing key=lab.loop.q"]
    E --> Q
~~~

When the message expires, the empty-string DLX is still **a valid exchange**: the default exchange. Because the broker preserves the original routing key, the message can route right back into the same queue. This is a **lab-only** self-loop and must never be created on production business queues.

### 4.1. Routing Key Override Stops Accidental Self-Loops

When `A` needs to dead-letter to queue `B` via the default exchange, setting `x-dead-letter-routing-key="B"` routes to `B` instead of looping back to `A`:

~~~java
args.put("x-dead-letter-exchange", "");
args.put("x-dead-letter-routing-key", "lab.parking");
~~~

However, you must **create queue B** and ensure `B` does not have a DLX routing back to `A`. Fixing a single routing key without checking the whole path can still form a cycle downstream.

### 4.2. DLX Without an Explicit Routing Key

If a queue sets no dead-letter routing key, RabbitMQ uses the **original routing keys** (plus applicable keys from sender-selected distribution). With a direct exchange, that key may send the message back to the work queue; with topic/fanout, it may fan out to multiple destinations.

**Recommendation:** Retry/parking topologies should explicitly fix **exchange + dead-letter-routing-key + binding** for every stage, rather than letting routing depend accidentally on the initial publish key.

## 5. Broker Dead-Letter Cycle Detection and Its Limits

Per RabbitMQ DLX documentation, the broker can detect a **dead-letter cycle when the same message returns to the same queue**. RabbitMQ will **drop the message if there were no rejections anywhere in the cycle**.

Read that exact condition carefully:

> If a message returns to a queue and there were no consumer rejections anywhere in that dead-letter cycle, RabbitMQ may prevent the self-loop by dropping the message.

**This is not a promise that the broker will delete messages across every retry loop.**

### 5.1. TTL-Only Cycle

~~~text
Q  -- TTL expired --> default exchange --> Q
Q  -- TTL expired --> default exchange --> Q
~~~

There are no consumer rejections; the broker has a mechanism to detect and drop it rather than looping infinitely automatically.

### 5.2. Cycle With Consumer Rejection

~~~text
work -- consumer rejects (requeue=false) --> retry
retry -- TTL expired --> work
work -- consumer rejects (requeue=false) --> retry
...
~~~

Each iteration contains a **rejection**, so the "no rejections anywhere in the cycle" condition fails. **You cannot rely on the broker to stop infinite retries.** If the business error is permanent and there is no budget, the cycle can persist indefinitely.

### 5.3. Why Never Use the Cycle Detector as a Business Mechanism?

- It does not distinguish transient errors from permanent data errors.
- It can **drop messages**, causing loss of failure evidence without an outbox/parking queue.
- It provides no business retry budget or desired backoff schedule.
- Application republishes create new messages that can bypass broker DLX cycle tracking.
- Cycle detection does not guarantee each DLX hop was **durably stored**.
- Paths involving consumer rejections bypass automatic dropping and keep looping.

You need system-defined **terminal states**: `SUCCEEDED`, `PARKED`, `DEAD`, or `EXPIRED` backed by sufficient reconciliation data.

## 6. Building Finite Paths: The Attempt-Numbered Model

Do not cap only "wait seconds" or "logged loops". A retry flow must specify **maximum attempts**, actions per error class, and terminal states.

Example policy:

| Business Attempt | State | Action on Transient Error |
| ---: | --- | --- |
| 1 | `work.0` | Route to `retry.1`, wait 2 seconds |
| 2 | `work.1` | Route to `retry.2`, wait 8 seconds |
| 3 | `work.2` | Route to `parking` for investigation |
| Afterward | `parking` | **Does not automatically dead-letter back to work** |

~~~mermaid
flowchart LR
    P["Publisher"] --> W0["work.0<br/>attempt 1"]
    W0 -->|"reject"| R1["retry.1<br/>TTL 2s"]
    R1 -->|"expire"| W1["work.1<br/>attempt 2"]
    W1 -->|"reject"| R2["retry.2<br/>TTL 8s"]
    R2 -->|"expire"| W2["work.2<br/>attempt 3"]
    W2 -->|"reject"| PK["parking-lot DLQ<br/>terminal"]
    W0 -.->|"success ACK"| DONE["DONE"]
    W1 -.->|"success ACK"| DONE
    W2 -.->|"success ACK"| DONE
~~~

This is a **directed acyclic graph (DAG)** over queues: no edge leads back to a previously visited queue. Each message traverses at most three business delivery stages if all attempts are handled and settled per the diagram, without relying on RabbitMQ's auto-drop cycle detector.

**Limitation:** Connection crashes, lost consumer ACKs, and redeliveries can generate extra delivery attempts **within the same stage**. A DAG bounds the **number of dead-letter stage hops**, not strictly the number of times a consumer callback runs if channels repeatedly crash. When a strict upper bound on business side effects is needed, add durable event state/idempotency/delivery-limit and controlled shutdown/recovery.

## 7. Two Valid Designs: Acyclic DAG vs. Budgeted Cycle

| Approach | Diagram | Strengths | Weaknesses |
| --- | --- | --- | --- |
| **Multi-stage DAG** | `work.0 → retry.1 → work.1 → retry.2 → work.2 → parking` | Provably finite in topology, easy to audit | Many queues/exchanges/bindings |
| **Budgeted retry cycle** | `work ↔ retry → parking` | Fewer queues, flexible delays | Must accurately track attempt counts and terminal decisions |
| **Durable outbox scheduler** | `DB pending → publish attempt → success/parking` | Durable retry state, flexible policy | Requires DB/job worker and atomic/idempotent transitions |
| **Quorum native delayed retry** | Message delayed within same quorum queue | Avoids DLX hops for retries | Depends on version/policy and `delivery-count` semantics |

Approach 1 excels at illustrating a **finite loop-free topology**. Approach 2 is common in production, but is **safe only with a strict budget**. You cannot simply wire `work.DLX → retry.TTL.DLX → work` and trust RabbitMQ to stop it.

### 7.1. Invariants Across All Strategies

1. Every message carries a stable business `eventId`.
2. Durable source data exists if the business cannot tolerate event loss.
3. An attempt is **ACKed only after successful processing or durable handoff** to the next responsible system.
4. Every error branch leads somewhere explicit: retry, parking, or business compensation.
5. Messages in parking **never loop back automatically to work**.
6. Enforce upper bounds on time/attempts and monitor non-terminal messages.
7. Consumer idempotency prevents duplicate side effects during publish/ACK/connection failures.

## 8. Designing a DAG: Routing Keys as "Stage Numbers"

Instead of one DLX looping back to the same work queue, use **one direct exchange** with distinct routing keys:

~~~text
Exchange: lab.orders.route (direct)

routing key    -> queue
--------------------------------
work.0         -> lab.orders.work.0
retry.1        -> lab.orders.retry.1
work.1         -> lab.orders.work.1
retry.2        -> lab.orders.retry.2
work.2         -> lab.orders.work.2
parking        -> lab.orders.parking
~~~

Configure effective DLX per queue:

| Source Queue | Dead-Letter Exchange | Dead-Letter Routing Key | Outcome |
| --- | --- | --- | --- |
| `work.0` | `lab.orders.route` | `retry.1` | Retry stage 1 |
| `retry.1` | `lab.orders.route` | `work.1` | After TTL, to work 1 |
| `work.1` | `lab.orders.route` | `retry.2` | Retry stage 2 |
| `retry.2` | `lab.orders.route` | `work.2` | After TTL, to work 2 |
| `work.2` | `lab.orders.route` | `parking` | Budget exhausted, parking |
| `parking` | **Unconfigured** | — | Terminal (no automatic replay) |

Retry queues use `x-message-ttl`, **never `x-expires`**. Queue TTL deletes the entire queue when idle and does **not** dead-letter its contents.

### 8.1. Benefits of One Exchange With Explicit Keys

- Every edge is explicit; one routing key maps to **one destination queue** in the diagram.
- The DAG can be validated statically before deployment.
- Consumers do not need to parse `x-death` to decide the next stage.
- No application republish needed when a consumer rejects: RabbitMQ routes according to effective DLX.
- Terminal queue holds messages for investigation and controlled replay.

**Limitation:** Another exchange type or an added binding can introduce fanout/multiple destinations. Always inspect **effective bindings** operationally rather than trusting static config tables in docs.

## 9. Budgeted Cycles: Requiring a Separate Business Counter

With topology:

~~~mermaid
flowchart LR
    W["work"] -->|"consumer reject"| R["retry: TTL=5s"]
    R -->|"expire"| W
    W -->|"after MAX attempts"| PK["parking"]
~~~

A **finite rule** looks like:

~~~text
eventId=evt-42
businessAttempt=1
maxBusinessAttempts=3

receive -> validate eventId/idempotency
  if success:
      commit -> ACK
  else if temporary && businessAttempt < max:
      schedule next attempt durably -> ACK only after handoff
  else:
      park durably -> ACK only after handoff
~~~

When a work queue already has a static DLX pointing to the retry queue, calling `basicNack(requeue=false)` on the **final attempt** still sends it to the retry queue. To divert to parking, the consumer needs a **different handoff mechanism**: such as persisting a durable outbox row and ACKing, or publishing to parking with publisher confirms/mandatory checks before ACKing.

**A static queue DLX cannot dynamically branch based on business attempt count** without consumer logic or stage queues/bindings/extensions.

### 9.1. Why Adding a `retryCount` Header Is Not Enough

- Broker internal dead-lettering does not automatically increment a custom application `retryCount`.
- Incrementing a header usually forces the consumer to **republish** a new message rather than mutating the existing one.
- Republish-then-ACK is two non-atomic steps, leaving a loss/duplication window.
- Publisher confirm timeout yields UNKNOWN, not guaranteed failure.
- Application restarts must recover retry budgets from durable storage, not an in-memory map.

Thus headers serve as **useful metadata**, never the sole source of truth for critical financial/order workflows.

## 10. `x-death`: Dead-Letter History, Not a Business Retry Counter

In AMQP 0-9-1, RabbitMQ attaches the `x-death` header when dead-lettering a message. It is a **list of entries**, compacted by `{queue, reason}` pair, ordered by **recency** with the newest entry first.

Suppose a message traverses:

~~~text
work.0 -- rejected --> retry.1
retry.1 -- expired --> work.1
work.1 -- rejected --> retry.2
retry.2 -- expired --> work.2
work.2 -- rejected --> parking
~~~

At parking, the message can carry entries representing:

| Queue | Reason | Typical Count |
| --- | --- | ---: |
| `work.0` | `rejected` | 1 |
| `retry.1` | `expired` | 1 |
| `work.1` | `rejected` | 1 |
| `retry.2` | `expired` | 1 |
| `work.2` | `rejected` | 1 |

That represents **5 dead-letter events** across **3 business attempts**, not 5 business runs of the Billing Service. When the same queue/reason occurs repeatedly, RabbitMQ **aggregates `count` into the existing entry** instead of appending unboundedly.

### 10.1. Fields Worth Inspecting

| Header / Field | Purpose |
| --- | --- |
| `x-death[].queue` | Queue where the death event occurred |
| `x-death[].reason` | `rejected`, `expired`, `maxlen`, `delivery_limit` |
| `x-death[].count` | Event count for that **`queue/reason` pair** |
| `x-death[].exchange` | Exchange before the recorded dead-lettering |
| `x-death[].routing-keys` | Associated routing keys |
| `x-death[].time` | Timestamp of the first death event in that pair on AMQP 0-9-1 |
| `x-death[].original-expiration` | Original TTL when per-message expiration was used |
| `x-first-death-queue/reason/exchange` | First dead-letter occurrence |
| `x-last-death-queue/reason/exchange` | Most recent dead-letter occurrence |

`x-first-death-*` never changes after the first event; `x-last-death-*` updates on subsequent dead-letterings.

### 10.2. Never Take `x-death[0]` and Treat It as `retryCount`

If the latest entry is `{queue=retry.2, reason=expired, count=1}`, that is **not** the consumer attempt count. Even one loop creates two reasons across two queues. Depending on when read, `x-death[0]` could be `expired` on the retry queue or `rejected` on the work queue.

If you only need diagnostics on rejections from the **work queue** in a stable topology, you can filter entries by **queue + `reason=rejected`**. Even then, it still omits:

- Consumer crashes with unacked deliveries (does not create the same `x-death` entry).
- `basicNack(requeue=true)` (not a dead-letter event).
- Application republishes creating new messages.
- Queue name changes across topology migrations.
- Entry compaction and AMQP protocol version differences.

To enforce a strict business processing budget, use **event ID + durably persisted attempt state**, not broker metadata alone.

### 10.3. Java Client Reading `x-death` for Diagnostics

~~~java
import com.rabbitmq.client.AMQP;
import java.util.List;
import java.util.Map;

public final class DeadLetterHistory {
    public static void printHistory(AMQP.BasicProperties props) {
        Map<String, Object> headers = props.getHeaders();
        if (headers == null) {
            return;
        }
        Object raw = headers.get("x-death");
        if (!(raw instanceof List<?> entries)) {
            return;
        }

        for (Object entry : entries) {
            if (!(entry instanceof Map<?, ?> death)) {
                continue;
            }
            Object queue = death.get("queue");
            Object reason = death.get("reason");
            Object count = death.get("count");

            System.out.println(
                "dead-letter: queue=" + queue
                + " reason=" + reason
                + " count=" + count);
        }
    }
}
~~~

This snippet requires **Java 17+** for `instanceof` pattern matching. On Java 11, replace with traditional `instanceof` checks and casts. `LongString`/numeric types returned by the Java Client must be handled per actual data types. Never modify/forge broker-owned `x-death` headers to enforce retry budgets.

## 11. TTL and Dead-Letter Cycles: Easy Misconceptions

Message TTL measures **how long a message sits in a queue**, not how many times a consumer handles it. Once a message reaches TTL, the broker can dead-letter it to an exchange if properly configured.

| Configuration | What Happens | Finite Retry? |
| --- | --- | --- |
| `work.DLX=retry`, `retry.TTL=5s`, `retry.DLX=work` | Delayed DLX loop | **No**, without a budget |
| `work.DLX=parking`, `parking` has no DLX | Single hop then terminal | Yes, if routed properly |
| `work.0 → retry.1 → work.1 → retry.2 → work.2 → parking` | Bounded by stages | Yes, modulo external redeliveries |
| `retry.x-expires=5000` | Deletes **retry queue** when idle | **No**: deletes data, does not dead-letter |
| `retry.x-message-ttl=5000` | Message expires and triggers DLX | Valid delay stage |
| `basicNack(...,requeue=true)` | Message returns to current queue | Bypasses DLX, needs separate budget |

### 11.1. Dead-Lettering Strips Original TTL

RabbitMQ AMQP 0-9-1 **removes the `expiration` property** during dead-lettering so the same per-message TTL does not expire repeatedly at downstream queues; the prior value can appear in `x-death[].original-expiration`.

This means:

- A message published with `expiration="1000"` arriving at a retry queue after dead-lettering **does not automatically keep a 1-second TTL**.
- Retry delays should rely on **`x-message-ttl` on the retry queue** when building TTL-bucket delays.
- Requeue cycles inside one queue and dead-letter hops to another queue **do not share identical expiry semantics**.

### 11.2. Expiration Does Not Act Like a Millisecond Scheduler

RabbitMQ may dead-letter expired messages only when they reach the head of the queue, depending on queue type/policy. With mixed per-message TTLs, a shorter-TTL message sitting behind a longer-TTL message can be delayed in cleanup. Use **delay buckets** or native delayed retry/schedulers when SLAs demand tight control.

**A message expiring in a work queue** carries different business implications than one expiring in a retry queue. Never share one blanket DLX policy across all queues without clearly defining both cases.

## 12. Java Client: Full Six-Queue DAG Topology

This lab builds a small **acyclic** topology:

~~~text
exchange=lab.dlx.<id>.route       (direct, durable)

work.0   -(reject)-> retry.1
retry.1  -(TTL 2s)-> work.1
work.1   -(reject)-> retry.2
retry.2  -(TTL 4s)-> work.2
work.2   -(reject)-> parking
parking  -(no DLX)-> terminal
~~~

All queues are durable, non-exclusive, and non-auto-delete. Messages are published persistent with publisher confirms enabled. Consumers on the three work stages **intentionally reject** the message to illustrate three processing attempts ending in parking.

### 12.1. Java 11+ Program Runnable on a RabbitMQ Lab

Requires a matching `com.rabbitmq:amqp-client` Maven/Gradle dependency. Lab broker at `localhost:5672`; credentials via `RABBITMQ_USER` / `RABBITMQ_PASSWORD`.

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
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class FiniteDeadLetterRouteLab {

    private static final String[] KEYS = {
        "work.0", "retry.1", "work.1",
        "retry.2", "work.2", "parking"
    };

    private static final String[] NEXT = {
        "retry.1", "work.1", "retry.2",
        "work.2", "parking", null
    };

    private static final Integer[] TTL = {
        null, 2_000, null, 4_000, null, null
    };

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER / RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        // Unique exchange/queues per run, lab use only.
        String suffix = UUID.randomUUID()
            .toString().replace("-", "");
        String exchange = "lab.dlx." + suffix + ".route";
        String[] queues = new String[KEYS.length];

        try (Connection pubConn =
                 factory.newConnection("finite-route-publisher");
             Connection consumerConn =
                 factory.newConnection("finite-route-consumer");
             Channel pub = pubConn.createChannel();
             Channel con = consumerConn.createChannel()) {

            pub.exchangeDeclare(
                exchange, BuiltinExchangeType.DIRECT, true);

            for (int i = 0; i < KEYS.length; i++) {
                String queue = "lab.dlx." + suffix + "." + KEYS[i];
                queues[i] = queue;
                Map<String, Object> config = new HashMap<>();
                config.put("x-queue-type", "classic");

                if (TTL[i] != null) {
                    config.put("x-message-ttl", TTL[i]);
                }
                if (NEXT[i] != null) {
                    config.put("x-dead-letter-exchange", exchange);
                    config.put("x-dead-letter-routing-key", NEXT[i]);
                }

                pub.queueDeclare(
                    queue, true, false, false, config);
                pub.queueBind(queue, exchange, KEYS[i]);
            }

            // Consumers listen only on work.0 / work.1 / work.2.
            con.basicQos(1);
            for (int i : new int[]{0, 2, 4}) {
                final String stageName = KEYS[i];
                final String workQueue = queues[i];

                con.basicConsume(
                    workQueue, false,
                    (consumerTag, delivery) -> {
                        String body = new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8);
                        System.out.println(
                            "ATTEMPT stage=" + stageName
                            + " body=" + body);

                        // Lab: intentionally reject to move to next stage.
                        // Do not use requeue=true because then
                        // the message does NOT pass through DLX.
                        con.basicReject(
                            delivery.getEnvelope()
                                .getDeliveryTag(),
                            false);
                    },
                    tag -> System.err.println(
                        "Consumer cancelled: " + tag)
                );
            }

            AtomicBoolean returned = new AtomicBoolean(false);
            pub.addReturnListener(returnMessage -> {
                returned.set(true);
                System.err.println(
                    "UNROUTABLE: " + returnMessage.getReplyText());
            });

            pub.confirmSelect();
            String eventId = "evt-" + UUID.randomUUID();
            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .deliveryMode(2)
                    .contentType("text/plain")
                    .build();

            pub.basicPublish(
                exchange, "work.0", true, props,
                eventId.getBytes(StandardCharsets.UTF_8)
            );

            pub.waitForConfirmsOrDie(10_000L);
            if (returned.get()) {
                throw new IllegalStateException(
                    "Initial publication was not routed");
            }

            // No consumer on parking.
            // Observe terminal arrival within 25s max.
            GetResponse terminal = null;
            long until = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(25);

            while (System.nanoTime() < until) {
                terminal = pub.basicGet(queues[5], false);
                if (terminal != null) {
                    break;
                }
                Thread.sleep(250L);
            }

            if (terminal == null) {
                throw new IllegalStateException(
                    "Parking message not observed; "
                    + "inspect lab queues " + suffix);
            }

            String parkedEvent = new String(
                terminal.getBody(), StandardCharsets.UTF_8);
            System.out.println(
                "TERMINAL PARKING event=" + parkedEvent);
            System.out.println(
                "x-death="
                + terminal.getProps().getHeaders().get("x-death")
            );

            pub.basicAck(
                terminal.getEnvelope().getDeliveryTag(), false);

            // Only after terminal read/ACK succeeds,
            // clean up ONLY unique lab resources.
            for (String queue : queues) {
                pub.queueDelete(queue);
            }
            pub.exchangeDelete(exchange);
            System.out.println("PASS: finite route, no cycle");
        }
    }
}
~~~

### 12.2. What Happens at Each Hop?

1. `pub.basicPublish(exchange,"work.0",...)` routes the message into `work.0`.
2. `work.0` consumer calls `basicReject(requeue=false)`, and the broker dead-letters using key `retry.1`.
3. `retry.1` holds the message **for at least its ~2-second message TTL before cleanup/dead-lettering**. Since it has no consumer, the message routes to `work.1` upon expiration.
4. `work.1` consumer rejects; broker dead-letters to `retry.2`.
5. `retry.2` has a 4-second message TTL, then routes to `work.2`.
6. `work.2` consumer rejects; broker sends to `parking`.
7. `parking` **has no DLX**, so the message cannot loop back to the beginning.

Total logical delay is around 6 seconds plus processing and scheduling overhead. **There is no guarantee** the terminal copy appears at millisecond 6,000.

### 12.3. Why Separate Publisher and Consumer Connections?

- The publisher channel handles `confirmSelect`, return callbacks, and polling the terminal queue.
- The consumer channel holds three consumer tags and manual rejections.
- Callbacks call `basicReject` only on the **consumer channel** that received the delivery.
- Avoid sharing one channel across concurrent publishing and ACKing, reducing Java Client channel race hazards.
- The lab uses persistent messages on durable queues. Production additionally needs DLX safety and outbox/idempotency, not flags alone.

### 12.4. Practical Limitations

- The program **intentionally fails every attempt**: this is a topology test simulation with no business database.
- Uses **classic queues** to focus on finite DLX routing. With quorum queues, you also get delivery-limit, replication, dead-letter strategies, and delayed retry semantics.
- Does not perform I/O fault injection or lost-confirm testing.
- If the lab misses the terminal message before timeout, UUID queues are left intact so you can inspect and clean up manually. Never delete arbitrary queues in production.
- The program deletes only its **own successful run's** resources after verifying terminal delivery.
- Consumer delivery/cleanup scheduling may vary; the test invariant is **terminal arrival without looping back to `work.0`**.
- Reading terminal via `basicGet` and ACKing is demo-only; a real parking service must durably record exception/attempt state and support reconciliation.

## 13. Proving Finiteness via Stage Ordering

For the DAG, every dead-letter hop strictly increases the stage index:

~~~text
stage(work.0)  = 0
stage(retry.1) = 1
stage(work.1)  = 2
stage(retry.2) = 3
stage(work.2)  = 4
stage(parking) = 5
~~~

Every valid edge satisfies:

\[
stage(destination) > stage(source)
\]

Because stage is bounded above by 5, **no DLX cycle can exist in this graph**. This is a finiteness proof via a **strictly increasing ranking function**.

### 13.1. Pre-Deployment Topology Review Process

Build an inventory:

~~~text
queueName, effectiveDlx, effectiveDeadLetterRoutingKey,
effectiveMessageTtl, bindingsOfDlx
~~~

Then:

1. Resolve all destination queues for every dead-letter route.
2. List all possible `queue → queue` edges.
3. Run DFS/topological sort or verify strictly increasing stage numbers.
4. Fail the check on any self-loop, back-edge, or fanout to a lower stage queue.
5. Verify the parking queue has no outgoing DLX.
6. Verify target exchanges/bindings exist and do not dead-end unexpectedly.
7. Evaluate actual broker policies and operator policies, not source code alone.

### 13.2. Cycle Detection Pseudocode

~~~text
graph = buildQueueDeadLetterAdjacency(queues, exchanges, bindings)

color[node] in {WHITE, GRAY, BLACK}

visit(node):
    color[node] = GRAY
    for neighbor in graph[node]:
        if color[neighbor] == GRAY:
            report "CYCLE", node, neighbor
        if color[neighbor] == WHITE:
            visit(neighbor)
    color[node] = BLACK

for queue in graph:
    if color[queue] == WHITE:
        visit(queue)
~~~

This is a **structural analysis**: it finds **potential cycles**, without proving every message will traverse the full loop. For budgeted retry loops, flagged cycles are acceptable **only when** backed by a verifiable terminal state machine.

## 14. Which Topology Changes Break a DAG?

Initially, the diagram is safe:

~~~text
work.0 -> retry.1 -> work.1 -> retry.2 -> work.2 -> parking
~~~

An operator adds one binding:

~~~text
exchange lab.orders.route
routing key parking -> queue work.0
~~~

When `work.2` dead-letters with key `parking`, messages route to **both `parking` and `work.0`**, forming a branch back to stage 0. The broker begins duplicating or looping messages even though application declaration code never changed.

### 14.1. Changes That Require Verification

- New bindings on the DLX, especially topic `#` or fanout bindings.
- Exchange type migrations or newly added alternate exchanges.
- Policies modifying DLX/routing keys on work/retry/parking queues.
- Spring `RabbitAdmin` redeclaring bindings during rollouts.
- New queues created whose names match routing keys on the default exchange.
- A consumer/bridge republishing messages back into an earlier stage.
- DLQ replay scripts sending all messages back to `work.0` without bounds.

**Takeaway:** The true safety graph is the **effective topology on the broker**, not just source code or an old diagram. Every change requires re-running graph checks and observing live routing.

## 15. Spring AMQP: Declaring a DAG Using `Declarables`

In Spring Boot with `spring-boot-starter-amqp`, a single `Declarables` bean can bundle the exchange, 6 queues, and 6 bindings. This lab preserves the same exchange and key pattern as the Java Client in Section 12.

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FiniteDeadLetterTopology {

    private static final String X =
        "lab.spring.orders.route";

    @Bean
    Declarables finiteDeadLetterRoutes() {
        DirectExchange exchange =
            new DirectExchange(X, true, false);

        Queue work0 = QueueBuilder
            .durable("lab.spring.orders.work.0")
            .deadLetterExchange(X)
            .deadLetterRoutingKey("retry.1")
            .build();

        Queue retry1 = QueueBuilder
            .durable("lab.spring.orders.retry.1")
            .ttl(2_000) // MESSAGE TTL, not queue TTL
            .deadLetterExchange(X)
            .deadLetterRoutingKey("work.1")
            .build();

        Queue work1 = QueueBuilder
            .durable("lab.spring.orders.work.1")
            .deadLetterExchange(X)
            .deadLetterRoutingKey("retry.2")
            .build();

        Queue retry2 = QueueBuilder
            .durable("lab.spring.orders.retry.2")
            .ttl(8_000)
            .deadLetterExchange(X)
            .deadLetterRoutingKey("work.2")
            .build();

        Queue work2 = QueueBuilder
            .durable("lab.spring.orders.work.2")
            .deadLetterExchange(X)
            .deadLetterRoutingKey("parking")
            .build();

        Queue parking = QueueBuilder
            .durable("lab.spring.orders.parking")
            // NO deadLetterExchange back to work.
            .build();

        return new Declarables(
            exchange,
            work0, retry1, work1, retry2, work2, parking,
            BindingBuilder.bind(work0)
                .to(exchange).with("work.0"),
            BindingBuilder.bind(retry1)
                .to(exchange).with("retry.1"),
            BindingBuilder.bind(work1)
                .to(exchange).with("work.1"),
            BindingBuilder.bind(retry2)
                .to(exchange).with("retry.2"),
            BindingBuilder.bind(work2)
                .to(exchange).with("work.2"),
            BindingBuilder.bind(parking)
                .to(exchange).with("parking")
        );
    }
}
~~~

### 15.1. What Makes This DAG Finite?

- `work.0` has a single DLX edge to `retry.1`.
- `retry.1` has its own TTL and a single edge to `work.1`.
- `work.1` leads to `retry.2`; `retry.2` leads to `work.2`.
- `work.2` leads to `parking`.
- `parking` has no DLX/TTL routing back into work stages.

If Spring `RabbitAdmin` is enabled with permissions, the framework can declare these resources. In production, establish a clear **topology owner** so multiple services do not modify or create uncontrolled bindings.

### 15.2. Never Modify Queue Arguments In-Place by Redeclaring

`deadLetterExchange`/`deadLetterRoutingKey` and `ttl` are declared as `x-arguments`. If queues with the same names already exist with different arguments, redeclaration can throw `PRECONDITION_FAILED`. Production should generally use **RabbitMQ policies** for dead-lettering and TTL so changes do not require deleting queues; for fresh lab topologies and teaching code, `x-arguments` make wiring explicit.

**Never delete a queue holding a backlog just to alter a parameter in production.** When changing queue type or incompatible structures, use expand–migrate–contract and reconcile message IDs.

## 16. Spring Listener: Reject at the Right Stage, ACK After Business Commit

The DAG has three work queues, so listeners attach only to `work.0`, `work.1`, and `work.2`. Do **not** attach consumers to retry queues: they must hold messages until TTL expiration triggers dead-lettering.

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: lab-password-change
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        prefetch: 1
        acknowledge-mode: manual
        concurrency: 1
        max-concurrency: 1
~~~

These credentials are **for labs only**. Production requires secrets/TLS and least-privilege vhost permissions.

### 16.1. Listener Handling Work Stages

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class FiniteOrdersListener {

    private final OrderBusinessHandler handler;

    public FiniteOrdersListener(OrderBusinessHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(
        queues = {
            "lab.spring.orders.work.0",
            "lab.spring.orders.work.1",
            "lab.spring.orders.work.2"
        },
        ackMode = "MANUAL",
        concurrency = "1"
    )
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties()
            .getDeliveryTag();
        String eventId = message.getMessageProperties()
            .getMessageId();

        if (eventId == null || eventId.isBlank()) {
            // Lab: route through subsequent stage then terminal.
            // Production: may require separate classification.
            channel.basicReject(tag, false);
            return;
        }

        try {
            // In real services: inbox/idempotency + DB commit.
            handler.applyOnce(eventId, message.getBody());
        } catch (RuntimeException businessError) {
            // Reject WITHOUT requeue => follows current queue's
            // DLX to next stage. At work.2, goes to parking.
            channel.basicReject(tag, false);
            return;
        }

        // Do not place basicAck inside the business try/catch above,
        // avoiding an error after ACK leading to rejecting the same tag.
        channel.basicAck(tag, false);
    }

    public interface OrderBusinessHandler {
        void applyOnce(String eventId, byte[] payload);
    }
}
~~~

A real `OrderBusinessHandler` implementation must be registered as a Spring bean. This example focuses on the ACK/reject contract without supplying a business database.

### 16.2. Why Use `basicReject(false)` in the Lab?

Calling `basicReject(tag,false)` on `work.0`, `work.1`, or `work.2` triggers the configured DLX of the **current queue**. Using `basicNack(tag,false,true)` requeues to the **same queue**, bypassing the stage graph.

If an application encounters an **invalid event requiring immediate parking**, the static DAG above cannot short-circuit via a single `basicReject(false)` at `work.0` — it would pass through `retry.1`. When failure classification is required:

- Write a durable parking/outbox record and ACK, or
- Use a dedicated topology/route for permanent errors, or
- Use a retry coordinator instead of a static DAG.

Never force every failure through all retry stages unnecessarily. Unrecoverable schema errors should not waste retry cycles if the architecture supports immediate termination.

### 16.3. Spring `AcknowledgeMode.AUTO` Differs from AMQP `autoAck`

Spring listener `AUTO` normally ACKs after the method completes cleanly; AMQP `autoAck=true` means the broker considers the message accepted before business execution. This example uses `MANUAL` for explicit `basicAck`/`basicReject` control.

If a listener throws an exception outside handled branches, configure the container/error handler to avoid infinite hot requeues. With `defaultRequeueRejected=false`, a full DLX is needed to avoid drops; with MANUAL, ensure every code path settles deliveries or handles shutdown/recovery cleanly.

## 17. Budgeted Cycle: Durable State Machine Instead of Relying Only on `x-death`

When needing multi-tier retry delays without maintaining six queues, you can use **one work queue and one retry queue**; physically this forms a cycle, yet it **must never** become an infinite state loop.

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> PROCESSING: Consumer receives event
    PROCESSING --> SUCCEEDED: Commit business, ACK
    PROCESSING --> WAITING: Retryable error & attempt < MAX
    WAITING --> PROCESSING: Retry scheduled and delivered
    PROCESSING --> PARK_PENDING: Permanent error or attempt >= MAX
    PARK_PENDING --> PARKED: Durable parking handoff
    PARKED --> [*]
    SUCCEEDED --> [*]
~~~

States live in a **database/outbox or equivalent durable store**, not merely in message headers or a `ConcurrentHashMap`.

### 17.1. Durable Attempt Table

~~~sql
CREATE TABLE message_processing_state (
    consumer_name   VARCHAR(100) NOT NULL,
    event_id        VARCHAR(100) NOT NULL,
    attempt_count   INTEGER NOT NULL,
    state           VARCHAR(30) NOT NULL,
    next_attempt_at TIMESTAMP NULL,
    updated_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Each time a consumer **actually starts processing** an event and commits the transition, increment `attempt_count` with concurrency control. If the event is already `SUCCEEDED` or `PARKED`, do not run business effects again.

### 17.2. Bounded Transitions

~~~text
MAX_ATTEMPTS = 3

OnDelivery(eventId, payload):
  BEGIN TRANSACTION
    lock processing row by (consumerName, eventId)
    if state in {SUCCEEDED, PARKED}:
        COMMIT; ACK as duplicate; STOP

    if state is currently PROCESSING by another owner:
        choose backoff/defer, not parallel business effect
    else:
        attempt_count += 1
        set state=PROCESSING
    COMMIT

  try apply business idempotently:
      save result / state SUCCEEDED durably
      ACK delivery

  on retryable exception:
      if attempt_count < MAX_ATTEMPTS:
          durably persist WAITING + next_attempt_at
          ACK only after durable retry ownership is recorded
      else:
          durably persist PARK_PENDING + payload/reference
          ACK only after durable parking ownership is recorded

  on permanent exception:
      durable parking handoff, no more retry
~~~

This is **state-transition pseudocode**: production requires fencing/leases for crash recovery while `PROCESSING`, transactional DB updates, and idempotency for external side effects. Never treat "publish retry then ACK" as an atomic AMQP transaction.

### 17.3. Publish-Then-ACK Has Two Failure Windows

If the consumer directly republishes retry/parking messages:

~~~text
1. Publish retry copy / parking copy.
2. Wait for publisher confirm and check mandatory returns.
3. ACK original delivery.
~~~

If the publisher confirm is lost, the copy may already have arrived; if the original ACK is lost, both copies may exist. Require **stable business event IDs + consumer idempotency**. Use a **dedicated publisher connection/channel** for blocking waits; avoid deadlocking client I/O threads by awaiting confirms inside consumer callbacks inappropriately.

For workflows requiring crash safety, prefer a **transactional outbox** persisting retry/parking intent alongside state in the DB, dispatched with confirms. The original delivery is ACKed after durable handoff per policy, not merely after submitting a task to an in-memory executor.

### 17.4. Attempt Count Is Not Broker Delivery Count

A `basicNack(requeue=true)`, channel crash, or duplicate publish can invoke the callback again without counting as a transactionally recorded **new business attempt**. Upper bounds can apply to **both business attempts and broker delivery attempts** depending on failure models, provided each counter is defined unambiguously.

With multiple consumer replicas, use row locking/unique constraints/fencing so two instances do not consume budget concurrently and cause double side effects.

## 18. Quorum Queues: Retry Limits Differ Slightly From Classic Queues

Quorum queues provide poison-message handling, delivery counters, and safer DLX options. Still, those features **do not automatically constitute a complete business retry policy**.

### 18.1. Delivery Limit by RabbitMQ Version

RabbitMQ **4.0+** sets a default `delivery-limit=20` for quorum queues; messages exceeding the limit are dropped or dead-lettered if an appropriate DLX exists.

From RabbitMQ **4.3+**:

| Signal | `x-acquired-count` | `x-delivery-count` |
| --- | :---: | :---: |
| Broker assigns delivery to consumer | Increments per acquired semantics | Not necessarily |
| AMQP 0-9-1 `basic.nack` | Increments | **Does not increment** |
| AMQP 0-9-1 `basic.reject` | Increments | **Increments** |
| Channel/connection crash | Increments | **Increments** |

`delivery-limit` evaluates **`x-delivery-count`**, rather than `x-acquired-count` as prior to 4.3.

Consequently, a consumer repeatedly calling `basicNack(tag,false,true)` on RabbitMQ 4.3+ can requeue indefinitely without hitting the 20 limit. If you want the broker to count failed deliveries, consider `basicReject` per policy or enforce application retry budgets, delayed retries, and parking.

**Never confuse `x-death.count` (dead-letter events) with `x-acquired-count` and `x-delivery-count` (quorum delivery history).** None of the three equals business DB commit count.

### 18.2. Native Delayed Retry for Quorum 4.3+

RabbitMQ 4.3+ supports **delayed retries natively inside quorum queues**. The broker can hold returned messages until a ready-at timestamp, **avoiding a `work ↔ retry` DLX cycle**.

Example policy (applied only to queues matching a lab prefix verified as quorum queues):

~~~bash
rabbitmqctl set_policy lab-qq-delay \
  '^lab[.]qq[.]' \
  '{"delayed-retry-type":"all","delayed-retry-min":1000,"delayed-retry-max":30000}' \
  --apply-to quorum_queues \
  --priority 10
~~~

Parameters:

- `delayed-retry-type=all`: applies to returned messages according to policy semantics.
- `delayed-retry-min=1000`: minimum delay of 1,000 milliseconds.
- `delayed-retry-max=30000`: maximum delay of 30,000 milliseconds.
- Linear delay scales with `delivery-count` capped at max; since `basic.nack` **does not increment `delivery-count` in 4.3+**, do not assume every NACK increases delay.

**Native delay eliminates DLX hops and at-most-once DLX loss risks**, yet still requires terminal policies: successful ACK, permanent reject/parking, or durable state stopping retries.

### 18.3. DLX Is Still Needed for Poison Messages

Native delayed retry does not replace a DLX when a message must eventually move to parking after hitting its delivery limit or an unrecoverable error. Choose a terminal DLX configuration that never automatically returns messages to the work queue.

## 19. Quorum At-Least-Once Dead-Lettering and Hop-by-Hop Safety

Default RabbitMQ dead-lettering is fundamentally an **internal republish**, not an atomic transaction between source and destination queues.

- With default **at-most-once** DLX, the broker may delete the message from source after publishing to the DLX even if the target queue never durably saved it; target unavailability risks message loss.
- With a quorum queue configured for **at-least-once dead-lettering**, the source retains the message while an internal worker republishes to targets and awaits publisher confirms; failures retry, creating **duplicate risk at targets**.
- Unconfirmed dead-letter transfers keep consuming source disk/memory, affecting queue limits and broker resource alarms.

### 19.1. Configuration Prerequisites

Per RabbitMQ quorum queue docs, a quorum source typically requires:

1. `dead-letter-strategy=at-least-once`.
2. `overflow=reject-publish`; do not use default `drop-head` when wanting at-least-once.
3. Defined `dead-letter-exchange` with bindings to target queues.
4. Required RabbitMQ version features/capabilities enabled (check `stream_queue` feature flag docs if needed).
5. Capacity/retention headroom and monitoring for dead letters awaiting transfer confirmation.

Basic example policy:

~~~bash
rabbitmqctl set_policy qq-safe-dlx \
  '^orders[.]qq[.]' \
  '{"dead-letter-strategy":"at-least-once","overflow":"reject-publish","dead-letter-exchange":"orders.parking.dlx"}' \
  --apply-to quorum_queues \
  --priority 10
~~~

**Example only for pre-created quorum queues and topology.** Version/feature flags, default delivery-limit interaction, queue max-length, and target quorum readiness must be verified before production rollout.

### 19.2. Do Not Flip Strategy to "Unblock" a Stuck Queue

If unconfirmed dead-letter messages are queued in a source quorum queue, switching strategy from at-least-once to at-most-once (or switching overflow from `reject-publish` to `drop-head`) can **discard messages not yet confirmed by the target**. That is a data-loss operation, not harmless tuning.

Furthermore, at-least-once **does not prevent business loops**: a retry loop can still cycle messages between queues more reliably while **still lacking a terminal state**. Resolve the retry budget/graph first, then select the delivery guarantee.

## 20. Failure Windows to Manage Even When the Topology Is Finite

| Failure | Possible Consequence | Appropriate Guard |
| --- | --- | --- |
| Missing DLX exchange | Unroutable message; possible loss under at-most-once | Pre-provision DLX, policy validation |
| Wrong routing key, DLX unroutable | Dead letter dropped/stuck | Effective topology audit, DLX alerts |
| Quorum target loses majority | Dead-letter transfer fails/stalls | Quorum health, at-least-once transfer, backpressure |
| Consumer commits then loses ACK | Redelivery at the same stage | Transactional inbox |
| Original publisher loses confirm ACK | Publisher may republish event | Stable `eventId` and idempotency |
| Parking publish loses confirm ACK | Terminal copy may or may not exist | Outbox reconciliation, dedupe |
| Retry queue uses `x-expires` | Entire retry queue deleted without dead-lettering | Use `x-message-ttl`, not queue TTL |
| Work queue TTL expires before consumer | Message takes DLX outside retry intent | Business deadlines, review retention |
| Queue `max-length` / `drop-head` | Messages evicted per policy, possibly DLXed | Capacity/overflow review |
| DLQ has a DLX pointing back to work | Terminal is no longer terminal | Graph audit, remove outgoing edge |
| Consumer calls `basicNack(requeue=true)` forever | Bypasses DLX graph, hot loop | Bounded attempts, delayed retry |
| Fanout DLX routes to two queues | Two copies, one branch cyclic | Multiedge graph checks + idempotency |
| Policy change mid-backlog | Routing/retry semantics change mid-flight | Canary, rollout, rollback |
| Source quorum at-least-once DLX unconfirmed | Messages retained long at source | Disk/heap alerts, target remediation |
| Instant massive replay after incident | Traffic storm, triggers disk alarm | Exponential backoff/jitter, token bucket |

**A finite topology does not guarantee at-least-once or exactly-once business effects.** The graph only bounds possible dead-letter hops; per-hop durability and idempotency/compensation require dedicated layers.

## 21. Load Limits: Loops Amplify Resource Cost

Suppose 1,000 poison events/second loop across 2 queues every 2 seconds. Every event triggers repeated routing, disk writes, header updates, and replica transfers while **adding zero** real business throughput.

### 21.1. Cost Estimation

If each logical event is retried at most `N` times, expected **business deliveries** are bounded roughly by:

\[
deliveries \leq incomingEvents \times N
\]

This estimate assumes **no extra redeliveries** from crashes/lost ACKs, fanout, or duplicate republishes. Production must reserve headroom and monitor breaches.

With large message bodies, each DLX hop multiplies disk/network work, especially on quorum queues. Without an upper bound `N`, "failure traffic" can consume more resources than "success traffic".

### 21.2. Control Points

- Limit publish attempts/in-flight work at the source.
- Bound per-event retry budgets and aggregate retry rate.
- Apply backoff/jitter to prevent synchronized retry spikes.
- Constrain message size and queue length/bytes per failure model.
- Configure DLQ/parking retention and oldest-age alerts.
- Limit consumer concurrency/prefetch for expensive side effects.
- Monitor quorum health/leader/replica disk I/O and broker memory/disk alarms.
- Track outbox oldest age and retry scheduling lag.
- Never auto-replay the entire parking lot immediately on broker recovery.

## 22. Monitoring Retry Hops and Terminal States

A finite retry flow must be able to answer: **which stage is this event in, how many attempts occurred, and did it reach a terminal state?**

| Suggested Metric / Signal | Role |
| --- | --- |
| `retry_transitions_total{stage,reason}` | Transitions between stages |
| `work_attempts_total{stage,outcome}` | Business processing runs, success/failure |
| `retry_stage_ready` | Messages waiting in `retry.1`/`retry.2` |
| `parking_ready` / `parking_oldest_age` | Terminal backlog awaiting investigation |
| `outbox_unknown_total` | Publishers with unknown attempt outcomes |
| `dlx_transfer_failures_total` | Dead-letter hops failing to reach targets |
| `quorum_dead_letter_pending` | Source retaining messages awaiting target confirm |
| `consumer_redelivered_total` | Repeated deliveries outside retry stage progression |
| `inbox_duplicate_total` | Already-processed business event IDs |
| `business_terminal_total{state}` | Events reaching `SUCCESS`/`PARKED`/`EXPIRED` |
| `broker_disk_free_bytes` / `broker_memory_used_bytes` | Resource pressure from retries/DLQs |
| `queue_messages_ready/unacked` | Backlog and in-flight counts |

These metric names are **application suggestions**, not guarantees that RabbitMQ exports them verbatim. Use the Management API/Prometheus exporter, structured logs, and tracing appropriately.

### 22.1. Correlating Logs Across Stages

~~~text
eventId=evt-42
queue=orders.work.2
stage=work.2
businessAttempt=3
brokerRedelivered=false
xLastDeathQueue=orders.retry.2
xLastDeathReason=expired
decision=REJECT_TO_PARKING
~~~

Upon reaching parking:

~~~text
eventId=evt-42
queue=orders.parking
terminalState=PARKED
reason=retry_budget_exhausted
xFirstDeathQueue=orders.work.0
xLastDeathQueue=orders.work.2
action=human_review
~~~

`eventId` belongs in logs/traces, never as a **Prometheus label** due to high cardinality. Never log sensitive financial payloads, secrets, or tokens.

### 22.2. Priority Alerts

- Retry counts rising continuously without corresponding success-rate growth.
- Parking oldest age exceeding SLA.
- Same event returning to the same queue beyond allowed bounds.
- DLX destination missing consumers/bindings or quorum target unavailable.
- Source quorum holding large counts of unconfirmed dead-letter messages.
- Retry/parking queues filling disk or breaching `max-length`.
- A policy/binding deploy introducing a back-edge to an earlier stage.

## 23. Management UI and CLI: Inspecting Actual Paths

In the RabbitMQ Management UI in a lab environment:

1. Select the exact **virtual host**.
2. Open **Exchanges**, inspect exchange type, alternate exchange, and bindings.
3. Verify keys `work.0`, `retry.1`, `work.1`, `retry.2`, `work.2`, `parking`.
4. Inspect **Queues and Streams**: effective DLX/routing key, TTL, policies, and queue type.
5. Confirm `parking` **has no DLX routing back to work**.
6. Check Ready/Unacked, ingress/egress rates, and consumer counts.
7. For quorum queues, inspect delivery limit, delayed retry, dead-letter strategy, and replica health.
8. Inspect `x-death` headers on messages in parking.

CLI commands (assuming Docker Compose service named `rabbitmq`):

~~~bash
docker compose exec rabbitmq rabbitmqctl list_exchanges name type durable
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
docker compose exec rabbitmq rabbitmqctl list_policies
docker compose exec rabbitmq rabbitmq-diagnostics status
docker compose exec rabbitmq rabbitmq-diagnostics -q alarms
~~~

Specify the correct vhost and check `rabbitmqctl ... --help` if column names differ by version. Never use `rabbitmqctl purge_queue` to "fix a loop" while messages still need reconciliation.

### 23.1. Effective Configuration Can Differ From Source Code

RabbitMQ allows setting DLX via policies or `x-arguments`. When the same DLX/routing key is defined in both places, **`x-arguments` take higher precedence**. Thus editing a broker policy might not change routes hardcoded by an app during `queueDeclare`.

Adding a new fanout/topic binding can also cause messages to dead-letter into **multiple queues**, breaking the single-path DAG shown in code. Audit effective topology after every infrastructure change.

## 24. Runbook for Production Dead-Letter Loops

**Step 1 — Scope the incident.** Identify event IDs, vhost, source queue, start time, and queues with abnormal backlogs.

**Step 2 — Throttle load.** Rate-limit publishers/retry dispatchers; keep events in the outbox rather than deleting messages just to reclaim disk quickly.

**Step 3 — Map the effective graph.** From each queue, trace `DLX → routing key → binding → destinations`. Spot self-loops, back-edges, fanouts, and parking.

**Step 4 — Classify the loop.** Distinguish `basicNack(requeue=true)` (no DLX), reject+TTL cycles, default-exchange self-loops, and application republishes.

**Step 5 — Check for rejections.** If a cycle has no rejections, RabbitMQ may auto-drop; do not assume messages went to a DLQ. If rejections exist, never rely on the cycle detector to stop it.

**Step 6 — Verify DLX safety.** Do targets exist, route properly, and maintain quorum? Is source at-most-once or at-least-once DLX? Are messages pending confirm at source?

**Step 7 — Add terminal paths.** Fix topology via expand–migrate–contract or deploy budgets/outbox; canary before opening full traffic.

**Step 8 — Controlled replay.** Replay parking with approval, idempotency, stable event IDs, and rate limits. Never flood the entire backlog at once.

**Step 9 — Verify recovery.** Confirm success/terminal counts, dropping retries, improving oldest age, cleared alarms, and absence of unexpected copies.

**Step 10 — Postmortem.** Document which binding/policy caused the cycle, DLX failure windows, safeguards against recurrence, topology owners, and regression tests.

## 25. Lab A: Self-Loop via Default Exchange, Single Message

**Run only on a disposable lab broker/vhost.** Create an isolated queue with a random suffix, one tiny message, and no load generator.

~~~java
// Snippet inside a Java lab that already created a channel.
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "classic");
args.put("x-message-ttl", 1000);
args.put("x-dead-letter-exchange", "");
// No x-dead-letter-routing-key.

channel.queueDeclare(
    labQueueName, true, false, false, args);

channel.confirmSelect();
channel.basicPublish(
    "", labQueueName,
    MessageProperties.PERSISTENT_BASIC,
    "SELF-LOOP-ONCE".getBytes(StandardCharsets.UTF_8)
);
channel.waitForConfirmsOrDie(5000);
~~~

Ensure the main program supplies imports/variables `Map`, `HashMap`, `MessageProperties`, `StandardCharsets`, `labQueueName`, and `channel`.

1. Attach no consumer to this queue.
2. Wait for the message TTL to expire and the broker to process dead-lettering.
3. The broker will likely detect the rejection-free self-loop and drop the message.
4. Record logs/queue depth after cleanup timing (not precisely at millisecond 1000).
5. Delete only the **lab queue you created** once observation is complete.

**Lesson:** A DLX named `""` is the default exchange; keeping an original routing key matching the queue name can route right back to the same queue. Broker auto-dropping is not a retry guarantee.

## 26. Lab B: Verifying Java DAG Termination at Parking

Use `FiniteDeadLetterRouteLab` from Section 12.

1. Start lab RabbitMQ and supply credentials via environment variables.
2. Program declares one direct exchange and six UUID-named queues.
3. Publishes one persistent message to `work.0` and awaits publisher confirm.
4. `work.0` consumer intentionally rejects, forwarding to `retry.1`.
5. `retry.1` TTL expires, delivering to `work.1`; rejects again.
6. `retry.2` TTL expires, delivering to `work.2`; rejects again.
7. Message enters `parking`; program reads the terminal copy and prints `x-death`.
8. Verify no edge points from `parking` back to `work.0`.
9. After reading/ACKing the terminal message cleanly, the program deletes only its own run resources.

Expected logs:

~~~text
ATTEMPT stage=work.0 body=evt-...
ATTEMPT stage=work.1 body=evt-...
ATTEMPT stage=work.2 body=evt-...
TERMINAL PARKING event=evt-...
PASS: finite route, no cycle
~~~

Checklist table:

| Hop | Reason | Destination | Observed Result |
| --- | --- | --- | --- |
| `work.0` | `rejected` | `retry.1` | … |
| `retry.1` | `expired` | `work.1` | … |
| `work.1` | `rejected` | `retry.2` | … |
| `retry.2` | `expired` | `work.2` | … |
| `work.2` | `rejected` | `parking` | … |
| `parking` | No DLX | Terminal | … |

If the message does not appear in parking, check broker DLX/routes, logs/target quorum, and timeouts; never declare success simply because the topology looks right on paper.

## 27. Lab C: State Machine With Retry Budget

Instead of building a real unbounded cycle, test using a bounded simulation:

~~~text
MAX_ATTEMPTS = 3

Given eventId=evt-7, state=NEW:

Delivery1 -> TransientFail -> WAITING attempt=1
Delivery2 -> TransientFail -> WAITING attempt=2
Delivery3 -> TransientFail -> PARK_PENDING attempt=3
ParkingHandoffConfirmed -> PARKED

Any later delivery evt-7:
  ACK duplicate; no additional business side effect
~~~

Verify:

- Concurrent consumers cannot simultaneously advance attempt count for one event.
- `attempt_count` never exceeds 3 in the durable DB.
- Parking publish timeout yields `UNKNOWN`, rather than assuming definite failure.
- Crashes after DB commit but before consumer ACK may trigger redelivery, while inbox idempotency blocks duplicate side effects.
- Fresh republishes may not carry broker `x-death`; business counters still recover cleanly.
- No automatic transition `PARKED → WAITING`.
- Retry rate/buffers remain bounded when the broker is blocked.

## 28. Lab D: Topology Modifications and Fault Injection

| Scenario | Lab Change | What to Verify |
| --- | --- | --- |
| Missing DLX | Target exchange does not exist | Alert fires, no false terminal claims |
| Missing binding | Exchange exists without route | Catch broken route, DLX safety |
| Back-edge | Add `parking` key binding to `work.0` | Graph validator catches cycle |
| Consumer crash | Close channel while unacked | Redelivery / inbox dedupe |
| Lost publisher ACK | Outbox attempt becomes UNKNOWN | Retry preserves stable event ID |
| Target quorum unavailable | Dedicated test cluster loses majority | Source DLX pending / alerts |
| Policy update | Change effective DLX key | Graph inventory reflects new route |
| Retry storm | `N` poison events with time and byte caps | Rate limits, parking, alarms |
| Spring redeclare | Reconnect `RabbitAdmin` | Bindings stay within design |

**Never perform fault injection, binding edits, or policy changes on shared production/staging brokers.** Every test needs a rollback plan and uniquely tagged resources.

## 29. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `work ↔ retry` with no budget | Poison event loops forever | `MAX_ATTEMPTS` and terminal parking |
| Trusting cycle detector to catch all loops | Cycles containing rejections continue | Bounded retries |
| Treating auto-drop as message safety | Messages disappear when cycle triggers | Durable outbox/parking |
| Calling `basicNack(requeue=true)` to enter DLX | Message stays in the same queue | Reject with `requeue=false` |
| Using `x-expires` for retry delay | Deletes the entire retry queue | Use `x-message-ttl` |
| DLQ has DLX returning to work | Parking is no longer terminal | Remove outgoing edge |
| Default-exchange DLX with no routing key | Self-loop via original key | Explicit routing key |
| Ignoring fanout bindings | Single hop spawns multiple copies | Complete graph analysis |
| Using `x-death[0].count` as attempts | Wrong count | Durable business attempt state |
| Republish then ACK without confirms | Message loss / duplicates | Outbox, publisher confirms |
| Storing counters in JVM memory | Crashes/races lose budget | Durable DB + locking |
| Assuming Quorum 4.3 `basic.nack` increments delivery count | Wrong assumptions about delivery limit | Version-aware policies |
| Failing to monitor quorum DLX pending items | Disk/memory pressure grows | Resource alerts |
| Downgrading at-least-once DLX to at-most-once to clear jams | Drops unconfirmed pending messages | Fix the target instead |
| Immediately replaying all of parking | Triggers a retry storm | Approval / rate limits |
| Changing policies without graph checks | Introduces hidden back-edges | Canary and graph verification |
| Consumer ACKs before DB commit | Loses business work | Commit before ACK |

## 30. Review Questions

1. Under what conditions does RabbitMQ dead-letter a message?
2. Does `basicNack(requeue=true)` create an `x-death` entry?
3. How does a self-loop form through the default exchange?
4. When `x-dead-letter-routing-key` is omitted, which routing key is used?
5. Under what exact condition does the broker automatically drop a dead-letter cycle?
6. Why might a cycle containing consumer rejections not be dropped automatically?
7. Is it safe to treat the cycle detector as a retry budget?
8. How does a DAG differ from a cyclic graph?
9. Why does a strictly increasing stage index prove finiteness?
10. What roles do the six queues play in the finite-route example?
11. Why should a parking queue never have an outgoing DLX back to work?
12. What hazard arises from adding a `parking → work.0` binding?
13. Why is `x-death` compacted by `(queue, reason)` pair?
14. Does `x-death.count` equal the number of committed DB transactions?
15. Why does dead-lettering strip the `expiration` property?
16. When should you use `x-message-ttl` instead of `x-expires`?
17. Why is Spring's `QueueBuilder.ttl()` not queue expiration?
18. In Spring MANUAL ACK mode, how do you trigger a DLX?
19. Why can a static DLX not dynamically route to parking based on per-message `retryCount` alone?
20. How can a lost publisher confirm ACK cause duplicates?
21. How did RabbitMQ 4.3 change `basic.nack` and `delivery-count`?
22. Which DLX loop does quorum native delayed retry help eliminate?
23. What prerequisites enable quorum at-least-once dead-lettering?
24. Why can at-least-once DLX still produce duplicates at the target?
25. Why should you never arbitrarily change dead-letter strategy while messages are pending?
26. Which metrics help detect a retry storm?
27. Why does a finite graph not imply exactly-once business processing?
28. What safeguards are needed when replaying from parking?

## 31. Production Checklist

- [ ] Classified retryable, permanent, and business-expired errors.
- [ ] Preserved a stable `eventId` across publish, retry, and replay.
- [ ] Topology contains no accidental cycles, or intentional cycles enforce durable budgets.
- [ ] Audited the effective graph: queues, exchanges, routing, bindings, and alternate exchanges.
- [ ] Verified no accidental default-exchange self-loops exist.
- [ ] Terminal parking queue never dead-letters back to work.
- [ ] Retry stages use `x-message-ttl`, never `x-expires`.
- [ ] Bounded attempts, delays, in-flight counts, and retry bytes.
- [ ] Source of truth/outbox persisted for critical events.
- [ ] Consumer inbox/idempotency implemented, with manual ACK after commit.
- [ ] Publisher confirms and mandatory returns checked whenever applications republish.
- [ ] Never relied on `x-death` as the sole business attempt counter.
- [ ] Tracked version-specific quorum delivery-limit semantics, especially RabbitMQ 4.3+.
- [ ] Confirmed broker version support when using quorum native delayed retry.
- [ ] Verified `overflow=reject-publish` and target readiness when using quorum at-least-once DLX.
- [ ] Configured alerts for DLX transfer failures, pending counts, DLQ depth, and oldest age.
- [ ] Documented runbooks for broker memory/disk alarms and retry storms.
- [ ] Gated all binding/policy updates behind canary and graph validation.
- [ ] Enforced replay approvals, rate limits, and business reconciliation.
- [ ] Tested the single-message self-loop lab on a dedicated lab broker.
- [ ] Tested the finite DAG through three work stages to parking.
- [ ] Tested crashes, timeouts, duplicates, and routing failures.
- [ ] Assigned topology owners, least-privilege vhost permissions/TLS, and change audits.
- [ ] Kept sensitive payloads/secrets out of retry logs.

## 32. Conclusion

A dead-letter cycle occurs when a message can **return to the same queue** after one or more dead-letter hops. RabbitMQ detects and drops **some rejection-free cycles**, yet that must never be mistaken for a retry-limiting policy.

Designing finite paths requires:

1. **Mapping the effective DLX graph**, including actual exchange types, bindings, and routing keys.
2. **Preferring a DAG** where appropriate: each stage advances only to the next stage, terminating in parking.
3. When using **intentional cycles**, storing attempt budgets in a durable store with explicit terminal states.
4. Using **message TTL** for retry delays, never queue expiration.
5. Never confusing **`x-death` history** with business execution counts.
6. Combining publisher confirms, consumer ACKs, outbox, and inbox/idempotency to handle lost ACKs and duplicates.
7. Understanding quorum delayed retry, delivery-count, and at-least-once dead-lettering per RabbitMQ version.
8. Monitoring retry/parking backlogs, routing health, and cluster resources.

A reliable system does not just "shove failed messages through an exchange one more time"; it ensures **every event reaches an explainable, investigable, and reconcilable outcome**.

### Official References

- [RabbitMQ — Dead Letter Exchanges, Dead-letter Cycle and Safety](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Quorum Queues, Delayed Retry and Delivery Limits](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Monitoring and Health Checks](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Configuring Broker Resources](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — RabbitTemplate Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
