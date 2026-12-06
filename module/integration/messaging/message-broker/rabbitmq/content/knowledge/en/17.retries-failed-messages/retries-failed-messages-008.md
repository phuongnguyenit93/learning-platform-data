# Quorum Queue Delivery Limits and Handling Limit Exceedance in RabbitMQ

## 1. Opening Scenario: A “Poison” Message Trapping Consumers in a Loop

Order Service sends an `OrderCreated` event to RabbitMQ. Billing Consumer reads the message, validates the data, and always throws an exception because the payload is invalid. The consumer or framework keeps returning the message to the queue, so a single logical event can be delivered dozens or hundreds of times.

~~~text
Publisher -> orders.billing.qq -> Billing Consumer
                ^                      |
                |---- requeue/reject --|

A poison event:
  receive -> fail -> redeliver -> fail -> redeliver -> ...
~~~

Without a limit, the loop can cause:

- CPU, network, and I/O burned on the same unprocessable event.
- The quorum queue writing and maintaining delivery/requeue state, putting pressure on the replicated log.
- Consumers busy retrying, causing healthy event backlogs to grow.
- When multiple instances crash together, batches of unacknowledged messages repeatedly requeuing.
- Publishers/consumers facing memory/disk alarms and elevated latency.
- Permanently failed events never reaching an operator or incident-handling workflow.

**Delivery limit** is a **quorum queue** guardrail that lets RabbitMQ stop redelivering messages that have failed more than a configured number of times. Once exceeded, the broker **drops the message from the source queue** or **dead-letters it via DLX if the queue has a DLX configured**. It is a protective layer, not a complete retry policy.

This lesson belongs to the **Retries and Failed Messages** chapter of the RabbitMQ module, connecting directly to exchanges, queues, bindings, routing, Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, load limiting, security, and cluster operations.

## 2. Learning Objectives

Upon completing this lesson, you will be able to:

1. Explain poison messages, delivery attempts, and the role of `delivery-limit` in quorum queues.
2. Distinguish default behaviors across RabbitMQ 3.13, 4.0–4.2, and 4.3+.
3. Read `x-delivery-count` and `x-acquired-count` accurately, especially the difference between `basic.reject` and `basic.nack`.
4. Determine what the broker does when the limit is exceeded—**drop** or **dead-letter**—without mistaking it for success.
5. Configure limits using a `delivery-limit` policy or `x-delivery-limit` queue argument.
6. Design a DLX/DLQ with appropriate retention, observability, and transfer reliability.
7. Understand the effects of prefetch, consumer crashes, network partitions, and channel recovery.
8. Write a Java Client lab reproducing failed redeliveries and verifying terminal DLQ arrival.
9. Configure Spring AMQP manual ACK, reject/nack, listener retries, and poison-message handling.
10. Combine application retry budgets, delayed retries, idempotency, inbox/outbox, and an operational runbook.

> **Principle:** Delivery limits protect the broker from certain poison-message loops, but they do not mean business processing succeeded, do not replace a DLQ, and do not prevent every form of unbounded retry.

## 3. Quorum Queues, Deliveries, and Consumer Acknowledgements

A quorum queue is a **durable** queue using Raft-based replication and consensus to store messages across a group of RabbitMQ nodes. When a consumer receives a delivery in manual-acknowledgement mode, the broker holds that delivery in the **unacknowledged** state until it receives an ACK, NACK/reject, or handles channel/connection loss.

~~~mermaid
flowchart LR
    P["Publisher"] --> QQ["Quorum queue<br/>replicated log"]
    QQ --> C["Consumer"]
    C -->|"ACK after commit"| OK["Completed"]
    C -->|"Return / failed delivery"| QQ
    QQ -->|"delivery-limit exceeded"| D{"Has DLX?"}
    D -->|"Yes"| DLX["Dead-letter exchange"]
    DLX --> DLQ["Parking / DLQ"]
    D -->|"No"| LOST["Drop message"]
~~~

Commonly confused concepts:

| Concept | Scope / Unit | Meaning |
| --- | --- | --- |
| `delivery tag` | Single channel | Identifier to ACK/reject one delivery; not an attempt count |
| `consumer tag` | Single consumer subscription | Identifies the consumer; not an event identity |
| `redelivered` | Flag on delivery | Broker indicates this is a redelivery; does not count retries |
| `x-delivery-count` | Quorum message header | Number of failed delivery events per version semantics |
| `x-acquired-count` | Quorum 4.3+ header | Number of times the broker assigned the message to a consumer, including non-failure returns |
| `delivery-limit` | Queue policy/argument | Cap for the broker counter used in poison-message handling |
| `x-death` | Dead-letter history | Dead-lettering events compacted by queue and reason |
| `eventId` | Business-level ID | Dedupe/idempotency independent of AMQP metadata |

**Delivery limits count per broker message in a quorum queue**, not the total number of times a logical event is published system-wide. If a publisher sends the same `eventId` as a new message after losing a confirm, the new message has its own delivery history.

## 4. Version Boundaries: Do Not Apply 4.2 Rules to RabbitMQ 4.3

| RabbitMQ Version | Default Quorum Queue Delivery Limit | Relevant Counting Behavior |
| --- | --- | --- |
| **3.13.x** | No default limit under legacy model | Can requeue indefinitely unless a limit is configured |
| **4.0–4.2** | **20** | Returns/requeues, including `basic.nack`, count toward the limit under pre-4.3 semantics |
| **4.3+** | **20** | `delivery-limit` is based on **failed delivery-count**, not `acquired-count`; `basic.nack` does not increment failed count |

The single most important behavioral change when upgrading from RabbitMQ 4.2 to 4.3:

~~~text
RabbitMQ <= 4.2:
  repeated basic.nack(requeue=true)
  -> can increment the counter used for delivery-limit
  -> message eventually exceeds limit and goes to DLX/drop.

RabbitMQ >= 4.3:
  repeated basic.nack(requeue=true)
  -> x-acquired-count increases
  -> x-delivery-count DOES NOT increase because this return is not marked failed
  -> delivery-limit DOES NOT automatically break a continuous nack loop.
~~~

If an application uses `basicNack(tag,false,true)` expecting the quorum queue to automatically dead-letter a poison message after 20 tries, **audit it before upgrading to 4.3**. For genuine processing failures, consider `basicReject(tag,true)` combined with **delayed retry** and an application-level budget rather than infinite NACKs.

**Not every version flag is backward compatible.** Consult the documentation for the exact broker version deployed in your environment; 4.3+ explanations in this lesson must not be applied mechanically to 4.0/4.1/4.2.

## 5. Two Counters to Understand in RabbitMQ 4.3+

RabbitMQ 4.3 splits the legacy single measurement into two distinct concepts:

- **`acquired-count`**: how many times the message was **assigned** by the broker to a consumer. The broker increments it when the message is re-acquired after a return. Exposed in header `x-acquired-count`.
- **`delivery-count`**: how many deliveries were considered **failed** by the broker. Header `x-delivery-count` and `delivery-limit` use this counter.

### 5.1. Why Separate Them?

A consumer may need to return a message to the queue because it is **not ready to process it** without wanting the broker to treat it as **failed business processing**—for instance, a worker out of capacity. Conversely, a handler that attempted work and encountered a real error should increment the failed count.

~~~mermaid
sequenceDiagram
    participant Q as Quorum queue 4.3+
    participant C as Consumer
    Q-->>C: Deliver M
    C->>Q: basic.nack(requeue=true)
    Note over Q: acquired-count increases on re-acquire
    Note over Q: delivery-count DOES NOT increase on nack
    Q-->>C: Redeliver M
    C->>Q: basic.reject(requeue=true)
    Note over Q: failed delivery-count increases
    Q-->>C: Redeliver M if under limit
~~~

**Caution:** the broker increments `x-acquired-count` when **assigning** the message to a consumer, without guaranteeing the application callback actually received it or executed the handler. A connection can die after broker dispatch but before the program ever sees the body.

### 5.2. Event Table per 4.3+ Documentation

| Event | Acquired Count | Failed Delivery Count | Notes |
| --- | :---: | :---: | --- |
| AMQP 0-9-1 `basic.nack` | May increment on next acquisition | **Does not increment** | Return, including `requeue=true` |
| AMQP 0-9-1 `basic.reject` | Increments with acquisition | **Increments** | Marks a failed delivery |
| Client crash/connection loss with unacked | Increments on re-acquire | **Increments** | Broker treats delivery as failed |
| Network partition / suspected consumer node down | Increments on re-acquire | **Does not increment** | Not automatically attributed to application failure |
| Consumer ack timeout | Increments on re-acquire | **Does not increment** | Distinct from client crash |
| AMQP 1.0 `released` | Increments on re-acquire | **Does not increment** | Return without marking failure |
| AMQP 1.0 `rejected` | Increments on re-acquire | **Increments** | Failed |
| AMQP 1.0 `modified(delivery-failed=false)` | Increments on re-acquire | **Does not increment** | Return |
| AMQP 1.0 `modified(delivery-failed=true)` | Increments on re-acquire | **Increments** | Failed |

This table describes **broker counter changes**, which does not mean every callback carries both headers on initial delivery. Headers may be absent on initial delivery; when reading them, handle `null` and numeric types safely.

