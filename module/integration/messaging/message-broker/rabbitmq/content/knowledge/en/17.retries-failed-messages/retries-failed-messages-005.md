# Bounding Retry Attempts and Defining Stop Conditions in RabbitMQ

In asynchronous messaging systems, a RabbitMQ consumer can fail when calling a database, payment service, or external API, or when receiving invalid data. **Retries** help survive transient failures, yet **infinite retries** can cause hot loops, fill queues and DLQs, exhaust external API quotas, or execute a business operation multiple times. The core question is not merely *"how do we retry?"*, but **"how many times, for how long, when must we stop, and who owns stopped messages?"**

This lesson belongs to the **Retries and Failed Messages** chapter in module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: building asynchronous messaging systems with exchanges, queues, bindings, and routing via Java client/Spring AMQP, combined with publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

**Lesson goal:** learners can classify errors; set **`maxAttempts`**, **deadlines**, and **retry rate** budgets; design stopping states `SUCCEEDED`/`FAILED_FINAL`/`QUARANTINED`; handle delivery redeliveries, lost confirms, and DLX/DLQ; write Java/Spring AMQP examples; and write tests proving **no infinite retry path exists**.

> **Principle:** A message may only be retried when **the error is recoverable**, **retry budget remains**, and **retrying is still valid for the business**. Whenever any condition fails, the system must **halt automatic retries** and transition to an observable terminal state, quarantine/DLQ, or reconciliation—rather than requeuing forever or silently ACKing.

## 1. Why Must There Be a Stopping Point?

Suppose the Billing service processes `order.paid` events, generates invoices, and calls a downstream API. When the API returns HTTP 503, retrying can help. However, if the JSON lacks `orderId` or the order no longer exists, resending the exact same payload for hours usually changes nothing.

```mermaid
flowchart LR
    P["Publisher"] --> X["billing.events exchange"]
    X --> Q["billing.work queue"]
    Q --> C["Billing consumer"]
    C --> D{"Processing succeeded?"}
    D -->|Yes| OK["Commit → consumer ACK"]
    D -->|No| K{"Retryable?<br/>Budget left?<br/>Before deadline?"}
    K -->|Yes| R["Retry delay / scheduler"]
    R --> X
    K -->|No| F["FAILED_FINAL / DLQ / quarantine"]
```

If the consumer immediately calls `basicNack(deliveryTag, false, true)` on permanent errors, RabbitMQ can redeliver that exact message very rapidly:

```text
10:00:00.001  Receive evt-42 → validation error
10:00:00.002  basicNack(requeue=true)
10:00:00.003  Receive evt-42 → same validation error
10:00:00.004  basicNack(requeue=true)
              ...
```

This loop burns CPU, network, DB connections, and log storage; if many consumers behave this way, the system can fall into a **retry storm** and delay valid messages queued behind them. Setting `durable=true` or scaling up consumers does **not** solve the underlying failure.

### Defining Three Outcomes

| Outcome | Business Meaning | Next Action |
| --- | --- | --- |
| `SUCCEEDED` | Business transaction/durable handoff completed | ACK delivery; update completion if needed |
| `RETRY_SCHEDULED` | Transient failure, budget remaining, retry durably scheduled | ACK original delivery **after** safe retry handoff |
| `FAILED_FINAL` / `QUARANTINED` | Must not auto-retry any further | Persist error case/durable DLQ; alert/enable manual decision |

`FAILED_FINAL` **does not mean permanently losing the chance to process**: a human can fix the data or system and trigger an **approved re-drive**. It simply means **the current automatic retry loop must stop**. For financial operations, distinguish `UNKNOWN` (side-effect outcome unclear) from `FAILED_FINAL` (final conclusion reached); never merge those two states.

## 2. Classify Errors Before Deciding to Retry

Retries should never rely on a blanket `catch (Exception e)` followed by requeue. A failure can be **transient**, **permanent**, **ambiguous/unknown outcome**, or **rate/contract limited**.

| Failure Category | Examples | Typical Handling |
| --- | --- | --- |
| **Transient** | HTTP 503, connection reset, temporary DB pool exhaustion, retryable transaction deadlock | Retry with backoff/jitter, `maxAttempts`, and deadline |
| **Rate limited** | HTTP 429, `Retry-After` from downstream | Honor valid `Retry-After`, rate limiter/circuit breaker, still cap total duration |
| **Permanent** | Unsupported schema, missing required field, invalid signature, invalid business rule | No auto-retry; quarantine/DLQ or record terminal failure |
| **Ambiguous/unknown outcome** | Payment sent, then timed out before response | Reconcile via idempotency key/status API; **no blind retry** of side effect |
| **Ordering/version dependency** | Received `order.version=9` while DB is at version 7 | Durable hold/inbox and reconciliation, no hot requeue |
| **Business expiration** | Expired OTP, cancelled order, delivery deadline passed | Stop even if infrastructure error looks retryable |
| **Prolonged overload** | RabbitMQ `connection.blocked`, disk alarm, downstream circuit open | Pause intake, hold work in quota-bounded store; no unbounded backlog |
| **Unclassified error** | New exception, hard-to-verify state | Fail-safe: cap attempts + alert; never assume infinite retry |

### Retryable Does Not Mean Should Retry

For example, downstream HTTP 503 is normally transient, yet a `confirmReservation` event may only be valid until 18:00. If time has passed, retrying at 18:30 is **no longer valid for the business**. Therefore decisions must consider both **error type and business context**, not HTTP status alone.

### Idempotency Is Foundational

A timeout can occur **after downstream completed the side effect**. Retrying by creating a fresh transaction can double-charge. For critical side effects, use `eventId`/`idempotencyKey`, unique constraints, or status lookup APIs before retrying. Never treat `redelivered=true` as the sole proof of duplicates.

## 3. Clearly Define What "One Attempt" Means

Within a workflow, several counters can increment yet are **not equivalent**:

| Counter | What Does It Measure? | Is It a Business Attempt? |
| --- | --- | --- |
| **Business attempt** | One execution of the business handler per contract | **Yes**, should be the primary source for `maxAttempts` |
| RabbitMQ delivery | One broker dispatch of a delivery to a consumer | Not necessarily: delivery may crash before processing |
| `redelivered` flag | Message may have been delivered previously | Gives no count |
| Quorum delivery count/limit | Deliveries/returns per quorum queue semantics | Not strictly equal to business attempts |
| `x-death.count` | Aggregated dead-letter history per queue/reason | Not equivalent to handler invocation counts |
| HTTP client retry | Retries inside an HTTP library during one handler run | Can push total calls higher than expected |
| Outbox publisher retry | Relay attempts publishing the same event | Distinct from consumer processing attempts |
| Manual re-drive | Operator re-running a terminal case | Must have its own policy for a new budget |

### Choose One Standardized Contract

In this lesson, we use:

```text
maxAttempts = 5
initialAttempt = 1

Attempt 1: initial processing
Attempt 2: retry after 1st failure
Attempt 3: retry after 2nd failure
Attempt 4: retry after 3rd failure
Attempt 5: final attempt

If Attempt 5 still fails → STOP: FAILED_FINAL / QUARANTINED
```

Under this convention, `maxAttempts=5` means **at most five business handler attempts in total**, **not** five *extra* retries after the first. Document this convention explicitly in code/config/dashboards to avoid off-by-one bugs.

### Beware Nested Retries

Suppose Spring Retry invokes the handler **4 times**, each invocation uses an HTTP client with **3 automatic retries**, and broker-level DLX cycles the message back for **5 rounds**. In the worst case, a single event can cause **4 × 3 × 5 = 60 HTTP calls** without a shared budget. Therefore:

1. Prefer **one layer owning the business retry budget**.
2. Give inner libraries small budgets factored into total load.
3. Explicitly specify `maxAttempts` at each layer and cap total duration.
4. Avoid combining `infinite listener retry + infinite broker requeue`.
5. Measure **actual side-effect calls** in metrics, not just message requeue counts.

## 4. Retry Budget Must Combine Count, Time, and Resources

A safe policy applies multiple guardrails:

```text
shouldRetry(event, error, now):
  retryable(error)
    AND businessStateStillValid(event)
    AND attemptsUsed < maxAttempts
    AND now < deadline
    AND elapsedSinceFirstAttempt < maxRetryWindow
    AND retryQueueOrStoreHasCapacity
    AND retryRateBudgetAvailable
```

Exact conditions depend on the application. When any limit is exceeded, **do not silently delete the event**: persist a terminal case or route to reconciliation with a clear reason.

### Three Key Boundaries

1. **Attempt budget:** maximum business logic executions (`maxAttempts`).
2. **Time budget:** cutoff after which retrying is meaningless (`deadline`, `maxElapsedTime`).
3. **Capacity/rate budget:** how many workers, DB connections, queue bytes, and API quota retries may consume relative to fresh traffic.

| Workload | Illustrative Max Attempts | Total Window | Additional Stop Condition |
| --- | ---: | --- | --- |
| Invoice status sync | 5 | 15 minutes | Invoice cancelled, invalid schema |
| Transactional email | 4 | 1 hour | Hard permanent bounce; no duplicate send |
| Inventory update | 6 | 10 minutes | Unreconcilable version conflict |
| Sampleable telemetry | 2 | 30 seconds | Quota exhausted, drop with metric per policy |
| Payment gateway call | Do not decide by count alone | Per transaction contract | `UNKNOWN` state must **reconcile before retry** |

Values in this table are **design examples only**, not RabbitMQ defaults or universal recommendations. Business owners must weigh RTO/SLO, correctness, and impact of stopping.

### State Machine for Bounded Retries

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING: Claim / deliver
    PROCESSING --> SUCCEEDED: Commit + ACK
    PROCESSING --> WAITING_RETRY: Retryable with budget left
    PROCESSING --> UNKNOWN: Side effect outcome unclear
    PROCESSING --> FAILED_FINAL: Permanent / exhausted / deadline
    WAITING_RETRY --> PROCESSING: Time reached, budget left
    WAITING_RETRY --> FAILED_FINAL: Deadline expired while waiting
    UNKNOWN --> SUCCEEDED: Reconcile shows completed
    UNKNOWN --> WAITING_RETRY: Verified incomplete, allow retry
    UNKNOWN --> FAILED_FINAL: Terminal conclusion per policy
    FAILED_FINAL --> MANUAL_REVIEW: Case triaged
    MANUAL_REVIEW --> PENDING: Approved re-drive
    SUCCEEDED --> [*]
```

These are **application states**, not fields RabbitMQ automatically stores per business event. A message might sit in the DLQ while the business event already completed from an earlier publish attempt; **idempotent reconciliation** is required.

## 5. Stop Rules: "Can Retry" Differs from "Should Retry"

Conditions requiring automatic retries to stop include:

- **`attemptsUsed >= maxAttempts`** after a failed processing run.
- **`deadline` or total retry window exceeded**, even if attempts remain.
- **Permanent errors**: invalid schema, invariant violation, malformed request.
- **Business state no longer allows it**: order cancelled, transaction already settled/compensated.
- **Side effect cannot be confirmed before retrying**: move to `UNKNOWN`/reconciliation instead of blind re-execution.
- **Poison message repeating errors**: unsupported code/schema, identical failure across attempts; preserve diagnostics.
- **Circuit/queue capacity policy requires pausing**: this may be **PAUSED** rather than terminal; distinguish it from `FAILED_FINAL`.
- **Operator/manual hold**: legal, security, or sensitive data incidents requiring approval before resuming.

### STOP Does Not Mean ACK and Lose Data

Once you decide to stop automatic retries, before ACKing or rejecting the source delivery, identify the **next durable home**:

```text
Business permanent error
   ↓
