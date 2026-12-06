# Why Checkpoints Alone Do Not Guarantee Exactly-Once Side Effects

## 1. Problem: Remembering Progress Differs from Executing Side Effects Once

In the **DATA_PROCESSING** module, data is read from collections, files, queries, or event streams, then normalized, filtered, transformed, grouped, joined, and aggregated via Java Collections/Stream API, batch, streaming, or distributed processors. Pipelines can persist **checkpoints** to resume from saved progress after failures: Kafka offsets, CDC log positions, file cursors, operator state, dedup state, windows, and timers.

Yet pipelines also mutate the outside world: updating balances, writing ledgers, calling payment gateways, generating report files, emitting Kafka events, or sending emails, SMS, and webhooks. Operations whose effects are observable outside pure computation are **side effects**.

**Checkpoints alone do not mean every side effect executed exactly once.** They protect progress and state **only within the checkpoint protocol's scope**. Writes to a database, payment API, object store, or email provider can commit independently of checkpoints. After a crash, replays can create **duplicate records**; if checkpoints advance too early, a side effect can be **lost**.

An "exactly-once" claim makes sense only when stating **which effects, which logical identities, which systems share transactions, which failure/replay assumptions hold, and how long idempotency persists**.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish delivery, state-processing, source-checkpoint, and external-effect guarantees.
2. Describe both failure windows when checkpoints happen before or after side effects.
3. Distinguish at-most-once, at-least-once, **scoped** exactly-once, and effectively-once.
4. Design business effect IDs, idempotency ledgers, and payload conflict checks.
5. Apply shared transactions, unique constraints, outbox/inbox, or transactional sinks when appropriate.
6. Explain why outboxes, 2PC, checkpoints, and retries **each carry distinct limits**.
7. Handle crashes, ambiguous commit timeouts, worker rebalances, duplicates, replays, and dedup TTLs.
8. Write illustrative Java 17, compare against SQL transactions, and design a fault-injection matrix.
9. Reconcile exact effect counts in distributed batch/streaming and event-time corrections.

## 2. Separating Source, State, Effect, and Publication

| Layer | What Must Be Saved/Confirmed? | Examples | What Does It Not Automatically Prove? |
| --- | --- | --- | --- |
| **Source progress** | How far the source was processed | Kafka offset, file range, CDC LSN | External sinks committed |
| **Processing state** | State needed to continue computing | `sum`, `count`, `dedupSet`, timers | Email/API/DB effects applied once |
| **Effect progress** | Which side effects committed | Ledger row, charge ID, outbox ID | Source checkpoint persisted in time |
| **Publication progress** | Which result version is visible | Active manifest/report version | All staging files were cleaned |
| **Audit/provenance** | Evidence linking inputs to outputs | Event ID, effect ID, run ID, policy version | Business rules themselves are bug-free |

Example:

~~~text
Kafka partition-2 offset=100
  -> validate / normalize
  -> keyed aggregate
       -> update account balance in database A
       -> call payment API
       -> send receipt email
  -> checkpoint source offset/state
~~~

The DB write, payment call, and email **do not automatically share a single transaction** with the checkpoint.

### 2.1. Terms That Must Not Be Used Interchangeably

- **Sent:** request dispatched.
- **Accepted:** target received or queued it.
- **Committed:** target durably persisted per API/transaction contract.
- **Acknowledged:** worker received confirmation; ACKs can drop even when commits succeed.
- **Checkpointed:** engine saved recoverable progress.
- **Published:** output version became visible downstream/to consumers.
- **Settled:** business transaction finalized in payment-system terms; never inferred from HTTP 200 alone.

A completed `CompletableFuture` or executed `onNext` does not always mean the side effect committed. Always inspect the sink/API contract.

## 3. Both Commit Orderings Have Failure Windows

Suppose logical event `payment-101`, amount **10.00 USD**, sits at source offset 100. Desired outcome: **credit 10.00 exactly once**.

### 3.1. Effect Before Checkpoint: Risk of Duplication

~~~text
t0  Read offset 100, payment-101, amount=10.00
t1  UPDATE account SET balance = balance + 10.00
t2  Database COMMIT succeeds
t3  Worker CRASHES before checkpointing offset=100
t4  Restart from old checkpoint
t5  Re-read offset 100 and UPDATE another 10.00
~~~

Balance rises to **20.00 USD** because replay re-executed a non-idempotent side effect. Kafka/brokers redelivering to prevent message loss behaved properly; the bug sits at the effect–checkpoint boundary.

### 3.2. Checkpoint Before Effect: Risk of Loss

~~~text
t0  Read offset 100, payment-101, amount=10.00
t1  Mark checkpoint/source offset=100 complete
t2  Worker CRASHES before updating database
t3  Restart after offset=100
t4  payment-101 is not replayed under normal progress
~~~

The balance never increases. **Swapping the order of two independent commits cannot eliminate both failure modes** when two systems commit separately.

### 3.3. Short Matrix

| Order | Crash Between Which Steps? | Possible Outcome |
| --- | --- | --- |
| Effect → checkpoint | After effect commit, before checkpoint | Replay creates duplicate effect |
| Checkpoint → effect | After checkpoint, before effect | Lost effect |
| Effect → checkpoint | Before effect commit | Replay must check ambiguous commit status |
| Idempotent effect → checkpoint | After effect commit, before checkpoint | Replay still happens yet duplicate guard blocks re-applying |
| Shared source/state/sink transaction | Protocol supports it and commits | Provides atomicity within **participant scope** |
| DB transaction + outbox | After DB commit, before dispatch | Emit intent survives, yet dispatch may repeat |

Testing only the happy path ("read ok → write ok → checkpoint ok") proves nothing about handling failure windows.

## 4. Guarantee Levels: Define Scope Precisely

| Term | Meaning | Consequence on Failure |
| --- | --- | --- |
| **At-most-once delivery/effect** | Processed at most once per policy | May lose data |
| **At-least-once delivery** | Replays/retries until confirmed | Same event may arrive repeatedly |
| **Exactly-once state** | Each logical input reflects once in engine/checkpoint state | External effects outside protocol may still repeat |
| **Exactly-once effect** | Each business effect applies once under declared identity, scope, and assumptions | Needs transactions or durable guards handling races/timeouts |
| **Effectively-once** | Multiple attempts may occur yet business outcomes match one application | Achieved via idempotency and reconciliation |

### 4.1. One Logical Event Can Have Many Attempts

~~~text
source occurrence   = (topic, partition, offset)
logical event       = (sourceSystem, eventId)
processing attempt  = (runId, workerId, attemptNumber)
business effect     = (effectType, businessOperationId)
result revision     = (windowKey, outputVersion)
~~~

`eventId` identifies the event, whereas `attemptNumber` identifies the try. Using `attemptNumber` as an idempotency key gives every retry a fresh key and destroys duplicate protection.

