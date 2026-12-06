# Distinguishing Execution Count from Effective Result Count

> **Chapter:** Result Guarantees  
> **Module:** `DATA_PROCESSING` — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and Stream API; distinguishing batch, streaming, and distributed processing while managing state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **message delivery/receive attempts**, **logic execution attempts**, **write attempts**, **committed transactions**, and **the number of times a contribution actually takes business effect**.
2. Explain why at-least-once delivery can lead to multiple executions while **still** yielding an effective result exactly once when proper idempotency and commits are used.
3. Distinguish `at-most-once`, `at-least-once`, and `exactly-once` by **guaranteed scope**, avoiding misunderstanding "exactly once" as code never running more than once.
4. Design effect-identity keys, duplicate checks, payload conflict handling, unique constraints, and transactions to protect `SUM/COUNT` across retries.
5. Write a Java 17 simulation of potentially concurrent deliveries/attempts that applies only one contribution per `eventId`, then reconcile against Java Streams on the canonical event set.
6. Analyze failure windows: crashes before/after commit, lost acknowledgements, checkpoints not sharing a transaction with the sink, retries/speculative attempts, and dual-system writes.
7. Apply principles to batch, streaming, CDC, tumbling windows, and distributed processing; state the limits of inbox/outbox, dedup TTL, upserts, and checkpoints.
8. Write invariants, metrics, and test cases to **prove effective result correctness** rather than merely counting successful executions.

## 2. Core Question: "How Many Times Did It Run?" vs. "How Many Times Did It Take Effect?"

A `DATA_PROCESSING` pipeline reads payment event `e-101` with `customerId=c-01` and `amountUsd=100.00`. A worker computes the contribution and writes to the revenue table. The database **commits**, yet right before the worker acknowledges processing to the source, the worker loses connection or the process dies.

Because the source did not receive an acknowledgement, it **redelivers `e-101`**. A new worker reads and reprocesses the same event.

```mermaid
sequenceDiagram
    participant S as Source / broker
    participant W as Worker
    participant D as Database / sink
    S->>W: Delivery 1: e-101
    W->>W: Parse, validate, aggregate
    W->>D: Write contribution e-101
    D-->>W: COMMIT succeeded
    Note over W: Crash before source ACK
    S->>W: Delivery 2: e-101
    W->>W: Logic re-executes
    W->>D: Check if eventId already applied?
    D-->>W: Yes: suppress duplicate effect
    W-->>S: ACK after confirming safe outcome
```

There are at least **two deliveries** and **two processing or check executions**, yet there can be **only one effective revenue contribution** if the write step is guarded by event identity and an atomic mechanism.

Conversely, if every execution runs:

```sql
UPDATE customer_totals
SET sum_usd = sum_usd + 100.00
WHERE customer_id = 'c-01';
```

then two executions can turn `100.00` into `200.00`. There is no syntax error; the bug is that **re-execution doubles the business effect**.

**Key point:** execution count and recognized effect count are **two different quantities**. A system can tolerate recomputation for recovery as long as final results still reflect the exact set of effective events.

## 3. Separating Counting Layers: Delivery, Execution, Attempt, Commit, and Effect

| Quantity | What Does It Count? | Can It Exceed 1 for the Same `eventId`? |
|---|---|---|
| **Delivery count** | Times the source delivers the message to a consumer | Yes: replays, rebalancing, redeliveries |
| **Execution/handling count** | Times the handler runs logic or checks the message | Yes: retries, restarts, speculative attempts |
| **Write attempt count** | Times a write operation is sent to the sink | Yes: timeouts, connection errors, retries |
| **Commit count** | Transactions actually committed by storage | Multiple transactions may occur, yet should not create duplicate **contributions** |
| **Effective contribution count** | Independent business contributions applied to the target result | By contract: exactly one per effective event |
| **ACK/checkpoint count** | Times source progress was confirmed | Does not necessarily equal effect count or attempt count |

Note: `COMMIT` may belong to **a transaction that only logs a marker**, without necessarily increasing revenue. Thus "the database had two committed transactions" is insufficient to conclude "revenue took effect twice." Look at **accepted business state mutations**.

### Recomputing Is Not Re-Recording

In parallel processing, a single chunk may be computed three times:

```text
Chunk C7 / Attempt 1: computed sum=300 → failed before publish
Chunk C7 / Attempt 2: computed sum=300 → written to staging
Chunk C7 / Attempt 3: computed sum=300 → speculative copy

Coordinator: accepts only one valid partial for C7
Effective contribution of C7 to final output = 1
```

Three computations are a performance cost; **merging only one valid partial** is the correctness condition. Writing multiple intermediate artifacts is harmless as long as they are not all merged or published as independent contributions.

## 4. Failure Table: Two Runs, Differing Effective Counts

Suppose a payment `p-01` properly contributes `(sum=100,count=1)`.

| First Processing Run | What Source/Worker Does Next | Without Duplicate-Safe Writes | With Idempotent Commits |
|---|---|---|---|
| Crash **before** commit | Replay and reprocess | If nothing wrote: result 100 | Result 100 |
| Commit succeeds, crash **before ACK** | Replay and reprocess | Result 200, wrong | Result 100 |
| DB commit succeeds but response lost | Worker unsure of commit, may retry | Risk of result 200 | Same eventId yields result 100 |
| Two concurrent deliveries | Two workers handle same eventId | Risk of result 200 | Unique constraint/transaction picks one contribution |
| Same eventId with different payload | Worker ignores conflicts | May write conflicting numbers | Raises `ID_COLLISION`, never silently ignores |
| Retry uses **new eventId** | Sink sees it as a distinct event | Result 200 | Wrong idempotency key still yields 200 |

**Important lesson:** an API or sink "supporting upsert" does not automatically guarantee one effective contribution per event. You must know **which key it upserts on**, whether the written value is **absolute state** or a **delta**, whether a marker commits in the same transaction, and whether the dedup key's scope is right.

## 5. At-Most-Once, At-Least-Once, and Exactly-Once by Scope

| Commitment | Intuitive View | Benefit | Risks / Conditions |
|---|---|---|---|
| **At-most-once delivery/effect** | Delivered/applied at most once; no unbounded retries | Zero duplication within defined scope | May lose work if errors occur before real processing |
| **At-least-once delivery** | System keeps redelivering until acknowledgement conditions are met | Reduces risk of missing unprocessed events | Handlers may re-run; must guard against duplicate effects |
| **Exactly-once effect** within a specific boundary | Each valid event eventually produces one committed contribution | Durable results free of double counting in guaranteed scope | Requires source/processing/sink coordination, right keys, and error handling |