## 6. How `basic.reject` Differs from `basic.nack`

AMQP 0-9-1 has two easily confused operations:

~~~java
channel.basicNack(tag, false, true);
channel.basicReject(tag, true);
~~~

Both **request returning the message to the queue** when `requeue=true`, but since RabbitMQ **4.3**, only `basicReject(tag,true)` marks a **failed delivery**, whereas `basicNack(tag,false,true)` does not increment `x-delivery-count`.

| API | Requeue? | Increments Failed Count in 4.3+? | Can Go to DLX Immediately? |
| --- | --- | --- | --- |
| `basicReject(tag,true)` | Yes | **Yes** | Once delivery limit is exceeded |
| `basicNack(tag,false,true)` | Yes | **No** | Not from this NACK alone, barring other broker conditions |
| `basicReject(tag,false)` | No | Rejection | **Yes** if DLX exists, without waiting for limit |
| `basicNack(tag,false,false)` | No | Return without failure count increment per count logic | **Yes** if DLX exists, without waiting for limit |
| `basicAck(tag,false)` | No | No | No, delivery complete |

### 6.1. Two Cases That Must Be Handled Differently

**Transient error where the broker should continue tracking the failure budget:**

~~~java
// RabbitMQ 4.3+: mark delivery failed and request requeue.
// Once x-delivery-limit is exceeded, broker drops or dead-letters.
channel.basicReject(deliveryTag, true);
~~~

**Permanent error requiring immediate dead-lettering:**

~~~java
// Do not wait to exhaust delivery limit.
// Source queue must have a valid DLX to avoid dropping the message.
channel.basicReject(deliveryTag, false);
~~~

If `basicReject(tag,true)` is called repeatedly with `prefetch=1` and no delayed retry, the message can be redelivered very rapidly before reaching the limit, creating a brief hot loop. Use delayed retry/backoff to relieve pressure. **Delivery limit is not a mechanism that creates wait time by itself.**

### 6.2. `basic.nack(multiple=true)` and Batch Behavior

`basicNack(tag,true,true)` NACKs all unacked deliveries with delivery tags ≤ `tag` on the **same channel**. In RabbitMQ 4.3, this remains a NACK return, not an explicit failed-counter increment. During **connection crashes**, multiple unacked deliveries can all be treated as failed together and **advance toward the limit simultaneously**.

Never use `multiple=true` when handlers run asynchronously unless you are certain every delivery in that range is settled as intended. Accidental batch ACK/NACK causes data loss or duplicate work.

## 7. Where Does a Message Go When the Limit Is Exceeded?

The quorum queue checks the failed redelivery count against the effective limit. Once exceeded, RabbitMQ **stops dispatching that message to consumers as a normal delivery**; the broker either:

1. **Dead-letters** the message if the source queue has a DLX and a valid route per configuration; or
2. **Drops** the message (removes it from the queue) if no suitable DLX exists.

~~~mermaid
flowchart TB
    Q["Quorum queue"] --> F{"Failed delivery count<br/>exceeded limit?"}
    F -->|"No"| R["May redeliver"]
    F -->|"Yes"| D{"Effective DLX configured?"}
    D -->|"No"| DROP["Drop / lose message"]
    D -->|"Yes"| X["Dead-letter exchange"]
    X -->|"Routable"| DLQ["Parking / dead-letter queue"]
    X -->|"Unroutable / unavailable"| WARN["DLX failure window<br/>depends on strategy"]
~~~

Never automatically transition business status to `SUCCEEDED` or `FAILED_PERMANENT` just because the broker removed the message from the source queue. That is a **transport outcome**; the application needs DLQ/parking ownership or business reconciliation.

### 7.1. Why You Should Not Mechanically Assert “Exactly Three Callbacks Then DLQ”

If `delivery-limit=3`, the broker may settle the message on a return/redelivery boundary depending on version semantics, acquisitions that never reached the callback, channel losses, and policy changes. The accurate description is **“exceeded the limit on failed deliveries/redeliveries”**, without promising an exact fixed callback count in every scenario.

In the lab, **measure the actual callback count and headers**, then verify the message ultimately arrives in the DLQ rather than asserting strictly on log line counts.

### 7.2. The Source Queue Remains Intact After Limit Exceedance

Delivery limits act on **individual messages**, not by deleting the entire quorum queue. The queue stays intact, and other healthy messages continue to be consumed. This differs from `x-expires` (queue TTL), which can delete an entire unused queue.

## 8. Three Outcome Paths to Design Up Front

| Outcome | Signal | Governance |
| --- | --- | --- |
| **ACK success** | Consumer commits then calls `basicAck` | Store inbox/idempotency and business result |
| **Exceeded delivery limit → DLQ** | `x-death.reason=delivery_limit` if DLX succeeds | Durable DLQ, alerting, and approved replay |
| **Exceeded delivery limit → drop** | Missing DLX on source / transfer failure | Event loss risk; requires outbox/reconciliation |

RabbitMQ recommends that **quorum queues have dead-letter configuration** to reduce the risk of unintended message drops. A DLQ is not just a place to “dump failed messages”; it must have retention, an owner, and data security policies.

### 8.1. Must the Parking Queue Always Be a Quorum Queue?

Not mandatory. You can use a durable classic queue, another quorum queue, or a stream to store failed events according to throughput, capacity, and retention needs. RabbitMQ documentation suggests that **a low-priority stream** can be a resource-efficient dead-letter target in some cases; not every queue needs its own quorum DLQ.

### 8.2. Do Not Create a Dead-Letter Loop Back to Source

If a DLQ has a DLX routing automatically back to the work queue, messages can enter another cycle. Source `delivery-limit` **must not be mistaken for a global retry budget** across multiple queues or publications. Parking must be terminal or replayed strictly under control.

## 9. Configuring `delivery-limit` via Policy

RabbitMQ supports the `delivery-limit` policy key for **quorum queues**. This is usually more flexible to administer than hardcoding queue arguments when adjusting limits across a group of queues.

Unix shell example on the **lab vhost**, scoped strictly to prefix `lab.qq.billing.`:

~~~bash
rabbitmqctl set_policy qq-billing-poison \
  '^lab[.]qq[.]billing[.]' \
  '{"delivery-limit":5}' \
  --priority 10 \
  --apply-to quorum_queues
~~~

Key details:

- `delivery-limit=5`: a low threshold for the lab; do not assume 5 is right for production.
- `--apply-to quorum_queues`: policy does not apply to classic queues.
- Check the regex prefix against all existing queue names in the vhost.
- When using multiple vhosts, specify the target vhost with `-p <vhost>` per CLI version.
- Policy priority determines precedence when multiple policies match.

### 9.1. Combining Delivery Limit and DLX in One Policy

~~~bash
rabbitmqctl set_policy qq-billing-poison \
  '^lab[.]qq[.]billing[.]' \
  '{"delivery-limit":5,"dead-letter-exchange":"lab.qq.billing.dlx","dead-letter-routing-key":"poison"}' \
  --priority 10 \
  --apply-to quorum_queues
~~~

**Create the DLX, bindings, and target DLQ before starting consumers.** Policies only set metadata; they do not create exchanges or bindings automatically. With a missing destination, at-most-once dead-lettering can lose messages.

**Do not run this command in production** without checking matching queues, retention, and the impact on events that already have accumulated failed attempts.

## 10. Configuring via Queue Argument `x-delivery-limit`

AMQP 0-9-1 queue declaration:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");
args.put("x-delivery-limit", 5);

channel.queueDeclare(
    "lab.qq.billing.work",
    true,   // quorum queues must be durable
    false,  // quorum queues do not support exclusive
    false,
    args
);
~~~

- `x-queue-type=quorum` fixes the queue type **at declaration time**; you cannot turn an existing classic queue into a quorum queue via policy.
- `x-delivery-limit` is an optional argument on queue declaration; hardcoding changes on an existing queue can cause `PRECONDITION_FAILED` on redeclare.
- `delivery-limit` is the **policy** key (no `x-` prefix).
- With both policies and arguments, inspect **effective configuration** and actual broker precedence instead of assuming a new policy overrode an old argument.

Production generally prefers **policies** for operationally tunable parameters, while application code declares queue type and immutable properties.

### 10.1. Changing the Limit on an Active Queue

RabbitMQ policies can be updated dynamically on existing quorum queues, but changing the threshold affects messages that already have accumulated failed counts. Lowering the limit abruptly can push many messages past the threshold into the DLQ—or drop them if no DLX is configured.

Minimum rollout procedure: verify version → measure effective policy → canary on one queue → enable DLQ/alerts → roll out in batches → watch DLQ and ready/unacked → prepare rollback.

## 11. Should You Set an Infinite Limit (`-1`)?

RabbitMQ allows `delivery-limit=-1` or optional argument `x-delivery-limit=-1` to **disable the limit**. This resembles the legacy default behavior in RabbitMQ 3.13.x.

~~~text
Avoid:
  delivery-limit=-1
  + consumer calling basic.reject(requeue=true) forever
  + no delayed retry / no DLQ / no application budget
~~~

Without a cap, a poison message can be redelivered endlessly, consuming broker resources and driving up latency. RabbitMQ documentation **discourages disabling the limit**, except for carefully evaluated legacy compatibility scenarios.