One event can trigger **multiple valid effects**, such as `POST_LEDGER` and `SEND_RECEIPT`. Deduplication IDs therefore require an **effect scope**, rather than letting one global eventId skip the second effect.

### 4.2. Business Correctness Differs from API Call Count

A charge request might be sent twice while the target API returns the same `chargeId` via an idempotency key; the business charge occurs once. Conversely, an email might send twice even though the ledger wrote one row. "Exactly-once" must state **which side effects are protected**.

## 5. What Do Checkpoints Actually Help With?

Well-designed checkpoints can capture:

- Per-partition/range source progress.
- Operator state: counts/sums, dedup, keyed state, windows, timers.
- In-flight data or barrier alignment per engine semantics.
- Watermarks and restoration metadata when supported.
- Snapshot/run/plan versions for deterministic recovery or handoff after rebalance.

Checkpoints **do not automatically**:

- Force SMTP or payment APIs into a transaction.
- Unsend an already-dispatched email.
- Create unique constraints inside a target DB.
- Determine whether a timed-out request committed.
- Merge two separate DBs into a single transaction.
- Guard against bad key selection, mixed currencies, or correction bugs.
- Prevent idempotency ledgers from expiring before replays.
- Keep report manifests consistent with staged files without a publication protocol.

Some engines **integrate checkpoints with transactional sinks/2PC**, creating strong guarantees within the supported connector scope. This lesson analyzes **standalone checkpoints lacking that coordination**, without denying platforms that offer stronger protocols.

### 5.1. Sink Commit Points Are Boundaries to Prove

If a state snapshot records `sum=10.00` while an external database already credited 10.00 outside any shared protocol, the checkpoint knows nothing about that external credit. On replay, state restores accurately yet side effects can remain wrong.

Distinguish **internally consistent snapshots** from **atomic commits across all side-effect targets**.

## 6. Idempotency: Accepting Replays Without Multiplying Effects

An operation `f` is idempotent when repeating it leaves results unchanged compared to running once:

\[
f(f(x))=f(x).
\]

Examples:

- `balance = balance + 10` is **not idempotent**.
- `SET status='PAID'` can be idempotent for the same revision, yet needs guards so older revisions don't overwrite newer ones.
- `UPSERT(balance=100, version=5)` can be safe if 100 is version 5's exact snapshot and compare-and-set/guards enforce ordering.
- `INSERT ON CONFLICT DO NOTHING` skips duplicate rows when unique keys match, yet **must not swallow payload conflicts**.
- `sendEmail` is not idempotent unless the provider supports idempotency/dedup.

### 6.1. Business-Rooted Idempotency Keys

Illustrative key:

~~~text
effectId = (sourceSystem, eventId, effectType, targetAccount)
~~~

For a payment generating two ledger legs, assign separate stable IDs to `DEBIT` and `CREDIT`. For report corrections, use `(windowKey, correctionId)` or `(windowKey, revision)` per contract.

Avoid keys built from `Instant.now()`, per-attempt `UUID.randomUUID()`, worker IDs, mutable batch indices, or `attemptNumber`. Such keys turn one logical effect into multiple distinct effects on retry.

### 6.2. Exact Duplicates Differ from Conflicts

~~~text
effectId=pay-101, account=A, amount=10.00 -> APPLY
effectId=pay-101, account=A, amount=10.00 -> DUPLICATE
effectId=pay-101, account=A, amount=20.00 -> CONFLICT
~~~

Sound guards persist identity plus verifiable fields or canonical payload fingerprints. Identical IDs with differing amounts/currencies/accounts must be investigated rather than silently ignored as duplicates. Fingerprints need canonical serializers/schema versions and must exclude per-attempt worker timestamps.

### 6.3. Durability and Retention

An in-JVM `HashSet` protects only until the process dies. If two workers process the same event concurrently, both may miss the ID and both apply effects. Production needs unique constraints, conditional inserts, or cross-worker atomic protocols.

If a broker can replay after 7 days while idempotency keys stay for 1 hour, post-TTL replays risk creating new effects. Align retention with **replay/backfill/correction horizons** and compliance rules; financial ledgers often require retaining transaction identities long-term rather than using short caches.

## 7. Java 17: Simulating Crashes and Replays on a Payment

The Java 17 example below deliberately contrasts two models:

1. `UnsafeWorkflow` demonstrates **effect-first** and **checkpoint-first** failures.
2. `SimulatedEffectStore` models an **external store surviving worker recreation**; it validates event IDs and payloads before applying.

**Important:** this is an in-memory simulation. `synchronized` and `HashMap` do not survive JVM crashes, provide cross-JVM transactions, or protect network side effects. In the example, `SimulatedEffectStore` is intentionally **kept alive** across creating a new `Worker` to illustrate expected behavior from a database with transactions and unique constraints.

~~~java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class CheckpointVsEffectExample {

    record Payment(
        String eventId,
        String accountId,
        String currency,
        BigDecimal amount
    ) {}

    static Payment payment(
            String id, String account, String amount) {
        return new Payment(
            id, account, "USD", new BigDecimal(amount));
    }

    static void validate(Payment p) {
        Objects.requireNonNull(p, "payment");
        if (p.eventId() == null
                || p.eventId().isBlank()
                || p.accountId() == null
                || p.accountId().isBlank()
                || !"USD".equals(p.currency())
                || p.amount() == null
                || p.amount().signum() <= 0
                || p.amount().scale() != 2) {
            throw new IllegalArgumentException("Invalid payment");
        }
    }

    static final class UnsafeWorkflow {
        int checkpointedOffset = 99;
        BigDecimal externalBalance = BigDecimal.ZERO;

        void effectFirst(Payment p) {
            validate(p);
            externalBalance =
                externalBalance.add(p.amount());
            // CRASH here: checkpoint stays = 99.
        }

        void checkpointFirst() {
            checkpointedOffset = 100;
            // CRASH here: effect never executed.
        }
    }

    // Simulates a durable store outside the worker,
    // NOT an actual durable database.
    static final class SimulatedEffectStore {
        private final Map<String, Payment> applied =
            new HashMap<>();
        private final Map<String, BigDecimal> balances =
            new HashMap<>();

        synchronized boolean applyOnce(Payment p) {
            validate(p);
            Payment earlier = applied.get(p.eventId());
            if (earlier != null) {
                if (!earlier.equals(p)) {
                    throw new IllegalStateException(
                        "Same eventId, conflicting payload");
                }
                return false; // Exact duplicate.
            }

            balances.merge(
                p.accountId(), p.amount(), BigDecimal::add);
            applied.put(p.eventId(), p);
            return true;
        }

        synchronized BigDecimal balance(String accountId) {
            return balances.getOrDefault(
                accountId, BigDecimal.ZERO);
        }

        synchronized int uniqueCount() {
            return applied.size();
        }
    }

    static final class Worker {
        private final SimulatedEffectStore store;
        private int checkpointedOffset;

        Worker(SimulatedEffectStore store, int offset) {
            this.store = Objects.requireNonNull(store);
            checkpointedOffset = offset;
        }

        void consume(int offset, Payment p, boolean crash) {
            if (offset <= checkpointedOffset) {
                return;
            }

            store.applyOnce(p);

            if (crash) {
                throw new IllegalStateException(
                    "Simulated worker crash after effect");
            }

            checkpointedOffset = offset;
        }

        int checkpoint() {
            return checkpointedOffset;
        }
    }

    public static void main(String[] args) {
        Payment e101 = payment(
            "pay-101", "account-A", "10.00");
        Payment e102 = payment(
            "pay-102", "account-A", "20.00");

        UnsafeWorkflow unsafeEffectFirst =
            new UnsafeWorkflow();
        unsafeEffectFirst.effectFirst(e101);
        unsafeEffectFirst.effectFirst(e101); // replay
        System.out.println(
            unsafeEffectFirst.externalBalance); // 20.00

        UnsafeWorkflow unsafeCheckpointFirst =
            new UnsafeWorkflow();
        unsafeCheckpointFirst.checkpointFirst();
        System.out.println(
            unsafeCheckpointFirst.checkpointedOffset); // 100
        System.out.println(
            unsafeCheckpointFirst.externalBalance); // 0

        // Retain simulated external store across new Worker.
        SimulatedEffectStore store =
            new SimulatedEffectStore();

        Worker firstAttempt = new Worker(store, 99);
        try {
            firstAttempt.consume(100, e101, true);
        } catch (IllegalStateException expected) {
            System.out.println(expected.getMessage());
        }

        // Restore old checkpoint = 99, replay offset 100.
        Worker secondAttempt = new Worker(store, 99);
        secondAttempt.consume(100, e101, false);
        secondAttempt.consume(101, e102, false);

        System.out.println(secondAttempt.checkpoint()); // 101
        System.out.println(
            store.balance("account-A")); // 30.00
        System.out.println(store.uniqueCount()); // 2
    }
}
~~~

