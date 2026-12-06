# Defining Criteria for Data Loss, Duplicate Delivery, and Recovery Time

When introducing RabbitMQ into an asynchronous system, asking "Did we lose any messages?" is not precise enough to evaluate reliability. A message may be waiting in a queue, confirmed by the publisher yet unconsumed, delivered to a consumer multiple times, or ACKed even though the business transaction failed. Likewise, a broker might come back online in 30 seconds while draining the backlog takes two hours. Therefore, you need **measurable, testable criteria** for three dimensions: **data loss**, **duplicate delivery**, and **recovery time**.

This lesson belongs to the **Delivery Guarantees** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` (`INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`): building asynchronous messaging systems with exchanges, queues, bindings, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations. Here those mechanisms are not examined in isolation—they are used to design **acceptance criteria and end-to-end measurement workflows**.

## 1. Learning Objectives

After this lesson, you can:

1. Write **verifiable definitions** for lost events, late events, duplicate deliveries, and duplicate business side effects.
2. Distinguish **producer committed**, **broker confirmed**, **queued message**, **consumer received**, and **business committed**.
3. Define denominators and observation windows for SLIs/SLOs: loss rate, duplicate-delivery rate, duplicate-business-effect rate, end-to-end latency, and recovery time.
4. Explain **RPO, RTO, MTTR** in the context of both the broker and the full pipeline, avoiding equating node uptime with every order having been processed.
5. Build a reconciliation schema keyed by `eventId`/`subscriberName` along with state transitions across outbox, publish attempts, and consumer processing.
6. Design intentional experiments for disconnects, failovers, stopped consumers, bad bindings, queue TTL, and retries.
7. Feed measured outcomes into release gates, alerts, runbooks, and architectural decisions.

## 2. Guarantee Scope Must Be Defined Before Measuring

RabbitMQ does not automatically know what an event means to the business. Before picking formulas, the team must agree on:

- **Source of truth:** `orders` table, `outbox_events`, payment system, or elsewhere?
- **Unit of protection:** each *business event* `eventId`, each *publish attempt*, each *delivery*, or each *business effect* such as creating an invoice?
- **Mandatory subscribers:** must both Billing and Audit process, or Billing only? On a topic exchange fanning out to multiple queues, each subscriber has its own outcome.
- **Start boundary:** when the business transaction commits, when the outbox row appears, or when the publisher starts sending?
- **End boundary:** when RabbitMQ sends publisher confirm, when the consumer ACKs, or when the outcome is durably persisted in the target system?
- **Observation window:** after 5 minutes unprocessed, is it *late* or truly *lost*? Both must be separated.
- **Permitted exclusions:** do messages rejected for invalid schema, expired past a business deadline, or filtered by contract count as losses?

Running example used throughout:

```text
Order Service:
  DB transaction -> order O-1001 + outbox event evt-1001
  publish exchange="orders.events", routingKey="orders.created"

RabbitMQ topic exchange:
  billing.orders <- orders.created
  audit.orders   <- orders.#

Billing:
  processes evt-1001 -> creates invoice -> commits DB -> consumer ACK

Audit:
  processes evt-1001 -> writes audit record -> commits DB -> consumer ACK
```

Under this contract, **one committed valid event** creates **two processing obligations**: Billing and Audit. Billing finishing does not mean Audit finished; the broker confirming publish also does not automatically satisfy either obligation.

### What Is the System Measuring?

```mermaid
flowchart LR
    API["Order API"] --> TX[("DB commit: order + outbox")]
    TX --> PUB["Outbox publisher"]
    PUB -->|"basic.publish"| E["Exchange: orders.events"]
    E -->|"binding"| QB[("billing.orders")]
    E -->|"binding"| QA[("audit.orders")]
    QB --> CB["Billing consumer"]
    QA --> CA["Audit consumer"]
    CB --> DBB[("Invoice committed")]
    CA --> DBA[("Audit committed")]
    PUB -.->|"publisher confirm / return"| TX
    CB -.->|"consumer ACK"| QB
    CA -.->|"consumer ACK"| QA
