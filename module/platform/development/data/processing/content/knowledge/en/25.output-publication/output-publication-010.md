# Isolating Notification Sending or External Service Calls

> **Chapter:** Output Publication  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while managing state, time windows, backpressure, failures, and result verification.

A system processes payment events from a broker. Upon receiving a `PAID` event, the pipeline normalizes data, deduplicates, enriches region codes, adds to revenue per five-minute window, writes a result version to a database, and sends a notification to the owner. A naive implementation might do everything inside one function:

```java
// ANTI-PATTERN: illustrates tight coupling between business logic and side effects.
PaymentResult result = calculateAndWritePayment(event);
notificationClient.sendEmail(result);
ackSource(event);
```

If `sendEmail` times out after the database already committed, did the core transaction fail? Should the committed result be rolled back? If the source redelivers the event, will calling `calculateAndWritePayment` inflate revenue a second time? If the provider already accepted the email yet the network response dropped, retrying could send two emails?

That is why **isolating outbound side effects** is a vital part of pipeline design. A computation stage can be 100% accurate yet the overall system remains unreliable if it treats an HTTP, SMTP, webhook, or partner API call as an inseparable synchronous step and reacts poorly when the external service slows down or returns an ambiguous response.

**Core principle:** clearly separate the **commit point of the core result** from the **obligation to execute outbound effects**. Persist the delivery intent durably when required, hand off dispatch to an independent component with contract-defined retries and idempotency, observe delivery state separately, and declare the overall flow complete only once **genuinely mandatory obligations** are satisfied.

Isolation does not mean every notification is disposable, nor can every external call be deferred past the transaction. Separate **dependencies needed to compute the right result** from **post-result side effects**, and separate **best-effort** from **mandatory obligations**.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish core data processing/transformation from I/O with side effects, and distinguish `computed`, `committed`, `publication pending`, `sent/accepted`, `delivered`, and `acknowledged`.
2. Explain why calling email/webhooks/APIs inside a `Stream` loop, DB transaction, or accumulator lock causes cascading failures and duplicate risks.
3. Identify which external calls are **pre-commit prerequisites** (e.g., mandatory verification before deciding) vs. **post-processing effects** (notifications, webhooks, indexing, analytics).
4. Choose among simple `afterCommit`, durable queues, **transactional outboxes**, idempotent consumers/inboxes, or workflows/sagas based on SLAs and data-loss tolerance.
5. Design messages with explicit `operationId`, `eventId`, `revision`, `outputVersion`, `recipient`, `policyVersion`, payload snapshots, and retry states.
6. Write Java 17 examples using `record`, `Map`, `Set`, and `BigDecimal` simulating an outbox, delivery retries, pre-send failures, lost post-send responses, and duplicate suppression.
7. Bound resources via bounded queues, timeouts, retry budgets, backoff, circuit breakers, bulkheads, and rate limits without stalling the core pipeline indefinitely.
8. Preserve per-entity/key or revision ordering alongside checkpoints, batch manifests, event-time windows, late corrections, and distributed ownership.
9. Design metrics, reconciliation, fault-injection tests, and runbooks proving core data is neither multiplied nor lost when notification services become unstable.

## 2. Two Flows Whose Responsibilities Must Be Separated

A useful architecture splits into:

- **Data-processing path:** ingest data, parse, normalize, validate, deduplicate, join/enrich, group/aggregate, write results, and commit per contract.
- **Outbound-effects path:** read a **recorded intent**, send emails, webhooks, or partner API calls; manage retries, confirmation state, and operator escalation.

```mermaid
flowchart LR
    S["Source: file / broker / API"] --> P["Normalize · Validate · Dedup"]
    P --> A["Transform · Join · Aggregate"]
    A --> T["Business transaction"]
    T --> B["Committed business result"]
    T --> O["Outbox intent in same transaction"]
    O --> W["Independent delivery worker"]
    W --> X["Email / webhook / partner API"]
    X --> R["Delivery acknowledgment / reconciliation"]
    B --> V["Report / downstream business reader"]
    R --> M["Delivery status & metrics"]
```

For a **transactional outbox**, both `Business result` and `Outbox intent` must be written in **the same transaction** within an atomicity-supporting source of truth. The guarantee gate here is: *if the core result commits, the delivery intent persists durably*. This gate **does not prove delivery happened** and does not wrap an external email provider into the transaction.

If the core transaction cannot live inside storage supporting transactional outboxes, choose alternatives such as a durable log as source of truth, workflow orchestration, engine transactional sinks, or an appropriate reconciliation protocol. Simply calling two APIs back-to-back and labeling them "atomic" does not make them atomic.

### Questions to Settle Before Writing Code

1. **What is the core result?** Revenue, order state, analytical result table, report manifest, or a downstream event?
2. **Who needs to know what?** End users, search index, auditing, shipping partners, payment gateways?
3. **If the notification fails to arrive, is the core result still valid?**
4. **If the external call moves money or goods, must it be tracked as a workflow state?**
5. **Is retry possible?** Does the receiver support idempotency keys or operation-status lookups?
6. **What counts as done?** Enqueued, provider accepted, user viewed, or partner confirmed business execution?
7. **Does order matter?** Must revision 5 arrive after revision 4 for the same order?
8. **Where is backlog stored and for how long?** RAM, outbox table, broker, object storage, quota-bounded DLQ?
9. **Who handles reconciliation?** Delivery worker, orchestrator, operators, or partners?

## 3. Not Every External Service Call Is Post-Processing

An often-missed point: a pipeline may call out **to compute the result** or **to trigger new actions after the result**. The two follow different contracts.

| Call | Role | Behavior on Failure |
| --- | --- | --- |
| Read FX rate table snapshot to compute amounts | Dependency for accurate computation | Never publish amounts with incomplete data; versioned cache or retry/fail per policy |
| Look up product details to join | Data dependency | Distinguish lookup timeout from nonexistent key |
| Mandatory permission/fraud check before accepting transaction | Core business condition | Never auto-pass when service fails; hold pending/unknown state |
| Send "report ready" email | Typically post-commit side effect | Can dispatch via outbox without recomputing report |
| Send webhook to subscribed partner | Post-commit yet SLA-bound obligation | Durable queue + retries + audit + endpoint policy |
| Write debug telemetry | Secondary effect with loss policy | Sample/drop per policy without corrupting business output |
| Write mandatory audit | Part of business evidence | Often requires durable commit with transaction/ledger or equivalent protocol |
| Call payment gateway to charge | External business action, not a trivial email | Needs state machine, operation ID, idempotency, reconciliation; possibly saga/workflow |
| Call shipping service to create order | Orchestration step with business side effect | Cannot simply "fire and forget" if order creation is mandatory |

**Isolating failure paths does not mean lowering guarantees.** If users require "paid and shipping booked", overall workflow status reaches `COMPLETED` only once both obligations hold matching proof or verified compensations ran.

### What Belongs Inside the Core Transaction?

Never hold a DB transaction open while waiting on the network:

```text
BEGIN TRANSACTION
  UPDATE order
  CALL remote payment service  ← may time out or stall
  INSERT audit
COMMIT
```

This common anti-pattern holds DB locks/connections open too long, yet a local DB `ROLLBACK` **cannot undo external API side effects**. Instead, model a `PAYMENT_PENDING` state, a `paymentOperationId` intent, and an explicit state machine/compensation flow for complex business synchronization.

For **read-only** lookups needed before computing, versioned snapshots/caches with timeouts can work well. Never defer a mandatory lookup until after publication while still claiming outputs were fully enriched.

## 4. Publication Milestones: Accepted, Sent, and Delivered Differ

A notification call can traverse:

```text
BUSINESS_COMMITTED
  → INTENT_RECORDED
  → DELIVERY_PENDING
  → DISPATCHING
  → PROVIDER_ACCEPTED
  → DELIVERED / ACKNOWLEDGED (if reliable signal exists)
  → CONSUMED / BUSINESS_CONFIRMED (if contract includes this step)
```

| Milestone | Typical Evidence | What Must Not Be Inferred |
| --- | --- | --- |
| Business committed | DB transaction/manifest commit | Email/webhook sent |
| Intent recorded | Outbox row or durable message | Delivery worker picked it up |
| Dispatching | Worker called client API | Remote applied it |
| Provider accepted | HTTP 2xx / SMTP accept / broker ACK per contract | End user definitely read or executed it |
| Delivered | Provider callback/status, if trustworthy and available | Whole business workflow completed |
| Business confirmed | Partner returned business action confirmation | Source checkpoint/state synced without protocol |

**HTTP 200/202, SMTP acceptance, or broker ACKs may speak only for the provider's boundary.** A mail server accepting a message does not mean the user opened it; an HTTP webhook endpoint returning 200 does not guarantee the partner's internal database committed if their endpoint merely queued it.

A minimal outbox status flow:

```text
PENDING → CLAIMED → ACCEPTED / RETRY_PENDING
                     ↘ DEAD_LETTER / MANUAL_REVIEW

COMMIT_UNKNOWN → QUERY_STATUS or RETRY_IDEMPOTENT
```

`CLAIMED` usually requires a lease/owner epoch with expiration; if a worker dies while holding the lease, the message must be reassigned. Upon reassignment, the receiver can observe **at-least-once** delivery, because claiming a message never guarantees a single remote side effect.

## 5. Why Calling the Network Directly Inside a Stream Fails Easily

A "clean-looking" anti-pattern:

```java
events.parallelStream()
    .map(this::normalize)
    .filter(this::isPaid)
    .forEach(event -> notificationClient.send(event));
```

Snippet illustrates the pitfall; `events` and the helpers represent application APIs.

Risks:

- **Side effects inside transformations:** reruns re-send notifications even though analytical results already exist.
- **Unordered callbacks:** parallel stream `forEach` can invoke out of encounter order.
- **Uncontrolled concurrency:** the common fork-join pool is not a dedicated concurrency budget for your email provider.
- **Blocking compute threads on network I/O:** compute workers stall on sockets, hurting throughput and watermark lag.
- **One exception breaks the entire terminal op:** some requests already fired while others did not; no ledger distinguishes them.
- **No durable intent:** process crash after DB commit and before `forEach` permanently loses notifications.
- **Unknown commit outcomes:** timeouts can happen after the remote already applied the change.
- **Hard to test:** money math and HTTP retries are entangled inside one function.

### Does `forEachOrdered` Fix It?

No. On an ordered stream, `forEachOrdered` enforces **action invocation order** matching encounter order, yet if the action dispatches async requests and returns, **remote commit order** can still diverge. Nor does it make side-effect calls atomic or replay-safe.

### The Stream API Itself Is Not the Problem

Java Collections and the Stream API excel at pure steps:

```java
List<NotificationIntent> intents = events.stream()
    .map(this::validateAndNormalize)
    .filter(this::shouldNotify)
    .map(this::makeImmutableIntent)
    .toList();
```

These illustrative functions should be **pure or free of external side effects**. `toList()` collects results in ordered-stream encounter order without persisting anything durably. **Persisting intents** must be an operation with clear ownership, transactions/idempotency, and resource bounds—not an invisible side effect inside `map`.

## 6. Isolation Options and Guarantee Levels

| Design | Benefit | Failure Window to Consider | Best Fit When |
| --- | --- | --- | --- |
| Synchronous call right after DB commit | Easy to write, minimal infra | Crash between commit and call -> lost notice; timeout risks duplicates | Prototypes or truly best-effort notices |
| In-process `afterCommit` callback | Never fires before DB commit | Process dies post-commit pre-callback; non-durable | Latency optimization, **never** proof of mandatory delivery |
| In-RAM queue | Cuts blocking on request threads | Crash loses queue; queue fills | Telemetry/notices with explicit loss policy |
| Durable broker write **after** DB commit | Supports retries and scaled delivery | Dual-write gap: DB commits then dies before broker publish | Reconciliation/outbox exists or loss tolerated |
| **Transactional outbox** | Business result and delivery intent share one transaction | Delivery may repeat; still needs idempotent consumer | Workflows that must never drop intents post-commit |
| Transactional outbox + idempotent receiver | Safe recovery on retries and lost ACKs | Not all external APIs support atomicity/idempotency | Webhooks/integrations supporting operation IDs |
| Workflow/saga with compensation | Tracks chains of external business actions | Compensations cannot always invert fully | Multi-service payments, shipping, reservations |
| Engine transaction/source-sink protocol | Coordinates source position/state/output | Depends on connector/sink semantics | Streaming with aligned checkpoints and transactional sinks |

**Choose by contract—never slap an outbox onto every debug log.** Outboxes carry storage, polling, retention, idempotency, operational, and error-classification costs. For core data or vital notification obligations, that cost is justified.

### "Saved in Outbox" Does Not Mean "Sent"

Writing an intent guarantees a delivery job is **durably scheduled**, not that the remote received it. When displaying status to users, surface distinct states like `REPORT_READY` and `NOTIFICATION_PENDING`, rather than flipping the report to `FAILED` just because email is temporarily slow if the contract permits.

## 7. Transactional Outbox: Responsibility Model

A typical core transaction:

```sql
-- Illustrative SQL; upsert/constraint syntax depends on DBMS.
BEGIN;

INSERT INTO processed_events
    (tenant_id, event_id, revision, amount, rule_version)
VALUES
    (:tenant, :event_id, :revision, :amount, :rule_version);

UPDATE business_totals
SET amount_total = amount_total + :amount
WHERE tenant_id = :tenant AND region = :region;

INSERT INTO notification_outbox
    (operation_id, event_id, revision, channel, payload,
     status, created_at)
VALUES
    (:operation_id, :event_id, :revision, :channel,
     :immutable_payload, 'PENDING', :now);

COMMIT;
```

This is an illustrative sketch **that cannot execute verbatim**, as it assumes pre-existing tables, constraints, duplicate handling, and dialect syntax. Production must enforce unique constraints or inbox/idempotency logic per **logical contribution** and handle already-existing `processed_events`—never letting replays run `UPDATE total += amount` again if `INSERT` was skipped. The transaction must bind **exactly one business outcome** with its **determined intents**.

### Key Columns

| Column | Role |
| --- | --- |
| `operationId` | Logical ID of one delivery action; constant across retries |
| `tenantId, eventId, revision` | Event identity and business version |
| `sourcePosition` | Source namespace: source, partition, offset, or file row |
| `channel` | Email, webhook, SMS, search-index, partner API |
| `recipientId/destinationId` | Scoped recipient/service target |
| `payloadVersion` | Outbound data structure version |
| `businessOutputVersion` | Version of the result the notification references |
| `payloadSnapshot/ref` | Durable payload or immutable ref for reconstruction |
| `status` | PENDING, CLAIMED, RETRY_PENDING, SENT, DEAD_LETTER... |
| `attemptCount, nextAttemptAt` | Budgeted and scheduled retries |
| `leaseOwner, leaseUntil, ownerEpoch` | Multi-worker delivery coordination |
| `providerMessageId` | Provider acceptance receipt if available |
| `createdAt, lastErrorCode` | Observability, alerting, auditing |
| `retentionUntil` | Required retention for replay/reconciliation |