### 7.1. Expected Results

- Unsafe effect-first: one 10.00 logical payment added twice, reaching **20.00 USD**.
- Unsafe checkpoint-first: offset marked **100**, yet balance stays **0** because the effect never ran.
- With the `applyOnce` guard in the simulated store, `pay-101` runs twice yet applies once; adding `pay-102` totals **30.00 USD**, unique count=2.
- The final result does not depend on how many times `consume` runs for the same eventId, provided payloads match and the ledger persists.

### 7.2. Why This Code Does Not Prove True Exactly-Once

`synchronized` serializes threads only within **the same instance** inside one JVM. `HashMap` vanishes on process death; if two JVMs use separate maps, both can apply effects. Moreover, a JVM crash between `balances.merge` and `applied.put` provides zero automatic transaction rollback.

Production must replace `SimulatedEffectStore` with **atomic business effects + idempotency ledgers** inside durable databases/state stores, or supported transaction protocols. Workers also need accurate **per-partition** source checkpoints and concurrent-attempt controls.

### 7.3. Stream API Does Not Provide Exactly-Once

~~~java
// Illustrative snippet: payments and gateway are app variables.
payments.stream().forEach(
    p -> gateway.charge(p.eventId(), p.amount()));
~~~

`Stream.forEach` has no checkpoints, transactions, or idempotency. `parallelStream()` makes completion order even less predictable and puts multiple side effects in flight. Pure `map/filter/reduce/groupingBy` steps can replay and recompute; an HTTP charge inside `forEach`, `peek`, collectors, or callbacks does not share that property.

## 8. SQL Transactions: Writing Markers Together with Business Updates

In databases supporting transactions and unique constraints, persist **idempotency markers** alongside **real effects** in one transaction.

PostgreSQL example:

~~~sql
CREATE TABLE applied_effect (
    effect_type TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    account_id TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (effect_type, event_id)
);

CREATE TABLE account_balance (
    account_id TEXT NOT NULL,
    currency CHAR(3) NOT NULL,
    balance NUMERIC(20, 2) NOT NULL DEFAULT 0,
    PRIMARY KEY (account_id, currency)
);
~~~

`payload_sha256` here fingerprints the **business-meaningful canonical payload** (effect, account, currency, amount...), excluding attemptNo or receivedAt that vary across deliveries.

### 8.1. Conditional Transaction Pseudocode

~~~text
BEGIN TRANSACTION

INSERT INTO applied_effect(effectType, eventId, payloadHash, account)
  ON CONFLICT DO NOTHING RETURNING eventId

IF inserted one row:
    INSERT/UPDATE account_balance with +amount
    COMMIT marker AND balance update atomically
ELSE:
    READ existing marker
    IF payload hash/content matches:
        treat as DUPLICATE; DO NOT add money
    ELSE:
        treat as CONFLICT; DO NOT add money
    COMMIT/ROLLBACK according to audit policy

AFTER database commit:
    source progress may be checkpointed
    if crash before checkpoint: replay uses same effectId
~~~

SQL snippet for the **newly inserted marker** branch:

~~~sql
BEGIN;

INSERT INTO applied_effect(
    effect_type, event_id, payload_sha256, account_id
)
VALUES (
    'POST_CREDIT', 'pay-101', :canonical_hash, 'account-A'
)
ON CONFLICT DO NOTHING
RETURNING event_id;

-- ONLY if INSERT created exactly one new row:
INSERT INTO account_balance(account_id, currency, balance)
VALUES ('account-A', 'USD', 10.00)
ON CONFLICT (account_id, currency)
DO UPDATE
SET balance = account_balance.balance + EXCLUDED.balance;

COMMIT;
~~~

**Never execute the UPDATE unconditionally** when the marker INSERT returns no row. Application logic must inspect `RETURNING`, and the conflict branch must verify payloads. Use prepared statements; production also needs isolation/locking, amount/currency validation, tenant scoping, and SQL deadlock retries.

### 8.2. Why Does This Survive Replay?

If the DB transaction committed while Kafka's checkpoint missed saving, replaying with the same `(effectType,eventId)` encounters the existing unique marker. The worker **skips crediting again**. Thus the source can deliver **at-least-once** while balance outcomes remain **effectively-once** under the designed identity and retention.

If marker insertion succeeds yet balance update fails, **the marker must roll back too**; otherwise replay thinks the effect ran even though balances stayed unchanged.

### 8.3. Single-DB Transactions Do Not Span All Systems

A PostgreSQL transaction does not automatically encompass Kafka topics, emails, payment APIs, object stores, or another database. When source progress also lives **inside the same database transaction** as business updates, atomicity spans farther; yet when offsets live on an external broker, checkpoint commits retain their own boundary. Replay and idempotency remain essential.

## 9. Transactional Outbox and Inbox

**Transactional outbox** keeps **business updates + emit intent** in the same database transaction instead of updating the DB and separately sending a broker event in an uncoordinated step.