The term `exactly-once` can also describe processing semantics inside a streaming engine or a commit cycle across specific components. **Never extrapolate one connector's exactly-once label to all external APIs, emails, HTTP side effects, external databases, or what end users ultimately observe.**

### Not a Requirement That "Handlers Run Only Once"

With machine failures, timeouts, retries, and rebalancing, reliable systems normally **allow recomputation**. What matters is:

\[
\forall e\in E_{\text{eligible}},\quad
\mathrm{effectiveContributions}(e)=1.
\]

Here `E_eligible` is the set of **effective business events** after validation, deduplication, and version policies—not every message delivered over the network.

If the domain uses immutable events, an `eventId` can represent one contribution. If the domain uses `UPSERT/DELETE`, "each eventId once" ensures only that each **change** applies once; **current state** must still handle revisions and retract/replace contributions properly.

### Which Scope Must Be Specified?

- One partition/consumer, one job run, one topic, one database, or the entire pipeline?
- One row write or one multi-row aggregate result?
- Contributions counted per message, payment, version, or revision?
- Does the guarantee hold across crashes, failovers, rescaling, and how long after replay?
- If the sink is an external service without idempotency, what can actually be guaranteed?

Only after answering these should you state at what level a system provides "exactly-once."

## 6. Hand Calculation: Eight Deliveries, Four Effective Results

Canonical **non-duplicate** event set:

| eventId | customerId | amountUsd | Contribution |
|---|---|---:|---|
| `e-01` | `c-01` | 100.00 | `(100.00,1)` |
| `e-02` | `c-01` | 40.00 | `(40.00,1)` |
| `e-03` | `c-02` | 60.00 | `(60.00,1)` |
| `e-04` | `c-01` | 10.00 | `(10.00,1)` |

Due to redeliveries and retries, the handler receives them in logical order:

```text
Delivery 1: e-01 → APPLIED
Delivery 2: e-02 → APPLIED
Delivery 3: e-01 → DUPLICATE
Delivery 4: e-03 → APPLIED
Delivery 5: e-02 → DUPLICATE
Delivery 6: e-04 → APPLIED
Delivery 7: e-03 → DUPLICATE
Delivery 8: e-04 → DUPLICATE
```

Under concurrent execution, **the exact ordering of `APPLIED`/`DUPLICATE` outcomes depends on scheduling**, yet we must observe:

```text
Handler attempts             = 8
Unique events applied        = 4
Duplicate attempts skipped   = 4
Effective business rows      = 4

c-01 → sum=150.00, count=3
c-02 → sum= 60.00, count=1
```

**Never use `handlerAttempts=8` as the denominator for revenue or transaction counts.** Business figures must derive from the **four effective events**, not how many times the broker delivered events or the system retried.

## 7. Choosing the Right Effect Identity: Event ID, Payment ID, Version, and Scope

Idempotency keys must match **the business unit users expect to take effect once**:

| Key | Usually Represents | Common Mistake |
|---|---|---|
| Stable `eventId` | One unique immutable event | Generating a new eventId on each retry |
| `paymentId` | One original transaction | Dropping valid corrections by mistaking them for duplicates |
| `(paymentId,revision)` | A specific change to a transaction | Summing all revisions as brand-new payments |
| `(jobId,chunkId)` | One chunk partial in a job | Summing multiple speculative attempts of the same chunk |
| `(consumerId,source,eventId)` | One consumer/sink applying a specific event | Forgetting to isolate distinct consumers needing the same event |
| `(reportVersion,source,eventId)` | An event contributing to one report version | Rebuilding a new version only for old-version markers to block it |
| `(windowStart,key,eventId)` | A contribution to a window/key | A revision moving windows/keys gets treated as a new addition without retracting the old one |

### Keys Must Remain Stable Across Retries

Creation order must be:

```text
Source generates/receives stable eventId e-101
       ↓
All attempts reuse the SAME e-101
       ↓
Sink recognizes the same effect unit
```

Never call `UUID.randomUUID()` on **each retry** as the idempotency key: the next attempt becomes a new event. When the source provides no ID, construct a key from fields **guaranteed unique and immutable** by contract; hashing the payload alone is not always safe because two independent transactions can have identical payloads.

### Duplicate ID with Different Payload

Two messages sharing `eventId=e-101` where one has `100.00` and the other has `900.00` must be treated as a **data/version conflict**, not silently discarded as a benign duplicate. Store a fingerprint of canonicalized fields and compare on duplicate IDs; hash collisions also need a strategy matching the guarantee level.

**Distinguish:** `DUPLICATE` = same identity, identical valid already-applied content; `CONFLICT` = same identity, conflicting content requiring investigation.

## 8. State Model: Reprocessable, Committed Only Once

```mermaid
flowchart TD
    A[(Source delivery)] --> V["Validate + normalize"]
    V --> K["Determine stable idempotency key"]
    K --> T["Begin sink transaction"]
    T --> U{"Key already exists?"}
    U -->|No| I["Claim key + mutate state in same transaction"]
    U -->|Yes and payload matches| D["Leave business state unchanged"]
    U -->|Yes but payload differs| E["CONFLICT / quarantine"]
    I --> C["COMMIT"]
    D --> C
    C --> ACK["ACK / checkpoint after commit"]
    E --> F["Fail / investigate, do not ACK as success"]
```

A **marker** such as `processed_event(eventId)` helps only when it and target totals/tables live inside **the same atomic commit boundary**:

- If you write the marker and crash before adding money, retry sees the marker and **loses the effect**.
- If you add money and crash before writing the marker, retry misses the marker and **double-counts**.
- If marker and aggregate share a transaction, both roll back or commit consistently.

Successful sink writes **do not mean the source received the ACK**. Committing while losing the ACK is a normal failure scenario to handle, not a rare edge case to ignore.

## 9. Complete Java 17: Concurrent Attempts, One Effect per Event

The self-contained example below simulates replaying the same `eventId` while multiple workers invoke the handler concurrently. To focus on execution vs. effect, an **in-RAM ledger** ensures each event merges into aggregates at most once within **the same process**.

**Contract:**

- `PaymentEvent` is immutable; `eventId` uniquely identifies a **normalized event**.
- Redeliveries with the same `eventId` must have matching `paymentId`, `customerId`, and `amountUsd`.
- Sample data holds four valid `PAID` events with non-negative scale-2 USD amounts.
- Each attempt calls `apply` once; `apply` returns `APPLIED` for a newly accepted contribution, `DUPLICATE` if already accepted.
- `synchronized` keeps check + update inside the same critical section **of one JVM object**. It does not provide durable cross-crash transactions; Section 11 explains moving to a database.
- Reconcile with `Collectors.toMap` on the **canonical set of four unique events** to ensure no revenue inflation.