Never use `attemptId` as `operationId`, because retries spawn new attempts representing **one logical delivery obligation**. Build deterministic IDs from `(tenant,eventId,revision,channel,recipient,notificationType)` and version policies so duplicates are suppressed without dropping legitimate new notices.

### Payload Snapshots vs. Mutating Data

The outbox should preserve the content decided **at commit time**, or a reference to an immutable versioned snapshot. If a delivery worker queries "latest state" and builds emails from live data ignoring revisions, an older event retrying can emit newer revision content and confuse historical records.

Conversely, copying sensitive data everywhere is not always wise. You can store IDs, commit/versions, and fetch from an access-controlled source, provided snapshots stay intact across the replay horizon.

### When to Update Status to SENT?

Only when the provider returns acceptance matching the published contract, or the workflow verifies execution via operation status. If it times out without idempotency, keep **`UNKNOWN`** rather than guessing `SENT` or `UNSENT`.

## 8. Java 17: Core Results Stay Untouched When Notifications Fail

This standalone example illustrates a transaction and outbox **in RAM**, without real DB, SMTP, or HTTP connections. Input has four transactions: three `PAID` and one `CANCELLED`. Each `PAID` creates an `Intent` durable **within the model**; `CANCELLED` records only the processing decision.

Sequence of events:

1. Core processes all four records and writes outbox intents for the three `PAID` transactions.
2. Delivery worker sends `e1`, yet the external service fails **before accepting**; intent remains pending.
3. `e2` is accepted by the external service yet the response drops (**unknown outcome**); intent remains pending.
4. `e4` sends cleanly; intent is marked sent.
5. On the next pass, `e1` succeeds, `e2` retries with the same ID, and the remote catches the duplicate and returns confirmation safely.
6. Core revenue totals never change throughout delivery retries.

**Limitations:** `Store`, `Outbox`, and `SimulatedRemote` are in-memory state within a single JVM. `synchronized` in the demo only serializes calls in-process, **providing zero atomic transactions, fsync, or crash survival**. The simulated remote deduplicates by operation ID; real email/SMS/HTTP endpoints may not. The example demonstrates **separation of concerns and retry outcomes**, not end-to-end exactly-once.

Save as `IsolatedOutboundEffectsDemo.java` and run on Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class IsolatedOutboundEffectsDemo {
    enum DecisionType { PAID, REJECTED }

    record Event(
        String eventId, String region,
        String status, BigDecimal amount
    ) {
        Event {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(status, "status");
            Objects.requireNonNull(amount, "amount");

            if (!eventId.matches("[a-z0-9-]{1,32}")
                    || !Set.of("HCM", "HN").contains(region)
                    || !Set.of("PAID", "CANCELLED").contains(status)
                    || amount.signum() < 0) {
                throw new IllegalArgumentException("Bad event");
            }
            amount = amount.setScale(
                2, RoundingMode.UNNECESSARY);
        }
    }

    record Decision(Event event, DecisionType type) {}

    record Intent(
        String operationId,
        String eventId,
        String channel,
        String payload,
        long revision
    ) {
        Intent {
            Objects.requireNonNull(operationId, "operationId");
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(channel, "channel");
            Objects.requireNonNull(payload, "payload");
        }
    }

    static final class Store {
        private final Map<String, Decision> decisions =
            new LinkedHashMap<>();
        private final Map<String, Intent> outbox =
            new LinkedHashMap<>();
        private final Set<String> sent = new HashSet<>();
        private final Map<String, BigDecimal> totals =
            new HashMap<>();

        // Atomic INTERNALLY across threads calling this Store,
        // NOT a real DB transaction or durable commit.
        synchronized void apply(Event event) {
            Decision existing = decisions.get(event.eventId());
            if (existing != null) {
                if (!existing.event().equals(event)) {
                    throw new IllegalStateException(
                        "Conflicting logical event");
                }
                return; // Replay same event: do not add again.
            }

            DecisionType type = event.status().equals("PAID")
                ? DecisionType.PAID
                : DecisionType.REJECTED;

            if (type == DecisionType.PAID) {
                BigDecimal next = totals.getOrDefault(
                    event.region(), BigDecimal.ZERO)
                    .add(event.amount());

                String operationId =
                    "notify:v1:" + event.eventId();
                Intent intent = new Intent(
                    operationId,
                    event.eventId(),
                    "WEBHOOK",
                    "Paid:" + event.eventId()
                        + ":" + event.amount(),
                    1L
                );

                totals.put(event.region(), next);
                outbox.put(operationId, intent);
            }

            decisions.put(
                event.eventId(), new Decision(event, type));
        }

        synchronized List<Intent> pending() {
            return outbox.values().stream()
                .filter(intent ->
                    !sent.contains(intent.operationId()))
                .toList();
        }

        synchronized void markSent(String operationId) {
            if (!outbox.containsKey(operationId)) {
                throw new IllegalStateException(
                    "Unknown notification operation");
            }
            sent.add(operationId);
        }

        synchronized int decisionCount() {
            return decisions.size();
        }

        synchronized int paidCount() {
            return (int) decisions.values().stream()
                .filter(d -> d.type() == DecisionType.PAID)
                .count();
        }

        synchronized int pendingCount() {
            return outbox.size() - sent.size();
        }

        synchronized Map<String, BigDecimal> totals() {
            return Map.copyOf(totals);
        }
    }

    static final class ServiceUnavailable
            extends RuntimeException {
        ServiceUnavailable() {
            super("Injected error before delivery");
        }
    }

    static final class OutcomeUnknown
            extends RuntimeException {
        OutcomeUnknown() {
            super("Injected lost delivery response");
        }
    }

    static final class SimulatedRemote {
        private final Map<String, Intent> delivered =
            new LinkedHashMap<>();
        private final Set<String> failBeforeOnce =
            new HashSet<>();
        private final Set<String> loseAckAfterOnce =
            new HashSet<>();
        int calls;
        int duplicatesPrevented;

        void injectFailBefore(String operationId) {
            failBeforeOnce.add(operationId);
        }

        void injectLostAckAfter(String operationId) {
            loseAckAfterOnce.add(operationId);
        }

        void send(Intent intent) {
            calls++;
            Intent previous = delivered.get(intent.operationId());

            if (previous != null) {
                if (!previous.equals(intent)) {
                    throw new IllegalStateException(
                        "Conflicting operation payload");
                }
                duplicatesPrevented++;
                return; // Remote accepts idempotent retry.
            }

            if (failBeforeOnce.remove(intent.operationId())) {
                throw new ServiceUnavailable();
            }

            // Simulate provider accepting the operation.
            delivered.put(intent.operationId(), intent);

            if (loseAckAfterOnce.remove(intent.operationId())) {
                throw new OutcomeUnknown();
            }
        }

        int deliveredUnique() {
            return delivered.size();
        }
    }

    static final class DeliveryWorker {
        int transientFailures;
        int unknownResponses;
        int acknowledged;

        void dispatchOnce(Store store, SimulatedRemote remote) {
            // Read only existing pending intents;
            // NEVER recompute/reapply business events.
            for (Intent intent : store.pending()) {
                try {
                    remote.send(intent);
                    store.markSent(intent.operationId());
                    acknowledged++;
                } catch (ServiceUnavailable transientError) {
                    transientFailures++;
                    // Keep PENDING for next retry round.
                } catch (OutcomeUnknown unknown) {
                    unknownResponses++;
                    // Do not markSent when response dropped.
                }
            }
        }
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Store store = new Store();
        List<Event> input = List.of(
            new Event("e1", "HCM", "PAID",
                new BigDecimal("100.00")),
            new Event("e2", "HN", "PAID",
                new BigDecimal("50.00")),
            new Event("e3", "HCM", "CANCELLED",
                new BigDecimal("0.00")),
            new Event("e4", "HCM", "PAID",
                new BigDecimal("20.00"))
        );

        // Business commit BEFORE any outbound calls.
        input.forEach(store::apply);
        check(store.decisionCount() == 4
                && store.paidCount() == 3
                && store.pendingCount() == 3,
            "Wrong business/outbox state");

        Map<String, BigDecimal> baseline =
            store.totals();
        check(baseline.get("HCM").compareTo(
                new BigDecimal("120.00")) == 0
                && baseline.get("HN").compareTo(
                    new BigDecimal("50.00")) == 0,
            "Wrong committed revenue");

        SimulatedRemote remote = new SimulatedRemote();
        remote.injectFailBefore("notify:v1:e1");
        remote.injectLostAckAfter("notify:v1:e2");

        DeliveryWorker worker = new DeliveryWorker();
        worker.dispatchOnce(store, remote);

        // e1: failed pre-accept; e2: accepted yet ack lost;
        // e4: accepted and locally markSent.
        check(store.pendingCount() == 2
                && remote.deliveredUnique() == 2,
            "Wrong first delivery round");

        System.out.println(
            "Core committed: records=4, paid=3");
        System.out.println(
            "After first delivery: pending=2, delivered=2");

        // Retry outbound operations only; do not replay revenue.
        worker.dispatchOnce(store, remote);
        check(store.pendingCount() == 0
                && remote.deliveredUnique() == 3,
            "Expected three unique delivered operations");

        check(remote.calls == 5
                && remote.duplicatesPrevented == 1
                && worker.transientFailures == 1
                && worker.unknownResponses == 1,
            "Wrong delivery/retry accounting");

        // Core event replay deduplicated by eventId.
        store.apply(input.get(0));
        check(store.totals().equals(baseline),
            "Notification failures changed business result");

        boolean conflict = false;
        try {
            store.apply(new Event(
                "e2", "HN", "PAID",
                new BigDecimal("60.00")));
        } catch (IllegalStateException expected) {
            conflict = true;
        }
        check(conflict, "Payload conflict must be detected");
        check(store.totals().equals(baseline),
            "Conflict must not change revenue");

        System.out.println(
            "After recovery: pending=0, delivered=3");
        System.out.println(
            "Delivery calls=5, transient=1, unknown=1, "
                + "deduplicated=1");
        System.out.println(
            "Revenue HCM=120.00 HN=50.00");
        System.out.println("Business isolation: PASS");
    }
}
```

Expected output (deterministic order in this simulation):

```text
Core committed: records=4, paid=3
After first delivery: pending=2, delivered=2
After recovery: pending=0, delivered=3
Delivery calls=5, transient=1, unknown=1, deduplicated=1
Revenue HCM=120.00 HN=50.00
Business isolation: PASS
```

### 8.1. Reconciling Two Separate Flows

For the business result:

\[
N_{\text{business input}}
= N_{\text{PAID}}+N_{\text{REJECTED}}
=3+1=4.
\]

In the example, three `PAID` include two HCM payments (`100.00` and `20.00`) and one HN payment (`50.00`). Totals HCM `120.00` and HN `50.00` never waver when the notification provider fails.

For delivery:

\[
N_{\text{intents}}
=N_{\text{sent confirmed}}
+N_{\text{pending}}
\]

within a fully classified snapshot with no dead-lettered or policy-canceled messages. After round one, three intents show **one** `SENT` and **two** `PENDING`, even though the remote received two operations. After round two, all three are confirmed in the model.

**Remote calls are not unique notifications.** Five calls yielded three uniquely received operations; the two extra calls do not represent two new transactions.

### 8.2. Why Keep `PENDING` on Lost Response?

The remote already wrote `notify:v1:e2`, yet the client saw `OutcomeUnknown`. Without proof the provider received it, the worker must not guess `markSent`. On the next round it resends the **same operation ID**; the simulated remote catches the duplicate and returns confirmation. This models an **idempotent receiver** contract, not a default property of every mail service.

If the provider lacks dedup, the second send can emit two emails. In that case the system usually guarantees only **at-least-once delivery attempts**, or needs an API with operation status/idempotency, or accepts duplicate risk with mitigation workflows.

### 8.3. Do Not Confuse Java `synchronized` with Durable Transactions

`Store.apply` updates several maps inside one critical section in the same JVM, lacking transaction logs, rollbacks, durable storage, or crash recovery. An exception or kill mid-update leaves partial state. In production, use a real transaction committing **business decision + outbox intent together**, paired with unique constraints on logical events and operations.

### 8.4. One Business Event Can Spawn Multiple Channels

In the demo, each `PAID` creates one webhook. Production may need:

```text
eventId=e1, revision=1:
  operationId=email:e1:v1:recipient-A
  operationId=webhook:e1:v1:partner-B
  operationId=index:e1:v1:search