A team might need more than 20 retries for a valid workflow, but the solution is usually **delayed retries with a budget and terminal state**, not disabling all broker guardrails.

### 11.1. A Smaller Limit Is Not Automatically Better

For a message hitting a transient error that takes 30 seconds for downstream recovery, `limit=2` with rapid requeuing can push it to the DLQ **before** downstream recovers. You must align:

- Attempt count (`maxAttempts`).
- Wait time/backoff.
- Total event age and business deadline.
- Downstream recovery window.
- Clear DLQ replay workflow.

## 12. Headers: How to Read Them Without Confusing Them with Business Attempts

A Java Client consumer can read:

~~~java
Map<String, Object> headers =
    delivery.getProperties().getHeaders();

Object failedCount =
    headers == null ? null : headers.get("x-delivery-count");

Object acquiredCount =
    headers == null ? null : headers.get("x-acquired-count");

boolean redelivered =
    delivery.getEnvelope().isRedeliver();

System.out.println(
    "redelivered=" + redelivered
    + " x-delivery-count=" + failedCount
    + " x-acquired-count=" + acquiredCount);
~~~

Headers may be absent on the first delivery or vary by version; thus **`null` does not equate to `business attempt = 0`** under any global contract. These counters belong to the **broker message** and reset if the publisher creates a new publication.

### 12.1. `x-death` Differs from `x-delivery-count`

When the broker dead-letters a message for exceeding the limit, the DLQ copy may contain:

~~~text
x-death:
  queue  = lab.qq.billing.work
  reason = delivery_limit
  count  = 1

x-first-death-reason = delivery_limit
x-first-death-queue  = lab.qq.billing.work
~~~

`x-death` records **dead-letter history** (compacted by queue/reason), not every consumer redelivery. Header `x-delivery-count` counts broker failed deliveries per version. A logical event republished by the producer gets fresh instances of both header sets, while the business `eventId` must remain the same.

### 12.2. Dead-Letter Reasons Crucial for Triage

| Reason | Scenario |
| --- | --- |
| `delivery_limit` | Quorum poison-message limit exceeded |
| `rejected` | Consumer rejected/nacked with `requeue=false` |
| `expired` | Message TTL expired |
| `maxlen` | Queue length overflow |
| Absent `x-death` | Possibly never DLXed, or a fresh publication; **does not prove event was never retried** |

**Never use `redelivered=true` as a reason to ACK and skip a delivery.** The previous delivery may not have executed the business handler; conversely, the first delivery of a duplicated publication can carry `redelivered=false`.

## 13. High Prefetch and Consumer Crashes Can Affect an Entire Batch of Messages

Delivery limits do not only apply to a single poison message repeatedly rejected. An entire batch of unacknowledged messages can also be counted as failed deliveries when an application instance crashes or its connection drops.

~~~text
Quorum queue:
  Consumer C1, prefetch=50
  broker has dispatched 50 unacked messages

C1 crashes before committing:
  50 unsettled deliveries must be handled again
  broker may increment failed-delivery history for the group
  many messages move closer to delivery-limit simultaneously
~~~

RabbitMQ warns: with prefetch greater than 1, **the entire group of outstanding unacknowledged deliveries** can be dropped/dead-lettered under `delivery-limit` if they are requeued together repeatedly—for example, due to repeated application crashes.

### 13.1. Do Not Blame Every Message for a Crash

Suppose A..J are prefetched, and only message A contains a payload that crashes the application. When the process dies, **B..J also lose their connection before ACK**. If this happens repeatedly, B..J can hit the limit even though their contents are completely healthy.

**A poison-message policy does not replace root-cause analysis.** Capture crash stack traces, last event ID, in-flight counts, and broker counters to distinguish one bad message from a service-wide outage.

### 13.2. Intentional Prefetch Configuration

~~~java
// RabbitMQ per-consumer QoS (global=false):
consumerChannel.basicQos(1);
~~~

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        prefetch: 1
        concurrency: 1
        max-concurrency: 1
~~~

`prefetch=1` helps the lab observe one message at a time and limits batch blast radius. However, it **can reduce throughput** when handlers are slow. Production requires tuning for body size, handler latency, queue pressure, and downstream capacity. Quorum queues do not support **global QoS prefetch**; use per-consumer prefetch.

### 13.3. ACK After Commit, Never ACK Early to “Dodge the Limit”

If a consumer receives a message, writes to the DB, and crashes before ACK, the broker can redeliver. This is normal at-least-once delivery; never ACK early to “avoid incrementing the counter.” Use a **transactional inbox** with a stable event ID to avoid repeating business side effects.

### 13.4. Batch NACK Is No Substitute for Per-Message Settlement

With async handlers, `basicNack(tag,true,true)` can return multiple unsettled/uncommitted deliveries. In 4.3+ it does not increment the failed counter per broker rules, yet it can still trigger an **unbounded requeue loop**. On application crashes, unacked deliveries may still count as failed. Choose ACK/NACK semantics based on individual message ownership.

## 14. Delivery-Limit → DLX: Why Simply “Having a DLX” Is Not Safe Enough

Dead-lettering is an **internal broker republish** from a source queue to a dead-letter exchange. Consider these cases:

| Condition | Consequence |
| --- | --- |
| Source has no DLX configured | Message exceeding limit is dropped |
| DLX exchange does not exist | Dead-letter transfer can fail |
| DLX exists but no binding matches routing key | Unroutable; destination receives nothing |
| Target queue missing or unavailable | Transfer fails or stalls, depending on strategy |
| Target quorum queue lost majority | Cannot confirm stable acceptance |
| Source uses at-most-once dead-letter strategy | Failure window exists where messages can be lost |
| Source uses at-least-once with prerequisites met | Can retry internal transfer; may produce duplicates at target |

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant Q as Source quorum queue
    participant X as Dead-letter exchange
    participant D as Target DLQ
    C->>Q: Reject/requeue failed repeatedly
    Note over Q: delivery-count exceeds delivery-limit
    Q->>X: Dead-letter, reason=delivery_limit
    X->>D: Route by DLX binding
    Note over D: Retain for inspection/reconciliation
~~~

For a message to land in the DLQ, you need **all three**: an effective DLX on the source, a matching binding route, and a durable/available target queue. A `dead-letter-exchange` policy **does not create** the exchange or target queue automatically.

### 14.1. DLQ Copy Can Carry `x-death.reason=delivery_limit`

Sample inspected headers:

~~~text
sourceQueue       = orders.billing.qq
deathReason       = delivery_limit
originalEventId   = evt-2042
queueTypeAtSource = quorum
consumerAction    = basic.reject(requeue=true) repeated
~~~

`x-death.reason` distinguishes broker limits from `rejected` (consumer `basicReject(tag,false)`) or `expired` (message TTL). Do not treat `x-death.count` as total failed deliveries; it compacts **dead-letter events**, not failed attempts.

### 14.2. Never Let the DLQ Route Automatically Back to the Work Queue

~~~mermaid
flowchart LR
    Q["Source quorum queue"] -->|"Limit reached"| D["DLX"]
    D --> PARK["Parking DLQ"]
    PARK -.->|"Manual replay only, with budget"| Q
~~~

The dotted arrow represents an **approved operator/application workflow**, not an automatic DLX binding. If parking automatically dead-letters back into the initial queue without a budget, the system can recreate the loop and obscure how many times a logical event has been attempted.

## 15. Quorum At-Least-Once Dead-Lettering: Protecting the Transfer Hop to DLQ

**By default**, a quorum queue's dead-letter strategy is `at-most-once`. That suffices for informational dead-letter events where rare loss is acceptable, but is **insufficient** if the DLQ is the sole recovery source for critical payment commands.

Quorum queues can enable `at-least-once` dead-lettering: an internal dead-letter consumer retains messages in the **source quorum queue** while republishing to the target using publisher confirms, removing them from the source only once destinations confirm appropriately.

### 15.1. Mandatory Prerequisites and Caveats

Per the RabbitMQ Quorum Queues Guide, enabling at-least-once requires:

1. Source must be a **quorum queue**.
2. `dead-letter-strategy=at-least-once`.
3. `overflow=reject-publish`, not default `drop-head`.
4. Effective `dead-letter-exchange` and routing to target queues.
5. Required broker feature flags enabled (`stream_queue` if required by version).
6. Recommended `max-length`/`max-length-bytes`, disk headroom, and monitoring.

Example policy **scoped only to lab-prefixed quorum queues**:

~~~bash
rabbitmqctl set_policy qq-lab-safe-poison \
  '^lab[.]qq[.]billing[.]' \
  '{"delivery-limit":5,"dead-letter-strategy":"at-least-once","overflow":"reject-publish","dead-letter-exchange":"lab.qq.billing.dlx","dead-letter-routing-key":"poison"}' \
  --priority 10 \
  --apply-to quorum_queues
~~~

This is a **policy example**, not a command to paste into production. Prefix, vhost, queue arguments, and effective policies must be verified beforehand.

### 15.2. The Cost of At-Least-Once

- The internal DLX worker holds dead-lettered messages in the source until the target confirms.
- The source still counts unconfirmed dead letters toward resource limits; the queue can block publishes when full.
- The worker consumes CPU/RAM; prefetch is bounded by default for the internal consumer.
- If the target becomes unavailable or loses its binding, the worker retries; **source disk usage can grow**.
- A lost confirmation can produce **duplicates** at the target due to internal retries.

