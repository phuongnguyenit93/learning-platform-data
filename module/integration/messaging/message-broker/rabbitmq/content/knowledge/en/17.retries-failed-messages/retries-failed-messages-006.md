# Why Continuous Requeuing Causes Hot Loops and Wastes Resources

Imagine a consumer receiving an `OrderCreated` message and calling the Billing service while Billing is returning HTTP 503. The consumer catches the error and calls `basic.nack(deliveryTag, false, true)` thinking "RabbitMQ will retry later." In AMQP 0-9-1, `requeue=true` **does not ask RabbitMQ to wait for any duration**: the message is placed back into the queue and can be redelivered almost immediately. If the error persists, that exact message can be processed, fail, and be requeued hundreds or thousands of times in a brief span.

That is a **hot requeue loop**: the broker and consumer endlessly repeat the exact same work with zero chance of success, wasting CPU, network, database connections, threads, logs, and capacity for valid messages. Queue depth may even look very low, making the incident hard to spot if operators watch only waiting message counts.

This lesson belongs to the **Retries and Failed Messages** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: building asynchronous systems with RabbitMQ, exchanges, queues, bindings, Java Client or Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, flow control, security, and cluster operations. The focus here is **why you should not retry via infinite immediate requeuing**, how to identify which errors merit retrying, and how to move to **delayed, bounded, safely recoverable, and observable retries**.

## 1. Learning Objectives

After this lesson, you can:

1. Explain `basic.reject`/`basic.nack` semantics with `requeue=true` versus `requeue=false`.
2. Describe the `deliver → fail → requeue → redeliver` loop and why it can happen nearly instantaneously.
3. Distinguish **redelivery from NACK**, **consumer crash/connection close**, **publisher retries creating new messages**, and **dead-letter/retry queues**.
4. Analyze the impact on broker CPU, network, I/O, consumer prefetch, downstream services, log volume, fairness, and business SLOs.
5. Classify **transient**, **permanent**, **unknown outcome**, and **poison message** errors before deciding to retry.
6. Design retries with **backoff/jitter, max attempts, DLX/TTL delays, or durable schedulers** without spinning a hot loop in the source queue.
7. Apply Java Client and Spring AMQP while avoiding common ACK mode and exception-handling traps.
8. Understand quorum queue delivery limits, `x-death`, and factors that make misconfigured DLXs unsafe.
9. Measure redelivery ratio/age, hunt down poison messages, and run an operational runbook when queues look empty yet CPU spikes.

## 2. What Does `requeue=true` Actually Mean?

When a consumer using manual acknowledgement receives a delivery, RabbitMQ holds that delivery in an **unacknowledged** state until an ACK/NACK arrives or the connection/channel drops.

| Operation | Effect on Delivery | When Appropriate? |
| --- | --- | --- |
| `basic.ack(tag, false)` | Confirms one delivery; broker can drop delivery responsibility | Business committed durably or duplicate verified |
| `basic.reject(tag, true)` | Rejects one delivery and **requeues** | Need redelivery, but rate must be controlled |
| `basic.nack(tag, false, true)` | Rejects one delivery and **requeues** | Same hot-loop risk as reject-true |
| `basic.nack(tag, true, true)` | NACKs **multiple unacked deliveries** up to that tag and requeues | Very easy to amplify retry storms if misused |
| `basic.reject(tag, false)` | Rejects, **no requeue**; may dead-letter if source queue has DLX | Routing to provisioned retry/DLQ |
| `basic.nack(tag, false, false)` | NACKs one delivery, **no requeue**; may dead-letter | Isolating messages from hot processing loop |
| Channel/connection closes while unacked | Unacked deliveries may be requeued/redelivered by RabbitMQ | Crash recovery; application needs idempotency |

`basic.reject` handles a single delivery. `basic.nack` adds the `multiple` parameter to affect multiple deliveries on the **same channel**. Using `multiple=true` does not mean "NACK a batch and let the broker rest"; it can push **an entire group** of messages back into the queue nearly simultaneously.

### Where Do Requeued Messages Usually Return in the Queue?

RabbitMQ tries to place requeued messages back near their **original position when possible**; when concurrent deliveries/ACKs prevent that, the message may be placed **closer to the head of the queue**. It does not automatically go to the back like a brand-new job, and **there is no mandatory cooldown** between deliveries.

If a consumer still has credit and the message quickly becomes ready, the broker can redeliver it very rapidly, **to the same consumer or another consumer**. Never rely on "another consumer will pick it up and succeed": if the fault is a shared downstream outage or permanently bad payload, every consumer will fail.

```mermaid
flowchart TD
    Q[("jobs.work / ready queue")] -->|"basic.deliver"| C["Consumer A"]
    C --> CALL["Call Billing API"]
    CALL -->|"HTTP 503"| NACK["basic.nack(tag, false, true)"]
    NACK -->|"Requeued almost immediately"| Q
    Q -.->|"May redeliver"| C2["Consumer B"]
    C2 --> CALL2["Billing API still failing"]
    CALL2 --> NACK2["basic.nack(tag, false, true)"]
    NACK2 --> Q
```

**Do not confuse** `requeue=true` with "delayed retry". To wait 10 seconds or 1 minute, build a dedicated delay mechanism or appropriate scheduler. This is an **architectural** decision, not a timer parameter on `basic.nack`.

## 3. Timeline of a Hot Loop

Example of a message `evt-1001` needing to call a payment service returning 503:

```text
10:00:00.000  Consumer receives delivery #1
10:00:00.010  HTTP request fails -> nack(requeue=true)
10:00:00.012  Broker requeues -> redelivers #2
10:00:00.023  HTTP request fails -> nack(requeue=true)
10:00:00.025  Deliver #3
10:00:00.036  HTTP request fails -> nack(requeue=true)
...
10:00:10.000  Many failed attempts, zero events making progress
```

Timestamps are **illustrative**. Real speed depends on network RTT, consumer capacity, prefetch, broker flow control, queue depth, and error handling latency. Yet the essence remains: **if the error condition has not changed, each requeue merely repeats failure and burns resources**.

### Load Amplification Effect

Suppose 100 messages fail deterministically. Each attempt fails in 20 ms and each message continuously redelivers. When enough workers are available, the failed attempt rate can far exceed the original **unique event** rate.

An estimate when multiple independent workers run concurrently:

\[
\text{attemptRate}
\approx
\min\left(
\text{brokerDeliveryCapacity},
\frac{\text{activeWorkers}}{\text{failureRoundTripSeconds}}
\right)
\]

This is an approximation, not a fixed RabbitMQ rate law. If 10 workers fail every ~0.02 seconds, load can approach **500 attempts/second** under favorable loop conditions, even though **zero new business events arrived**.

If each attempt takes ~5 ms of application CPU and writes 2 log lines, 500 attempts/second alone consumes roughly **2.5 CPU-seconds per second** and emits 1,000 log lines/second—excluding broker, TLS, serialization, database, trace exporters, and downstream costs.

**Adding more consumers can worsen the incident:** instead of recovering, the system accelerates calls against an unresponsive dependency, making recovery even harder.

## 4. Why Does Prefetch Not Stop a Hot Loop?

`basic.qos(prefetchCount)` caps how many **unacknowledged** deliveries a consumer may hold. It does not state that a NACKed delivery must wait N seconds before redelivery.

```text
prefetch = 1

Consumer receives M1 -> unacked = 1
Consumer nacks(M1, requeue=true) -> unacked returns to 0
Broker now has credit to deliver M1 -> unacked = 1
Consumer nacks(M1) again -> ...
```

