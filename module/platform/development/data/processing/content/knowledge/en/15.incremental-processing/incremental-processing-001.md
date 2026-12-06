# Full Recomputation vs. Incremental Updates from Changed Data

> **Chapter:** Incremental Processing  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation, combining Java Collections and the Stream API. Learners distinguish between batch, streaming, and distributed processing while addressing state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Explain **full recomputation** and **incremental processing** using a dataset with inserted, updated, and deleted records.
2. Distinguish between **current snapshot**, **change log (CDC)**, **delta**, **watermark/cursor**, and **materialized state**.
3. Determine when only **newly arrived data** needs to be processed, and when you must **retract the old contribution and then apply the new contribution**.
4. Use Java 17 and the Collections/Stream API to compute aggregate results using **both approaches**, verifying them with invariants and reconciliation.
5. Design **snapshot initialization + change reading**, checkpoints, deduplication, replay, idempotent output, and consistent data version boundaries.
6. Evaluate costs based on input size, change rate, key count, join/group-by complexity, memory, I/O, and retained state.
7. Handle updates/deletes, late-arriving data, rule changes, replication lag, insufficient CDC information, and reference changes in batch, micro-batch, streaming, or distributed systems.

## 2. Problem: Updating a Payment Report When Only Part of the Data Changes

Suppose a report requires the total **captured amount** by **(account, transaction minute in UTC)**. The input is the current state of confirmed payments; **each `paymentId` has at most one valid version** at each snapshot.

**Snapshot S1 — before changes:**

| paymentId | accountId | eventTime (UTC) | amountVnd |
| --- | --- | --- | ---: |
| P1 | A | 2026-11-29T10:00:05Z | 100000 |
| P2 | A | 2026-11-29T10:00:40Z | 50000 |
| P3 | B | 2026-11-29T10:01:10Z | 70000 |
| P4 | A | 2026-11-29T10:01:30Z | 30000 |

From S1, we compute:

| Group key (accountId, minuteStartUtc) | Payment count | Total VND |
| --- | ---: | ---: |
| (A, 10:00) | 2 | 150000 |
| (A, 10:01) | 1 | 30000 |
| (B, 10:01) | 1 | 70000 |
| **Overall** | **4** | **250000** |

Then three ordered changes with clear identifiers occur:

| changeId | Operation | Old state | New state | Impact |
| --- | --- | --- | --- | --- |
| C1 | UPDATE P2 | A/10:00, 50000 | A/10:00, 80000 | +30000 VND in group A/10:00 |
| C2 | DELETE P3 | B/10:01, 70000 | Removed | −70000 VND in group B/10:01 |
| C3 | INSERT P5 | None | B/10:01, 60000 | +60000 VND in group B/10:01 |

**Snapshot S2 — after changes:**

| paymentId | accountId | eventTime (UTC) | amountVnd |
| --- | --- | --- | ---: |
| P1 | A | 2026-11-29T10:00:05Z | 100000 |
| P2 | A | 2026-11-29T10:00:40Z | 80000 |
| P4 | A | 2026-11-29T10:01:30Z | 30000 |
| P5 | B | 2026-11-29T10:01:45Z | 60000 |

The correct result at S2:

| Group key | Payment count | Total VND |
| --- | ---: | ---: |
| (A, 10:00) | 2 | 180000 |
| (A, 10:01) | 1 | 30000 |
| (B, 10:01) | 1 | 60000 |
| **Overall** | **4** | **270000** |

There are **two approaches** to produce the S2 report:

- **Full recomputation:** read all four rows of S2 and recompute the groups from scratch.
- **Incremental update:** start from the S1 aggregation, apply only the three changes C1–C3, without rescanning unchanged records P1 and P4.

Illustrative monetary reconciliation:

\[
250000 + (80000-50000) - 70000 + 60000 = 270000\ \text{VND}.
\]

**Key point:** S1 and S2 both have four payments, but they are **not the same set of records**. Comparing row counts alone does not detect that P3 was deleted and P5 was added. You must reconcile **business keys, versions, states, and values**.

## 3. Full Recomputation

### 3.1. Mechanism

A full recomputation run:

1. Pins the **source snapshot S2** (or the dataset within the report scope).
2. Validates the schema, required fields, types, currency units, event time, and keys.
3. Deduplicates/selects valid revisions to obtain **one current state per `paymentId`**.
4. Constructs the `(accountId, minuteStartUtc)` key, groups by it, and computes `count` and `sumVnd`.
5. Checks counts/totals and writes the **S2 result** via version replacement or safe upsert.
6. Writes a manifest containing the snapshot ID, contract/rule version, reconciliation results, and publication timestamp.

~~~mermaid
flowchart LR
    S["Pinned snapshot S2"] --> V["Validate + normalize"]
    V --> D["Select current state / dedup"]
    D --> G["Group-by and recompute all"]
    G --> Q["Reconcile"]
    Q --> P["Publish output v2"]
~~~

### 3.2. Advantages

- **Semantics are usually easier to verify:** given the same snapshot and contract, full recomputation yields a single deterministic result table.
- **Self-healing when old state is lost or corrupted:** no need to trust totals saved from previous runs.
- **Easy to apply when algorithms are hard to invert:** such as `min`/`max` when an extremum is deleted, median, exact percentiles, or complex logic changes.
- **Suitable when nearly the entire dataset changes:** the cost of maintaining/transferring deltas may be no lower than rescanning.
- **Well-suited for periodic reconciliation** with incremental pipelines and for backfilling after logic changes.

### 3.3. Limitations and Common Misconceptions

- I/O and CPU costs typically scale with the **scope of data being computed**, even if only a single record changed.
- Sorting, joining, and grouping over billions of rows may require shuffling, spilling, or long publication times.
- A **consistent** source snapshot must be used; if data is updated mid-scan and the source does not support snapshot isolation, full recomputation can still be wrong.
- Re-running does not automatically guarantee no duplicate writes. If the sink **appends** new results alongside the old summary table, consumers might sum both versions.
- "Full" means **recomputing the entire selected scope**, not necessarily reading all data since the beginning of the system. You can recompute just **one day**, **one partition**, or **a set of affected groups** if dependencies are accurately identified.