At-least-once is **not exactly-once**. Any DLQ consumer or replay job must be idempotent.

### 15.3. Changing Strategy Can Discard Pending Data

RabbitMQ warns: switching from `at-least-once` to `at-most-once`, or indirectly invalidating the strategy (such as changing `overflow=reject-publish` back to `drop-head`), can **discard dead-letter messages not yet confirmed by the target**.

Never change the strategy merely to clear a blocked queue or disk alarm. Restore target quorum availability/bindings first, and evaluate data-retention risk before changing policies.

## 16. How Delivery Limit Differs from Delayed Retry

Delivery limit answers: **“When does the broker stop redelivering a message that has failed too many times?”**

Delayed retry answers: **“How long should the next permitted redelivery wait?”**

| Mechanism | Limits Attempts? | Has Backoff? | Has Terminal Route? |
| --- | --- | --- | --- |
| `delivery-limit` | Yes, via quorum failed counter | No | Can DLX or drop |
| Repeated `basicReject(true)` | Only when broker limit or app budget exists | Not by default | If limit reached and DLX valid |
| `basicNack(...,true)` in 4.3+ | **No** failed-count increment | Not by default | Not from the NACK itself |
| Quorum delayed retry 4.3+ | Does not cover all business retry budgets alone | **Yes**, per policy | Combine with limit/DLX/app |
| TTL retry tiers/DLX | Bounded if DAG/budget exists | **Yes**, via message TTL | Needs parking |
| App scheduler/outbox | Per durable attempt state | Flexible + jitter | Designed by application |

### 16.1. Native Delayed Retry Since RabbitMQ 4.3

Quorum queues 4.3+ support `delayed-retry-type`:

- `disabled`: off (default).
- `all`: delay all returned messages.
- `failed`: delay only when `delivery-count` increases.
- `returned`: delay only when `delivery-count` does not increase.

Illustrative lab policy:

~~~bash
rabbitmqctl set_policy qq-lab-delays \
  '^lab[.]qq[.]billing[.]' \
  '{"delayed-retry-type":"failed","delayed-retry-min":1000,"delayed-retry-max":10000}' \
  --priority 20 \
  --apply-to quorum_queues
~~~

Choose `failed` when delayed retries should target failures that increment the counter. If you also want delays on `basic.nack` returns, choose `all` or `returned` per policy—noting that NACKs **do not progressively increment `delivery-count`**, so do not expect each NACK to increase delay duration.

### 16.2. Delay Formula in 4.3+ Documentation

\[
delay = \min(minDelay \times deliveryCount,\ maxDelay)
\]

With `minDelay=1000ms` and `maxDelay=10000ms`, each increment of the failed count grows the delay to 1s, 2s, 3s... up to the cap. With `basic.nack`, which does not increment failed count, delay tracks the current counter rather than increasing per NACK.

### 16.3. Do Not Set Too Low a Limit Without Backoff

If `limit=3` and the consumer immediately calls `basicReject(tag,true)` in a tight loop, the broker can rush the message into the DLQ before the DB or downstream recovers. Tune **limit + min/max delay + retry age + business deadline** as one coherent policy.

## 17. Java Client Lab: Publishing a Poison Message and Waiting for DLQ

The lab below uses **one source quorum queue**, one **classic durable parking queue**, one direct DLX, and **one small message**. Goals:

1. Publisher publishes and receives a confirm.
2. Manual-ACK consumer receives the delivery and intentionally calls `basicReject(tag,true)`.
3. RabbitMQ tracks failed deliveries and eventually exceeds `x-delivery-limit=3`.
4. The message leaves the source queue and arrives in the DLQ with `x-death.reason=delivery_limit`.
5. Only the **randomly named lab-created resources** are cleaned up after successful observation.

Never run against a production cluster/vhost. Quorum queues are not built for continuous create-delete churn: running once or a few times in a lab is enough; never run a load generator.

### 17.1. Complete Java 11+ Code

Dependency: `com.rabbitmq:amqp-client`. Lab RabbitMQ on `localhost:5672`, credentials via `RABBITMQ_USER`/`RABBITMQ_PASSWORD`. It can run against a single-node lab broker to demonstrate semantics; that **does not demonstrate HA replication**.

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
import java.util.concurrent.atomic.AtomicInteger;

public final class QuorumPoisonDeliveryLimitLab {

    private static final int LIMIT = 3;

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");

        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        String id = UUID.randomUUID().toString().replace("-", "");
        String workQueue = "lab.qq.billing." + id;
        String dlx = "lab.qq.dlx." + id;
        String parking = "lab.qq.parking." + id;

        AtomicInteger consumerCallbacks = new AtomicInteger();
        AtomicBoolean returned = new AtomicBoolean(false);

        try (Connection pubConn =
                 factory.newConnection("qq-limit-publisher");
             Connection conConn =
                 factory.newConnection("qq-limit-consumer");
             Channel pub = pubConn.createChannel();
             Channel con = conConn.createChannel()) {

            // Parking destination: classic durable queue.
            // Must declare destination before source and before publish.
            pub.exchangeDeclare(
                dlx, BuiltinExchangeType.DIRECT, true);
            pub.queueDeclare(
                parking, true, false, false, null);
            pub.queueBind(parking, dlx, "poison");

            Map<String, Object> args = new HashMap<>();
            args.put("x-queue-type", "quorum");
            args.put("x-delivery-limit", LIMIT);
            args.put("x-dead-letter-exchange", dlx);
            args.put("x-dead-letter-routing-key", "poison");

            pub.queueDeclare(
                workQueue, true, false, false, args);

            // Never use global QoS on quorum queues.
            con.basicQos(1);

            con.basicConsume(
                workQueue,
                false, // manual acknowledgements
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope()
                        .getDeliveryTag();

                    Map<String, Object> headers =
                        delivery.getProperties().getHeaders();

                    Object failed = headers == null
                        ? null : headers.get("x-delivery-count");
                    Object acquired = headers == null
                        ? null : headers.get("x-acquired-count");

                    System.out.println(
                        "delivery callback #"
                        + consumerCallbacks.incrementAndGet()
                        + " redelivered="
                        + delivery.getEnvelope().isRedeliver()
                        + " failed=" + failed
                        + " acquired=" + acquired);

                    // Lab poison message demo only:
                    // basic.reject(requeue=true) marks failed delivery
                    // on RabbitMQ 4.3+ quorum queues.
                    con.basicReject(tag, true);
                },
                consumerTag -> System.err.println(
                    "Consumer cancelled: " + consumerTag)
            );

            pub.confirmSelect();
            pub.addReturnListener(ret -> {
                returned.set(true);
                System.err.println(
                    "RETURN: " + ret.getReplyText());
            });

            String eventId = "evt-qq-limit-" + id;
            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .deliveryMode(2)
                    .contentType("text/plain")
                    .build();

            pub.basicPublish(
                "", workQueue, true, props,
                "POISON-DEMO".getBytes(StandardCharsets.UTF_8));

            pub.waitForConfirmsOrDie(10_000L);
            if (returned.get()) {
                throw new IllegalStateException(
                    "Initial publication was not routed");
            }

            // Poll PARKING queue only; leave work queue untouched.
            GetResponse parked = null;
            long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(25);

            while (System.nanoTime() < deadline) {
                parked = pub.basicGet(parking, false);
                if (parked != null) {
                    break;
                }
                Thread.sleep(250L);
            }

            if (parked == null) {
                // Keep lab resources to inspect DLX,
                // effective delivery-limit, and version.
                throw new IllegalStateException(
                    "No parking delivery observed for " + id);
            }

            String parkedId =
                parked.getProps().getMessageId();
            Map<String, Object> parkedHeaders =
                parked.getProps().getHeaders();

            System.out.println(
                "PARKED eventId=" + parkedId);
            System.out.println(
                "x-death=" + (parkedHeaders == null
                    ? null : parkedHeaders.get("x-death")));
            System.out.println(
                "callbacks=" + consumerCallbacks.get());

            pub.basicAck(
                parked.getEnvelope().getDeliveryTag(), false);

            // Clean up only unique lab-created resources.
            pub.queueDelete(workQueue);
            pub.queueDelete(parking);
            pub.exchangeDelete(dlx);

            System.out.println(
                "PASS: poison message reached parking DLQ");
        }
    }
}
~~~

### 17.2. Why Does the Lab Not Assert Exactly 4 Callbacks?

The broker evaluates `delivery-limit` on failed deliveries, yet acquired deliveries, callback scheduling, version behavior, and channel lifecycle can make the application callback count differ from a rigid expectation. The essential outcome is that **an event with the same ID arrives in parking after failed deliveries**, not matching log callbacks against how many times the broker acquired the message.

### 17.3. What to Observe

~~~text
delivery callback #1 redelivered=false failed=null acquired=null
delivery callback #2 redelivered=true  failed=1    acquired=...
delivery callback #3 redelivered=true  failed=2    acquired=...
... (depends on broker/version)
PARKED eventId=evt-qq-limit-...
x-death=[..., reason=delivery_limit, ...]
PASS: poison message reached parking DLQ
~~~

