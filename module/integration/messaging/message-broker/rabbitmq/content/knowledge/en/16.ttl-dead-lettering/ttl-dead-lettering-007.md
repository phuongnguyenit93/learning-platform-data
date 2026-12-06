# The x-death Header and Dead-Lettering History

A consumer receives an `invoice.created` event, yet the invoice persistence store suffers a temporary outage. The application **rejects without requeueing**, and RabbitMQ forwards the message through a **dead-letter exchange (DLX)** to a retry wait queue. After 3 seconds, the wait queue's **message TTL** expires, and RabbitMQ dead-letters the message back to the main queue. When the consumer receives it the second time, how can it tell where the message was previously rejected, why, and how many times? RabbitMQ provides the **`x-death` header** describing dead-letter events along **that specific message's** journey.

However, `x-death` is frequently misunderstood: `x-death[0].count` **is not** "how many times the consumer ran," a `basicNack(..., requeue=true)` **does not automatically** append an entry, and an **application republish** is not equivalent to **broker dead-lettering**. Relying on those assumptions to control retries can cause infinite hot loops, route messages into the wrong queue, or drop messages while moving to error queues.

This lesson belongs to the **TTL and dead lettering** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**: building asynchronous messaging systems with RabbitMQ using exchanges, queues, bindings, and routing in Java/Spring AMQP; combining publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load control, security, and cluster operations. The primary technical scope is **RabbitMQ AMQP 0-9-1**; version-specific behaviors are noted where relevant.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Correctly state the four common dead-letter reasons: `rejected`, `expired`, `maxlen`, and `delivery_limit`.
2. Distinguish **dead-lettering** from **consumer requeue/redelivery** and **publisher/application republishing**.
3. Parse the `x-death` structure as an **array of tables**, ordered most recent first, and **compacted by `(queue, reason)`**.
4. Understand the meaning of `queue`, `reason`, `count`, `time`, `exchange`, `routing-keys`, and `original-expiration`.
5. Explain how `x-first-death-*` and `x-last-death-*` track the first/latest event compared to `x-death`.
6. Write Java Client / Spring AMQP code inspecting history by **exact queue + reason** before enforcing retry policies.
7. Practice a **work queue → DLX → retry TTL queue → DLX → work queue** loop to observe `count` incrementing.
8. Design retry caps, DLQs, idempotency, monitoring, and safer alternatives where appropriate.

## 2. Context: When Does Dead-Lettering Happen?

**Dead-lettering** is an operation where the broker takes a message **already inside a queue** and forwards it through an exchange configured for that queue when a dead-letter condition is met.

~~~mermaid
flowchart LR
    P["Publisher"] --> E{"Main exchange"}
    E --> Q[("work.q")]
    Q --> C["Consumer"]
    C -->|"basic.reject / basic.nack<br/>requeue=false"| Q
    Q -->|"Dead-letter"| D{"DLX"}
    D --> F[("failed.q or retry.q")]
    F --> A["Inspector reading x-death"]
~~~

| `x-death.reason` Value | RabbitMQ Condition | Key Takeaway |
| --- | --- | --- |
| `rejected` | Consumer calls `basic.reject` or `basic.nack` with `requeue=false` | Not necessarily a permanent error; simply reflects declining requeue at that time |
| `expired` | Message reaches **message TTL** inside the queue | Not queue TTL (`x-expires`), and not a business deadline from custom headers |
| `maxlen` | Message evicted due to **queue length limit/overflow** | Check length-limit policy; do not confuse with consumer rejection |
| `delivery_limit` | Quorum queue exceeds failed-delivery/return limit per version semantics | Does not apply identically to classic queues or all nack/requeue patterns |

**If the entire queue is deleted or expires (`x-expires`), RabbitMQ does not dead-letter every message inside it.** Message TTL differs from queue TTL.

## 3. Cases That Do Not Automatically Create `x-death`

| Scenario | Adds `x-death` History Immediately? | Explanation |
| --- | --- | --- |
| Publisher successfully calls `basicPublish` | **No** | Merely published |
| Message routed to a queue for the first time | **No** | Not a dead-letter event |
| Consumer calls `basicAck(tag,false)` | **No** | Delivery confirmed complete |
| Consumer calls `basicNack(tag,false,true)` | **Not directly** | Requeue yields a subsequent delivery, not dead-lettering |
| Consumer crashes / channel closes while unacked | **Not directly** | Broker can requeue/redeliver; quorum queues track failures separately |
| Consumer calls `basicNack(tag,false,false)` on queue with DLX | **Yes**, if broker performs dead-lettering | Reason `rejected` |
| Message TTL expires on queue with DLX | **Yes** | Reason `expired` |
| App explicitly publishes a new message to an exchange | **Does not extend broker `x-death`** | A new publish attempt requiring app-level retry metadata |

**Do not equate `redelivered=true` with `x-death.count>0`.** A message can be redelivered by the broker after a consumer crash without ever being dead-lettered. Conversely, a message returning to the main queue via a TTL retry queue can be the **first delivery of its new stay in that queue**, yet already carry `x-death`.

### Who Creates `x-death`?

This header is **created/updated by the RabbitMQ broker during dead-lettering** in AMQP 0-9-1. **Starting in RabbitMQ 4.0**, the broker ignores client-supplied `x-death` history attached to a fresh publish. Thus **never copy or forge `x-death` to build an application retry counter**. Even on older servers/clients, never treat unauthenticated headers as security proof or immutable audit logs.

## 4. `x-death` Structure: An Array of Entries, Not a Single Number

In AMQP 0-9-1, the `x-death` header is an **array of AMQP field tables** (Java libraries typically represent it as a `List<?>` of `Map<?, ?>`). The example below is **JSON-formatted for readability**, not raw wire types:

~~~json
{
  "x-death": [
    {
      "queue": "lab.retry.wait.q",
      "reason": "expired",
      "count": 2,
      "time": "2026-11-28T04:10:03Z",
      "exchange": "lab.retry.x",
      "routing-keys": ["wait"]
    },
    {
      "queue": "lab.retry.work.q",
      "reason": "rejected",
      "count": 2,
      "time": "2026-11-28T04:10:00Z",
      "exchange": "lab.work.x",
      "routing-keys": ["work"]
    }
  ]
}
~~~

Read this example as follows:

- The message was dead-lettered from **`lab.retry.work.q` due to `rejected` twice**.
- The message was dead-lettered from **`lab.retry.wait.q` due to `expired` twice**.
- The most recent entry is first. **There are not four separate entries** for the four hops because the broker **compacts by `(queue, reason)` pair**.
- `time` is the **first timestamp** the message was dead-lettered **from that queue for that reason**, not "the most recent timestamp."
- `exchange` and `routing-keys` also reflect **the first dead-lettering for that pair**.

**Do not index `x-death[0]` to grab "the work queue's retry count."** The first element may be `retry.wait.q/expired`, whereas business logic needs to count `retry.work.q/rejected`.

## 5. Reading Every Field Inside an `x-death` Entry

| AMQP 0-9-1 Key | Typical Type | Accurate Interpretation |
| --- | --- | --- |
| `queue` | long string | **Source queue** that dead-lettered the message; **not the target DLQ** |
| `reason` | long string | Cause: `rejected`, `expired`, `maxlen`, `delivery_limit` |
| `count` | long | Number of times dead-lettered from the **same queue with the same reason** |
| `time` | AMQP timestamp / Java `Date` | **First** timestamp for that `(queue, reason)` pair |
| `exchange` | long string | Exchange the message passed through **before its first dead-lettering from that queue/reason** |
| `routing-keys` | array of long strings | Routing keys at that time, including `CC` if any, excluding `BCC` |
| `original-expiration` | long string, **optional** | Message `expiration` property before the first dead-lettering, if it was set |

### `original-expiration` Differs From `x-message-ttl`

If the publisher set a **per-message TTL**:

~~~java
new AMQP.BasicProperties.Builder()
    .expiration("5000")
    .build();
~~~

RabbitMQ can record `original-expiration="5000"` in the `x-death` entry and then **strip the `expiration` property on dead-lettering**, preventing the message from immediately expiring again merely from carrying its old TTL into the next queue.

When TTL came from **queue argument `x-message-ttl` or policy `message-ttl`**, do not assume `original-expiration` will be present; it stores the **original publisher-set property**, not an alias for queue TTL. When both TTLs exist, RabbitMQ applies the shorter effective limit.