Persist terminal failure / quarantine case (durable, idempotent)
   ↓
Confirm persistence or DLX handoff per contract
   ↓
ACK/REJECT source delivery per semantics
   ↓
Alert + triage / manual re-drive policy
```

If the source queue has a DLX configured, `basicReject(tag,false)` lets the broker move the message to the DLQ, though understand **default dead-lettering has reliability limits**. For zero-loss workloads, design a durable source/outbox or quorum **at-least-once dead-lettering** when prerequisites are met.

## 6. Choosing Backoff and Jitter by Recovery Profile

Immediate retries can turn brief glitches into prolonged outages. During a downstream 503, thousands of consumers retrying every few milliseconds keep hammering an already degraded service. **Backoff** slows retry cadence; **jitter** staggers timestamps so clients do not fire in lockstep.

### 6.1. Capped Exponential Backoff

A common formula:

\[
d_n = \min(d_{\max},\, d_0 \times 2^{n-1})
\]

Where `n` is the **retry index after the first attempt** (`n=1` for the first retry), `d0` is the base wait, and `dMax` is the cap. With `d0=2 s`, `dMax=30 s`:

| Retry # | Delay Before Retry (No Jitter) |
| ---: | ---: |
| 1 | 2 seconds |
| 2 | 4 seconds |
| 3 | 8 seconds |
| 4 | 16 seconds |
| 5 | 30 seconds (capped) |

This only measures **delays between attempts**, not total SLA. With `maxAttempts=5` **including the first attempt**, there are at most **4 retries**, totaling `2 + 4 + 8 + 16 = 30 seconds` if the entire budget is used. Processing and queue wait times add on top.

### 6.2. Full Jitter

A common variant:

\[
\text{delay}_n \sim \operatorname{Uniform}(0,\ \min(d_{\max},d_0\,2^{n-1}))
\]

Jitter avoids a **thundering herd** when many services fail together; however, full jitter can pick delays near 0. If downstream requires a minimum cooldown or returns `Retry-After`, **enforce the minimum wait/contract** and apply an upper cap.

### 6.3. Java Code Computing Delay with Deadline

```java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.ThreadLocalRandom;

public final class RetryTiming {
    private static final long BASE_MS = 2_000;
    private static final long MAX_MS = 30_000;

    // retryNumber=1 for the first retry, not the initial attempt.
    static Duration delayFor(int retryNumber) {
        if (retryNumber < 1) {
            throw new IllegalArgumentException("retryNumber must be >= 1");
        }
        int exponent = Math.min(retryNumber - 1, 30);
        long capped = Math.min(MAX_MS, BASE_MS * (1L << exponent));
        long jitterMs = ThreadLocalRandom.current()
                .nextLong(capped + 1); // 0..capped ms
        return Duration.ofMillis(jitterMs);
    }

    static boolean fitsDeadline(Instant now, Duration delay,
                                Instant deadline) {
        return !now.plus(delay).isAfter(deadline);
    }
}
```

Pure calculation with no I/O, suitable for a policy engine. Production implementations must factor in target `Retry-After`, clock skew/time zones, **max total elapsed**, expected handler execution time, and headroom so the handler finishes before the deadline.

### 6.4. Do Not Hold Consumers Unacked During Long Sleeps

```java
// Should NOT be a general strategy for thousands of retries:
try {
    process(message);
} catch (Exception ex) {
    Thread.sleep(60_000); // holds delivery and thread/connection while waiting
    process(message);
}
```

Keeping many consumer threads asleep ties up **prefetch credit**, inflates `messages_unacknowledged`, throttles throughput, and risks consumer acknowledgement timeouts or pod shutdown kills. For long waits (seconds/minutes/hours), prefer **durable retry queues** or **job schedulers** with persistent state and quotas. In-process retries fit very brief glitches with few attempts and short deadlines.

## 7. Three Distinct Retry Tiers in RabbitMQ

### 7.1. Immediate Retry Inside the Handler

```text
RabbitMQ delivers event once
       ↓
Handler attempt #1 → transient error
       ↓ (local backoff)
Handler attempt #2 → success
       ↓
Consumer ACKs original delivery
```

Pros: simple, keeps the same delivery, no republishing. Cons: holds thread/prefetch, lengthens handling time, crash loses in-RAM attempt state. Use for very brief backoff and bounded workloads.

### 7.2. Requeue to the Same Queue

```java
channel.basicNack(deliveryTag, false, true);
```

RabbitMQ can **redeliver** the message to the queue. This is **not** a "wait 30 seconds then retry" command, and `basicNack` increments no standard business attempt counter. Without another safeguard, it risks a **hot requeue loop**. Quorum queues have **delivery-limit**, yet broker limits must never be treated as a full replacement for business budgets.

### 7.3. Scheduling Retries via Queue TTL + DLX or a Scheduler

```mermaid
flowchart LR
    W["billing.work"] -->|"Failure, still retryable"| REX["billing.retry.exchange"]
    REX -->|"retry.10s"| RQ["billing.retry.10s<br/>x-message-ttl=10000"]
    RQ -->|"Expired: DLX=billing.events<br/>DLRK=invoice.create"| EX["billing.events"]
    EX --> W
    W -->|"Permanent/exhausted"| DLX["billing.dlx"]
    DLX --> DLQ["billing.failed<br/>triage"]
```

When the handler decides to retry, it must **reliably hand off the message to the retry lane** (publish + confirm/return or durable store) **before** ACKing the original delivery. Once TTL expires in the retry queue, the broker dead-letters it back to the main exchange using the retry queue's `x-dead-letter-exchange`/`x-dead-letter-routing-key`.

**Caveat:** TTL does not guarantee millisecond accuracy; with mixed per-message TTLs in one queue, shorter-TTL messages behind longer ones can wait per queue semantics. Use **multiple bucketed delay queues** (`10s`, `1m`, `5m`) or a scheduler when multiple backoff steps are needed.

### 7.4. Distinguish Retry Exchanges from Error DLXs

| Component | Purpose | Transition Condition |
| --- | --- | --- |
| **Work queue** | Active work awaiting processing | Publisher routes via exchange/binding |
| **Retry exchange/queue** | Wait until next retry window | Transient error, budget left, durable handoff |
| **Dead-letter exchange** | Routes messages dead-lettered by broker | Reject no-requeue, expired, maxlen, delivery-limit... |
| **DLQ/quarantine** | Stores terminal failures/triage items | Permanent, exhausted, manual hold; via DLX or app publisher |

No RabbitMQ rule mandates that every retry must flow through a **DLX**. Applications can proactively republish to a retry exchange and ACK the original after confirm, or nack-to-DLX to a retry queue—though the latter still requires **explicit classification and attempt counting**.

## 8. DLX, DLQ, and "Stopping Points" Are Topology Contracts

A source queue might be configured as:

```text
billing.work:
  x-dead-letter-exchange: billing.dlx
  x-dead-letter-routing-key: billing.failed

billing.dlx (direct):
  binding billing.failed → billing.failed [DLQ]
```

When a consumer calls `basicReject(deliveryTag, false)` or `basicNack(tag,false,false)`, the broker **can dead-letter** the message to `billing.dlx` with key `billing.failed`, and the DLX must have a matching binding to the DLQ. If the source lacks `x-dead-letter-routing-key`, the broker reuses **original routing key(s)** per semantics, so verify bindings carefully.

### Why Can a Queue Have a DLX Yet Errors Never Reach the DLQ?

- Source consumer did not actually call reject/nack with **`requeue=false`**, or Spring's default error handler requeued it.
- Source queue lacks an effective DLX because policies/queue arguments differ from expectations.
- DLX was never created or exists in another vhost.
- Direct/topic DLX lacks a binding matching the actual routing key.
- DLQ was deleted, full, had too short a TTL, or lacked target quorum.
- A DLQ consumer consumed/ACKed messages before operators checked the backlog.
- At-most-once dead-lettering dropped the message during an unprotected internal republish.

An **initial publisher confirm ACK** does not prove a **subsequent dead-letter republish reached the DLQ**. To protect critical failure data, evaluate **quorum at-least-once dead-lettering** where supported and properly configured, or persist terminal cases durably for replay.

### `x-death` Is History, Not a Default Retry Budget

The broker can add `x-death` with reasons such as `rejected`, `expired`, `maxlen`, `delivery_limit`, queue/exchange info, and aggregated counts. Never rely on `x-death.count` as the **single source of truth** for `attemptsUsed` because:

- In-process handler retries generate no dead-letters.
- Messages can dead-letter across multiple queues/reasons with aggregated counts.
- A fresh publish from an application re-drive may not carry the same history if headers aren't copied.
- Header retention/mutation rules across versions and hops do not act like a clean app counter.
- A broker redelivery or crash before the handler starts is not necessarily a business attempt.

For applications requiring **enforceable and auditable `maxAttempts`**, persist **`attemptsUsed` and `firstAttemptAt` in a durable state store keyed by `eventId`**, or use app-controlled headers **paired with idempotent/atomic state updates**—never blindly trust headers from arbitrary publishers.

## 9. Quorum Queue Delivery Limit: Safety Net, Not Business Counter

Quorum queues support a **delivery limit** to curb messages repeatedly delivered and returned, optionally dead-lettering them once exceeded. This helps stop poison messages from spinning in infinite redelivery loops, though its semantics vary across versions.

| Concept | Who Owns It? | Do Not Confuse With |
| --- | --- | --- |
| Quorum `delivery-limit` | RabbitMQ queue policy/arguments per version | Not business handler `maxAttempts` |
| Header `x-delivery-count` / delivery info | Broker/quorum queue | Does not always equal side-effect call count |
| Header `x-death` | History of dead-letter events | Not a global retry counter |
| `attemptsUsed` in DB | Business application | Can differ from deliveries across crashes |
| Consumer `redelivered` | Broker delivery flag | Does not tell exact count |

**Asymmetric example:** a handler starts a transaction and the process crashes. The broker redelivers and quorum delivery count may shift, yet the app never committed that business attempt. Conversely, a handler trying HTTP three times within one delivery shows only one delivery to the broker. Therefore, use **delivery-limit as a "last-resort circuit breaker"**, while the application owns stopping rules based on deadlines and side-effect contracts.

**At-least-once DLX on quorum queues** has specific prerequisites (quorum source, matching strategy/overflow, available target route/quorum); when the target is unavailable, pending dead-letters keep consuming source resources. Monitor this so retries do not exhaust cluster disk/quorum.

## 10. Calculating Retry Amplification Risk

Suppose a system receives 1,000 events/s. Transient faults average **3 handler attempts** per failing event. With a 20% failure rate, estimated handler load is:

\[
R_{\mathrm{handler}} =
R_{\mathrm{new}} \big[(1-p) + p \times \bar{a}_{\mathrm{failed}}\big]
\]

With \(R_{\mathrm{new}}=1000\), \(p=0.2\), \(\bar{a}_{\mathrm{failed}}=3\):

```text
800 event/s × 1 attempt  = 800 handler calls/s
200 event/s × 3 attempts = 600 handler calls/s
Total                    = 1400 handler calls/s
```

Retries increase load by **40%** compared to single-pass processing, excluding publisher/queue/DLQ I/O and nested HTTP retries. If downstream was already saturating at 1,000 requests/s, adding 400 attempts/s prolongs the incident.

### Put Backpressure Before Retry Scheduling

- Enforce a **retry rate cap** and reserve quota for primary business traffic.
- Trip a **circuit breaker** when downstream is down instead of letting every event retry right away.
- Use exponential backoff + jitter to spread load.
- Set caps on pending retry jobs/bytes and alert on oldest pending age.
- When the retry store fills up, **pause intake or transition to an intervention state**—never drop committed events.
- Do not scale up consumer concurrency just to "clear backlog" if the bottleneck is the database/HTTP endpoint.

A DLQ with long retention does not absorb backlogs infinitely: failed data still consumes disk/replication, and bulk re-drives can recreate multi-fold load spikes.

## 11. Java Client: Topology with Retry Lane and Terminal Lane

The example below uses a **test vhost `/retry-lab`**. Initial publishes enter `billing.work`; on transient errors, the app publishes to `billing.retry.exchange`; `billing.retry.10s` expires TTL and dead-letters back to `billing.events`; on terminal failure, the consumer rejects without requeue and the source queue's DLX routes to `billing.failed`.

```mermaid
flowchart TB
    P["Publisher"] --> EX["billing.events<br/>direct"]
    EX -->|"invoice.create"| W["billing.work<br/>durable"]
    W --> C{"Handler + retry policy"}
    C -->|Success| ACK["Business commit → ACK"]
    C -->|"Transient + budget left<br/>publish retry + confirm"| RX["billing.retry.exchange"]
    RX -->|"retry.10s"| RQ["billing.retry.10s<br/>TTL=10s"]
    RQ -->|"expired; DLX=billing.events<br/>DLRK=invoice.create"| EX
    C -->|"Permanent/exhausted<br/>reject requeue=false"| DLX["billing.dlx"]
    DLX -->|"billing.failed"| F["billing.failed<br/>DLQ"]
    F --> TRIAGE["Triage/quarantine owner"]