```

Each operation has its own lifecycle/ACK. Email succeeding must not mark the webhook succeeded. If the webhook is critical while email is optional, overall status must reflect the real business completion rule.

## 9. Idempotency: Avoiding Duplicate Sends Across Retries and Crashes

Delivering across two separate systems inherently contains an uncertainty window:

```text
Worker sends request → remote executes
                     → remote sends ACK
                     → ACK lost
```

After timing out, the worker cannot tell whether the remote executed. Not retrying risks losing notices; blind retrying risks duplicating effects. Strong protection requires **logical operation identities** plus receiver-side lookup or idempotent apply.

### Distinct Identity Layers

| Identity | Usage | Do Not Confuse With |
| --- | --- | --- |
| `eventId/revision` | Business event to publish | Request attempt ID |
| `notificationOperationId` | Specific delivery obligation to one recipient/channel | Each scheduler run |
| `deliveryAttemptId` | Single HTTP/SMTP/broker send | New logical notification |
| `providerMessageId` | Code returned by provider API | Business event ID if provider generates random IDs |
| `sourcePosition` | Source, offset, or file row | Cross-partition identity |
| `ownerEpoch` | Worker claim/send authority | Payload ID |
| `outputVersion` | Referenced report/result snapshot | Processing timestamp |

Keep `operationId` stable across retries, bound to recipient and notification type. When sending a **new notification** for a new revision, the ID must change per version/obligation. When an event replays at the same revision, the ID stays identical.

### Sender-Side Idempotency Alone Is Not Enough

Recording `SENT` after HTTP 200 avoids resending confirmed records. Yet if HTTP 200 drops, the sender never learns it succeeded and retries. The **receiver** or external protocol must detect repeated operations if duplicate effects must be avoided.

Receiver-side DB example:

```sql
BEGIN;
INSERT INTO inbox_operations(operation_id, payload_hash)
VALUES (:operation_id, :payload_hash)
ON CONFLICT (operation_id) DO NOTHING;