```

Every arrow is a boundary that can fail. Measuring only `publisher confirm ACK` covers only part of the journey; measuring only `messages_ready=0` still tells you nothing about whether invoices or audits committed.

## 3. Standard Vocabulary: Event, Attempt, Delivery, and Effect

| Unit | Example ID | When can multiples exist? | Used to measure |
| --- | --- | --- | --- |
| **Business event** | `eventId=evt-1001` | One event can be published/replayed multiple times | Event loss and end-to-end completeness |
| **Publish attempt** | `evt-1001:attempt:2` | Retries after NACK, return after topology fix, or `UNKNOWN` | Confirms, returns, publish latency, retries |
| **Broker message instance** | Queued message copy | One publish routes to multiple queues; multiple publishes carry same event ID | Backlog / storage / routing |
| **Consumer delivery** | `channel + deliveryTag` | Requeue/redelivery or duplicate publishes | Delivery attempts, redelivery rate |
| **Business effect** | `invoiceId=INV-O-1001` | Side effect may repeat if non-idempotent | Business duplicates, correctness |

**Never treat an AMQP delivery tag as an event ID.** Delivery tags are channel-scoped; a new channel or another consumer can reuse the same integer. Publisher confirm sequence numbers are also scoped to the publisher channel and do not identify an event across retries.

An event ID must remain **stable** across retries of the same event. Generate a new event ID only when a genuinely new business event occurs. Consumers should verify both `eventId` and an appropriate payload/version fingerprint so an accidentally reused ID with a different payload is never silently skipped.

## 4. Defining "Data Loss" by Provable Conditions

Never label every event not yet seen at a consumer as `LOST`. Distinguish:

| Classification | Observable conditions | Meaning |
| --- | --- | --- |
| **IN_PROGRESS** | Event committed, still in outbox/queue or consumer processing, before deadline | Not lost yet |
| **LATE / SLO_VIOLATION** | Processing deadline passed, yet a valid recovery path remains | Delayed; not automatically lost |
| **UNKNOWN** | Cannot determine which publish/delivery succeeded due to lost signals | Lacks evidence; needs reconciliation |
| **RECOVERABLE** | Business effect missing, yet copy remains in outbox, DLQ, source of truth, or replay log | Recoverable via procedure |
| **UNRECOVERABLE_LOSS** | Mandatory event committed, **no valid source left to reconstruct/replay**, and required business effect missing | Contracted work/data loss |
| **INTENTIONALLY_EXCLUDED** | Event dropped under an approved business policy with audit trail | Not counted as loss if contract permits |

Suggested operational definition:

> An event is considered **unrecoverably lost** for subscriber S if the event committed at the source of truth within S's mandatory scope, S lacks a durably confirmed business outcome, and no valid recovery/replay path remains under retention policies or accessible data sources.

With a requirement like "all events must complete within 5 minutes," an event processed at 8 minutes is a **processing-time violation**, not necessarily **data loss**. Merging both into one metric misleads severity reporting and drives wrong fixes.

### Limits of Provability

In distributed systems, one side can miss a confirm/ACK even though the other side committed. **Absence of signal does not prove an action did not happen.** Therefore:

- Model `UNKNOWN` explicitly rather than forcing it into `FAILED` or `SUCCESS`.
- Reconcile using the **source of truth** and target state, not callbacks alone.
- Keep event IDs stable for safe retries.
- Define clear criteria for transitioning `UNKNOWN` into `RECOVERABLE`, `PROCESSED`, or `UNRECOVERABLE_LOSS`.

## 5. Data-Loss Metrics: The Denominator Matters More Than the Numerator

For mandatory events, define the set:

\[
E_W = \{\text{valid, committed events within window } W\}
\]

For subscriber `s`, let `required(e,s)` indicate the contract requires `s` to process `e`. The obligation set is:

\[
O_W = \{(e,s)\mid e\in E_W,\ \operatorname{required}(e,s)\}
\]

After a **sufficiently mature window** (past deadline and reconciliation time), define:

\[
\text{Unrecoverable loss rate}
=\frac{\#\{\text{obligations in }O_W\text{ verified unrecoverably lost}\}}
{\#O_W}
\]

And:

\[
\text{Late completion rate}
=\frac{\#\{\text{obligations completed after deadline}\}}
{\#O_W}
\]

**Never use consumer-received message count as the denominator**: events lost before reaching the consumer vanish from the denominator, making the metric look artificially good. The denominator must come from **committed source events and defined subscriber obligations**.

### Worked Numerical Example

On a test day, 10,000 valid `orders.created` events occurred, and only **Billing** is a mandatory subscriber for this measurement. End-of-window reconciliation yields:

| Outcome | Event count | Classification |
| --- | ---: | --- |
| Billing committed within 5 minutes | 9,950 | On time |
| Billing committed after 5 minutes | 45 | Late, not lost |
| Uncommitted, still in DLQ and replayable | 4 | Recoverable |
| Uncommitted and all replay sources lost | 1 | Unrecoverable loss |
| **Total** | **10,000** | **Denominator from producer DB** |

Here, **unrecoverable loss rate = 1 / 10,000 = 0.01%**; on-time completion at reconciliation is **9,950 / 10,000 = 99.5%**; the four events in the DLQ are **not unrecoverably lost**, though they likely breached the timeliness SLO. Report these metrics separately instead of claiming "the system is 99.99%" without stating what is measured.

If Audit is also a mandatory subscriber, the **obligation** denominator becomes 20,000 for the same 10,000 events unless the contract defines otherwise. Never sum Billing ACKs and Audit ACKs and call that "unique events."

## 6. Duplicate Delivery: Three Distinct Phenomena

**Duplicate delivery** means the same business event is delivered more than once, without necessarily causing a business error. **Duplicate business effect** means the same event triggers a business mutation more times than permitted.

| Phenomenon | Example | Necessarily a bug? | How to measure |
| --- | --- | --- | --- |
| **Duplicate publish** | Outbox worker resends `evt-1` when confirm #1 was lost | Can be correct recovery behavior | Publish attempts per event |
| **Duplicate delivery** | Consumer receives `evt-1` twice due to lost ACK | Acceptable under at-least-once | Delivery attempts per subscriber / event ID |
| **Duplicate processing attempt** | Consumer runs handler again, hits unique key, skips | Normal when idempotency works | Handler invocations vs distinct event IDs |
| **Duplicate business effect** | Creates two invoices for same `orderId`/`eventId` | **Critical bug** if contract requires one | Reconcile DB / system of record |

Key insight:

**A rising duplicate-delivery rate after failover does not prove reliability degraded.** It can simply be normal at-least-once recovery while idempotent consumers prevent duplicate effects. Measure **two separate metrics** so goals aren't confused:

\[
\text{Duplicate delivery fraction}
=\frac{\#\text{delivery attempts beyond the first for each }(eventId,subscriber)}
{\#\text{total delivery attempts}}
\]

\[
\text{Duplicate business effect rate}
=\frac{\#\text{event/subscriber pairs with side effects exceeding contract}}
{\#\text{successfully processed event/subscriber pairs}}
\]

Suppose Billing receives 1,020 deliveries across 1,000 distinct events; if 20 were redeliveries of previously seen events, duplicate delivery fraction is **20 / 1,020 ≈ 1.96%**. If all 20 were caught and skipped cleanly via an idempotent transaction, **duplicate business effect rate = 0**. Those two figures are completely consistent.

### Do Not Equate the `redelivered` Flag with "Total Duplicates"

RabbitMQ's envelope carries `redelivered` for queue-level redeliveries—helpful for observability, yet **not a complete history of all publishes with the same event ID**. A publisher retry can push a **brand-new message with the same event ID** into the queue; the first delivery of that new message need not have `redelivered=true`. To count duplicates accurately, correlate **`eventId` + subscriber ID**, not the envelope flag alone.

### When Are Duplicates Acceptable?

- **Redelivery:** acceptable when consumers deduplicate, ACK properly, and SLAs allow it.
- **Repeated reports:** acceptable only if the contract permits multiple independent outputs; define an appropriate **idempotency scope**.
- **Payments:** generally never accept **charging twice** for the same request; requires idempotency keys or fencing/reconciliation with the payment provider.
- **Email/notifications:** tolerance differs from payments, yet user impact and anti-spam deduplication policies must still be defined.

## 7. Recovery Time: RPO, RTO, MTTR, and Backlog Lag

For RabbitMQ, separate **zero-data-loss objectives** from **fast-resumption objectives**.

| Concept | Proper interpretation | Notes |
| --- | --- | --- |
| **RPO — Recovery Point Objective** | Max acceptable data loss, typically expressed as time span lost on recovery; may also bound event count | Must specify **which data and commit point** are protected |
| **RTO — Recovery Time Objective** | Max elapsed time from defined incident start until required capability is restored | Broker online does not automatically mean the full pipeline recovered |
| **MTTR — Mean Time To Recovery/Restore** | Average recovery duration across incidents per measurement definition | Averages can hide very long p95/p99 tails |
| **Backlog drain time** | Time to clear accumulated messages after an outage | Can far exceed broker restart time |
| **End-to-end event latency** | From source event commit to subscriber business outcome | Reflects user/system experience better than broker uptime alone |
| **Detection time** | From incident start until detected/alerted | A major component of total recovery time |

Never casually claim "RabbitMQ's RPO is 0" without stating the **source** and **failure model**. With a durable outbox, publisher confirms, quorum queues, and retained replay sources, a system can target **zero loss of committed events** across defined failure scenarios; that **is not an absolute guarantee** against total data destruction, accidental deletion, app bugs, misconfigured retention, or correlated multi-component failures.

### Two Common Yet Different Definitions of RTO

**Infrastructure RTO:** from `broker unavailable` until clients reconnect and queues/quorum can publish/consume again.

**Business pipeline RTO:** from when the incident breaks business criteria until **mandatory events resume processing within SLA**, and backlog/reconciliation criteria for recovery are satisfied.

```mermaid
flowchart LR
    A["10:00 Incident begins"] --> B["10:10 Broker back up"]
    B --> C["10:15 Queue/quorum ready"]
    C --> D["10:25 Publisher resumes sending"]
    D --> E["11:10 Consumer drains backlog"]
    E --> F["11:20 Reconciliation finishes"]