```

### 11.1. Java Provisioning for the Lab Environment

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public class RetryTopologyLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/retry-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection =
                     factory.newConnection("retry-topology-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    "billing.events", BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(
                    "billing.retry.exchange", BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(
                    "billing.dlx", BuiltinExchangeType.DIRECT, true);

            // Create DLQ before source can dead-letter.
            channel.queueDeclare("billing.failed", true, false, false, null);
            channel.queueBind(
                    "billing.failed", "billing.dlx", "billing.failed");

            Map<String, Object> retryArgs = Map.of(
                    "x-message-ttl", 10_000,
                    "x-dead-letter-exchange", "billing.events",
                    "x-dead-letter-routing-key", "invoice.create");
            channel.queueDeclare(
                    "billing.retry.10s", true, false, false, retryArgs);
            channel.queueBind(
                    "billing.retry.10s", "billing.retry.exchange", "retry.10s");

            Map<String, Object> workArgs = Map.of(
                    "x-dead-letter-exchange", "billing.dlx",
                    "x-dead-letter-routing-key", "billing.failed");
            channel.queueDeclare(
                    "billing.work", true, false, false, workArgs);
            channel.queueBind(
                    "billing.work", "billing.events", "invoice.create");
        }
    }
}
```

**Prerequisites:** create vhost `/retry-lab`, use a user with proper configure/read/write permissions, and ensure no resources with the same names have conflicting arguments. Use only on development/test brokers. In production, prefer **policies to manage DLX/TTL/limits** when the platform owns topology instead of hardcoding queue arguments; check precedence and ownership.

### 11.2. Why One 10-Second Retry Queue Is Not Exponential Backoff

This topology uses a **fixed 10-second delay**. To achieve `2s → 4s → 8s → 16s`, you can:

- Create **multiple fixed delay queues** and route by bucket, accepting coarse delay granularity.
- Use a **durable scheduler/job store** with `nextAttemptAt` publishing on schedule to the work exchange.
- Use a delayed-delivery feature supported and tested by operations, never assuming every RabbitMQ deployment has that plugin installed.

Avoid putting varying **per-message expirations** into a single queue while promising exact, independent delays. Expiration obeys queue head eviction behavior.

### 11.3. Terminal DLQ via DLX Has Reliability Limits

When the consumer calls `basicReject(requeue=false)`, the source queue uses its DLX. This is easy to learn, yet **default dead-lettering is not an end-to-end publisher-confirmed handoff**. If messages cannot be lost, consider:

1. Source quorum queue supporting **at-least-once dead-lettering** with matching version/strategy/overflow.
2. Durable **error case store** writing a terminal record by `eventId` before ACK.
3. Application proactively publishing terminal error events with publisher confirms/returns before ACKing source, accepting duplicate windows and designing idempotency.

Always verify DLX existence, matching DLRK bindings, and DLQ readiness. **Initial publisher ACK does not prove the DLQ received the message after a consumer failure.**

## 12. Java: Building a Retry Decision Engine with Clear Stop Points

Instead of scattering policies across `catch` blocks, centralize decisions in an independently testable component:

```java
import java.time.Duration;
import java.time.Instant;

enum FailureKind {
    TRANSIENT, RATE_LIMITED, PERMANENT, AMBIGUOUS, ORDERING_GAP
}

enum RetryAction {
    SCHEDULE_RETRY, STOP_FINAL, RECONCILE, HOLD_FOR_SEQUENCE
}

record RetryContext(
        String eventId,
        int attemptsUsed,
        int maxAttempts,
        Instant deadline,
        boolean businessStillValid,
        boolean retryCapacityAvailable) {}

record RetryDecision(
        RetryAction action,
        String reason,
        Instant nextAttemptAt) {}

final class RetryPolicy {
    static RetryDecision onFailure(
            RetryContext ctx,
            FailureKind kind,
            Instant now,
            Duration delay) {

        if (kind == FailureKind.AMBIGUOUS) {
            return new RetryDecision(
                    RetryAction.RECONCILE, "side-effect-unknown", null);
        }
        if (kind == FailureKind.ORDERING_GAP) {
            return new RetryDecision(
                    RetryAction.HOLD_FOR_SEQUENCE, "missing-version", null);
        }
        if (kind == FailureKind.PERMANENT) {
            return new RetryDecision(
                    RetryAction.STOP_FINAL, "non-retryable", null);
        }
        if (!ctx.businessStillValid()) {
            return new RetryDecision(
                    RetryAction.STOP_FINAL, "business-expired", null);
        }
        if (ctx.attemptsUsed() >= ctx.maxAttempts()) {
            return new RetryDecision(
                    RetryAction.STOP_FINAL, "attempt-budget-exhausted", null);
        }
        if (!now.isBefore(ctx.deadline())) {
            return new RetryDecision(
                    RetryAction.STOP_FINAL, "retry-deadline-expired", null);
        }
        if (!ctx.retryCapacityAvailable()) {
            // Pause/reconcile; never discard accepted data.
            return new RetryDecision(
                    RetryAction.RECONCILE, "retry-store-capacity-exhausted", null);
        }

        Instant next = now.plus(delay);
        if (!next.isBefore(ctx.deadline())) {
            return new RetryDecision(
                    RetryAction.STOP_FINAL, "no-time-for-next-attempt", null);
        }
        return new RetryDecision(
                RetryAction.SCHEDULE_RETRY, "transient-error", next);
    }
}
```

This is **decision logic**, not a complete consumer. `attemptsUsed` must come from an **atomically updated durable source**; `deadline` is defined by the business; `FailureKind` is supplied by a classifier; `delay` comes from backoff/jitter or `Retry-After`.

**Further distinction:** in the demo code, `RECONCILE` covers both unclear side-effect outcomes and full capacity. Real implementations should separate `RECONCILE_UNKNOWN` and `PAUSE_CAPACITY`; neither **may ACK the source without a durable handoff**.

### 12.1. Off-by-One and Stopping Test Table

| `attemptsUsed` After Failure | `maxAttempts` | Failure Kind | Deadline | Result |
| ---: | ---: | --- | --- | --- |
| 1 | 5 | Transient | Time remaining | `SCHEDULE_RETRY` |
| 4 | 5 | Transient | Time remaining | `SCHEDULE_RETRY` (final 5th attempt) |
| 5 | 5 | Transient | Time remaining | `STOP_FINAL` |
| 1 | 5 | Permanent | Time remaining | `STOP_FINAL` immediately |
| 2 | 5 | Ambiguous | Time remaining | `RECONCILE` before retrying side effect |
| 2 | 5 | Ordering gap | Time remaining | `HOLD_FOR_SEQUENCE` |
| 2 | 5 | Transient | Deadline passed | `STOP_FINAL` |
| 2 | 5 | Transient | Retry store quota full | Pause/reconcile, **no ACK/drop** |

### 12.2. Each Action Requires a Durable Handoff

| Action | Work to Complete | When to ACK Source Delivery? |
| --- | --- | --- |
| `SUCCESS` | Commit transaction/idempotency marker | After commit |
| `SCHEDULE_RETRY` | Commit scheduler job or publish retry + confirm/return | After handoff |
| `STOP_FINAL` | Persist terminal error case or move to DLQ per contract | After handoff |
| `RECONCILE` | Persist pending/unknown case for reconciliation worker | After durable handoff; otherwise retain delivery |
| `HOLD_FOR_SEQUENCE` | Persist event in durable inbox by key/version | After durable inbox commit |

Never put `finally { channel.basicAck(tag,false); }` across all branches. It can ACK the source before retry/quarantine is persisted, losing events if the process dies.

## 13. Atomic Attempt Tracking and Concurrency Guardrails

Two consumers can receive **two copies of the same `eventId`** due to publisher retries after timeouts or delivery redeliveries. If both read `attemptsUsed=4`, both might assume they can run attempt 5. To enforce a meaningful execution cap, state updates need **transactions/locking**.

### 13.1. Illustrative State Table

```sql
CREATE TABLE retry_jobs (
    event_id          VARCHAR(120) PRIMARY KEY,
    status            VARCHAR(40) NOT NULL,
    attempts_used     INTEGER NOT NULL DEFAULT 0,
    max_attempts      INTEGER NOT NULL,
    first_attempt_at  TIMESTAMPTZ,
    deadline_at       TIMESTAMPTZ NOT NULL,
    next_attempt_at   TIMESTAMPTZ,
    lease_owner       VARCHAR(120),
    lease_until       TIMESTAMPTZ,
    claim_generation  BIGINT NOT NULL DEFAULT 0,
    last_error_code   VARCHAR(100),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (attempts_used >= 0),
    CHECK (max_attempts >= 1)
);
```

This is an **illustrative PostgreSQL schema**, not a table RabbitMQ creates automatically. Real applications need indexes, partitioning/retention, constraints, security, and migration plans.

### 13.2. Transactional Attempt Claim