Save as `ExecutionVsEffectExample.java` and run on Java 17:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.stream.Collectors;

public class ExecutionVsEffectExample {
    record PaymentEvent(
        String eventId,
        String paymentId,
        String customerId,
        BigDecimal amountUsd
    ) {}

    record Stats(BigDecimal sumUsd, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sumUsd.add(other.sumUsd()),
                Math.addExact(count, other.count())
            );
        }
    }

    enum Outcome { APPLIED, DUPLICATE }

    record Summary(
        long handlerAttempts,
        long effectiveEvents,
        long duplicateAttempts,
        Map<String, Stats> byCustomer
    ) {}

    static void validate(PaymentEvent event) {
        if (event == null
                || event.eventId() == null
                || event.eventId().isBlank()
                || event.paymentId() == null
                || event.paymentId().isBlank()
                || event.customerId() == null
                || event.customerId().isBlank()
                || event.amountUsd() == null
                || event.amountUsd().signum() < 0
                || event.amountUsd().scale() != 2) {
            throw new IllegalArgumentException("INVALID_EVENT");
        }
    }

    // Simulates a sink inside ONE JVM, not durable across restarts.
    static final class InMemoryLedger {
        private final Map<String, PaymentEvent> applied = new HashMap<>();
        private final Map<String, Stats> totals = new HashMap<>();
        private long handlerAttempts;
        private long effectiveEvents;
        private long duplicateAttempts;

        synchronized Outcome apply(PaymentEvent event) {
            validate(event);
            handlerAttempts = Math.addExact(handlerAttempts, 1L);

            PaymentEvent previous = applied.get(event.eventId());
            if (previous != null) {
                // equals() checks paymentId, customerId, and amount.
                if (!previous.equals(event)) {
                    throw new IllegalStateException("EVENT_ID_CONFLICT");
                }
                duplicateAttempts =
                    Math.addExact(duplicateAttempts, 1L);
                return Outcome.DUPLICATE;
            }

            Stats old = totals.getOrDefault(
                event.customerId(),
                new Stats(new BigDecimal("0.00"), 0L)
            );
            Stats updated = old.plus(
                new Stats(event.amountUsd(), 1L)
            );
            long nextEffective =
                Math.addExact(effectiveEvents, 1L);

            // All shared state updates are protected by the same
            // monitor; NOT a durable DB transaction.
            totals.put(event.customerId(), updated);
            applied.put(event.eventId(), event);
            effectiveEvents = nextEffective;
            return Outcome.APPLIED;
        }

        synchronized Summary snapshot() {
            return new Summary(
                handlerAttempts,
                effectiveEvents,
                duplicateAttempts,
                Map.copyOf(totals)
            );
        }
    }

    static PaymentEvent event(
            String eventId,
            String paymentId,
            String customerId,
            String amount) {
        return new PaymentEvent(
            eventId, paymentId, customerId, new BigDecimal(amount)
        );
    }

    public static void main(String[] args) throws Exception {
        PaymentEvent e1 = event(
            "e-01", "p-01", "c-01", "100.00");
        PaymentEvent e2 = event(
            "e-02", "p-02", "c-01", "40.00");
        PaymentEvent e3 = event(
            "e-03", "p-03", "c-02", "60.00");
        PaymentEvent e4 = event(
            "e-04", "p-04", "c-01", "10.00");

        List<PaymentEvent> unique = List.of(e1, e2, e3, e4);
        List<PaymentEvent> deliveries = List.of(
            e1, e2, e1, e3, e2, e4, e3, e4
        );

        Map<String, Stats> reference = unique.stream()
            .peek(ExecutionVsEffectExample::validate)
            .collect(Collectors.toMap(
                PaymentEvent::customerId,
                e -> new Stats(e.amountUsd(), 1L),
                Stats::plus
            ));

        InMemoryLedger ledger = new InMemoryLedger();
        ExecutorService pool = Executors.newFixedThreadPool(3);
        int accepted = 0;
        int duplicates = 0;
        try {
            List<Future<Outcome>> futures = new ArrayList<>();
            for (PaymentEvent delivery : deliveries) {
                futures.add(pool.submit(() -> ledger.apply(delivery)));
            }
            for (Future<Outcome> future : futures) {
                Outcome outcome = future.get();
                if (outcome == Outcome.APPLIED) {
                    accepted++;
                } else {
                    duplicates++;
                }
            }
        } finally {
            pool.shutdownNow();
        }

        Summary result = ledger.snapshot();
        if (result.handlerAttempts() != 8L
                || result.effectiveEvents() != 4L
                || result.duplicateAttempts() != 4L
                || accepted != 4 || duplicates != 4
                || !result.byCustomer().equals(reference)
                || !new Stats(new BigDecimal("150.00"), 3L)
                    .equals(result.byCustomer().get("c-01"))
                || !new Stats(new BigDecimal("60.00"), 1L)
                    .equals(result.byCustomer().get("c-02"))) {
            throw new AssertionError("EFFECT_RECONCILIATION_FAILED");
        }

        System.out.println(
            "Attempts=" + result.handlerAttempts()
            + " Applied=" + result.effectiveEvents()
            + " Duplicate=" + result.duplicateAttempts()
        );
        new TreeMap<>(result.byCustomer())
            .forEach((customerId, stats) ->
                System.out.println(
                    customerId
                    + " sum=" + stats.sumUsd().toPlainString()
                    + " count=" + stats.count()
                ));
        System.out.println("Matches baseline=true");
    }
}
```

Business output **does not depend on completion order** of the three workers:

```text
Attempts=8 Applied=4 Duplicate=4
c-01 sum=150.00 count=3
c-02 sum=60.00 count=1
Matches baseline=true
```

### What the Program Proves

1. `apply` was called **eight times**, yet only **four** independent eventIds exist, so totals incremented only **four times**.
2. Redeliveries can arrive concurrently. `synchronized` on the same `InMemoryLedger` prevents two threads from both seeing "unseen eventId" and both adding.
3. If the same eventId carries a different payload, the handler raises `EVENT_ID_CONFLICT` rather than treating it as a safe copy.
4. Final outputs are compared per key against a `Stream` aggregation of the **canonical unique list** rather than relying on task completion order.
5. `Stats.plus` uses `BigDecimal` and `Math.addExact` to demonstrate well-defined monetary/count arithmetic.
6. `Attempts` measures **actual handler calls in the demo**, not network requests of a real system; `Applied` measures logical events accepted by this ledger.

### What the Program Does **Not** Prove

`InMemoryLedger` has no disk commit, source ACK, cross-process transactions, crash recovery, HTTP timeouts, or multiple JVMs. On restart, both the ID map and totals vanish unless persisted; hence **this example cannot prove end-to-end exactly-once**.

If a fatal error occurs between map updates or the process dies, `synchronized` offers zero durable atomicity. Real implementations must use datastores with unique constraints/transactions, or state–checkpoint–sink protocols for the defined boundary.

## 10. Why `Set<eventId>` Alone Is Still Insufficient

A dangerous implementation:

```java
// WRONG if these are two independent durable mutations.
if (processedEventIds.add(event.eventId())) {
    database.incrementCustomerTotal(
        event.customerId(), event.amountUsd()
    );
}
```

This is Java pseudocode assuming `database` provides a credit method. There are two flaws:

1. **Marker before effect:** add ID to set then crash before calling DB. Replay sees the marker and skips, **losing the payment effect**.
2. **Marker and effect in separate places:** DB commits, then process crashes before the `Set` marker persists durably. Next run misses the marker and **double-counts the payment**.

Even replacing `HashSet` with `ConcurrentHashMap.newKeySet()` only resolves some in-JVM races—it **never** creates a transaction spanning the map and database. `Synchronized`/`ConcurrentHashMap`/`AtomicLong` handle intra-process concurrency; they never replace atomic sink commits.

### Core Rule

**"Applied" markers and state updates must commit atomically within the same effect boundary.** When a shared transaction is impossible, use other protocols such as outbox/inbox, API idempotency keys, staging, and reconciliation depending on the goal.

## 11. Transactional Inbox: Claiming Events and Updating Aggregates Together

The example below uses **PostgreSQL** as a transactional sink. First, a table tracks which events applied to **a report version**:

```sql
CREATE TABLE applied_events (
    report_version TEXT NOT NULL,
    consumer_id TEXT NOT NULL,
    source_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    PRIMARY KEY (
        report_version, consumer_id, source_name, event_id
    )
);