### What Information Does `x-death` Omit?

It does not record **every consumer delivery**, store exception stack traces, provide separate timestamps for every retry, guarantee durable DLQ storage, or confirm business transactions. Those require logs/traces, publisher confirms, consumer transactions, and dedicated audits.

## 6. Why Does the Broker Compact by `(queue, reason)`?

If a message traversed a retry loop 1,000 times and the broker appended a **brand-new entry per hop**, the header would bloat linearly with hops. RabbitMQ prevents this by **merging dead-letter occurrences sharing the same queue and reason**.

Example:

| Dead-Letter Hop | Source Queue | Reason | `x-death` Entries After Hop |
| --- | --- | --- | --- |
| 1 | `work.q` | `rejected` | `(work.q,rejected,count=1)` |
| 2 | `wait.q` | `expired` | Adds `(wait.q,expired,count=1)` |
| 3 | `work.q` | `rejected` | Increments `(work.q,rejected,count=2)` |
| 4 | `wait.q` | `expired` | Increments `(wait.q,expired,count=2)` |
| 5 | `work.q` | `rejected` | Increments `(work.q,rejected,count=3)` |

The array needs only **two groups** in this example despite five dead-letter events. If the same queue previously `expired` a message and later `rejected` it, those stay **two distinct groups** because their reasons differ.

~~~mermaid
flowchart TD
    A["work.q → rejected (#1)"] --> B["wait.q → expired (#1)"]
    B --> C["work.q → rejected (#2)"]
    C --> D["wait.q → expired (#2)"]
    D --> H["x-death has 2 groups:<br/>work/rejected count=2<br/>wait/expired count=2"]
~~~

### Entry Ordering and Precision

RabbitMQ orders the array by **recency of the dead-letter event**, placing the latest first. **However, `time` on a grouped entry remains the first death timestamp for that group**, not updating to "last time" as `count` increments. AMQP 1.0 uses different history attributes (`first-time`/`last-time`), whereas this lesson covers **AMQP 0-9-1 `x-death`**, so do not invent a `last-time` field in AMQP 0-9-1 maps.

## 7. `x-first-death-*` and `x-last-death-*`

Alongside `x-death`, RabbitMQ adds summary headers for the **first** and **most recent** dead-letter event.

| Header | Value |
| --- | --- |
| `x-first-death-queue` | Source queue of the **first** dead-lettering |
| `x-first-death-reason` | Reason of the first dead-lettering |
| `x-first-death-exchange` | Exchange before the first dead-lettering |
| `x-last-death-queue` | Source queue of the **most recent** dead-lettering |
| `x-last-death-reason` | Reason of the most recent dead-lettering |
| `x-last-death-exchange` | Exchange before the most recent dead-lettering |

**The `x-first-*` set stays unchanged across subsequent dead-letterings.** The `x-last-*` set updates to match the latest hop.

### Illustrative Timeline

~~~text
1. work.q reject (requeue=false):
   first.queue=work.q, first.reason=rejected
   last.queue=work.q,  last.reason=rejected

2. wait.q TTL expires:
   first.queue=work.q, first.reason=rejected (unchanged)
   last.queue=wait.q,  last.reason=expired

3. work.q second reject:
   first.queue=work.q, first.reason=rejected (unchanged)
   last.queue=work.q,  last.reason=rejected
~~~

**The first/last headers do not replace the `x-death` array**: they carry no per-pair `count` and do not retain intermediate hops. When building dashboards, clarify whether you are asking for *original error source*, *most recent failure*, or *number of dead-letterings from the work queue*.

## 8. Distinguishing `x-death` From Other IDs and Headers

| Field | Assigned By | What Question Does It Answer? |
| --- | --- | --- |
| `x-death` | Broker during **dead-lettering** | From which queues, for which reasons, and how many times was the message dead-lettered? |
| `x-first-death-*`, `x-last-death-*` | Broker | Where and why did the first/last dead-lettering occur? |
| `redelivered` | Broker on delivery | Does the broker indicate this message was previously delivered? |
| `deliveryTag` | Broker **per consuming channel** | Which delivery is being `basicAck`/`basicNack`ed? |
| `x-delivery-count` | Quorum queue per version/failure tracking | Failed delivery attempts per broker rules, **not `x-death.count`** |
| `x-acquired-count` | Quorum queue as of RabbitMQ 4.3 | How many times the message was handed to a consumer; does not prove the consumer saw it |
| `messageId` / `eventId` | Publisher application | Message/business event identifier for tracing and idempotency |
| `retry_count` (Spring AMQP 3.2+) | Spring / application | Application-tracked retry count during manual republishing |
| Publisher confirm sequence | Publishing channel | Which publish call did the broker confirm? |

RabbitMQ 4.3 introduced a notable change for **`basic.nack(requeue=true)` on quorum queues**: it no longer increments `x-delivery-count` or counts identically toward `delivery-limit` as in earlier versions. **Never swap `x-death.count` with `x-delivery-count`** or vice versa. Verify quorum mechanics for your version before setting poison-message thresholds.

## 9. Example Headers After Two TTL + DLX Cycles

Suppose the flow is:

~~~mermaid
flowchart LR
    P["Publisher"] --> WX{"work.x"}
    WX --> W[("work.q")]
    W -->|"Consumer NACK<br/>requeue=false"| RX{"retry.x (DLX)"}
    RX --> WAIT[("wait.q<br/>TTL=3000ms")]
    WAIT -->|"Expired → DLX"| WX
~~~

After two full cycles, the consumer receives the message back in `work.q`. A **normalized illustrative view** might look like:

~~~json
{
  "messageId": "event-101",
  "x-first-death-queue": "work.q",
  "x-first-death-reason": "rejected",
  "x-first-death-exchange": "work.x",
  "x-last-death-queue": "wait.q",
  "x-last-death-reason": "expired",
  "x-last-death-exchange": "retry.x",
  "x-death": [
    {"queue": "wait.q", "reason": "expired", "count": 2,
     "time": "first expiry", "exchange": "retry.x",
     "routing-keys": ["wait"]},
    {"queue": "work.q", "reason": "rejected", "count": 2,
     "time": "first rejection", "exchange": "work.x",
     "routing-keys": ["work"]}
  ]
}
~~~

**`time` in this JSON is merely an illustrative label**; on the AMQP 0-9-1 wire it is a timestamp, not the string `"first expiry"`. `x-last-death-*` reflects the **most recent hop (`wait.q/expired`)**, while `x-first-death-*` stays `work.q/rejected`.

### Do Not Blindly Infer Total Attempts From `count`

If the first delivery from `work.q` has no `x-death`, the consumer rejects twice, and succeeds on the third receipt, then on that third receipt:

~~~text
x-death[work.q,rejected].count = 2
times the message entered the work.q callback = 3
~~~

That holds **only in a controlled loop test**. Production introduces consumer crashes/requeues, publisher republishes, and alternative routes, so you cannot turn this into a universal rule `attemptCount = x-death.count + 1`.

## 10. Queue TTL vs. Per-Message TTL vs. Business Deadlines

| Mechanism | Configuration | What the Broker Does | What Must Not Be Assumed |
| --- | --- | --- | --- |
| **Queue-level message TTL** | Queue argument `x-message-ttl` or policy `message-ttl` | Messages expire while waiting in the queue | `original-expiration` is always present |
| **Per-message TTL** | AMQP property `expiration="3000"` | Individual message has a lifetime | Guaranteed exact-millisecond scan/removal |
| **Queue TTL** | `x-expires` / policy `expires` | Unused queue can be deleted after lifetime | All messages inside get dead-lettered |
| **Business deadline** | `deadlineAt` in app payload/headers | **RabbitMQ does not interpret** business rules | TTL stops an already-started transaction |

RabbitMQ does not deliver a message already deemed expired as an available message. Yet **actual removal from storage / dead-lettering** can depend on queue type and queue position — especially for per-message TTL sitting behind unexpired messages.

With a retry queue using a **3-second queue-level TTL**, messages waiting there can dead-letter back to the main queue after the corresponding wait. If a message is delivered to a consumer **before TTL expires**, slow processing does not make the queue TTL abort it mid-flight.

## 11. How Does the Routing Key Change When the Broker Dead-Letters?

When a queue configures:

~~~text
x-dead-letter-exchange = retry.x
x-dead-letter-routing-key = wait
~~~

