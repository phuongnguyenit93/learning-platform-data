# Multi-Tier Retry Queues and Increasing Backoff Delays in RabbitMQ

## 1. Context: Immediate Retries Can Make System Failures Last Longer

An e-commerce application receives `order.created` via RabbitMQ. The Billing Service needs to call the payment gateway, but the downstream API is returning HTTP 503. The consumer calls:

~~~java
channel.basicNack(deliveryTag, false, true);
~~~

RabbitMQ returns the message to the queue, the consumer receives it almost immediately, calls the API, and fails again. A single message can generate hundreds of attempts per second; when thousands of messages fail together, the loop overloads downstream, drives up unacked/redelivered counts, and can trigger broker memory/disk alarms.

An alternative is **delayed retries where the wait time increases with the number of failures**:

~~~text
Attempt 1: transient error -> wait   5 seconds
Attempt 2: transient error -> wait  30 seconds
Attempt 3: transient error -> wait 120 seconds
Attempt 4: still failing   -> parking-lot / DLQ for investigation
~~~

This is the **multi-tier retry queues** pattern. Each retry tier has its own wait duration; after waiting, the message returns to a work stage. The goal is not to guarantee every message will succeed, but to **bound attempts, protect downstream, preserve an audit trail, and terminate finitely**.

This lesson belongs to the **Retries and Failed Messages** chapter in the practical RabbitMQ module covering exchanges, queues, bindings, routing, Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

### Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish immediate retry (`requeue=true`), delayed retry, and parking/DLQ.
2. Design multiple retry tiers with increasing delays and a clear stopping point.
3. Explain how `x-message-ttl` combined with DLX moves a message from a retry queue back to a work stage.
4. Contrast a **multi-work-queue DAG** with a **single work queue and a bucket-selecting dispatcher**.
5. Compute linear/exponential backoff, caps, retry budgets, and jitter.
6. Understand why queue TTL is not an exact scheduler and why per-message TTL risks head-of-line blocking.
7. Classify transient/permanent errors to avoid poison-message loops and retry storms.
8. Implement and verify Java Client and Spring AMQP examples with manual ACK/reject and publisher confirms.
9. Distinguish `x-death`/`redelivered`/`x-delivery-count` from business processing attempt counts.
10. Combine outbox/inbox, monitoring, DLQs, and safe replay guidelines.

> **Key takeaway:** Retry is a **bounded state machine**, not merely a routing path bouncing messages around RabbitMQ.

## 2. Why Increase Wait Time Between Retries?

There are three common failure categories:

| Category | Examples | Should You Retry? |
| --- | --- | --- |
| **Transient** | HTTP 503, database connection pool exhausted, downstream maintenance | Yes, with backoff and budget |
| **Permanent** | Invalid schema, missing required field, invalid signature, business rule violation | Usually no: parking/DLQ or business rejection |
| **Unknown outcome** | Timeout after the payment gateway may have processed the request | Requires reconciliation/idempotency before retrying side effects |

When downstream is starved for resources, immediate retries create a **positive feedback loop**: errors trigger retries, and retries cause more downstream errors. Increasing backoff relieves pressure and gives the system time to recover.

### 2.1. Illustrative Case

Suppose a payment gateway can only handle 100 requests/second during an incident, while 1,000 failed events are re-queued every 100 ms. Consumers can generate thousands of requests/second only to receive more 503s. If each event waits 5 seconds and then 30 seconds, the attempt rate within a short window drops dramatically.

**However:** Backoff does not create extra capacity. During a multi-hour downstream outage, retry tiers still need terminal states, circuit breakers, DLQs, and operational intervention.

## 3. Three Retry Options on RabbitMQ

| Approach | Mechanism | Delay | Weaknesses |
| --- | --- | --- | --- |
| **Immediate requeue** | `basicNack(tag,false,true)` | No guaranteed delay | Hot loop, hard-to-control order and load |
| **Multi-tier TTL/DLX** | NACK no-requeue → retry queue with message TTL → DLX to next work stage | Fixed delay per tier | Many queues, DLX transfer failures, imprecise timing |
| **Application retry scheduler** | Store `nextAttemptAt` in DB/outbox, publish when due | Arbitrary, supports jitter/error-based calc | Requires durable store, worker, lease/fencing |
| **Quorum native delayed retry** | Quorum queue holds returned messages and delays via policy (RabbitMQ 4.3+) | Linear backoff, min/max caps | Version-dependent, delivery-count semantics, still needs terminal path |

This lesson focuses on **multi-tier retry queues**, then contrasts them with schedulers and native quorum retries.

### 3.1. Two Things That Are Not the Same

- **NACK requeue=true**: the broker returns the current delivery to the **same queue**, bypassing DLX and providing no application-controlled delay.
- **NACK requeue=false / basicReject(requeue=false)**: if the source queue has a DLX, the broker dead-letters the message to the target exchange, from which it can enter a retry queue.

~~~mermaid
flowchart LR
    Q["Work queue"] --> C["Consumer"]
    C -->|"ACK success"| OK["Done"]
    C -->|"NACK requeue=true"| Q
    C -->|"Reject requeue=false"| DX["DLX"]
    DX --> R["Retry queue TTL"]
    R -->|"Message expires"| BX["Work exchange"]
    BX --> W2["Next work stage"]
~~~

**Do not** use `x-expires` for retry delays. `x-expires` is **queue TTL**, which deletes the entire queue when unused and **does not dead-letter its contents**. Proper delay queues use `x-message-ttl`, i.e., **message TTL**.

## 4. Architecture of a Finite Retry Path with Three Wait Tiers

One of the easiest topologies to verify is a **DAG**: each processing attempt moves to a new work stage; on failure, it dead-letters to the next retry tier. After the final stage, the message goes to parking and never returns.

~~~mermaid
flowchart LR
    P["Publisher"] --> W0["work.0<br/>attempt 1"]
    W0 -->|"Reject"| R1["retry.1<br/>TTL 5s"]
    R1 -->|"Expired"| W1["work.1<br/>attempt 2"]
    W1 -->|"Reject"| R2["retry.2<br/>TTL 30s"]
    R2 -->|"Expired"| W2["work.2<br/>attempt 3"]
    W2 -->|"Reject"| R3["retry.3<br/>TTL 120s"]
    R3 -->|"Expired"| W3["work.3<br/>attempt 4"]
    W3 -->|"Reject"| PK["parking-lot<br/>terminal"]
~~~

If any work stage succeeds, the consumer **ACKs** and the message stops advancing. If all stages fail, DLX routes the message into parking after at most three wait periods in the diagram.

### 4.1. Exact Routing Table

A `direct exchange` `orders.route` has these bindings:

| Routing Key | Target Queue | Role |
| --- | --- | --- |
| `work.0` | `orders.work.0` | First processing attempt |
| `retry.1` | `orders.retry.1` | Wait 5 seconds |
| `work.1` | `orders.work.1` | Second processing attempt |
| `retry.2` | `orders.retry.2` | Wait 30 seconds |
| `work.2` | `orders.work.2` | Third processing attempt |
| `retry.3` | `orders.retry.3` | Wait 120 seconds |
| `work.3` | `orders.work.3` | Fourth processing attempt |
| `parking` | `orders.parking` | Terminal, no automatic retry |

Effective DLX of each queue:

| Source Queue | DLX | DL Routing Key | TTL |
| --- | --- | --- | --- |
| `work.0` | `orders.route` | `retry.1` | Not set |
| `retry.1` | `orders.route` | `work.1` | `5000ms` |
| `work.1` | `orders.route` | `retry.2` | Not set |
| `retry.2` | `orders.route` | `work.2` | `30000ms` |
| `work.2` | `orders.route` | `retry.3` | Not set |
| `retry.3` | `orders.route` | `work.3` | `120000ms` |
| `work.3` | `orders.route` | `parking` | Not set |
| `parking` | **None** | — | No retry TTL |

When a queue has both `x-dead-letter-exchange` and `x-dead-letter-routing-key`, the broker uses that exchange and key to route dead-lettered messages. The publisher application does not need to manually republish after every retry tier.

### 4.2. Why Is This DAG Finite?

Number `stage(work.0)=0`, `stage(retry.1)=1`, `stage(work.1)=2` ... `stage(parking)=7`. Every DLX edge points to a **strictly higher stage**. No edge points back to a lower stage. Hence **there are no DLX cycles** when effective bindings match the design.

Note: **A finite number of DLX hops does not mean every consumer callback runs at most four times.** A channel crash before ACK can trigger redelivery within the same work stage; publishers can republish duplicates. Idempotency and application-level limits are still required for those failures.

### 4.3. Why Not Use One Work Queue and Let NACK Pick retry.1/2/3 Automatically?

A queue's DLX is defined by **queue arguments/policies**, not by reading a per-message business attempt number to change routing keys. A work queue with a static DLX routes all rejections to **one path**. To advance from 5s → 30s → 120s, you must:

- Use **separate work stages** as in the DAG above; or
- Have a **consumer/dispatcher** store attempt state, select the retry bucket, and republish with confirms; or
- Use a version-appropriate broker feature, such as quorum native delayed retry.

## 5. Calculating Increasing Delays: Linear, Exponential, Capped, and Jitter

### 5.1. Linear Backoff

\[
d_n = \min(d_{base}\times n,\ d_{max})
\]