CREATE TABLE customer_totals (
    report_version TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    sum_usd NUMERIC(24, 2) NOT NULL DEFAULT 0,
    payment_count BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (report_version, customer_id)
);
```

For each validated `PAID` event, the app opens **one transaction** and applies both marker and total using a CTE statement:

```sql
BEGIN;

WITH accepted AS (
    INSERT INTO applied_events (
        report_version, consumer_id, source_name,
        event_id, payload_fingerprint
    )
    VALUES (
        :report_version, :consumer_id, :source_name,
        :event_id, :fingerprint
    )
    ON CONFLICT (
        report_version, consumer_id, source_name, event_id
    ) DO NOTHING
    RETURNING event_id
)
INSERT INTO customer_totals (
    report_version, customer_id, sum_usd, payment_count
)
SELECT
    :report_version, :customer_id, :amount_usd, 1
FROM accepted
WHERE TRUE
ON CONFLICT (report_version, customer_id)
DO UPDATE SET
    sum_usd =
        customer_totals.sum_usd + EXCLUDED.sum_usd,
    payment_count =
        customer_totals.payment_count
        + EXCLUDED.payment_count;

COMMIT;
```

This is a **protocol illustration**, not a drop-in migration for every workload. `:parameter` denotes query-bound placeholders; applications must use prepared statements, configure isolation/timeouts, handle SQL errors, overflows, and transaction locks.

**Meaning:**

1. First time: `INSERT applied_events` succeeds and returns one row; `accepted` is non-empty, so `customer_totals` increments once.
2. Subsequent times with the same key: `ON CONFLICT DO NOTHING` returns zero rows; `accepted` is empty, so **zero revenue increment executes**.
3. If the transaction rolls back, neither marker nor total increment takes effect; retries can try again.
4. Concurrent workers claiming the same key are arbitrated by the database's unique constraint. Never rely on a `SELECT` then `INSERT` outside a transaction to prevent races.
5. **If zero rows are accepted**, the app must also **read and compare the stored fingerprint** under the same contract to separate valid duplicates from conflicting payloads with the same ID. `DO NOTHING` alone does not detect content conflicts.
6. Scoping totals by `report_version` prevents valid rebuild events from being blocked by markers from another report version.
7. **ACK/checkpoint** the message only after confirmed transaction commit. If commit succeeds while the response is lost, retrying with the same key stays safe at this sink.

For large events, high contention, or `COUNT(DISTINCT)` aggregates, evaluate indexing/locking, partitioning, overflows, and alternate state designs. Do not blindly copy the `SUM/COUNT` pattern to every operation.

## 12. ACK/Checkpoint Points and Crash Windows

A consumer typically coordinates **two progresses**: committed state at the sink and acknowledged position at the source.

```text
Source delivery → Handler → DB commit → Source ACK/checkpoint
                                ↑
                    business effect happens here
```

| When Does Crash Occur? | Possible Remaining State | What Must Happen on Replay? |
|---|---|---|
| Before reading message | No effect | Read normally |
| After reading, before DB commit | No durable effect | Re-execute and commit |
| DB committed, before source ACK | Effect exists, source may redeliver | Safe replay: marker prevents double-adding |
| Durable ACK, DB uncommitted | Risk of permanent event loss | **Avoid this order** or use another atomic protocol |
| Source offset/consumer changes owner | Multiple attempts may appear | Use proper keys/transactions/fencing; never assume one worker is exclusive |

**At-least-once delivery accepts redelivery** to avoid data loss. By choosing an idempotent sink, the system can deliver **exactly-once sink effects** without demanding handlers run only once.

### Uncertain Commit

If a client sends `COMMIT` and loses connection before receiving the response, it does not know whether the transaction committed. **Never** retry `+100` with a new eventId. Retry with the same idempotency key, query status, or rely on the storage commit protocol.

### Do Not Acknowledge the Source Too Early

An event placed into an in-RAM queue without durable persistence to a sink or durable queue **must not** be treated as complete just because a worker submitted a future. If the process dies, RAM queues vanish, and an already-sent ACK can prevent the source from redelivering.

## 13. Writing to a Database and Emitting Events: Transactional Outbox/Inbox

Suppose a pipeline updates balances/revenue in database A while also needing to emit a `PaymentApplied` notification to broker B. These are **two systems with separate commit boundaries**.

A naive order:

```text
1. COMMIT to database A
2. Publish event to broker B
```

If the process dies after step 1 and before step 2, the database changed yet the downstream event never exists. Reversing the order:

```text
1. Publish event to broker B
2. COMMIT to database A
```

means if step 2 fails, downstream observes an event for state that never actually existed. **Calling two APIs sequentially never creates a shared transaction.**

### Transactional Outbox

A common pattern writes **business state and an outbox record inside the same transaction** on database A:

```mermaid
flowchart TD
    I[(Input event)] --> T["DB transaction"]
    T --> B["Update business state"]
    T --> X["Insert outbox row"]
    B --> C["Atomic COMMIT in database A"]
    X --> C
    C --> R["Publisher / CDC reads outbox"]
    R --> Q[(Broker)]
    Q --> D["Consumer with inbox/idempotency"]
    D --> S[(DB B / downstream effect)]