Because each NACK returns credit, `prefetch=1` **can still spin a hot loop**. Larger prefetch lets multiple failing messages cycle simultaneously and generate even heavier load.

| Adjustment | What Improves? | What Remains Unsolved? |
| --- | --- | --- |
| Lower prefetch from 100 to 1 | Caps concurrent in-flight deliveries | Creates zero retry delay |
| Reduce competing consumers | Reduces workers generating load | A poison message can still spin |
| Increase competing consumers | Can raise throughput when downstream is healthy | Can amplify hot loops when downstream fails |
| Add CPU/broker nodes | Temporarily adds capacity | Does not fix deterministic error causes |
| Immediate NACK with `requeue=true` | Retains message while broker lives | Can redeliver almost instantaneously |
| Switch to delayed, budgeted retry | Cuts wasted attempts while error persists | Needs topology, retention, DLX safety, and state tracking |

**Producer publisher confirms** and **consumer prefetch** are also separate mechanisms. Confirms protect initial publishes; prefetch bounds unacked deliveries; neither **automatically provides backoff** for NACKed requeued messages.

## 5. Resources Wasted

| Resource | Hot-Loop Consumption Mechanism | Impact |
| --- | --- | --- |
| **Broker CPU** | Repeated delivery scheduling, requeuing, ACK/NACK handling, metadata | Degrades capacity for other queues |
| **Network/TLS** | Re-sending identical bodies, headers, and protocol frames continuously | Bandwidth spikes while unique events stay flat |
| **Consumer CPU** | Deserialization, validation, exceptions, retries | Burns threads and CPU with zero progress |
| **Database/API connections** | Retrying failing transactions or endpoints | Exhausts connection pools, raises timeouts for healthy traffic |
| **Disk/quorum replication** | Metadata/requeue/delivery accounting per queue type | Increases I/O and replication lag |
| **Logs/tracing/metrics** | Logging identical stack traces and spans per attempt | High log bills, cardinality/retention risk, harder debugging |
| **Memory** | Pending callbacks, exception objects, buffers, unacked messages | GC pressure and OOM risk |
| **Fairness** | Poison messages requeued near queue head | Healthy messages or same partition delayed |
| **Business latency** | Valid work starved of progress | SLO breaches despite low queue depth |

Queue `messages_ready` may read **low or 0 across many observations** because messages flip between ready, unacked, and requeued very quickly. Watch **redelivery rate, NACK/reject rate, attempts per distinct event ID, unacked state, consumer errors, and business completion**, not queue depth alone.

### Head-of-Line Blocking and Ordering

In workloads needing **strict per-key ordering**, a failing V2 constantly requeuing can block V3 on the same queue; moving V2 to a retry queue to wait can let V3 overtake it. Therefore:

- If **ordering is not required**, delayed retry off the work queue is usually appropriate.
- If **per-aggregate ordering is required**, add `aggregateVersion`/sequence gates and pause/reconcile rules so V3 does not commit before V2.
- If **a message fails due to bad schema**, move it to quarantine with an explicit business decision instead of keeping a hot loop stalling an entire partition.

## 6. Classify Errors Before Retrying

Not every exception can be cured by running it again.

| Error Type | Examples | Likelihood Retry Helps | Handling Direction |
| --- | --- | --- | --- |
| **Transient** | HTTP 503, brief DB connection reset, rate limit 429 | Yes, after a pause/state change | Backoff, jitter, max attempts, and circuit breaker |
| **Permanent** | Invalid JSON schema, missing required field, invalid domain invariant | No, with identical payload/code | No hot requeue; quarantine/DLQ and investigate |
| **Authorization/config** | Wrong secret, expired token, missing DB permissions | Potentially after config fix, not next millisecond | Pause lane, alert owner, controlled retry |
| **Unknown outcome** | Payment API timeout after target may have processed | Blind retry can duplicate side effects | Query status, idempotency key/reconciliation |
| **Capacity/backpressure** | Downstream overloaded, connection pool exhausted | Immediate retry makes it worse | Rate limiter, delayed retry, load shedding |
| **Poison message** | Payload deterministically throws in consumer | Not until payload/code is fixed | Bounded attempts, quarantine, controlled replay |
| **Broker/channel failure** | TCP drop, uncertain whether consumer ACK reached broker | Valid redelivery after recovery | Idempotent consumer, never ACK old tags |

For **HTTP 429**, honor `Retry-After` when contract and metadata trust permit; for 503, use exponential backoff/jitter. A "timeout" message is **insufficient** to prove the operation failed; especially for payments/bookings, use **idempotency keys and reconciliation**.

### Signs Requiring Immediate Quarantine

- Message fails mandatory schema parsing.
- Rejected due to invalid signature/authorization.
- Business ID or version conflicts with the source of truth.
- Data passed its **business deadline** and the contract forbids late execution.
- Unrecoverable from current payload, needing repair/replay after investigation.

Quarantine does not mean "delete and forget". Securely persist necessary records with an owner, retention, reason, audit trail, and a replay mechanism that **creates no duplicate side effects**.

## 7. Three Distinct Decisions: ACK, Requeue, or Dead-Letter

```mermaid
flowchart TD
    DELIVER["Message delivery (manual ACK)"] --> VALID{"Schema / business ID valid?"}
    VALID -->|"No"| PARK["Durable quarantine or verified DLQ"]
    VALID -->|"Yes"| DONE{"Event ID already processed?"}
    DONE -->|"Yes"| ACK1["ACK: do not repeat side effect"]
    DONE -->|"No"| PROCESS["Attempt business transaction"]
    PROCESS -->|"Commit succeeded"| ACK2["ACK after commit"]
    PROCESS -->|"Transient error"| BUDGET{"Retry budget left + before deadline?"}
    BUDGET -->|"Yes"| DELAY["Delay / backoff, exit hot loop"]
    BUDGET -->|"No"| PARK
    PROCESS -->|"Outcome unclear"| CHECK["Reconcile + idempotency before retry"]
    CHECK --> BUDGET
    PARK --> ACKP["ACK only after durable storage exists"]
```

This model separates **business decisions** from **how RabbitMQ is configured**:

- If the source queue has a DLX pointing to a retry queue, `basic.nack(tag, false, false)` can trigger moving to retry.
- If the source **lacks a DLX**, NACK without requeue can discard the message: that is not safe retry.
- If routing to a **dedicated quarantine** while the source's static DLX always points to a retry queue, the app needs another strategy: **durably write a record to a quarantine DB then ACK**, or **republish to a parking exchange and ACK source only after verified confirms/returns**. That republish approach carries a duplicate window and requires a stable event ID.
- If the business transaction fails unexpectedly and the error-persistence mechanism is also down, **never ACK just to clear the queue**. Pause/close the lane cleanly, alert, and resume with idempotency.

**No single `basic.nack` button simultaneously delays retries, guarantees destination persistence, and makes domain decisions.** Each layer must be designed and verified individually.

## 8. Three Frequently Confused Loop Types

| Loop | Cause | Symptoms | Mitigation |
| --- | --- | --- | --- |
| **Immediate requeue loop** | `basic.nack(..., requeue=true)` or container requeuing exceptions | Extremely high redelivery rate, queue ready may look low | Delay, bounded attempts, fix exception policy |
| **Dead-letter retry cycle** | Source NACK no-requeue → DLX retry queue → TTL back to source | Traffic pulsing on TTL cadence; `x-death` grows | Backoff, total attempt cap, avoid infinite cycles |
| **Publisher duplicate loop** | Producer misses confirm and continuously retries publish | Multiple message instances with same event ID; `redelivered` may be false | Outbox, confirms/returns, backoff, and dedup |