a message originally published to `work.x` with key `work` is republished by the broker to `retry.x` with routing key `wait` when dead-lettered. From `wait.q`, if it dead-letters back to `work.x` with key `work`, the active routing key changes again.

~~~mermaid
flowchart TD
    A["work.x / routingKey=work"] --> W[("work.q")]
    W -->|"dead-letter"| B["retry.x / routingKey=wait"]
    B --> Q[("wait.q")]
    Q -->|"TTL expired → dead-letter"| C["work.x / routingKey=work"]
    C --> W
~~~

**`x-death.routing-keys` records the routing keys prior to the first dead-lettering for each pair.** It is not a full list of every routing key the message ever carried. When a DLX specifies an override routing key, `CC` routing headers can also be affected; the broker does not preserve `BCC` as a reliable trace.

### Missing or Unroutable DLX

A DLX is a **normal exchange**. If it does not exist, bindings mismatch, or the target queue cannot accept messages, the message can be **lost or stuck in forwarding**, depending on queue type and dead-letter strategy. Therefore:

- Create exchanges, bindings, and queues before testing.
- Verify the declaring account holds **read** on the source queue and **write** on the DLX per RabbitMQ rules.
- Monitor error/timeout queues and dead-letter flows; **seeing `x-death` does not prove the message landed safely in a target queue**.

## 12. Dead-Letter Cycles and Infinite Loop Risks

A common retry pattern is **work queue reject → TTL retry wait queue → work queue**. It introduces delay without making consumers call `Thread.sleep` en masse, yet introduces risks:

- Poison messages rejected endlessly.
- Retry queues piling up backlogs and consuming storage.
- Mass TTL expirations causing **retry storms**.
- Messages reordering when returning to the main queue.
- Misconfigured DLX/bindings losing messages mid-route.

RabbitMQ performs **dead-letter cycle detection** and can drop messages that cycle **without any consumer rejections throughout the cycle**. Never treat that as a guaranteed retry budget. Because the loop in this lesson includes **consumer rejections**, you **must enforce retry limits yourself**.

### Setting a Retry Budget Along the Actual Path

For instance, an app enforces **at most 2 rejections from `work.q`**, and then can:

1. Attempt a third execution and ACK if successful (as in the lab below).
2. If it still fails, durably persist status/poison record, forward to a parking queue via a confirmed workflow, and **only ACK the original message once agreed responsibility is transferred**.
3. Or configure topology/policies so failures route to a DLQ after the allowed attempts instead of cycling. **Never assume a DLX changes its routing key automatically based on `x-death.count` unless you build explicit orchestration.**

When a consumer **manually republishes to a parking queue and ACKs the original message**, those are **two non-atomic operations**: crashing between publish and ACK can produce duplicates. Use publisher confirms, idempotency, outbox/audit, or matching broker capabilities to manage that gap.

## 13. `x-death` Is Neither Proof of Exactly-Once Nor an Immutable Audit

An `x-death` record reports broker-observed events **in a message's dead-letter chain**. Still, it:

- **Does not prove DB commit**: the broker cannot inspect external database transactions.
- **Does not prove total processing count**: redeliveries from network crashes do not necessarily dead-letter.
- **Does not prevent publisher duplicates**: two distinct messages with the same `eventId` carry independent `x-death` histories.
- **Does not guarantee durable DLQ storage**: DLX forwarding can fail under at-most-once.
- **Does not replace a business retry budget**: each queue/reason has its own count, and routes can evolve.
- **Is not a security token**: `x-death` neither authenticates who created an event nor validates business payloads.

Keep an **immutable `eventId`** across retries/republishes, separate **`publishAttemptId`**, audit business state in a database when needed, and ensure consumers are idempotent before ACKing. `x-death` is **observability and coordination metadata**, not the sole source of truth.

## 14. Reading `x-death` in Java Client: Actual Runtime Types

RabbitMQ Java Client accesses headers via:

~~~java
AMQP.BasicProperties properties = delivery.getProperties();
Map<String, Object> headers = properties.getHeaders();
Object rawXDeath = headers == null ? null : headers.get("x-death");
~~~

**Never blindly cast `(List<Map<String, String>>) rawXDeath`.** AMQP table values can be `LongString`, `Long`, `Date`, or `List`—not every field is a Java `String`. Check types, handle missing fields, and match `(queue, reason)` explicitly when reading counts.

A safer helper:

~~~java
import com.rabbitmq.client.AMQP;
import java.util.List;
import java.util.Map;

public final class XDeathReader {
    private XDeathReader() {}

    public static long countFor(
            AMQP.BasicProperties properties,
            String expectedQueue,
            String expectedReason) {
        Map<String, Object> headers = properties.getHeaders();
        if (headers == null) {
            return 0L;
        }
        Object raw = headers.get("x-death");
        if (!(raw instanceof List<?>)) {
            return 0L;
        }
        for (Object element : (List<?>) raw) {
            if (!(element instanceof Map<?, ?>)) {
                continue;
            }
            Map<?, ?> death = (Map<?, ?>) element;
            String queue = String.valueOf(death.get("queue"));
            String reason = String.valueOf(death.get("reason"));
            if (expectedQueue.equals(queue)
                    && expectedReason.equals(reason)) {
                Object count = death.get("count");
                return count instanceof Number
                    ? ((Number) count).longValue() : 0L;
            }
        }
        return 0L;
    }

    public static void printHistory(AMQP.BasicProperties properties) {
        Map<String, Object> headers = properties.getHeaders();
        if (headers == null) {
            System.out.println("No headers");
            return;
        }

        System.out.println(
            "first=" + headers.get("x-first-death-queue")
            + " / " + headers.get("x-first-death-reason")
            + ", last=" + headers.get("x-last-death-queue")
            + " / " + headers.get("x-last-death-reason"));

        Object raw = headers.get("x-death");
        if (!(raw instanceof List<?>)) {
            System.out.println("No x-death history yet");
            return;
        }
        for (Object entry : (List<?>) raw) {
            if (!(entry instanceof Map<?, ?>)) {
                continue;
            }
            Map<?, ?> death = (Map<?, ?>) entry;
            System.out.printf(
                "queue=%s reason=%s count=%s firstTime=%s"
                + " exchange=%s routingKeys=%s originalExpiration=%s%n",
                death.get("queue"),
                death.get("reason"),
                death.get("count"),
                death.get("time"),
                death.get("exchange"),
                death.get("routing-keys"),
                death.get("original-expiration"));
        }
    }
}
~~~

This helper only **reads headers**; it does not resolve network or business failures. `countFor` returns 0 when an entry is missing or malformed—fine for a lab, while production should log/alert on malformed headers. `String.valueOf(LongString)` prints cleanly because Java Client `LongString` has a readable `toString()`, though cross-language standardization should handle byte encoding carefully.

## 15. Setting Up a Runnable TTL/DLX Cycle in Java Client

The lab uses **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) on Java 11+, broker at `localhost:5672`, an existing `xdeath-lab` vhost, and a lab user with declare, publish, and consume permissions. The entire topology is **strictly for an isolated lab environment**:

| Component | Value | Role |
| --- | --- | --- |
| Work exchange | `lab.xdeath.work.x`, direct, durable | Accepts new and returning messages |
| Work queue | `lab.xdeath.work.q`, durable | Consumer processes; `requeue=false` → retry exchange |
| Retry exchange | `lab.xdeath.retry.x`, direct, durable | Sends failed messages to wait queue |
| Retry wait queue | `lab.xdeath.wait.q`, durable, `x-message-ttl=3000` | After ~3 seconds → dead-letters back to work exchange |
| Main binding | `work` | `work.x → work.q` |
| Wait binding | `wait` | `retry.x → wait.q` |

~~~mermaid
flowchart LR
    P["Publisher"] --> E{"lab.xdeath.work.x"}
    E -->|"routingKey=work"| Q[("lab.xdeath.work.q")]
    Q --> C["Consumer<br/>manual ACK"]
    C -->|"reject, requeue=false"| Q
    Q -->|"DLX: retry.x<br/>routingKey=wait"| R{"lab.xdeath.retry.x"}
    R --> WAIT[("lab.xdeath.wait.q<br/>TTL=3000ms")]
    WAIT -->|"DLX: work.x<br/>routingKey=work"| E
~~~

### Java: Topology Setup

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.Map;