```

- On transaction rollback, neither business state nor outbox row exists.
- On commit, the outbox row is proof of **intent to publish**. Publishers can retry across network or broker errors.
- Publishers **can emit duplicates** when the broker receives a message before the publisher marks it sent. Downstream needs inbox/idempotent effects keyed by `eventId`.
- Having an outbox does not create **exactly-once physical delivery** over the broker. It prevents losing emit intent and shifts requirements to **at-least-once publish + downstream dedup**.
- Maintain ordering per aggregate key if consumers require ordering/versions, handle poison events, and monitor outbox backlogs.

**Guarantee boundary:** database A atomically commits state + outbox; database B uses inbox + transactions for its own effects. Never assume a global transaction spans A and B just because both have marker tables.

### Downstream Inbox

Consumer B reads `PaymentApplied(eventId=..., payload=...)`, **claims eventId and updates B's state in the same transaction**, then ACKs the broker. If the broker redelivers, the inbox reveals the effect already applied. B's dedup key scope must match consumer/event sources rather than depending on publisher attempts.

## 14. `UPSERT`, `UPDATE`, `DELETE`: One Effective Change Differs from a Counted Transaction

In an **immutable append-only event** source, each payment event may map to one new contribution. Yet in CDC, multiple messages can describe **multiple versions of the same payment**. When reports reflect **current state**, you must never sum every revision as a brand-new transaction.

Example:

| Message | paymentId | revision | customerId | status | amountUsd |
|---|---|---:|---|---|---:|
| `UPSERT` | `p-01` | 1 | `c-01` | PAID | 100.00 |
| `UPSERT` | `p-01` | 2 | `c-01` | PAID | 120.00 |
| `UPSERT` | `p-01` | 3 | `c-02` | PAID | 120.00 |
| `DELETE` | `p-01` | 4 | — | — | — |

If the report tracks current totals per customer:

```text
After revision 1: c-01 = (100.00, 1)
After revision 2: c-01 = (120.00, 1)   [retract 100, add 120]
After revision 3: c-01 = (  0.00, 0)
                  c-02 = (120.00, 1)   [key change]
After revision 4: c-02 = (  0.00, 0)   [remove contribution]
```

The final effective contribution of `p-01` is **zero active payments**, even though processing logic ran multiple times and multiple valid revisions occurred.

### Two Distinct Forms of Dedup

1. **Delivery dedup:** identical `(paymentId,revision)`/`changeId` resent → drop duplicate attempt, never apply the same transition twice.
2. **Revision ordering:** revision 2 arrives after revision 3 → never let older snapshots overwrite newer ones. Requires reliable versions/sequences, gap policies, and current state.

These are two independent problems. A `Set<changeId>` blocks duplicate replays yet **does not ensure** out-of-order messages 1, 3, 2 yield final revision-3 state.

### State for Retraction

To apply newer revisions, you may need `currentByPaymentId`:

```text
paymentId -> (latestRevision, oldCustomer, oldBusinessDay,
              oldStatus, oldAmount)
```

When a valid revision arrives:

```text
1. Read current row/version
2. If duplicate revision → do not re-apply
3. If stale revision → drop or route error per contract
4. If newer revision:
     retract(oldContribution)
     add(newContribution)
     update current row/version
5. Atomically COMMIT both current row and aggregate
```

If revisions jump from 1 to 3 with 2 missing, decide beforehand whether to wait, query snapshots, or rely on full-after-image semantics; never assume every CDC system shares identical ordering guarantees.

## 15. Which Aggregations Are Idempotent and Which Are Not?

**Idempotent** means repeating **the same operation on the same target state** leaves the result unchanged after the first time:

\[
f(f(x))=f(x).
\]

For revenue totals:

```text
applyDelta(+100) once  → total=100
applyDelta(+100) twice → total=200
```

Hence `SUM += delta` is **not idempotent**. Similarly, `COUNT += 1` is not idempotent.

| Operation | Inherently Idempotent? | Conditions / Caveats |
|---|---|---|
| `total = total + 100` | **No** | Needs dedup/transaction by contribution identity |
| `count = count + 1` | **No** | Retries can double-increment counts |
| `row = absoluteValue` with same key and value | Usually yes | Late writes from stale versions can overwrite newer ones |
| `Set.add(eventId)` | Yes for set membership | Set must be durable and updated atomically with effects |
| `max = max(max,value)` on append-only data | Yes for max value | Does not handle DELETE or corrected extrema |
| `min = min(min,value)` on append-only data | Yes for min value | Insufficient for retractions |
| `Map.put(key, sameValue)` | Yes for a fixed value | Does not preserve revision ordering or multi-field state |
| Writing file at fixed path | Not by default | May append/truncate/half-write; needs versioning + atomic publish |
| Sending email/payment | Not by default | Needs receiver-side idempotency or reconciliation |

### Associativity, Commutativity, and Idempotency Differ

For `Stats(sum,count)`:

\[
(s_1,c_1)\oplus(s_2,c_2)=(s_1+s_2,c_1+c_2).
\]

This merge is **associative** and **commutative** in proper numeric domains, so partials can merge in any order. However:

\[
(100,1)\oplus(100,1)=(200,2)\ne(100,1).
\]

It is **not idempotent**. Therefore, the ability to combine results across multiple workers **does not** prove safety under retries.

**AVG:** carry `(sum,count)` to merge before dividing; dedup must cover both components. **COUNT(DISTINCT):** merging ID sets is element-idempotent, yet state cost, revisions, and TTL still need management. **Top K:** merging candidates with a total comparator does not guarantee an event is counted once if partials overlap.

## 16. Upserting Absolute Results vs. Adding Deltas: Two Different Protocols

Some batch reports are **recomputed in full** from a source snapshot. Instead of adding partials to existing totals, you compute:

```text
reportVersion=2026-11-29-v2
key=(businessDay=2026-11-29, customerId=c-01)
absoluteSumUsd=150.00
absoluteCount=3
```

and publish via **absolute-value upsert** for that `(reportVersion,key)`. Retrying the exact same snapshot leaves the final value at 150 instead of 300.

However:

- Two versions `v1` and `v2` can arrive out of order. Use **version/fencing** rules so older ones never overwrite newer ones.
- If only some groups write before a failure, consumers can see **half of a new report**. Use staging and atomic manifest/snapshot publication when whole-report consistency is required.
- If outputs emit as multiple snapshot messages, consumers must **replace** values by key/version, never sum snapshots as deltas.
- If two jobs rebuild the same period concurrently, enforce version ownership and winner selection to avoid publishing unwanted snapshots.

### Choosing When to Use Deltas vs. Absolute State

| Output Form | Advantage | Primary Risk |
|---|---|---|
| **Delta event** `(+100, +1)` | Supports incremental updates with low recompute | Repeated deltas → double-count; requires idempotency |
| **Absolute snapshot** `(sum=150,count=3)` | Retrying same version is usually easier | Stale writes after newer versions, partial group publication |
| **Changelog** `UPDATE_BEFORE/AFTER` | Represents corrections, retracts/adds | Consumers must honor ordering/versions |
| **Full versioned report** | Easy snapshot reconciliation and rollback | Higher storage cost; needs atomic publish/manifests |

No single form suits every system; choose based on business semantics, update velocity, recoverability, and sink properties.

## 17. Parallel Batch: Re-Run Tasks and Single-Effect Partials

Batch `DATA_PROCESSING` jobs can split inputs into chunks, with each worker running `filter → normalize → groupBy → partial SUM/COUNT`. If a worker fails, the coordinator can rerun the same chunk.

```mermaid
flowchart LR
    S[(Input snapshot)] --> P["Chunks 1, 2, 3..."]
    P --> W["Worker attempts"]
    W --> ST[(Staging by job/chunk/attempt)]
    ST --> C["Select one result/chunk"]
    C --> M["Merge all partials, reconcile"]
    M --> PUB["Atomic publish report version"]
    PUB --> O[(Current report)]