-- Apply effect ONLY if this insert claimed a new row,
-- and strictly inside the SAME transaction.
COMMIT;
```

This is a **conceptual sketch**, not production-ready code: you must check insert row count, catch same-ID differing-payload conflicts, and apply the business effect in the same transaction. Splitting `INSERT` and `UPDATE business` into separate transactions reopens a failure gap.

### Which Actions Cannot Be Made Simply Idempotent?

An email delivered to a user's inbox cannot be "unsent" by clearing an internal flag. Likewise, shipping-label or payment APIs without operation IDs cannot guarantee client-enforced exactly-once effects. Absent receiver support, document guarantee limits clearly and use reconciliation/manual review for unknown commits.

## 10. Claim/Lease on Outbox for Concurrent Delivery Workers

When an outbox holds millions of messages, one delivery worker is too slow. Multiple polling workers need a **claim** protocol to avoid duplicate sends in normal operation:

1. Select `PENDING` or `RETRY_PENDING` messages whose `nextAttemptAt` is due.
2. Claim via transaction/atomic update setting `leaseOwner`, `leaseUntil`, and `ownerEpoch`.
3. Workers dispatch only while their lease stays valid per protocol.
4. On confirmation, mark `SENT` with provider receipt.
5. If a worker dies, its lease expires and another worker reclaims the message.
6. If the old worker returns a late callback, owner epoch/fencing blocks stale status updates.

**Leases do not strictly prevent two HTTP requests from reaching the remote.** The old worker may have dispatched right as its lease expired while the new worker dispatches again. Receiver-side operation idempotency—or accepting at-least-once—is still required.

### Never Hold DB Locks During Remote Calls

Anti-pattern:

```text
BEGIN TX
SELECT outbox FOR UPDATE
HTTP POST (wait 30 seconds)
UPDATE outbox SET status='SENT'
COMMIT
```

Making network calls inside transactions holds DB locks/connections long, spikes deadlocks, tanks throughput, and triggers cascading timeouts. Standard design is **short claim -> commit lease -> remote call -> short transaction to update status**.

`SKIP LOCKED` or optimistic CAS/versioning work on supporting DBs, though you must understand exact semantics rather than relying on a single SQL dialect across distributed problems.

### Prevent Lost Notifications When Workers Die

Every message lacking a terminal delivery decision must sit in durable storage until obligations confirm or explicit terminal failure policies trigger. Never hold the whole backlog exclusively in an in-RAM queue or future list.

## 11. Timeouts, Retries, Backoff, and Unknown Outcomes

A delivery attempt carries connect timeout, read timeout, and total deadline. After timeout:

- **Failure proven before remote accepted:** safe to retry when appropriate.
- **Remote returns 429/503 per contract:** bounded retries respecting `Retry-After`/rate limits.
- **Remote returns non-retryable 4xx:** flag config/payload/auth error; fix before retrying.
- **Response lost after request sent:** outcome is unknown; query status, retry idempotently, or escalate.
- **Remote returns 2xx with invalid payload/receipt:** never assume business confirmation if the contract requires a specific receipt.

### Budgeted Backoff

Illustrative formula:

\[
d_n=\min(d_{\max},d_0\,2^{n-1})+\operatorname{jitter}_n.
\]

Specify whether `maxAttempts` includes the first attempt, total deadline, retention, per-destination limits, and exhaustion behavior. Jitter stops workers from retrying in lockstep. Never retry infinitely against an endpoint rejecting auth or a deleted URL.

### Classifying Exhausted Retries

| Outcome | Example | Handling |
| --- | --- | --- |
| `RETRY_PENDING` | Transient 503 with budget and retention left | Backoff, give recovery time |
| `PERMANENT_FAILURE` | Invalid recipient, broken payload contract | Dead-letter / manual review per SLA |
| `COMMIT_UNKNOWN` | Lost response after HTTP POST | Status lookup or idempotent retry |
| `CANCELLED_BY_POLICY` | Recipient unsubscribed before dispatch | Record versioned reason; stop retrying |
| `SENT` | Provider accepted per contract | Keep receipt across reconciliation window |
| `BUSINESS_CONFIRMED` | Partner finished business task | Distinct from `SENT` if workflow requires |

Never let email `FAILED` flip a committed payment transaction to `FAILED` if payment succeeded and notification is not a core completion gate. If legally mandatory, track it as an **unfulfilled obligation** using an accurate state instead of pretending an irreversible transaction rolled back.

## 12. Bulkheads, Circuit Breakers, and Bounded Queues

**Logical isolation needs resource isolation.** If outbound notifications share a thread/connection pool with core data processing, a sluggish mail server starves sockets/threads and stalls parsing, joining, and commits.

Typical setup:

- **Dedicated** executor or worker pool for outbound delivery.
- `maxInFlight` per channel, recipient, or tenant.
- Durable queue/broker with `maxPendingRecords` and byte/age quotas.
- Per-dependency timeouts, circuit breakers, and retry budgets.
- Bounded connection pools, DNS/TLS concurrency, sockets, and CPU.
- Clean cancellation/shutdown without blocking forever on `put`.
- Fair scheduling so one slow recipient never starves all others.

### Java 17: Bounding Outbound Calls with `Semaphore`

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

Semaphore slots = new Semaphore(8);

boolean permitted = slots.tryAcquire(
    200, TimeUnit.MILLISECONDS);

if (!permitted) {
    // Do not delete outbox intent just because slots are full.
    // Reschedule or keep message PENDING.
    return;
}

try {
    sendWithTimeoutAndIdempotency(intent);
} finally {
    slots.release();
}
```

This snippet is **contextual illustration**: `intent` and `sendWithTimeoutAndIdempotency` are application-defined, and `return` belongs inside a method. `Semaphore` caps execution concurrency, not queue growth if the scheduler keeps spawning tasks. Bound both claimed messages and pending `Future`s.

### Where Does Backpressure Go?

If outbox growth exceeds long-term remote capacity, local queues or storage eventually fill. Options:

- Scale delivery within the provider's real rate limits.
- Coalesce notifications by key/version **if** contract allows (e.g., UI needs only latest state).
- Drop debug logs per loss policy, **never** drop mandatory invoices/audits.
- Throttle/reject upstream admissions if notification is mandatory and capacity is exhausted.
- Spill to a quota-managed durable broker monitoring backlog age.
- Separate critical channels from best-effort channels to contain blast radius.

You cannot promise "zero dropped messages ever" under finite storage and unstoppable producers when sustained input exceeds long-term capacity. Define exact behavior when **all quotas fill**.

## 13. Notification Ordering and Same-Entity Revisions

An order can transition through:

```text
revision 1: CREATED
revision 2: PAID
revision 3: CANCELLED
```

With multiple workers dispatching webhooks, revision 3 can reach the partner before revision 2. A "paid" email can arrive after a "cancelled" email.

Options:

1. **Order-independent:** every notice carries a version; consumers apply trusted-revision last-write-wins or update UI only on newer versions.
2. **Per-entity ordering:** partition/queue by `orderId` and dispatch the next revision only after the prior revision meets delivery criteria.
3. **Full event log:** consumers must receive every event in sequence; preserve offsets/sequences and retry prefixes in order.
4. **Latest snapshot:** retain only final state, accepting skipped intermediate states per contract.

**Never treat arrival/completion time as business order.** Revision 2 finishing after revision 3 does not make revision 2 newer.

### Per-Key Is Not Global

Notifications for `order-A` may need ordering while `order-B` is independent and dispatches in parallel. Making the whole outbox block on a slow retry for order A creates unnecessary head-of-line blocking.

### When a Notification Is Superseded

If business cancels revision 1's notice because revision 2 superseded it, record `SUPERSEDED` or `CANCELLED_BY_POLICY` with reason/version. Never silently delete rows just to shrink "pending" metrics, especially when obligations are audited.

## 14. Batch: Create Notifications Only After Valid Report Publication

A daily batch writes 20 output parts. If a worker sends "report ready" right after part 19 finishes before the final manifest commits, users click into an incomplete report.

Sound design:

```mermaid
flowchart TD
    I["Input manifest / source snapshot"] --> P["Parse · Validate · Transform"]
    P --> S["Stage all output parts"]
    S --> V{"Count, amount, schema, versions PASS?"}
    V -->|No| F["FAILED / INCOMPLETE"]
    V -->|Yes| C["Commit publish manifest vN"]
    C --> O["Outbox: report-ready(vN)"]
    O --> D["Delivery worker: email/webhook"]
    D --> R["Provider receipt / retry"]
```