final class XDeathLabTopology {
    static final String WORK_EXCHANGE = "lab.xdeath.work.x";
    static final String RETRY_EXCHANGE = "lab.xdeath.retry.x";
    static final String WORK_QUEUE = "lab.xdeath.work.q";
    static final String WAIT_QUEUE = "lab.xdeath.wait.q";

    private XDeathLabTopology() {}

    static void declare(Channel channel) throws IOException {
        channel.exchangeDeclare(
            WORK_EXCHANGE, BuiltinExchangeType.DIRECT, true);
        channel.exchangeDeclare(
            RETRY_EXCHANGE, BuiltinExchangeType.DIRECT, true);

        channel.queueDeclare(
            WORK_QUEUE, true, false, false,
            Map.of(
                "x-dead-letter-exchange", RETRY_EXCHANGE,
                "x-dead-letter-routing-key", "wait"));

        channel.queueDeclare(
            WAIT_QUEUE, true, false, false,
            Map.of(
                "x-message-ttl", 3_000,
                "x-dead-letter-exchange", WORK_EXCHANGE,
                "x-dead-letter-routing-key", "work"));

        channel.queueBind(
            WORK_QUEUE, WORK_EXCHANGE, "work");
        channel.queueBind(
            WAIT_QUEUE, RETRY_EXCHANGE, "wait");
    }
}
~~~

**Why use hardcoded `x-arguments` in the lab?** So learners get a self-contained topology easy to run and verify. In production, RabbitMQ recommends setting DLX, TTL, and routing via **policies** where feasible so they can change without redeclaring queues; hardcoded x-arguments can cause inequivalent declaration errors (`PRECONDITION_FAILED`) and channel closure when configs change.

### Prevent the Loop From Running Forever

The TTL wait queue has **no consumer**. Running a consumer on `wait.q` just to "inspect messages" will pull messages before TTL expires and ruin the experiment. Inspect history **once the message returns to the work queue**; the consumer in the next section prints headers on every receipt.

## 16. Java Client: Publisher Sending Stable Event and Awaiting Confirm

Create `XDeathLabPublisher.java` in the same Java directory as `XDeathLabTopology.java` and `XDeathReader.java`:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

public final class XDeathLabPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("xdeath-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            XDeathLabTopology.declare(channel);

            AtomicInteger returns = new AtomicInteger();
            channel.addReturnListener(returned -> {
                returns.incrementAndGet();
                System.err.printf(
                    "RETURN messageId=%s key=%s reason=%s%n",
                    returned.getProperties().getMessageId(),
                    returned.getRoutingKey(),
                    returned.getReplyText());
            });

            channel.confirmSelect();
            String eventId = "event-" + UUID.randomUUID();
            byte[] body = eventId.getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("text/plain")
                    .deliveryMode(2)
                    .build();

            channel.basicPublish(
                XDeathLabTopology.WORK_EXCHANGE,
                "work",
                true, // mandatory, handle returns explicitly
                properties,
                body);

            channel.waitForConfirmsOrDie(5_000L);
            if (returns.get() != 0) {
                throw new IllegalStateException(
                    "Unroutable publish, count=" + returns.get());
            }
            System.out.println(
                "Broker confirmed original eventId=" + eventId);
        }
    }
}
~~~

Here **publisher confirm ACK** means the **broker accepted the publish attempt**, not that the message succeeded in business processing or reached a DLQ. During a **broker dead-letter** retry loop, RabbitMQ's forwarding across DLXs **does not mean the Java publisher called `basicPublish` anew**.

## 17. Java Client: Consumer Counting `work.q/rejected` Accurately

Experiment flow:

- First receipt: no `x-death` yet → reject without requeue.
- Second receipt: `work.q/rejected.count=1` and `wait.q/expired.count=1` → reject again.
- Third receipt: `work.q/rejected.count=2` and `wait.q/expired.count=2` → **simulate success** and ACK.

The program intentionally stops after **two rejections** to prevent an infinite loop:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

public final class XDeathCycleConsumer {
    private static final long MAX_REJECTIONS = 2L;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("xdeath-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.basicQos(1);

            DeliverCallback handler = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String eventId =
                    delivery.getProperties().getMessageId();
                long workRejections = XDeathReader.countFor(
                    delivery.getProperties(),
                    XDeathLabTopology.WORK_QUEUE,
                    "rejected");

                System.out.printf(
                    "RECEIVED eventId=%s tag=%d workRejections=%d"
                    + " redelivered=%s%n",
                    eventId, tag, workRejections,
                    delivery.getEnvelope().isRedeliver());
                XDeathReader.printHistory(
                    delivery.getProperties());

                if (workRejections < MAX_REJECTIONS) {
                    System.out.println(
                        "SIMULATED_FAILURE → reject without requeue");
                    channel.basicReject(tag, false);
                    return;
                }

                // LAB ONLY: simulate business success on third attempt.
                // Production: idempotent DB transaction, audit, and
                // ACK only after commit succeeds.
                System.out.println(
                    "SIMULATED_SUCCESS → ACK eventId=" + eventId);
                channel.basicAck(tag, false);
            };

            channel.basicConsume(
                XDeathLabTopology.WORK_QUEUE,
                false, // manual acknowledgements
                handler,
                consumerTag -> System.err.println(
                    "Cancelled: " + consumerTag));

            System.out.println("Consumer running; Enter to stop");
            System.in.read();
        }
    }
}
~~~

### Why Filter by Exact `queue + reason`?

On the second receipt, the first entry `x-death[0]` is usually **`wait.q/expired`**. If code blindly grabs `x-death[0].count` assuming it is "work rejections," it reads **1** from a **different reason**. Later, if the message enters a third queue or hits `maxlen`/`delivery_limit`, that flawed shortcut breaks the retry budget completely.

**This counts solely to observe a specific broker-DLX loop**, not as a production retry policy. Real applications must handle missing headers, invalid schemas, blank `eventId`s, queue renames, routing changes, lost ACKs, idempotency, and terminal states; production code **must never ACK a poison message merely because it was rejected twice** without a safe business workflow.

## 18. Lab A: Observing `x-death` Increment Over Two Cycles

**Prerequisites:** isolated `xdeath-lab` vhost, no stale messages, one consumer on the work queue, and zero consumers on `wait.q`.

1. Compile `XDeathLabTopology`, `XDeathReader`, `XDeathLabPublisher`, and `XDeathCycleConsumer` with RabbitMQ Java Client.
2. Start `XDeathCycleConsumer` in Terminal A.
3. Run `XDeathLabPublisher` in Terminal B and wait for broker publish confirmation.
4. Watch Terminal A across **two ~3-second TTL wait cycles**. Exact timing varies with scheduling and expiry scans.
5. Match `x-first-death-*`, `x-last-death-*`, and each `x-death` group against the table below.
6. Confirm the message is finally ACKed, no ready/unacked messages remain on test queues, and no loop persists.

~~~text
# Terminal A
java XDeathCycleConsumer

# Terminal B
java XDeathLabPublisher
~~~

### Expected Results

| Work Consumer Delivery | `work.q/rejected.count` | `wait.q/expired.count` | First Death | Last Death | Lab Decision |
| --- | ---: | ---: | --- | --- | --- |
| 1 | 0 (no entry) | 0 | None | None | Reject |
| 2 | 1 | 1 | work/rejected | wait/expired | Reject |
| 3 | 2 | 2 | work/rejected | wait/expired | ACK (simulated success) |

**Do not assert `redelivered=true`** across TTL cycles: each return through the DLX is a fresh route/enqueue. The `redelivered` flag does not replace `x-death`.

### Inspecting Queues via CLI

~~~bash
rabbitmqctl list_queues -p xdeath-lab name messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p xdeath-lab
~~~

While waiting, `wait.q` holds the ready message while `work.q` is empty. After TTL expires, the opposite occurs. **Never take a single queue-length snapshot as proof a message vanished** while it is transitioning via DLX.

### How to Inspect Step by Step

You can **pause the work queue consumer after it rejects** and wait for the message to return, then run a **separate inspector consumer** on the work queue to print headers. However, an inspector must ACK/NACK intentionally: leaving `basicGet(..., false)` deliveries unclosed alters queue state; in this lab, `XDeathCycleConsumer` already prints headers on every receipt so no second consumer is needed.

## 19. Lab B: `rejected` and `expired` Are Distinct

The loop demonstrates two reasons:

~~~mermaid
sequenceDiagram
    participant C as Work Consumer
    participant W as work.q
    participant D as retry.x
    participant R as wait.q
    C->>W: basic.reject(requeue=false)
    Note over W: x-death: work/rejected increments
    W->>D: Dead-letter routingKey=wait
    D->>R: Message enters wait.q
    Note over R: x-message-ttl=3000
    R-->>W: Expired → DLX work.x<br/>x-death: wait/expired increments
    W->>C: Delivered again
~~~

Key observations:

- Message **rejected by consumer at work queue** → reason **`rejected`**.
- Message **timed out at wait queue** → reason **`expired`**.
- `x-last-death-*` upon returning to the work queue shows **`wait/expired`**, not the root business error.
- `work/rejected` count does not increment while sitting in the wait queue; it only increments when the work queue actually dead-letters the message on a subsequent rejection.

If you used per-message `expiration="3000"` instead of queue TTL, the message could expire straight from the work queue if no consumer is active; that is a **different topology/contract**. Configure TTL on the specific wait queue rather than attaching TTL indiscriminately to every message.

## 20. Lab C: Single Dead-Lettering Into a Terminal DLQ

To observe a **single `x-death` entry**, create a topology **separate from the retry loop above**:

~~~mermaid
flowchart LR
    E{"lab.final.input.x"} --> Q[("lab.final.input.q")]
    Q -->|"Consumer reject requeue=false"| D{"lab.final.dlx"}
    D --> F[("lab.final.failed.q")]
~~~

Java example declaring resources and publishing/rejecting one lab message:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

public final class SingleDeadLetterLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("xdeath-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                "lab.final.input.x", BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(
                "lab.final.dlx", BuiltinExchangeType.DIRECT, true);

            channel.queueDeclare(
                "lab.final.input.q", true, false, false,
                Map.of(
                    "x-dead-letter-exchange", "lab.final.dlx",
                    "x-dead-letter-routing-key", "failed"));
            channel.queueDeclare(
                "lab.final.failed.q", true, false, false, null);
            channel.queueBind(
                "lab.final.input.q", "lab.final.input.x", "input");
            channel.queueBind(
                "lab.final.failed.q", "lab.final.dlx", "failed");

            channel.confirmSelect();
            String eventId = "event-" + UUID.randomUUID();
            var properties = new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .deliveryMode(2)
                .build();
            channel.basicPublish(
                "lab.final.input.x", "input", true, properties,
                eventId.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000L);

            GetResponse original = channel.basicGet(
                "lab.final.input.q", false);
            if (original == null) {
                throw new IllegalStateException(
                    "No message in lab.final.input.q");
            }
            channel.basicReject(
                original.getEnvelope().getDeliveryTag(), false);

            GetResponse deadLetter = null;
            for (int i = 0; i < 30; i++) {
                deadLetter = channel.basicGet(
                    "lab.final.failed.q", false);
                if (deadLetter != null) {
                    break;
                }
                Thread.sleep(100L);
            }
            if (deadLetter == null) {
                throw new IllegalStateException(
                    "No message reached lab.final.failed.q");
            }

            XDeathReader.printHistory(deadLetter.getProps());
            channel.basicAck(
                deadLetter.getEnvelope().getDeliveryTag(), false);
            System.out.println("Lab DLQ message inspected and ACKed");
        }
    }
}
~~~

On a clean topology, expect one entry `(lab.final.input.q, rejected, count=1)`, with both `x-first-death-queue` and `x-last-death-queue` set to `lab.final.input.q`. **`original-expiration` need not appear**, because the producer set no per-message expiration.

**Limitations:** the lab code checks publisher confirms only, omits publisher return handling, and lacks a durable audit transaction. Run on clean dedicated queues; leftover messages from prior runs can cause `basicGet` to read the wrong message. Production never uses `basicGet` + auto-reject/ACK as an error-classification workflow.

## 21. Spring AMQP: Reading `x-death` via `MessageProperties`

With **Spring Boot + `spring-boot-starter-amqp`**, `org.springframework.amqp.core.MessageProperties` provides `getXDeathHeader()`, returning a list of history maps. For raw inspection like Java Client, you can also access `getHeaders().get("x-death")`.

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;

public final class SpringXDeathReader {
    private SpringXDeathReader() {}

    public static long countFor(
            Message message, String expectedQueue,
            String expectedReason) {
        MessageProperties props = message.getMessageProperties();
        List<Map<String, ?>> deaths = props.getXDeathHeader();
        if (deaths == null) {
            return 0L;
        }
        for (Map<String, ?> death : deaths) {
            if (expectedQueue.equals(
                    String.valueOf(death.get("queue")))
                    && expectedReason.equals(
                    String.valueOf(death.get("reason")))) {
                Object count = death.get("count");
                return count instanceof Number
                    ? ((Number) count).longValue() : 0L;
            }
        }
        return 0L;
    }
}
~~~

**Do not treat `getXDeathHeader().get(0).get("count")` as the work queue's retry budget** when messages cycle between work and wait. The helper must filter by both **`queue`** and **`reason`**, matching the actual design.

### Spring `AUTO` Differs From AMQP `autoAck=true`

In Spring AMQP, listener setting `acknowledge-mode: auto` normally means **the container ACKs after the listener completes successfully**, unlike Java Client's **AMQP `autoAck=true`** (where the broker expects no manual ACK). To call `basicReject(tag,false)` explicitly for the lab, switch to **Spring `MANUAL`** and ACK/NACK on the consuming channel.

## 22. Spring AMQP: MANUAL Listener Observing Multiple DLX Cycles

Test config (assuming vhost and topology were created by `XDeathLabTopology` in Section 15; **do not run the Java consumer and Spring consumer concurrently competing on the same queue**):

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: xdeath-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 1
        concurrency: 1
        max-concurrency: 1
~~~

**Spring Boot 3 / Spring AMQP 3.x / Java 17+** are used for illustration; verify APIs for your project version. Example:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class XDeathSpringListener {
    private static final String WORK_QUEUE = "lab.xdeath.work.q";
    private final IdempotentTaskService service;

    public XDeathSpringListener(IdempotentTaskService service) {
        this.service = service;
    }

    @RabbitListener(queues = WORK_QUEUE)
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag =
            message.getMessageProperties().getDeliveryTag();
        String eventId =
            message.getMessageProperties().getMessageId();
        long rejections = SpringXDeathReader.countFor(
            message, WORK_QUEUE, "rejected");

        System.out.printf(
            "SPRING eventId=%s workRejected=%d%n",
            eventId, rejections);

        if (rejections < 2) {
            // Solely to observe a TTL/DLX cycle in the LAB.
            channel.basicReject(tag, false);
            return;
        }

        // Production: validate eventId, payload, and business transaction.
        // service.applyOnce must commit before returning.
        service.applyOnce(eventId);
        channel.basicAck(tag, false);
    }
}
~~~

### Minimal Idempotent Service Using PostgreSQL

When running the Spring version, you can prepare these lab tables:

~~~sql
CREATE TABLE IF NOT EXISTS lab_xdeath_processed (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(128) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE IF NOT EXISTS lab_xdeath_projection (
    event_id      VARCHAR(128) PRIMARY KEY,
    result        VARCHAR(32) NOT NULL
);
~~~

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class IdempotentTaskService {
    private final JdbcTemplate jdbc;

    public IdempotentTaskService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(String eventId) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }
        int inserted = jdbc.update(
            "INSERT INTO lab_xdeath_processed"
            + "(consumer_name,event_id) VALUES (?,?) "
            + "ON CONFLICT DO NOTHING",
            "xdeath-lab", eventId);
        if (inserted == 0) {
            // Same eventId was committed by an earlier transaction.
            return;
        }
        jdbc.update(
            "INSERT INTO lab_xdeath_projection(event_id,result) "
            + "VALUES (?, 'PROCESSED')",
            eventId);
    }
}
~~~

**Never send ACK before `service.applyOnce` commits.** If the process crashes **after commit and before ACK**, the broker can redeliver the message, and the unique constraint prevents repeated DB side effects. Such redeliveries **do not necessarily increment `x-death.count`**.

In real systems, Spring `MANUAL` needs an error handler and transient/permanent error policy so unacked deliveries don't hang forever. If `applyOnce` throws an exception, this sample does not ACK; **do not rely solely on listener exceptions to trigger DLX/retry flows** without verifying your container configuration.

## 23. Spring 3.2+: `retry_count` for Manual Republishing