~~~mermaid
flowchart LR
    A["Input event"] --> B["DB transaction"]
    B --> C["Business state / ledger"]
    B --> D["Outbox row"]
    D --> E["Dispatcher / CDC"]
    E --> F["Broker / HTTP"]
    F --> G["Target inbox/dedup"]
    G --> H["Target business effect"]
~~~

Workflow:

1. In one transaction, write state + outbox row with a stable `outboxId`.
2. Commit DB: **emit intent is now durable**.
3. Dispatcher/CDC reads outbox and dispatches messages.
4. Once the target receives and confirms per contract, mark dispatch progress.
5. The dispatcher may crash after sending and before marking sent.
6. After restart, outbox items resend.
7. The target needs **idempotency/inbox** so duplicate deliveries never create duplicate effects.

### 9.1. Why Is Outbox Alone Not Enough?

Outbox keeps **business state and emit intent** together; it **does not guarantee downstream receives only once**. If an HTTP charge executed while the response dropped, the dispatcher resends.

A target **inbox** typically enforces unique `(source,messageId)` and writes the inbox marker + business effect **in one transaction**, returning duplicate-success if the message returns. If matching IDs carry different payloads, raise a conflict.

### 9.2. Outbox Ordering

If multiple updates target the same order, the outbox needs `orderId`, source revision/sequence, and authoritative commit ordering. Parallel dispatchers can finish out of order; partition by entity or use version guards. Finite timestamp precision does not establish total order when two messages share the same timestamp.

### 9.3. Suggested Tables