**The `redelivered=true` flag is not a reliable attempt counter**: it marks redelivery of a specific broker message instance, missing **new** messages published by publisher retries for the same event ID. `x-death` only tracks **dead-letter events**; normal `basic.nack(requeue=true)` **bypasses DLX** and records no new dead-letter history.

## 9. How Do Classic Queues and Quorum Queues React?

### Classic Queue

On classic queues, a message receiving `basic.nack(..., requeue=true)` can continue redelivering depending on lifecycle and policies. **There is no default consumer-requested max retry cap.** Unless developers enforce a retry budget, poison messages can cycle far too long.

### Quorum Queue

Quorum queues provide a **delivery count / delivery limit** mechanism to cap poison messages or messages repeatedly delivered unsuccessfully. Different RabbitMQ versions have different semantics and defaults; on certain 4.x releases, the default delivery limit may be **20**. Once reached, the message may be **dead-lettered if a valid DLX exists**, or **discarded if no dead-letter route exists**.

**Never rely on defaults as a business strategy.** For critical payment events, dropping on delivery limit without DLQ/replay is an incident. Check:

- Is the source queue type truly `quorum`?
- Current `delivery-limit` policy and exact RabbitMQ release.
- How deliveries returning to the queue are counted on crashes/requeues in that release.
- Do valid DLX, bindings, and healthy targets exist?
- Default dead-lettering can be at-most-once; quorum at-least-once needs explicit configuration.

Some quorum deliveries carry metadata such as `x-delivery-count` to observe redeliveries. Never treat this header as the **sole source of retry budget** when messages cross queues, are republished by publishers, or across version differences. For critical domains, track attempt counts **durably per `(subscriber,eventId)`** and set explicit caps.

### Quorum Does Not Fix Deterministic Faults

Delivery limits can break a loop, yet they cannot turn invalid JSON into valid JSON, repair wrong secrets, or fix the Billing API. They merely **stop infinite redelivery under a configured condition**; the system still needs quarantine, alerts, replay, and loss prevention.

## 10. Alternative Design Pattern: Delayed, Max-Bounded Retries

Instead of calling `basic.nack(tag,false,true)` immediately after every HTTP 503, choose a schedule:

```text
Attempt 1: process immediately
  If transient failure:
    retry after 5 seconds ± jitter
Attempt 2:
  If still failing:
    retry after 15 seconds ± jitter
Attempt 3:
  If still failing:
    retry after 45 seconds ± jitter
Attempt 4:
  If still failing:
    retry after 120 seconds ± jitter
Attempt 5:
  If still failing:
    move to quarantine / FAILED_FINAL and alert
```

This is an **illustrative schedule**, not a broker default. Goal: **finite** attempts and pauses long enough for downstream recovery while events remain durably held.

### Exponential Backoff

You can use:

\[
d_n=\min(d_{\max},\ d_0\times 2^{n-1})
\]

where `d_0` is base delay, `n` is retry index, and `d_{\max}` is the cap. Add **jitter** so messages failing together **do not wake up simultaneously** and slam downstream:

```text
cap = min(maxDelay, baseDelay * 2 ^ (attemptIndex - 1))
jitteredDelay = random(0, cap)            // full jitter
nextAttemptAt = now + jitteredDelay
```

If strict deadlines or minimum waits matter, pick jitter/delay guarantees matching your contract; `full jitter` can generate near-zero delays on an attempt. Never cite a backoff formula as proof of a guaranteed minimum interval or hard deadline.

### Retry Budgets Need Multiple Bounds

| Bound | Question | Example |
| --- | --- | --- |
| **Max attempts** | How many times can one event be tried at most? | 5 |
| **Max total age** | May an event older than SLA still retry? | 15 minutes |
| **Business deadline** | Is late execution still valid? | Before payment expiration |
| **Retry concurrency** | How many retries may run concurrently? | 20 per instance |
| **Rate limit** | How many requests/sec can downstream handle? | Per API contract |
| **Circuit breaker** | During mass downstream faults, keep retrying rapidly? | Open, allow limited probes |
| **Quarantine retention** | Once retries stop, how long keep evidence? | Per data policy |

**Max attempts without max age** can let an event return days later and violate business rules. **Max age without idempotency** can duplicate operations after timeouts. Combine the constraints.

## 11. Ways to Implement Retry Delays in RabbitMQ

| Strategy | Mechanism | Strengths | Risks / Limitations |
| --- | --- | --- | --- |
| **Immediate requeue** | `basic.nack(...,true)` | Simple, zero topology | Hot loop, no backoff |
| **App holds delivery and sleeps** | `Thread.sleep` in callback then retry | Easy to demo | Holds unacked/prefetch/thread, timeouts, poor crash recovery |
| **Spring Retry in listener** | Finite retries before ACK/NACK | Simple for ultra-brief glitches, supports intervals | Ties up consumer thread during retries, lost on crash |
| **TTL + DLX retry queue** | NACK no-requeue → DLX → delay queue → expire → return to work | Frees consumer thread while waiting | DLX transfer safety, TTL cleanup lag, cycles, attempt tracking |
| **Multiple TTL buckets** | 5s/30s/2m TTL queues, routed by attempt | Tiered backoff, observable | More topology, routing/quarantine logic |
| **Delayed delivery feature/plugin** | Broker schedules by delay | Can reduce retry queue count | Release/feature dependent, limits and durability semantics |
| **Durable retry scheduler** | DB/job store holds `nextAttemptAt`, worker publishes when due | Durable retry state, easy budgets and reconciliation | Extra table/worker/leases, needs confirms and idempotency |

RabbitMQ features evolve across releases; delayed delivery or delayed retry capabilities differ between classic and quorum queues. Never depend on a plugin or broker parameter without verifying your **running release, queue type support, and durability guarantees**.

### Why Avoid `Thread.sleep(30_000)` Inside Callbacks?

If a consumer holds deliveries **unacked** and sleeps:

- Prefetch slots stay occupied, blocking other messages from being delivered.
- Consumer threads stay busy doing no useful work.
- With thousands of failing messages, thread/unacked/lease usage surges.
- App crashes or restarts during sleep lose the schedule unless backed by durable state.
- Long deliveries can hit consumer acknowledgement timeouts depending on queue/version/config.
- Consumers serving ordered partitions can stall the entire workload.

For a couple of ultra-brief in-process retries, **bounded in-memory retry** can work if ACKs wait until commit and crash redeliveries are handled. For long waits or high volumes, **move wait time off the consumer thread**.

## 12. TTL + DLX Topology: Decoupling Waiting from the Consumer

A two-queue test topology:

```mermaid
flowchart LR
    P["Producer"] --> ME["jobs.main / direct exchange"]
    ME -->|"work"| W[("jobs.work / consumer")]
    W -->|"Transient error: nack(requeue=false)"| RE["jobs.retry / DLX"]
    RE -->|"wait.10s"| D[("jobs.retry.10s / x-message-ttl=10s")]
    D -->|"Expired: DLX jobs.main, key work"| ME
    W -.->|"No retry budget left"| Q[("Durable quarantine store")]
```

**Key requirement:** `jobs.work` configures DLX `jobs.retry` and dead-letter routing key `wait.10s`; `jobs.retry.10s` sets a 10-second message TTL with DLX pointing back to `jobs.main` and routing key `work`. When the consumer calls `nack(..., requeue=false)`, the message leaves work along the dead-letter path instead of **returning immediately**; it waits in the retry queue until expiration and returns.