```

A partial should contain at minimum:

```text
jobId, sourceSnapshotId, chunkId, attemptId
inputRangeOrPartition
recordsRead, recordsAccepted, recordsRejected
statsByKey: Map<Key, (sum,count)>
partialChecksum, schemaVersion
```

Conditions to verify:

1. Chunks from **the same snapshot** cover the source set along deterministic boundaries without overlaps beyond intentional deduplication.
2. Attempts sharing `chunkId` always read identical source ranges and apply identical parse/filter rules.
3. The coordinator selects **exactly one valid partial** per chunk, not merely trusting task exit code 0.
4. Merging applies each chosen partial exactly once; `SUM/COUNT` remain exact per key.
5. All required chunks finish and reconcile before the report version publishes.

### Retrying a Chunk Does Not Add Another Chunk

```text
Chunk 17 / Attempt A → (c-01,100,2)
Chunk 17 / Attempt B → (c-01,100,2)
Chunk 17 / Attempt C → (c-01,100,2)

Attempt count = 3
Effective partials for Chunk 17 = 1
Final contribution to aggregate = (100,2), not (300,6)
```

**Speculative execution** can launch attempt B alongside slow attempt A. That increases computation count without increasing effect count. Results require staging/fencing/atomic winners—never merely `cancel` the losing attempt, since it may have already executed side effects.

## 18. Streaming and Windows: Effects Defined by Event Time

In streaming, an event with `eventTime=10:04` may arrive at processing time 10:08 and replay at 10:09. With 5-minute tumbling windows aligned to 10:00 UTC, it still belongs to **`[10:00,10:05)`**, never shifting to new windows on each handler execution.

| Quantity | First Run | Replay |
|---|---|---|
| `eventId` | `e-101` | `e-101` |
| Event time | 10:04 | 10:04 |
| Processing time | 10:08 | 10:09 |
| Event-time window | `[10:00,10:05)` | `[10:00,10:05)` |
| New business contribution? | If unapplied | **No**, if identical copy |

### Emitting a Window Does Not Mean State Can Immediately Forget All IDs

Suppose window `[10:00,10:05)` emitted `sum=100,count=1`. Dedup state is evicted by TTL while the broker can still replay `e-101`. If a worker receives the event after TTL and treats it as new, totals can rise to `200,count=2`.

Therefore, identity/version retention must match:

- How long sources can redeliver/replay.
- `allowedLateness` and how emitted windows are corrected.
- Checkpoint retention and recovery after long outages.
- Backfill/correction policies for closed periods.

If state must be freed early, provide another durable dedup mechanism, a verified replay bound, or documented/reconciled discrepancy handling. Never claim indefinite exactly-once effects if markers expire after 24 hours while replays occur after 30 days.

### Windows with Corrections

If a revision moves a payment from window `W0` to `W1`, the right effect is not "keep one of the two records"; it is **retract old contribution from W0, add new contribution to W1**, updating versions atomically or through safe replayable changelogs.

Watermarks coordinate emission and cleanup timing by event time, yet **watermarks alone do not deduplicate** and do not ensure sinks receive effects only once.

## 19. Distributed Processing, Rescaling, and Fencing: Write Authority Is Part of the Guarantee

Suppose partition 7 transfers from worker A to worker B after failover. A may not actually be dead: network stalls caused the coordinator to assume A failed, yet A can still emit partials or write late to the sink.

Using only `workerId` fails because both A and B believe they own the partition. You need **fencing tokens/ownership epochs**:

```text
Partition 7 / epoch 41 → Owner A
Failover: epoch 42       → Owner B

Sink accepts writes from epoch 42
Sink rejects late writes from epoch 41
```

Fencing does not replace idempotency keys:

- **Fencing:** blocks **stale owners** from writing effects after handoff.
- **Idempotency:** blocks **the same business unit** from applying twice, even by a valid owner.
- **Ordering/version checks:** block old revisions from overwriting new ones.
- **Atomic commits:** ensure required markers, state, and outputs transition consistently.

A system may require all four. Having "one owner per partition on a diagram" does not prevent split-brain or delayed responses under network failures.

### Retries and Shuffles in a Cluster

Shuffles can resend partials on task retries; since `SUM` is non-idempotent, you cannot merge every partial received. Coordinators should map:

```text
(jobId, stageId, partitionId, inputSnapshotId)
    → one recognized attempt/result