**Two different workflows require two different tracking approaches.**

**Workflow A — broker automatically dead-letters via DLX**

~~~text
work.q --rejected--> retry.x --> wait.q --expired--> work.x

RabbitMQ broker creates/updates x-death.
Consumer can read x-death[work.q,rejected].count.
~~~

**Workflow B — application catches exception and republishes manually**

~~~text
work.q --> consumer exception
consumer --> RabbitTemplate.send(...) sends a NEW MESSAGE

This is an application republish, not a broker DLX hop.
Do not assume original message's x-death history stays intact.
~~~

Starting in **RabbitMQ 4.0**, the broker **ignores client-supplied `x-death` history in a publish**. Spring AMQP **3.2+** provides the **`retry_count`** header so applications can maintain retry counts when **manually republishing**. Spring can initialize `retry_count` from `x-death` if the message came through a DLX, yet the application **still has to increment `retry_count`** when sending a new message via the client API.

~~~java
// Snippet inside a Spring consumer using RabbitTemplate.
// Illustrates Spring AMQP 3.2+ API ONLY, NOT a complete retry policy.
long retries = message.getMessageProperties().getRetryCount();
if (retries < 3) {
    message.getMessageProperties().incrementRetryCount();
    // RabbitTemplate.send(...) is a NEW PUBLISH ATTEMPT.
    // Requires publisher confirms, returns, idempotency, and
    // handling crashes between republish and source ACK.
}
~~~

| Question | What to Read? |
| --- | --- |
| "How many times was this message rejected from `work.q` via DLX?" | `x-death`, filtering **`work.q/rejected`** |
| "In the app, how many times did `RabbitTemplate` manually republish?" | **`retry_count` or durable attempt state**, incremented by the app |
| "Did the broker redeliver due to consumer crash?" | `redelivered`, quorum delivery metadata where supported |
| "Were business side effects already executed?" | **DB/idempotency/audit**, not any of the headers above |

**Never mix `x-death.count` with `retry_count` without defining semantics.** If a message goes through both broker DLX and application republishing, the two counters can overlap or reset in different places. For strict auditing, persist a **durable retry attempt record** keyed by `eventId` and workflow.

## 24. Lab D: `original-expiration` and Two `expired` Reasons

On an **isolated lab queue** with no consumer, test publishing a message with:

~~~java
AMQP.BasicProperties props =
    new AMQP.BasicProperties.Builder()
        .messageId("event-per-message-ttl")
        .expiration("1500") // original message TTL
        .deliveryMode(2)
        .build();
channel.basicPublish(
    XDeathLabTopology.WORK_EXCHANGE,
    "work",
    true,
    props,
    "test".getBytes(java.nio.charset.StandardCharsets.UTF_8));
~~~

Assuming **the work queue is empty, no consumer is running**, and the lab topology is enabled:

1. The message waits in `work.q` and expires after ~**1.5 seconds** per per-message TTL.
2. The broker dead-letters from `work.q` via the retry exchange: entry `(work.q,expired,count=1)`, potentially containing **`original-expiration="1500"`**.
3. The message enters `wait.q`, where **queue-level TTL=3000 ms** applies.
4. When the wait TTL expires, the broker dead-letters back to the work exchange: adding `(wait.q,expired,count=1)`.
5. Original per-message `expiration` was stripped on dead-lettering, so it **does not keep expiring every 1.5 seconds** upon returning to the work queue.
6. Start an **inspector on the work queue** to read `x-death` and ACK the message after logging; keep other consumers stopped beforehand.

| `(queue,reason)` Pair | Expected Count | `original-expiration` |
| --- | ---: | --- |
| `(work.q,expired)` | 1 | May contain `"1500"` from per-message expiration |
| `(wait.q,expired)` | 1 | Not present by default: TTL came from queue config |

**Do not count "two expired entries" as two consumer failures.** This message was **never processed by a consumer**, yet accumulated two dead-letter events from TTL. TTL measures residence time in **each individual queue**, not a business deadline.

## 25. Lab E: Requeue/Redelivery Does Not Increment `x-death.count` Immediately

Test with a fresh message in the work queue, **without running the automated retry-loop consumer**.

~~~java
long tag = delivery.getEnvelope().getDeliveryTag();

// Transient error: request requeue of the same delivery.
channel.basicNack(tag, false, true);

// This is NOT a dead-letter from work.q.
// XDeathReader.countFor(...,"work.q","rejected")
// does NOT increment from the call above.
~~~

After the broker redelivers it, `redelivered` can be flagged. If the consumer **subsequently** calls:

~~~java
channel.basicReject(tagOfNewDelivery, false);
~~~

then the source queue **does** dead-letter the message with reason `rejected`. Make sure `tagOfNewDelivery` is the **delivery tag of the new delivery** on the right channel. Never ACK/NACK the same tag twice.

**Never loop `basicNack(...,true)` infinitely.** With low prefetch, it creates a hot loop burning CPU/network and starving other messages. Quorum queues also have delivery-limit/delayed-retry rules that change behavior by version.

## 26. Quorum Queues: `delivery_limit` and DLX Reliability

Quorum queues detect poison messages via delivery failures/returns under **version-specific semantics**. Once the delivery limit is exceeded, messages can be dead-lettered with `reason="delivery_limit"`.

| Metadata | Appears When | Does Not Represent |
| --- | --- | --- |
| `x-death.reason=delivery_limit` | Quorum queue actually dead-letters due to delivery limit | Every consumer callback invocation |
| `x-delivery-count` | Quorum queue tracks failed deliveries | All DLX events on the message |
| `x-acquired-count` | RabbitMQ 4.3+ tracks consumer acquisitions | Proof the consumer ran its callback |
| `x-death.count` | Number of dead-letterings from one queue for **one reason** | Global retry budget |

**As of RabbitMQ 4.3+**, `basic.nack(requeue=true)` **is no longer counted identically toward delivery limit** as in earlier versions; `basic.reject` has distinct semantics. When upgrading from 4.2 or earlier, re-verify poison-message workflows rather than assuming `nack(true)` reaches `delivery_limit` after N calls. Quorum queues also support **native delayed retry starting in RabbitMQ 4.3**, often preferable to **TTL/DLX loops** when you merely need delayed redelivery within the same queue.

### Is Dead-Lettering to a Target Queue Guaranteed Durable?

**Not by default.** Dead-lettering is an internal broker republish and can fail if the target exchange/queue does not exist, lacks a matching route, or is unavailable.

- Default DLX flows typically use **at-most-once dead-lettering**, meaning a message can leave the source queue without being safely stored at the target.
- **Quorum source queues** offer **at-least-once dead-lettering** with internal publisher confirms, requiring specific configuration and compatible settings (such as overflow strategy), at extra resource cost.
- When a target queue lacks quorum, is full/rejecting, or the DLX is broken, messages can back up awaiting internal retry; never equate "the `x-death` header appeared" with "the parking queue confirmed storage."
- For critical deadlines and data, monitor **DLQ ingress, message age, and dead-letter failures** and maintain a recovery runbook.

**Never substitute `x-death` generation for initial publisher confirms or post-transaction consumer acknowledgements.** Those are three distinct layers of responsibility.

## 27. When Is Using `x-death` to Decide Retries Appropriate?

It can serve as **one signal** if all of these hold:

1. The retry chain is **broker-driven DLX** with a stable topology and `(queue, reason)` pairs.
2. Consumers know the exact **source queue** and **reason** to count.
3. There is a **retry cap**, terminal parking/audit, and a lossless terminal path.
4. Messages are not repeatedly replaced via application republishes that drop `x-death` history.
5. The workflow enforces **`eventId`/idempotency** to handle duplicates from lost ACKs or reconnects.
6. Observability can detect misconfigured DLX/bindings, poison messages, and version changes.

It is unsuitable if you need a **unified attempt count spanning HTTP → outbox → publisher → RabbitMQ → multiple queues → consumer → downstream API**. At that level, use a **durable business state machine** instead of relying on a header alone.

### Classification Pseudocode

~~~text
onDelivery(message):
    validate schema, eventId, source, business deadline
    history = parseXDeath(message.headers)

    workRejects = countFor(
        history, queue="work.q", reason="rejected")

    if alreadyCommitted(eventId):
        ACK
    else if permanentError:
        moveToTerminalWithReliableWorkflowAndAudit()
    else if workRejects < configuredMaxBrokerDeadLetters:
        rejectWithoutRequeue()  // only when DLX to wait.q is valid
    else:
        useTerminalPolicy()       // DO NOT ACK to hide failures