A full recomputation is easy to reproduce when you have **immutable snapshots + deterministic rules + atomic publish**. Missing any of these elements, a rerun can produce unintended results.

## 4. Incremental Processing

### 4.1. Mechanism

Incremental processing stores **intermediate results/state computed up to a checkpoint**, then processes only the changes that appear **after that checkpoint**:

~~~text
State/Summary at S1:
  A@10:00 = (count=2, sum=150000)
  A@10:01 = (count=1, sum=30000)
  B@10:01 = (count=1, sum=70000)

Apply C1: retract old P2 (-50000), add new P2 (+80000)
Apply C2: retract old P3 (-70000)
Apply C3: add P5 (+60000)

State/Summary at S2:
  A@10:00 = (count=2, sum=180000)
  A@10:01 = (count=1, sum=30000)
  B@10:01 = (count=1, sum=60000)
~~~

This can be expressed generally with an aggregation function \(F\):

\[
R_2 = F(S_2), \quad
R_1 = F(S_1), \quad
R_2 = \operatorname{applyDelta}(R_1,\Delta_{1\to2}).
\]

The last equality holds only if **deltas are complete, properly ordered/versioned, and the application rules match the operation F**.

### 4.2. Deltas Are Not Just "New Rows"

A change can be:

| Kind | Meaning | Impact on state |
| --- | --- | --- |
| **INSERT** | A new entity appears | Add contribution |
| **UPDATE** | Values of an existing entity change | Retract old contribution and add new contribution, or apply a well-defined delta |
| **DELETE** | Entity is deleted/removed from the active set | Retract old contribution |
| **MOVE BETWEEN GROUPS** | Grouping fields (account/time/tenant) change | Decrement old group, increment new group |
| **REPLAY/DUPLICATE** | The same change is redelivered | Produce no additional effect |
| **LATE CORRECTION** | Correcting an old period/window | Update/retract/backfill per retention and contract |
| **REFERENCE CHANGE** | Dimension/rule changes | Can affect many facts even if the facts themselves did not change |

An algorithm that only knows `sum += newAmount` works for deduplicated **append-only** data, but is **wrong** for replacement-style UPDATEs or DELETEs.

### 4.3. Retracting Old Contributions Requires Knowing the "Before" State

For UPDATE P2 from 50000 to 80000:

~~~text
Wrong (if newAmount is a replacement state):
    currentSum += 80000

Right:
    currentSum -= 50000
    currentSum += 80000
~~~

To do this correctly, you can use:

- CDC **before image** and **after image**.
- A state store keyed by `paymentId` storing the currently applied value.
- Deltas representing **change in amount** from a source with a clear contract, never confused with absolute values.
- Recomputing the **affected groups/partitions** if no reliable before image is available.

If an UPDATE changes `accountId` or the business minute, you must retract from the **old group key** and add to the **new group key**. Storing only per-group totals without knowing each payment's old contribution can make edits/deletes impossible to apply accurately.

### 4.4. Changes Must Not Be Applied Twice

In an at-least-once system, C1 may be redelivered after a network error. If C1 was already applied once, re-applying "−50000 +80000" increases the total by another 30000 and corrupts the report.

You need:

- **Durable change ID/sequence/offset** to detect replays.
- **Precondition:** does the before image match the current state?
- **Version ordering rules** on the same business key.
- **A commit mechanism** that coordinates change progress, state, and output consistently.
- **Conflict handling** when the same change ID carries different content.

"Seeing the same ID again" might be a retry, or it might be a source emitting **two operations with the same ID violating the contract**. Do not ignore conflicts by merely checking `Set.contains(id)` if source reliability is not guaranteed.

## 5. Comparing the Two Approaches

| Criterion | Full Recomputation | Incremental Updates |
| --- | --- | --- |
| **Input** | Current snapshot of the entire selected scope | Changes since a saved checkpoint + prior state |
| **Computation scope** | Every record in scope | Changes and their affected dependent results |
| **Long-term state** | May only need source snapshots and published outputs | Must maintain state/offsets/versions to continue |
| **UPDATE/DELETE** | Automatically reflected in the new snapshot | Must retract old values or recompute affected subsets |
| **Verification simplicity** | Usually easier to explain | Must verify delta chains, ordering, replays, drift |
| **Time to fresh results** | Depends on full-scope scan/compute cost | Can be low when deltas are small and state is ready |
| **Read cost** | Usually scales with N | Usually scales with change count, though state/lookups have cost |
| **Initial startup** | Read new snapshot | Usually requires bootstrapping from a prior snapshot |
| **Recovery from corrupt state** | Recompute from pinned source | Restore checkpoint + replay or fallback to full |
| **Business logic changes** | Recompute under new logic | May require migration/replay/backfill |
| **Sources lacking full CDC** | Can still use snapshots | Difficult to guarantee no lost UPDATEs/DELETEs |
| **Suitable use cases** | Backfills, audits, small data marts, re-closing | Continuous dashboards, CDC, materializing large results |

**Neither option wins universally.** The decision depends on scope size N, delta size, SLA requirements, change log availability, state/I/O costs, update frequency, aggregation invertibility, and verifiability.

A practical approach is often **hybrid**: run full recomputation initially and periodically for reconciliation; between those checkpoints use incremental processing, while **recomputing affected partitions/keys** when encountering hard-to-update operations.

## 6. Conditions for Correct Incremental Processing

### 6.1. The Change Source Must Be Complete

There are several ways to detect deltas:

| Change source | Data provided | Points to verify |
| --- | --- | --- |
| **CDC transaction log** | INSERT/UPDATE/DELETE with offset/sequence | Consistent cut, per-key ordering, before/after, tombstone |
| **Append-only event log** | Newly occurred events | Are there compensating/reversal events, edits/corrections? |
| **Table with `updated_at`** | Recently updated records | Does it reflect hard deletes? Does timestamp have enough resolution? |
| **Snapshot diff** | Differences between two pinned snapshots | Must compare by key/version; cost of reading snapshots |
| **File manifest/inventory** | Added or modified files/partitions | Are modified contents or deleted files detected? |
| **Application outbox** | Change events emitted by the application | Is it transactionally bound with the source DB? |

**Filtering solely by `updated_at > lastSeen` can miss changes**: multiple rows sharing the same timestamp, deleted rows disappearing from the current table, clock adjustments, or transactions committing later with an older timestamp. With a time-based cursor, you usually need a **composite key `(updated_at, id)`**, an overlapping read window with deduplication, and separate DELETE handling; these strategies still depend on specific source guarantees.

**Event-time watermarks** and **CDC cursors** are not the same: watermarks serve late-data/window handling in business time; CDC offsets/sequences mark the boundary of **committed changes** read. Using a watermark in place of a CDC offset can drop late updates or historical corrections.

### 6.2. Snapshot + Change Log Need a Consistent Boundary

A conceptually safe bootstrap model:

~~~mermaid
flowchart LR
    C["Select consistent cut C"] --> S["Read snapshot S at C"]
    C --> L["Read CDC after C in order"]
    S --> I["Compute initial state"]
    I --> D["Apply CDC deltas after C"]
    L --> D
    D --> V["Verify progress + state"]
    V --> O["Write/publish output"]
~~~

If the snapshot captures changes up to offset C, the changelog must start **after C**, or read with overlap and deduplicate by commit/transaction ID if the connector specifies so. You must neither **leave a gap between snapshot and log** nor apply a change already included in the snapshot a second time.

Incorrect example:

~~~text
Snapshot reflects data up to 10:00
CDC starts reading from 10:05
=> Changes committed between 10:00–10:05 are lost.
~~~

A snapshot can take minutes or hours. "When the file scan started" is not automatically a **consistent cut**. With CDC systems, you must use commit/LSN/offset/official connector snapshot modes to establish the boundary.

### 6.3. Business Keys, Versions, and Ordering

Current state per payment is typically keyed by `paymentId`. CDC for the same key must be applied in **proper version order**:

~~~text
P2 rev1: amount=50000
P2 rev2: amount=80000
P2 rev3: amount=90000
~~~

If `rev3` has already been applied and `rev2` arrives late, rev2 must not overwrite the state backward. On the other hand, if the source emits independent **deltas** where order does not affect the result, merging may differ; follow the source contract.

**Kafka partition offsets** are only ordered within each partition, not globally across multiple partitions. If the same business key moves between partitions, you need versioning/serialization or orchestration to prevent out-of-order application.

### 6.4. Determinism and Reference Access

The same fact snapshot and change log do not guarantee identical results if enrichment queries a **latest** reference table that differs across runs. For incremental joins:

- Pin the reference table version per run/epoch, or use a **temporal/as-of join** with proper history.
- Record **rule, schema, currency/exchange rate, and timezone** versions.
- When a reference changes, identify **which dependent facts** are affected even if the facts themselves did not change.
- Do not leak sensitive source data via change logs, error logs, or unauthorized sinks.

## 7. Java 17: Same Result via Full and Incremental

The following example **runs standalone on Java 17**. It uses `record` for typed records, `Map` for fact and group state, and the Stream API for verification/display.

- **Full:** recompute the summary from the current `Payment` set after applying changes.
- **Incremental:** start from snapshot S1's summary and update only groups affected by C1–C3.
- **Replay:** intentionally resend C1 with the same `changeId` and payload to demonstrate no double-counting **within the running JVM**.
- **Verification:** both summary maps must be equal, and the final row count and total amount must be correct.