This is an **illustrative log**, not a byte-for-byte contract. Not all headers appear or format identically across all versions. On a 4.2 broker, NACK/REJECT counter semantics differ, though the final arrival in the DLQ can still be verified.

### 17.4. Meaning of Publisher Confirm in the Lab

Publisher confirm verifies that the initial publication was accepted by the broker under AMQP confirm semantics. **It is not a confirm of dead-letter transfer**; if the source uses at-most-once DLX and the destination fails, the message may never reach parking even though the initial publish confirmed. Treat a lab timeout as a signal to investigate rather than immediately deleting queues before understanding what happened.

## 18. Comparison Lab: `basic.nack` vs. `basic.reject` on RabbitMQ 4.3+

In an **isolated lab environment**, create two distinct quorum queues, each with a low delivery limit and one poison message.

| Scenario | Consumer Action | Expected on RabbitMQ 4.3+ |
| --- | --- | --- |
| A — marked failed | Bounded `basicReject(tag,true)` | Failed count increases; message hits limit and enters DLQ if properly routed |
| B — returned only | `basicNack(tag,false,true)` capped by app turn limit | Acquired count increases, failed count does not increase from NACK; **will not hit limit from NACKs alone** |

### 18.1. Do Not Create an Infinite NACK Loop

When testing scenario B, enforce a **hard cap** in code:

~~~java
int call = nackCallbacks.incrementAndGet();
if (call <= 3) {
    // LAB: demonstrate 3 returns not counting toward failed count.
    channel.basicNack(tag, false, true);
} else {
    // Stop test cleanly under control.
    channel.basicAck(tag, false);
}
~~~

This final ACK is an **intentional test termination action**, never to be used to discard poison messages in production. Afterward, no message remains to loop endlessly past the delivery limit.

### 18.2. Key Takeaways

- `basic.nack` and `basic.reject` **are no longer equivalent for `delivery-limit`** since RabbitMQ 4.3.
- `x-acquired-count` can increment even without any increment to failed-delivery count.
- `x-delivery-count` is neither logical business attempts nor total callback count.
- Always know the broker version **before** claiming a poison budget works.

## 19. Spring AMQP: Declaring Quorum Queues and Parking/DLQ

Spring AMQP provides `QueueBuilder.quorum()` and `QueueBuilder.deliveryLimit(int)`. With `spring-boot-starter-amqp`, a lab topology can include a quorum work queue, a direct DLX, and a classic durable parking queue.

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuorumPoisonTopology {
    @Bean
    DirectExchange billingPoisonDlx() {
        return new DirectExchange(
            "lab.spring.billing.poison.dlx", true, false);
    }

    @Bean
    Queue billingQuorumWork() {
        return QueueBuilder.durable("lab.spring.billing.qq")
            .quorum()
            .deliveryLimit(5)
            .deadLetterExchange("lab.spring.billing.poison.dlx")
            .deadLetterRoutingKey("poison")
            .build();
    }

    @Bean
    Queue billingParkingQueue() {
        return QueueBuilder.durable(
            "lab.spring.billing.parking").build();
    }

    @Bean
    Binding poisonBinding(
            Queue billingParkingQueue,
            DirectExchange billingPoisonDlx) {
        return BindingBuilder.bind(billingParkingQueue)
            .to(billingPoisonDlx)
            .with("poison");
    }
}
~~~

### 19.1. Important Notes

- `quorum()` sets queue argument `x-queue-type=quorum`. Queue type **cannot** be changed by policy after creation.
- `deliveryLimit(5)` sets queue argument `x-delivery-limit=5`, meaningful only for quorum queues.
- `deadLetterExchange()` and `deadLetterRoutingKey()` add **routing config** without creating the destination. This example declares the DLX and binding explicitly.
- `RabbitAdmin` may auto-declare beans on app connect/reconnect. If a queue of the same name already exists with different type/arguments, `PRECONDITION_FAILED` can occur.
- Production typically prefers **policies** for limits/DLX that change at runtime. Avoid mixing hardcoded x-arguments with conflicting policy values.
- A classic DLQ in this demo is not mandatory; production can use a quorum queue or stream as the destination if retention/HA requires it.

**Never delete a production quorum queue with a backlog just to alter a delivery limit value.** Perform a policy canary, migration, and reconciliation if legacy topology is incompatible.

## 20. Spring AMQP: Manual ACK Listener and Explicit Failed Delivery

Spring Boot lab configuration:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: change-in-lab
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 1
        concurrency: 1
        max-concurrency: 1
~~~

These credentials are for the lab only; production uses secrets/TLS and least-privilege vhost permissions.

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingQuorumConsumer {
    private final BillingProcessor processor;

    public BillingQuorumConsumer(BillingProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        queues = "lab.spring.billing.qq",
        ackMode = "MANUAL",
        concurrency = "1"
    )
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties()
            .getDeliveryTag();
        String eventId = message.getMessageProperties()
            .getMessageId();
        Object failedCount = message.getMessageProperties()
            .getHeaders().get("x-delivery-count");

        System.out.println(
            "eventId=" + eventId
            + " failedCount=" + failedCount);

        try {
            // Processor must maintain DB transaction/inbox.
            processor.applyOnce(eventId, message.getBody());
        } catch (TemporaryBusinessException temporary) {
            // RabbitMQ 4.3+ marks failed delivery.
            // Combine with delayed retry to avoid hot loop.
            channel.basicReject(tag, true);
            return;
        } catch (PermanentBusinessException permanent) {
            // No need to wait for broker delivery-limit:
            // reject without requeue -> DLX, or drop if no DLX.
            channel.basicReject(tag, false);
            return;
        }

        // ACK after business transaction commits.
        channel.basicAck(tag, false);
    }

    public interface BillingProcessor {
        void applyOnce(String eventId, byte[] body);
    }

    public static class TemporaryBusinessException
            extends RuntimeException {
        public TemporaryBusinessException(String reason) {
            super(reason);
        }
    }

    public static class PermanentBusinessException
            extends RuntimeException {
        public PermanentBusinessException(String reason) {
            super(reason);
        }
    }
}
~~~

This is an **integration pattern** requiring an application-provided `BillingProcessor` bean. With manual ACK, any exception outside the two caught branches needs a proper error handler/container recovery strategy; do not leave messages unacked indefinitely or auto-ACK before commit.

### 20.1. Why Choose `basicReject(tag,true)` in This Example?

In RabbitMQ 4.3+, broker rules state `basic.reject` increments the failed count whereas `basic.nack` does not. When relying on broker `delivery-limit`, using the explicit AMQP method avoids depending on Spring listener error-handler version nuances and settings.

### 20.2. Where Should Permanent Errors Go?

Invalid schemas, signatures, or business rule violations usually should not be retried 5 or 20 times. `basicReject(tag,false)` dead-letters immediately if the source has a DLX; `x-death.reason` is typically `rejected` rather than `delivery_limit`. The parking destination should distinguish both reasons to aid investigation.

## 21. Spring Retries and Broker Attempts Are Not the Same Counter

Spring can retry inside the **client process** before the broker receives a single negative acknowledgement. Consequently:

- One broker delivery can trigger **multiple business method invocations** via a Spring Retry interceptor.
- `defaultRequeueRejected=true` can cause unhandled exceptions to requeue.
- Some `ConditionalRejectingErrorHandler` configurations treat conversion exceptions as fatal and reject without requeue.
- Manual ACK gives delivery settlement responsibility to application code; the container may exhibit specific behaviors if exceptions escape.
- Spring AMQP versions differ in whether they issue individual reject/nack or cumulative nack calls.

### 21.1. Verify Behavior Rather Than Guessing from Exception Names

1. Record the RabbitMQ version and Spring AMQP version.
2. Check the listener ACK mode (`AUTO`/`MANUAL`/`NONE`).
3. Inspect the actual retry interceptor, error handler, and container configuration.
4. Send a failing event in a lab vhost and log headers plus the AMQP settlement method used.
5. Watch broker `x-delivery-count`, `x-acquired-count`, and the DLQ.
6. Confirm whether the message reached the DLQ via `delivery_limit` or `rejected`.

Read Spring AMQP's *Broker Delivery Limits* documentation alongside RabbitMQ 4.3 docs: **the broker owns the final counting rules**. Never equate three Java handler retries with `x-delivery-count=3`.

### 21.2. `defaultRequeueRejected=false` Changes Semantics

Setting this to `false` typically makes listener exceptions reject without requeue (or equivalent handling) instead of redelivering until the broker limit is exceeded. It can move messages to the DLQ **immediately**—or **drop** them if no DLX exists. Use it when error/retention policy calls for it, not just as a throughput trick.

### 21.3. AutoACK Does Not Solve Poison Messages

Under AMQP `autoAck=true`, the broker removes the message as soon as it is dispatched, before the business handler finishes. A subsequent consumer crash can **lose the event**. Spring `AcknowledgeMode.AUTO` normally ACKs after listener success, which differs from broker `autoAck`. Never confuse these two semantics during design.

## 22. Idempotency: Broker Delivery Limit Does Not Stop Logical Duplicates

Suppose event `evt-payment-78` is published twice due to a publisher timeout:

~~~text
Publication M1: eventId=evt-payment-78
  Failed deliveries exceed limit, sent to DLQ.