### Understand the 10-Second Delay Accurately

A 10-second TTL **does not guarantee the listener is re-invoked at T+10,000 ms**. Messages may wait longer due to:

- Queue expiration/cleanup mechanics per queue type and position.
- Unrouted DLX, missing target quorum, or resource alarms.
- Work queue backlogs or busy consumers.
- Reconnecting processes/connections.
- Mixed TTLs in the retry queue causing head-of-line effects.

A retry queue with a **fixed queue-wide TTL** enforces uniform waiting across messages, making it far more predictable than mixing per-message TTLs inside one queue. Even then, it is not a real-time scheduler.

### Dead-Letter Transfers Can Also Lose or Duplicate Messages

Both `jobs.work → jobs.retry.10s` and `jobs.retry.10s → jobs.work` are **internal dead-letter republishes**. By default, transfers can follow **at-most-once dead-lettering**, creating a loss window if the exchange/binding/target is unavailable.

With **quorum source queues** on supported releases, you can enable **at-least-once dead-lettering** with `dead-letter-strategy=at-least-once` and `overflow=reject-publish`. Account for **both source queues across both hops**, since the queue returning to work also dead-letters on TTL expiration. Even with at-least-once, transfers can **duplicate**, especially after uncertain retries.

Never name a queue "retry" and assume every message is safe. Inspect **source queue, exchange, binding, target, dead-letter strategy, durability, and retention** at every leg.

## 13. Java Client Demo: Hot Requeue vs. Delayed Retry

### 13.1. Anti-Pattern to Spot

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;

// Buggy example: downstream always throws / returns 503.
DeliverCallback dangerous = (tag, delivery) -> {
    long deliveryTag = delivery.getEnvelope().getDeliveryTag();
    try {
        billingService.callExternalApi(delivery.getBody());
        channel.basicAck(deliveryTag, false);
    } catch (Exception failure) {
        // NO delay, NO attempt limit.
        // Can redeliver almost instantaneously.
        channel.basicNack(deliveryTag, false, true);
    }
};
channel.basicQos(1);
channel.basicConsume("jobs.work", false, dangerous, tag -> {});
```

`billingService` and `channel` are application variables. Even with `basicQos(1)`, the broker can immediately redeliver the message. `catch (Exception)` also lumps **invalid JSON**, **code bugs**, and **API timeouts** into the exact same retry choice—a worse design flaw than lacking a delay.

### 13.2. Lab Topology with 10-Second Retry

The code below builds an isolated topology per run (using a random suffix) and a consumer simulating failure on the first two deliveries. It proves **`nack(requeue=false)` traverses DLX/TTL**, rather than snapping straight back like `requeue=true`.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class DelayedRetryLoopLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        String id = UUID.randomUUID().toString().substring(0, 8);
        String mainExchange = "retry.lab.main." + id;
        String retryExchange = "retry.lab.delay." + id;
        String workQueue = "retry.lab.work." + id;
        String delayQueue = "retry.lab.wait." + id;

        try (Connection conn = factory.newConnection();
             Channel topology = conn.createChannel();
             Channel producer = conn.createChannel();
             Channel consumer = conn.createChannel()) {

            topology.exchangeDeclare(
                    mainExchange, BuiltinExchangeType.DIRECT, true);
            topology.exchangeDeclare(
                    retryExchange, BuiltinExchangeType.DIRECT, true);

            Map<String, Object> workArgs = new HashMap<>();
            workArgs.put("x-dead-letter-exchange", retryExchange);
            workArgs.put("x-dead-letter-routing-key", "wait");
            topology.queueDeclare(
                    workQueue, true, false, false, workArgs);
            topology.queueBind(workQueue, mainExchange, "work");

            Map<String, Object> delayArgs = new HashMap<>();
            delayArgs.put("x-message-ttl", 10_000);
            delayArgs.put("x-dead-letter-exchange", mainExchange);
            delayArgs.put("x-dead-letter-routing-key", "work");
            topology.queueDeclare(
                    delayQueue, true, false, false, delayArgs);
            topology.queueBind(delayQueue, retryExchange, "wait");

            // One synthetic event, never touching business data.
            String eventId = "evt-retry-" + id;
            byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                    .getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .deliveryMode(2)
                    .contentType("application/json")
                    .build();

            AtomicBoolean returned = new AtomicBoolean(false);
            producer.addReturnListener(
                    (code, reason, exchange, key, properties, bytes) ->
                            returned.set(true));
            producer.confirmSelect();
            producer.basicPublish(
                    mainExchange, "work", true, props, body);
            producer.waitForConfirmsOrDie(5_000L);
            if (returned.get()) {
                throw new IllegalStateException("Initial publish unroutable");
            }

            AtomicInteger deliveries = new AtomicInteger();
            CountDownLatch completed = new CountDownLatch(1);
            consumer.basicQos(1);

            DeliverCallback callback = (consumerTag, delivery) -> {
                int n = deliveries.incrementAndGet();
                long deliveryTag =
                        delivery.getEnvelope().getDeliveryTag();
                System.out.println(
                        "Delivery #" + n + " event=" +
                        delivery.getProperties().getMessageId());

                if (n <= 2) {
                    // Simulate transient error on first two attempts:
                    // move to TTL retry queue, DO NOT requeue immediately.
                    consumer.basicNack(deliveryTag, false, false);
                } else {
                    // Demo treats 3rd attempt as success; production must
                    // commit business work and dedup eventId before ACK.
                    consumer.basicAck(deliveryTag, false);
                    completed.countDown();
                }
            };

            consumer.basicConsume(
                    workQueue, false, callback,
                    tag -> System.err.println("Cancelled: " + tag));

            if (!completed.await(50, TimeUnit.SECONDS)) {
                System.err.println(
                        "Observation timeout: inspect queues, DLX and logs");
            }

            // Delete ONLY this run's lab queues/exchanges.
            // Never run this cleanup on production topology.
            topology.queueDelete(workQueue);
            topology.queueDelete(delayQueue);
            topology.exchangeDelete(mainExchange);
            topology.exchangeDelete(retryExchange);
        }
    }
}
```

The example intentionally uses an in-memory `AtomicInteger deliveries` for **one synthetic event**. On restart, that value resets; **never use it as a production retry budget**. Across multiple instances, payloads, and DLX hops, store attempt state durably per `(subscriber,eventId)` or enforce verified broker caps. Also handle `UNKNOWN` publish outcomes, DLX transfer safety, and channel/connection failures.

### Expected Lab Output

```text
Delivery #1 -> basicNack(requeue=false)
  -> source dead-letters to retry queue
  -> queue holds for ~10s TTL
Delivery #2 -> basicNack(requeue=false)
  -> returns to retry queue
  -> waits again
Delivery #3 -> simulated business success -> basicAck
```

Do not expect Delivery #2 **at exactly 10,000 ms** after #1; TTL expiration and scheduling can lag. And if the delay queue lacks a binding or is unavailable, **the message may never return as expected**. This illustrates delay structure, **not a complete production skeleton**.

## 14. Production Java Client Consumers Must Decide by Error and Attempt Budget

In production, every message needs a stable `eventId` and durable retry/quarantine state. The following is **Java pseudocode** clarifying order of responsibilities:

```java
// Pseudocode: services/exceptions are custom business interfaces.
DeliverCallback callback = (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    String eventId = delivery.getProperties().getMessageId();

    try {
        // Synchronous and idempotent; transaction commits before returning.
        orderService.processIdempotently(eventId, delivery.getBody());
        channel.basicAck(tag, false);

    } catch (PermanentMessageException permanent) {
        // Durable transaction: quarantine record + reason + eventId.
        quarantineStore.persistOnce(eventId, delivery.getBody(), permanent);
        channel.basicAck(tag, false); // Durable investigation record saved.

    } catch (RetryableDependencyException transientError) {
        // Retry ledger must persist across restarts/multiple consumers.
        RetryDecision decision =
                retryLedger.recordFailureAndDecide(
                        "billing", eventId, transientError);

        if (decision.shouldRetry()) {
            // Prerequisite: SOURCE queue has DLX pointing to
            // a suitable retry-delay queue, verified safe.
            channel.basicNack(tag, false, false);
        } else {
            quarantineStore.persistOnce(
                    eventId, delivery.getBody(), transientError);
            channel.basicAck(tag, false);
        }

    } catch (Exception unexpected) {
        // Do not ACK, do not infinitely hot-requeue.
        // Alert + pause lane; needs controlled recovery policy.
        alertAndPauseConsumer(consumerTag, unexpected);
    }
};
```

In this snippet, `orderService`, `quarantineStore`, `retryLedger`, and `alertAndPauseConsumer` must be implemented. Specifically:

1. If `quarantineStore.persistOnce(...)` fails, **never ACK**. In simplified pseudocode, an exception thrown inside a `catch` block is not caught by sibling `catch` blocks; production needs an outer failure handler and controlled pause/channel-close logic.
2. `RetryDecision` must weigh **max attempts, event age, business deadline, and error type**, not merely an in-RAM counter.
3. `basicNack(requeue=false)` produces delayed retry only if **DLX/target queue are configured and verified**. Without a DLX, discarding is likely.
4. When channels/connections drop, ACK/NACK may fail to reach the broker. Deliveries can redeliver; `persistOnce` and `processIdempotently` must be safe on re-execution.
5. When maintaining per-aggregate serial processing, one retrying event can create a gap for later events. That is a sequence-gate problem, not solved by `retryLedger` alone.
6. Callbacks should avoid blocking long on heavy logging/tracing; DB calls need explicit timeouts and circuit breakers.

### Why Can You Not Simply Increment a Header Counter?

If an app receives M1, mutates header `retryCount=3` locally, and calls `basic.nack(tag,false,true)`, the broker **does not modify its stored body/properties** based on the app's local mutation. To send a message with updated headers, you must **publish a new message** and settle the original delivery; doing so introduces a loss/duplicate window unless paired with outbox/confirms/idempotency.

With TTL + DLX, `x-death` reveals partial dead-letter history, yet:

- `x-death` only updates when a message **is dead-lettered**.
- It aggregates counts by **queue and reason**, not mapping 1:1 to service call attempts.
- A new publisher republish creates a distinct message instance potentially lacking prior history.
- Changing queue topology/retry stages complicates interpreting counts.
- When retries happen inside Spring Retry within one listener invocation, DLX counters **do not increment per internal attempt**.

Hence **business-level attempt budgets** need an independent definition: whether each downstream call counts as an attempt, how many calls occur per delivery, and who persists durable state.

## 15. Spring AMQP: Exceptions Can Silently Create Hot Requeue Loops

In Spring AMQP, carefully distinguish:

- **AMQP auto-ack/no-ack:** `autoAck=true` in Java Client means the broker does not wait for ACKs per delivery.
- **Spring `AcknowledgeMode.AUTO`:** the container normally **ACKs when the listener returns cleanly**, and **rejects/requeues per error handler and config** when the listener throws.
- **Spring `AcknowledgeMode.MANUAL`:** the listener calls `basicAck/basicNack` directly using the channel and delivery tag.
- **Spring `AcknowledgeMode.NONE`:** AMQP no-ack mode, unsuitable for critical messages if processing can fail.

Spring listener containers in common defaults can **requeue a delivery whenever a listener throws an exception** (especially with `defaultRequeueRejected=true`). A listener deterministically throwing the same exception can become a **hot loop without app code ever calling `basicNack` explicitly**.

### Error-Prone Pattern

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class UnsafeSpringConsumer {
    private final BillingClient billing;

    public UnsafeSpringConsumer(BillingClient billing) {
        this.billing = billing;
    }

    @RabbitListener(queues = "jobs.work")
    public void handle(OrderCreated event) {
        // If Billing keeps failing and listener container requeues,
        // the message can loop almost immediately.
        billing.createInvoice(event);
    }
}
```

`BillingClient` and `OrderCreated` are illustrative business types. Accurate analysis requires checking the Spring version, container factory, retry interceptor, `defaultRequeueRejected`, and error handler (some conversion/fatal errors behave differently). **Never claim every exception requeues across every configuration.**

### Stopping Immediate Broker Requeues via Container Config

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        default-requeue-rejected: false
```

In this Spring Boot example, when a listener rejects due to an exception with no custom override, the container **does not request immediate requeue**. RabbitMQ can route the message to a DLX if the source queue is configured; if **no DLX exists**, the message risks **being discarded**. Therefore:

1. Provision `source queue → DLX → retry/DLQ` before changing `default-requeue-rejected`.
2. Inspect Spring retry/error handlers and any exceptions explicitly requesting requeue.
3. Enforce a retry budget, avoiding turning a hot loop into an **infinite TTL loop**.
4. Verify consumer idempotency and ACK only after business commits.

### When to Use `AmqpRejectAndDontRequeueException`

Spring AMQP provides `AmqpRejectAndDontRequeueException` to signal a delivery must be rejected **without requeue**, overriding default container requeue decisions on supported paths.

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class BoundedRetrySpringConsumer {
    private final BillingService billing;
    private final RetryLedger retryLedger;
    private final QuarantineStore quarantineStore;

    public BoundedRetrySpringConsumer(
            BillingService billing,
            RetryLedger retryLedger,
            QuarantineStore quarantineStore) {
        this.billing = billing;
        this.retryLedger = retryLedger;
        this.quarantineStore = quarantineStore;
    }

    @RabbitListener(queues = "retry.spring.work", ackMode = "AUTO")
    public void onMessage(org.springframework.amqp.core.Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        byte[] body = message.getBody();

        try {
            // Service handles validation + idempotent business commit.
            billing.processIdempotently(eventId, body);
        } catch (PermanentMessageException permanent) {
            // If saving quarantine fails, method throws;
            // container must not treat business work as succeeded.
            quarantineStore.persistOnce(eventId, body, permanent);
        } catch (TransientDependencyException transientError) {
            RetryDecision decision = retryLedger.recordFailureAndDecide(
                    "billing", eventId, transientError);

            if (!decision.shouldRetry()) {
                quarantineStore.persistOnce(eventId, body, transientError);
                return; // Return after durable quarantine persistence.
            }
            // Source has DLX -> provisioned delayed retry queue.
            throw new AmqpRejectAndDontRequeueException(
                    "Retry via DLX with delay", transientError);
        }
    }
}
```

`BillingService`, `RetryLedger`, `QuarantineStore`, `RetryDecision`, `PermanentMessageException`, and `TransientDependencyException` are **contracts to implement in your project**, not Spring built-ins. The code illustrates **avoiding immediate requeue** for classified failures while using a **durable attempt budget**.

**Important:** if logic inside `catch` throws another error (e.g., the retry ledger DB is down), `default-requeue-rejected=false` may reject without requeue and route via DLX; if DLX is broken, loss risk remains. For mission-critical work, use a safer policy: retain faults in a durable source/outbox, pause consumers cleanly, and reconcile before ACK/discard.

### Configuring Bounded Retries **Inside** the Spring Listener

Another option is a bounded Spring Retry interceptor:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        retry:
          enabled: true
          max-attempts: 3
          initial-interval: 500ms
          multiplier: 2
          max-interval: 2s
```

