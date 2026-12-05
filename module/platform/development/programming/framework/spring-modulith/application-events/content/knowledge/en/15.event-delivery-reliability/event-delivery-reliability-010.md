# Reliability Targets for Application Events in Spring Modulith

## 1. From “Event Published” to Reliable Business Outcomes

In a Spring Modulith system, the `orders` module can publish `OrderConfirmed` to notify `loyalty`, `notifications`, and `analytics`. Application-event communication reduces direct coupling, yet **does not automatically guarantee** downstream tasks succeed.

Consider a confirmed order:

1. The order-saving transaction commits.
2. `orders` called `ApplicationEventPublisher.publishEvent(...)`.
3. The `loyalty` listener failed to credit points due to a database connection interruption.
4. The `notifications` listener sent the email, then the app stopped before recording completion.
5. Upon restart, the email risks being sent again while points still remain uncredited.

Saying “the system must be reliable” does not guide architecture or testing. It must be turned into **reliability targets with explicit scopes, measurements, thresholds, and violation responses**. The goal is not merely emitting events, but **completing business reactions accurately, within acceptable timeframes, and recoverably**.

This lesson belongs to the **Event Delivery Reliability** chapter; it focuses on setting requirements and acceptance criteria across publishers, listeners, after-commit processing, the Event Publication Registry, retries, idempotency, and observability. Code and numbers below are **design examples**, not Spring Modulith default guarantees.

## 2. Defining the Boundary of Each Commitment

Before choosing reliability levels, identify **who is responsible** and **where completion is defined**.

| Boundary | Start milestone | Observable completion milestone | What is NOT yet guaranteed |
| --- | --- | --- | --- |
| Source business logic | Order confirmation request accepted | `orders` transaction commits | Receiving modules processed it |
| Internal publication emission | Business event published inside transaction | Publication record durably committed for target listener | Listener succeeded |
| Internal listener | Listener triggered after commit | Processing finished and publication marked completed | Non-DB side effects occurred once |
| Externalization | Publication destined for broker | Broker confirms receiving message per config | External consumer completed |
| External consumer | Message received from broker | Transaction/business effect at target system completed | All other downstream systems finished |

For example, `publishEvent(...)` returning does not mean the event was durably persisted, the transaction committed, or the email went out. Conversely, **a publication marked completed** usually indicates the listener returned cleanly per tracking mechanics, not necessarily that the email provider delivered the message to the user’s inbox.

**State commitments at the exact boundary**: “99.9% of publications to the `loyalty` listener complete within 5 minutes of order commit,” rather than “99.9% of emails reach users’ inboxes within 5 minutes” if email delivery isn’t even measured.

## 3. SLIs, SLOs, and SLAs: From Business Language to Measurement

Three useful concepts:

- **SLI – Service Level Indicator:** actual measurement, e.g., fraction of publications processed successfully before deadline.
- **SLO – Service Level Objective:** internal target for an SLI, e.g., “at least 99.9% within 5 minutes”.
- **SLA – Service Level Agreement:** contractual/formal agreement with service consumers, potentially with penalties on breach. Not every SLO is an SLA.

Example target table for an e-commerce system (illustrative values; calibrate to your business):

| Flow | Suggested target | When missed |
| --- | --- | --- |
| `orders → loyalty` | 99.9% of publications complete within 5 minutes | Backlog alert; controlled reprocessing |
| `orders → notifications` | 99% of email requests accepted by provider within 10 minutes | Retry and inspect failed requests |
| `orders → analytics` | 99% of data ready for aggregation within 30 minutes | Track latency and backfill |
| Order confirmation events | Zero loss of committed publications within RPO design limit | Investigate, reconcile with source data, recover |
| Point-crediting reaction | Zero duplicate credits for the same valid event | Unique constraints, idempotency, reconciliation |

Flows with different business impacts **do not need identical SLOs**. A slow email may be tolerable; double-crediting points or double-charging money may be unacceptable even at ultra-low latency.

## 4. Six Dimensions of Reliability Targets

Do not collapse reliability into a single number. Consider at least six dimensions:

| Dimension | Design question | Example acceptance criterion |
| --- | --- | --- |
| **Durability** | After commit and process stop, does pending work survive? | Incomplete publications persist across restarts |
| **Delivery/completion** | Is the listener eventually invoked and completed? | Completion rate within SLO window |
| **Correctness** | Does redelivery cause duplicate effects or wrong state transitions? | One event credits points once in business terms |
| **Timeliness** | How long from commit to completion? | 99.9% of `loyalty` publications complete within 5 minutes |
| **Recovery** | How fast are backlogs detected and cleared? | Investigation begins within chosen alert threshold |
| **Isolation** | Does one failing listener block core business or other listeners? | Email failures do not roll back committed orders |

**Ordering** can be a seventh dimension if business logic depends on per-aggregate event order. Spring Modulith’s async listeners and retries **do not automatically guarantee** completion order across events.

A solid target specification separates **facts provided by Spring Modulith** from **what the application itself engineers**. The registry tracks publications; SLOs, retry policies, idempotency, and alerts are system configuration and operational responsibilities.

## 5. Defining the Exact Denominator for Completion Rates

A vague SLI creates pretty dashboards while hiding bugs. For example, “99.9% of events succeed” leaves unanswered:

- Are we counting **business events** or **per-listener publications**?
- Measured from calling `publishEvent(...)` or from transaction **commit**?
- Is a brand-new publication under 5 minutes old prematurely counted as failed?
- Are deleted publications or ones skipped due to misconfiguration missing from counts?
- Does a record retried three times count as three successful events?

A testable definition:

> Over a 30-day evaluation window, for every **eligible committed publication** whose 5-minute deadline ends within that window, count success if the target listener completes within 5 minutes of source commit time. SLI = compliant publications / total eligible publications.

Notes:

1. Use a **per-publication denominator** to reflect each listener. One event with three listeners produces three publications.
2. Classify “on time” only after each publication’s observation window matures; never penalize publications emitted seconds ago.
3. A publication retried three times is **still one publication**—never triple-count the denominator.
4. A publication completing after 7 minutes is **completed late**, missing a “within 5 minutes” SLO even though it eventually succeeded.
5. Also track **committed business events** to catch publisher bugs that omit creating publications. Measuring solely from the registry table hides events lost before registry persistence.

`occurredAt` usually precedes commit. An SLO measured from commit must capture commit timestamps or state measurement error margins.

## 6. Lifecycle Model and States to Observe

A business event and its publications can follow this lifecycle:

```mermaid
flowchart TD
    A["orders confirms order in T1"] --> B["publishEvent(OrderConfirmed)"]
    B --> C["Registry records publication per listener"]
    C --> D{"T1 commits?"}
    D -->|"No"| R["Roll back data + publications"]
    D -->|"Yes"| W["Durable publication"]
    W --> L["Listener runs after commit in T2"]
    L --> O{"Succeeded?"}
    O -->|"Yes"| F["Publication completed"]
    O -->|"No"| E["Failed / incomplete"]
    E --> M["Detect + controlled recovery"]
    M --> L
```

This diagram shows intended behavior when the registry uses **durable persistence sharing an appropriate transaction**. Enum status names vary across versions: Spring Modulith 1.x focuses mainly on “incomplete/completed”, while 2.x versions provide richer lifecycle statuses.

**Never turn registry state into business state.** `COMPLETED` describes listener execution. It does not substitute for `OrderStatus.CONFIRMED` in the domain or proof a bank settled a payment.

## 7. Failure Windows Dictate Reliability Architecture

To finalize sound SLOs, walk through every point where progress can be lost.

| Failure timing | Consequence without proper mechanisms | Protection mechanism |
| --- | --- | --- |
| Before T1 commits | Post-commit work must not trigger | Transactional listeners and atomic rollback |
| After T1 commits, before listener runs | Event vanishes if only in memory | Durable Event Publication Registry and recovery |
| Listener starts then throws exception | Work may stay incomplete | Retries/resubmission and error logging |
| Listener commits DB without marking completed | Redelivered, risking duplicate effects | Idempotency inside business transaction |
| Broker accepts message, producer loses ACK | May resend already-accepted message | Stable keys and consumer deduplication |
| External consumer commits without ACKing broker | Broker may redeliver | Inbox / processed-event keys and unique constraints |
| Listener cannot parse old event after version upgrade | Backlog stalls despite heavy retries | Deserialization tests, migration / schema versioning |