If base=5s, max=30s: 5s, 10s, 15s, 20s, 25s, 30s...

### 5.2. Exponential Backoff

\[
d_n = \min(d_{base}\times 2^{n-1},\ d_{max})
\]

If base=5s, max=120s:

| Retry Index `n` | Mathematical Delay |
| ---: | ---: |
| 1 | 5s |
| 2 | 10s |
| 3 | 20s |
| 4 | 40s |
| 5 | 80s |
| 6+ | 120s (cap) |

The three-tier 5s/30s/120s topology is a **custom increasing schedule**, not a pure geometric exponential backoff. Do not label every increasing schedule as exponential backoff.

### 5.3. Jitter to Avoid Synchronized Retries

If 10,000 messages fail together at 10:00 and all wait exactly 30 seconds, they can all return around 10:00:30. **Jitter** spreads out retry timestamps:

\[
d_{jitter} \sim Uniform(0, d_{cap})
\]

or equal jitter:

\[
d_{jitter} = \frac{d_{cap}}{2} + Uniform(0, \frac{d_{cap}}{2})
\]

Apply jitter in an application scheduler or when selecting among multiple **TTL buckets**. With only three fixed-TTL retry queues, **there is no per-message jitter** if every message in the same tier is enqueued at the same time.

### 5.4. Budgets Include Both Attempt Count and Time

Define separately:

- `MAX_ATTEMPTS=4` — maximum business handler attempts.
- `MAX_TOTAL_RETRY_AGE=10m` — events must not retry past the deadline.
- `MAX_INFLIGHT_PER_WORKER=50` — concurrent execution limit.
- `MAX_RETRY_RATE=200/s` — retry rate cap during incidents.

An event may have fewer than 4 attempts yet already exceed its business deadline. The policy must have a **terminal path** for this scenario.

## 6. Retry Queue TTL Is Not a Precision Timer

Queue `orders.retry.1` has `x-message-ttl=5000`:

~~~text
00:00.000  Message enqueued into retry.1
00:05.000  Message becomes eligible for TTL expiration
00:05.xxx  RabbitMQ cleans up/dead-letters to work.1 (may lag in practice)
00:05.yyy  Consumer on work.1 receives message if credit/capacity is available
~~~

RabbitMQ guarantees **expired messages are not delivered from the queue holding them**; however, cleanup and dead-lettering timing is not hard real-time. Observed delay equals:

\[
d_{observed} = d_{TTL} + d_{cleanup} + d_{DLX} + d_{queue\ wait} + d_{consumer\ dispatch}
\]

### 6.1. Head-of-Line Blocking with Per-Message TTL

~~~text
One retry queue, two messages:
[A: TTL=120s] [B: TTL=5s]
~~~

After 5 seconds, B has logically expired, yet while A remains unexpired at the head, B may **not be physically dead-lettered** until reaching the head of the queue or other cleanup conditions occur. Therefore, **one retry queue holding widely varying per-message TTLs** can delay a "5s retry" significantly.

**Solution:** Tier into **one fixed-TTL queue per delay bucket** (5s/30s/120s) or use a scheduler with a durable `nextAttemptAt`. This is why **multi-tier queues** have practical value.

### 6.2. Key Distinctions

| Concept | Is It a Retry Delay? | Why |
| --- | --- | --- |
| `x-message-ttl=30000` | Can be | Message waits 30s in retry queue before DLX |
| Per-message `expiration="30000"` | Can be | Mixed TTLs in one queue carry HOL risk |
| `x-expires=30000` | **No** | Deletes unused queue, does not DLX contents |
| Consumer sleeps 30s before NACK | Discouraged | Holds delivery unacked/consumer slot, timeout/ACK issues |
| `basicNack(requeue=true)` | **No** | Requeues almost immediately, no guaranteed backoff |
| `notBeforeUtc` in DB + scheduler | Yes | App controls readiness; requires scheduler/worker |
| Quorum delayed retry 4.3+ | Yes | Native broker mechanism, different semantics from DLX TTL |

## 7. Not Every Failure Should Traverse Every Tier

If a message lacks a required field or has an invalid signature, retrying after 5s, 30s, and 120s will not fix the payload. An **error classifier** should distinguish:

~~~mermaid
flowchart TD
    IN["Consumer receives event"] --> V{"Message valid?"}
    V -->|"No"| PARK["Immediate parking / business reject"]
    V -->|"Yes"| DO["Execute handler"]
    DO --> S{"Outcome?"}
    S -->|"Success"| ACK["Commit + ACK"]
    S -->|"Transient + budget left"| RET["Next retry stage"]
    S -->|"Permanent / budget exhausted"| PARK
    S -->|"UNKNOWN external outcome"| REC["Reconcile / idempotent retry"]
~~~

### 7.1. Failure Types Requiring Distinct Policies

| Failure | Examples | Strategy |
| --- | --- | --- |
| Transient | HTTP 503, DB deadlock | Increasing backoff, max N attempts |
| Rate limit | HTTP 429 with `Retry-After` | Honor `Retry-After` when contract permits, enforce cap |
| Permanent validation | Bad schema, invalid enum | Immediate parking + alert |
| Permanent business | Order already cancelled, insufficient permissions | Business rejection/compensation |
| Ambiguous | Payment gateway request timeout after possible charge | Query transaction status or idempotency key before retrying |
| Systemic | Region-wide downstream unavailability | Circuit breaker, pause intake/retries |

**Limitation of a static DAG:** If `work.0` has a static DLX pointing to `retry.1`, calling `basicReject(tag,false)` on `work.0` sends even **permanent errors** to `retry.1`. For immediate parking, the application needs an **alternate handoff path** (durable outbox/confirm-then-ACK) or a separate topology/flow coordinator; never assume RabbitMQ infers exception types.

## 8. What Does "Terminal" Mean and Why Use a Parking-Lot?

After retries, an event must reach an explainable final state:

~~~text
SUCCEEDED    - Business side effect committed, delivery ACKed.
PARKED       - Budget exhausted / permanent error, evidence preserved.
EXPIRED      - Business deadline exceeded; resolved to clear business state.
CANCELLED    - Workflow cancelled per business rules.
UNKNOWN      - Publish/side effect uncertain, undergoing reconciliation; NOT terminal.
~~~

A **parking-lot queue** is typically a durable queue with a dedicated consumer/monitor or retention policy adequate for investigation. It must not have a DLX routing back to work; otherwise "terminal" is just another name for a retry loop.

### 8.1. Responsibilities of the Parking Handler

- Record event ID, error type, last stage, timestamps, and trace IDs.
- Trigger alerts or tickets for SLA-impacting incidents.
- Define retention, access controls, and auditing.
- Permit **approved, rate-limited replays**, never infinite automated replays.
- Check idempotency and business state before replaying.
- Never log full sensitive payloads/PII.

## 9. Multi-Tier Graph and Observable Execution Flow

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant W0 as Work 0
    participant R1 as Retry 1 (5s)
    participant W1 as Work 1
    participant R2 as Retry 2 (30s)
    participant W2 as Work 2
    participant PK as Parking
    P->>W0: Publish eventId=evt-42
    W0-->>P: Publisher confirm ACK
    Note over W0: Consumer attempt 1 transient failure
    W0->>R1: Reject false -> DLX
    Note over R1: Wait message TTL 5s
    R1->>W1: Expired -> DLX
    Note over W1: Consumer attempt 2 fails
    W1->>R2: Reject false -> DLX
    Note over R2: Wait message TTL 30s
    R2->>W2: Expired -> DLX
    Note over W2: Consumer attempt 3 succeeds
    W2-->>W2: Commit DB then ACK
    Note over PK: Unused if attempt 3 succeeds
~~~

The publisher confirm here only confirms the initial publication; it does **not** confirm each DLX hop or business commit. Default broker DLX transfers have their own failure windows (covered later).

## 10. Java Client: Building a Multi-Tier Retry Topology

We use a single `direct exchange` and **eight queues**:

~~~text
work.0 -> retry.1(1s) -> work.1 -> retry.2(3s)
       -> work.2 -> retry.3(6s) -> work.3 -> parking
~~~

The **1s/3s/6s schedule is for the lab only** so you do not wait several minutes; in real deployments, swap in 5s/30s/120s based on SLA/capacity.

### 10.1. Queue Configuration per Stage

| Stage | Queue Name Suffix | TTL (lab) | DLX Routes To |
| ---: | --- | ---: | --- |
| 0 | `work.0` | None | `retry.1` |
| 1 | `retry.1` | 1000 ms | `work.1` |
| 2 | `work.1` | None | `retry.2` |
| 3 | `retry.2` | 3000 ms | `work.2` |
| 4 | `work.2` | None | `retry.3` |
| 5 | `retry.3` | 6000 ms | `work.3` |
| 6 | `work.3` | None | `parking` |
| 7 | `parking` | None | **No DLX** |

The core idea is that **work queues have no TTL**; only retry queues have `x-message-ttl`. When a work consumer fails, it calls `basicReject(tag,false)`. Retry queues have **no consumers**: messages sit there until TTL expires and the broker DLXs them to the next stage.

### 10.2. Complete Java Client Lab

The sample below requires Java 11+, `com.rabbitmq:amqp-client`, and a lab RabbitMQ at `localhost:5672`. It does not require policy admin privileges, though the user needs declare/bind/publish/consume permissions in the target vhost.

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