To close the gap "manifest published then died before creating outbox intent", write the intent in the same transaction as publication metadata when storage supports it. If the manifest lives in object storage and metadata lives in a DB, use a protocol or periodic reconciliation: **two consecutive arrows on a diagram do not magically grant cross-storage atomicity**.

### One Notification per Published Version

Intents should reference the confirmed `reportId`, `manifestVersion`, and checksum/source snapshot. When a report amends to a new version, decide by policy whether to emit a new notification or update existing ones—never let a retry accidentally change content.

An old retrying message may arrive after users already received email for the newer version. To avoid stale alerts, delivery workers can check version/recipient policies and mark `SUPERSEDED` before sending; however, if obligations mandate sending every version, never skip unilaterally.

### "Email Sent" Differs from "Report Published"

A report can be `PUBLISHED` while its notification is `RETRY_PENDING`. If the UI surfaces a single ambiguous `DONE` flag, users cannot tell "missing report" from "delayed email". Keep both states, timestamps, and receipts separate.

## 15. Streaming: Checkpoints, Windows, and Outbound Effects

A streaming pipeline maintains source offsets and keyed/window state, computes revenue per event-time window, and emits webhooks:

```text
source offset
  → parse/normalize/dedup
  → keyed/window aggregate
  → commit window result + outbox intent
  → checkpoint/source ack
  → asynchronous delivery
```

If the source ACKs before the result/outbox intent commits durably, crashes can **lose notification promises** or contributions. If window state updated yet offsets rolled back, replays risk duplicates unless state/checkpoints restore consistently or sinks deduplicate.

Engines with checkpoint/source-state-sink transactions coordinate these boundaries per their protocol; never assume arbitrary email/webhook connectors automatically join exactly-once transactions.

### Event-Time Windows and Late Corrections

Window `[10:00,10:05)` may emit total `100` when the watermark triggers. Later, a valid late event raises it to `120`. If outbound webhooks fire for snapshot 100 and then snapshot 120, distinguish:

- Notification `WINDOW_RESULT:v1=100`.
- Notification `WINDOW_CORRECTION:v2=120`, meaning **replace** the prior snapshot.
- Or delta `+20` carrying an idempotently handled logical contribution ID.

Consumers must never sum two **snapshots** 100 and 120 to 220. Payloads should carry `windowKey`, `eventTimeRange`, `version`, `operationType=UPSERT/RETRACT/DELTA`, and rule checksum/version.

### Idle Partitions and Watermarks

A quiet partition can stall the watermark, delaying window triggers and notification intents. Never emit "window closed" notices based solely on processing time when contracts require event-time progress.

If a partition is marked idle per policy and the watermark advances, returning late events can trigger corrections. Outboxes and sinks must either emit amendments or record why updates were dropped past allowed lateness.

### Never Dispatch Inside State Update Functions

Inside a keyed/window operator, avoid:

```java
state.update(newValue);
webhookClient.post(newValue);
```

when the webhook is outside checkpoint transactions. On operator replay re-running `state.update`, the webhook fires again; when the webhook stalls, the operator blocks progress and swells state. Instead, emit a keyed/versioned **outbound intent** via a checkpoint-integrated sink or durable protocol-compliant store.

## 16. Distributed Processing: Attempt Retries and Owner Fencing

A multi-worker job can experience:

```text
logical task: (job-9, partition-2, offsets=[100,200))
attempt A: computed, wrote outbox, timed out
attempt B: retried same logical range, committed
attempt A: late callback keeps sending message
```

If every attempt derives a fresh operation ID from `attemptId`, the remote can receive **two effects** from the same source data. Gates must separate:

- **Logical contribution ID:** identifies unique business data.
- **Delivery operation ID:** identifies unique delivery obligation.
- **Attempt ID:** identifies execution try.
- **Owner epoch:** current commit authority.
- **Payload version:** which content version is authorized.

Outbox commits should enforce unique constraints on logical operations. Delivery claims need leases/fencing; downstream needs idempotency in case stale requests reach the remote after ownership changes.

### Never Let Workers Notify Before an Attempt Wins Commit

A speculative task may compute accurately yet **not be the chosen attempt**. Firing webhooks right upon compute sends notices even if the coordinator discards that attempt. Create intents strictly from **committed business state/manifests**—never treat a local "task succeeded" callback as permission to notify.

### Isolate Pools, Quotas, and Failures by Dependency

When provider A goes down, never let workers serving provider B stall behind one unbounded shared queue. Use bulkheads per `provider` and `tenant`, separate circuit breakers, and fair scheduling—while maintaining audit/retention for provider A's pending obligations.

## 17. Multiple Channels and Completion Policies

One transaction may spawn three outbound effects:

```text
Business: invoice-42 COMMITTED
  ├─ audit-log  : REQUIRED
  ├─ webhook    : REQUIRED_FOR_PARTNER_SLA
  └─ email      : OPTIONAL
```

Depending on contract:

- **Business committed:** financial transaction persisted durably.
- **Publication ready:** business output published.
- **Audit completed:** mandatory audit persisted durably, possibly in the same transaction.
- **Partner notified:** partner acknowledged webhook per protocol.
- **User email accepted:** mail provider accepted message.
- **Workflow completed:** all obligations marked required succeeded or have valid resolutions.

A bare `status=SUCCESS` cannot express these states. Use a workflow state machine:

```mermaid
stateDiagram-v2
    [*] --> BUSINESS_COMMITTED
    BUSINESS_COMMITTED --> NOTIFICATION_PENDING
    NOTIFICATION_PENDING --> PARTIALLY_DELIVERED
    NOTIFICATION_PENDING --> DELIVERY_FAILED
    PARTIALLY_DELIVERED --> ALL_REQUIRED_DELIVERED
    DELIVERY_FAILED --> NOTIFICATION_PENDING: retry / manual fix
    ALL_REQUIRED_DELIVERED --> [*]
```

The diagram models tracking post-commit obligations. In practice, optional notifications can stay pending once mandatory ones complete. If a mandatory obligation **can never** complete, transition to formal escalation/compensation—never pretend a committed payment "never existed".

### Never Let Secondary Channels Distort Data Statistics

Revenue metrics come from committed logical business contributions, **not** sent notification counts. Retrying an email three times must never triple revenue. Likewise, a report with 12 output rows does not represent 12 new logical payments.

## 18. Security and Sensitive Data in Outboxes

Outboxes frequently hold emails, phone numbers, webhook URLs, tenant IDs, or transaction details. Storing them for retries creates another **copy of sensitive data** requiring governance:

- Store only necessary payload fields; avoid copying full raw events unnecessarily.
- Encrypt at rest and in transit per policy.
- Scope delivery worker permissions by channel/tenant.
- Never log tokens, API keys, webhook secrets, or secret payloads.
- Store references to a secret manager instead of embedding secrets inside intents.
- Sign webhooks, authenticate targets, rotate keys, and defend receivers against replays.
- For user-supplied webhook URLs, enforce SSRF protections: block internal hosts/IPs, unsafe redirects, and DNS rebinding per environment.
- Set retention for outboxes, receipts, failed attempts, and DLQs matching legal/business rules.
- Support unsubscribes/deletions per contract; canceling notifications must log a reason.
- Track version/recipient scope so tenant A's notice never leaks to tenant B's recipient.
- Store message fingerprints if needed to catch same-operation-ID differing-payload conflicts.

**Retries must respect current permissions and policies.** A notification scheduled while a user was subscribed may become restricted after they unsubscribe; enforce policy/version checks rather than sending blindly just because an outbox row says `PENDING`.

## 19. Cost, Latency, and Resource Modeling

Let:

- `λ_b`: rate of committed business events.
- `p`: fraction of events generating notifications.
- `F`: average channels/recipients per notified event.
- `λ_n ≈ λ_b × p × F`: outbound intent creation rate under aligned assumptions and units.
- `μ_d`: durable provider-confirmed delivery throughput per contract.
- `B(t)`: pending intents in outbox.
- `S_n`: average intent/receipt size.
- `R`: average retries per logical operation.

When `λ_n > μ_d` persists without throttling, backlog grows roughly by:

\[
\Delta B \approx (\lambda_n-\mu_d)\,\Delta t.
\]

A broker or outbox absorbs **finite bursts**, never permanent deficits under finite storage. Retries amplify traffic toward providers; attempt throughput is not **delivered logical-operation throughput**.

### Do Not Optimize by Count Alone

10,000 outbox messages of a few hundred bytes differ vastly from 10,000 messages carrying megabyte attachments. Monitor `outbox_bytes`, `oldest_pending_age`, `provider_latency`, `attempts_per_operation`, `disk_quota`, and `checkpoint_age`.

### Bulkheads and Worker Limits

Suppose 16 compute workers, 4 webhook workers, and 2 email workers. These are not universal defaults; size pools from latencies, rate limits, network, connection pools, and p95/p99. Yet **separating budgets** prevents slow email from starving revenue compute threads/connections.

### Little's Law for Steady-State Backlogs

In a stable system over the same measurement scope:

\[
L=\lambda_{\mathrm{effective}} W.
\]

For instance, 1,000 logical notifications/s completing with an average 2 s pending time corresponds to roughly 2,000 average intents in scope when assumptions hold. This is an **average** relation—not a p99 or burst-capacity guarantee. When sustained arrival exceeds capacity, backlogs climb and steady-state SLA assumptions break down.

## 20. Operational Observability and Reconciliation

| Metric | Meaning |
| --- | --- |
| `business_committed_events_total` | Committed logical business events |
| `business_revenue_by_currency` | Business totals by currency, never derived from notifications |
| `outbox_intents_created_total` | New outbound obligations created |
| `outbox_pending_count` | Unconfirmed/unresolved intents |
| `outbox_pending_bytes` | Storage used by pending intents |
| `oldest_outbox_age_seconds` | Age of oldest waiting message |
| `outbox_claimed_count` | Intents currently leased by workers |
| `delivery_attempts_total{channel,provider}` | Service calls, which rise on retries |
| `delivery_acknowledged_unique_total` | Logical operations confirmed per contract |
| `delivery_unknown_outcome_total` | Uncertain response timeouts/drops |
| `delivery_duplicate_suppressed_total` | Replays blocked by remote/inbox with evidence |
| `delivery_transient_errors_total` | Recoverable failures |
| `delivery_permanent_errors_total` | Failures needing fixes/quarantine/escalation |
| `delivery_retry_exhausted_total` | Exhausted retry budgets |
| `provider_rate_limited_total` | Throttling/429 responses |
| `provider_circuit_open_seconds` | Time circuit breaker blocked sends |
| `delivery_latency_seconds` | Time from outbox commit to provider ACK |
| `business_to_notification_lag_seconds` | Lag between core publish and notification |
| `delivery_inflight_count` | Active outbound calls |
| `owner_fencing_rejects_total` | Stale attempts rejected |
| `notification_superseded_total` | Notices replaced by version/policy |
| `outbox_dlq_count` | Intents out of auto-retry |
| `reconciliation_missing_operations` | Created obligations lacking resolution proof |

**Metrics must separate logical operations from attempts.** One operation sent three times with remote dedup shows `delivery_attempts=3`, `unique_delivered=1`. Never add `spilled`, `retried`, or `deduplicated` into outbound intent counts as if they were mutually exclusive categories.

### Two-Tier Reconciliation

For every business event eligible to trigger notifications under a fixed policy:

\[
N_{\mathrm{intents\ expected}}
=N_{\mathrm{intents\ recorded}}+
N_{\mathrm{missing\ intents}}
\]

for a defined scope and point in time; in a proper transactional outbox design, `missing intents` equals 0 once the business transaction commits (for events requiring intents).

For the outbox at a given moment:

\[
N_{\mathrm{outbox}}
=N_{\mathrm{pending}}
+N_{\mathrm{claimed}}
+N_{\mathrm{sent}}
+N_{\mathrm{deadletter}}
+N_{\mathrm{superseded}}
\]

when states are **mutually exclusive** and count one entry per logical operation. An intent with multiple attempts must appear only once in the equation. If separate `UNKNOWN` or `CANCELLED` states exist, include them in the partition.

### Dashboards Should Separate Status Rows

Operators need to see:

```text
Business result: PUBLISHED (version v8)
Webhook partner-A: SENT (receipt xyz)
Email customer-B: RETRY_PENDING (429, nextAttemptAt ...)
Search index: PENDING (outbox backlog)
Audit required: COMMITTED
```

This is a status example. Never collapse all rows into `PROCESSING_FAILED` when core data is accurate and only a secondary channel is pending.

## 21. Testing: Injecting Faults Right Between Boundaries

A strong test suite proves **business effects neither repeat nor vanish** during outbound retries, and exposes missing idempotency.

| Scenario | Setup | Required Invariant |
| --- | --- | --- |
| Empty input | Valid empty batch | No phantom intents created |
| Filtered event | `CANCELLED` | No PAID notification emitted |
| Single paid event | Valid input | One business decision and one operation per policy |
| Duplicate same ID/payload | Replay event | No extra revenue and no duplicate intent |
| Same ID differing payload | Event conflict | Reject or resolve per revision; never silent |
| DB rollback before commit | Error inside business transaction | Neither core output nor orphaned outbox intent exists |
| Crash after business commit | Right before delivery | Durable outbox still picked up by another worker |
| Crash post-send pre-ACK | Remote accepted yet client unaware | Idempotent retry/status lookup; never misreport failure |
| Remote fails pre-send | Verified 503/timeout | Pending, bounded retries; core result untouched |
| Remote accepts yet 2xx drops | Commit unknown | Never mint a brand-new business operation |
| Provider rejects 4xx | Bad payload or auth | Never tight-loop retry forever; fix/escalate |
| Rate limited | HTTP 429/Retry-After | Throttle rate, keep intent |
| Slow endpoint | Long read timeout | Never hold business transaction locks |
| Full queue | Delivery pool saturated | Bounded backlog; never drop mandatory obligations |
| Outbox disk quota full | Source keeps sending | Clear admission/backpressure/failure |
| Lease expires | Slow old worker | Reclaimed cleanly; idempotency/fencing blocks stale updates |
| Concurrent delivery workers | Poll simultaneously | Clean state; remote deduplicates lease races |
| Reordered revisions | v3 before v2 | Receiver keeps newer version or ordered delivery enforced |
| Hot key | One entity floods messages | Does not block unrelated entities unnecessarily |
| Unpublished report | 19/20 output parts | No premature report-ready intent |
| Manifest commit timeout | Uncertain published version | Reconcile before notifying |
| Window late correction | Snapshot v1=100, v2=120 | Proper upsert/delta; never sum both snapshots |
| Source replay | Old input offsets redelivered | Outbox and business dedup by logical IDs |
| Multi-tenant | Tenant A/B recipients | No data leaks; scoped identities |
| Payload version change | Producer deploys v2 | Consumer schema compatibility or clean dead-letter |
| Unsubscribe | Recipient opts out before retry | Cancellation/suppression per policy |
| Producer shutdown | Outbox pending | Never drops obligations; workers resume |
| Worker shutdown mid-HTTP | Request in flight at remote | Never assume aborted; rely on idempotency |
| Non-idempotent provider | Post-send timeout | Expose at-least-once limit, use manual reconciliation |
| Missing config/secrets | Auth fails or expired token | Never log secrets; pause and alert |
| Retry storm | Multiple providers fail together | Circuit breakers/bulkheads protect core |
| Full batch replay | Rerun same snapshot | No new notices when operation IDs/versions unchanged |