**No single annotation eliminates all failure windows.** Reliability targets must cover: durably storing pending work, detecting gaps, and guarding against duplicates during recovery.

## 8. Designing the Publisher Within Proper Transaction Boundaries

A public event of `orders` should be an immutable record with a stable identity:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

The publisher emits the event inside the transaction containing the business change:

```java
package com.example.shop.orders;

import com.example.shop.orders.internal.Order;
import com.example.shop.orders.internal.OrderRepository;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderConfirmationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderConfirmationService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();

        if (order.isConfirmed()) {
            return;
        }

        order.confirm();
        orders.save(order);

        publisher.publishEvent(new OrderConfirmed(
                UUID.randomUUID(), orderId, clock.instant()));
    }
}
```

`Order` and `OrderRepository` are illustrative placeholders without full implementation. Assume the app configures a `Clock` bean, transaction manager, and appropriate concurrency control.

Distinguish two duplicate modes:

- **Publishing two different business events** because two requests confirmed the same order concurrently: requires optimistic locking, unique constraints, or domain invariants at the publisher. With two distinct `eventId`s, eventId-only consumer dedup cannot tell they came from two erroneous duplicate decisions.
- **Redelivering the same business event** with the **same `eventId`** because completion wasn’t confirmed: requires listener idempotency.

**Measurement point:** `publishEvent(...)` may happen prior to commit; only when T1 commits successfully do the confirmed business fact and T1-bound durable publications exist. On rollback, `AFTER_COMMIT` listeners do not process that event.

## 9. Designing Consumers That May Receive Events Multiple Times

The `loyalty` module can handle post-commit events via `@ApplicationModuleListener`:

```java
package com.example.shop.loyalty;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderLoyaltyListener {

    private final LoyaltyCreditService credits;

    OrderLoyaltyListener(LoyaltyCreditService credits) {
        this.credits = credits;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        credits.creditOnce(event);
    }
}
```

Spring Modulith’s `@ApplicationModuleListener` combines **after-commit**, **asynchronous execution**, and a **new transaction**. It keeps point crediting from holding the order confirmation transaction open. However, the annotation **does not implement business deduplication** for you.

With a single database storing points and processed markers, implement `creditOnce(...)` along these lines:

```java
package com.example.shop.loyalty;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class LoyaltyCreditService {

    private final ProcessedEventStore processed;
    private final PointAccountRepository accounts;

    public LoyaltyCreditService(
            ProcessedEventStore processed,
            PointAccountRepository accounts) {
        this.processed = processed;
        this.accounts = accounts;
    }

    @Transactional // REQUIRED: participates in the module listener's T2
    public void creditOnce(OrderConfirmed event) {
        boolean first = processed.tryInsert(
                "loyalty:OrderConfirmed", event.eventId());

        if (!first) {
            return;
        }

        accounts.creditForOrder(event.orderId());
    }
}
```

`ProcessedEventStore.tryInsert(...)` is an illustrative API that must use an **atomic INSERT + unique constraint** (or equivalent DB primitive) on `(consumer, eventId)`. Claiming and crediting must share **the same transaction T2**:

- If crediting fails → roll back the claim too, permitting retries.
- If T2 commits → claim and points persist together.
- If the publication redelivers → claim collides, no extra points added.

Checking `exists(eventId)` before inserting is **insufficient** under concurrency: two workers can both observe “absent”. Enforce a DB unique constraint and handle transaction conflicts properly.

If crediting could ever be triggered by **two different `eventId`s representing the same business milestone**, add a business key (such as one credit per `orderId` and reason type) to guard correctness.

## 10. Durable Publication Persistence and Bounded Recovery

Spring Modulith provides the **Event Publication Registry** for eligible transactional listeners. With an appropriate persistence backend configured (e.g., JDBC/JPA depending on version and project), the registry persists publications in a transaction matching the source event and tracks completion **per target listener**.

Example `OrderConfirmed` with two targets:

```text
Event E1: OrderConfirmed(orderId=O1)
  Publication P1 → notifications: COMPLETED
  Publication P2 → loyalty: FAILED / incomplete
```

This is illustrative and does not prescribe a universal schema or status enum across all versions. You may reprocess P2 without **replaying** P1 or re-running the order confirmation command.