public final class MultiTierRetryLab {

    private static final String[] KEYS = {
        "work.0", "retry.1", "work.1", "retry.2",
        "work.2", "retry.3", "work.3", "parking"
    };

    private static final String[] NEXT = {
        "retry.1", "work.1", "retry.2", "work.2",
        "retry.3", "work.3", "parking", null
    };

    // null = no message TTL on work/parking.
    private static final Integer[] TTL_MILLIS = {
        null, 1_000, null, 3_000,
        null, 6_000, null, null
    };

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

        String suffix = UUID.randomUUID()
            .toString().replace("-", "");
        String exchange = "lab.tier." + suffix + ".route";
        String[] queues = new String[KEYS.length];

        // Separate publisher and consumer connections.
        try (Connection publisherConnection =
                 factory.newConnection("tier-lab-publisher");
             Connection consumerConnection =
                 factory.newConnection("tier-lab-consumer");
             Channel publisher =
                 publisherConnection.createChannel();
             Channel consumer =
                 consumerConnection.createChannel()) {

            publisher.exchangeDeclare(
                exchange, BuiltinExchangeType.DIRECT, true);

            for (int i = 0; i < KEYS.length; i++) {
                String queue =
                    "lab.tier." + suffix + "." + KEYS[i];
                queues[i] = queue;

                Map<String, Object> options = new HashMap<>();
                options.put("x-queue-type", "classic");

                if (TTL_MILLIS[i] != null) {
                    options.put(
                        "x-message-ttl", TTL_MILLIS[i]);
                }

                if (NEXT[i] != null) {
                    options.put(
                        "x-dead-letter-exchange", exchange);
                    options.put(
                        "x-dead-letter-routing-key", NEXT[i]);
                }

                publisher.queueDeclare(
                    queue, true, false, false, options);
                publisher.queueBind(queue, exchange, KEYS[i]);
            }

            // Four work stage consumers; no consumers
            // on retry queues or terminal parking.
            consumer.basicQos(1);
            for (int index : new int[]{0, 2, 4, 6}) {
                String stage = KEYS[index];
                String queue = queues[index];

                consumer.basicConsume(
                    queue,
                    false, // manual ACK
                    (tag, delivery) -> {
                        String event = new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8);
                        System.out.println(
                            "ATTEMPT stage=" + stage
                            + " event=" + event
                            + " redelivered="
                            + delivery.getEnvelope().isRedeliver());

                        // Simulate transient error at every stage.
                        // NACK(requeue=true) would skip DLX route,
                        // so use reject(requeue=false).
                        consumer.basicReject(
                            delivery.getEnvelope()
                                .getDeliveryTag(), false);
                    },
                    tag -> System.err.println(
                        "Consumer cancelled: " + tag)
                );
            }

            publisher.confirmSelect();

            AtomicBoolean returned = new AtomicBoolean(false);
            publisher.addReturnListener(ret -> {
                returned.set(true);
                System.err.println(
                    "PUBLISH RETURN: " + ret.getReplyText());
            });

            String eventId = "evt-" + UUID.randomUUID();
            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .deliveryMode(2)
                    .messageId(eventId)
                    .contentType("text/plain")
                    .build();

            publisher.basicPublish(
                exchange, "work.0", true, properties,
                eventId.getBytes(StandardCharsets.UTF_8));

            publisher.waitForConfirmsOrDie(10_000);
            if (returned.get()) {
                throw new IllegalStateException(
                    "Initial event was unroutable");
            }

            long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(45);

            GetResponse terminal = null;
            while (System.nanoTime() < deadline) {
                terminal = publisher.basicGet(
                    queues[7], false);
                if (terminal != null) {
                    break;
                }
                Thread.sleep(200L);
            }

            if (terminal == null) {
                // Keep lab resources for learner inspection.
                throw new IllegalStateException(
                    "No parking event observed; suffix="
                    + suffix);
            }

            String body = new String(
                terminal.getBody(),
                StandardCharsets.UTF_8);

            System.out.println("PARKED event=" + body);
            System.out.println(
                "x-death="
                + terminal.getProps()
                    .getHeaders().get("x-death"));

            publisher.basicAck(
                terminal.getEnvelope()
                    .getDeliveryTag(), false);

            // Delete ONLY this lab run's UUID resources
            // after terminal has been successfully ACKed.
            for (String queue : queues) {
                publisher.queueDelete(queue);
            }
            publisher.exchangeDelete(exchange);

            System.out.println(
                "PASS: four attempts, three retry tiers, parked");
        }
    }
}
~~~

### 10.3. Why Does the Program Check Parking via `basicGet`?

It is a convenient way to verify the outcome in a lab without spinning up a long-lived parking consumer. The parking queue **has no `x-expires`**, so `basicGet` polling does not distort queue TTL measurements.

In production, parking usually has a dedicated consumer/monitor, retention, and replay workflows. Do not poll a queue with millions of messages via one-by-one `basicGet` to build a dashboard.

### 10.4. Why Use Two Connections?

The publisher handles confirm callbacks and reads parking on one connection. Consumer handlers use a separate channel for `basicReject`. During resource alarms, a publishing connection can be blocked by the broker while a consumer-only connection can keep ACKing/NACKing and draining backlogs.

A Java Client Channel **must not be shared arbitrarily across multiple publishing threads**. The example uses one publisher thread and client-library callbacks to prevent frame interleaving.

### 10.5. Expected Output

~~~text
ATTEMPT stage=work.0 event=evt-... redelivered=false
ATTEMPT stage=work.1 event=evt-... redelivered=false
ATTEMPT stage=work.2 event=evt-... redelivered=false
ATTEMPT stage=work.3 event=evt-... redelivered=false
PARKED event=evt-...
x-death=[..., reason=expired, reason=rejected, ...]
PASS: four attempts, three retry tiers, parked
~~~

Delays typically hover near 1s, then 3s, then 6s, though **they may be longer** due to RabbitMQ cleanup, CPU, I/O, and consumer dispatch. Do not claim callbacks fire at the exact `1,000 ms` mark.

### 10.6. Lab Limitations and Safety

- Produces only **one** small event, no load generator.
- Messages and queues are durable/persistent for illustration, yet this does **not** test node loss or DLX transfer guarantees.
- The app has no database/outbox/idempotency; hence this is a **routing lab**, not a production delivery system.
- A timeout preserves the UUID queues for inspection; do not delete queues with pending messages.
- Reading terminal via `basicGet` and ACKing only concludes the lab—it proves no external business effect.
- Critical business events need transaction state and reconciliation in case a DLX hop fails.
- Admin scripts/tools can inspect effective bindings in the lab, but never run queue-deletion commands on a production vhost.

## 11. Java Client: Succeeding at an Arbitrary Stage

In the lab, every callback intentionally rejects so the message traverses the full path. In reality, any work stage can succeed:

~~~java
long tag = delivery.getEnvelope().getDeliveryTag();

try {
    // Business transaction with inbox/idempotency.
    billingService.applyOnce(
        delivery.getProperties().getMessageId(),
        delivery.getBody());

    // ACK ONLY after the transaction has COMMITTED.
    channel.basicAck(tag, false);
} catch (RetryableBusinessException retryable) {
    // Move to next retry tier via the
    // current work stage queue's DLX.
    channel.basicReject(tag, false);
}
~~~

This snippet is a **callback skeleton**: `billingService` and `RetryableBusinessException` must be defined. Never catch all exceptions and blindly reject; permanent errors need a dedicated parking route.

### 11.1. What If It Succeeds at work.1?

After `work.0` rejects, the message goes to `retry.1`. After TTL, it arrives at `work.1`; the consumer commits and ACKs. It **never reaches `retry.2`**. Total waiting consists of only 1 tier: 5 seconds in the illustrative production config.

### 11.2. Reject to Retry Only When the Source Queue Has a Valid DLX

If the work queue lacks an effective DLX, `basicReject(tag,false)` can **drop** the message. Topology must be provisioned/validated before consumers receive traffic. A unit test that only mocks handler exceptions without verifying broker bindings will miss this critical bug.

## 12. Spring AMQP: Declaring Multi-Tier Topology