~~~

**Pseudocode is not an automatic RabbitMQ contract.** In Java/Spring, if the terminal action is an **application republish followed by ACKing the source message**, handle confirms and uncertain outcomes to prevent both data loss and unguarded duplicates.

## 28. Using Policies Instead of Hardcoded DLX/TTL in Operations

The lab examples declare `x-dead-letter-exchange`, `x-dead-letter-routing-key`, and `x-message-ttl` directly inside `queueDeclare`. That is convenient for a self-contained lesson, yet **hard to hot-update**: redeclaring an existing queue with different `x-arguments` can trigger `PRECONDITION_FAILED` and close the channel.

In production, RabbitMQ recommends **policies** for TTL and DLX where appropriate. Example on a **separate queue without hardcoded DLX**:

~~~bash
# Illustrative RabbitMQ CLI commands in a lab environment.
# Regex matches only queue 'app.work.q'.
rabbitmqctl set_policy -p xdeath-lab app-work-dlx '^app\.work\.q$' '{"dead-letter-exchange":"app.retry.x","dead-letter-routing-key":"retry"}' --apply-to queues

# Configure wait queue 'app.wait.q' TTL via policy.
rabbitmqctl set_policy -p xdeath-lab app-wait-ttl '^app\.wait\.q$' '{"message-ttl":3000,"dead-letter-exchange":"app.work.x","dead-letter-routing-key":"work"}' --apply-to queues
~~~

**These commands were not pre-executed.** Before applying, ensure target exchanges, bindings, and queues exist, the account has permissions, check shell quoting syntax (PowerShell/cmd differ), and check which policies currently take effect. Never apply these two policies to the lab queues `lab.xdeath.work.q`/`lab.xdeath.wait.q` (which already have hardcoded arguments) expecting policies to override them: client-supplied x-arguments can **take precedence over user policies**.

### Implications for `x-death`

When changing DLX/routing or migrating queues:

- **Existing history** reflects the **prior** path; old queue names are not rewritten to new ones.
- Switching to a new source queue starts a new `(queue,reason)` pair; the new count **does not continue** from the old pair.
- If a message is **client-republished** into a new topology, `x-death` is no longer a reliable continuous record of prior attempts.
- To audit full migration history, store business metadata in an external **outbox/retry store**.

## 29. Logging and Metrics at the Right Granularity

A useful log entry includes **business ID**, **consuming queue**, **dead-letter pair/reason**, **ACK/NACK decision**, and **transaction outcome**, without dumping sensitive bodies:

~~~json
{
  "service": "invoice-consumer",
  "eventId": "invoice-event-101",
  "consumerQueue": "lab.xdeath.work.q",
  "workRejectedCount": 2,
  "waitExpiredCount": 2,
  "xFirstDeathQueue": "lab.xdeath.work.q",
  "xFirstDeathReason": "rejected",
  "xLastDeathQueue": "lab.xdeath.wait.q",
  "xLastDeathReason": "expired",
  "redelivered": false,
  "businessResult": "COMMITTED",
  "ackAction": "ACK_REQUESTED"
}
~~~

This is an **illustrative application-generated JSON log**, not the raw AMQP representation of `x-death`; in actual messages, `x-death` is an array of field tables with AMQP data types. `ACK_REQUESTED` only indicates the app called ACK; on network failure there is no separate per-consumer-ACK receipt confirming broker reception.

| Metric / Alert | Question to Answer |
| --- | --- |
| Dead-letter events by **queue + reason** | Why are messages leaving queues? Reject, expired, maxlen, or delivery_limit? |
| Messages in retry/wait queues | Is a backlog building due to downstream outage? |
| Message age in DLQ/parking queues | Are poison messages sitting unhandled for days? |
| High `workRejectedCount` | Are messages cycling excessively or is the retry budget disabled? |
| `waitExpiredCount` vs. work rejected | Is the TTL/DLX path running smoothly or lagging abnormally? |
| Consumer `redelivered` rate | Are crashes, lost ACKs, or non-DLX requeues happening? |
| Queue ready/unacknowledged | Is backlog sitting in the broker or held by consumers? |
| Publisher ACK/NACK/return/UNKNOWN | Were original events confirmed and properly routed by the broker? |
| DLX route failures and quorum health | Are messages stuck waiting for DLX or at risk of loss in transit? |
| Poison-message count, retries exhausted | How many events need operational intervention? |

**Never put per-message `eventId`, `messageId`, `deliveryTag`, or raw `x-death` into Prometheus metric labels** due to high cardinality. Keep them in logs/traces and aggregate metrics by queue, reason, consumer type, and environment.

## 30. Troubleshooting: Reading Headers to Diagnose Root Causes

| Observation | Possible Cause | Inspection Step |
| --- | --- | --- |
| Message has `redelivered=true` yet no `x-death` | Requeued after consumer crash or `nack(true)` | Check ACKs/connections; do not force into dead-letter category |
| `x-death` absent on first delivery | Never broker-dead-lettered yet | Normal; pair count = 0 |
| `x-death[0].reason=expired` after consumer failure | Latest entry is **wait queue TTL** | Search **entire list** for `work.q/rejected`, not just index 0 |
| `work/rejected.count` climbs indefinitely | Consumer reject loop with unbounded retry | Break loop; enforce cap and terminal workflow |
| `x-last-death-reason=expired` yet original cause was reject | Most recent hop came from retry queue | Inspect `x-first-death-*` and all entries |
| `original-expiration` missing | TTL came from queue policy/argument, not message property | Check source queue TTL config |
| `x-death` vanishes after `RabbitTemplate.send` republish | App republish; broker 4.0+ does not inherit client `x-death` | Use `retry_count` / app attempt store |
| `x-death.reason=maxlen` | Queue exceeded max-length/overflow | Check ingress rate, limits, admission control |
| `x-death.reason=delivery_limit` | Quorum poison handling | Check version, `x-delivery-count`, and delivery-limit policy |
| DLQ does not grow after rejects | Missing DLX, wrong binding/routing key, target lacks quorum | Check topology and broker logs; never assume preserved |
| Retries slower than configured TTL | Queue TTL/expiry scan timing, backlog, broker load | Measure real timings; never promise millisecond-exact TTL |
| Producer sees confirm ACK yet DLQ is empty | Confirm only verified **initial publish** | Inspect consumer/reject/DLX path separately |

### Ordered Investigation Workflow

1. **Identify `eventId`** and **current queue** from delivery/logs.
2. Read the **entire `x-death` list**, not just the first entry.
3. Group by **`(queue,reason)`**, noting `count` and first `time`.
4. Cross-check `x-first-*` and `x-last-*` against actual DLX topology.
5. Inspect broker logs and Management UI for failed dead-lettering, message TTL, retry queues, and quorum health.
6. Distinguish application republishing from broker DLX; inspect `retry_count`/outbox if applicable.
7. Verify the consumer **commits DB before ACK**, enforces idempotency, and applies a terminal policy.
8. Replay only with stable `eventId`, rate limits, and audit logs; monitor for duplicates.

## 31. Data Safety, Permissions, and Cluster Operations

### Broker and DLX

- **Vhost permissions:** accounts declaring queues with DLX need appropriate permissions on both the source queue and destination exchange per RabbitMQ rules; runtime publishers/consumers use least privilege.
- **TLS:** encrypt connections over untrusted networks; never hardcode passwords in code.
- **Publisher sources:** accept messages only from authenticated sources; never let callers inject internal metadata to bypass retry limits or idempotency.
- **Quorum/cluster:** evaluate node failure tolerance and quorum health on both source and target queues; a DLX cannot save messages if the target cannot store them.
- **Rate limiting:** when TTL retry queues expire in bulk, watch for redelivery bursts and cap concurrency/prefetch.
- **DLQ lifecycle:** enforce retention, alerts, dashboards, restricted replay rights, and audits; do not let DLQs fill disk endlessly.
- **Backup/reconciliation:** keep critical source events in an outbox/DB in case DLX paths fail or publisher confirms return `UNKNOWN`; never rest full business accountability on header metadata alone.

### Recommended Separation of Retry Queues and Terminal Error Queues