For real recovery, the system needs:

1. Persistence with stable schema, DB connectivity, transaction manager, and compatible serializer.
2. Queries for incomplete/failed publications with age bounds, batch sizes, and concurrency limits.
3. Policy to **resubmit after root causes are addressed**, avoiding infinite hot retries.
4. Observability for aged, undeserializable, paused, or abandoned publications.
5. Operational coordination so multiple instances do not fight over the same backlog uncontrollably.

Depending on version, Spring Modulith offers options to replay outstanding events on restart and resubmission APIs. **Never assume these are always enabled by default.** Verify exact settings and behavior for your version; be especially careful in multi-instance deployments.

Never set completion SLOs assuming “the registry will auto-retry until success” unless that pipeline is implemented and tested.

## 11. Choosing Retry Policies Around Business Targets

Retries improve SLO compliance during transient faults, yet can overload downstream systems or trigger duplicate effects.

| Error type | Example | Appropriate action |
| --- | --- | --- |
| Transient | Timeouts, recoverable deadlocks, busy DB | Exponential backoff, jitter, attempt limits |
| Prolonged outage | Receiving DB/module temporarily unavailable | Keep publication durable, alert, retry upon recovery |
| Data error | Missing payload field, unreadable old schema | Fix mapping/serializer, migrate, handle manually |
| Permanent business error | Invalid target entity, valid domain rejection | Do not retry indefinitely; route to reconciliation |
| Already-processed duplicate | `eventId` already recorded at consumer | Return success, produce no new side effect |

A retry policy must clarify **who retries**, **which publications qualify**, **spacing between attempts**, **concurrency caps**, **stop conditions**, and **who receives alerts**. For permanent errors, never turn “skipping an event” into a fake success to flatter metrics.

In Spring Modulith 2.x, management APIs and statuses may differ from 1.x; check the exact docs for your version when specifying configuration rather than guessing.

## 12. Durability, Latency, RPO, and RTO Are Not Synonymous

Each metric answers a distinct question:

- **Durability:** once a transaction is accepted, can pending publications survive crashes?
- **Completion latency:** how long from the agreed publish/commit point until the listener completes?
- **RPO (Recovery Point Objective):** in a defined disaster scenario, how much committed data/publications may be lost? RPO = 0 is a very strong target requiring backups/replication and infrastructure architecture; the registry alone cannot grant it.
- **RTO (Recovery Time Objective):** after an outage, how long until service or reprocessing recovers? RTO differs from per-listener latency SLOs.

Example internal definitions:

| Target | Example | What proves it? |
| --- | --- | --- |
| Zero publication loss on single-app restart | Incomplete publications survive restart | Integration test with durable backend |
| Reaction SLO | 99.9% of `loyalty` publications within 5 minutes | Commit/completion timestamps, SLI formula |
| Listener module RTO | Processing recovers within 15 minutes after brief outage | Shutdown/startup and backlog drills |
| System RPO | Defined by actual HA/DR requirements | Backup, replica, and DB restore drills |

**The registry does not guarantee RPO = 0 on its own.** If the database loses committed data, both orders and publications can be lost.

## 13. Correctness Targets Must Cover External Side Effects

When a listener sends emails, makes HTTP calls, updates external loyalty systems, or externalizes to brokers, the listener’s DB transaction **cannot roll back** a side effect already accepted externally.

Two critical windows:

- **Mark completed first, call HTTP second:** crashing in between loses the work.
- **Call HTTP first, mark completed second:** crashing in between resends and duplicates the effect.

Separate realistic targets:

| Target | Design direction |
| --- | --- |
| Never drop send requests | Persist notification/outbox job in DB, worker sends with retries |
| Minimize duplicate sends | Provider-side idempotency keys where supported |
| Know request was accepted | Persist provider response / message ID and timestamp |
| Know email reached inbox | Commit to this only if provider supplies reliable delivery events under contract |
| Prevent double charges | Transaction-level idempotency keys and payment gateway reconciliation |

The Event Publication Registry helps **avoid dropping listener runs**, yet cannot make non-DB effects exactly-once by itself. Where duplication carries high cost, include idempotency and reconciliation explicitly in **formal reliability targets**.