Publication M2: eventId=evt-payment-78
  Broker treats it as a new message with its own delivery count.

If M2 is processed by a consumer:
  business side effect can repeat without an inbox/idempotency check.
~~~

The broker limit operates on **a specific message in a quorum queue**, not across every publication sharing a logical event ID.

### 22.1. Durable Inbox and Attempt State

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE event_processing_state (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    business_attempts INTEGER NOT NULL,
    status VARCHAR(32) NOT NULL,
    next_attempt_at TIMESTAMP NULL,
    updated_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

These tables are **suggested schemas**. Handlers must rely on transaction isolation/unique constraints and locking when two consumers race on the same event ID, not unsynchronized `SELECT` followed by `INSERT`. External payment APIs require third-party idempotency keys, operation status checks, and reconciliation.

### 22.2. Why Can Broker Counters Be High While Business Attempts Equal Zero?

If a connection drops before the callback ever receives the message, the broker can still count a failed delivery. Conversely, Spring Retry may invoke business logic three times within one broker delivery. Thus a **business attempt counter** must be defined and persisted separately within the business transaction.

## 23. Publisher Confirms, Consumer ACK, and DLQ Transfer Are Distinct Milestones

~~~mermaid
sequenceDiagram
    participant P as Outbox publisher
    participant Q as Source quorum queue
    participant C as Billing consumer
    participant DB as Inbox + business DB
    participant D as Dead-letter queue
    P->>Q: Publish evt-42
    Q-->>P: Publisher confirm ACK
    Q-->>C: Deliver evt-42
    C->>Q: basic.reject(requeue=true)
    Note over Q: Failed count increases
    Q-->>C: Redeliver if under limit
    C->>Q: basic.reject(requeue=true)
    Note over Q: Limit reached
    Q->>D: Dead-letter via DLX
    Note over D: Parking/reconciliation
~~~

| Milestone | What Is Confirmed | What Must NOT Be Inferred |
| --- | --- | --- |
| Publisher confirm ACK | Broker accepted responsibility for publication | Business processing succeeded |
| Consumer `basicAck` | Delivery settled | No other logical duplicate exists |
| Consumer `basicReject(true)` | Failed + return (4.3+) | Broker moved it straight to DLQ |
| `delivery-limit` exceeded | Source drops or DLXs per configuration | DLX target safely received it under at-most-once |
| Quorum at-least-once DLX target confirm | Destination confirmed per internal protocol | Destination cannot receive duplicates |
| Inbox/DB commit | Business effect durably persisted in transaction | External API side effects happened atomically inside DB |

Never mark business status as `SUCCEEDED` just because queue Ready dropped. A **dropped** message due to a missing DLX also reduces Ready, yet the event may be lost.

## 24. DLQ/Parking: What to Store and How to Replay

The parking queue holds messages removed from the work queue when they exceed the limit. Parking itself **should not have an automatic DLX route back to work**.

Triage process:

1. Check `x-death.reason` and the source queue.
2. Read event ID, schema version, timestamps, and error class from logs/state.
3. Check for consumer crashes, downstream outages, or poison payloads.
4. Reconcile the business database/inbox/outbox before replaying.
5. If payload changes are needed, emit an audited corrected event with clear business identity.
6. Replay **with approval, rate limits, and idempotency**; never dump the whole DLQ at once.
7. Verify final state updates.
8. Enforce DLQ retention/oldest-age SLAs and access controls.

### 24.1. Should You Replay Straight Back to the Same Queue?

If you retry by publishing a new message to the source queue, the new publication's broker delivery count starts fresh. If the root cause remains, it will simply hit the DLQ again. Maintain an **application retry budget and business deadline** spanning across individual publications and queues.

### 24.2. Error Message Security

A DLQ can retain failed payloads containing PII, payment details, credentials, or access tokens. Enforce vhost read/write/configure permissions, TLS, retention, and logging rules. Never expose full message bodies in Prometheus labels or public tickets.

## 25. Monitoring: Detecting Messages Approaching the Limit Before It Is Too Late

Delivery limit is a **last-resort guardrail**, not the sole health metric for consumers. A well-instrumented system alerts when failed deliveries climb abnormally **before** the broker dumps large volumes into the DLQ.

| Suggested Signal / Metric | Meaning | Response |
| --- | --- | --- |
| `consumer_failed_delivery_total` | App-recorded broker-aware failed attempts | Inspect exception categories |
| `consumer_reject_requeue_total` | `basicReject(true)` count | Alert on hot retry loops |
| `consumer_nack_requeue_total` | `basicNack(...,true)` count | In 4.3+ may never hit `delivery-limit` |
| `x_delivery_count_seen` | Counter observed from quorum headers | Spot messages nearing the limit |
| `x_acquired_count_seen` | 4.3+ acquired counter | Assess requeue/return churn |
| `dead_lettered_delivery_limit_total` | Messages DLXed due to `delivery_limit` | Poison rate |
| `dead_lettered_rejected_total` | Rejects without requeue | Permanent errors |
| `parking_queue_ready` | DLQ backlog | Alert per SLO |
| `parking_oldest_age_seconds` | Age of unresolved failures | Prioritize triage |
| `consumer_unacked` / `queue_ready` | Handler pressure and backlog | Tune concurrency/prefetch |
| `publisher_confirm_unknown_total` | Publishers with unknown outcomes | May emit duplicate publishes |
| `quorum_dead_letter_pending` | Unconfirmed at-least-once DLX transfers | Check DLX target/quorum health |
| `broker_memory_used` / `disk_free` | Cluster resource pressure | Add capacity or shed load |
| `business_attempts_total` | Attempts in durable app state | Measure business policy |

Metric names **are suggestions**; RabbitMQ does not necessarily expose all of them under those exact names. Combine Management API, RabbitMQ Prometheus Plugin, app metrics, and tracing. Never put `eventId` in Prometheus labels due to high cardinality.

### 25.1. Structured Logging

~~~text
service=billing
eventId=evt-1001
queue=lab.spring.billing.qq
consumerTag=amq.ctag-123
deliveryTag=12
redelivered=true
xAcquiredCount=7
xDeliveryCount=3
businessAttempt=2
errorCategory=TRANSIENT_DB
action=REJECT_REQUEUE
rabbitmqVersion=4.3.x
~~~

Logs should retain timezone-aware timestamps, trace IDs, and ACK/reject outcomes. `deliveryTag` is channel-local, not a global event key.

### 25.2. Never Equate “Ready Decreased” with “Bug Fixed”

Ready can decrease because:

- Consumers ACKed successfully.
- Messages exceeded the limit and moved to DLQ.
- Messages were dropped due to a missing DLX.
- TTL expired or a queue limit triggered.
- Consumers prefetched messages from Ready into Unacked.

Always separate **business success** throughput from **dead-letter/drop** throughput.

## 26. Management UI and CLI: Checking Effective Configuration

In a lab RabbitMQ Management Plugin (typically `http://localhost:15672`):

1. Select the right **virtual host** and queue.
2. Verify the queue type is actually **quorum** rather than assuming from a `.qq` suffix.
3. Inspect arguments/policies: `delivery-limit` or `x-delivery-limit`, DLX, routing key, and dead-letter strategy.
4. Check Ready, Unacked, consumer count, and delivery/redelivery rates.
5. Inspect the target DLX exchange and its binding to parking.
6. Verify `x-death.reason=delivery_limit` on DLQ messages.
7. If using at-least-once, check pending dead letters on the source and target quorum availability.
8. Confirm the broker version: RabbitMQ 4.2 vs. 4.3 changes the behavior of `basic.nack`.

Unix/Linux/Docker Compose CLI when the service is named `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmq-diagnostics status
docker compose exec rabbitmq rabbitmq-diagnostics -q alarms
docker compose exec rabbitmq rabbitmqctl list_queues name type policy arguments consumers messages_ready messages_unacknowledged
docker compose exec rabbitmq rabbitmqctl list_policies
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmqctl list_exchanges name type durable
~~~

CLI columns/formatting vary by RabbitMQ version. If a field is reported invalid, run `rabbitmqctl list_queues --help` or check docs for your version. Specify `-p <vhost>` when needed. Do not confuse container shell access with application credentials.

### 26.1. Inspecting DLX Strategy

For quorum at-least-once DLX, verify **both** `dead-letter-strategy=at-least-once` and `overflow=reject-publish`. If overflow reverts to `drop-head`, RabbitMQ cannot uphold the intended at-least-once guarantee. Inspect effective runtime configuration, not only Helm/chart YAML sources.

### 26.2. Verify Routing Before Tuning the Limit

Confirm the DLQ exists, bindings match, and the broker has permission to route through the DLX. Lowering `delivery-limit` in production while DLX routing is broken can silently drop a wave of messages from the source **with no safe recovery path**.

## 27. Runbook: When the DLQ Suddenly Spikes with `delivery_limit`

### Step 1 — Classify the Incident

Did newly deployed consumer code crash? Did a payload schema change? Is there a DB outage or cluster network partition? Inspect stack traces and error categories rather than concluding all DLQ messages are “poison.”

### Step 2 — Confirm Effective Version and Policy

Record RabbitMQ version/queue type, effective `delivery-limit`, `dead-letter-strategy`, `overflow`, prefetch, and Spring/client versions. Check whether the system recently upgraded from 4.2 to 4.3 or switched negative acknowledgement methods.

### Step 3 — Protect Data

Verify the DLQ is durable and the target is healthy. If the source uses at-least-once DLX, do not switch to at-most-once to “free disk quickly” while dead letters remain unconfirmed.

### Step 4 — Shed Load Safely

Rate-limit publisher/outbox dispatch, temporarily lower concurrency, or engage a circuit breaker. Never enable unbounded `basicNack(true)` just to mask messages entering the DLQ.

### Step 5 — Distinguish Poison Messages from Mass Crashes

High prefetch combined with application crashes can push many healthy unacked deliveries up in failed count together. Check `last event before crash`, CPU/memory, uncaught exceptions, and downstream health before labeling whole batches malformed.

### Step 6 — Fix the Root Cause

Patch validation handlers, schema mapping, database connectivity, resource bottlenecks, or client error handling. Canary-deploy with DLQ monitoring and measure success rate.

### Step 7 — Controlled Message Recovery

Reconcile business state/inbox; replay in bounded batches with stable event IDs, idempotency, and rate limits. For payments/ledgers, require business approval per procedure.

### Step 8 — Post-Recovery Monitoring

Verify DLQ oldest age shrinks, success rate recovers, failed delivery counts stabilize, quorum health is green, publisher confirm p99 normalizes, and no retry storm occurs.

### Step 9 — Postmortem

Document why the delivery limit triggered, how many messages were DLQed or dropped, whether any data could be lost in the DLX hop, the root cause, and follow-up tests/alerts.

## 28. Lab A: Low Limit and Poison Message Entering DLQ

**Prerequisites:** RabbitMQ 4.3+ on a disposable lab broker/vhost. Publish only **one message**; do not run a load generator.

1. Run `QuorumPoisonDeliveryLimitLab` from section 17.
2. Verify the source queue actually has `x-queue-type=quorum`.
3. Confirm `x-delivery-limit=3` and effective DLX/binding to parking.
4. Consumer uses manual ACK and `basicReject(tag,true)`.
5. Observe `x-delivery-count` and `x-acquired-count` headers across redeliveries.
6. Once the limit is exceeded, the message stops being delivered to the source consumer.
7. Verify the parked message carries `x-death.reason=delivery_limit`.
8. Verify the message ID stayed intact and the source queue still exists.
9. Delete **only the lab's UUID-scoped resources** after confirming PASS.

### 28.1. Result Sheet

| Observation | Value |
| --- | --- |
| Broker version | … |
| Queue type | … |
| Effective `delivery-limit` | … |
| Observed Java callbacks | … |
| Final `x-delivery-count` before DLQ | … |
| Final `x-acquired-count` before DLQ | … |
| DLQ received `eventId` | … |
| `x-death.reason` | … |
| DLX strategy | … |
| No remaining consumer loop after terminal state? | … |

**Important:** never assume callbacks must equal `limit + 1`. Headers and broker termination behavior are the primary evidence.

## 29. Lab B: NACK vs. REJECT Differences on RabbitMQ 4.3+

Create two **separate** quorum queues with a low delivery limit and corresponding DLQ routes.

### Test 1 — `basicReject(tag,true)`

Consumer handles a poison message and rejects with `requeue=true` on each delivery. Expect the failed count to increase and the broker to dead-letter once the limit is reached.

### Test 2 — `basicNack(tag,false,true)`

Consumer calls `NACK(true)` **at most three times**, then ends the lab intentionally with an ACK rather than waiting for the broker to stop it. Expect acquired count to rise while failed count **does not increase from the NACK itself**.

| Aspect | REJECT true | NACK true |
| --- | --- | --- |
| Message can redeliver | Yes | Yes |
| 4.3+ `delivery-count` | Increases | Does not increase from NACK |
| Can reach limit on its own | Yes | Not from NACK alone |
| Hot-loop risk | Yes without delay | Yes without delay |
| Demo termination | DLQ via limit | App ACK to halt test |

If running RabbitMQ 4.2, do **not** apply the expectation that NACK leaves the failed count unchanged.

## 30. Lab C: Crash Under High Prefetch

On a **cluster/quorum lab** with a few small messages:

1. Create a quorum queue with a low limit and valid DLX.
2. Subscribe a consumer with `prefetch=5` and manual ACK.
3. Let the broker dispatch 5 deliveries without ACKing them.
4. Intentionally close **only the lab connection**; never kill a production node.
5. Restart the consumer and inspect redelivery/acquired/failed headers per version.
6. Repeat with a **strict hard cap** and observe whether healthy messages also approach the limit.
7. Switch to `prefetch=1` and compare how many deliveries are affected by connection loss.
8. Inspect the DLQ if populated; do not purge backlogs just to “reset the test.”

Key takeaway: delivery limits protect the broker, yet **can pull healthy unacked messages from a crashed batch along with bad ones**, so you cannot blame every payload solely from the counter.

## 31. Lab D: DLX Destination Unavailable and Recovery

Run only in a disposable environment where you control the target:

1. Create a source quorum queue and target parking queue with at-least-once DLX properly configured.
2. Publish one poison message and trigger failed deliveries up to the limit.
3. Temporarily make the target **unable to accept messages** in the lab (e.g., removing the lab binding cleanly or simulating target unavailability).
4. Observe the source retaining unconfirmed dead letters, unconfirmed target state, disk usage, and broker logs.
5. Restore the binding/target and wait for the internal republish to confirm.
6. Check that the target may receive duplicates; verify `eventId`/idempotency.
7. Do not switch strategy to at-most-once while transfers are pending.
8. Clean up only lab resources after reconciliation.

Never try to actually fill disk or break quorum majority on a shared cluster. Temporarily removing a binding can affect other events unless completely isolated by prefix or vhost.

## 32. Test Matrix When Upgrading RabbitMQ

| Scenario | 3.13 | 4.0–4.2 | 4.3+ |
| --- | --- | --- | --- |
| Default quorum `delivery-limit` | Unlimited under legacy default | **20** | **20** |
| `basicNack(requeue=true)` and limit | Depends on legacy config | Counts return/requeue toward limit | **Does not increment `delivery-count`** |
| `basicReject(requeue=true)` | Can be limited if configured | Can count toward limit | **Increments failed count** |
| `x-acquired-count` | Pre-4.3 semantics | Pre-4.3 semantics | Separate header from `x-delivery-count` |
| Native quorum delayed retry | Not supported as in 4.3 | Not supported as in 4.3 | Supported via `delayed-retry-type` policy |
| Missing DLX when limit exceeded | Drop risk if limit active | Drop | Drop |
| Valid DLX configured | Routes to DLQ per strategy | Routes to DLQ per strategy | Routes to DLQ per strategy |

### 32.1. Migration Checklist: 4.2 → 4.3

- Determine whether consumer code uses `basic.nack` or `basic.reject` when business handlers fail.
- Check Spring AMQP version, ACK mode, error handlers, and retry interceptors.
- Measure `x-acquired-count` and `x-delivery-count` on a 4.3 test broker.
- Create a poison event fixture and verify terminal DLQ arrival under the effective limit.
- Add delayed retry if returns could trigger a hot loop.
- Consider separating “not ready to accept work” from “attempted and failed.”
- Ensure DLQ/parking never routes automatically back to source.
- Verify dashboards/alerts do not conflate the two counters.
- Canary roll out with a rollback plan if DLQ rates or latency shift.

## 33. Symptom-Based Troubleshooting

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| 4.3 consumer NACKs endlessly, never hits DLQ | `basic.nack` does not increment failed count | AMQP method, `x-delivery-count` |
| Messages hit DLQ too quickly after deploy | Lower new limit or repeated client crashes | Policy history, crash logs |
| DLQ reason `rejected` instead of `delivery_limit` | Consumer called `basicReject(false)` | Source listener/error handler |
| DLQ reason `expired` | Message TTL expired, not limit | Queue message TTL, age |
| Source Ready drops yet parking stays empty | Missing DLX, unroutable, or dropped | Effective DLX/binding |
| At-least-once DLX source pending grows | Target unavailable / no quorum / missing binding | DLX worker, target health |
| Quorum queue blocks publishes while DLX pending | Source still counts unconfirmed dead letters toward limits | Disk/overflow/max-length |
| Whole batch of healthy messages lands in DLQ | High prefetch plus repeated consumer crashes | Unacked count, crash root cause |
| `x-delivery-count` absent on initial delivery | Header need not appear initially | Handle `null` safely |
| `x-acquired-count` high while failed count stays low | NACK returns or other non-failure acquisitions | Compare both counters |
| Spring retries repeatedly yet broker counter never rises | In-process Spring Retry or NACK return | Interceptor, AMQP frames |
| Event processed twice even after hitting limit earlier | New publication with same business ID | Inbox/`eventId` |
| DLQ fills up with nobody handling it | Missing retention/owner/runbook | DLQ age/alerts |
| Lowering limit has no effect | Queue arg precedence / policy scope | Effective arguments/policy |
| App queue redeclaration fails with `PRECONDITION_FAILED` | Changed queue type or x-arguments | Migrate properly |
| Consumer ACK fails with unknown delivery tag | Wrong channel / double ACK | Delivery-tag scope |
| Broker memory/disk alarm fires during poison spike | Retry storm, DLQ retention | Capacity, backpressure |

### 33.1. Procedure for Diagnosing a Specific Event

1. Locate `eventId` and producer publish attempts/confirm outcomes.
2. Identify the source quorum queue and broker version.
3. Inspect consumer callbacks, ACK/REJECT/NACK calls, and exception categories.
4. Check which events incremented counter headers.
5. Verify effective `delivery-limit` and policy history.
6. Inspect DLX target, delivery strategy, and `x-death.reason`.
7. Reconcile inbox/business DB rather than replaying based solely on redelivery counts.
8. Record final action: business ACK, parking, replay, or missing-message investigation.

## 34. Anti-Patterns to Avoid

| Anti-Pattern | Why It Is Dangerous |
| --- | --- |
| Setting `delivery-limit=-1` to stop DLQ growth | Poison loops can run forever |
| Using `basicNack(true)` on 4.3+ expecting auto-limit DLQ | NACK does not increment failed counter |
| Raising limit to 1000 to mask a schema bug | Adds load without fixing root cause |
| Leaving DLX unconfigured | Messages exceeding limit are dropped |
| Assuming “having a DLX” means at-least-once | Default has a transfer failure window |
| Switching at-least-once to at-most-once when target fails | Can discard pending dead letters |
| Marking business success when queue Ready drops | Messages may have been DLQed or dropped |
| ACKing before business commit | Can lose work on crash |
| Skipping inbox/`eventId` | Producer retries and redeliveries can double-process |
| High prefetch with unobserved crash loops | Healthy messages can also march toward the limit |
| Blindly replaying entire DLQ after an outage | Retry storm and duplicate business effects |
| Using `redelivered` alone as a retry counter | Boolean holds no attempt count |
| Mixing Spring Retry and broker limit as one counter | Wrong semantics |
| Trying to convert classic queue to quorum via policy | Queue type must be set at declaration |
| Hardcoding limit/DLX in app conflicting with policies | Effective configuration becomes hard to reason about |
| No owner/retention on parking | Errors pile up and vanish at retention expiry |
| Making exact callback counts part of the limit contract | Acquisitions/crashes/versions cause variance |
| Running crash/disk-full tests in production | Can destabilize the entire cluster |

## 35. Review Questions

1. What is a poison message, and why does it cause trouble for quorum queues?
2. Which layer of the system does a quorum delivery limit protect?
3. How does RabbitMQ 3.13 differ from RabbitMQ 4.0 regarding default limits?
4. What is the default limit since RabbitMQ 4.0?
5. Which two counters did RabbitMQ 4.3 separate?
6. When does `x-acquired-count` increment, and does it prove a callback saw the message?
7. What does `x-delivery-count` represent?
8. How does `basicNack(requeue=true)` affect delivery count in RabbitMQ 4.3?
9. How does `basicReject(requeue=true)` differ from NACK?
10. Does `basicReject(requeue=false)` wait for `delivery-limit` before dead-lettering?
11. How does a client crash with an unacked message affect the failed counter in 4.3?
12. Does a consumer ack timeout always count as a failed delivery?
13. Why can high prefetch cause multiple healthy messages to enter the DLQ together?
14. When the limit is exceeded and no DLX is configured, what does the broker do?
15. How does `x-death.reason=delivery_limit` differ from `rejected`?
16. Why is `x-death.count` not the total failed delivery count?
17. How does the `delivery-limit` policy key differ from the `x-delivery-limit` queue argument?
18. Why can't you change an existing queue's `x-queue-type` via policy?
19. What risks come with an infinite delivery limit (`-1`)?
20. Why doesn't `delivery-limit` provide exponential backoff on its own?
21. Which RabbitMQ version added native quorum delayed retry?
22. How do `delayed-retry-type=all`, `failed`, and `returned` differ?
23. Which overflow strategy is required by quorum at-least-once DLX?
24. Why can at-least-once DLX still create duplicates at the target?
25. When the target fails to confirm a dead letter, does the source keep the message?
26. Why shouldn't you blindly switch dead-letter strategy when the target is unavailable?
27. Which queue type is Spring `QueueBuilder.deliveryLimit()` meant for?
28. Are Spring retry interceptor attempts and broker failed counts always equal?
29. What problem do business event IDs and an inbox solve that `delivery-limit` does not?
30. Why shouldn't you ACK before DB commit?
31. Does exceeding `delivery-limit` mean the business operation failed permanently?
32. What must you verify before replaying a parked message?
33. Which signals warn of a poison-message storm?
34. When upgrading from 4.2 to 4.3, which NACK scenario must be tested?
35. How can you prove the system never silently drops messages when limits are exceeded?

## 36. Production Checklist

- [ ] Identify exact RabbitMQ version; distinguish 3.13, 4.0–4.2, and 4.3+.
- [ ] Confirm queue is truly `quorum`, durable, and has an owner.
- [ ] Size `delivery-limit` against retry budget, business deadline, and downstream MTTR.
- [ ] Never disable the limit (`-1`) unless justified by a thoroughly evaluated compatibility need.
- [ ] Configure a DLX, DLQ, or stream target to avoid drops when limits are exceeded.
- [ ] Verify DLX exchange, routing key, bindings, and vhost permissions.
- [ ] Understand that default DLX transfer strategy is `at-most-once`.
- [ ] Where at-least-once is required, configure `dead-letter-strategy=at-least-once` and `overflow=reject-publish`.
- [ ] Monitor pending source dead letters, target quorum health, and DLQ oldest age.
- [ ] Never switch strategy while unconfirmed dead letters remain pending without assessing loss.
- [ ] Classify transient/permanent/UNKNOWN errors and issue rejects accordingly.
- [ ] On RabbitMQ 4.3+, do not rely on `basic.nack` to increment the failed delivery count.
- [ ] Add delayed retry/backoff and rate limiting to prevent hot loops.
- [ ] Test Spring AMQP manual ACK, error handlers, and retry interceptors against the target version.
- [ ] Maintain inbox/event ID/idempotency and ACK only after business commit.
- [ ] Use a transactional outbox for producer-committed events.
- [ ] Persist durable attempt state if business retry budgets span multiple publications.
- [ ] Bound prefetch/concurrency to processing cost and batch-crash blast radius.
- [ ] Emit metrics for acquired/failed counts, redeliveries, rejections, and dead-letter reasons.
- [ ] Alert on DLQ growth, oldest age, disk/memory alarms, and pending source dead letters.
- [ ] Assign ownership, retention, access controls, and a replay workflow to parking.
- [ ] Gate replays with approval, throttling, idempotency, reconciliation, and audit logs.
- [ ] Never log secrets or PII in headers or metrics.
- [ ] Prepare canary, migration, and rollback plans for `delivery-limit` and dead-letter policies.
- [ ] Run a low-limit `basic.reject(true)` lab verifying DLQ arrival.
- [ ] Run a bounded NACK vs. REJECT comparison lab on 4.3.
- [ ] Test consumer crashes with unacked batches in a disposable environment.
- [ ] Test unavailable DLX destinations and recovery in an isolated lab.
- [ ] Never run fault-injection or full-disk tests in production.
- [ ] Reconcile publisher confirms, consumer ACKs, and business transactions independently.

## 37. Summary and References

**Quorum queue delivery limits** act as a safeguard against messages failing too many times. Starting in RabbitMQ 4.0, the default limit is 20; starting in RabbitMQ 4.3, the limit tracks **failed `delivery-count`** separately from `acquired-count`.

Essential conclusions:

1. **`basic.reject(requeue=true)` increments the failed count in 4.3+**, whereas `basic.nack(requeue=true)` does not; never rely on endless NACKs expecting the broker to dead-letter automatically.
2. When the limit is exceeded, messages are **dropped** without a DLX, or **dead-lettered** per effective topology. Create the DLQ/parking destination before enabling limits.
3. `x-death.reason=delivery_limit` aids triage, though `x-death.count` replaces neither the broker failed count nor business attempt state.
4. High prefetch combined with consumer crashes can push multiple unacked messages toward the limit even when their payloads are valid.
5. **Delayed retry/backoff** curbs retry storms; `delivery-limit` is only a termination threshold, not a delay mechanism.
6. **Quorum at-least-once DLX** strengthens queue-to-queue transfer reliability, at the cost of holding pending items at the source and potentially introducing duplicates at the target.
7. Spring error handling and retry attempts must be verified at the AMQP settlement layer and against the broker version, never inferred solely from method invocation counts.
8. **Outbox, inbox, event IDs, idempotency, and reconciliation** remain essential for end-to-end business reliability.

A well-operated system knows not only **when to stop redelivering a poison message**, but also **where the message is held, who owns follow-up remediation, and how to recover without losing or duplicating business effects**.

### Official References

- [RabbitMQ — Quorum Queues: Poison Message Handling and Delivery Limit](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Quorum Queues 4.2 (for legacy behavior comparison)](https://www.rabbitmq.com/docs/4.2/quorum-queues)
- [RabbitMQ — 4.3 Release Highlights: Unlimited Returns](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release)
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Monitoring and Health Checks](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms)
- [Spring AMQP — Broker Delivery Limits and Error Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — QueueBuilder API](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/core/QueueBuilder.html)
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Message Listener Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html)