Spring Boot with `spring-boot-starter-amqp` can declare exchanges, queues, and bindings via `Declarables`. This example retains the same 8-queue DAG, using short 1s/3s/6s delays **strictly for the lab**.

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiTierRetryTopology {

    @Bean
    Declarables retryTopology() {
        String name = "lab.spring.retry.route";
        DirectExchange route =
            new DirectExchange(name, true, false);

        Queue w0 = QueueBuilder
            .durable("lab.spring.retry.work.0")
            .deadLetterExchange(name)
            .deadLetterRoutingKey("retry.1")
            .build();

        Queue r1 = QueueBuilder
            .durable("lab.spring.retry.retry.1")
            .ttl(1_000)
            .deadLetterExchange(name)
            .deadLetterRoutingKey("work.1")
            .build();

        Queue w1 = QueueBuilder
            .durable("lab.spring.retry.work.1")
            .deadLetterExchange(name)
            .deadLetterRoutingKey("retry.2")
            .build();

        Queue r2 = QueueBuilder
            .durable("lab.spring.retry.retry.2")
            .ttl(3_000)
            .deadLetterExchange(name)
            .deadLetterRoutingKey("work.2")
            .build();

        Queue w2 = QueueBuilder
            .durable("lab.spring.retry.work.2")
            .deadLetterExchange(name)
            .deadLetterRoutingKey("retry.3")
            .build();

        Queue r3 = QueueBuilder
            .durable("lab.spring.retry.retry.3")
            .ttl(6_000)
            .deadLetterExchange(name)
            .deadLetterRoutingKey("work.3")
            .build();

        Queue w3 = QueueBuilder
            .durable("lab.spring.retry.work.3")
            .deadLetterExchange(name)
            .deadLetterRoutingKey("parking")
            .build();

        Queue parking = QueueBuilder
            .durable("lab.spring.retry.parking")
            .build();  // No deadLetterExchange.

        return new Declarables(
            route, w0, r1, w1, r2, w2, r3, w3, parking,
            BindingBuilder.bind(w0)
                .to(route).with("work.0"),
            BindingBuilder.bind(r1)
                .to(route).with("retry.1"),
            BindingBuilder.bind(w1)
                .to(route).with("work.1"),
            BindingBuilder.bind(r2)
                .to(route).with("retry.2"),
            BindingBuilder.bind(w2)
                .to(route).with("work.2"),
            BindingBuilder.bind(r3)
                .to(route).with("retry.3"),
            BindingBuilder.bind(w3)
                .to(route).with("work.3"),
            BindingBuilder.bind(parking)
                .to(route).with("parking")
        );
    }
}
~~~

### 12.1. Why Spring `QueueBuilder.ttl()` Differs from `expires()`

- `QueueBuilder.ttl(3000)` sets `x-message-ttl=3000`: messages in the retry queue expire after that time and dead-letter.
- `QueueBuilder.expires(3000)` sets `x-expires=3000`: the **unused queue itself** can be deleted, **without dead-lettering its contents**.

This is a very common misconfiguration that wipes out retry queues along with their waiting messages.

### 12.2. Notes on Redeclaring Resources

`x-message-ttl`, `x-dead-letter-exchange`, and routing keys are optional queue arguments. If a queue already exists with different arguments, `queueDeclare`/RabbitAdmin can hit `PRECONDITION_FAILED`. Never delete a queue holding a backlog just to adjust retry seconds; production should manage TTL/DLX via **policies** with an owner, canary, and migration plan.

### 12.3. Decouple Topology and Deployment from Business Handlers

To change delays from 1s/3s/6s to 5s/30s/120s, modifying Java constants is not enough if queues already exist. Account for effective policies, queue-name versioning, or migration; changing `x-` arguments does not automatically alter live queues.

## 13. Spring AMQP: Per-Stage Consumer Manual ACK/Reject

Spring Boot YAML for the lab:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: change-in-lab
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
~~~

**Do not use example credentials in production**; use secrets/TLS and per-vhost permissions.