```

For streaming keyed state, checkpoints must align offsets, state, timers, routing versions, and sinks at the promised guarantee level. For batch, use versioned result manifests and never publish before all partitions complete.

## 20. Side Effects Outside the Database: Not Everything Can Roll Back

A pipeline step might call HTTP APIs to charge payments, send emails, trigger shipments, or update external systems. These are **side effects** that may sit outside report transactions.

| Side Effect | Risk on Retry | Mitigation |
|---|---|---|
| `SUM/COUNT` in DB | Double-counting | Marker + update in same transaction |
| Sending email | Two emails sent to recipient | Sender idempotency key or notification ledger, accepting practical limits |
| Creating a charge | Double charging | Provider API with idempotency key, query status before retry |
| Read-only enrichment API call | Extra quota/cost despite identical output | Caching, bounded retries, rate limits |
| Writing two databases | One commits, the other does not | Outbox, CDC, reconciliation, or distributed transactions where supported |
| Uploading report files | Partial files, overwriting older versions | Staging writes, checksums, versioning, atomic publish when filesystem supports |

**Caller-side idempotency does not prevent receiver-side effects.** If an HTTP request mutated state and the response dropped, retries must carry **the same idempotency key** understood by the provider, or query state by business ID.

Even APIs labeled "idempotent" have limits on **scope, key TTL, HTTP methods, tenants, and payload conflicts**. Verify the exact provider contract rather than guessing.

### Separate Business Effects from Telemetry

Reprocessing an event can raise `handler_attempts` and `http_requests`—that is execution cost/telemetry. It must not inflate `payment_count` or `revenue_usd`. Conversely, never hide retry metrics to pretend work ran only once.

## 21. Retention, TTL, and Dedup-Key Lifecycles

Keeping idempotency markers indefinitely costs significant storage. Purging markers too early lets old events **take effect a second time** on replay/backfill.

### Time Horizons to Align

- How long does the source retain messages/replays?
- How long can consumers stay down or checkpoints rewind?
- How long are outboxes/inboxes retained?
- Can old reports be backfilled/rebuilt?
- How late can events arrive after window end?
- How long do providers keep idempotency keys and how do they respond post-TTL?

**Example:** a broker retains messages for 7 days, while the system keeps source snapshots rebuildable after 90 days. If the marker table retains only 7 days, the same `eventId` within one report version could look new after 90 days. Solve this by:

1. Giving rebuilds a **new report version** published by snapshot instead of adding deltas to an old version.
2. Keeping markers long enough to cover the actual replay horizon.
3. Maintaining durable event ledgers/record identities for backfill reconciliation.
4. Ensuring stale sources are never re-applied to the same effect boundary past marker expiration.

Never pick TTLs purely from RAM/disk budgets when business guarantees demand longer duplicate protection. When retention cannot cover it, document the limit and reconciliation plan.

## 22. Monitoring: Count Exactly What Is Happening

A system reporting "100% tasks succeeded" can still **double effects**. Monitor in separated layers:

| Metric | Meaning |
|---|---|
| `sourceDeliveries` | Times messages were delivered to handlers |
| `handlerAttempts` | Times logic began executing |
| `writeAttempts` | Write attempts sent to sinks |
| `dbCommittedEffects` | New effective units committed to the sink |
| `duplicatesSkipped` | Redeliveries/attempts producing zero new effects |
| `idConflicts` | Duplicate IDs with conflicting payloads/versions |
| `failedAttempts` / `timeoutAttempts` | Retry cost and causes |
| `sourceAcked` / `checkpointAge` | Source progress confirmed |
| `inboxBacklog` / `outboxBacklog` | Unsynced inbound/outbound work |
| `effectiveEventsByReport` | Effective business events recognized in a report version |
| `sumGroupCounts` / `amountByGroup` | Reconciliation against normalized inputs |
| `reconciliationMismatches` | Deviations between live results and oracles/rebuilds |
| `duplicateAttemptRatio` | Share of retries/replays costing work without adding effects |

Do not force `attempts = effective + duplicates` across all systems when **failed/in-flight/conflicting attempts** exist. In the Java demo, zero errors occurred besides duplicates, so:

\[
8\ \mathrm{handlerAttempts}
=4\ \mathrm{applied}
+4\ \mathrm{duplicates}.
\]

In production, you may need:

\[
\mathrm{attemptsStarted}
=\mathrm{applied}
+\mathrm{duplicates}
+\mathrm{failed}
+\mathrm{stillInFlight}
+\mathrm{otherTerminalStates}
\]

with **mutually exclusive** categories evaluated at the same observation point.

### Business Reconciliation

For source data after validation, deduplication, and valid revision selection:

\[
\mathrm{recordsRead}
=\mathrm{recordsAccepted}+\mathrm{recordsRejected}.
\]

If `recordsAccepted` splits further by delivery status:

\[
\mathrm{recordsAccepted}
=\mathrm{uniqueBusinessEvents}+\mathrm{duplicateDeliveries}
\]

**only** when every valid delivery falls into one of those two buckets and none remain pending or otherwise classified.

When every active `PAID` payment contributes to exactly one group:

\[
\sum_k\mathrm{groupCount}[k]
=\mathrm{countOfEffectivePaidPayments},
\]

\[
\sum_k\mathrm{groupSum}[k]
=\sum_{\text{effective PAID payment}}\mathrm{amountUsd}.
\]

Under one-to-many `JOIN`s, `COUNT(DISTINCT)`, retractions, or multi-snapshot window reporting, adapt these invariants to the **active semantics**.

## 23. Failure Testing: Intentionally Replaying, Dropping ACKs, and Double-Writing

### Minimum Test Matrix

| Case | Setup | Required Outcome |
|---|---|---|
| One event, one delivery | Normal processing | One effect |
| One event, three sequential deliveries | Replay identical ID/payload | One effect, two duplicates |
| Two concurrent deliveries with same ID | Two workers hit the same sink | Unique/transaction selects one effect |
| One ID, two different payloads | Change amount while keeping eventId | `ID_CONFLICT`, never silently accepted |
| Crash before transaction | Abort before writing marker/effect | Retry creates one effect |
| Crash between marker and aggregate | Inject failure before COMMIT | Both roll back, no lost effect |
| DB COMMIT complete, ACK lost | Abort before source checkpoint | Replay does not double-count |
| Uncertain DB commit response | Drop connection on COMMIT | Retry with same idempotency key stays safe |
| Source ACK before DB commit | Deliberately build wrong order | Test demonstrates loss risk; never deploy |
| Two speculative attempts for same chunk | Both write partials | Only one partial/chunk takes effect |
| Job rebuilds new report version | Same input, new reportVersion | New report builds cleanly, unblocked by old markers |
| Outbox publisher retries | Same event sent twice to broker | Downstream inbox applies one effect |
| Marker purged while replay active | Replay event past TTL | Exposes guarantee limit, triggers repair policy |
| Event amount correction | Revision 1=100, revision 2=120 | Final state 120, not 220 |
| Correction changes group/window | Payment moves customer/day | Retracts old group, adds new group |
| Out-of-order revisions | 3 before 2 | Old revision cannot overwrite 3 |
| HTTP sink with side effects | Timeout after successful request | Retry same key or verify status |
| Crash mid-snapshot report publish | Half of groups written to staging | Never publish incomplete report version |
| Rescale/fencing | Stale owner writes late | Sink rejects stale epoch |
| Chunk has cross-partition duplicate events | Misaligned split/range | Deduplication detects overlap, reconciles coverage |

### Place Fault Injection Precisely

Never just mock `process()` to throw at the start. Inject faults right at dangerous boundaries:

```text
1. After reading event, before starting transaction
2. After writing marker, before updating aggregate
3. After updating aggregate, before COMMIT
4. After COMMIT, before receiving response
5. After response, before source ACK/checkpoint
6. After ACK, before downstream sees report version
7. While two attempts concurrently write the same idempotency key
```

At each point, recover or replay and compare **durable state** per key. Verify inbox ID counts, per-group `SUM/COUNT`, accepted chunks, snapshot versions, and source progress—not merely "task complete" logs.

### Testing Multiple Execution Schedules

For an immutable event source `E`:

```text
oracle = aggregate(uniqueEligibleEvents(E))