## 14. Externalizing Events via Brokers Adds Another SLO Hop

With Kafka, AMQP, JMS, or another messaging platform, the path crosses more boundaries:

```mermaid
flowchart LR
    O["Order transaction"] --> R["Publication Registry / Outbox"]
    R --> X["Externalizer"]
    X --> B[("Broker")]
    B --> C["External consumer"]
    C --> D[("Consumer DB")]
```

Separate:

1. **Publisher → broker:** accepted by the broker under which ACK type and configuration?
2. **Broker → consumer:** did the consumer receive it, and can it re-receive it?
3. **Consumer → business DB/API:** did the business effect commit or get accepted externally?

An SLO of “event sent to broker within 1 minute” is **not equivalent** to “shipping system created shipment within 1 minute”. If you only observe broker ACKs, name the target precisely as **broker acceptance latency**.

For externalization, a suitable outbox may be needed to persist broker-send tasks within the source data transaction, paired with producer/consumer retries and idempotency. Verify Spring Modulith’s support model for your version. Never assume `ApplicationEventPublisher` natively includes a broker, durable delivery, or cross-system exactly-once.

## 15. Designing Metrics and Alerts to Measure SLOs

A minimal dashboard can display:

| Suggested SLI / metric | Usage |
| --- | --- |
| `publications_eligible_total` | Denominator of committed publications reaching SLO deadline |
| `publications_completed_in_deadline_total` | Numerator of on-time completed publications |
| `publication_completion_latency_seconds` | Latency distribution, p50/p95/p99 per target |
| `publication_incomplete_count` | Total backlog per listener |
| `oldest_incomplete_age_seconds` | Age of oldest outstanding publication |
| `publication_retry_attempts_total` | Resubmission activity and retry storm risk |
| `publication_failed_count` | Failed publications per event type/target when supported |
| `duplicate_business_effect_prevented_total` | Duplicates blocked at consumer |

These names are **recommended application metrics**, not metrics automatically exported by Spring Modulith under these exact names.

Illustrative alerts matching sample targets:

- Alert when `loyalty` backlog grows steadily over a window and oldest record age exceeds 5 minutes.
- Alert separately when an event in the registry fails deserialization: automatic retries likely will not resolve it.
- Investigate if duplicate rates spike abnormally after a deploy or broker outage.
- Track SLO error-budget **burn rate** across both short and long windows to separate acute incidents from slow degradation.

Avoid high-cardinality metric labels: `eventId`, `orderId`, and `publicationId` belong in **logs/traces**, not Prometheus labels. Use stable labels like `eventType`, `target`, and `status`; never log full payloads carrying sensitive data.

### SLOs and Error Budgets

A 99.9% SLO means a small fraction of eligible publications may **miss the deadline** inside the evaluation window without breaching the SLO. That allowance is the **error budget**; it guides decisions to prioritize reliability work, halt rollouts, or invest in capacity objectively rather than debating by gut feel.

**Never use error budgets to excuse financial discrepancies or duplicate payments.** Critical correctness bugs should have separate targets with stricter safety and reconciliation rules than latency SLOs.

## 16. Testing Acceptance Criteria Instead of Just Annotations

Test against the actual chosen transactions, listeners, and backends. Checking that `publishEvent(...)` was called is **insufficient** to prove reliability targets are met.

| Scenario | What must be proven |
| --- | --- |
| Business transaction commits | Required event/publication exists and listener eventually finishes |
| Source transaction rolls back | Zero post-commit effects or durable publications from rolled-back TX |
| App crashes post-commit before listener | Incomplete publication survives restart and recovers |
| Listener fails first time, succeeds second | Retry works without re-running source command and records result |
| Crash after T2 commits before registry completion | Redelivery produces no duplicate business effect |
| Two workers receive same `eventId` | Unique constraint/idempotency protects effect |
| Prolonged downstream timeout | Backoff, concurrency caps, and alerts engage |
| Old payload remains in registry after upgrade | Deserializes cleanly or has migration/reconciliation |
| External broker loses ACK | Producer can resend; consumer handles duplicates safely |
| Traffic surge or large backlog | On-time rate and recovery time measured via metrics |