```sql
-- :event_id, :worker_id are bind parameters.
BEGIN;

UPDATE retry_jobs
SET attempts_used = attempts_used + 1,
    status = 'PROCESSING',
    lease_owner = :worker_id,
    lease_until = now() + INTERVAL '30 seconds',
    first_attempt_at = COALESCE(first_attempt_at, now()),
    claim_generation = claim_generation + 1,
    updated_at = now()
WHERE event_id = :event_id
  AND attempts_used < max_attempts
  AND deadline_at > now()
  AND (
      status IN ('PENDING', 'RETRY_READY')
      OR (status = 'PROCESSING' AND lease_until < now())
  )
RETURNING event_id, attempts_used, claim_generation, deadline_at;

COMMIT;
```

If `UPDATE ... RETURNING` yields **0 rows**, the worker **must not execute the handler** as if it claimed the job. It should read the state to see whether the event already completed, another worker holds a lease, `nextAttemptAt` has not arrived, the deadline expired, or the budget is exhausted.

**Additional pieces needed:** a `next_attempt_at <= now()`/`NULL` predicate aligned with the scheduler, valid status transitions, retry store retention, and separate transactions committing business results. This SQL demonstrates **atomic claiming**, not a complete scheduler system.

### 13.3. When Is an Attempt Counted?

In the SQL pattern, the attempt is counted **when claimed**, not after the downstream call returns. If the JVM dies right after claiming, the counter incremented even though the handler never ran. This is a deliberate safety/liveness trade-off:

- Counting at **claim time** prevents multiple concurrent workers from overshooting the budget.
- Counting at **handler completion** lets crashes prior to completion go unrecorded, exceeding physical attempt limits.
- You cannot simultaneously guarantee "exact physical side-effect count" and "never lose a counted attempt" across all network faults without an idempotency/reconciliation protocol with the target system.

For payment operations, use a **business idempotency key** and provider status lookups. A DB attempt budget alone cannot prevent an external API from seeing duplicates if a stale worker has not stopped.

### 13.4. Lease/Epoch Prevents Stale Workers from Overwriting

```text
evt-42 generation=18 leased to worker-A
lease expired
evt-42 generation=19 leased to worker-B

worker-A writes outcome with generation=18 → UPDATE 0 rows, must stop
worker-B writes outcome with generation=19 → updated while still owner
```

Include a **fencing token/claim generation** on status updates. For external side effects, DB fencing **does not automatically protect** external APIs; pair it with idempotency keys and reconciliation.

### 13.5. Counters Requiring Separate Monitoring

- `business_attempts_used`: business runs started per contract.
- `broker_delivery_count`: observed deliveries/redeliveries, distinct from business attempts.
- `http_attempts_total`: actual downstream requests (including nested retries).
- `publisher_attempts_total`: relay publish/republish attempts to RabbitMQ.
- `retry_scheduled_total`, `retry_exhausted_total`, `manual_redrive_total`: separate workflow metrics.

Never overload one variable named `retryCount` across all layers, as it easily causes both **too few useful retries** and **unbounded retry loops**.

## 14. Java Client: Retry Handoff with Publisher Confirm Before Source ACK

For long delays, the consumer should **move the message to a retry lane** and ACK the source delivery instead of calling `Thread.sleep()` for long stretches. However, this involves **two non-atomic operations**: a new publish and an ACK of the old delivery. The failure window must be handled.

### 14.1. Sequence to Protect

```mermaid
sequenceDiagram
    participant W as billing.work
    participant C as Java consumer
    participant RS as Retry state store
    participant RX as billing.retry.exchange
    participant RQ as billing.retry.10s
    W-->>C: Deliver evt-42, tag=11
    C->>RS: Claim business attempt atomically
    RS-->>C: attempt 2 / max 5
    C->>C: Handler transient failure
    C->>RS: Set next attempt / record retry intent
    C->>RX: Publish persistent retry(evt-42)
    RX->>RQ: Route via retry.10s
    RX-->>C: Publisher confirm ACK
    Note over C: Check mandatory return/binding
    C->>W: Consumer basicAck(tag=11)
    Note over C: If ACK W is lost, duplicate possible
```

This pattern requires:

1. **Separate channels for publisher and consumer** (and optionally separate physical connections so blocked publishing does not stall consumer ACKs).
2. `mandatory=true` and a return callback to catch completely unroutable messages.
3. `confirmSelect` and waiting for publisher confirms (or correlated async confirms).
4. `deliveryMode=2` messages into an appropriate durable retry queue.
5. Stable `eventId` plus separate attempt/generation IDs for reconciliation.
6. When publish outcome is uncertain, **do not ACK source as if the retry were stored**; handle duplicates on redelivery.
7. Never wait infinitely: use finite deadlines and apply backpressure on broker `connection.blocked`.

### 14.2. Java Helper Publishing One Retry Message at a Time

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.Map;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ConfirmedRetryPublisher {
    private final Channel publisherChannel; // single owner thread in demo

    public ConfirmedRetryPublisher(Channel channel) throws IOException {
        this.publisherChannel = channel;
        channel.confirmSelect();
    }

    // One outstanding publish on the channel in this demo snippet.
    public synchronized void publishRetry(
            String eventId,
            byte[] body,
            int nextBusinessAttempt)
            throws IOException, InterruptedException, TimeoutException {

        AtomicBoolean wasReturned = new AtomicBoolean(false);

        com.rabbitmq.client.ReturnListener returnListener =
                (code, text, exchange, key, props, returnedBody) -> {
                    wasReturned.set(true);
                };
        publisherChannel.addReturnListener(returnListener);
        try {
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .contentType("application/json")
                            .headers(Map.of(
                                    "x-app-next-attempt", nextBusinessAttempt))
                            .build();

            publisherChannel.basicPublish(
                    "billing.retry.exchange",
                    "retry.10s",
                    true, // mandatory
                    properties,
                    body);

            publisherChannel.waitForConfirmsOrDie(10_000);
            if (wasReturned.get()) {
                throw new IOException(
                        "Retry publish was unroutable for " + eventId);
            }
        } finally {
            publisherChannel.removeReturnListener(returnListener);
        }
    }
}
```

**This is an illustrative lab snippet**, using **one channel with exactly one outstanding publish** owned by one thread. In production:

- Listeners can run on different threads; adding/removing a listener dynamically is solely for clarity here. Use a single callback/correlation structure keyed by publish sequence/attempt ID instead of swapping listeners per publish.
- `x-app-next-attempt` is application-generated, **not a retry counter updated automatically by RabbitMQ**. Never trust headers from unverified publishers; keep the business budget in a durable store.
- If `waitForConfirmsOrDie` times out or the connection drops, the publish may have reached the broker; do not reuse channels/generations with ambiguous outcomes without session recovery.
- `basic.return` callbacks must be correlated properly when multiple messages are in flight; this single-message example does not apply directly to high throughput.
- Never blindly copy `x-death` or `expiration` from the old message onto a new retry publish without checking policy; they carry broker/source-queue semantics.

### 14.3. Deciding ACK by Outcome

```java
// PSEUDOCODE referencing business services not defined here:
void handle(Delivery sourceDelivery) throws Exception {
    String eventId = sourceDelivery.getProperties().getMessageId();
    long tag = sourceDelivery.getEnvelope().getDeliveryTag();

    // Start business attempt via DB claim with fencing.
    AttemptLease lease = retryStore.claim(eventId);

    try {
        businessService.processOnce(eventId, sourceDelivery.getBody());
        retryStore.completeSuccess(lease);
        sourceChannel.basicAck(tag, false);
    } catch (PermanentBusinessException ex) {
        retryStore.recordTerminalCase(lease, ex);
        // ACK only after terminal case commits durably.
        sourceChannel.basicAck(tag, false);
    } catch (RetryableBusinessException ex) {
        RetryDecision decision = policy.evaluate(lease, ex);
        if (decision.shouldStop()) {
            retryStore.recordTerminalCase(lease, ex);
            sourceChannel.basicAck(tag, false);
        } else {
            retryStore.recordRetryIntent(lease, decision.nextAt());
            retryPublisher.publishRetry(
                    eventId, sourceDelivery.getBody(), lease.attempt() + 1);
            retryStore.markRetryPublished(lease);
            sourceChannel.basicAck(tag, false);
        }
    }
}
```

`Delivery`, `AttemptLease`, `retryStore`, `policy`, `businessService`, and the exceptions are **illustrative contracts you must implement**, not a copy-paste standalone class. Real implementations must handle failures *inside* `recordRetryIntent`, `markRetryPublished`, publish confirm, and ACK. If any call fails before ACK, let the broker redeliver or hold work in a durable store, using dedup/lease rules to avoid two workers processing the same `eventId`.

**Core duplicate window:**

```text
T0  Retry publish evt-42 succeeds, broker ACKs publisher confirm.
T1  JVM crashes before source basicAck.
T2  RabbitMQ redelivers source evt-42.
T3  Retry queue already holds a copy of evt-42.
```

Thus, never promise "exactly one message copy" via publisher confirms. Rely on **idempotent consumers**, durable retry state, idempotent scheduling, and **business effect invariants**.

## 15. Spring AMQP: Bounded Retries at the Listener

Spring AMQP provides retry interceptors for listener containers via **Spring Retry**. To prevent infinite retries, configure a finite attempt limit and an explicit **recoverer** after budget exhaustion.

### 15.1. Example of Stateless Local Retry with Max Three Attempts

```java
import org.aopalliance.aop.Advice;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BoundedRabbitListenerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory billingListenerFactory(
            ConnectionFactory connectionFactory) {

        Advice retryAdvice = RetryInterceptorBuilder.stateless()
                .maxAttempts(3) // includes initial attempt
                .backOffOptions(1_000, 2.0, 5_000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        factory.setAdviceChain(retryAdvice);
        return factory;
    }
}
```

For one delivery, the listener executes per the interceptor's policy; once `maxAttempts` is exhausted, `RejectAndDontRequeueRecoverer` signals **reject without requeue** using Spring's mechanism so the broker can dead-letter the message if the source queue has a DLX configured.

**Notes:**

- This is **local retry**: the handler and delivery are normally held across sleep/backoff intervals. Do not use it as a multi-hour scheduler.
- The configuration above **does not distinguish permanent vs. transient**, retrying exceptions handled by the advice. Production should use an appropriate classifier/policy and a bypass path for permanent or `UNKNOWN` failures; never let a payment timeout blindly go through default retries.
- `maxAttempts(3)` in this example means **at most three invocations inside the interceptor**, excluding broker redeliveries/new deliveries or nested HTTP retries.
- `RejectAndDontRequeueRecoverer` and Spring container handling do not guarantee the target DLX/DLQ retained the message; verify routing and DLQ retention.
- Imports/APIs depend on your Spring AMQP/Spring Retry version; verify against actual project dependencies.

### 15.2. Listener with Business Transaction and Idempotency

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class BillingListener {
    private final BillingService service;

    public BillingListener(BillingService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "billing.work",
            containerFactory = "billingListenerFactory")
    public void onMessage(BillingEvent event) {
        // Business transaction / unique eventId must occur before ACK.
        service.createInvoiceOnce(
                event.eventId(), event.orderId());
    }
}
```

`BillingEvent` and `BillingService` are **undefined business types**. The code assumes an appropriate converter/schema, transactional service commit, and consumer idempotency by `eventId`. Under Spring `AcknowledgeMode.AUTO`, the container ACKs once listener/advice returns normally—**different** from AMQP `autoAck=true`. Never manually call `basicAck` while the container owns ACKs in AUTO mode.

### 15.3. Two-Tier Retry Configuration Trap