```

In this illustrative timeline, the broker becomes unavailable at 10:00 and ready around 10:15, so **infrastructure recovery ≈ 15 minutes**. Yet if the exit criterion is **backlog drained and reconciled at 11:20**, **business recovery ≈ 80 minutes** from 10:00. Reporting only "recovered in 15 minutes" hides the 65 minutes during which user tasks stayed delayed.

### Define Measurement Timestamps Clearly

```text
t0 = first moment mandatory processing capability is disrupted
t1 = incident detected / alerted
t2 = broker/queue ready to accept and deliver messages again
t3 = publisher/consumer reconnected and processing new traffic
t4 = backlog and overdue events reconciled within threshold

Detection latency = t1 - t0
Broker availability recovery = t2 - t0
Pipeline restart recovery = t3 - t0
Business recovery = t4 - t0
Backlog catch-up after broker = t4 - t2
```

Record timestamps using sufficiently synchronized clocks. When timestamps span multiple hosts, account for clock skew and state measurement tolerances. Within a single process, prefer a monotonic clock; in DB reconciliation, use standardized UTC timestamps consistently.

## 8. A Sample SLI/SLO Suite for Sign-Off

Illustrative example for `orders.created`. Thresholds **are not RabbitMQ defaults**; tune to business needs and operational capacity.

| SLI | Proposed definition | Example SLO |
| --- | --- | --- |
| **Event conservation** | Fraction of committed source events with a business outcome or valid replay path after reconciliation window | Zero mandatory events unrecoverably lost across committed failure models |
| **Timely Billing processing** | Billing events committed within 5 min / total mandatory committed Billing events old enough to evaluate | ≥ 99.9% over a 30-day window |
| **Duplicate business effect** | Events creating >1 invoice within the same idempotency scope / events with invoices | 0 incidents in measurement window |
| **Recovery time** | From processing-disrupting incident until new flow and backlog meet recovery thresholds | ≤ 30 min for single-node failure within failure model |
| **Publish confirmation latency** | p99 duration from publish attempt → classified confirm/return | Threshold set from measured p99 and outbox SLA |
| **Outbox age** | Age of oldest source event in `READY`/`UNKNOWN`/`RETRY_WAIT` | Alert before risking processing SLO breach |
| **DLQ actionable backlog** | Obligations sitting in DLQ awaiting investigation past handling limit | Zero DLQ events past SLA without ticket/owner |

**Prerequisites for meaningful SLOs:**

1. **Complete denominator:** drawn from source transactions and subscriber obligations, not just messages the broker saw.
2. **Mature evaluation window:** never score an event committed 2 seconds ago as "breached 5-minute SLA."
3. **Outcome classification:** keep `processed`, `late`, `recoverable`, `unrecoverable`, and `excluded` distinct.
4. **Per-subscriber deadlines:** Billing and Audit may have different SLAs.
5. **Failure-model scope:** single worker crash, node failover, network drop, and full-region outage cannot share one promise unless the architecture covers all of them.
6. **User impact:** zero duplicate delivery is impractical under at-least-once; a far better goal is **zero duplicate business effects**.

### Timeliness SLOs and the "Error Budget"

If 30 days contain 1,000,000 valid Billing obligations, a 99.9% within-5-minutes SLO permits at most **1,000 overdue obligations** in that window. That is a **lateness budget**, **not a budget to unrecoverably lose 1,000 events**. Those two indicators carry completely different risk levels and must be reported separately.

For a zero-loss SLO, observing zero losses in a measurement period **does not prove loss probability is zero**; it is an operational target bound by measurement evidence and failure scope. State that precisely when communicating externally.

## 9. Failure Points and Corresponding Acceptance Criteria

| Failure window | Possible outcome | Required evidence | Acceptance criterion |
|---|---|---|---|
| API commits order then crashes before publish | Event never entered broker | Order + outbox record | Outbox worker sends after restart |
| Publisher loses connection mid-publish | `UNKNOWN`; may have reached queue | Attempt state, confirm/return, event ID | Event retained; idempotent retry |
| Exchange lacks matching binding | Unroutable / discarded | Mandatory return, topology snapshot | Alerted; never silently marked delivered |
| Broker node crashes before confirm | May not be durably written | Confirm state, queue type/quorum health | Pending retried; no duplicate effects |
| Consumer auto-acks then crashes | Broker may have dropped delivery | Consumer mode, business state | Mandatory workloads never use auto-ack |
| Consumer commits then loses ACK | Redelivery | Processed-event marker | No second business effect created |
| Queue hits TTL / length limit | Expired/dropped/rejected per policy | Queue policy, DLQ, reject/confirm | Obligations not lost without replay source |
| DLX target lacks quorum | Dead-lettering can fail | Dead-letter strategy and source queue | Accepted only with safe transfer/replay |
| Quorum leader failover | Brief unavailability / slow confirms | Queue majority, reconnect | Meets RTO with zero committed-event loss |
| Consumer hangs / processing timeout | Prolonged Unacked or cancelled/channel closed | Delivery age, redeliveries, logs | Recovery + idempotency; no stuck jobs |
| Post-outage backlog | Events delayed despite broker online | Queue depth, outbox age, business commit | Meets defined business recovery time |
| Bad ACL / vhost permissions | Publish or consume fails | Auth errors, routing/connection metadata | Detected and fixed before retention expires |

This is an **acceptance-test matrix**, not a promise that RabbitMQ resolves every scenario automatically. Each row needs test setup, observability conditions, evidence sources, thresholds, and owners.

## 10. Quantitative Analysis: Why Can RTO Still Fail After the Broker Recovers?

Suppose while the broker is down, the producer continues writing to the outbox at **200 events/second**. A 10-minute outage accumulates:

\[
200\times 600=120{,}000\ \text{pending events}
\]

Once the broker returns, if sustainable end-to-end processing capacity is **500 events/second** while the producer keeps emitting **200 events/second**, the net backlog drain rate is only:

\[
500-200=300\ \text{events/second}
\]

Minimum drain time in this simplified model:

\[
\frac{120{,}000}{300}=400\ \text{seconds}\approx 6\ \text{minutes}\ 40\ \text{seconds}
\]

That is only a **steady-state throughput estimate**, excluding reconnects, publisher confirm latency, DLQ/retries, consumer DB bottlenecks, burst sizes, and payload sizes. If sustainable processing capacity were only **180 events/second** while ingress stayed 200 events/second, the backlog **could never shrink on its own**; no finite RTO exists under those conditions without scaling or load shedding.

Therefore, recovery criteria must include **headroom capacity and load limits**, not merely RabbitMQ replica counts.

### End-to-End Latency Should Be Measured as a Distribution, Not Just a Mean

Collect latency from `event committed at source` to `business outcome committed`:

```text
event_id           source_commit           billing_commit            elapsed
evt-1001           10:00:00.000            10:00:03.300              3.3 s
evt-1002           10:00:01.000            10:06:15.000              374 s
evt-1003           10:00:02.000            pending                   completion unmeasured
```

Never drop `evt-1003` from the denominator simply because it has not completed yet; doing so makes p99 look artificially clean as stuck events vanish from the histogram. Separately report **overdue pending counts**, violation rates, and the distribution of **completed** events, handling right-censored data explicitly.

## 11. A Reconciliation Schema Sufficient to Hunt Missing Events

A minimal design might use:

```sql
CREATE TABLE outbox_events (
    event_id          VARCHAR(100) PRIMARY KEY,
    event_type        VARCHAR(120) NOT NULL,
    payload_hash      VARCHAR(128) NOT NULL,
    exchange_name     VARCHAR(200) NOT NULL,
    routing_key       VARCHAR(200) NOT NULL,
    status            VARCHAR(32) NOT NULL,
    committed_at      TIMESTAMP NOT NULL,
    last_attempt_at   TIMESTAMP,
    attempt_count     INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE publish_attempts (
    attempt_id        VARCHAR(150) PRIMARY KEY,
    event_id          VARCHAR(100) NOT NULL,
    result            VARCHAR(32) NOT NULL,
    started_at        TIMESTAMP NOT NULL,
    finished_at       TIMESTAMP
);

CREATE TABLE processed_events (
    subscriber_name   VARCHAR(100) NOT NULL,
    event_id          VARCHAR(100) NOT NULL,
    payload_hash      VARCHAR(128) NOT NULL,
    committed_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (subscriber_name, event_id)
);
```

This SQL is a **conceptual model** requiring foreign keys, indexes, contract unique constraints, transaction boundaries, retention, locking/leases, concurrency guards, and sensitive-data protections. To count exact **delivery** attempts, add a `consumer_attempts` table/telemetry stream or retention-backed logs rather than counting rows in `processed_events` (which intentionally stores one row per event/subscriber).

### Obligation-Based Reconciliation Logic

```text
For each committed source event mature enough to reconcile:
    look up mandatory subscribers per contract/version at event time
    for each subscriber:
        if durable business completion exists:
            mark PROCESSED, compute latency
        else if valid source replay/outbox/queue/DLQ remains:
            if past deadline: LATE_RECOVERABLE
            else: IN_PROGRESS
        else if send/delivery outcome is uncertain:
            UNKNOWN; keep reconciling, do not exclude from report
        else if no completion and no valid recovery path remain:
            UNRECOVERABLE_LOSS
    verify effect count/idempotency per business key
    record duplicate business effect if exceeding contract
```

**The subscriber list is part of the versioned contract.** If an Analytics queue is added days after events were emitted, past events should not automatically be counted as "lost in Analytics" if Analytics had no obligation prior to launch.

### Why Store `payload_hash` Without Using the Hash as the Event ID?

`payload_hash` detects whether the same `eventId` was emitted with differing bodies or if a schema version shifted during replay. However, two events hashing identically **does not make them the same event**; business ID, event ID, and version define the idempotency scope. Never log PII/token-bearing bodies for reconciliation; log non-sensitive hashes, event types, and metadata when policy allows.

## 12. Instrumenting with Java Client: Publisher Confirms and Returns

The example below illustrates **a single publish attempt** on a dedicated channel in a lab environment. It declares a demo queue, enables confirm mode, registers a return listener, sends JSON, and distinguishes broker-confirmed from unroutable/unknown. **It does not replace a transactional outbox**; its goal is showing which signals to record to measure loss/unknown states.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public class DeliverySliPublishDemo {
    enum Outcome { BROKER_CONFIRMED, UNROUTABLE, UNKNOWN }

    static Outcome publishAttempt(String eventId, byte[] payload)
            throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.queueDeclare(
                    "delivery.sli.lab", true, false, false, null);
            channel.confirmSelect();

            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener((code, text, exchange, key, props, body) -> {
                returned.set(true);
                // Log only safe metadata; never dump production bodies.
                System.err.println("RETURN code=" + code + " key=" + key);
            });

            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("application/json")
                    .contentEncoding("UTF-8")
                    .deliveryMode(2)
                    .build();

            try {
                channel.basicPublish(
                        "", "delivery.sli.lab", true, props, payload);
                channel.waitForConfirmsOrDie(5_000L);
                return returned.get()
                        ? Outcome.UNROUTABLE
                        : Outcome.BROKER_CONFIRMED;
            } catch (TimeoutException | java.io.IOException uncertain) {
                return Outcome.UNKNOWN;
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                return Outcome.UNKNOWN;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String eventId = "sli-lab-1001";
        byte[] payload = ("{\"eventId\":\"" + eventId + "\"}")
                .getBytes(StandardCharsets.UTF_8);
        System.out.println(publishAttempt(eventId, payload));
    }
}
```

In this code, `IOException` while awaiting confirms is conservatively classified as **UNKNOWN** rather than assuming loss. **NACKs can raise a specific exception in synchronous APIs** and should be classified per client version for production. To measure concurrent publishes accurately, use **asynchronous confirms** mapping `(channel, sequence) → attemptId` alongside separate return tracking.

### Producer Counters to Emit

```text
outbox_committed_total{eventType}
publish_attempts_total{result=confirmed|nacked|unroutable|unknown}
publish_confirm_latency_seconds{eventType}
outbox_pending_events{status}
outbox_oldest_event_age_seconds
```

Never place individual `eventId`s into Prometheus or metrics-backend labels due to high cardinality. Event IDs belong in **reconciliation DBs/logs/traces** with proper retention and access controls; metrics use bounded labels like event type, service, and result.

## 13. Instrumenting with Java Client: Consumer ACK After Business Commit

To measure duplicate deliveries while avoiding duplicate effects, consumers must track event IDs together with business outcomes, not merely callback invocation counts.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;

public final class AccountableConsumer {
    public static DeliverCallback handler(
            Channel channel, BillingService billing) {
        return (tag, delivery) -> {
            long deliveryTag = delivery.getEnvelope().getDeliveryTag();
            String eventId = delivery.getProperties().getMessageId();

            try {
                // Must be implemented: validate body/eventId, check hash,
                // run transaction with processed marker and invoice.
                BillingResult result =
                        billing.processIdempotently(eventId, delivery.getBody());

                if (result == BillingResult.ALREADY_PROCESSED) {
                    // Count duplicate attempt; DO NOT create a second invoice.
                    recordDuplicateAttempt();
                } else {
                    recordBusinessCommit();
                }
                channel.basicAck(deliveryTag, false);

            } catch (InvalidEventException invalid) {
                // Use requeue=false only with valid DLX/quarantine.
                channel.basicNack(deliveryTag, false, false);
            } catch (TransientBillingException retryable) {
                // Example avoids hot requeue; requires designed retry/DLX.
                channel.basicNack(deliveryTag, false, false);
            }
        };
    }

    // Integration hooks to application's configured metrics.
    private static void recordDuplicateAttempt() {}
    private static void recordBusinessCommit() {}
}
```

`BillingService`, `BillingResult`, `InvalidEventException`, and `TransientBillingException` are **business components you must implement**. The two `record...` methods here are stubs indicating where metrics attach, **not live counters**. Production code must also handle unexpected exceptions and failed ACKs without leaving deliveries unacked indefinitely. Correctness comes from **`BillingService` transactions/idempotency**, not log lines.

### Transaction Logic Example

```sql
-- Pseudocode for a single DB transaction:
BEGIN;
-- INSERT processed_events(subscriber='billing', eventId='evt-1001')
-- with unique constraint. If already present:
--     verify payload hash/version
--     skip invoice creation
-- if newly inserted:
--     create/update invoice in the SAME transaction
COMMIT;
-- Send basic.ack for the RabbitMQ delivery only AFTER COMMIT.
```

If the transaction rolls back, **both the marker and the invoice** must roll back. If external API side effects sit outside the DB transaction, idempotency keys/fencing or target reconciliation are required. Sending ACK before commit breaks data-loss criteria even in manual mode.

## 14. Spring AMQP: Observing Confirms and Listener Outcomes

Spring AMQP provides `RabbitTemplate` with correlated confirms/returns and `@RabbitListener` with container- or app-managed ACKs.

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

Illustrative Spring Boot / Simple listener container settings; verify your project's versions, TLS, vhost, credentials, and permissions. **Spring `acknowledge-mode: auto` is not RabbitMQ AMQP `autoAck=true`**: the container normally ACKs after the listener succeeds. Spring `NONE` is what maps to protocol no-ack mode.

### Tracking a Publish with `CorrelationData`

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class MeasuredOrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public MeasuredOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public PublishObservation sendAttempt(
            String eventId, String attemptId, byte[] jsonBytes) {
        Message msg = MessageBuilder.withBody(jsonBytes)
                .setContentType("application/json")
                .setContentEncoding("UTF-8")
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setMessageId(eventId)
                .build();

        CorrelationData correlation = new CorrelationData(attemptId);
        long start = System.nanoTime(); // Monotonic duration inside JVM.
        try {
            rabbitTemplate.send(
                    "orders.events", "orders.created", msg, correlation);

            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(5, TimeUnit.SECONDS);
            long durationNs = System.nanoTime() - start;

            if (correlation.getReturned() != null) {
                return new PublishObservation(
                        "UNROUTABLE", durationNs);
            }
            return new PublishObservation(
                    confirm.isAck() ? "CONFIRMED" : "NACKED",
                    durationNs);
        } catch (Exception uncertain) {
            // Sample: production must classify exceptions cleanly,
            // preserve interrupt flag, save outbox, and watch late confirms.
            return new PublishObservation(
                    "UNKNOWN", System.nanoTime() - start);
        }
    }

    public record PublishObservation(String result, long durationNs) {}
}
```

This uses **Java records (Java 16+)** and Spring AMQP's `CorrelationData.getFuture()`. On older Java, replace the record with a normal class. In production, never swallow `InterruptedException`: restore the interrupt flag, separate routing/permission/connection errors, and avoid treating all exceptions alike. **Timing out while waiting on the future does not cancel an already-sent publish**, so an `UNKNOWN` attempt can still be processed by the broker.

### Listener Returns Only After Business Completion

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class MeasuredBillingListener {
    private final BillingService billing;

    public MeasuredBillingListener(BillingService billing) {
        this.billing = billing;
    }

    @RabbitListener(queues = "billing.orders", ackMode = "AUTO")
    public void onOrderCreated(byte[] body) {
        // Must validate eventId, schema, and handle idempotently.
        // Method returns only after business transaction truly COMMITs.
        billing.processIdempotently(body);
    }
}
```

Never just submit to a thread pool and return, or the Spring container may ACK before the async task commits. If using framework async completion, configure and test ACK semantics thoroughly for your version, or perform a **durable job handoff** before ACKing. Business errors must be handled via error handlers/retry/DLX rather than swallowed with a normal return.

## 15. Do Not Measure Data Loss Using RabbitMQ Metrics Alone

Several broker metrics are vital yet **insufficient** to prove business outcomes:

| Broker metric | What it tells you | Blind spot |
| --- | --- | --- |
| `messages_ready` | Messages ready for delivery | Excludes auto-acked/dropped/expired or unacked messages |
| `messages_unacknowledged` | Deliveries awaiting consumer ACK | Does not say whether DB committed yet |
| Publish/confirm rate | How quickly broker receives and confirms publishes | Does not verify business effect |
| Return/unroutable rate | Routing problems surfaced via returns/metrics | Does not prove right business queue if another target exists |
| Redelivery rate | Queue-level redelivery indicator | Misses duplicates caused by publisher retries |
| Dead-letter count / DLQ depth | Failed/expired messages routed/held | Does not prove DLX transfers are always durable or replayed |
| Quorum status / leader changes | Queue availability and recent failovers | Does not guarantee application transactions |

**A better approach:** reconcile source events, outbox attempts, publisher confirms/returns, queue state, consumer processing records, and the business system of record. When metrics conflict, trace a **specific `eventId`** before reconfiguring the whole broker.

### Observability Safety

Never put `eventId`, email, order ID, tokens, or full payloads into time-series metric labels due to high cardinality and data leakage. Use bounded labels like `service`, `eventType`, `queueClass`, `result`, and `region`, keeping specific event tracing inside access-controlled, retention-bounded logs and traces. You do not need to dump message bodies to prove an event was ACKed.

## 16. Standardizing Latency Measurement Timestamps

To make time-to-recovery and end-to-end latency meaningful, define timestamps:

| Timestamp | Origin | Meaning |
| --- | --- | --- |
| `source_committed_at` | Producer DB transaction | Origin milestone of the business event |
| `publish_attempt_started_at` | Outbox worker | Start of a single publish attempt |
| `confirm_observed_at` | Publisher callback | Producer sees confirm ACK/NACK |
| `consumer_delivery_at` | Consumer | Start of receiving delivery |
| `business_committed_at` | Subscriber system of record | Business outcome durably persisted |
| `consumer_ack_sent_at` | Consumer | App sent ACK; not proof of broker receipt |
| `incident_started_at` | SLI alert / fault injection | Start of recovery measurement |
| `recovery_verified_at` | Probe + reconciliation | Recovery complete per contract |

Never use `confirm_observed_at - source_committed_at` as end-to-end business latency—it ignores backlogs and consumers. When measuring cross-system durations, synchronize clocks and track error bounds. Within a single process, use monotonic timers; in databases, enforce consistent UTC timezones.

### Differences Between Detection, Mitigation, and Recovery

An incident can unfold like this:

```text
09:00  Consumer stops committing invoices (incident starts)
09:03  Business completion lag alert fires
09:10  Consumer instance replaced / downstream restored
09:12  New events resume committing
09:35  Backlog drained and reconciliation completes
```

- **Detection:** 3 minutes.
- **Mitigation:** 10 minutes until consumer/root cause fixed.
- **New traffic recovered:** 12 minutes.
- **Business recovery (drain + reconciliation):** 35 minutes.

Never conflate these four numbers in incident reports.

## 17. Pass/Fail Fault-Injection Test Matrix

Experiments must run on **lab vhosts/clusters** or authorized environments. Every test uses synthetic event IDs—never real payments, PII, or production payloads.

| Experiment | Signal to induce | Expected for PASS | If FAIL |
|---|---|---|---|
| **Crash after DB commit, before publish** | Kill producer after outbox transaction | Outbox retains event; worker recovers and sends | Publish intent lost |
| **Confirm lost after broker receives** | Sever network in confirm window | Attempt `UNKNOWN`; retry keeps event ID; single business effect | Missing recovery or duplicate effect |
| **Routing key mismatch** | Publish `orders.unknown` to topic missing binding | Mandatory return/alert; event never marked routed | Silent loss |
| **Consumer autoAck crash** | Worker receives then dies before commit | Test catches lost work and rejects the design | Fault undetected |
| **Manual ACK crash before commit** | Close connection before ACK | Redelivery once broker detects disconnect | Event never recovers |
| **Crash after business commit, before ACK** | Cut connection before ACK | Redelivery, zero second business effect | Duplicate business effect |
| **Queue TTL / length policy** | Force message expiry/overflow | Policy and replay/alert align with contract | Data dropped undetected |
| **DLX target failure** | Target queue unavailable in lab | Assess loss/duplicates per strategy; recovery exists | Falsely assumes DLQ always keeps |
| **Quorum leader failover** | Cleanly stop one lab node | Meets RTO, outbox/consumer recover, zero lost committed obligations | RTO/loss SLO breached |
| **High backlog post-outage** | Pause consumers cleanly then resume | Drains within budget with exact effect count | Slow/unstable recovery flow |

**PASS must rest on DB/event reconciliation, never merely "the process didn't crash."** Every test should log source event counts, subscriber obligations, unique processed counts, duplicate deliveries, duplicate effects, and recovery milestones.

## 18. Example End-to-End RTO Verification Test

Suppose the requirements state:

```text
Workload:
  100 events/s, 2 mandatory subscribers: Billing + Audit
  Producer keeps committing to outbox throughout broker outage

Failure model:
  Single RabbitMQ node lost; surviving nodes retain quorum

Acceptance criteria:
  - Zero committed events lost without replay path.
  - Zero duplicate invoices for the same business ID.
  - Confirms/consumption resume after failover.
  - Business recovery ≤ 30 minutes.
  - Every event past 5 minutes is recorded as an SLO violation.
```

Procedure:

1. Emit sequential baseline event IDs and record committed source events from the database.
2. Start the incident clock when business capability breaks (not merely when the node-stop script runs).
3. Record publisher disconnect/reconnect timestamps and confirms/NACK/UNKNOWN counts.
4. Track quorum/leader status and consumer delivery/ACK changes.
5. After node recovery, measure outbox and per-subscriber backlog drain rates.
6. Reconcile every committed event against Billing and Audit processed records.
7. Check invoice unique keys, total duplicate attempts, and duplicate effects.
8. Mark `recovery_verified_at` only when all business recovery checks pass, not just green broker health.
9. Output a report with observed RPO, observed RTO, p50/p95/p99 event latencies, SLO violations, and unclassified `UNKNOWN`s.

If 10,000 events committed, Billing has 9,999 processed records, and the remaining event can still be replayed from the outbox, classify it as **recovery incomplete / late**, not yet **unrecoverable loss**. If the event has no valid source left and remains unprocessed by the business, record **unrecoverable loss** per contract.

## 19. Investigation Runbook When Loss or Duplicate Metrics Spike

### 19.1. When Suspecting Lost Events

1. Pull the `eventId` from the **producer source of truth** and verify the transaction committed.
2. Check whether the outbox retains the record/retention, attempt count, and `CONFIRMED/RETURNED/NACKED/UNKNOWN` status.
3. Inspect vhost, exchange type, routing key, bindings, and alternate exchanges; an event may have routed to the wrong queue.
4. Inspect queue durability/type, TTL, queue expiry, overflow, delivery limits, and delete/purge events.
5. Check publisher confirm/return logs, resource alarms, and quorum leader/majority.
6. Check consumer ACK mode, redeliveries, listener exceptions, DLQ/retention, and DB transactions.
7. Reconcile processed markers against business effects; classify **late, recoverable, unknown, or unrecoverable**.
8. Replay only after verifying idempotency and obtaining required business-owner approval.

### 19.2. When Duplicate Deliveries Spike

1. Separate duplicates from **publisher retries**, **consumer redeliveries**, or genuinely duplicated source events.
2. Verify `eventId` stayed stable across retries; inspect attempt IDs and confirms/UNKNOWN logs.
3. Check lost ACKs, consumer reconnects, timeouts, NACK requeues, prefetch, and failovers.
4. Verify `processed_events` unique keys and same-transaction side effects.
5. Measure **duplicate business effects**, not merely `redelivered` flag frequency.
6. If duplicate payments/invoices occurred, trigger business reconciliation/compensation rather than tweaking RabbitMQ alone.

### 19.3. When Recovery Time Drags

1. Pinpoint when the incident began and confirm whether you are measuring **infrastructure** or **business recovery**.
2. Measure producer input, outbox publish, queue ingress, consumer processing, and **net** backlog drain rates.
3. Check worker/prefetch/downstream DB/HTTP rate limits; adding consumers does not always raise throughput.
4. Check quorum majority, queue leaders, disk/memory alarms, and blocked connections.
5. Curb retry storms, isolate poison messages, and prioritize overdue events safely.
6. Verify backlog dropped below threshold with zero missed obligations in reconciliation.
7. Report multiple milestones: detection, broker recovery, new-traffic recovery, and business recovery.

### Helpful CLI Commands

```bash
# Inspect topology in vhost /.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key

# Observe queues and consumers:
rabbitmqctl list_queues -p / name type durable arguments messages_ready messages_unacknowledged consumers
rabbitmqctl list_connections name state channels

# Broker and cluster status:
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Available flags, column names, and metrics vary across RabbitMQ releases. Pair Management/Prometheus (if enabled) with access-controlled logs/traces and DB queries. Never dump bodies or sensitive data just to trace one event.

## 20. Security Rules When Defining Reliability

Many pipelines catch "lost" data by replaying from DLQs or outboxes. Doing so can inadvertently **extend personal-data retention**, store extra message copies containing secrets, or expose payloads in audit logs. Therefore, when locking loss/recovery SLOs, agree on:

- What data is actually needed for replay: **event ID, schema version, payload reference, checksum**, or the full body?
- Encryption at rest across outbox, queues, DLQs, backups, and object storage.
- Per-vhost/exchange/queue `configure/write/read` permissions; replay tools must not hold overly broad privileges.
- Retention limits and deletion compliance rules, even when recovery SLOs exist.
- Safe tracing: non-sensitive hashes/IDs, redacted headers/bodies, never putting tokens into routing keys.
- If an event was deleted for a valid compliance request, define explicitly whether it is an **approved exclusion** rather than a delivery-guarantee failure.

Never use "never lose an event at all costs" as an excuse to retain sensitive data indefinitely in violation of policy. Reliability and security/retention must be designed together.

## 21. Scenario Exercises

**A — Missing Confirm Does Not Mean Lost:** Publisher sends `evt-A`, broker saves it to a quorum queue, yet the publisher loses TCP before receiving the confirm. What state does the system observe? If retried, what are the expected delivery count and business-effect count?

**B — Empty Queue, Empty DB:** Consumer uses AMQP `autoAck=true` and crashes before writing DB. Both `ready` and `unacked` on the broker queue are 0. Is that proof of success? Which loss criterion catches this failure?

**C — Two Subscribers:** Out of 100 `orders.created` events, Billing handles 100, while Audit handles 90 and 10 sit in the DLQ. If both are mandatory subscribers, how many processing obligations exist? How many events are unrecoverably lost right now if the DLQ can still be replayed?

**D — Duplicate Delivery Without Duplicate Invoice:** Billing receives 1,050 deliveries for 1,000 distinct events; 50 were duplicates, yet unique keys blocked duplicate invoices. Compute duplicate delivery fraction and duplicate business effect rate.

**E — Misleading RTO Reporting:** Broker recovers in 2 minutes, yet outbox and queues take 40 minutes to drain. If the contract defines recovery as backlog drained and business caught up, may you report a 2-minute RTO?

**F — Conditional RPO=0:** Three-member quorum queue, publisher confirm ACKed, yet an admin accidentally purges the queue. Why can this lose data despite quorum replication? Which replay source must exist to meet the target?

**G — TTL vs. Retention:** Audit queue caps message TTL at 24 hours, yet weekend processing SLAs allow two-day pauses. Which criteria conflict and what must change before go-live?

**H — Replay After UNKNOWN:** Outbox retries with a new event ID for the same order; consumer dedupes by `messageId`. Why does a duplicate invoice still happen? How should event ID vs attempt ID be separated?

**I — Drain Capacity:** Ingress is 300 events/s while consumers sustainably process 250 events/s after broker failover. Can the backlog ever shrink without system changes? What is required for a finite business RTO?

**J — Adding a New Subscriber:** Analytics launches on day 15, while source event storage holds records since day 1. Should days 1–14 events count as "lost in Analytics"? How should obligations be versioned?

## 22. Self-Check Questions

1. Why must the **source of truth** be defined before calculating event-loss rates?
2. Is an event still unprocessed past its deadline definitely lost? Distinguish `LATE`, `UNKNOWN`, `RECOVERABLE`, and `UNRECOVERABLE_LOSS`.
3. Does a publisher confirm ACK prove the consumer wrote to the DB?
4. Why do `messages_ready=0` and `messages_unacknowledged=0` not prove all business work completed?
5. Distinguish duplicate publish, duplicate delivery, duplicate processing attempt, and duplicate business effect.
6. Why does RabbitMQ's `redelivered` flag fail to count all duplicates from publisher retries?
7. Why must consumers remain idempotent even when publishers use an outbox and quorum queues?
8. If an event has three mandatory subscribers, how is the obligation denominator computed?
9. When measuring end-to-end latency, which start and end milestones reflect true business progress?
10. How does RPO differ from RTO? Why should RPO=0 never be promised unconditionally?
11. Broker is back in 5 minutes while backlog drains in 2 hours. Which recovery metrics do you report?
12. If drain rate is lower than input rate, can business recovery ever complete under steady load?
13. Does a 99.9%-within-5-minutes SLO permit permanently losing 0.1% of events?
14. If the processed marker commits separately before the invoice transaction, can a lost-work bug occur?
15. Which crash windows must be tested to prove idempotency?
16. Why must loss analysis include TTL, DLX, overflow, and purges?
17. How can RTO be mismeasured by watching cluster health without tracking business completion?
18. Why avoid placing individual event IDs into Prometheus labels?
19. One message fans out from an exchange into multiple queues; does consumer ACK on queue A confirm processing on queue B?
20. Why is "0 duplicate deliveries" rarely a better target than "0 duplicate business effects" under at-least-once?

## 23. Official References

- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network, broker, publisher, and consumer fault boundaries, recovery, and at-least-once.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK, confirms, delivery tags, redelivery, and independence of the two confirmation directions.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publisher confirms, message returns, exchange routing, and uncertain outcomes.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): consensus, replication, delivery limits, failure recovery, and dead-letter strategies.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter events, forwarding, and unavailable-target risks.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): monitoring RabbitMQ, queues/connections/cluster, and metrics.

## 24. Key Takeaways

**Delivery guarantees cannot be judged merely by RabbitMQ staying up, queues sitting empty, or publishers getting confirm ACKs.** First define the **unit of protection**, **mandatory subscribers**, **start/end milestones**, **observation window**, **replay source**, and **failure model**. Only then can you accurately compute unrecoverable losses, deadline violations, duplicate deliveries, duplicate business effects, and recovery time.

A reliable RabbitMQ system usually accepts **at-least-once delivery** and **UNKNOWN after network failures**, yet preserves source events in a transactional outbox, pairs publisher confirms/mandatory returns with proper queue durability/quorum, ACKs consumers after commit, and uses idempotency to block duplicate business mutations. **RPO bounds acceptable data loss; RTO measures recovery against agreed criteria; business recovery must include backlog drain and reconciliation when contracted.** Only when criteria are tested via crashes/failovers, measured across source-to-target records, and backed by clear runbooks do promises of "no lost data, no duplicate processing, fast recovery" become verifiable engineering standards.