~~~sql
CREATE TABLE outbox_message (
    outbox_id TEXT PRIMARY KEY,
    aggregate_id TEXT NOT NULL,
    aggregate_revision BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE inbox_message (
    source_system TEXT NOT NULL,
    message_id TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (source_system, message_id)
);
~~~

`outbox.status` can hold `PENDING/SENT/RETRY`, yet avoid interpreting `SENT` as "target committed the business effect" when the protocol confirms only broker receipt. Store a separate `CONFIRMED_BY_DESTINATION` state when verified.

## 10. Transactional Sinks, 2PC, and Guarantee Scope

Some stream processors coordinate checkpoints with **transactional sinks** or two-phase protocols:

1. **Prepare/pre-commit:** sink prepares a transaction corresponding to a checkpoint.
2. **Commit/abort:** coordinator decides to commit once the checkpoint safely finishes per protocol.

When **every involved participant supports it** and recovery/fencing are sound, this guarantees exactly-once effects **within those participants**.

### 10.1. Practical Prerequisites

- Sinks must offer suitable prepare-commit transactions or proven adapters.
- Coordinator and checkpoint metadata must be durable.
- Transaction timeouts, aborts, retained transactions, and recovery must be handled.
- Old workers must not commit post-rebalance; require fencing/generations.
- Open transaction durations must not violate DB/broker limits or cause excessive locks.
- Never declare external emails/SMS/HTTP calls outside the transaction as exactly-once.

### 10.2. Costs and Limits

2PC adds latency, holds locks/resources while transactions stay open, and complicates coordinator recovery. Many external APIs lack prepare/commit or cannot roll back externally observed effects.

An API having `prepare()` and `commit()` methods does not automatically make a true distributed transaction; you need **protocol guarantees, durable decision logs, participant contracts, and recovery**. In many domains, at-least-once + idempotent sinks + outbox/inbox + reconciliation is more practical.

## 11. Timeouts with Unknown Commit Status: `IN_DOUBT` State

A payment charge may have succeeded at the provider even though the worker missed the ACK:

~~~text
Worker                         Payment API
   | -- charge(operationId=K) --> |
   |                              | commit charge
   | <--- response lost / timeout X
   |
   | Unknown whether charge executed or not.
~~~

**Timeouts prove neither unwritten nor written.** The accurate state is **UNKNOWN/IN_DOUBT** until verified.

### 11.1. Handling Strategy

1. Generate a **stable operationId/idempotencyKey** from business identity; durably save `PENDING` and request fingerprint.
2. Send the request per provider contract.
3. On timeout, query status by `operationId` or transaction reference when supported by the API.
4. If committed and payloads match, mark confirmed.
5. If no effect occurred and the provider guarantees idempotent retries, resend with **the same key** and backoff.
6. If still undetermined, retain `IN_DOUBT`, alert, and run automated/manual reconciliation.
7. Never generate a fresh key on retry for the same logical charge.
8. Never mark "paid" merely because the request was sent.

### 11.2. Provider Idempotency Has Scope and Expiry

A provider may keep idempotency keys for only hours/days or scope them by account/endpoint. Never assume keys last forever; know retry horizons, key scopes, payload-matching rules, and status-query capabilities.

### 11.3. Why Email/SMS Rarely Achieve Absolute Once-Only

After sending an email whose ACK drops, retries can deliver two emails. If the provider offers no idempotency and no lookup by operation ID, **no general mechanism guarantees** distinguishing a succeeded send from a failed one after timeout. Choose at-most-once attempts (possible loss), at-least-once notifications (possible duplicates), or switch to a dedup-capable provider/system. Never promise exactly-once for unverifiable/non-deduplicable side effects.

## 12. Each Side Effect Needs Its Own Strategy

| Side Effect | Suitable Mechanism | What Must Be Verified |
| --- | --- | --- |
| DB balance credit | Idempotency marker + update in same transaction | Unique effect ID, amount/currency, concurrent commits |
| Debit/credit ledger entries | Double-entry + unique business operation/leg IDs | Atomicity across legs and reconciliation |
| Broker event emission | Transactional producer where supported, outbox, or event ID | Downstream dedup, source-to-sink scope |
| HTTP charge | Provider idempotency key + query/reconcile | Scope, retention, ambiguous timeouts |
| Email/SMS | Provider dedup if offered; outbox and explicit delivery policy | Potential external duplicates |
| Search index update | Versioned upsert, external version/sequence | Stale replays do not overwrite newer state |
| Cache update | Invalidate/versioned write | Cache staleness and write races |
| Parquet file write | Unique attempt path + manifest commit | Staging files never treated as published |
| Daily/window reports | Versioned snapshots/upserts/retractions | Never sum snapshot revisions |
| Webhooks | Stable event ID + receiver inbox if controlled | Retries and duplicate receiver effects |
| Creating CRM/ticket records | External idempotent create or lookup by external ID | Never spawn duplicate tickets per operation |

**No single checkpoint protects all rows above equally.** Evaluate every effect by business criticality and target transaction support.

## 13. Source Progress: Offsets, File Cursors, and Concurrent Checkpoints

Production checkpoints store **positions**, yet "highest seen offset" does not mean "every earlier record committed safely."

### 13.1. Per-Partition Kafka Offsets

Kafka tracks offsets within each topic partition:

~~~text
topic=payments
partition 0: offsets 100, 101, 102, ...
partition 1: offsets 200, 201, 202, ...
~~~

There is no global `maxOffset` across topics proving all partitions are safe. Under concurrency inside partition 0:

~~~text
offset 100 -> sink committed
offset 101 -> sink pending
offset 102 -> sink committed
~~~

You cannot commit progress as if **101 finished** just because 102 did. Track the **contiguous committed frontier** per partition and handle gaps from async tasks.

### 13.2. Early Source ACK Right After Enqueueing

An error-prone flow:

~~~text
poll 500 records
 -> put into RAM BlockingQueue
 -> commit Kafka offsets immediately
 -> worker process crashes
~~~

The RAM queue vanishes while the source thinks processing finished. This causes **record loss** that bigger queues or more frequent checkpoints cannot fix.

Tie source commits to **durable sink/error-path outcomes** per contract. If a queue is non-durable, enqueueing never justifies acknowledging the source.

### 13.3. JDBC/File Batches

For input files:

- Persist `inputSnapshotId`, file versions/checksums, and committed record ranges.
- Never checkpoint `lineNumber=10,000` while prior lines still sit unwritten in async sink buffers.
- For CSVs with quoted newlines, byte offsets must align to **record boundaries** without slicing records.
- Files mutating between attempts 1 and 2 invalidate old checkpoints; same-run retries require immutable snapshots.
- If any partition fails, never publish a final manifest missing required parts.

For JDBC cursors, require snapshot isolation or reproducible query bounds when source tables mutate. Re-running a plain cursor across retries does not guarantee identical record sets across differing transactions/snapshots.

### 13.4. CDC Never Uses Event Time as Commit Order

CDC carries `before/after` images, source transaction IDs, LSN/log positions, and business event time. Use **source revision/sequence** to pick the latest state within guaranteed domains, and event/effective time to assign reporting days/windows.

CDC source checkpoints do not protect external side effects if updates reached sinks before the source checkpoint committed; pair with version guards and idempotency.

## 14. Async Side Effects and Speculative Execution

Pipelines often run many HTTP/DB calls concurrently. Calling `future.complete()` or `request(n)` does not automatically make sinks durable.

### 14.1. Race When Checkpoints Overtake Futures

~~~text
t0  Worker receives e1, e2, e3
t1  Dispatches three async DB writes
t2  Future(e3) completes first, future(e2) still running
t3  Worker computes max offset=3 and checkpoints
t4  Worker crashes, e2 uncommitted
~~~

Restoring past offset 3 can lose e2. Confirm **every contiguous position** reached the required state, not merely the largest offset future.

### 14.2. Capping In-Flight Requests

Use bounded queues, semaphores, or `Flow.Subscription.request(n)` demand to throttle downstream pressure; yet **backpressure differs from acknowledgment**:

- Demand permits publishers to send more items.
- Permits allow another executing request.
- Future completion signals API completion per contract.
- Source checkpoints record durable progress.
- Business effect commits may be another step entirely.

When an API times out after committing, releasing a permit and retrying **must** route through idempotency/reconciliation rather than sending a new key.

### 14.3. Speculative/Retry Execution

A slow batch task may re-launch on a second worker. If both attempts write to a fixed output path and trigger side effects directly, two writers collide on the same data.

Require:

- Distinct `logicalPartitionId` and `attemptId`.
- Per-attempt output staging.
- Single winner via commit protocol/manifest.
- Fencing or conditional commits blocking stale attempts.
- Idempotency ledgers for external effects.
- Safe staging cleanup without deleting files consumers still read.

Never use `taskId` or `attemptId` in place of business eventIds when deduplicating external charges.

## 15. Batch Outputs: Staging, Manifests, and Atomic Publication

Batch jobs process finite datasets yet can still double side effects on retries or multi-attempt merges.

### 15.1. Wrong Pattern

~~~text
run-42, partition-1, attempt-1:
  writes report/part-1.csv
  crashes before checkpoint

run-42, partition-1, attempt-2:
  appends to report/part-1.csv
  checkpoint succeeds
~~~

When both attempts append to the same file, records duplicate or corrupt. Attempt 2's checkpoint does not erase attempt 1's partial writes.

### 15.2. Staging and Publish Pattern

~~~text
inputSnapshot=payments-s42
logicalPartition=1
attempt-1 writes staging/run-42/p1/a1/part.csv
attempt-2 writes staging/run-42/p1/a2/part.csv

Commit protocol chooses exactly one valid attempt for p1.

finalManifest(run-42, version=1):
  p0 -> staging/run-42/p0/a1/part.csv
  p1 -> staging/run-42/p1/a2/part.csv
  p2 -> staging/run-42/p2/a1/part.csv

Publish current pointer -> manifest version=1
~~~

Key steps:

1. Write files under unique attempt identities, complete bytes/checksums.
2. Record metadata: `rowCount`, `checksum`, `inputSnapshotId`, `partitionPlanVersion`.
3. Select **one valid output per logical partition**.
4. Publish the manifest only when all required partitions succeed and reconcile.
5. Flip the `current` pointer via an atomic/conditional storage operation, or a dedicated version protocol.
6. Retrying publication of the same version must be idempotent without appending duplicate logical rows.
7. Clean staging asynchronously with retention for recovery.

### 15.3. Renames Are Not Always Atomic

Local filesystems support atomic renames within one namespace, whereas object storage and other connectors differ. Never assume "rename staging folder to final" is an atomic transaction everywhere. Prefer **immutable versioned objects + manifest pointers** and conditional updates with version guards where supported.

### 15.4. Full Snapshots Differ from Deltas

If report v1 totals 100.00 and v2 amends it to 105.00:

- Under **snapshot semantics**, consumers pick v2 and see 105.00.
- Under **delta semantics**, consumers apply `+5.00` under a stable correctionId.

Never sum snapshot 100.00 and snapshot 105.00 to 205.00. Checkpointing "v2 file written" does not automatically tell consumers which version is active.

## 16. Streaming Windows, Late Events, and Correction Side Effects

Internal checkpoints typically recover keyed/window state, yet publishing aggregates to dashboards often requires versioning.

### 16.1. A Late Event After Initial Output

~~~text
window=[10:00,10:05), customer=A, currency=USD
initial result v1: sum=10.00, count=1
late event e2: amount=5.00, eventTime=10:04
corrected v2: sum=15.00, count=2
~~~

If a worker emitted v2 successfully and crashed before checkpointing, it may re-emit v2 on replay. Consumers must recognize `(windowKey,revision=2)` and avoid double-adding the snapshot. For append-only sinks, emit keyed retractions/deltas rather than adding full snapshots.

### 16.2. Out-of-Order Is Not Duplicate

A new late event for an old window **is not a duplicate** merely because its event time precedes the watermark or v1 already emitted. Conversely, replaying the exact same eventId after a failed checkpoint **is a duplicate logical event** despite a later processing timestamp.

Separate two checks:

1. Has this event already applied?
2. May this new event update the window under grace/business policy?

Checkpoints do not generate valid business decisions for late data if `allowedLateness`, `stateTTL`, or output semantics are undefined.

### 16.3. UPDATE/DELETE May Require Retractions

A CDC UPDATE might shift an order from Nov 29 to Nov 30 or from customer A to B. To keep reports accurate:

1. Identify the latest revision by source sequence.
2. Locate the prior `before` contribution.
3. Retract old contributions from old groups/windows.
4. Add `after` to new groups/windows.
5. Emit correction versions for affected groups.
6. Commit entity state + outputs/corrections within supported scope.

Checkpointing offsets right after adding `after` without retracting `before` yields wrong totals due to **business logic bugs**, not crashes.

### 16.4. Window State TTL and Dedup Horizon

Purging aggregate state past watermark cutoffs works for real-time views, yet purging the dedup ledger before source replays expire lets repeated events enter repair paths and double side effects. Size retention for:

- Window state / watermarks / grace.
- Event deduplication.
- Source retention/backfills.
- Correction/outbox ledgers.
- Business report freezes and audits.

Never assume one map's TTL fits all state types.

## 17. Distributed Workers, Rebalances, and Fencing

In multi-worker clusters, **crashes are not the only source of duplicates**. Rebalances or network partitions can leave an old worker unaware it lost ownership.

### 17.1. Stale Writer Scenario

~~~text
t0  worker-A owns key=account-17, revision=7
t1  lease expires; coordinator assigns key to worker-B
t2  worker-B restores checkpoint revision=7
t3  worker-B processes revision=8, writes successfully
t4  previously stalled worker-A writes revision=7
~~~

If the sink allows unconditional updates, worker A can **overwrite newer state** even though both workers' checkpoints looked valid. Enforce **fencing tokens/generations**, revision-based compare-and-set, or write protocols admitting only the active owner.

### 17.2. Fencing and Version Guards Differ from Dedup

- **Dedup:** stops the same logical event from applying more than once.
- **Revision guard:** stops older updates from overwriting newer state.
- **Fencing:** stops old-generation workers from writing after losing ownership.
- **Checkpoint:** saves state/progress for recovery.
- **Transaction:** groups mutations needing atomicity within a store.

Robust systems often need **all five**—they do not substitute for one another. For instance, dedup blocks duplicate events yet does not stop a stale writer carrying a **different event** from overwriting the latest revision.

### 17.3. Unique Scope of `eventId`

Two independent sources can generate identical `eventId`s. If dedup keys only by `eventId`, valid events get dropped. Scope keys like `(tenantId,sourceSystem,eventId,effectType)` per contract. When replaying from Kafka after repartitioning, source position and business event identity remain distinct concepts.

### 17.4. Quorum Replication Does Not Make External APIs Exactly-Once

Replicated state stores prevent state loss across node failures, yet cannot unsend emails or reverse charges already dispatched. Replication helps preserve **evidence** for proper retries only when external effects provide compatible confirmation/idempotency protocols.

## 18. Choosing Guarantees by Side Effect

A real system often uses **multiple mechanisms simultaneously** with clear per-effect contracts.

| Context | Potentially Suitable Design | What Must Be Clarified |
|---|---|---|
| One DB holding state and ledger | Unique effect marker + business mutation in transaction | Isolation, uniqueness, payload conflicts |
| Kafka source → target DB | DB idempotent transactions; checkpoint offsets post-commit | Replay, per-partition offsets, duplicate guards |
| DB → broker | Transactional outbox + dispatcher | Delivery can repeat; downstream needs inbox |
| Broker → broker within transactional connector | Transactional producer/sink, checkpoint integration | Transaction timeouts, fencing, consumer isolation |
| External payment API | Stable idempotency key + query/reconcile | Provider TTL, key scope, ambiguous timeouts |
| Email/SMS | Provider idempotency if available; explicit delivery trade-offs | Duplicate notifications may still happen |
| Batch file output | Immutable attempt staging + versioned manifest | One winner per partition, atomic pointer publication |
| Streaming dashboard | Versioned upsert/retraction/delta with correction IDs | Consumers separate snapshots from deltas |
| CDC updating entities | Source revision guard + old/new compensation | Update ordering and state consistency |
| Multi-service workflows | Sagas + durable steps + compensation | Not atomic rollback across systems |
| Hot-key distributed state | Fencing + snapshot handoff + version guards | Stale writers, replay during resharding |

### 18.1. Sagas Do Not Make Prior Side Effects "Never Happen"

A saga may charge, place an order, then refund when shipping fails. The refund is a **compensating effect**, not an invisible time-reversal: users may still observe both charge and refund, fees, or delays. Sagas achieve **business consistency** across systems without shared transactions, not distributed atomic transactions.

### 18.2. Separate "Once" from "Active Once"

A report may emit v1 and then correction v2. Keeping both versions in audit logs does not mean business totals applied twice. When consumers query **the latest version**, live reporting shows one accurate result. Conversely, if consumers sum all versions, double counting occurs.

In ledgers, a charge can have a valid refund; those are **two distinct business effects**, not duplicates of the charge. Idempotency designs must separate charge IDs from refund IDs.

### 18.3. When Can Exactly-Once Not Be Promised?

If an external API lacks idempotency, lacks status queries, drops responses, and performs irreversible actions (emails, physical alerts...), **no standalone checkpoint algorithm** can guarantee both zero loss and zero duplicates across all crashes and network partitions.

You must **change the target contract**, accept and disclose trade-offs, adopt idempotent providers, or implement business reconciliation. Never hide an unsolved gap under the "exactly-once" label.

## 19. Result Reconciliation and Auditing

Result guarantees demand **evidence and measurement**, not ticking an "exactly-once" checkbox.

### 19.1. Recommended Metrics

| Metric | Meaning |
|---|---|
| `source_occurrences_total` | Occurrences read from source |
| `source_replays_total` | Detected replays |
| `logical_events_unique_total` | Distinct logical event IDs |
| `effects_applied_total` | New effects committed |
| `effects_duplicate_suppressed_total` | Replays blocked by idempotency guards |
| `effects_conflict_total` | Matching IDs with mismatched payloads |
| `effects_in_doubt_total` | Requests with uncertain commit status |
| `outbox_pending_total` | Emit intents unconfirmed by dispatcher |
| `inbox_duplicates_total` | Duplicate messages received at destination |
| `checkpoint_age_seconds` | Age of durable checkpoints |
| `uncommitted_source_records` | Records behind source commit frontier |
| `stale_writer_rejections_total` | Stale workers rejected by fencing |
| `report_version_conflicts_total` | Two outputs sharing version with differing content |
| `reconciliation_amount_delta` | Gap against authoritative ledger |
| `repair_backlog` | Operations awaiting reconciliation/repair |

Source **attempt** metrics differ from unique business-event metrics. Receiving an event 3 times increments `source_occurrences_total` by 3 while `effects_applied_total` rises by 1.

Never put raw eventIds, accountIds, or PII into high-cardinality metric labels; use access-controlled audit stores for detailed investigations.

### 19.2. One-Effect-Per-Logical-Operation Invariant

Given valid logical operations where every resolved operation falls into exactly one of **COMMITTED**, **REJECTED per policy**, or **PENDING/IN_DOUBT**:

\[
N_{\mathrm{validLogical}}
= N_{\mathrm{committedUnique}}
+ N_{\mathrm{rejectedUnique}}
+ N_{\mathrm{pendingUnique}}.
\]

This holds only if buckets are **mutually exclusive** on identical snapshots/scopes. When one operation requires multiple mandatory effects, reconcile **each effect type separately**.

For USD credits where each payment is positive with no refunds/corrections in the sample:

\[
\sum_{\mathrm{validPaymentsUnique}} amount
= \sum_{\mathrm{creditsCommittedUnique}} amount
+ \sum_{\mathrm{unresolvedPaymentsUnique}} amount.
\]

If reports exclude invalid/rejected events, state clearly which subset was excluded. Never sum USD and EUR into one total without defined FX rates and snapshots.

### 19.3. Reconcile Identities and Money, Not Aggregates Alone

Suppose `pay-101=10.00` is added twice while `pay-102=10.00` is lost. Total money still matches the source even though per-account/event-ID outcomes are wrong. Reconcile:

- Committed `businessOperationId` sets.
- Payload hashes and accounts/currencies/amounts.
- Ledger leg counts per operation.
- Source positions + checkpoint boundaries.
- Output revisions/manifests and recovery states.
- Amounts/counts by account/currency/window or accounting period.
- Repair/reconciliation outcomes and delta reasons.

### 19.4. Sample Audit Record

~~~json
{
  "sourceSystem": "payments",
  "sourcePartition": "topic-payments-2",
  "sourceOffset": 100,
  "eventId": "pay-101",
  "effectType": "POST_CREDIT",
  "effectId": "payments:pay-101:POST_CREDIT",
  "payloadFingerprint": "sha256-of-canonical-fields",
  "decision": "DUPLICATE_SUPPRESSED",
  "originalEffectRef": "ledger-000101",
  "workerGeneration": 12,
  "checkpointRef": "checkpoint-42",
  "policyVersion": "effect-policy-v3"
}
~~~

The JSON uses an illustrative fingerprint placeholder rather than a real SHA-256; production requires exact hashing, key scopes, canonical fields, and retention. Avoid storing raw payloads/PII in audits without security policies.

## 20. Checkpoint and Side-Effects Test Matrix

Execute these scenarios via fault injection or durable simulations as environments allow. Checking "task returned no error" is **insufficient**; reconcile state/source/sink and final effects.

| Test | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Effect commits before checkpoint, worker crashes | Replays without doubling effects under idempotency |
| T02 | Checkpoint before effect, worker crashes | Exposes loss risk; production disallows early ACKs |
| T03 | Effect transaction rolls back | Marker rolls back too; replay applies cleanly |
| T04 | Marker commits without balance update | Sound transaction design forbids this state |
| T05 | DB commit succeeds, ACK drops | Reconcile/retry same effectId without re-adding |
| T06 | Source replays offset already in markers | DUPLICATE_SUPPRESSED |
| T07 | Source replays newer offset lacking marker | Applies once |
| T08 | Same event ID, identical payload | Effect not applied twice |
| T09 | Same event ID, different amount | CONFLICT, never silently swallowed |
| T10 | Same event ID, different account | CONFLICT per scope |
| T11 | Two workers process same effectId concurrently | Unique constraint/transaction picks one winner |
| T12 | Dedup ledger lives in RAM and JVM dies | Test catches lack of durability |
| T13 | Dedup TTL shorter than replay horizon | Test catches post-expiry duplicate risk |
| T14 | EventId reused by two distinct sources | Scoped keys avoid false suppression |
| T15 | Retry generates new UUID each time | Test catches broken idempotency |
| T16 | Event triggers two distinct effect types | Both valid types apply once each |
| T17 | Event has debit/credit legs | Neither drops nor doubles a single leg |
| T18 | DB transaction deadlock and retry | Retry same ID ensures once-only effect |
| T19 | Kafka offset 102 done, offset 101 pending | Never commits past contiguous safe frontier |
| T20 | RAM queue accepts record then ACKs source | Test catches crash-induced data loss |
| T21 | Multiple source partitions | Independent per-partition offsets/checkpoints |
| T22 | Rebalance leaves old worker writing | Fencing blocks stale generation |
| T23 | Older revision arrives after newer one | Version guard blocks state regression |
| T24 | Checkpoint restores state while sink committed | Does not replay non-idempotent effects |
| T25 | Outbox transaction commits, dispatcher crashes | Emit intent survives durably |
| T26 | Dispatcher sends then crashes before sent marker | Message may repeat; inbox stays idempotent |
| T27 | Inbox marker commits without business effect | Sound transactions forbid this state |
| T28 | Outbox same ID, different payload | Conflict, never silently ignored |
| T29 | HTTP charge times out after provider commit | Query by key, never charge twice |
| T30 | Provider key expires before retry | Clear risk policy/reconciliation |
| T31 | API lacks idempotency/status lookup | Do not promise exactly-once; IN_DOUBT |
| T32 | Email sends successfully, ACK drops | Evaluate duplicate/loss trade-off |
| T33 | Report partition attempt 1 fails, attempt 2 succeeds | Final manifest picks single attempt |
| T34 | Two outputs for same logical partition/version differ in checksum | OUTPUT_CONFLICT |
| T35 | Active report pointer publish fails | Old manifest remains valid; publish retry safe |
| T36 | Appending full reports v1 and v2 | Consumers never sum both snapshots |
| T37 | New late event reaches old window | Valid correction, not mistaken for duplicate |
| T38 | Replaying already-corrected late event | Never emits or applies correction twice |
| T39 | CDC UPDATE moves group/window | Retracts old, applies new with right revision |
| T40 | DELETE after snapshot/report published | Correction/repair per business policy |
| T41 | Parallel stream side effect throws mid-way | Requires retries/idempotency; never infer from stream completion |
| T42 | Higher-offset async future finishes before lower offset | Never checkpoints past hole |
| T43 | Sink rate limit + retry storm | Bounded inflight/backoff without multiplying effects |
| T44 | Worker crashes mid-reshard | Restores state/source progress and fencing |
| T45 | Source snapshot mutates across batch attempts | Never pairs old checkpoint with new input |
| T46 | Partial aggregate merged twice | Partial ID/version blocks double count |
| T47 | Cross-currency payments | Reconciled per currency, never mixed |
| T48 | Same grand total despite missing + duplicate IDs | Identity reconciliation catches bug |
| T49 | Payment source invalid timestamp | Quarantined without losing other valid effects |
| T50 | Sink lacks durable transactions | Explicit limit disclosure and clear repair path |

### 20.1. Inject Faults Right Between Commit Boundaries

For any multi-step effect:

~~~text
1. Read source
2. Parse/validate
3. Persist intent/ledger
4. Dispatch effect
5. Effect commits
6. Receive ACK
7. Commit transaction/mark success
8. Commit source checkpoint
9. Publish output version
~~~

Crash **after every step**, then restart against the same input snapshot. The system must distinguish committed, uncommitted, and unknown side effects. Good outcomes guarantee:

- Zero loss of logical events accepted per business contract.
- Zero duplicate externally visible effects on protected targets.
- Zero overwrites of newer revisions by stale writers.
- Pending/IN_DOUBT entries have clear owners/SLAs and are never counted completed.
- Final output snapshots reconcile with authoritative sources.

### 20.2. Replays Test Both Progress and Data

A test generating 3 attempts for one event and asserting `effects_applied=1` must still verify **exact account, amount, currency, and source position**. Overly broad idempotency keys can wrongly drop **a distinct event** and still report `effects_applied=1` when 2 was expected.

## 21. Capstone Exercise: Payments, CDC, and Real-Time Reporting

A commerce system runs:

~~~text
Kafka payments + Orders CDC + CSV backfill
    -> validate / normalize
    -> dedup by (sourceSystem,eventId)
    -> update PostgreSQL ledger
    -> aggregate by customer/currency/businessDate
    -> publish dashboard revisions
    -> outbox receipt event
    -> email provider
~~~

Assumptions:

- Each payment has a stable business ID and amount/currency.
- Payment Kafka has multiple partitions; source offsets are replayable.
- Workers can crash after PostgreSQL commits yet before checkpointing.
- CDC UPDATE can change `customerId`, `occurredAt`, or order status.
- The dashboard supports upserts by window key/revision.
- The email provider might lack idempotency keys or shared transactions.
- Batch backfills use immutable source snapshots and partition manifests.
- Workers can scale from 4 to 8, triggering key-group rebalances.

**Design tasks:**

1. Define source occurrence ID, logical eventId, effectId, attemptId, runId, and outputVersion.
2. Diagram both failure windows for a 10.00 USD payment and explain duplication vs. loss.
3. Choose transaction schemas for idempotency markers alongside ledger balances/entries.
4. Describe handling two workers concurrently writing the same effectId, including content conflicts.
5. Position source checkpoints post-effect-commit or design equivalent recovery.
6. Diagram outbox/inbox for receipt events, separating `PENDING`, `SENT`, and `CONFIRMED`.
7. When the email provider lacks idempotency, state scope limits and retry policies.
8. On ambiguous payment API timeouts, define `IN_DOUBT` and lookup logic to prevent double charges.
9. Design per-partition Kafka offset checkpoints when async tasks finish out of order.
10. For a CDC UPDATE moving an order from an old date to a new date, specify retract/apply logic.
11. Design dashboard output revisions so snapshots are never summed repeatedly.
12. Assemble final batch manifests from staged multi-attempt outputs.
13. Design owner generations/fencing across resharding or rebalancing.
14. Set dedup/outbox ledger retention aligned with replay and correction horizons.
15. Specify dashboard metrics and audits reconciling identities, amounts, and pending effects.
16. Inject crashes after every commit step and reconcile final reports on the same source snapshot.

### 21.1. Extended Java Exercises

Starting from `CheckpointVsEffectExample`:

- Add `effectType` to `SimulatedEffectStore`'s key.
- Test same eventId with differing amount and verify `CONFLICT`.
- Test same eventId with two valid effect types.
- Simulate 3 attempts for e101 and verify balance stays 10.00.
- Add a per-partition checkpoint map; forbid committing offset 102 while 101 is incomplete.
- Add account state `version` and conditional updates.
- Extract an `EffectStore` interface and swap the in-memory mock for a transactional database design.
- Simulate "commit succeeded yet ACK lost" and retry with the same idempotency key.
- Add an outbox message model, dispatcher replay, and inbox duplicate guard.
- Reconcile effect counts and amounts after scaling worker counts.

**Hint:** favor the safe flow **at-least-once delivery → idempotent transactional effects → source checkpoints**, pairing outbox/inbox for secondary events and reconciliation for ambiguous operations. Never try to force non-supporting external APIs into checkpoint transactions.

## 22. Checklist Before Claiming a Side Effect Is "Exactly-Once"

- [ ] Stated clearly **which effects** are guaranteed, their scope, and failure conditions.
- [ ] Separated source progress, processing state, sink commits, ACKs, and publication.
- [ ] Proven no lost effects if crashing post-checkpoint pre-external-write.
- [ ] Proven no doubled effects if crashing post-external-commit pre-checkpoint.
- [ ] Every business effect has a stable ID independent of attempts or runtime timestamps.
- [ ] Unique/dedup scopes match source, tenant, event, and effect type.
- [ ] Same key with differing payload triggers conflicts, never silent drops.
- [ ] Idempotency ledgers are durable and atomic with business updates where required.
- [ ] Dedup retention aligns with replay, backfill, and correction horizons.
- [ ] Source offsets/checkpoints advance along per-partition contiguous frontiers.
- [ ] In-flight async tasks and timeouts are never treated as durable effects before confirmation.
- [ ] Sink retries enforce backoff, idempotency, and clear `IN_DOUBT` handling.
- [ ] If using outboxes, post-send pre-mark crashes are handled.
- [ ] If using inboxes, markers and business effects share one transaction.
- [ ] If using 2PC/transactional sinks, participants, timeouts, fencing, and recovery are verified.
- [ ] External APIs/emails lacking protocol support have explicitly documented limits.
- [ ] Batch outputs use immutable staging and versioned manifests; never merge duplicate attempts.
- [ ] Streaming corrections use output revisions or uniquely identified deltas/retractions.
- [ ] CDC UPDATE/DELETE handles before/after and revisions rather than pure inserts.
- [ ] On rebalance, stale writers are blocked via fencing or conditional version guards.
- [ ] Metrics track duplicates, conflicts, pending/in-doubt items, outbox lag, and checkpoint age.
- [ ] Reconciliation verifies event IDs, ledger lines, amounts/currencies, and output versions, not just grand totals.
- [ ] Crashes have been fault-injected across all commit boundaries.
- [ ] Repair/compensation procedures, owners, SLAs, and audits exist for unconfirmed effects.
- [ ] Documentation separates **verified technical guarantees** from **desired business goals**.

**Conclusion:** Checkpoints let DATA_PROCESSING systems **recover progress and state**, yet never automatically merge writes across databases, brokers, files, HTTP APIs, or email into a single transaction. Writing effects before checkpoints risks **replay duplication**; checkpointing before effects risks **losing side effects**. Applying a business effect once within a provable scope demands **stable logical identities, durable idempotency, transactions/unique constraints or suitable commit protocols, ambiguous-timeout handling, fencing, versioned outputs, and reconciliation**. Java Collections/Stream API, batch, streaming, and distributed processing share these principles, yet every source and sink requires its own **explicit guarantee contract**, not merely a passing checkpoint.