### 13.1. Illustrative Listener

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class RetryStageListener {

    private final OrderProcessor processor;

    public RetryStageListener(OrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        queues = {
            "lab.spring.retry.work.0",
            "lab.spring.retry.work.1",
            "lab.spring.retry.work.2",
            "lab.spring.retry.work.3"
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

        try {
            processor.applyOnce(eventId, message.getBody());
            channel.basicAck(tag, false);
        } catch (RetryableException transientFailure) {
            // Retry path depends on WHICH QUEUE received it:
            // work.0 -> retry.1 ... work.3 -> parking.
            channel.basicReject(tag, false);
        } catch (PermanentException permanentFailure) {
            // Conservative DEMO policy: still traverses the finite
            // DAG to parking, avoiding staying unacked.
            // Production should park immediately via durable handoff.
            System.err.println(
                "PERMANENT eventId=" + eventId
                + " reason=" + permanentFailure.getMessage());
            channel.basicReject(tag, false);
        }
    }

    public interface OrderProcessor {
        void applyOnce(String eventId, byte[] body);
    }

    public static class RetryableException
            extends RuntimeException {
        public RetryableException(String detail) {
            super(detail);
        }
    }

    public static class PermanentException
            extends RuntimeException {
        public PermanentException(String detail) {
            super(detail);
        }
    }
}
~~~

### 13.2. Note on the Permanent Exception Branch

The code above uses a **conservative lab policy**: even permanent errors receive `basicReject(false)` into the fixed DAG to eventually land in parking. While suboptimal for permanent errors, it cleanly **settles the delivery** and avoids pretending a reject on `work.0` magically jumps straight to parking. Production should park immediately using a verified terminal handoff.

Two safer implementation approaches:

1. **Simple static DAG**: all failures reject through the tiers to parking; permanent errors also traverse tiers (suboptimal yet finite, easy for labs).
2. **Durable terminal handoff**: consumer persists parking/outbox state, dispatcher publishes to parking with confirms/returns, and ACKs the original only after durable handoff. On unknown-outcome exceptions, hold/reconcile state instead of dropping.

### 13.3. Spring `AUTO` Is Not AMQP `autoAck=true`

Spring listener `AcknowledgeMode.AUTO` ACKs after the listener succeeds per container semantics. Under AMQP `autoAck=true`, the broker considers the delivery accepted before the handler proves completion. The example uses `MANUAL` to demonstrate precise ACK/reject after business actions.

If a service dispatches asynchronously and returns immediately, use the framework's async acknowledgement semantics; never ACK prior to transaction commit.

## 14. Alternative Approach: One Work Queue and Retry Buckets

In practice, some teams prefer **one work queue** instead of `work.0`/`work.1`/`work.2`/`work.3`. Then the consumer must consult **attempt state** to pick the next wait tier.

~~~mermaid
flowchart LR
    P["Publisher"] --> W["orders.work"]
    W --> C["Consumer + Retry policy"]
    C -->|"Retryable fail 1"| B1["retry.5s"]
    C -->|"Retryable fail 2"| B2["retry.30s"]
    C -->|"Retryable fail 3"| B3["retry.120s"]
    B1 -->|"TTL -> DLX"| W
    B2 -->|"TTL -> DLX"| W
    B3 -->|"TTL -> DLX"| W
    C -->|"Success"| A["Commit + ACK"]
    C -->|"Permanent / budget exhausted"| PK["Parking"]
~~~

### 14.1. Advantages

- Only one queue holds **work deliveries**: simpler consumer, prefetch, and concurrency management.
- Buckets can be chosen dynamically by exception type, `Retry-After`, or remaining deadline.
- Retry budgets can be adjusted via policy/business logic without adding work queues.

### 14.2. Disadvantages

- `orders.work ↔ retry.*` is an **intentional DLX cycle**; a verified **budget** and terminal route are mandatory.
- The consumer **cannot simply call `basicReject(tag,false)` and expect a static DLX on the work queue to select different buckets**.
- To pick buckets, the application must **republish** the event to the matching exchange/routing key, or write a durable retry intent for a dispatcher.
- Republish + consumer ACK is not atomic: loss/duplicate windows exist.
- Modifying payload/headers or `messageId` must never corrupt business event identity.

### 14.3. Comparison Table

| Requirement | Multi-Work-Stage DAG | One Work Queue + Retry Buckets |
| --- | --- | --- |
| Finiteness enforced by topology | **Yes** (if bindings are right) | No, requires business state |
| Fewer queues | No | **Yes**, 1 work + N retries |
| Dynamic delay per error | Limited | Flexible |
| Simple for demos | **Yes** | Needs dispatcher/outbox |
| Immediate parking on permanent error | Needs separate route | Coordinator can select directly |
| Change max attempts at runtime | Usually alters graph | Can change app policy |
| DLX cycle risk | Low when graph is a DAG | **Requires explicit control** |

## 15. Dispatcher Selecting Retry Tier from Business Attempts

A safe approach is persisting **attempt state** in a database rather than relying solely on RabbitMQ headers.

### 15.1. Reference Schema

~~~sql
CREATE TABLE event_processing_state (
    consumer_name      VARCHAR(100) NOT NULL,
    event_id           VARCHAR(100) NOT NULL,
    attempt_count      INTEGER NOT NULL,
    status             VARCHAR(30) NOT NULL,
    next_attempt_at    TIMESTAMP NULL,
    last_error_class   VARCHAR(100) NULL,
    updated_at         TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE retry_outbox (
    id                 VARCHAR(100) PRIMARY KEY,
    event_id           VARCHAR(100) NOT NULL,
    destination        VARCHAR(120) NOT NULL,
    payload_ref        VARCHAR(250) NOT NULL,
    status             VARCHAR(30) NOT NULL,
    created_at         TIMESTAMP NOT NULL
);
~~~

`event_processing_state` is the durable source of truth for the budget, and `retry_outbox` preserves forwarding intent across process crashes. Real applications need indexes on `status/next_attempt_at`, retention, leases/fencing, and payload encryption for sensitive data.

### 15.2. Upper-Bounded State Machine

~~~text
MAX_ATTEMPTS = 4
RETRY_DELAYS = [5s, 30s, 120s]

OnDelivery(eventId):
  BEGIN DB TRANSACTION
    lock state by (consumerName, eventId)
    if already SUCCEEDED/PARKED:
      COMMIT
      ACK duplicate
      return

    if businessDeadlineExpired:
      persist terminal EXPIRED + outbox notification
      COMMIT
      ACK after durable handoff
      return

    increment durable attempt_count under lock
    state = PROCESSING
  COMMIT

  try business operation with idempotency:
    persist SUCCEEDED durably
    ACK
  catch Transient:
    if attempt_count < MAX_ATTEMPTS:
      tier = RETRY_DELAYS[attempt_count - 1]
      durably persist WAITING + nextAttemptAt
      insert retry_outbox(destination=retryBucket(tier))
    else:
      durably persist PARK_PENDING
      insert retry_outbox(destination=parking)
    COMMIT
    ACK original only after durable ownership has moved
  catch Permanent:
    durably create PARK_PENDING + outbox intent
    ACK after durable handoff
~~~

This is **responsibility pseudocode**, not a complete production atomic algorithm. Clearly design DB transaction boundaries, recovery when crashing in `PROCESSING`, dispatcher leasing, and marking intents `CONFIRMED`.

**One subtle point:** If the consumer ACKs the original after writing the retry intent to the DB, and the dispatcher loses its RabbitMQ connection, the event is **not lost** because the durable outbox retains forwarding responsibility. If you only put the event into an in-memory `LinkedBlockingQueue` and ACKed, a crash would lose it.

### 15.3. Explicit Bucket Selection Function

~~~java
import java.time.Duration;

public final class RetrySchedule {
    public static Duration delayAfterFailure(int attempt) {
        switch (attempt) {
            case 1: return Duration.ofSeconds(5);
            case 2: return Duration.ofSeconds(30);
            case 3: return Duration.ofSeconds(120);
            default:
                throw new IllegalArgumentException(
                    "No retry after attempt " + attempt);
        }
    }

    public static String retryRoutingKey(int attempt) {
        switch (attempt) {
            case 1: return "retry.5s";
            case 2: return "retry.30s";
            case 3: return "retry.120s";
            default: return "parking";
        }
    }
}
~~~

This function illustrates **3 retry tiers after 3 failed attempts**. When `attempt=4` fails, it routes to `parking`. If a downstream API returns `Retry-After=60s`, enforce a clear contract: pick the 120s bucket, use a dynamic scheduler, or defer until the requested time—never silently pick 30s and violate the rate limit.

### 15.4. Handoff Example Using RabbitTemplate with Publisher Confirms

A dispatcher backed by a durable outbox can publish **one intent** to the retry exchange:

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class RetryIntentSender {

    private final RabbitTemplate template;

    public RetryIntentSender(RabbitTemplate template) {
        this.template = template;
    }

    public void sendAttempt(
            String eventId,
            String json,
            String destinationKey) throws Exception {

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(
            MessageProperties.CONTENT_TYPE_JSON);
        props.setDeliveryMode(
            org.springframework.amqp.core.MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
            json.getBytes(StandardCharsets.UTF_8), props);

        CorrelationData correlation = new CorrelationData(
            UUID.randomUUID().toString());

        template.send(
            "orders.retry.entry", destinationKey,
            message, correlation);

        var confirm = correlation.getFuture()
            .get(5, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Retry publication NACK: " + confirm.getReason());
        }
        if (correlation.getReturn() != null) {
            throw new IllegalStateException(
                "Retry publication returned / unroutable");
        }
    }
}
~~~

**Limitations:** This is an **illustrative helper** assuming Spring AMQP is configured with `publisher-confirm-type=correlated`, `publisher-returns=true`, and `mandatory=true`. It omits DB outbox transactions and `UNKNOWN` handling. If the future times out or throws, **do not conclude the broker definitely did not receive it**: keep the intent and retry with the stable event ID. At high publish rates, avoid synchronous waiting per message inside consumer handlers; dispatchers need bounded asynchronous confirms, correlation, timeouts, and backpressure.

`orders.retry.entry` in the sample is an exchange the application must create and bind to `retry.5s`, `retry.30s`, `retry.120s`, and `parking` with matching routing keys. Do **not** confuse this exchange with the retry queues' DLX (which returns messages to the work queue).

## 16. Bucket-Style Retry Queues: Topology to Provision

One work queue and three retry queues can be provisioned as:

~~~text
orders.work.exchange -- key work --> orders.work

orders.retry.entry -- key retry.5s   --> orders.retry.5s
orders.retry.entry -- key retry.30s  --> orders.retry.30s
orders.retry.entry -- key retry.120s --> orders.retry.120s
orders.retry.entry -- key parking    --> orders.parking

orders.retry.5s:
  x-message-ttl=5000
  x-dead-letter-exchange=orders.work.exchange
  x-dead-letter-routing-key=work

orders.retry.30s:
  x-message-ttl=30000
  x-dead-letter-exchange=orders.work.exchange
  x-dead-letter-routing-key=work

orders.retry.120s:
  x-message-ttl=120000
  x-dead-letter-exchange=orders.work.exchange
  x-dead-letter-routing-key=work

orders.parking:
  durable, no retry DLX
~~~

The work queue consumer **does not need non-requeue NACKs to select buckets**. It writes a durable retry intent, ACKs the original after handoff, and the dispatcher publishes the intent to `orders.retry.entry`. Retry queues have **no consumers** so messages wait for TTL.

### 16.1. Do Not Configure Two Competing Retry Mechanisms Simultaneously

If the work queue has a static DLX to `orders.retry.5s` **and** the consumer also republishes to `orders.retry.30s` and NACKs no-requeue on the original, you can accidentally create **two copies**. Every failure must have **one owner of the retry decision**:

- **Broker-managed DAG**: consumer rejects false, broker DLX advances to the next stage.
- **Application-managed dispatcher**: consumer records retry intent, ACKs original after durable handoff; never simultaneously reject to broker dead-letter.

Both patterns can coexist in a large system for **different message classes**, provided they are cleanly separated to prevent double-dispatching the same event.

## 17. Attempt Counts: Do Not Rely Solely on `x-death`

RabbitMQ records `x-death` on AMQP 0-9-1 messages when dead-lettered. History is compacted per **queue/reason** pair.

In a multi-tier DAG:

~~~text
work.0 reject => {queue=work.0, reason=rejected}
retry.1 TTL  => {queue=retry.1, reason=expired}
work.1 reject => {queue=work.1, reason=rejected}
retry.2 TTL  => {queue=retry.2, reason=expired}
...
~~~

With **4 business attempts**, `x-death` can contain **7 events** (4 rejected on work queues + 3 expired on retry queues), not attempts=7.

### 17.1. Headers to Inspect

| Field | Meaning |
| --- | --- |
| `x-death[].queue` | Queue where the death event occurred |
| `x-death[].reason` | `rejected`, `expired`, `maxlen`, `delivery_limit` |
| `x-death[].count` | Number of death events for that queue + reason |
| `x-first-death-*` | First dead-letter event |
| `x-last-death-*` | Most recent dead-letter event |
| `original-expiration` | Original per-message TTL if present, per applicable metadata |
| `redelivered` | Broker indicator that the message was redelivered |
| `messageId`/business event ID | Application-managed business correlation key |

`x-death` does **not** count consumer crashes before ACK, `basicNack(requeue=true)`, or new publications from publisher retries. Thus never treat `x-death[0].count` as the complete retry budget. Messages traversing a DLX may also have their `expiration` property **stripped** by the broker so the original TTL does not re-expire in the next queue.

### 17.2. `redelivered` Proves Nothing About Business Attempts

At `work.1`, the very first delivery of the **same broker message** arriving via DLX may carry flags differing from application expectations. Generally, `redelivered` is delivery/requeue metadata, **not** business attempt count. Application logs tracking stage/routing key and event ID are the reliable source for attempt counts.

## 18. Publisher Confirms, Consumer ACK, and DLX Do Not Form a Transaction

Suppose a consumer fails on event A and picks the 30s retry bucket:

~~~text
Consumer receives A
  -> publishes A to retry.30s
  -> publisher confirm ACK
  -> ACKs original work delivery
~~~

Two critical windows exist:

| Window | Possibility | Consequence |
| --- | --- | --- |
| Retry received by broker, confirm lost | Publisher sees UNKNOWN and retries | Can create **duplicate retry messages** |
| Retry confirmed, original ACK lost | Original redelivers while retry copy exists | **Two consumers may process the same event** |
| Original ACKed before retry is durable | Process crashes between steps | **Lost event** |
| At-most-once retry DLX hits unavailable target | Message dropped at internal hop | **Lost event** despite initial publish ACK |

**Conclusion:** Confirm + ACK is not a two-phase commit across two queues. For critical business operations, use **transactional outbox + inbox/idempotency** or an equivalent durable coordinator.

### 18.1. Consumer Inbox

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Inside the handler transaction, check/insert the unique key and update business state. If an event is redelivered or a retry creates another copy with the same event ID, the consumer does not repeat side effects. For external payment APIs, downstream idempotency keys and reconciliation are still required because the DB inbox does not atomically cover external side effects.

### 18.2. "Unknown" Is Not "NACK"

If a confirm times out, the broker **may already have received the message**. Neither delete the outbox row nor mark it SENT; store UNKNOWN/RETRYABLE and retry using the **same business event ID**, a new attempt ID, and bounded backoff.

## 19. Safety of Dead-Letter Transfers

RabbitMQ dead-lettering is an **internal broker republish**. Default classic sources or quorum queues with `at-most-once` DLX can lose messages when the destination exchange/queue is unavailable, unroutable, or lacks quorum. A **logically sound retry DAG** does not solve transport failures between hops.

### 19.1. Quorum At-Least-Once Dead-Lettering

Quorum queues offer an `at-least-once` DLX option: the source retains dead-letter messages and an internal worker publishes to the target using confirms, removing from source only upon confirmation. Configure per supported version:

- `dead-letter-strategy=at-least-once`.
- `overflow=reject-publish` (instead of default `drop-head`).
- Valid `dead-letter-exchange` and bindings to the target queue.
- `stream_queue` feature flag if required by version.
- Source/target capacity and monitoring for pending dead letters.

Example policy scoped strictly to **quorum** queues:

~~~bash
rabbitmqctl set_policy qq-reliable-dlx \
  '^orders[.]qq[.]' \
  '{"dead-letter-strategy":"at-least-once","overflow":"reject-publish","dead-letter-exchange":"orders.retry.dlx"}' \
  --apply-to quorum_queues \
  --priority 10
~~~

Never apply this cluster-wide without verifying exchanges and routing keys. Changing strategy or overflow while unconfirmed dead letters are pending can drop queued data; use a runbook and canary.

### 19.2. At-Least-Once Can Duplicate

If the source publishes to the target and the target confirms, yet the confirmation is lost, the source may retry. Thus **at-least-once** lowers message-loss risk at hops yet does **not** make the system exactly-once; target consumers still need idempotency.

### 19.3. Capacity When Target Is Unavailable

A quorum at-least-once DLX source retains expired/rejected messages while the target fails to confirm, increasing disk/memory usage. Monitor pending counts, DLX target availability, resource alarms, and length/overflow policies; never hastily flip strategies to "drain the queue".

## 20. RabbitMQ 4.3+: Quorum Native Delayed Retry Instead of Multiple TTL Queues

RabbitMQ **4.3** added **native delayed retry** for quorum queues: returned messages stay in an internal delayed state instead of moving across multiple TTL/DLX queues. This is a strong alternative for many transient-retry workloads.

Example policy:

~~~bash
rabbitmqctl set_policy qq-delayed-retry \
  '^orders[.]qq[.]' \
  '{"delayed-retry-type":"all","delayed-retry-min":1000,"delayed-retry-max":30000}' \
  --apply-to quorum_queues \
  --priority 10
~~~

Values are in **milliseconds**. The broker applies **linear backoff** driven by `delivery-count`:

\[
delay = \min(minDelay \times deliveryCount,\ maxDelay)
\]

With `minDelay=1000ms` and `maxDelay=30000ms`: 1s, 2s, 3s... capped at 30s as delivery-count rises.

### 20.1. Major `basic.nack` Pitfall Since 4.3+

Since RabbitMQ 4.3:

| Action | `x-acquired-count` | `x-delivery-count` |
| --- | :---: | :---: |
| Message delivered / acquired | Increments | Not necessarily |
| AMQP 0-9-1 `basic.nack` | Increments | **Does not increment** |
| AMQP 0-9-1 `basic.reject` | Increments | **Increments** |
| Consumer crash / connection loss | Increments | **Increments** |

From 4.3 onward, quorum `delivery-limit` is based on **delivery-count**, so `basicNack(requeue=true)` can repeat without advancing the failure counter. Delayed retry type `all` can still delay returned messages, yet **you cannot assume delays grow linearly across `basic.nack` calls** if `delivery-count` does not increase.

RabbitMQ 4.0+ has a default quorum delivery limit of **20**. For older releases, read the documentation for your deployed version rather than applying 4.3 counter rules to 4.2.

### 20.2. Why Native Delayed Retry Does Not Eliminate Retry Budgets

- Permanently invalid payloads still need parking or business rejection.
- Exceeding business deadlines must still terminate.
- Publisher retries can still create logical duplicates.
- Consumer side effects still require idempotency.
- Repeatedly returning a message still incurs cost even without DLX.
- Quorum queue requirements and resource constraints still apply.

### 20.3. When to Choose Multi-Tier TTL/DLX?

- Need compatibility with classic queues or RabbitMQ versions prior to 4.3.
- Want **fixed delay tiers** independent of quorum `delivery-count`.
- Want explicit stage queues for auditing/visibility.
- Want a DAG whose finiteness is proven by topology.

Native quorum retry is generally simpler and avoids DLX rewrites and several failure windows; avoid spinning up dozens of TTL queues when native features already meet your requirements.

## 21. How Retries Alter Event Processing Order

Suppose events A then B for the same `orderId` are enqueued into the work queue:

~~~text
A = OrderCreated(orderId=O-10, version=1)
B = OrderPaid(orderId=O-10, version=2)
~~~

A fails and enters the 30-second retry queue; B can still be processed immediately by the consumer.

~~~mermaid
sequenceDiagram
    participant Q as Work queue
    participant C as Consumer
    participant R as Retry tier 30s
    participant DB as Business DB
    Q-->>C: A(version=1)
    C->>R: A transient failure -> retry
    Q-->>C: B(version=2)
    C->>DB: Without version check, B can commit before A
    Note over R: Message TTL 30s
    R->>Q: A returns after delay
    Q-->>C: A(version=1) received again
    C->>DB: Version validation + idempotency
~~~

**Multi-tier retries preserve neither global FIFO nor commit order.** Delayed events can be overtaken by newer ones. Never use retry queues for strict per-aggregate ordering without a business version gate.

### 21.1. Options When Ordering Matters

- **Version guard:** apply an event only if `aggregateVersion` matches; defer early events durably.
- **Per-key serial worker:** route all events for an entity key to the same partition/queue, while still handling retries explicitly.
- **Single Active Consumer + prefetch=1:** reduces contention, yet still cannot solve ordering once A leaves the work queue for retry while B stays behind.
- **Durable parked predecessor state:** hold B until A succeeds or the workflow decides to skip/cancel A.
- **Compensation/business reconciliation:** when eventual consistency is acceptable instead of strict seriality.

Never substitute priority values for business versions: priority schedulers do not enforce the invariant "version 1 must commit before version 2".

## 22. Capacity Planning for Retry Tiers

Retry queues can grow larger than the work queue itself. During a prolonged incident, every failing event flows into the 5s tier, then 30s, then 120s; **queued message counts** can surge dramatically.

### 22.1. Estimating Backlog

If `λ=200 events/s` enter a 120-second retry tier with no consumer (by design for delay), steady-state message count is roughly:

\[
N \approx \lambda \times d = 200 \times 120 = 24{,}000
\]

With an average body of 16 KiB, logical payloads alone are roughly:

\[
24{,}000 \times 16\ \text{KiB} = 375\ \text{MiB}
\]

This excludes metadata, disk write amplification, quorum replicas, indices, headers, queue overhead, and bursts. Treat this as a sizing estimate, **not an exact broker disk figure**.

### 22.2. Factors for Choosing TTLs and Tier Counts

| Factor | Question |
| --- | --- |
| Downstream recovery time | Do 503s usually last 2s or 10 minutes? |
| Rate limits | Is there a `Retry-After` or request budget? |
| Payload bytes | Is each event 1 KiB or 10 MiB? |
| Max retry age | Are business commands still valid after 15 minutes? |
| Failure rate | Can 0.1% or 100% of events retry during an outage? |
| Quorum replica count | By what factor do disk writes multiply across replicas/storage? |
| DLX throughput | Can each routing hop lag when the broker is overloaded? |
| Parking retention | Does someone process the DLQ after incidents? |
| Duplicate sensitivity | Are idempotency keys/inboxes in place? |

### 22.3. Mitigating Retry Storms

- Bound consumer concurrency and prefetch to downstream capacity.
- Use a circuit breaker to pause calls during widespread failures.
- Have dispatchers publish attempts via token buckets and bounded in-flight confirms.
- Apply jitter or hash-distribute events across buckets by event ID.
- On broker `connection.blocked`, pause dispatchers and retain attempts in the outbox.
- Do not drain all retry queues at once right when downstream recovers.
- Enforce max age limits and terminal parking once events expire.

### 22.4. When Retry Tiers Wait Without Consumers

Seeing zero consumers on `retry.30s` is **expected**, since messages wait for TTL and move via DLX. However, seeing zero consumers on `orders.work` or `orders.parking` for long periods may signal an operational incident (depending on policy). Monitoring must distinguish queue roles to avoid false alerts.

## 23. Observability: Look Beyond Retry Queue Message Counts

| Metric / Signal | Role |
| --- | --- |
| `retry_enqueued_total{tier}` | Events entering each tier |
| `retry_expired_total{tier}` | Messages expired/dead-lettered to the next tier |
| `work_attempts_total{stage,result}` | Success/failure counts per stage |
| `retry_oldest_age_seconds{tier}` | Events waiting longer than expected |
| `parking_ready` / `parking_oldest_age` | Backlog requiring intervention |
| `outbox_pending_count` | Intents not yet broker-confirmed |
| `outbox_unknown_count` | Publish outcomes still uncertain |
| `publisher_confirm_latency_seconds` | Slow broker acceptance |
| `consumer_redelivered_total` | Broker redeliveries from requeue/crash |
| `inbox_duplicate_total` | Already-processed logical events re-received |
| `dlx_transfer_failures_total` | Unavailable DLX target/misrouting |
| `quorum_dead_letter_pending` | Source still retaining unconfirmed dead letters |
| `broker_memory_used` / `disk_free` | Resource pressure from backlog |

Metric names here are **design suggestions**, not claims that RabbitMQ exports every name built-in. Combine the broker Prometheus plugin/Management API with application OpenTelemetry, logging, and metrics.

### 23.1. What Should Structured Logs Include?

~~~text
service=billing
eventId=evt-123
attemptId=attempt-03
queue=orders.work.2
logicalAttempt=3
retryTier=retry.120s
lastErrorCategory=DOWNSTREAM_503
redelivered=false
xLastDeathReason=expired
decision=RETRY_OR_PARK
~~~

`eventId` is great for tracing, yet **never use it as a Prometheus label** (unbounded cardinality). Never log payment tokens, credentials, or full payloads containing personal data in DLQ telemetry.

### 23.2. Tiered Alerting

- Warning when retry tiers grow while success rates drop.
- Critical when oldest retry age nears SLAs or business deadlines.
- Critical when the parking queue grows rapidly with no active owner.
- Alert on outbox UNKNOWN/pending staying stuck too long.
- Alert on missing DLX targets, unavailable queue quorums, or blocked publishers.
- Alert when retry/parking disk usage approaches `disk_free_limit`.
- Alert when retry attempt counts exceed policy or a hot requeue loop appears.

## 24. Runbook When Retries Overload the System

### Step 1 — Identify the Failure Type

Is it HTTP 503/429, database timeouts, schema errors, or permanent business violations? If every event gets a 503, it is likely an outage rather than independent bad messages.

### Step 2 — Throttle at the Source

Lower publisher/dispatcher rates, concurrency, and prefetch. Do not enable infinite `requeue=true` to "push failures back to the queue". For accepted business events, keep them safely in a durable outbox.

### Step 3 — Inspect Each Tier

Check message counts/ages, ingress/egress, queue TTLs, DLX routing, work consumer counts, and ACK rates. Compare event flow from `work.0` through `retry.1`, `retry.2`, `retry.3`, and `parking`.

### Step 4 — Verify Effective Topology

Audit exchange types, bindings, queue arguments, effective policies, vhosts, and target queue existence. A typo routing `retry.3` → `retry.2` creates a backward edge, making retries infinite.

### Step 5 — Check DLX Delivery Safety

If a retry tier fails to drain after TTL, check head-of-line cleanup, DLX targets, quorum availability, and broker alarms. Never assume every DLX hop succeeds just because the initial publisher got an ACK.

### Step 6 — Pause Retries in a Controlled Way

During long downstream outages, pause the **outbox dispatcher** or throttle publisher intake. For messages already sitting in TTL/DLX queues, you cannot "freeze the clock" via an app flag; plan ahead to avoid bursts when messages expire simultaneously.

### Step 7 — Recover

Once downstream is healthy, resume dispatchers gradually with bounded in-flight counts and half-open circuit breakers. If queues hold backlogs, cap consumer throughput to protect downstream.

### Step 8 — Process Parking

Classify permanent/expired/ambiguous messages, reconcile business state, and replay with approval—always preserving stable event IDs and idempotency.

### Step 9 — Prevent Recurrence

Tune delay tiers against real SLOs/MTTR, add jitter/rate limits, and test misrouting, DLX failures, and alarm thresholds.

## 25. Lab A: Three Wait Tiers, Finite, with Terminal Outcome

Run `MultiTierRetryLab` from section 10 on a **dedicated lab broker**.

1. Start local RabbitMQ with a user/vhost having declare/bind/publish/consume permissions.
2. Supply `RABBITMQ_USER` and `RABBITMQ_PASSWORD` via environment variables.
3. Run the Java Client program, creating the direct exchange and 8 UUID-suffixed queues.
4. Publisher sends one persistent event and awaits publisher confirm.
5. Observe the `work.0` consumer reject and the message move to `retry.1`.
6. After ~1 second, the event arrives at `work.1` and is rejected again.
7. After ~3 seconds, the event arrives at `work.2` and is rejected again.
8. After ~6 seconds, the event reaches `work.3` and then `parking`.
9. Inspect `x-death` on the terminal copy, checking `rejected`/`expired` reasons.
10. Verify the message never returns to `work.0`.

Result table:

| Stage | Theoretical Wait | Observed Timestamp | Outcome |
| --- | ---: | --- | --- |
| work.0 | 0 | … | Reject |
| retry.1 | 1s | … | Expire → work.1 |
| work.1 | 0 | … | Reject |
| retry.2 | 3s | … | Expire → work.2 |
| work.2 | 0 | … | Reject |
| retry.3 | 6s | … | Expire → work.3 |
| work.3 | 0 | … | Reject |
| parking | 0 | … | Terminal |

**Do not judge the test by exact millisecond timestamps.** What matters is the stage sequence, increasing delays, and observable terminal message.

## 26. Lab B: Succeeding at an Intermediate Work Stage

Modify the lab so the `work.2` consumer simulates success instead of rejecting:

~~~java
if ("work.2".equals(stage)) {
    // Lab: simulate successful business transaction.
    System.out.println("SUCCESS at " + stage);
    consumer.basicAck(
        delivery.getEnvelope().getDeliveryTag(), false);
    return;
}
consumer.basicReject(
    delivery.getEnvelope().getDeliveryTag(), false);
~~~

What to verify:

1. The event traverses `work.0 → retry.1 → work.1 → retry.2 → work.2`.
2. `work.2` ACKs, so it **never** hits `retry.3` or `parking`.
3. Total waiting consists only of `retry.1` and `retry.2`.
4. Retry counters/metrics do not increment further after success.
5. If the consumer ACK is lost, idempotency prevents duplicate side effects.

This snippet is a **callback replacement inside the lab program**, not a standalone class.

## 27. Lab C: Choosing Buckets from Attempt State and Testing Jitter

Write a unit test for `RetrySchedule` from section 15:

~~~text
MAX_ATTEMPTS=4

Failure after attempt 1 -> key retry.5s,   delay 5s
Failure after attempt 2 -> key retry.30s,  delay 30s
Failure after attempt 3 -> key retry.120s, delay 120s
Failure after attempt 4 -> key parking,    no further retry
~~~

Assertions:

- No retry key is returned for attempt 4.
- Unknown publish outcomes do not mark the intent `SENT`.
- Duplicate event IDs do not cause double charges or double inventory decrements.
- Attempt counters are persisted durably and incremented atomically under concurrency.
- If the business deadline expires before the 120s tier, park/expire rather than pointlessly retrying.
- With jitter enabled, every delay stays within designed bounds and is never negative.
- Fixed-TTL retry queues are not schedulers for exact per-message jitter.

To simulate a retry storm, use a **message/byte/time-bounded** workload in a disposable environment—never create infinite loops on production RabbitMQ.

## 28. Lab D: Fault Injection and DLX Safety

| Case | How to Test in Lab | Expectation |
| --- | --- | --- |
| Missing DLX exchange | Point lab queue DLX to a nonexistent exchange | Detect missing hop; do not claim parked |
| Wrong DLX binding | Route `retry.2` to an unbound key | Alert, check resource/data loss |
| Consumer on retry queue | Attach an unintended consumer | Messages may be consumed **before TTL**, breaking delay |
| Queue TTL vs. message TTL mix-up | Use `x-expires` instead of `x-message-ttl` on disposable queue | Queue gets deleted and contents **do not DLX** |
| Consumer crash before ACK | Close channel after simulated DB commit | Redelivery; requires inbox |
| Publisher confirm timeout | Simulate UNKNOWN in dispatcher | Outbox retries stable event ID |
| Non-terminal DLQ | Bind parking key back to `work.0` | Graph audit detects cycle |
| Quorum target unavailable | Build disposable cluster where target loses majority | At-least-once DLX holds pending and alerts |
| Memory/disk alarm | Test in isolated lab or simulate state | Backpressure, bounded dispatcher |
| Mixed per-message TTL | Long-TTL A ahead of short-TTL B | Cleanup of B may lag |

Run only on **lab-created resources**. Testing quorum majority loss requires a dedicated disposable cluster affecting no shared clusters.

## 29. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Messages return to work continuously with no delay | `basicNack(requeue=true)` | Reject false to DLX or native delay |
| Retries always wait 5s, never 30s | Single work queue with static DLX to `retry.5s` | Stage queues or dispatcher attempt state |
| Retries take 20s instead of 5s | Slow TTL cleanup, queue backlog, broker I/O | Check head-of-line and disk/alarms |
| Messages enter `retry.30s` and never return | Missing DLX binding/target, no quorum | Topology, logs, pending DLX |
| Retry queue deleted along with messages | Used `x-expires` instead of `x-message-ttl` | Fix design, assess data loss |
| DLQ stays empty after many retries | `work↔retry` cycle lacks terminal path | Add budget/parking |
| `x-death.count` does not match attempts | Counts per queue+reason including TTL and rejections | Use durable attempt state |
| Retry 4 restarts at tier 1 | In-memory counter reset on restart | DB state/outbox |
| `redelivered=false` yet already processed | Publisher republished logical duplicate | Inbox by event ID |
| Quorum 4.3 NACK does not trip delivery limit | `basic.nack` does not increment `delivery-count` | Version-aware policy/app budget |
| Parking flooded after outage | Permanent errors or excessive retries | Rate-limit, classify, assign owners |
| Work B commits ahead of retrying A | Retries alter business order | Version guard/partitioning |
| Publisher ACKed yet event lost | Expiration/DLX loss window | Appropriate at-least-once DLX, reconciliation |
| ACK error unknown delivery tag | Double-ACK or tag from wrong channel | ACK on exact channel/tag |
| Spring queue declaration fails `PRECONDITION_FAILED` | `x-` arguments differ from existing queue | Policies/migration, do not delete backlogs |
| Traffic spike right after unblock | Unthrottled resume, synchronized TTL expirations | Jitter/buckets/tokens |
| Free disk drops rapidly | DLQ and multi-tier retries accumulating backlog | Capacity/retention/alarms |
| High-priority retry delayed | Other messages already prefetched | Lower prefetch, split queues if needed |

### 29.1. Diagnosing by Single Event ID

1. Find publisher attempts and publisher confirms for `eventId`.
2. Identify the initial work stage and enqueue timestamp.
3. Inspect `x-death` in the DLQ if present, separating `rejected` from `expired`.
4. Verify actual queue TTLs and DLX routing keys.
5. Check consumer logs, business attempt count, and DB inbox.
6. Inspect error class (transient/permanent/UNKNOWN).
7. Check outbox pending/unknown to ensure no unprocessed copies remain.
8. Reconcile/park/replay per policy instead of manually publishing payloads without event IDs.

## 30. Common Misconceptions to Avoid

| Claim | Why Is It Wrong? |
| --- | --- |
| "NACK true retries after 5s." | Requeue has no built-in delay |
| "One static DLX automatically increases delay by retryCount." | DLX is static queue config; it does not read business counters |
| "`x-expires=30000` retries messages after 30s." | Deletes unused queues without dead-lettering contents |
| "Expiration fires at exactly 30,000 ms." | Cleanup/DLX/consumer dispatch introduce lag |
| "One queue with arbitrary per-message expirations is always more accurate." | Head-of-line blocking can delay short TTLs |
| "5s/30s/120s retries are exponential." | That is a custom increasing schedule |
| "`x-death` alone gives exact max attempts." | Death entries compact by queue/reason and miss non-DLX failures |
| "Publisher confirm ACK guarantees end-to-end processing." | Only confirms broker publication |
| "DLX is always at-least-once." | Default is at-most-once; quorum requires extra configuration |
| "At-least-once DLX prevents duplicates." | Internal retries can duplicate at the target |
| "Quorum delivery-limit stops every `basic.nack` since 4.3." | `basic.nack` does not increment `delivery-count` in 4.3+ |
| "Backoff fixes invalid payloads." | Permanent errors require terminal handling |
| "A SAC queue preserves order across retry tiers." | Once A leaves the work queue, B can overtake it |
| "Having a parking queue means someone owns failures." | Requires alerts, SLAs, retention, and runbooks |
| "Changing TTL policy immediately moves all messages." | Subject to retroactive cleanup/queue-head semantics |
| "Republish then ACK is atomic." | Loss/duplicate windows exist |
| "If a retry tier fills up, just raise the memory watermark." | Needs sizing, throttling, retention, and root-cause fixes |

## 31. Self-Check Questions

1. Why can `basicNack(requeue=true)` create a hot loop?
2. Which four processing outcomes should be distinguished?
3. Why do multi-tier retries need terminal parking?
4. In a DAG with three retry tiers, how many work stages are needed for four processing attempts?
5. How does `x-message-ttl` differ from `x-expires`?
6. Is retry queue TTL an exact hard deadline?
7. What head-of-line risk does mixed per-message TTL carry?
8. How does linear backoff differ from exponential backoff?
9. How does jitter mitigate retry storms?
10. Why is 5s/30s/120s not standard exponential backoff?
11. When should a 503 be retried, and when should a 422 go to parking?
12. How does HTTP 429 `Retry-After` influence tier selection?
13. Why cannot a work queue with a static DLX pick tiers by attempt?
14. What is the biggest advantage of a multi-work-stage DAG?
15. What application responsibilities does "one work queue + retry buckets" require?
16. Why should you never both republish a retry and NACK the original to DLX?
17. Is `x-death.count` a business attempt count?
18. How can a consumer crash cause redeliveries outside the DAG?
19. How does a lost publisher confirm ACK cause duplicates?
20. Is "confirm retry publish then ACK original" atomic?
21. What are the main prerequisites for quorum at-least-once DLX?
22. Why can at-least-once DLX cause the source queue to hold messages longer?
23. Does RabbitMQ 4.3+ native delayed retry use linear or exponential backoff?
24. How does `basic.nack` affect `delivery-count` from 4.3 onward?
25. What is the default quorum delivery limit from 4.0 onward?
26. Why can retries let event B commit ahead of A?
27. Which metrics should trigger alerts on aging DLQs/parking?
28. What happens if a retry queue has no consumer?
29. Why is a durable outbox needed if the consumer ACKs the original before publishing the retry?
30. Why are stable event IDs and an inbox still needed even when the DAG is acyclic?
31. What should be done if a production outage lasts longer than the sum of all retry delays?
32. How do you test that a retry flow **loses no messages** across failure windows?

## 32. Pre-Production Checklist

- [ ] Clearly classify retryable/permanent/UNKNOWN errors.
- [ ] Stable business `eventId` and idempotency keys for external side effects.
- [ ] Defined `MAX_ATTEMPTS`, `MAX_TOTAL_RETRY_AGE`, and terminal point.
- [ ] Delay schedule derived from SLO/MTTR (linear/exponential/custom), not chosen arbitrarily.
- [ ] Appropriate backoff cap and jitter/rate control.
- [ ] Decided between **DAG stages** vs. **bucket-selecting dispatcher**, never mixing both to double-dispatch.
- [ ] Retry queues use `x-message-ttl`, never `x-expires`.
- [ ] Retry queues have no regular consumers breaking the delay.
- [ ] Effective DLX exchanges, routing keys, bindings, and policies audited.
- [ ] No accidental self-loops/back-edges; parking does not DLX back to work.
- [ ] Publisher confirms/mandatory returns enabled for application republishing.
- [ ] Durable outbox/intents for critical handoffs.
- [ ] Consumer ACKs after transaction/handoff; never ACKs just for placing tasks in an in-memory queue.
- [ ] Inbox/unique keys/transactional state preventing logical duplicates.
- [ ] Never substitute `x-death[0].count` for durable business attempt state.
- [ ] Retry queue bytes sized against peak failure rates and TTLs.
- [ ] DLQ retention, alerting, SLO/owner, and replay procedures defined.
- [ ] Monitoring for retry attempts, TTL expired hops, parking age, and outbox UNKNOWN.
- [ ] Alerts for broker memory/disk alarms and pending quorum transfers.
- [ ] Verified RabbitMQ version/queue type and dead-letter guarantees.
- [ ] On quorum 4.3+, do not rely on `basic.nack` to increment `delivery-count`.
- [ ] When using at-least-once DLX, properly configure `overflow=reject-publish` and destinations.
- [ ] When changing `x-` arguments/policies, have canary, migration plan, and rollback.
- [ ] Version checks/per-key ordering if required by the business.
- [ ] Circuit breakers, bounded in-flight counts, and throttling during downstream outages.
- [ ] Lab tested finite 3 tiers, intermediate-tier success, and missing bindings.
- [ ] Tested consumer crashes, lost ACKs, publisher confirm timeouts, and duplicate handling.
- [ ] Never run fault-injection/flood tests on production brokers.
- [ ] Credentials via secrets, least-privilege vhost permissions, TLS where appropriate.
- [ ] Never log sensitive payment contents/PII into DLQs or metrics.

## 33. Summary

**Multi-tier retry queues** increase waiting intervals between processing attempts and relieve pressure during transient downstream failures. In RabbitMQ, the typical pattern is **consumer reject without requeue → DLX → retry queue with message TTL → DLX to the next work stage**.

To design it right, remember:

1. **Backoff** prevents hot loops; attempt counts and total retry age must still be bounded.
2. **A multi-tier DAG** guarantees a finite path, yet does not eliminate redeliveries from connection crashes or duplicates from publisher retries.
3. **One work queue + retry buckets** is more flexible, yet requires durable attempt state and a dispatcher; a static DLX cannot select tiers by custom counters.
4. **Message TTL** holds messages inside retry queues; **queue TTL** is not for delayed retries.
5. TTL/DLX involves **cleanup/routing delays** and failure windows; never treat it as a real-time scheduler or atomic transfer transaction.
6. **Publisher confirms, manual ACK, outbox/inbox/idempotency** protect correctness across retries and lost acknowledgements.
7. **Quorum queues 4.3+** offer linear native delayed retry, while `basic.nack` does not increment `delivery-count`; choose mechanisms matching your version and requirements.
8. **Parking-lot/DLQ is an accountable endpoint**, requiring alerts, retention, owners, and replay procedures.

A good retry workflow is not one that retries the most, but one that **retries just enough, avoids amplifying incidents, and brings every event to a successful or investigable terminal state**.

### Official References

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Quorum Queues and Native Delayed Retry](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Configuring the Broker / Declarables](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — RabbitTemplate, Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