### Sequential Fault Injection

```text
parse/normalize
  → business decision
  → DB business + outbox commit
  → outbox claim
  → remote request
  → remote effect
  → remote response
  → local mark SENT
  → cleanup/retention
```

Inject faults **before and after** each boundary, then recover from **real durable state** (not just in-RAM objects) in production tests. Compare business contributions, logical notification operations, attempts, delivered receipts, and pending states.

### Concurrency Tests

- Two workers poll the same message: only one holds a valid claim at a time, while handling races/lease expiry cleanly.
- Worker A loses lease, worker B takes over, A returns late callback: fencing blocks stale status updates.
- An operation receives a late ACK after a retry already succeeded: never overwrite status with the stale response.
- Payload/recipient under an existing operation ID changes after a deploy: catch conflict/version mismatch instead of silently accepting different content.

## 22. Runbook When Users See Results Yet No Notification Arrived

When a report is visible yet the email/webhook has not arrived:

1. **Verify business status:** did the transaction/manifest truly mark `PUBLISHED`, or was it merely `processed` in RAM?
2. **Verify obligation:** did that event/output version require notifying that recipient/channel under the policy active at commit time?
3. **Locate operation ID:** does a durable intent exist with matching payload snapshot/version?
4. **Inspect outbox:** check `PENDING/CLAIMED/SENT/UNKNOWN/DLQ`, next retry, age, lease owner.
5. **Inspect workers:** backlog, quotas, connection pools, circuit breakers, config errors, timeouts.
6. **Inspect provider:** did provider accept it? Are receipts/message IDs/status lookups available?
7. **If commit unknown:** query status or retry the **same operation ID**—never arbitrarily mint a new operation.
8. **If permanently rejected by provider:** fix payload/recipient/auth/policy, remediate data, or handle manually.
9. **Reconcile:** core results stay untouched; never inflate revenue on delivery retries; compare expected vs. recorded vs. resolved obligations.
10. **Recover and report:** maintain clear "result ready, notification pending" status per contract—never claim delivered when merely enqueued.
11. **Close incident:** document root cause, affected operations, duplicate/loss guarantees, cleanup, and regression tests.

When providers lack idempotency or status lookups, never promise automatic "zero duplicates and zero loss" across every crash window. Pick your priority bound (at-least-once vs. at-most-once), add observability, and provide manual remediation or upgrade the API.

## 23. Practice Exercise

A sales platform processes data in Java 17 across multiple partitions. Pipeline:

```text
source (partition + offset)
 → parse / normalize / validate
 → dedup / resolve revision
 → join product / exchange-rate snapshot
 → filter eligible transactions
 → group by (tenant, region, currency, 5-minute window)
 → commit business result + outbox
 → source checkpoint
 → delivery workers (email, webhook, partner API)
```

Each transaction has `tenantId`, `eventId`, `revision`, `amount`, `currency`, `eventTime`, and `sourcePosition`. Alongside computing revenue, the system emails customers, posts webhooks to partner dashboards, and calls a shipping-label API; some notifications need only the final snapshot, whereas the payment ledger requires every valid contribution.

Scenarios:

- Email provider returns 429 for three minutes.
- Partner-A webhook received the request yet the client lost the response.
- Partner-B lacks idempotency keys.
- Worker A loses its lease mid-send; worker B picks up the same operation.
- Event revision 3 arrives before revision 2.
- Window 10:00–10:05 fired on-time then received a late correction.
- A 20-part batch report has committed only 19 parts.
- Outbox disk is nearly full while the upstream broker pushes 10,000 events/second.
- Shipping-label API is mandatory for the workflow, unlike optional email.

Requirements:

1. Classify the external calls into **critical pre-commit dependencies**, **post-commit side effects**, or **workflow steps needing separate state**. Explain for shipping API vs. email.
2. Diagram `source -> business transaction -> outbox -> delivery`, marking transaction scopes and ACK/checkpoint boundaries.
3. Define `eventId`, `revision`, `operationId`, `attemptId`, `providerMessageId`, `ownerEpoch`, `outputVersion`, and namespaces preventing cross-partition/tenant collisions.
4. Design the outbox schema, unique constraints, claim leases, retry scheduling, statuses, and retention.
5. Point out the crash window in `DB commit -> broker publish` without an outbox; propose storage/framework solutions.
6. Write Java 17 simulating three messages: one succeeds, one fails pre-send, one succeeds remotely with lost response. Compare logical intents vs. delivery attempts.
7. Describe handling a provider without idempotency and state honest guarantee limits without claiming end-to-end exactly-once.
8. Propose backoff/jitter, circuit breakers, `maxInFlight`, queue/disk quotas, and tenant/provider fairness; explain when upstream backpressure is mandatory.
9. Design per-order revision ordering or last-value policies; explain why completion order does not prove a newer version.
10. Propose a webhook payload for event-time windows carrying `windowKey`, `version`, and `UPSERT/RETRACT/DELTA`; handle late corrections without multiplying snapshots.
11. Design a batch flow creating report-ready intents only after manifest vN commits and all parts pass count/amount/schema checks.
12. Propose separate state machines for business status, email status, and partner API status; state when overall workflow becomes `COMPLETED`.
13. Design a concurrency test with two delivery workers polling the same message, lease expiry, and stale callbacks; verify commit authority and remote idempotency.
14. Build a metrics table covering `business_committed`, `outbox_intents`, `pending_age`, `delivery_attempts`, `remote_accepted_unique`, `unknown_outcomes`, `retries`, `dlq`, and `source_checkpoint`; distinguish overlapping metrics.
15. Write at least twelve fault-injection tests spanning pre-transaction, post-business commit, pre/mid/post remote call, lost responses, worker crashes, rebalances, and cleanup.
16. Write a runbook for "report published yet email never arrived", explaining how to locate operation IDs, verify provider receipts, and retry without mutating business results.
17. Propose encryption, retention, secret rotation, webhook signing, callback auth, and SSRF defenses for PII-bearing outboxes.
18. Write a short architecture decision record explaining why **transactional outbox + idempotent delivery** fits or does not fit each channel, and state remaining guarantee limits.

**Completion criteria:** a reviewer can point to **where core data commits, where delivery intents persist durably, which identity stops retry duplicates, remote confirmation conditions, how external faults stay isolated from business processing, and evidence showing whether any effect is pending, accepted, or still unknown**.

## Key Takeaways

**Sending emails, firing webhooks, or calling external APIs is an independent effect separate from data computation and core transactions—unless the business contract makes it a mandatory workflow step.** Never embed network calls inside `Stream.map/forEach`, DB locks/transactions, or keyed-state updaters and assume results are safe. Instead, draw sharp boundaries between **business commit**, **durable delivery intent**, **delivery attempt**, **provider acknowledgment**, and **business confirmation**.

In DATA_PROCESSING, transactional outboxes let you persist delivery intents alongside core results in one suitable transaction; dedicated delivery workers handle retries, backoff, quotas, idempotency, leases/fencing, and metrics. Yet an outbox **does not automatically stop remotes from seeing duplicates**, does not turn email/HTTP into exactly-once, and does not prove end users read messages. For batch, emit report-ready only after manifests publish; for streaming, align checkpoints/window versions, late corrections, and source replays; for distributed jobs, separate logical operations from attempts and owner epochs. **Good designs keep external failures from corrupting core data while never hiding unfulfilled or ambiguous notification obligations.**