**Testing pitfall:** if a test method has `@Transactional` with default rollback, `@TransactionalEventListener(AFTER_COMMIT)` will not run. Use non-transactional tests or commit explicitly via `TestTransaction`/`TransactionTemplate`. For async listeners, await conditional state with timeouts instead of arbitrary `Thread.sleep`.

You can use `@ApplicationModuleTest` and published-event inspection for module tests, yet proving **durability** still requires integration tests with durable publication backends, restarts, or fault injection.

## 17. Response Runbook When Reliability Targets Are Breached

Example runbook for a `loyalty` backlog:

1. **Detect:** inspect backlog size, publication age, error rates, and target listener.
2. **Scope:** identify orders committed without points credited; check logs/exceptions to distinguish infrastructure faults from data bugs.
3. **Mitigate:** stop retry storms, cap concurrency, restore DB, or roll back faulty releases.
4. **Recover:** resubmit eligible publications in bounded batches, keeping `eventId` intact.
5. **Reconcile:** compare source orders against actual point balances, verifying zero loss or double credits; record recovery time.

If an event was **never recorded in the registry**, scanning the registry cannot find it: reconcile source business records against outcomes. Close incidents only once data is verified accurate, not right after hitting a retry button.

## 18. Throughput Capacity and Retention Are Part of Reliability

Latency SLOs fail whenever emission rate persistently exceeds processing capacity. Account for normal and peak **throughput**, publications per event, executors, connection pools, downstream API limits, and retry load.

When consumers lag, **backpressure** must persist backlogs safely alongside alerts; batch backlog resubmission so recovery does not starve fresh events. Purge completed publications only under **retention** policies; incomplete records must outlive recovery windows and remain deserializable across version upgrades.

With multiple instances, worker coordination cuts unnecessary duplicates; **unique constraints/idempotency** remain the final safeguard for business effects.

## 19. Reliability Target Specification Template

Example template for project operations docs (this is **not default Spring Modulith YAML config**):

```yaml
name: order-confirmed-to-loyalty
source: orders.OrderConfirmed
consumer: loyalty.OrderLoyaltyListener
start: source_transaction_committed
success: loyalty_transaction_committed_and_publication_completed
sli:
  population: eligible_committed_publications
  unit: per_listener_publication
  deadline: 5m
slo:
  objective: "99.9% within 5m"
  window: 30d
recovery:
  publication_store: durable
  retry: bounded_with_backoff
  concurrency: limited
correctness:
  dedupe_key: "consumer + eventId"
  duplicate_credit: prohibited
observability:
  alert_on: ["failed", "oldest_incomplete_age", "slo_burn"]
```

Alongside the spec, document **where commit/completion timestamps are measured**, how unmatured publications are treated, retention rules, incident owners, and failure-window test results. If an item cannot be measured or lacks an owner, that target is not ready to report as met.

## 20. Checklist Before Declaring a System Meets Reliability Targets

- Do SLOs clearly state **scope, timestamps, denominator, threshold, and evaluation window**?
- Have business events, publications, broker ACKs, and business effects been separated?
- Does the publisher emit inside a transaction, does the registry persist durably, and is recovery verified?
- Are consumers atomically idempotent, with idempotency/outbox or reconciliation for non-DB side effects?
- Are retries bounded with backoff, and do dashboards track latency, backlogs, and errors?
- Are RTO/RPO, retention, and incident owners defined?
- Do tests cover rollbacks, crashes/restarts, duplicates, and old events across version upgrades?

**Summary:** “Reliability targets” in Spring Modulith are not a claim that merely using application events prevents every loss or duplicate. They are a **measurable technical and business contract**: recording publications after committed decisions, processing within deadlines, recovering incomplete work, and protecting outcomes from duplicates. Spring Modulith provides publishers, transactional listeners, and the Event Publication Registry; applications must supply durable storage configuration, retries, idempotency, monitoring, fault testing, and operational runbooks to meet stated targets.

### References

- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): application module listeners, Event Publication Registry, and publication recovery.
- [Spring Framework – Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): transaction-phase callbacks.
- [Google SRE – Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): defining SLIs/SLOs, error budgets, and selecting metrics.
- [Google SRE Workbook – Implementing SLOs](https://sre.google/workbook/implementing-slos/): building SLOs around observable behavior.