If a local retry interceptor has `maxAttempts(3)`, yet upon exhaustion it **requeues (`requeue=true`)** and the broker redelivers endlessly, total attempts are unbounded. Likewise, if a local interceptor runs 3 attempts and then dead-letters to a retry queue cycling back 5 times, handler invocations exceed `3`.

To achieve an **end-to-end budget**:

1. Pick one layer to own `businessAttemptsUsed` (usually DB/retry workflow).
2. Keep local retries tiny if used, treating them as **internal to one business attempt** *or* charging them against the budget—define it explicitly.
3. Terminate with an intentional **recoverer/quarantine**, never hot requeueing.
4. If using broker-delayed retries, persist attempt/`nextAttemptAt` durably by `eventId`.
5. Test a poison message and verify it **never returns to the work queue endlessly**.

### 15.4. How Spring Recoverers Differ

| Mechanism | Expected Behavior | Caveats |
| --- | --- | --- |
| `RejectAndDontRequeueRecoverer` | Exhausted → reject delivery without requeue | Source DLX decides whether it reaches DLQ |
| `RepublishMessageRecoverer` | Exhausted → app republishes failed message to error exchange | New handoff; consider confirms/returns and duplicates |
| Custom `MessageRecoverer` | Classifies and saves error case/retry intent per domain | Must guarantee durable handoff/exception semantics |
| `defaultRequeueRejected=false` on container | Errors reject instead of requeuing per container rules | If applied blanket-wide, can send transient errors to DLQ prematurely |

Do not assume every `MessageRecoverer` equals "data safely moved to DLQ". If a recoverer republishes without confirms, process/broker failures between republish and ACK can drop or duplicate messages; for critical data, use a recovery workflow backed by a durable store and publisher confirms/returns.

## 16. Transactional Outbox, Durable Inbox, and Idempotent Consumers

A RabbitMQ retry workflow involves **at least three stateful systems**: the event emitter, the broker/queues, and the side-effect executor. No single AMQP ACK or durability flag turns those three parties into one distributed transaction.

### 16.1. Publisher Outbox Solves Lost Events After DB Commit

```mermaid
sequenceDiagram
    participant A as Order API
    participant DB as Orders DB + outbox
    participant R as Outbox relay
    participant MQ as RabbitMQ
    A->>DB: Transaction: order PAID + outbox(evt-42)
    DB-->>A: COMMIT OK
    R->>DB: Claim evt-42
    R->>MQ: Persistent publish evt-42
    MQ-->>R: Publisher confirm ACK
    R->>DB: Mark broker-confirmed
```

An outbox protects the **intent to publish** after a business commit, yet the relay can still crash **after broker confirm and before updating the DB**, re-publishing the same `eventId`. Consumers must be idempotent.

### 16.2. Durable Inbox Holds Events When Immediate Processing Is Impossible

Consumers can hit **ordering gaps**, prolonged downstream outages, or require manual review. Instead of holding deliveries unacked in RAM/threads for hours:

```text
RabbitMQ delivery
   ↓
DB transaction:
  - insert inbox(eventId, businessKey, status=WAITING_RETRY)
  - persist retry policy, attemptsUsed, deadline, nextAttemptAt
  - deduplicate via unique eventId + consumerGroup
   ↓
COMMIT
   ↓
Consumer ACKs delivery
   ↓
Retry scheduler processes inbox after deadline/backoff
```

After a durable handoff, ACKing the source is valid by design because **unfinished responsibility moved from RabbitMQ to the DB inbox**. If the JVM crashes, the scheduler still resumes. Enforce quotas, retention, and recovery plans for the inbox; databases are not infinite queues.

### 16.3. Put Idempotency Inside the Business Transaction

PostgreSQL example:

```sql
-- Unique constraint on (consumer_group, event_id).
BEGIN;

INSERT INTO processed_events(consumer_group, event_id)
VALUES ('billing', :event_id)
ON CONFLICT (consumer_group, event_id) DO NOTHING
RETURNING event_id;

-- Create invoice ONLY if INSERT produced a new row.
-- Same transaction:
--   validate business state
--   INSERT invoice with unique business key
--   UPDATE projection/status

COMMIT;
-- After COMMIT, ACK RabbitMQ delivery.
```

Never insert into `processed_events` in one independent transaction and write the invoice afterward: a crash in between marks the event **processed** while no invoice exists. For external side effects outside the DB, combine external idempotency keys/status APIs with sagas/reconciliation.

### 16.4. Three States to Separate When Answering Users

```text
ACCEPTED          : request durably accepted (e.g., DB/outbox commit)
BROKER_CONFIRMED  : broker confirmed publish per queue semantics
BUSINESS_COMPLETED: consumer effect committed and reconciled
```

A retried message may have been broker-confirmed multiple times while **business work remains pending/`FAILED_FINAL`**. Never report `BUSINESS_COMPLETED` just because RabbitMQ queue Ready dropped or a message entered the DLQ.

## 17. When Outcomes Are Ambiguous: Stop Retrying and Reconcile First

The riskiest error is not always a clear HTTP 500, but a **timeout after dispatching a side effect**. Example:

```mermaid
sequenceDiagram
    participant B as Billing consumer
    participant PG as Payment gateway
    participant DB as Billing DB
    B->>PG: Capture payment (idempotencyKey=ord-42)
    PG->>PG: Capture completes successfully
    Note over B,PG: HTTP response lost / timed out
    B->>DB: Mark state UNKNOWN + pending reconciliation
    Note over B: Do not send new capture with different key
    B->>PG: Query status by idempotencyKey/orderRef
    PG-->>B: CAPTURED
    B->>DB: Commit completed without recapturing
```

Blindly retrying with a new request ID risks double charging. Therefore `AMBIGUOUS` transitions to **`RECONCILE`**, not directly to `SCHEDULE_RETRY`. Only once there is evidence the gateway never received it, or an idempotency key prevents duplication per the provider contract, may a valid retry proceed.

### Publisher Timeouts Can Also Be Treated as UNKNOWN

If a publisher sends a RabbitMQ message and loses connection before receiving confirm, the broker **may already have received it**; retrying with the same `eventId` can create a duplicate delivery. This is `PUBLISH_UNKNOWN`, distinct from `BUSINESS_UNKNOWN` from external calls. **Two UNKNOWN types require different reconciliation**:

| Unknown State | What Is Unknown | Harm Mitigation |
| --- | --- | --- |
| `PUBLISH_UNKNOWN` | Whether broker accepted publish | Outbox replay with same `eventId`, idempotent consumer |
| `BUSINESS_UNKNOWN` | Whether downstream side effect occurred | Idempotency key/status API, reconciliation |
| `RETRY_HANDOFF_UNKNOWN` | Whether retry message entered retry lane | Hold source/inbox; confirm correlation and idempotent scheduling |
| `TERMINAL_HANDOFF_UNKNOWN` | Whether error case/DLQ retained message | Verify durable case/target; do not ACK and lose data |

Set a deadline on **reconciliation**; if the outcome cannot be proven, route to manual review/quarantine with an owner and escalation rather than calling APIs endlessly.

## 18. Retries and Ordering by Business Key

In a queue containing events `order-42 v1 → v2 → v3`, if v2 fails and moves to a **30-second TTL retry queue**, v3 can be processed **before** v2 returns.

```text
billing.work:
  order-42 v1  → processed
  order-42 v2  → retry.delay (waiting)
  order-42 v3  → handler sees immediately
```

**SAC (Single Active Consumer) and `prefetch=1` do not solve this** once v2 leaves the source queue. The retry policy must define an **ordering scope**:

1. Attach `aggregateId` and `version` from the source of truth.
2. Allow version N+1 to commit only if version N finished or was compensated per contract.
3. On a gap, move the event to a **durable inbox/hold store** rather than holding the delivery unacked forever.
4. Partition by `orderId` to scale throughput while maintaining per-key serialization.
5. During DLQ re-drives, never apply an old version on top of newer state and overwrite backwards.

### Do Not Halt the Entire System for One Poison Key

If key A fails permanently, hold A's sequence for triage while independent keys B/C keep progressing per design. To avoid **head-of-line blocking**, design per-key holds/partitioning, separate queue lanes, or workflow state machines. Never let one poison message turn into a requeue loop stalling all consumer workers.

## 19. Retries, Load Limits, and `connection.blocked` Incidents

When RabbitMQ raises a **memory/disk resource alarm**, publishing connections can be blocked. If every failing consumer immediately republishes to a retry exchange, in-flight confirms, blocked threads, and outbox backlogs can grow uncontrollably.

### Appropriate Response When the Broker Is Blocked

- Set a **`PAUSED` publishing gate** or throttle upon `connection.blocked`, high confirm latency, or excessive queue age.
- Never queue work into an unbounded `LinkedBlockingQueue`; use **count/byte-bounded buffers**.
- Keep unsent work in a **quota-bounded durable outbox/inbox**; when quotas fill, shed upstream admission with 429/503 instead of accepting unboundedly.
- Never retry publishes inside a blocked callback and never spawn new connections repeatedly to dodge alarms.
- Separate publishing connections from consuming connections in services that both consume and publish to reduce blocking contention.
- Ramp retry throughput back up gradually with **rate ramp-up + jitter** after unblocking while watching consumer capacity.

`connection.unblocked` does not prove **the broker has unlimited capacity** or that consumers drained the backlog. If source throughput still exceeds processing capacity, retry storms will resume even if every message is persistent/durable.

### Retry Storm Amplification and Queue Budgets

| Layer | Required Limit | When Exceeded |
| --- | --- | --- |
| In-process local retry | Max attempts/time/waiting threads | End local retry, durable handoff |
| Retry scheduler | Pending count/bytes, concurrency, due jobs/s | Pause admission, prioritize by business criticality |
| RabbitMQ retry queue | Approved TTL/retention/maxlen | Alert; never silently drop critical data |
| Publisher | In-flight confirm count/bytes and timeout | `UNKNOWN`, backoff, and recovery |
| Consumer | Prefetch, worker concurrency, external rate limit | Shed new work / trip circuit |
| DLQ/quarantine | Oldest case age, quota, and triage owner | Manual escalation, controlled capacity scaling |

Always **decide which error classes may be dropped** by contract before configuring queue overflow `drop-head` or short TTLs—never let the broker decide an event's business value.

## 20. Observability: Monitoring That Proves Retries Actually Stop

A dashboard showing only `queue ready`, `queue unacked`, and `DLQ depth` cannot prove attempt counts are bounded. Track **per-layer metrics**, especially **retries attempted, exhausted, delayed, terminal cases, and business completion**.

### 20.1. Minimum Signals

| Layer | Required Metric/Log | Question Answered |
| --- | --- | --- |
| Business event | `eventId`, `consumerGroup`, status, `maxAttempts` | Where is this event right now? |
| Attempt state | Attempts used, attempt started/finished, claim generation | Was the budget exceeded? |
| Error classification | Transient/permanent/ambiguous/order-gap and error code | Why did or didn't it retry? |
| Scheduler | Pending retry jobs, due jobs, oldest due age | Are retries stuck past due? |
| Backoff | Scheduled vs. actual retry time | Are delay/jitter enforced? |
| Broker | Ready, unacked, deliver/redeliver rates | How is the broker dispatching work? |
| Publisher | Confirm ACK/NACK/timeout, returned messages | Were retry publishes accepted/routed? |
| DLQ | Queue depth, oldest age, triage rate | Do terminal cases have an owner? |
| Quorum | Delivery-limit drops/dead-letters, quorum health | How are poison messages and replicas behaving? |
| Capacity | Retry worker concurrency, pending bytes, outbox quota | Are retries causing overload? |
| Downstream | HTTP 429/5xx, rate limits, circuit state, p95/p99 latency | Has the external fault recovered? |
| Business | `BUSINESS_COMPLETED`/terminal failure, SLA breaches | Did real business work succeed or stop cleanly? |