### 7.1. Complete Program

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class FullVsIncrementalExample {

    enum Kind { INSERT, UPDATE, DELETE }

    record Payment(
        String paymentId, String accountId,
        Instant eventTime, long amountVnd
    ) {
        Payment {
            if (paymentId == null || paymentId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || eventTime == null || amountVnd <= 0) {
                throw new IllegalArgumentException("Invalid payment");
            }
        }
    }

    record GroupKey(String accountId, Instant minuteStartUtc) {}

    record Summary(long count, long sumVnd) {}

    record Change(
        String changeId, Kind kind,
        Payment before, Payment after
    ) {
        Change {
            if (changeId == null || changeId.isBlank()
                    || kind == null) {
                throw new IllegalArgumentException("Invalid change");
            }

            boolean shapeValid = switch (kind) {
                case INSERT -> before == null && after != null;
                case UPDATE -> before != null && after != null
                    && before.paymentId().equals(after.paymentId());
                case DELETE -> before != null && after == null;
            };
            if (!shapeValid) {
                throw new IllegalArgumentException(
                    "Invalid before/after image: " + changeId
                );
            }
        }
    }

    static GroupKey keyOf(Payment p) {
        return new GroupKey(
            p.accountId(),
            p.eventTime().truncatedTo(ChronoUnit.MINUTES)
        );
    }

    // FULL approach: every record in the current snapshot.
    static Map<GroupKey, Summary> recompute(
        Iterable<Payment> snapshot
    ) {
        Map<GroupKey, Summary> result = new HashMap<>();
        for (Payment p : snapshot) {
            GroupKey key = keyOf(p);
            Summary old = result.getOrDefault(
                key, new Summary(0L, 0L)
            );
            result.put(key, new Summary(
                Math.addExact(old.count(), 1L),
                Math.addExact(old.sumVnd(), p.amountVnd())
            ));
        }
        return result;
    }

    // Compute new state for a key in a staged map.
    // If multiple adjustments hit the same key, read staged first.
    static void stageAdjustment(
        Map<GroupKey, Summary> current,
        Map<GroupKey, Summary> staged,
        Payment payment,
        int sign
    ) {
        GroupKey key = keyOf(payment);
        Summary old = staged.containsKey(key)
            ? staged.get(key)
            : current.getOrDefault(key, new Summary(0L, 0L));

        long nextCount = Math.addExact(old.count(), sign);
        long nextSum = sign == 1
            ? Math.addExact(old.sumVnd(), payment.amountVnd())
            : Math.subtractExact(old.sumVnd(), payment.amountVnd());

        if (nextCount < 0 || nextSum < 0
                || (nextCount == 0 && nextSum != 0)) {
            throw new IllegalStateException(
                "Inconsistent aggregate for " + key
            );
        }
        staged.put(key, new Summary(nextCount, nextSum));
    }

    // One call applies one change sequentially in the JVM.
    // Calculations are staged before mutating state.
    static void applyIncremental(
        Map<String, Payment> facts,
        Map<GroupKey, Summary> totals,
        Map<String, Change> appliedChanges,
        Change change
    ) {
        Change previous = appliedChanges.get(change.changeId());
        if (previous != null) {
            if (!previous.equals(change)) {
                throw new IllegalStateException(
                    "Conflicting changeId: " + change.changeId()
                );
            }
            return; // Same change already applied: do not double-count.
        }

        // Verify fact state before applying.
        switch (change.kind()) {
            case INSERT -> {
                if (facts.containsKey(change.after().paymentId())) {
                    throw new IllegalStateException(
                        "Insert already exists"
                    );
                }
            }
            case UPDATE, DELETE -> {
                Payment current = facts.get(
                    change.before().paymentId()
                );
                if (!Objects.equals(current, change.before())) {
                    throw new IllegalStateException(
                        "Before image mismatch"
                    );
                }
            }
        }

        // Precompute affected groups; UPDATE may move
        // from an old group key to a new group key.
        Map<GroupKey, Summary> staged = new HashMap<>();
        if (change.before() != null) {
            stageAdjustment(totals, staged, change.before(), -1);
        }
        if (change.after() != null) {
            stageAdjustment(totals, staged, change.after(), +1);
        }

        // Simulated commit in a single thread, single JVM.
        // Real systems need durable transactions/checkpoints.
        staged.forEach((key, value) -> {
            if (value.count() == 0) {
                totals.remove(key);
            } else {
                totals.put(key, value);
            }
        });

        switch (change.kind()) {
            case INSERT, UPDATE ->
                facts.put(
                    change.after().paymentId(), change.after()
                );
            case DELETE ->
                facts.remove(change.before().paymentId());
        }
        appliedChanges.put(change.changeId(), change);
    }

    static long total(Map<GroupKey, Summary> groups) {
        return groups.values().stream()
            .mapToLong(Summary::sumVnd)
            .reduce(0L, Math::addExact);
    }

    static String display(Map<GroupKey, Summary> groups) {
        return groups.entrySet().stream()
            .sorted(
                Comparator.comparing(
                    (Map.Entry<GroupKey, Summary> e) ->
                        e.getKey().accountId()
                ).thenComparing(
                    e -> e.getKey().minuteStartUtc()
                )
            )
            .map(e -> e.getKey().accountId()
                + "@" + e.getKey().minuteStartUtc()
                + "=" + e.getValue().count()
                + "/" + e.getValue().sumVnd()
            )
            .collect(Collectors.joining(", "));
    }

    public static void main(String[] args) {
        Payment p1 = new Payment(
            "P1", "A", Instant.parse("2026-11-29T10:00:05Z"),
            100_000L
        );
        Payment p2 = new Payment(
            "P2", "A", Instant.parse("2026-11-29T10:00:40Z"),
            50_000L
        );
        Payment p3 = new Payment(
            "P3", "B", Instant.parse("2026-11-29T10:01:10Z"),
            70_000L
        );
        Payment p4 = new Payment(
            "P4", "A", Instant.parse("2026-11-29T10:01:30Z"),
            30_000L
        );
        Payment p2Updated = new Payment(
            "P2", "A", Instant.parse("2026-11-29T10:00:40Z"),
            80_000L
        );
        Payment p5 = new Payment(
            "P5", "B", Instant.parse("2026-11-29T10:01:45Z"),
            60_000L
        );

        Map<String, Payment> snapshotS1 = Map.of(
            "P1", p1, "P2", p2, "P3", p3, "P4", p4
        );

        List<Change> changes = List.of(
            new Change("C1", Kind.UPDATE, p2, p2Updated),
            new Change("C2", Kind.DELETE, p3, null),
            new Change("C3", Kind.INSERT, null, p5)
        );

        Map<String, Payment> currentFacts =
            new HashMap<>(snapshotS1);

        Map<GroupKey, Summary> incremental =
            recompute(snapshotS1.values());

        Map<String, Change> appliedChanges = new HashMap<>();

        System.out.println(
            "S1 total=" + total(incremental)
        );

        for (Change change : changes) {
            applyIncremental(
                currentFacts, incremental, appliedChanges, change
            );
        }

        // Attempt to replay C1; result must remain unchanged.
        applyIncremental(
            currentFacts, incremental, appliedChanges, changes.get(0)
        );

        // FULL approach: rebuild on current snapshot S2.
        Map<GroupKey, Summary> full =
            recompute(currentFacts.values());

        if (!full.equals(incremental)) {
            throw new AssertionError("Full/incremental mismatch");
        }

        System.out.println(
            "S2 paymentCount=" + currentFacts.size()
        );
        System.out.println(
            "Full total=" + total(full)
        );
        System.out.println(
            "Incremental total=" + total(incremental)
        );
        System.out.println("Groups: " + display(incremental));
        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

Expected output:

~~~text
S1 total=250000
S2 paymentCount=4
Full total=270000
Incremental total=270000
Groups: A@2026-11-29T10:00:00Z=2/180000, A@2026-11-29T10:01:00Z=1/30000, B@2026-11-29T10:01:00Z=1/60000
RECONCILIATION=PASS
~~~

### 7.2. Result Analysis

- **`recompute`** iterates over **every current payment** in the snapshot to build the group map from scratch.
- **`applyIncremental`** touches only the groups of `before` and/or `after` for each change.
- UPDATE P2 shares the same before/after key, so group A/10:00 changes total by **+30000** while count stays unchanged.
- DELETE P3 retracts a payment, temporarily causing group B/10:01 to vanish when count drops to 0; INSERT P5 recreates that group.
- Reapplying **C1** is caught via `changeId` and identical change payload, avoiding double-counting. `appliedChanges` is an **in-memory demo ledger**, not an exactly-once guarantee across crashes.
- `HashMap` has no stable iteration order; `display` sorts by account and minute to produce reproducible output.
- `Math.addExact` and `Math.subtractExact` catch `long` overflow, though values themselves must be validated for domain and currency unit at the source.
- In the demo, snapshot S2 is **simulated by applying C1–C3 to S1**. In real operations, proper reconciliation should use **an independently pinned authoritative source snapshot** to avoid both branches sharing the same logic bug.

### 7.3. Example Limitations and Atomicity

This is a **sequential educational program** and does not simulate durable transactions. Even though summary updates are precomputed in `staged`, updating `totals`, `facts`, and `appliedChanges` across multiple maps is **not an atomic transaction across crashes or multiple threads**. Do not use this structure as-is for multi-threaded consumers or systems requiring end-to-end exactness guarantees.

In production, "apply C1 + update state + mark offset/change processed + write output" must recover **consistently** using a state store/checkpoint/transaction and an idempotent sink. If an UPDATE fails between two writes and the process dies, it must **replay or rollback** to a confirmed boundary.

The program also assumes:

- A `paymentId` is never reused for another entity.
- The change log has reliable `before/after` images and no missing changes.
- Changes on the same payment are properly ordered.
- Every record in the example has a positive VND amount; refunds, chargebacks, or other payment statuses need separate rules.
- No reference joins or rule changes affect payments absent from CDC.
- `Payment` records in both approaches share the same schema and normalized values.

## 8. SQL: Full Recompute vs. Incremental Merge

### 8.1. Snapshot-Based Full Recomputation

Illustrative SQL example; truncation syntax depends on the database:

~~~sql
SELECT
    account_id,
    date_trunc('minute', event_time) AS minute_start_utc,
    COUNT(*) AS payment_count,
    SUM(amount_vnd) AS total_vnd
FROM payments_snapshot_s2
WHERE status = 'CAPTURED'
  AND currency = 'VND'
GROUP BY account_id, date_trunc('minute', event_time);
~~~

The contract must confirm that `event_time` is a timezone-aware timestamp and grouped in **UTC**. In other DBs, `date_trunc` syntax or timezone application may differ; do not assume a successful query means UTC grouping is right.

Full output can be written to a **staging table**, reconciled, and then published by **snapshot/output version**. Using `INSERT INTO` into an unpartitioned/unversioned report table can duplicate results upon rerun.

### 8.2. Delta Table with Old/New Contributions

For the three illustrative changes, **signed** contributions can be represented as:

| changeId | groupKey | deltaCount | deltaAmountVnd |
| --- | --- | ---: | ---: |
| C1 | (A, 10:00) | −1 | −50000 |
| C1 | (A, 10:00) | +1 | +80000 |
| C2 | (B, 10:01) | −1 | −70000 |
| C3 | (B, 10:01) | +1 | +60000 |

Before writing state, you can **combine contributions by key**:

~~~text
A@10:00 -> deltaCount=0,  deltaAmount=+30000
B@10:01 -> deltaCount=0,  deltaAmount=-10000
~~~

The result remains 4 payments with total increased by 20000 VND. However, if you want to analyze **INSERT/DELETE operation counts** or temporary group states, do not equate an aggregated delta with raw change event counts; they are different granularities.

### 8.3. `MERGE`/Upsert Is a Write Mechanism, Not a Delta Generator

An engine can use `MERGE INTO` to update a **keyed summary table**. But a `MERGE` statement is only correct if the source change table has already:

1. Been **deduplicated and ordered** by change ID/version.
2. Validated **before/after** images and business preconditions.
3. Computed **one combined delta per output key** or a clearly determined final upsert set.
4. Attached a **batch/transaction ID** so replays do not add again.
5. Established a commit strategy ensuring **state + read progress + output** do not drift apart.

Conceptual pseudocode, not cross-engine SQL syntax:

~~~text
BEGIN ATOMIC TRANSACTION (if infrastructure supports it)
  reject batchId if already committed successfully
  validate CDC sequence and preimage
  update materialized facts
  apply one grouped delta per aggregate key
  write applied batch/offset marker
COMMIT
~~~

If the engine only supports **single-table** atomicity and markers reside in another table, you still need an appropriate transaction/outbox or checkpoint design; do not treat `MERGE` as an end-to-end exactly-once guarantee.

## 9. Which Aggregations Can Be Updated Incrementally?

Not every \(F(S)\) has a simple **inverse** for handling DELETE/UPDATE.

| Result | Append-only | UPDATE/DELETE | Auxiliary state possibly needed |
| --- | --- | --- | --- |
| **SUM** | Add new value | Subtract old contribution, add new | Old value keyed by business key |
| **COUNT** | +1 | −1/+1 depending on operation | ID/changelog to avoid double-counting |
| **AVG** | Maintain sum and count | Adjust both sum and count | `(sum, count)` pair, not average alone |
| **MIN/MAX** | Compare against current extremum | If extremum is deleted, must find next | Multiset/index/sort or group recompute |
| **COUNT DISTINCT** | Add key to set | Must track occurrence count/retraction | Set with reference count, or recompute |
| **Exact median/percentiles** | Maintain distribution/order | Delete/update is complex | Ordered state, exact histogram, or full |
| **Exact Top-K** | K-heap for append-only | Delete/score decrease needs outside-K candidates | Full index or group recompute |
| **Many-to-one JOIN** | Look up matching dimension | Dimension change can affect many facts | Reverse index, versioned dimension, or backfill |
| **Window aggregation** | Update state by key+window | Late/correction changes old windows | Window state, watermark, retention |

**AVG is a classic example of combinable state:** never average partition averages if item counts differ. Keep **sum/count**, combine them, and then compute `sum / count`.

**MIN/MAX after DELETE:** if the current minimum is deleted, keeping only a single `min` number is insufficient to know the next minimum. You can maintain a counted multiset, an ordered index, or recompute affected groups from source.

**Joins with changing dimensions:** even with no new facts, changing a customer segment can require **reclassifying** millions of historical facts. "Processing only fact CDC" misses output dependencies on dimensions.

## 10. Data Size, Algorithms, and Cost

### 10.1. Simple Cost Model

Notation:

- \(N\): number of records in snapshot scope.
- \(\Delta\): number of change operations in the period.
- \(K\): number of stored aggregate keys.
- \(T_\text{read}\): cost to read/decode data.
- \(T_\text{state}\): cost to look up and update state.
- \(T_\text{publish}\): cost to write and publish results.

Conceptual estimates:

\[
T_{\text{full}} \approx
T_\text{read}(N)+T_\text{aggregate}(N)+T_\text{publish}(K).
\]

\[
T_{\text{incr}} \approx
T_\text{read}(\Delta)+T_\text{lookup/update}(\Delta)
+T_\text{publish}(\text{affected keys}).
\]

With group-by over ready map/hash state, updating an event typically touches one or two groups. However, real costs also include **network shuffle, random I/O, checkpoints, compaction, transactions, skew handling, backfills, and retention**. Never conclude `O(Δ)` is always faster than `O(N)` under every configuration.

### 10.2. Examples of Choosing an Approach

| Context | Key consideration | Usually sensible direction |
| --- | --- | --- |
| 100M rows, 0.1% daily change, full CDC | Full scan is huge, delta is small | Incremental + periodic reconciliation |
| 50k rows, nightly run | Full is cheap and easy to verify | Full may be simpler |
| 90% of rows updated per period | Maintaining deltas/lookups is also costly | Benchmark both; full may win |
| Report needs exact median, frequent deletes | State supporting DELETE is complex | Recompute group/partition or ordered index |
| No DELETE in log, hard deletes exist | Incomplete deltas | Snapshot diff/full or add CDC |
| Historical rule change | Old results no longer share semantics | Backfill/full under new version |
| Dashboard needs sub-second updates | Full cannot meet latency SLA | Checkpointed streaming incremental |
| Frequent historical edits at source | High lateness, corrections, retractions | Hybrid plus replay/repair plan |

### 10.3. Memory: Incremental Is Not Necessarily Small

Full recomputation can use **external sort, streaming group scan, or distributed engines** to bound RAM. Incremental processing may retain:

- **Materialized facts** keyed by `paymentId` to know preimages for UPDATE/DELETE.
- **Aggregate state** keyed by `(accountId, minuteWindow)`.
- **Applied change IDs/offsets** to prevent replays.
- **Indexes** for joins, reverse dependencies, or min/max.
- **Checkpoints, queues, timers, and late data**.

With hundreds of millions of `paymentId`s or tens of millions of group/window keys, state can far exceed a few batch processing chunks. You must manage **state backends, compaction, spilling, TTL, and access permissions**, not just an unbounded `HashMap`.

### 10.4. Partitions and Hot Keys

State might be partitioned by `paymentId` to manage fact updates, while summaries are grouped by `(accountId, minuteStartUtc)`. A single change may span **two logical partitions**, especially when `accountId` changes.

Distributed systems must resolve:

- Which change drives fact versioning and idempotency?
- Who owns the current summary key?
- When an event switches groups, how do you retract **old** and add **new** consistently?
- If worker count changes, how is keyed state restored/redistributed?
- For a very hot group, can you use **local combine / two-level aggregation**, or redesign the key?

Adding partitions does not automatically fix multi-key updates or protect against a **hot key** receiving heavy churn.

## 11. Event Time, Windows, and Late Changes

### 11.1. Update Time Differs from Business Time

Three timestamps must be distinguished:

- **Event time:** when the payment occurred according to the business source.
- **Commit/change time:** when the source transaction/CDC recorded the UPDATE or DELETE.
- **Processing time:** when the consumer applies the change.

An UPDATE committed at 11:00 may modify a payment that **occurred at 10:00**. If the report groups by **transaction minute**, you must update the 10:00 group, not dump the difference into the 11:00 group.

### 11.2. Closed Windows Can Also Be Modified

Suppose the summary for (A, 10:00) was published as 150000 VND. Later, a valid change updates P2 of that minute from 50000 to 80000. Three common policies exist:

1. **Allow corrections:** publish a new summary **180000 VND** with an incremented revision; consumers replace the old result.
2. **Keep pinned table, emit adjustment report:** leave the closed version intact and record a separate linked adjustment.
3. **Reject overdue corrections:** per approved contract, quarantine/escalate/backfill; **never silently drop** a material financial correction.

Watermarks help engines manage event-time windows and lateness, but they **do not independently decide** whether a business change may modify a closed report. A CDC change with a recent commit time can still impact an **old event-time window**.

### 11.3. How to Update Evicted State

If the 10:00 minute group state has been evicted from memory, the consumer cannot simply run `state[(A,10:00)] += 30000` and treat it as a complete total. Options:

- Read the published summary and upsert with proper versioning/locking.
- Recompute the **partition/day/window** from a valid fact snapshot.
- Use a changelog/state backend with longer contract retention.
- Emit a separate **adjustment ledger** and compute combined totals per accounting policy.

Evicting state too early can corrupt numbers; keeping all state forever can exceed cost/recovery budgets. You must establish a **late correction horizon** and a post-horizon handling plan.

## 12. Checkpoints, Replay, and Output Transactions

### 12.1. Why Incremental Requires Multi-Component Consistency

A consumer typically updates:

~~~text
currentFacts[paymentId] = latest payment/revision
summary[groupKey]       = count/sum
appliedChanges[changeId] = true
sourceOffset             = processed position
outputTable[groupKey]    = published result
~~~

If a crash occurs after updating some components, state can diverge. For example, adding C1 to the summary without committing the offset causes C1 to be re-read on restart, risking adding another 30000.

You must define a **commit boundary** so that you can:

- Roll back unconfirmed updates, or
- Safely replay without altering confirmed results, or
- Reconstruct state deterministically from snapshots/checkpoints and changelogs.

### 12.2. At-Least-Once, Idempotency, and Exactly-Once

- **At-least-once:** events may be redelivered; consumers must tolerate replays.
- **Idempotent update:** re-applying the same change **does not alter** state after the first time.
- **Internal exactly-once processing:** the engine checkpoints state and source positions along a consistent boundary.
- **End-to-end exactly-once:** also depends on **sink** writes, transactions/outbox, and output versioning; it does not magically appear just by calling `MERGE` or enabling checkpoints.

You can use `(paymentId, revision)` or `(sourcePartition, offset)` as part of the idempotency key, depending on the source and ordering policy. If a repeated change ID has a different payload, raise a conflict; if a new revision shares the same payment ID, that is **not a duplicate delivery**.

### 12.3. Output Version Control

A report table may store:

~~~text
Key: (accountId, minuteStartUtc, reportVersion)
Value: (count, totalVnd, sourceCut, ruleVersion, updatedAt)
~~~

Or use a stable group key with a revision column to **upsert the current version**. Consumers need to know:

- Which version is **latest and published**?
- Which version has been **retracted/replaced**?
- Which snapshot/source cut produced the result?
- Can output revisions be summed together? **No**, if they are **replacement versions of the same total**.

Materialized writes must align with whether each update carries a **new total value** or only an **additive delta**. If a consumer reads a new total and adds it as a delta, the report breaks even when the producer is right.

## 13. Reconciling Incremental with Full Recomputation

A robust production design often uses **full recomputation as an independent verification source** on a schedule or whenever state drift is suspected.

### 13.1. Verification Checks

**Invariant 1 — Same snapshot/cut, same result.**

\[
F(S_c)=\operatorname{applyDelta}(F(S_0),\Delta_{0\to c}).
\]

Both sides must use the **same contract, schema, exchange rates/units, timezone, rule version, and data scope**.

**Invariant 2 — Unchanged upon replaying the same change.** For an already applied change C1:

\[
apply(apply(R,C1),C1)=apply(R,C1).
\]

This relies on ID/sequence tracking and durable state/offset guarantees, not just an in-memory `HashSet`.

**Invariant 3 — UPDATE equals retract-old/add-new.** For the same payment changing amount:

\[
\Delta_\text{sum}=newAmount-oldAmount.
\]

If the group moves, both the **old group and new group** must be updated, not just the global total.

**Invariant 4 — DELETE reduces both count and sum.** After deleting P3, group B/10:01 temporarily has 0 payments and 0 VND; after INSERT P5, it has 1 payment and 60000 VND.

**Invariant 5 — Total change matches:** e.g., S1=250000, delta=+20000, S2=270000 VND.

**Invariant 6 — No lost operations at the bootstrap boundary.** Changes committed after the snapshot cut must be applied **effectively once**, even if the connector redelivers them.

**Invariant 7 — Joins/grouping do not multiply rows contrary to contract.** If a dimension is one-to-many when business logic expects many-to-one, both full and incremental can be **wrong together**. Add cardinality checks and totals at the fact grain.

### 13.2. Test Matrix

| Scenario | Expectation | Bug to catch |
| --- | --- | --- |
| INSERT P5 only | B/10:01 increases by 1 payment, +60000 | Missing key/count addition |
| UPDATE P2 50000→80000 | A/10:00 +30000, count unchanged | Blindly adding 80000 |
| DELETE P3 | B/10:01 −70000, count decreases by 1 | Ignoring tombstones |
| C1 redelivered | No second output change | Double-counting delta |
| Same changeId, different payload | Conflict, not silently ignored | Using `Set.contains` without payload check |
| UPDATE moves A/10:00 to B/10:01 | Retract both count/sum from old group; add to new | Adding to new group only |
| Out-of-order CDC rev3, rev2 | Do not overwrite newer state with rev2 | Processing by arrival time |
| Snapshot has C1, log starts at C1 | Dedup/consistent cut, no double count | Overlapping boundary |
| Snapshot to C, CDC starts C+5 min later | Detect gap, do not publish bad data | Lost changes |
| Hard delete without tombstone | Incremental cannot be considered complete | Stale totals persist forever |
| Dimension segment change | Recompute/adjust dependent facts | Reading fact CDC only |
| Deleting element holding MIN | Recompute min or use multiset | Retaining deleted min |
| Evicted window gets correction | Follow correction/backfill policy | Initializing sum from 0 and publishing wrong value |
| Restart after sink write before checkpoint | Do not append duplicate totals | Missing idempotency |
| Growing input and high-cardinality state | Spill/partition/backpressure within budget | Unbounded heap growth |
| Schema/state serializer change | Planned migration or rebuild | Reading checkpoint incorrectly |
| Full and incremental both wrong due to grain | Need independent source reconciliation | Comparing two tables sharing the same bug |

### 13.3. Reconciling the Illustrative Dataset

~~~text
S1:
  paymentCount = 4
  grandTotal    = 250000 VND
  A@10:00       = 2 / 150000
  A@10:01       = 1 /  30000
  B@10:01       = 1 /  70000

Changes:
  C1 UPDATE P2: +30000
  C2 DELETE P3: -70000
  C3 INSERT P5: +60000
  Total delta:  +20000

S2 (full and incremental must match):
  paymentCount = 4
  grandTotal    = 270000 VND
  A@10:00       = 2 / 180000
  A@10:01       = 1 /  30000
  B@10:01       = 1 /  60000
~~~

Simply having `grandTotal=270000` is insufficient: if P2 were wrongly added to minute 10:01 and P4 moved back to 10:00, the overall total might still match while the per-minute table is wrong. You must compare **all group keys, counts, sums, source identifiers, and output versions**.

## 14. Operational Observability and Incident Decisions

### 14.1. Useful Metrics

| Metric/metadata | Why it is needed |
| --- | --- |
| `snapshotId`, `sourceCut`, `lastAppliedOffset` | Reproducibility and detecting missing CDC segments |
| `changeCountByKind` | Counts of INSERT/UPDATE/DELETE |
| `duplicateChangeCount`, `conflictingChangeId` | Detecting replays and contract violations |
| `beforeImageMismatchCount` | Finding missing or misordered changes |
| `affectedGroupCount`, `activeGroupCount` | Evaluating compute scope and cardinality |
| `stateBytes`, `checkpointBytes`, `compactionLag` | State and recovery budgets |
| `fullIncrementalMismatchCount` | Alerting on discrepancies during reconciliation |
| `inputRate`, `processingRate`, `queueDepth` | Backpressure |
| `eventTimeLag`, `lateCorrectionCount` | Assessing latency and windows |
| `publishLatency`, `sinkRetryCount`, `outputRevision` | End-to-end impact of updates |

Distinguish **data errors** (bad schema, before-image mismatch) from **transient infrastructure failures** (sink timeout, broker unavailable) and **logic drift** (uncontracted rule/schema/reference version changes). Never turn a lookup timeout into "record absent" and delete it from the report.

### 14.2. Remediation and Fallback Strategy

When incremental summaries diverge from the source snapshot:

1. **Halt publication** for suspected groups/scopes, or mark results as unverified per policy.
2. Record source cut, checkpoint, versions, affected keys, and deltas **without sensitive payloads**.
3. Check for missing CDC, duplicate changes, misordering, schema/logic changes, or multiplying joins.
4. If the changelog is complete and checkpoints are valid, **restore + replay** from a trusted cut.
5. If preimages are missing or source data is corrupted, **recompute from an authoritative snapshot** for the affected scope.
6. **Publish an output revision** and notify downstream consumers how to replace/retract old results.

Full fallback is part of a reliable incremental design, not a sign that incremental processing is inherently flawed or should be abandoned.

## 15. Practice Exercises

**Exercise 1 — Compute delta.** An old snapshot totals 300000 VND. There is one UPDATE replacing 70000 with 90000, one DELETE of 40000, and one INSERT of 25000. What is the new total?

**Answer:** \(300000+(90000-70000)-40000+25000=305000\) VND.

**Exercise 2 — Mistake of adding the after image directly.** P2 had 50000 already included in the summary; CDC reports new P2 as 80000. Why is `sum += 80000` wrong?

**Answer:** 80000 is a **replacement state**, not the difference. You must retract 50000 and then add 80000; the net impact is +30000, not +80000.

**Exercise 3 — Group key move.** P4 changes account from A to B while amount and event time stay the same. The overall total does not change. Which groups need updating?

**Answer:** Decrement count/sum for key **(A, minute)** and increment count/sum for **(B, minute)**. Checking only the overall total fails to detect an error if one of the two groups is wrong.

**Exercise 4 — Snapshot/CDC gap.** A source snapshot reflects all commits through offset 100. The consumer starts CDC at offset 120. What is the problem?

**Answer:** Changes 101–119 may be missed. You need a consistent cut, applying the log right at the boundary or reading with overlap and reliable deduplication.

**Exercise 5 — `updated_at` only.** A pipeline selects rows where `updated_at > lastRunTime`. The source hard-deletes a row. Will incremental processing detect it?

**Answer:** Not necessarily, because the deleted row no longer exists to query. You need tombstones/CDC, snapshot diffs, or scoped full recomputation.

**Exercise 6 — AVG across partitions.** Partition A has sum=300, count=2; B has sum=100, count=1. How should the global average be calculated?

**Answer:** Merge `sum=400`, `count=3` and compute `400/3≈133.33`. The unweighted average of 150 and 100 is 125, which is wrong.

**Exercise 7 — Deleted MIN.** A group has values [3,5,8] and stores only min=3. When record 3 is deleted, can you accurately update min using only the old min and the DELETE command?

**Answer:** No. You must retain enough data/statistics to know the next minimum (5) or recompute the group from a snapshot.

**Exercise 8 — Streaming and corrections.** An UPDATE committed at 11:00 modifies a payment that occurred at 10:00. For an event-time KPI, which minute group is updated?

**Answer:** Minute **10:00**. If the window is closed or state was evicted, use correction/backfill per contract instead of dumping the delta into minute 11:00.

**Exercise 9 — Choosing an approach.** A 100M-row report has only 0.1% daily changes, but the source emits no DELETEs and keeps no history. Can you safely switch to incremental right away?

**Answer:** Not enough conditions are met to guarantee correctness. You must add CDC/tombstones, snapshot diffs, or deletion tracking; periodic full runs can be used until the source becomes reliable.

**Exercise 10 — Restart.** C1 updated the summary and wrote to the sink, then crashed before committing the offset. What is needed so replaying C1 produces no duplicate effect?

**Answer:** Durable ID/sequence and state, checkpoint/transaction consistent with source progress, and an idempotent/upsert sink or transactional publish mechanism. An in-memory `Set` is insufficient across crashes.

**Exercise 11 — Reference change.** No new payments arrive, yet customer A changes segment from REGULAR to VIP. Does a report of order value **by current segment** need updating?

**Answer:** It may require moving all of A's current contributions between segment groups. Processing fact CDC alone misses this change; dependency tracking or recomputing facts tied to the dimension change is required.

---

**Takeaway:** **Full recomputation** derives results from the current snapshot of the entire scope; **incremental processing** takes prior results and applies changes in a controlled manner. Incremental processing is truly correct only when you have **complete deltas, clear keys/versions, reliable before/after or prior state, idempotent commits/replays, and a consistent snapshot–CDC boundary**. In DATA_PROCESSING, you must compare **actual costs**, understand operations that are hard to invert, manage **state, windows, late data, checkpoints, and backpressure**, and preserve **full recomputation for reconciliation and recovery**.