This is a common Spring Boot configuration; verify exact property names/behavior for your version. When enabled, a **single listener invocation can execute multiple handler calls** before the container finally rejects. These retries usually occupy the consumer thread while waiting, so keep counts and delays **short and bounded**.

**Avoid stacking two mechanisms without computing total calls:** if each delivery gets 3 Spring attempts and dead-letters through a retry queue for up to 5 rounds, downstream can be called **15 times** for one business event without a shared budget. Define "attempt" in one place and bound total calls.

## 16. Spring AMQP: 10-Second Retry Topology

The Spring topology below uses `retry.spring.*` names to avoid colliding with the Java Client demo queues. When the listener throws `AmqpRejectAndDontRequeueException`, messages dead-letter from the work queue to the retry queue; when retry TTL expires, they return to the main exchange.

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
public class BoundedRetryTopology {
    @Bean
    DirectExchange retrySpringMain() {
        return new DirectExchange("retry.spring.main", true, false);
    }

    @Bean
    DirectExchange retrySpringDelay() {
        return new DirectExchange("retry.spring.delay", true, false);
    }

    @Bean
    Queue retrySpringWorkQueue() {
        return QueueBuilder.durable("retry.spring.work")
                .deadLetterExchange("retry.spring.delay")
                .deadLetterRoutingKey("wait")
                .build();
    }

    @Bean
    Queue retrySpringWaitQueue() {
        return QueueBuilder.durable("retry.spring.wait.10s")
                .ttl(10_000)
                .deadLetterExchange("retry.spring.main")
                .deadLetterRoutingKey("work")
                .build();
    }

    @Bean
    Binding bindWork(
            @Qualifier("retrySpringWorkQueue") Queue queue,
            @Qualifier("retrySpringMain") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("work");
    }

    @Bean
    Binding bindDelay(
            @Qualifier("retrySpringWaitQueue") Queue queue,
            @Qualifier("retrySpringDelay") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("wait");
    }
}
```

**Read the example's limitations accurately:**

- Work and retry queues are declared durable, yet this **does not declare them as quorum queues**. Actual queue type depends on vhost defaults/config; if quorum is desired, declare it explicitly and weigh overhead.
- `QueueBuilder.ttl(10_000)` sets `x-message-ttl` on the retry queue. Production generally favors RabbitMQ **policies** for TTL/DLX management, as altering queue arguments can raise `406 PRECONDITION_FAILED` on redeclaration.
- This is a **repeatable delay cycle**; if the consumer always throws and lacks a retry ledger/budget, messages **can still loop forever**, merely slowed to 10-second intervals.
- Combine with a quarantine store or parking queue after max attempts.
- Broken DLX routing or unavailable targets can drop messages via default **at-most-once dead-lettering**; naming a queue "retry" does not magically solve reliability.
- Spring consumers need matching message converters, schemas, and exception policies; avoid letting `@RabbitListener` declarations create inconsistent topology across pods.

## 17. DLQ/Quarantine: The Intentional Stopping Point of Retries

**Poison messages** do not fix themselves when moved to a retry queue. Cycling a message every 10 seconds reduces load compared to a hot loop, yet can still accumulate millions of retries over time. You need a **stopping point** enforced by the retry budget.

Suggested quarantine contract:

| Field | Content | Rationale |
| --- | --- | --- |
| `eventId` | Stable business event ID | Dedup and replay |
| `subscriber` | Billing/Audit/Inventory | Same event may be handled differently per subscriber |
| `firstFailureAt` | Timestamp of first failure | Measures fault age |
| `lastFailureAt` | Timestamp of latest failure | Investigates progression |
| `attempts` | Attempt count per clear definition | Retry budget |
| `errorCategory` | `TRANSIENT/PERMANENT/UNKNOWN` | Processing decision |
| `payloadReference` | Link to protected payload copy | Avoids dumping sensitive data |
| `payloadHash` | Contract checksum/hash | Validates replayed payload |
| `nextAction` | `REVIEW/FIX_CONFIG/REPLAY/SKIP` | Runbook/owner |
| `resolution` | Resolved/unresolvable/safely skipped | Audit and reconciliation |

A RabbitMQ DLQ holds only messages successfully routed there; a quarantine DB table adds durability and queryability yet still requires transactions, backups, permissions, retention, and re-drive tooling. Never build a "DLQ archive" by dumping bodies containing tokens/passwords into application logs.

### Replay Principles

- Fix the root cause or verify downstream recovery before replaying.
- Keep original `eventId`, generating only a **new publish attempt ID**.
- Check whether the subscriber already committed the business effect; an earlier timeout may have succeeded.
- Rate-limit replays; never dump an entire DLQ back into the broker and spark a **new retry storm**.
- For strict ordering, ensure version gates/sequences are respected.
- Record operator audit, reason, replay count, confirmed/unknown results, and business completion.

## 18. Retry Storms Also Come from Many Instances Recovering Simultaneously

Hot loops can occur even when **each consumer enforces a delay**. If 100 consumer instances all retry 5 seconds after an outage, all 100 call the API at the exact recovery moment, **knocking downstream over again** (*thundering herd*).

```mermaid
flowchart LR
    FAIL["Billing outage / 503"] --> A["Consumer group A"]
    FAIL --> B["Consumer group B"]
    FAIL --> C["Consumer group C"]
    A -->|"Retry at exact +5s"| BURST["Simultaneous Billing calls"]
    B -->|"Retry at exact +5s"| BURST
    C -->|"Retry at exact +5s"| BURST
    BURST --> FAIL2["Billing overloaded again"]
    FAIL2 --> FAIL