### 20.2. Application-Side Metric Names (Illustrative)

```text
consumer_business_attempts_total{consumer_group,outcome}
consumer_retry_scheduled_total{consumer_group,error_class}
consumer_retry_exhausted_total{consumer_group,stop_reason}
consumer_retry_pending_jobs{consumer_group}
consumer_retry_pending_bytes{consumer_group}
consumer_retry_oldest_age_seconds{consumer_group}
consumer_retry_scheduling_lag_seconds{consumer_group}
consumer_retry_reconcile_pending{consumer_group}
consumer_terminal_cases_total{consumer_group,reason}
consumer_manual_redrive_total{consumer_group,outcome}
consumer_business_completion_latency_seconds{consumer_group}
```

These are **application-defined metric names**, not all emitted automatically by RabbitMQ. Never put `eventId`, `orderId`, or stack traces in Prometheus labels because of **unbounded cardinality**. Use structured logs with IDs to trace individual events; metrics should group strictly by bounded labels.

### 20.3. Reconcilable Logs for a Retry Cycle

```text
INFO  event-received eventId=evt-42 attempt=1 maxAttempts=5
WARN  handler-failed eventId=evt-42 attempt=1
      errorCode=DOWNSTREAM_503 kind=TRANSIENT
INFO  retry-scheduled eventId=evt-42 nextAttemptAt=2026-11-28T08:00:10Z
      deadlineAt=2026-11-28T08:10:00Z
INFO  retry-handoff-confirmed eventId=evt-42 publishAttemptId=pub-19
INFO  source-delivery-acknowledged eventId=evt-42
INFO  event-received eventId=evt-42 attempt=2 maxAttempts=5
INFO  business-committed eventId=evt-42 invoiceId=inv-42
INFO  event-succeeded eventId=evt-42 attemptsUsed=2
```

Timestamps, IDs, and outcomes are illustrative. In real implementations, distinguish **DB attempt counters** from header-derived values; never log passwords, tokens, or raw payment payloads. `source-delivery-acknowledged` shows the consumer issued an ACK, not a guaranteed broker "ACK-of-ACK".

### 20.4. Alerts More Meaningful Than Queue Depth Alone

- `retry_exhausted_total` spikes above baseline.
- Oldest retry job approaches or breaches the **business deadline**, even if job count is small.
- `UNKNOWN` persists longer than the reconciliation SLA.
- Retry throughput exceeds an allowed share of total processing rate.
- Unowned or unresolved **terminal cases** exceed thresholds.
- Abnormal increases in quorum delivery-limit or DLQ `rejected` reasons.
- Broker resource alarms, `connection.blocked`, or confirm latency rising ahead of a retry storm.
- Business completion rate drops even while broker publisher confirm ACKs remain high.

Never automate DLQ purging when alerts fire. Default actions should be **throttling sources, capping retries, and triaging** with evidence.

## 21. Runbook: An Event Keeps Retrying Without Stopping

When the same `eventId` repeatedly appears, distinguish **multiple deliveries**, **multiple business attempts**, and **multiple publish attempts** before changing configurations.

### Step 1 — Lock Down Identity and Attempt Convention

Gather `eventId`, `consumerGroup`, source queue, retry queue(s), DLQ, business key, `maxAttempts`, `attemptsUsed`, `firstAttemptAt`, `deadline`, and policy version. Never guess `attemptsUsed` solely from `redelivered` or a single `x-death` entry.

### Step 2 — Locate the Repeating Layer

- **In-process:** how many times are the Spring Retry interceptor or HTTP library retrying?
- **Broker:** is the consumer calling hot `basicNack(requeue=true)` or is Spring container `defaultRequeueRejected=true` active?
- **Retry lane:** does a TTL retry queue have a DLX back to source without a stopping budget?
- **Publisher:** how many times did the relay time out on confirms and republish the same event ID?
- **Operator:** did a re-drive script resend the entire DLQ multiple times?

`deliveryTag`/`redelivered` logs only trace AMQP hops; they cannot tell whether a business transaction was re-invoked.

### Step 3 — Classify the Root Error

Inspect error codes, stack context, downstream statuses, and business state; determine `TRANSIENT`, `PERMANENT`, `AMBIGUOUS`, `ORDERING_GAP`, or `CAPACITY_PAUSE`. If code retries a permanent error, **fix the classifier**, do not simply raise `maxAttempts`.

### Step 4 — Inspect Source Topology and DLQ

Verify the source queue's effective DLX/DLRK, DLX type, binding to DLQ, retry queue TTL, and DLX back to the work queue. If the DLX is missing or unbound, `reject(false)` may never reach the DLQ; **do not assume old messages automatically reappear after fixing topology**.

**Read-only** CLI commands in vhost `/retry-lab`:

```bash
rabbitmqctl list_exchanges -p /retry-lab name type durable
rabbitmqctl list_queues -p /retry-lab \
  name type consumers messages_ready messages_unacknowledged arguments
rabbitmqctl list_bindings -p /retry-lab \
  source_name destination_name destination_kind routing_key arguments
rabbitmqctl list_policies -p /retry-lab
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
```