for each permutation / replay pattern / worker count:
    apply(deliveriesWithDuplicates, concurrentWorkers)
    assert persistedAggregate == oracle
    assert each effectiveEventId was applied once
```

This is **test pseudocode**; do not rely solely on two functions sharing the same helper as proof. On small sets, use hand-calculated answers and an independent oracle; on large sets, reconcile by key and snapshot.

## 24. Designing Effect Guarantees for a Pipeline

1. **Define business results:** immutable events, current payment state, per-customer summaries, or windowed summaries? Pick clear semantics.
2. **Identify effect units:** eventId, `(paymentId,revision)`, chunk, reportVersion, or output key; scope each ID cleanly.
3. **List possible repeated executions:** broker redeliveries, timeouts, retries, crashes, rebalances, speculative execution, and backfills.
4. **Choose delivery/processing contract:** at-most/at-least and actual required scope of exactly-once effects; document system boundary limits.
5. **Design idempotent commits:** unique constraints/transactions for marker + effect, or versioned absolute outputs; compare fingerprints on duplicates.
6. **Lock down ACK/checkpoint ordering:** never ACK before effects or work ownership are durably persisted.
7. **Handle mutating records:** versions, before/after, retractions, tombstones, window-key moves, and out-of-order arrivals.
8. **Design external side effects:** outbox/inbox, provider idempotency keys, compensation states, and reconciliation.
9. **Protect write authority:** partition ownership, routing epochs/fencing, single-winner speculative results, and atomic publishing.
10. **Set retention/TTL:** ensure IDs aren't forgotten while replays remain valid; support rebuilds by reportVersion.
11. **Monitor two layers:** attempts/retries alongside effective effects, plus checksums, group counts, pending work, and payload conflicts.
12. **Crash-test every failure window:** especially post-commit pre-ACK and concurrent attempts; reconcile outputs against source snapshots.

**A complete design doc must answer:** "Where can work re-execute, how is the same event recognized, what mutations share a commit boundary, where does post-crash replay resume, and what proves final results neither lost nor double-counted contributions?"

## 25. Practical Exercises

**Exercise 1 — Distinguishing Counts.** A payment `p-01` is delivered three times by the broker, the handler runs three times, the DB is called twice, and one transaction commits `+100`. Identify delivery count, handler count, write attempt count, and effective contribution count. If another transaction only writes logs, does it count as a revenue contribution?

**Exercise 2 — Crash After Commit.** A worker processes `e-01` and DB confirms commit, yet the worker dies before ACK. Draw the reprocessing timeline under at-least-once delivery, comparing plain `total += amount` against a transaction claiming eventId + applying the delta.

**Exercise 3 — Java 17.** Run `ExecutionVsEffectExample` with pools of 1, 3, and 8 threads. Increase replays per event to 10, shuffle delivery order, and confirm `SUM/COUNT` remain unchanged. Add a delivery with the same `eventId` and a different amount; the program must throw `EVENT_ID_CONFLICT` instead of treating it as a safe duplicate.

**Exercise 4 — Transaction Analysis.** Using `applied_events` and `customer_totals`, trace what happens if the marker commits first and the aggregate second in two separate transactions; then reverse the order. Explain how unique constraints and aggregate updates **in one transaction** close both failure windows.

**Exercise 5 — Report Versions.** A job computes Nov 29 revenue under `reportVersion=v1`, then reruns on a fresh snapshot as `v2`. Design event identities, staging, manifests, and publishing so `v2` builds completely without being blocked by `v1` markers or overwritten by lingering `v1` tasks once `v2` is active.

**Exercise 6 — CDC and Retraction.** Payment `p-01` goes through revision 1 (`c-01,100`), revision 2 (`c-01,120`), revision 3 (`c-02,120`), and revision 4 `DELETE`. Write per-key deltas and current results after each revision. If revision 2 arrives after revision 3, how must it be handled?

**Exercise 7 — Outbox/Inbox.** An app updates a DB and emits an event to a broker. Describe failure cases when calling two APIs sequentially, then design a transaction containing business update + outbox alongside a duplicate-safe downstream inbox. Contrast **multiple publishes** with **one effect at sink B**.

**Exercise 8 — Streaming Windows.** An event in `[10:00,10:05)` is processed first at 10:06 and replayed at 10:15. If dedup markers expired by TTL at 10:10, what can happen? Propose TTL/replay contracts, side outputs, or versioned rebuilds to prevent double counting on late replays.

**Exercise 9 — Speculative Execution.** Chunk 7 is processed concurrently by workers A and B, each writing partial `(sum=250,count=5)`. Design `(jobId,chunkId,attemptId)`, ownership, single-winner markers, and sink guards so totals never become `(500,10)`.

**Exercise 10 — Pipeline-Wide Reconciliation.** A source has 10,000 messages: 200 validation errors, 300 valid duplicates, 1,000 `PENDING` among unique events, and the remaining unique events are `PAID`. Fix the order **validation → dedup → filter**, calculate counts at each step, and write invariants for `effectivePaidEvents`, `sum(groupCount)`, `duplicateAttempts`, and un-ACKed messages. Explain why handler attempts must never be used as `COUNT(payment)`.

### Takeaways

**Execution count differs from effective business result count.** An event can be received, handled, computed, or write-attempted repeatedly across retries, crashes, rebalances, and speculation without producing multiple contributions. In `DATA_PROCESSING`, enforce stable effect identities, atomic marker-plus-state commit boundaries, properly ordered ACK/checkpoints, CDC versioning/retractions, idempotent sinks/outboxes for external systems, and key-level reconciliation. Claim "exactly-once effect" only when the scope is explicit and replays are proven neither to drop nor multiply results.