```

Mitigations:

- **Jitter** to scatter retry timestamps.
- **Rate limiters/token buckets** for retry traffic, enforced per service and fleet-wide.
- **Circuit breakers** to halt calls when failure rates spike; in half-open state, allow small probes before reopening fully.
- **Bulkheads**: cap resources retries may consume, prioritizing fresh/valid primary traffic per SLOs.
- **Global concurrency** caps and bounds on pending attempts/bytes.
- **Separate retry traffic from primary traffic** in metrics and schedulers.
- **Backpressure to durable sources/outboxes**, never piling unbounded messages in RAM.

If 10 pods each allow retry concurrency 30, the fleet can fire **300 concurrent retry requests** even though each pod looks like "only 30". Plan capacity **across the whole cluster**, not per local semaphore.

### When Should You Halt an Entire Consumer Lane?

A configuration error breaking every message (such as expired database credentials) cannot be fixed by attempting every event and retrying immediately. Instead:

1. Trip the circuit breaker or pause the listener container.
2. Keep events in the source queue/outbox/durable retry store.
3. Alert the owner and rotate secrets/config safely.
4. Run a few synthetic/health probes.
5. Resume gradually with rate caps and backoff.
6. Monitor backlog drain and business completion, not just broker health.

**Pausing a lane is not ACKing messages away.** When paused, unacked messages must follow verified connection/channel lifecycle and recovery policies—never delete backlogs to make dashboards look clean.

## 19. Observing Hot Loops with Metrics

| Signal | How to Read | Hot-Loop Symptom |
| --- | --- | --- |
| `deliver_get` / delivery rate | Deliveries/sec from broker | Very high while unique incoming events are low |
| **Redelivery rate** | Broker re-delivering previously delivered messages | Sustained high rate |
| NACK/reject rate | Negative acknowledgements from consumers | High, typically matching failure rate |
| `messages_ready` | Ready queued messages | May look low because messages spin fast |
| `messages_unacknowledged` | Deliveries awaiting ACK/NACK | Fluctuates rapidly, often hugging prefetch |
| `consumer_processing_seconds` | Processing time per attempt | Very low when exceptions throw immediately |
| `handler_failure_total` by error category | Consumer failures | One failure category repeating endlessly |
| `retry_attempts_total` | Actual retries executed | Spikes with zero successes |
| `retry_inflight` and `retry_scheduled` | Active/waiting attempts | High in-flight or growing scheduled backlog |
| `retry_budget_exhausted_total` | Events exhausting retries | Rises when downstream fails to recover |
| `quarantine_events_total` | Events parked for investigation | Rises with poison messages |
| `outbox_oldest_event_age_seconds` | Age of oldest unfinished source event | Risk of SLO violation |
| Downstream 429/503/timeout rate | Target system responses | May show retries are worsening overload |
| Broker CPU/network/disk/quorum health | RabbitMQ health | Abnormal load spikes from redeliveries |

Application metric names like `retry_attempts_total` are **illustrative proposals**, not guaranteed verbatim from RabbitMQ. Combine RabbitMQ Management/Prometheus with **business outcomes and event IDs** in controlled telemetry.

### Retry Amplification Ratio

A useful metric:

\[
\operatorname{RetryAmplification}
=\frac{\#\text{handler invocations in observation window}}
{\#\text{distinct business events entering scope in window}}
\]

If 100 unique events trigger 10,000 handler invocations, the ratio is **100x per event** in that window. A high ratio paired with **near-zero business completion** strongly signals a retry storm. When events cross window boundaries, track cohorts or allow sufficient maturation time to avoid skewed ratios.

### Redelivery Is Not All Retries

Never use `redelivered=true` as the **sole source** of retry rates:

- Publishers may send fresh messages with the same `eventId` after confirm `UNKNOWN`.
- DLX retries route messages across multiple queues.
- A consumer may call HTTP three times inside a single delivery before ACK/NACK.
- Some delivery-count metadata depends on queue type and RabbitMQ release.

To understand **business impact**, measure actual downstream call attempts and distinct `(subscriber,eventId)` outcomes.

### Safe Metric Labeling

```text
Good:
  retry_attempts_total{service="billing",error_class="DEPENDENCY_503"}
  retry_budget_exhausted_total{event_type="order.created"}
  consumer_redelivery_total{queue_class="quorum"}

Bad:
  retry_attempts_total{event_id="evt-..."}
  retry_attempts_total{customer_email="a@example.com"}
```

Event IDs and PII are unsuitable as high-cardinality time-series labels; use **access-controlled logs/tracing with retention** or reconciliation tables to trace individual events. Never log full payloads, tokens, or sensitive stack traces on every retry turn.

## 20. Diagnosis: Queue Empty Yet CPU and Network Surge

Suppose on-call engineers see `jobs.work.messages_ready≈0` while consumer CPU is pegged and RabbitMQ delivery rates soar. Never assume the queue is healthy or out of work.

### Ordered Investigation Steps

1. **Identify exact queue and vhost**; inspect consumer count, queue type, prefetch, and ack mode.
2. **Check redelivery/reject/NACK rates**, not just `ready`/`unacked`.
3. Sample controlled logs/traces to see whether **the same eventId** or same exception keeps repeating.
4. Check if consumers call `basic.nack(..., requeue=true)`, `basic.reject(...,true)`, or if the framework auto-requeues listener exceptions.
5. Check downstream: 429/503, connection refused, circuit breakers, database credentials, schema errors.
6. **Prioritize stopping amplification:** pause consumers or cap retry rates; avoid scaling workers before fixing the fault.
7. Verify the source queue has a **valid DLX** before switching `requeue` from true to false.
8. Inspect retry/DLQ queues and dead-letter strategies, checking destination health/quorum/retention.
9. Reconcile event IDs across source of truth, processed-events DB, and quarantine; remember side effects may have committed before timeouts.
10. Recover in a controlled manner with finite retries, jitter, and idempotency; monitor backlog drain and business SLOs afterward.

### Helpful RabbitMQ Commands

```bash
# In vhost / (substitute actual vhost).
rabbitmqctl list_queues -p / \
  name type arguments messages_ready messages_unacknowledged consumers

# Inspect consumer registrations and ACK mode/prefetch per columns
# supported by your current RabbitMQ release.
rabbitmqctl list_consumers -p /

# Inspect DLX topology and bindings before switching to delayed retry:
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key
rabbitmqctl list_policies -p /

# Connection/cluster health:
rabbitmqctl list_connections name state channels
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Available commands and columns depend on RabbitMQ release and operator permissions. RabbitMQ Management UI/HTTP API and `rabbitmq_prometheus` offer richer rate graphs. Never use `purge` to break a hot loop on a business queue without reconciling/replaying, as it **deletes data instead of fixing root causes**.

## 21. Failure Matrix and Actions

| Scenario | Why It Happens | Do Not Do | Do Instead |
| --- | --- | --- | --- |
| Every HTTP 503 calls NACK requeue true | Broker redelivers immediately | Scale consumers infinitely | Circuit breaker, backoff, delay queue |
| Malformed JSON keeps failing | Deterministic poison payload | Retry every 10 ms | Quarantine, fix schema/producer |
| Spring listener throws continuously | Container requeues via error handler | Only set `prefetch=1` and hope | Inspect error handler, finite retry, and DLX |
| `basic.nack(tag,true,true)` multiple deliveries | All unacked ≤ tag requeue | Use multiple when only one event failed | NACK single delivery `multiple=false` |
| Switch to `requeue=false` with no DLX | Message may be discarded | Treat as safe retry | Provision/test DLX or durable quarantine |
| TTL retry queue lacks return binding | Message may be lost on expiry | Just increase TTL | Fix topology and protect dead-letter transfer |
| Quorum hits delivery limit | Message dead-lettered/dropped per policy | Assume processed successfully | DLQ, retry budget, reconciliation |
| Payment API times out after charging | Retry creates duplicate charge | Call again with new ID | Idempotency key/reconciliation |
| 100 pods retry at exact same mark | Thundering herd | Identical fixed delay | Jitter + fleet rate limiting |
| One hot key stalls entire shard | Head-of-line blocking | Raise concurrency breaking order | Sequence gate, pause/recover, contract resharding |
| Quarantine DB is down | Nowhere to save failures | ACK and log "failed" | Pause lane, keep source/replay record |
| Broker misses retry publish from outbox | Outcome `UNKNOWN` | Mark definitely failed and mint new event ID | Publisher confirms, retry same eventId, dedup |
| Retry path works yet business completion stays low | Delay didn't fix root cause | Declare recovery because queue depth fell | Fix downstream, track outcomes and SLOs |

## 22. Controlled Hands-On Exercises

### Lab A — Create a Hot Loop in an Isolated Vhost

1. Create a synthetic queue, one consumer with `autoAck=false` and `prefetch=1`.
2. Have the consumer intentionally throw a simulated error right after reading the message.
3. In the callback, call `basicNack(tag,false,true)` briefly over a short test window.
4. Measure delivery count, `redelivered`, CPU, and queue ready/unacked.
5. Stop the consumer and clean up lab resources properly; never run in production.