| Queue | Role | Actor | Policy |
| --- | --- | --- | --- |
| **work.q** | Main job processing | App consumer | Manual ACK, idempotency, bounded concurrency |
| **wait.q** | Retry delay | Broker TTL/DLX, usually no consumer | TTL, dead-letter back to work, retention/limits |
| **failed.q / parking.q** | Holds exhausted or permanent failures | Operator / error workflow | Durable, audited, controlled replay |

Never let a `work ↔ wait` loop spin forever hoping `x-death.count` will magically switch the DLX to parking. **Branching by retry budget** must be explicitly implemented by the application, topology/policy design, or a supported broker feature.

## 32. Common Mistakes With `x-death`

| Anti-Pattern | Why Is It Wrong? | Correct Approach |
| --- | --- | --- |
| Treating `x-death` as a plain integer | It is an **array of tables** | Iterate entries matching queue + reason |
| Taking `x-death[0].count` as total retries | Index 0 is the latest death, often `wait/expired` | Match the exact source pair |
| Treating `time` as the latest death time | In AMQP 0-9-1 it is the first death time for that pair | Use logs/traces for latest timestamps |
| Treating `queue` in entry as target DLQ | It is the **source queue** | Read field definitions carefully |
| Treating `reason=expired` as consumer timeout | It means **message TTL expired** | Distinguish queue TTL from business deadlines |
| Treating `nack(requeue=true)` as dead-lettering | It is not | `x-death` increments only on actual dead-lettering |
| Assuming `redelivered=true` implies `x-death` | Can simply be unacked requeue | Trace ACKs/network and DLX separately |
| Copying `x-death` into `basicPublish` to bump counts | RabbitMQ 4.0+ ignores client `x-death` | Use app retry metadata / Spring `retry_count` |
| Expecting old `expiration` to apply after DLX | Broker can strip original expiration | Check `original-expiration` and target queue TTL |
| Unbounded TTL/DLX loops | Poison messages cycle forever | Enforce retry cap, terminal queue, alerts |
| Attaching consumer to `wait.q` in TTL retry | Messages get consumed before TTL elapses | Let broker TTL handle wait queues in lab/retry |
| Missing target DLX/binding | Rejections can drop messages | Create and test topology first |
| ACKing source before manual DLQ publish confirms | Crash can lose messages | Confirm, audit, idempotency/reconciliation |
| Using `x-death` as an immutable audit log | Compacts history and depends on workflow/version | Dedicated audit DB / tracing |
| Ignoring quorum `delivery-limit` version differences | `basic.nack` behavior changed | Test against exact RabbitMQ version |

## 33. Pre-Production Deployment Checklist

- [ ] Identified exact source queue and reason to count; **never blindly reading `x-death[0].count`**.
- [ ] Understood `x-death` is an array compacted by **`(queue,reason)`**, latest first.
- [ ] Parsed `count` as `Number`, `time` as timestamp, `routing-keys` as array; handled missing headers.
- [ ] Distinguished immutable `x-first-death-*` from updating `x-last-death-*`.
- [ ] Understood optional `original-expiration` vs. queue `x-message-ttl`.
- [ ] Configured explicit DLX, routing keys, and bindings; never assuming `x-death` proves safe DLQ storage.
- [ ] Enforced retry budgets, backoff, and terminal policies; no unbounded `work ↔ wait` loops.
- [ ] Not relying on manual republishes to preserve broker `x-death` history like an uninterrupted message.
- [ ] With Spring AMQP 3.2+, evaluated `retry_count` for app republishes and durable retry state if needed.
- [ ] Consumers process idempotently by `eventId` and ACK only after DB commit.
- [ ] Policies established for poison messages, business deadlines, and non-droppable events.
- [ ] Tested `rejected`, `expired`, `maxlen`, and `delivery_limit` on the target queue type and version.
- [ ] For quorum queues, verified `x-delivery-count`/`x-acquired-count`, delivery-limit, and native delayed retry per version.
- [ ] Evaluated at-most-once vs. at-least-once dead-lettering, source/target quorum health, and DLX failure handling.
- [ ] Alerts configured for retry queue backlogs, DLQ ingress/age, dead-letter failures, and poison loops.
- [ ] ACLs/vhosts/TLS enforced, replay permissions restricted, and sensitive payloads excluded from logs.
- [ ] Never running fault injection, queue purges, or live migrations on production data.

## 34. Self-Assessment Questions and Exercises

1. Is `x-death` created when the publisher sends a message or when the broker performs dead-lettering?
2. Name four common `reason` values and what triggers each.
3. A message is rejected twice from `work.q` and expired twice from `wait.q`. How many entries does `x-death` usually contain, and what are their counts?
4. In a `work → wait TTL → work` loop, when the message returns to work, why might `x-death[0]` show `reason=expired`?
5. In AMQP 0-9-1, is `time` on an `x-death` entry the first or last occurrence for that pair?
6. Is `queue` in an entry the **source** queue or the **target** DLQ?
7. When does `original-expiration` appear? Why shouldn't it be treated as queue `x-message-ttl`?
8. After a second dead-lettering, does `x-first-death-reason` change? What about `x-last-death-reason`?
9. A consumer calls `basicNack(tag,false,true)` three times with no DLX involved. Does `x-death.count` equal 3?
10. Does `redelivered=true` guarantee the message passed through a DLX?
11. If a consumer crashes after DB commit and before ACK, can a duplicate happen without `x-death` changing?
12. Why shouldn't you compute `attempts = x-death[0].count + 1` across all topologies?
13. In RabbitMQ 4.0+, if an app copies `x-death` onto a manually republished message, will the broker continue appending to that history?
14. Which header did Spring AMQP 3.2+ add to count application republishes, and who must increment it?
15. How does `x-death.reason=delivery_limit` differ from a quorum queue's `x-delivery-count`?
16. Which feature in RabbitMQ 4.3+ quorum queues avoids TTL/DLX loops when only delayed redelivery is needed?
17. Why isn't a message carrying `x-death` guaranteed to be durably stored in the target DLQ?
18. If a queue has `x-dead-letter-exchange` yet its binding mismatches, what should you check before rejecting more messages?
19. Design a test proving `expired` when per-message `expiration` is set, and compare it against queue `x-message-ttl`.
20. Write a function extracting `count` for **`queue="orders.q", reason="rejected"`** instead of reading index 0.
21. Design a runbook when `work/rejected.count` climbs, `wait.q` backlog grows, and consumer DB calls keep timing out.

## 35. References

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): `x-death` structure, reasons, first/last headers, history compaction, dead-letter routing, and DLX transfer safety.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): per-message TTL, queue message TTL, queue expiration, `original-expiration`, and message removal timing.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): `delivery_limit`, `x-delivery-count`, version-specific native delayed retry, and at-least-once dead-lettering.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basicAck`, `basicReject`, `basicNack`, publisher confirms, and lost ACKs.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): overflow/`maxlen` and message limits.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): broker/client failures, duplication, and handling uncertain outcomes.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `requeue` and `multiple` semantics.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `AMQP.BasicProperties`, `Delivery`, `GetResponse`, AMQP headers.
- [Spring AMQP — Reference, Retry over Broker](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): distinguishing server DLX from application republishing; `retry_count` since Spring 3.2.
- [Spring AMQP — MessageProperties API](https://docs.spring.io/spring-amqp/docs/3.2.8/api/org/springframework/amqp/core/MessageProperties.html): `getXDeathHeader()`, `getRetryCount()`, `incrementRetryCount()`.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): fatal exceptions, retries, and `x-death` by version.

### Key Takeaways

**`x-death` is the history of how many times the RabbitMQ broker dead-lettered a given message — not a counter of every processing attempt or publish call.** In AMQP 0-9-1, it is an **array of tables**, ordered most recent first and **compacted by `(queue, reason)` pair**. Each entry contains source `queue`, `reason`, `count`, `time` of the first occurrence in that pair, `exchange`, `routing-keys`, and optionally `original-expiration`. `x-first-death-*` tracks the first death while `x-last-death-*` tracks the latest; neither replaces `x-death`. **Requeues/redeliveries do not increment `x-death`, and application republishes do not reliably extend broker history**, especially from RabbitMQ 4.0 onward. When using TTL/DLX for retries, filter by exact **work queue + reason**, cap loops, provide a durable DLQ/terminal path, and rely on confirms, post-commit consumer ACKs, idempotency, and monitoring. For quorum queues, verify exact version behavior and consider native delayed retry or at-least-once dead-lettering where appropriate.