Backslash `\` line continuations follow POSIX shells; on Windows PowerShell, enter single-line commands with appropriate quoting. CLI columns vary across RabbitMQ versions; check `rabbitmqctl help` if needed. Never purge/delete production queues just to inspect a retry loop.

### Step 5 — Check Broker, Consumer, and Store Capacity

Inspect `messages_ready`, `messages_unacknowledged`, consumers, prefetch, deliver/ack/redelivery rates, queue age, DLQ depth, memory/disk alarms, quorum availability, and publisher confirms/returns. Check the retry state store: are **due jobs stuck**, are leases wedged, were counters updated **non-atomically**, or are stale workers overwriting state after lease expiry?

### Step 6 — Stop the Storm While Preserving Data

1. Pause retry schedulers/relays per policy or reduce concurrency/rate.
2. Halt claiming new jobs once budgets/capacity are exhausted without deleting accepted events.
3. Route poison events to owned terminal cases/quarantine.
4. For ambiguous side effects, move to `UNKNOWN` and **reconcile** before calling again.
5. Fix hot `requeue=true` policies, nested retries, or DLX loops.
6. Re-enable retries gradually with **jitter/ramp-up** only after downstream/broker recover.

### Step 7 — Reconcile Business Outcomes

After fixing, verify:

- Every event is `SUCCEEDED`, `FAILED_FINAL`, `QUARANTINED`, or `UNKNOWN` with an owner/plan.
- No duplicate business effects; unique constraints or gateway idempotency verified.
- Attempt counts **did not breach the configured budget**.
- Deadlines/oldest pending ages are within SLA.
- No hot loops remain and the DLQ has a triage owner.

Close the incident only when **business state and backlogs** are healthy, not merely when queue depth drops or the RabbitMQ connection unblocks.

### Management UI/HTTP API Topology Checks

```http
GET /api/queues/%2Fretry-lab/billing.work
GET /api/queues/%2Fretry-lab/billing.retry.10s
GET /api/queues/%2Fretry-lab/billing.failed
GET /api/exchanges/%2Fretry-lab/billing.dlx
GET /api/bindings/%2Fretry-lab
```

`%2Fretry-lab` is the URL encoding of vhost `/retry-lab`. Read APIs only over TLS with authorized accounts, never placing credentials in logs. Queue metadata alone does not reveal business attempts: correlate with the DB retry state and structured logs.

## 22. Failure Matrix and Stop Strategies

| Scenario | Auto-Retry Immediately? | Stop Point / Final Branch |
| --- | --- | --- |
| Single HTTP 503, budget left | Yes, with backoff | After `maxAttempts` or deadline |
| HTTP 429 with `Retry-After` | Yes if within deadline/quota | Wait per provider then stop at budget |
| Invalid JSON/schema | **No** | `FAILED_FINAL`, quarantine/error case |
| Business rule `ORDER_CANCELLED` | **No** | Terminal or compensation |
| HTTP timeout after payment capture | **No blind retry** | `UNKNOWN` + status reconciliation |
| Retryable DB deadlock | Yes, tightly bounded | Max attempts + log/alert if persistent |
| RabbitMQ publish confirm timeout | Do not assume failed | `PUBLISH_UNKNOWN` + idempotent replay |
| Consumer crash before ACK | Broker may redeliver | Dedup `eventId`, claim generation, budget |
| Consumer commits then loses ACK | May redeliver despite success | Recognize duplicate, ACK without repeating effect |
| Continuous `basicNack(requeue=true)` | **Never** valid delayed retry | Fix requeue policy, quarantine poison |
| Source queue DLX missing binding | Do not requeue to "fix" routing | Fix topology, replay from source of truth |
| TTL retry queue returns old event late | Only if causal/version valid | Durable hold/reconciliation by key |
| Quorum queue hits delivery-limit | Broker may dead-letter/drop per config | Triage, target DLQ, separate business counter |
| Deadline expired with attempts left | **No** | Terminal/compensation per contract |
| Attempt budget exhausted with deadline left | **No** | Terminal/manual review |
| Retry store quota full | Do not keep accepting unboundedly | Backpressure/pause, retain durable source |
| DLQ target unavailable | Never blindly ACK source | At-least-once transfer or durable case/recovery |
| Operator re-drives already-succeeded case | Do not repeat side effect | Reconcile, mark resolved |
| Code/parser fix deployed for poison event | Approved re-drive allowed | New audited retry epoch budget, rollback plan |

**Crucial distinction:** `PAUSED` due to **insufficient capacity** differs from `FAILED_FINAL` due to **unrecoverable business/data faults**. For PAUSED, retain pending work durably until capacity returns; for terminal failures, assign an owner/triage and terminate automatic retry loops.

## 23. Lab Suite for Bounding Retries and Defining Stop Conditions

**Mandatory environment:** development/test RabbitMQ or an isolated broker container, dedicated vhost, and synthetic data. Never drop quorum, fill disks, alter policies, purge queues, or re-drive real production messages. Use distinct `eventId`s and record a table of **attempts, nextAttemptAt, stopReason, businessResult** for every experiment.

### Exercise 1 — `maxAttempts` Includes the Initial Attempt

1. Build `RetryPolicy` with `maxAttempts=3` (attempts 1, 2, 3).
2. Mock handler always throwing `TransientException`.
3. On attempts 1 and 2, verify `SCHEDULE_RETRY`.
4. After attempt 3 fails, verify `STOP_FINAL`.
5. Record total handler invocations and retry lane publishes.
6. Test `maxAttempts=1` to confirm failure on the first attempt triggers **zero extra retries**.

**PASS:** at most three business attempts and at most two retry schedulings; no off-by-one "three extra retries".

### Exercise 2 — Permanent Errors Stop Early

1. Publish a JSON event missing a required field to `billing.work` in the lab.
2. Handler classifies `PERMANENT` before scheduling a retry.
3. Persist `FAILED_FINAL`/quarantine case with `eventId`, error code, and schema version.
4. ACK/reject source **only after durable handoff** per design.
5. Verify the retry queue has no copy of that event.

**PASS:** permanent errors **consume none** of the remaining retry attempts; a queryable terminal case exists.

### Exercise 3 — Deadline Expires Before Attempts Exhaust

1. Set `maxAttempts=8`, `deadline=now+15s`.
2. Fail business attempt 1 transiently with a 20s delay.
3. Policy must refuse to schedule an attempt **after the deadline**.
4. Use a test/fake clock to avoid sleeping 20s in unit tests.
5. Assert `stopReason=no-time-for-next-attempt`.

**PASS:** deadline overrides attempt budget; no expired job enters the retry queue.

### Exercise 4 — Exponential Backoff and Jitter

1. Use `baseDelay=2s`, `maxDelay=30s`, `maxAttempts=6`.
2. Verify delay caps for retries 1–5: 2, 4, 8, 16, 30 seconds.
3. With jitter, verify every delay is non-negative and **never exceeds the cap**.
4. Generate 1,000 synthetic events simultaneously and observe `nextAttemptAt` spread.
5. Test downstream returning `Retry-After`, ensuring delays honor the provider contract.

**PASS:** no negative/overflow delays; retry schedules disperse instead of firing at the exact same second.

### Exercise 5 — `basicNack(requeue=true)` Causes a Hot Loop

1. On a lab queue with only synthetic messages, make the handler always fail.
2. Call `basicNack(tag,false,true)` briefly and measure deliver/redeliver rate.
3. Stop the consumer to prevent sustained load storms.
4. Contrast with publishing retries with confirms to a 10s TTL queue followed by source ACK.
5. Add a retry budget so messages terminate in DLQ/case after configured attempts.

**PASS:** distinguish immediate requeue from delayed retry; no infinite loops designed.

### Exercise 6 — Spring Retry Stateless with Recoverer

1. Create a Spring Boot test using `RetryInterceptorBuilder.stateless().maxAttempts(3)`.
2. Mock service throwing a deterministic error; count listener invocations for **one delivery**.
3. Verify the recoverer stops after finite attempts without infinite requeue.
4. Enable valid source DLX/DLRK and verify error events route per policy.
5. Repeat with a **new broker redelivery** to see `maxAttempts(3)` alone is not a global budget.

**PASS:** clear distinction between local retry limits and business/global retry budgets.

### Exercise 7 — Two Retry Layers Amplify Request Counts

1. Mock HTTP client auto-retrying 3 times per handler invocation.
2. Listener interceptor `maxAttempts=2`.
3. Broker-delay workflow allows up to 4 processing rounds.
4. Measure worst-case actual HTTP attempts.
5. Establish a shared budget, reduce nested retries, or centralize attempt counting in the policy store.
6. Verify alerting when downstream request rate breaches thresholds.

**PASS:** never assume 4 broker rounds means "only 4 API calls"; calculate worst-case amplification accurately.

### Exercise 8 — Lost Confirm After Retry Publish

1. Consumer receives `lab-8`; attempt 1 fails transiently.
2. Publisher begins sending the retry copy to the delay queue, then simulate connection loss **before confirm arrives** in the lab.
3. Keep the source delivery unacked or retain a durable retry intent per policy.
4. Recover connection and retry with the same `eventId`.
5. Verify duplicates can appear and are handled idempotently.

**PASS:** `UNKNOWN` outcome is never assumed unsent; never ACK source under uncertain transfer without a durable backing store.

### Exercise 9 — Quorum Delivery Limit Does Not Equal Business Attempt Count

1. Create a quorum source queue on a test broker supporting `delivery-limit`.
2. Publish a message with an event ID and close the consumer channel before ACK several times to force redeliveries.
3. Observe broker-provided headers/counters.
4. Compare broker deliveries against actual business handler starts (DB writes).
5. Verify DLX/DLQ behavior upon hitting the delivery limit per policy.
6. Explain why broker counts cannot serve as the sole source for `maxAttempts`.

**PASS:** counters are clearly distinguished and failing messages terminate under both contracts.

### Exercise 10 — Two Workers Compete for the Final Attempt

1. Create retry job `eventId=lab-10`, `attemptsUsed=4`, `maxAttempts=5`.
2. Have two workers run `claim` concurrently via transactions.
3. Verify **at most one worker** acquires the valid 5th attempt.
4. Have worker A hold the lease until timeout, then let worker B claim per policy.
5. Verify generation/fencing blocks the stale worker from overwriting newer state.
6. For external side effects, verify idempotency keys prevent duplicates.

**PASS:** two concurrent claims never consume a single budget slot untracked or execute concurrently.

### Exercise 11 — Payment UNKNOWN Outcome Must Not Be Blindly Retried

1. Mock payment gateway "capture succeeds yet response times out".
2. Consumer catches `TimeoutException` and moves workflow to `BUSINESS_UNKNOWN`.
3. Do not issue a new capture with a new ID.
4. Mock status lookup returning `CAPTURED` for the idempotency key.
5. Consumer commits `BUSINESS_COMPLETED` and performs proper ACK/handoff.
6. Test status lookup returning "transaction not found" and verify the retry policy decides whether to retry using the **same idempotency key** per provider contract.

**PASS:** zero double charges despite timeouts; `UNKNOWN` has an owner and reconciliation path.

### Exercise 12 — Retry TTL Delivers Versions Out of Order

1. Publish `order-42` versions 1, 2, 3 in order.
2. Simulate version 2 failing and entering the retry delay queue.
3. Observe version 3 arriving before version 2 returns.
4. Enforce a business version gate so 3 cannot commit on top of state 1.
5. Save version 3 in a durable hold/inbox and ACK source after inbox commit.
6. Once version 2 succeeds, process version 3 from the hold store.

**PASS:** retries never regress DB state or bypass causal ordering.

### Exercise 13 — Terminal DLQ and Manual Re-Drive

1. Let a poison event exceed `maxAttempts` and persist a terminal case with `stopReason`.
2. Verify the event does not auto-run again across consumer restarts.
3. Fix the parser in a new version and approve a manual re-drive.
4. Create an **audited new retry epoch/attempt budget**, keeping business `eventId` stable.
5. Publish with confirms/returns and ACK/update the terminal case per protocol.
6. Verify idempotency prevents duplicate side effects if the operator triggers re-drive twice.

**PASS:** terminal means "no auto-retry"; manual recovery occurs only with control and audit trails.

### Exercise 14 — Retry Quotas and Resource Alarms

1. In the lab, set small count and byte quotas on the outbox/retry scheduler.
2. Simulate broker `connection.blocked` in a controller or trigger a resource alarm on an **isolated** broker per authorized test steps.
3. Submit more work; once quotas fill, the API must shed admission/return 429 or 503 per contract.
4. Verify no unbounded RAM queues or futures accumulate.
5. After unblocking, ramp up retry throughput with jitter and watch pending age shrink.
6. Never delete DLQs/source queues or shut down production nodes to run tests.

**PASS:** retry policy halts load growth while the broker is blocked, while accepted work remains durably stored.

### Exercise 15 — Chaos Test: Consumer Crash After Business Commit

1. Consumer receives an event, commits business work, and inserts into `processed_events`.
2. Simulate process/channel death right before ACK.
3. Let RabbitMQ redeliver to another consumer.
4. New consumer recognizes the event was processed, avoids wasting business attempts, and ACKs the new tag.
5. Verify publisher confirms/retry histories are never used as proof of business success.

**PASS:** duplicate deliveries cause neither duplicate business effects nor inflated `attemptsUsed`.

### Acceptance Table

| Goal | Verification |
| --- | --- |
| Bounded attempts | Business attempts never exceed configured max |
| Permanent errors | Zero retries; moves to owned terminal/quarantine |
| Deadline | No attempt scheduled past deadline |
| Backoff/jitter | Capped delays, dispersed retry timestamps |
| Broker requeue | No unintended hot loops |
| Publisher uncertainty | `UNKNOWN`, never drop source prior to handoff |
| DLQ | Topology routes properly; never assume at-most-once is always safe |
| Quorum | Broker delivery limit kept distinct from business counter |
| Concurrency | Atomic claim/lease generation; stale workers blocked |
| Side effects | Idempotent, reconciled when unknown |
| Ordering | Never commit version N+1 before N |
| Overload | Bounded retry queue/store, upstream backpressure |
| Operations | Audited manual re-drive, no auto-looping |

## 24. Case Study: One Poison Message Kept the Retry Queue Spinning All Afternoon

An invoicing system used RabbitMQ direct exchange `billing.events` and `billing.work`. Its listener configured local Spring Retry `maxAttempts=3`, yet the Spring container remained configured to **requeue errors after the interceptor** via an incorrect handler path; simultaneously `billing.work` had a DLX to a TTL retry queue routing back to source, **with no global attempt budget**. A schema-invalid event with `eventId=evt-invalid-42` arrived at 09:00.

### Failure Timeline

```text
09:00:00  Publish evt-invalid-42; publisher confirm ACK.
09:00:01  Listener attempt #1: deserialize/validation failed.
09:00:02  Listener attempt #2: same deterministic failure.
09:00:04  Listener attempt #3: same deterministic failure.
09:00:04  Container requeue/DLX retry per misconfiguration.
09:00:14  Event returns to source; interceptor runs 3 local attempts again.
09:00:24  Event returns once more.
...
09:30:00  Final DLQ still empty, application logs huge, backlog growing.
```

Times and mechanisms in this timeline illustrate a **misconfiguration**, not the default across all Spring AMQP versions. The root fault was **invalid schema** so retrying could never fix it, yet every layer kept permitting retries.

### Root Cause Analysis

1. **Wrong classifier:** `PERMANENT` treated as `TRANSIENT`.
2. **No global `maxAttempts`:** interceptor capped attempts per delivery, while broker retries spawned new deliveries.
3. **No deadline:** bad event kept returning to source.
4. **Retry loop lacked a terminal branch:** no error case/quarantine saved after budget exhaustion.
5. **Insufficient metrics:** dashboard tracked only queue ready, lacking `retry_exhausted_total` or distinct retrying events.
6. **Missing DLQ owner:** operations had no re-drive/terminal-case runbook.

### Remediation Plan

```mermaid
flowchart TB
    A["evt-invalid-42"] --> V{"Validate schema"}
    V -->|"Invalid permanent"| F["Persist FAILED_FINAL<br/>errorCode=UNSUPPORTED_SCHEMA"]
    V -->|"Valid"| H["Business handler"]
    H -->|"Transient"| B{"attemptsUsed < 5<br/>deadline left?"}
    B -->|Yes| R["Schedule retry with backoff"]
    B -->|No| F
    R --> H
    F --> Q["Quarantine/DLQ owner"]
    H -->|Commit succeeded| S["SUCCEEDED + ACK"]