**Conclusion to prove:** `prefetch=1` is not a retry delay, and the exact same event redelivers very rapidly.

### Lab B — Compare `requeue=true` with 10-Second DLX Retry

1. Run `DelayedRetryLoopLab` in a lab vhost with valid topology.
2. Fail the first two attempts, succeed on the third.
3. Record delivery timestamps, handler call count, and DLQ/retry ingress.
4. Compare with `basicNack(...,true)` on the same synthetic message.
5. Do not demand exact 10-second precision due to TTL cleanup and scheduling.

### Lab C — Large Prefetch Causes Amplification

Run two identical lab setups: one with `prefetch=1` and one with `prefetch=50`, keeping consumer count constant. Let multiple messages fail and requeue immediately. Measure delivery/NACK rates, peak unacked, CPU, and latency of healthy events. Explain prefetch's limits.

### Lab D — Permanent Invalid Payload

Send an event missing a required field to a consumer with schema validation. Prove retrying the same payload always fails; move to quarantine after finite attempts, recording reason, event ID, schema version, and hash. Never log tokens/PII.

### Lab E — Spring Container Default vs. `default-requeue-rejected=false`

On two separate lab queues/deployments, run a `@RabbitListener` that always throws. Leave one with requeue behavior, and configure the other with no-requeue and a **valid DLX**. Observe delivery rate and final message resting place. Verify the actual error handler in your Spring version.

### Lab F — Spring Retry Plus Broker Retry

Set Spring Retry `max-attempts=3` alongside broker delayed retries with separate max rounds. Count **actual downstream calls** for one event; prove total calls can exceed the apparent 3 attempts. Design an end-to-end retry budget to stop cleanly.

### Lab G — Quorum Delivery Limit

On a lab quorum queue, set an explicit delivery limit and valid DLX/target. Have the consumer NACK with requeue repeatedly; observe delivery count and dead-letter/drop behavior for your RabbitMQ release. Never rely on unverified defaults.

### Lab H — DLX Failure Inside a Retry Cycle

With TTL+DLX retry, build another lab topology with a broken binding from the retry queue back to work. Let a message expire TTL and reconcile source/target. Repeat on a quorum at-least-once source if supported, observing pending messages and recovery once the binding is fixed.

### Lab I — Downstream 503 and Circuit Breaker

Simulate an endpoint returning 503 for a duration. Test two designs: immediate requeue vs. retry with circuit breaker + jitter + concurrency cap. Compare wasted requests, downstream recovery time, and business completion.

### Lab J — Unknown Outcome and Idempotency

Simulate the Billing API committing an invoice while the client times out. Let the consumer retry with the same `eventId` and idempotency key; prove only **one invoice** exists regardless of repeated deliveries/attempts. Contrast with minting a new ID.

### Lab K — Multi-Pod Thundering Herd

Run 20 worker replicas in test, all failing simultaneously. Retry together with a fixed delay, then retry with jitter/fleet rate cap. Compare peak concurrent requests, p99 latency, and success rates.

### Lab L — Prove Quarantine Is Replayable

Send an event past its retry budget into durable quarantine. Fix the root error, replay using the original event ID and a new attempt ID with rate limiting; verify dedup, processed-events transaction, and audit trail.

## 23. Self-Check Questions

1. Does `basic.nack(tag,false,true)` ask RabbitMQ to wait before redelivering?
2. Where does RabbitMQ try to place a requeued message: head, tail, or where in the queue?
3. Why can the same message be delivered to a different consumer and still fail?
4. How does `basic.reject(tag,true)` differ from `basic.nack(tag,true,true)` in delivery scope?
5. Why can a hot loop still occur with `prefetch=1`?
6. Does queue `messages_ready=0` prove there is no retry storm?
7. Which resources are consumed when thousands of redeliveries spin per second?
8. Why can scaling up consumers make a 503 downstream slower to recover?
9. Distinguish transient, permanent, unknown outcome, and poison messages.
10. If a consumer receives invalid JSON, will a 10-second delayed retry fix the payload?
11. Where does a NACK with `requeue=false` go if the source queue has no DLX?
12. Why does a TTL retry queue not guarantee callback execution at exactly N seconds?
13. Is `x-death` updated when only calling `basic.nack(..., requeue=true)`?
14. Does quorum delivery limit replace a business retry budget?
15. If a quorum message hits the delivery limit without a DLX target, what can happen?
16. Is Spring `acknowledge-mode: auto` identical to AMQP `autoAck=true`?
17. Which configuration component can cause a throwing Spring listener to requeue?
18. Why is `default-requeue-rejected=false` only safe once DLX/quarantine paths are verified?
19. Spring Retry 3 times combined with 5 DLX rounds can cause up to how many downstream calls?
20. Why do payment timeouts need idempotency keys/reconciliation before retrying?
21. What problem does jitter solve that fixed delays alone do not?
22. How should `eventId` and `publish attemptId` behave across retry attempts?
23. When the quarantine store is down, should you ACK the source and just log?
24. Does a DLQ depth of 0 prove no messages were dead-lettered?
25. Which metrics distinguish a hot loop from a genuine surge in new traffic?
26. Why avoid using `eventId` and email as Prometheus labels?
27. Under strict per-key ordering, how does retrying event V2 affect V3?
28. When replaying a large DLQ, why rate-limit instead of pushing everything back at once?

## 24. Official References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.reject`, `basic.nack`, requeue positioning, and redelivery.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): bounding unacked deliveries and distinguishing from retry delays.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycles, ack modes, consumer cancellations, and timeouts.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject no-requeue, retry loops, DLX routing, `x-death` history, and transfer loss risks.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, timing, queue expiration, and TTL-based delayed retry.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limit, poison message handling, at-least-once dead-lettering, and quorum availability.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network errors, redeliveries, loss/duplication possibilities, and durable processing.
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): broker publisher throttling, not a consumer retry delay.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): observing queues, consumers, metrics, and resource alarms.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Java Client, delivery callbacks, channels, and recovery.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): error handlers, requeue/reject behavior, and fatal exceptions.
- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers, acknowledge modes, and consumer behavior.
- [Spring AMQP — Resilience and Retry](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): retry interceptors, recovery, and error handling configuration.

## 25. Takeaways

**Continuous requeuing creates hot loops because `basic.nack/basic.reject` with `requeue=true` imposes no wait time.** RabbitMQ can place messages back near the head of the queue and redeliver them almost instantaneously. When downstream faults or payloads do not change, receive–fail–NACK loops merely repeat failures—consuming CPU, network, broker I/O, consumer threads, database connections, and log volume while **business progress stays near zero**. `prefetch=1` and scaling up consumers **cannot fix this mechanism**.

**Proper retries need criteria.** Classify transient/permanent/`UNKNOWN`, enforce finite attempts, max age/business deadlines, exponential backoff with jitter, circuit breakers, and rate caps. Use DLX + TTL delay queues or durable retry schedulers to keep wait times off consumer threads; always verify DLX topology, default at-most-once transfers, quorum at-least-once where supported, retry budgets, and quarantine. **Switching from `requeue=true` to `requeue=false` without a safe DLX may simply trade a hot loop for silent message loss.**

At the end of every delivery, **ACK only after business commit or durable quarantine persistence**; when ACKs/confirms are lost or API outcomes are uncertain, accept redeliveries and use **stable event IDs + idempotent consumers** to prevent duplicate side effects. Controlled recovery is proven by **successfully processed business events**, not merely falling queue depth or lower CPU.