```

- Classify validation/schema errors as **permanent**, persist terminal cases, and stop auto-retrying.
- Set `maxAttempts=5` including the first run and `deadline=15 minutes` for applicable transient faults.
- Add retry store quotas and classify `AMBIGUOUS` to reconciliation.
- Enable/verify DLX/DLRK/bindings and establish a durable DLQ/error case store.
- Enforce idempotency by event ID and transactions inside Billing.
- Add regression tests for **poison messages, retry timeouts, duplicate deliveries, and manual re-drives**.
- Monitor terminal rates, pending retries, oldest age, and business completion.

### Desired Outcome

Invalid events transition to `FAILED_FINAL` immediately upon detection, preserving `eventId` and reason with an assigned owner; they **never return to the work queue** across consumer restarts. Valid events behind them continue flowing within capacity. Once the parser is fixed, operators can run an audited re-drive with version/schema validation and idempotency.

## 25. Operations, Permissions, and Security for Retries and Terminal Cases

Retry systems retain records, headers, and error payloads often much longer than normal messages. Enforce a clear **security/retention policy**:

- **Least privilege:** publishers only get write access to needed exchanges, consumers read queues, and only topology owners hold configure/policy permissions.
- **Controlled re-drives:** designated roles/operators promote cases `FAILED_FINAL → MANUAL_REVIEW → PENDING` with full audit of who/when/why, counts, and retry epochs.
- **Never trust sender headers:** `x-app-attempt`, `eventId`, or `errorCode` can be forged; verify producer identity/schema and rely on durable DB state for accurate counting.
- **Never log raw failure bodies** if they contain PII/payment secrets/tokens; log correlation IDs and error codes, and restrict DLQ/Management UI access.
- **Retention and data deletion:** DLQs, inboxes, outboxes, and terminal cases all need retention periods/quotas, backups/replays per requirements, and compliant deletion/anonymization workflows.
- **Never purge to clear backlogs:** dead letters may be unprocessed business data; deleting them breaks reconciliation and business obligations.
- **Never spawn unbounded workers on errors:** concurrency, in-flight confirms, outbound API rates, and circuit breakers must be capped.
- **Appropriate Quorum/HA:** durable classic queues do not auto-replicate across nodes; pick queue types/replication per RPO/RTO while keeping idempotency.
- **Kubernetes shutdown:** stop taking new deliveries, halt claiming new retry batches, let active transactions finish within deadline, and durably persist pending/unknown state upon pod termination.

### Manual Re-Drive Is a New Business Operation

When a `FAILED_FINAL` case is retried:

```text
Original eventId: evt-42
Original retry epoch: 1
Original status: FAILED_FINAL

Operator approved after fix:
  - audit case reopened
  - retry epoch: 2
  - eventId remains stable to prevent duplicates
  - policy version + reason + operator recorded
  - new attempts budget granted only if business contract permits
```

**Never auto-reset `attemptsUsed` when a consumer restarts** or a DLQ message is re-driven: otherwise repeated restarts bypass all limits. A new retry epoch requires an **explicit decision, identity, and audit trail**, and must still check whether the business effect already happened.

## 26. Review Questions and Design Exercises

1. **Why are infinite retries dangerous?** Name three impacted resources and one business risk.
2. With `maxAttempts=5` **including the first run**, how many retries remain after attempt #1 fails?
3. Why is a **deadline** needed alongside `maxAttempts`?
4. When HTTP 503 occurs, is retrying always valid from a business standpoint?
5. On a permanent schema error, should you choose `requeue=true` or `FAILED_FINAL`?
6. Does `basicNack(tag,false,true)` automatically apply a 30-second backoff?
7. Contrast in-process local retry, broker requeue, and TTL + DLX retry queues.
8. Why is `x-death.count` not a business attempt counter?
9. Does quorum queue `delivery-limit` completely replace application `maxAttempts`?
10. Does `RetryInterceptorBuilder.stateless().maxAttempts(3)` guarantee at most three executions across the entire event lifecycle?
11. An HTTP client tries 3 times, local handler retries 4 times, and broker-delay workflow allows 5 rounds; what is the maximum HTTP calls in a multiplicative model?
12. How should downstream `Retry-After` be factored into backoff and deadlines?
13. A scheduled retry got a publisher confirm, yet the source ACK was lost. Why can a duplicate arise?
14. Is a publisher confirm timeout proof that the broker did not receive the retry message?
15. Why must consumers enforce idempotency using `eventId` and unique business keys?
16. Two workers simultaneously read `attemptsUsed=4` with max=5; without atomic claiming, what bug occurs?
17. What problem do fencing tokens/claim generations solve when a lease expires?
18. If an attempt is counted at claim time and the JVM crashes before the handler runs, is budget consumed? What trade-off is this?
19. A consumer calls the payment gateway, which completes, yet the response is lost. Should it retry with a new transaction ID?
20. How does `PUBLISH_UNKNOWN` differ from `BUSINESS_UNKNOWN`?
21. How does stopping retries due to a **capacity pause** differ from stopping due to a **permanent failure**?
22. Why can ACKing source before persisting a retry intent/terminal case lose work?
23. DLX/DLQ exist, yet the binding is wrong. Does `basicReject(false)` guarantee messages reach the DLQ?
24. Version 2 goes to TTL retry while version 3 arrives and processes first. How do you preserve causal ordering?
25. Why should `connection.blocked` never make publishers open unbounded connections?
26. Which metrics prove a poison event stopped retrying and has an owner?
27. A DLQ has a long backlog; should you automatically re-drive the whole DLQ to shrink depth?
28. If an operator re-runs a terminal event after a code fix, are a retry epoch/audit and business state reconciliation needed?
29. How do `202 Accepted`, publisher confirm ACK, and `BUSINESS_COMPLETED` differ?
30. When should you escalate from automatic retries to manual review instead of extending backoff?

**Quick Answer Hints:** (1) retry storm/duplicates/backlog; (2) up to 4 retries; (3) validity and SLO; (4) must check business state; (5) terminal/quarantine; (6) no; (7) local holds delivery, requeue is immediate, TTL routes via queue; (8) dead-letter history differs from handler runs; (9) no; (10) no, interceptor scope only; (11) 3×4×5=60; (12) wait per contract without exceeding deadline; (13) new publish succeeded alongside source redelivery; (14) no, outcome unknown; (15) duplicate deliveries and publish retries; (16) oversubscription; (17) stale workers; (18) yes, safety/liveness; (19) no, must reconcile; (20) broker hop vs. side-effect hop; (21) pause keeps pending work, terminal concludes; (22) loses durable handoff; (23) no; (24) version gate/hold inbox; (25) cluster-wide alarm and memory pressure; (26) exhausted/terminal counts, case state; (27) no, classify and scope; (28) yes; (29) intake, broker, and business milestones; (30) budget/deadline exhausted, permanent, or unreconcilable unknown.

## 27. Production Implementation Checklist

| Question | Acceptance Criterion |
| --- | --- |
| Does `maxAttempts` explicitly include the first attempt? | Yes, unit-tested against off-by-one errors |
| Are transient/permanent/unknown/order-gap classified? | Yes, classifier with stable error codes |
| Is there a business deadline/max elapsed time? | Yes, expired operations never retry |
| Is there capped backoff and jitter? | Yes, avoids thundering herds |
| Are `Retry-After` and provider rate limits honored? | Yes, while respecting total budget |
| Are nested HTTP/local/broker retries bounded? | Yes, worst-case amplification calculated |
| Is there a single source of truth for business attempts? | Yes, durable store/atomic counter or equivalent contract |
| Are leases and generation/fencing used for multi-worker setups? | Yes, stale workers cannot overwrite |
| Are business side effects idempotent? | Yes, unique event/business keys inside transactions |
| Do side-effect timeouts enter `UNKNOWN`? | Yes, reconciliation precedes blind retries |
| Does the consumer ACK only after commit or durable handoff? | Yes, never ACK in `finally` |
| Do retry publishes use confirms and returns when routing matters? | Yes, timeouts treated as `UNKNOWN` |
| Are retry/TTL/DLX/routes tested? | Yes, messages return to the right work queue |
| Are hot requeue loops (`requeue=true`) avoided? | Yes, tested with poison messages |
| Do source DLX/DLRK/DLQs have owners, bindings, and retention? | Yes, never assume DLX creates a DLQ |
| Are at-most/at-least-once dead-lettering semantics understood per queue type? | Yes, reliability level chosen deliberately |
| Do exhausted budgets move to `FAILED_FINAL`/quarantine? | Yes, durable case with triage owner |
| Is capacity `PAUSED` distinguished from terminal failures? | Yes, pending work is never discarded |
| Are retry scheduler/outbox/inbox counts + bytes bounded? | Yes, upstream backpressure applied |
| Are broker alarms/blocked states and retry storms monitored? | Yes, metrics + alerts configured |
| Is side-effect status checked after redeliveries? | Yes, no duplicate applications |
| Is version/ordering protection present for delayed retries? | Yes, per-key sequence/inbox if needed |
| Do manual re-drives require approval/audit/retry epoch? | Yes, attempts are never silently reset |
| Are graceful shutdown and crash recovery designed? | Yes, deadlines and durable pending state |
| Are exhausted/unknown/oldest retry age metrics tracked? | Yes, end-to-end dashboards |
| Are max attempts, deadlines, concurrency, lost confirms, and DLQs tested? | Yes, lab/CI integration tests |
| Is purging DLQs/source queues forbidden as an alarm fix? | Yes, runbook and least-privilege access |
| Does `BUSINESS_COMPLETED` require downstream proof? | Yes, never inferred solely from publisher confirms |

## 28. Summary

A reliable RabbitMQ retry mechanism needs **predefined stopping conditions**, not an infinite `catch → nack(requeue=true)` loop. First, classify errors as **transient, permanent, ambiguous, ordering gap, or capacity pause**. Next, define **`maxAttempts` explicitly counting the first run, deadlines, exponential backoff/jitter, and retry throughput quotas**. Once retry conditions fail, stop automatic retries and **persist a durable terminal case/quarantine or reconciliation state** with clear ownership.

`x-death`, `redelivered`, and quorum `delivery-limit` assist with **broker-level** visibility or caps, yet cannot replace an atomically managed **business attempt counter**. Java clients/Spring AMQP provide manual ACK, publisher confirms/returns, retry interceptors, and DLX/DLQ, though none automatically fuse retry publishing and source ACKs into an exactly-once transaction. Combine **durable outbox/inbox, idempotency, leases/fencing, bounded buffers, safe handoffs, and recovery**.

A retry policy meets requirements when it **retries only eligible errors within budget**, never hides failed executions, never amplifies load unboundedly, never duplicates side effects, and provides conclusive evidence that every business event **succeeded, stopped cleanly, or is actively reconciling**.

### References

- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK/confirm and guarantee boundaries.
- [RabbitMQ – Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basic.nack`, `requeue`, and redelivery.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter reasons, DLX routing, policies, and at-least-once quorum dead-lettering.
- [RabbitMQ – Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): queue/message TTL and delay limitations.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery-limit, replication, and dead-lettering reliability.
- [RabbitMQ – Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): outstanding deliveries and consumer-side backpressure.
- [RabbitMQ – Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms and publisher blocking.
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection recovery, redeliveries, and publisher confirms.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Java `basicAck/basicNack`, channels, and confirm callbacks.
- [Spring AMQP – Resilience and Recovering from Errors](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): retry interceptors and exception recovery.
- [Spring AMQP – Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): recoverers/error handlers and reject/requeue.
- [Spring AMQP – Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers and ACK modes.
- [Spring AMQP – RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publishing confirms/returns.
