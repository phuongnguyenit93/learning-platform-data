# Updating Derived Results When Source Data Is Corrected

> **Chapter:** Incremental Processing  
> **Module:** `DATA_PROCESSING` — Designing pipelines for normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while managing state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish between **current source records**, **source change events**, **derived result tables**, and **state maintained for incremental computation**.
2. Accurately describe how to handle `INSERT`, `UPDATE`, and `DELETE` in keyed aggregations: **retract old contribution, add new contribution**, or recompute affected subsets.
3. Detect cases where a correction alters a **group key**, filter eligibility, event time, or join reference data.
4. Implement a Java 17 example keyed by `paymentId`, `version`, and tombstones, updating `SUM/COUNT` with `BigDecimal` and reconciling against recomputation from final source state.
5. Explain why `SUM/COUNT` update cleanly via deltas, whereas `MIN/MAX`, `COUNT(DISTINCT)`, median, and top-K require different state or recomputation.
6. Design consistency across retries, replays, out-of-order updates, checkpoints, and sink writes, applying it to batch, windowed streaming, and distributed systems.

## 2. What Are Derived Results and Why Do Source Corrections Complicate Them?

Suppose a system stores current payment records keyed by `paymentId`. A report needs **total paid revenue and transaction count per customer and Vietnam business day**. This report table is a **derived result** (*materialized aggregate*): it is computed from multiple source records rather than being an independent source of truth.

When a payment is corrected:

- Amount `100.00` is corrected to `90.00`: total revenue must **decrease by 10.00**, not add 90.00 on top.
- Status shifts from `PENDING` to `PAID`: the transaction begins contributing to `SUM` and `COUNT`.
- Status shifts from `PAID` to `CANCELLED` or the source emits a delete: the transaction must **leave** the reported set if the report includes only current `PAID` records.
- `customerId` or `eventTime` is corrected: the contribution may **move to a different group**; the old group must be adjusted too.
- A correction event replays: the same revision must not be subtracted/added a second time.

A simple strategy is recomputing all reports from the entire source after every edit. While correct, this wastes I/O and CPU on large datasets. **Incremental processing** updates only affected keys or windows, provided enough state and rules are retained so the output equals an exact full recomputation.

```mermaid
flowchart LR
    C[(CDC / revisions)] --> V["Validate + version gate"]
    V --> S[("Current rows by paymentId")]
    S --> B["Fetch before image"]
    B --> R["Retract old contribution"]
    V --> A["Fetch after image"]
    A --> N["Add new contribution"]
    R --> M["Update affected groups"]
    N --> M
    M --> O[(Materialized report / sink)]
    V -->|Invalid or conflict| Q[(Quarantine)]
```

**Note:** the diagram shows two logical adjustments. In real implementations, both must execute as an atomic update unit or use a recovery mechanism; the sink must never expose a state where subtraction happened without addition if the contract requires consistent aggregate versions.

## 3. Distinguishing Duplicates, Updates, and Corrections

Three events sharing a `paymentId` can carry very different meanings:

| Situation | Example | Correct action |
|---|---|---|
| **Replay / duplicate** | `p-01` version 2 with identical payload redelivered | Do not adjust totals again |
| **Newer update** | `p-01` version 2 supersedes version 1 | Replace version 1's contribution with version 2 |
| **Stale arrival** | Version 1 arrives after version 2 was accepted | Do not overwrite newer state or apply stale deltas |
| **Same version, conflicting payload** | Two version 2 events with different amounts | Raise conflict; never choose arbitrarily |
| **Delete/tombstone** | `p-01` version 3 deleted | Retract prior version's contribution; keep delete version to block stale events |
| **Two distinct payments for one order** | `p-01` and `p-02` share `orderId` | Do not deduplicate by `orderId` if both are valid |

Identity here is `paymentId`. `version` increases monotonically **per payment**, and each new record carries full post-edit data (*full after image*). If the source sends only `delta = +10` without a before-image, formulas and deduplication requirements change: you must know which deltas were applied, their order, and how to recover.

**Current data** is not "whichever event arrived last." Older versions can arrive late due to networks, retries, or partition shifts. Current-state snapshot reports need an ordered version/timestamp criterion and explicit conflict-resolution rules.

## 4. Example Contract: Source, Keys, Versions, and Calculations

For this lesson, the simulated report contract is fixed as follows:

| Component | Rule |
|---|---|
| Source record | One current payment per `paymentId` |
| CDC operations | `UPSERT` holds full new state; `DELETE` is a tombstone with ID and version |
| Version ordering | Positive integer `version`, strictly increasing **per paymentId** |
| Conflict | Same version with differing payload → error requiring investigation |
| Currency | USD; example uses `BigDecimal` with exact scale 2 |
| Statuses | `PAID`, `PENDING`, `CANCELLED` |
| Eligibility | Only current payments with `status == PAID` contribute |
| Result key | `(businessDay, customerId)` |
| Business day | `Instant eventTime` converted to `Asia/Ho_Chi_Minh` |
| Group state | `Stats(sumUsd, count)`, exact addition/subtraction |
| Missing/invalid | Reject with error code; never default missing money or timestamps |
| Sink | One current row per group key; delete summary row if `count == 0` |
| Verification | Incremental output must equal rebuilding from the **latest revision** set |

These rules are an **illustrative contract**, not a universal industry default. If business data is an immutable ledger, adjustments may be **new journal entries** rather than edits/deletes on prior payments; in that case never reuse a current-row UPSERT model without redefining the source of truth.

## 5. Correct Formula: Retract Old Contribution and Add New Contribution

Let `g(r)` be record `r`'s group key, and `eligible(r)` indicate whether it qualifies for the report. A `PAID` payment's contribution is:

\[
\mathrm{contribution}(r)=(\mathrm{amount}(r),1)
\]

while `PENDING`, `CANCELLED`, or absent records contribute `(0,0)`.

When a new revision arrives, update:

\[
S_{g(old)} \leftarrow S_{g(old)} -
  \mathrm{contribution}(old)
\]

\[
S_{g(new)} \leftarrow S_{g(new)} +
  \mathrm{contribution}(new).
\]

Skip either side if the corresponding record is absent or not `PAID`. `g(old)` and `g(new)` **may differ**. If identical, the two deltas collapse to:

\[
\Delta \mathrm{sum} = \mathrm{newAmount}-\mathrm{oldAmount},
\qquad
\Delta \mathrm{count}=1-1=0
\]

when correcting the amount of a payment remaining in the same group.

| Change | Old group | New group | Adjustment |
|---|---|---|---|
| Insert `PAID 100` | None | A | A `+(100,1)` |
| Edit `PAID 100 → 90`, same group | A | A | A `(-10,0)` |
| `PENDING → PAID 50` | None | A | A `+(50,1)` |
| `PAID → CANCELLED` | A | None | A `-(100,1)` |
| `PAID 100` moves A → B, also edited to 90 | A | B | A `-(100,1)`; B `+(90,1)` |
| Delete `PAID 100` | A | Absent | A `-(100,1)` |
| Replay same version | Unchanged | Unchanged | No adjustment |

When a group reaches `count = 0` and `sum = 0`, you may **delete the group key** from the derived table per contract. Avoid leaving a dummy `sum=0,count=0` row where computing `AVG=sum/count` fails; specify clearly how empty groups are represented.

### Why Must Before-Images Be Retained?

Knowing only "new record `p-01` has value `90`" leaves no way to tell whether to subtract `100`, `120`, or from which customer/day group. Three ways exist to obtain the before-image:

1. Read `old` from stored **current-row state** keyed by `paymentId`.
2. Receive CDC events containing paired `before` and `after` with source-guaranteed order and atomicity.
3. Without reliable before-images, recompute the affected result slice from an authoritative source snapshot.

Never guess old contributions from derived group totals when multiple payments feed the same group.

## 6. Hand-Traced Example: Amount Edit, Group Move, Status Flip, Then Delete

Each event is a revision arriving on the same or different partitions. After all updates, the latest source state per payment determines final totals.

| Step | Revision received | Meaning |
|---:|---|---|
| 1 | `p-01 v1`: `c-01`, 28/11 VN, `PAID 100.00` | Add `(100.00,1)` to 28/c-01 |
| 2 | `p-02 v1`: `c-01`, 29/11 VN, `PAID 40.00` | Add to 29/c-01 |
| 3 | `p-03 v1`: `c-02`, 29/11 VN, `PENDING 70.00` | Does not affect report |
| 4 | `p-01 v2`: same key, `PAID 90.00` | Retract 100.00, add 90.00; drops by 10.00 |
| 5 | `p-02 v2`: edit customer `c-02`, day 28/11, `PAID 50.00` | Retract `(40.00,1)` from 29/c-01; add `(50.00,1)` to 28/c-02 |
| 6 | `p-03 v2`: `PAID 70.00` | Add `(70.00,1)` to 29/c-02 |
| 7 | `p-03 v3 DELETE` | Retract `(70.00,1)`; group 29/c-02 disappears |
| 8 | Redeliver identical `p-01 v2` | Duplicate; totals unchanged |
| 9 | `p-02 v1` arrives after v2 | Stale; does not overwrite newer version |

Final result:

| businessDay | customerId | sumUsd | count |
|---|---|---:|---:|
| `2026-11-28` | `c-01` | 90.00 | 1 |
| `2026-11-28` | `c-02` | 50.00 | 1 |

Final revenue is **140.00**, across **two** active `PAID` payments. The number of accepted revisions processed does not equal final transaction count: one payment can produce many revisions.

## 7. Complete Java 17: Current-Row State and Incremental Updates

The program below uses Java SE 17 only. It maintains:

- `latestByPaymentId`: latest revision, **including delete tombstones**, to detect replays/stale arrivals.
- `totals`: active groups with `(sum,count)`.
- `staged`: at most the keys touched in one update, verifying subtraction/addition **before committing in memory**.

It runs the Section 6 sample, verifies the incremental snapshot by **rebuilding from `latestByPaymentId`**, and checks against a hardcoded expected output.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public class IncrementalCorrectionExample {
    enum Operation { UPSERT, DELETE }
    enum Status { PAID, PENDING, CANCELLED }
    enum Outcome { APPLIED, DUPLICATE, STALE }

    record Change(
        String paymentId,
        long version,
        Operation operation,
        String customerId,
        Instant eventTime,
        Status status,
        BigDecimal amountUsd
    ) {
        static Change upsert(
                String paymentId, long version,
                String customerId, String isoInstant,
                Status status, String amount) {
            return new Change(
                paymentId, version, Operation.UPSERT,
                customerId, Instant.parse(isoInstant),
                status, new BigDecimal(amount)
            );
        }

        static Change delete(String paymentId, long version) {
            return new Change(
                paymentId, version, Operation.DELETE,
                null, null, null, null
            );
        }
    }

    record ReportKey(LocalDate day, String customerId)
            implements Comparable<ReportKey> {
        @Override
        public int compareTo(ReportKey other) {
            int byDay = day.compareTo(other.day());
            return byDay != 0
                ? byDay
                : customerId.compareTo(other.customerId());
        }
    }

    record Stats(BigDecimal sum, long count) {
        static final Stats ZERO =
            new Stats(new BigDecimal("0.00"), 0);

        Stats adjust(BigDecimal sumDelta, long countDelta) {
            long nextCount = Math.addExact(count, countDelta);
            BigDecimal nextSum = sum.add(sumDelta);
            if (nextCount < 0 || nextSum.signum() < 0
                    || (nextCount == 0 && nextSum.signum() != 0)) {
                throw new IllegalStateException("INVALID_AGGREGATE");
            }
            return new Stats(nextSum, nextCount);
        }
    }

    static final class Ledger {
        private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");

        private final Map<String, Change> latestByPaymentId =
            new HashMap<>();
        private final Map<ReportKey, Stats> totals =
            new HashMap<>();

        static void validate(Change change) {
            Objects.requireNonNull(change, "change");
            if (change.paymentId() == null
                    || !change.paymentId().matches("p-[0-9]{2}")
                    || change.version() <= 0
                    || change.operation() == null) {
                throw new IllegalArgumentException("INVALID_ENVELOPE");
            }
            if (change.operation() == Operation.DELETE) {
                if (change.customerId() != null
                        || change.eventTime() != null
                        || change.status() != null
                        || change.amountUsd() != null) {
                    throw new IllegalArgumentException("INVALID_TOMBSTONE");
                }
                return;
            }
            if (change.customerId() == null
                    || !change.customerId().matches("c-[0-9]{2}")
                    || change.eventTime() == null
                    || change.status() == null
                    || change.amountUsd() == null
                    || change.amountUsd().signum() < 0
                    || change.amountUsd().scale() != 2
                    || change.amountUsd().precision() > 14) {
                throw new IllegalArgumentException("INVALID_UPSERT");
            }
        }

        static boolean contributes(Change change) {
            return change != null
                && change.operation() == Operation.UPSERT
                && change.status() == Status.PAID;
        }

        static ReportKey keyOf(Change change) {
            return new ReportKey(
                change.eventTime()
                    .atZone(BUSINESS_ZONE)
                    .toLocalDate(),
                change.customerId()
            );
        }

        private void stageDelta(
                Map<ReportKey, Stats> staged,
                ReportKey key, BigDecimal sumDelta, long countDelta) {
            Stats base = staged.containsKey(key)
                ? staged.get(key)
                : totals.getOrDefault(key, Stats.ZERO);
            staged.put(key, base.adjust(sumDelta, countDelta));
        }

        Outcome apply(Change incoming) {
            validate(incoming);
            Change old = latestByPaymentId.get(incoming.paymentId());

            if (old != null && incoming.version() <= old.version()) {
                if (incoming.version() < old.version()) {
                    return Outcome.STALE;
                }
                if (incoming.equals(old)) {
                    return Outcome.DUPLICATE;
                }
                throw new IllegalStateException("VERSION_CONFLICT");
            }

            // Compute all required deltas before mutating maps.
            Map<ReportKey, Stats> staged = new HashMap<>();
            if (contributes(old)) {
                stageDelta(
                    staged, keyOf(old),
                    old.amountUsd().negate(), -1
                );
            }
            if (contributes(incoming)) {
                stageDelta(
                    staged, keyOf(incoming),
                    incoming.amountUsd(), 1
                );
            }

            // In-memory commit; real systems need transactions/checkpoints.
            staged.forEach((key, stats) -> {
                if (stats.count() == 0) {
                    totals.remove(key);
                } else {
                    totals.put(key, stats);
                }
            });
            latestByPaymentId.put(incoming.paymentId(), incoming);
            return Outcome.APPLIED;
        }

        Map<ReportKey, Stats> snapshot() {
            return Map.copyOf(totals);
        }

        // Oracle: recompute from the latest current records.
        Map<ReportKey, Stats> rebuild() {
            Map<ReportKey, Stats> rebuilt = new HashMap<>();
            for (Change current : latestByPaymentId.values()) {
                if (contributes(current)) {
                    ReportKey key = keyOf(current);
                    rebuilt.merge(
                        key, new Stats(current.amountUsd(), 1),
                        (a, b) -> a.adjust(b.sum(), b.count())
                    );
                }
            }
            return rebuilt;
        }
    }

    static String canonical(Map<ReportKey, Stats> groups) {
        StringBuilder output = new StringBuilder();
        new TreeMap<>(groups).forEach((key, stats) ->
            output.append(key.day()).append("|")
                .append(key.customerId()).append("|")
                .append(stats.sum().toPlainString()).append("|")
                .append(stats.count()).append("\n")
        );
        return output.toString();
    }

    public static void main(String[] args) {
        List<Change> revisions = List.of(
            Change.upsert("p-01", 1, "c-01",
                "2026-11-28T16:55:00Z", Status.PAID, "100.00"),
            Change.upsert("p-02", 1, "c-01",
                "2026-11-28T17:05:00Z", Status.PAID, "40.00"),
            Change.upsert("p-03", 1, "c-02",
                "2026-11-28T18:00:00Z", Status.PENDING, "70.00"),
            Change.upsert("p-01", 2, "c-01",
                "2026-11-28T16:55:00Z", Status.PAID, "90.00"),
            Change.upsert("p-02", 2, "c-02",
                "2026-11-28T16:50:00Z", Status.PAID, "50.00"),
            Change.upsert("p-03", 2, "c-02",
                "2026-11-28T18:00:00Z", Status.PAID, "70.00"),
            Change.delete("p-03", 3),
            Change.upsert("p-01", 2, "c-01",
                "2026-11-28T16:55:00Z", Status.PAID, "90.00"),
            Change.upsert("p-02", 1, "c-01",
                "2026-11-28T17:05:00Z", Status.PAID, "40.00")
        );

        Ledger ledger = new Ledger();
        int applied = 0, duplicate = 0, stale = 0;
        for (Change revision : revisions) {
            switch (ledger.apply(revision)) {
                case APPLIED -> applied++;
                case DUPLICATE -> duplicate++;
                case STALE -> stale++;
            }
        }

        String actual = canonical(ledger.snapshot());
        String expected =
            "2026-11-28|c-01|90.00|1\n"
            + "2026-11-28|c-02|50.00|1\n";

        if (!ledger.snapshot().equals(ledger.rebuild())
                || !actual.equals(expected)) {
            throw new AssertionError("INCREMENTAL_MISMATCH");
        }

        System.out.print(actual);
        System.out.println("Applied=" + applied
            + " Duplicate=" + duplicate + " Stale=" + stale);
        System.out.println("Reconciled=true");
    }
}
```

Expected output:

```text
2026-11-28|c-01|90.00|1
2026-11-28|c-02|50.00|1
Applied=7 Duplicate=1 Stale=1
Reconciled=true
```

### Key Points to Understand in the Example

1. `validate` runs before version comparison so invalid data never enters state. Unparseable envelopes need a separate error path.
2. `latestByPaymentId` retains received `DELETE`s so lower versions **cannot resurrect** deleted records.
3. On a new `UPSERT`, if an old `PAID` record exists, a negative delta is staged; if the new record is `PAID`, a positive delta is staged. The two deltas may target **two different keys**.
4. `staged` verifies outcomes before mutating live maps. This lowers partial-state risk within **a single Java thread**, yet is **not a durable transaction** if the process crashes between sink/state store writes.
5. `Stats.adjust` catches `count < 0`, `sum < 0`, and non-zero sums on empty groups under a non-negative money contract; if business rules allow **negative revenue** or refund entries, update invariants accordingly.
6. `Map.copyOf` and `TreeMap` yield deterministic snapshots and sorted output; never rely on `HashMap` iteration order as report order.
7. `rebuild()` is an oracle recomputing from latest revisions; `expected` is hardcoded separately to catch shared bugs both algorithms might exhibit.

**Scope limitation:** this is a **current-row UPSERT/DELETE** model. Missing events or incomplete change sequences can still make "latest state" wrong even when self-reconciliation passes. Production must control initial snapshots, CDC sources, ordering/versions, and checkpoint protocols.

## 8. When Is Addition/Subtraction Alone Not Enough?

Not every aggregate has an easily computed inverse:

| Derived result | On insert | On update/delete | Additional state required |
|---|---|---|---|
| `SUM(amount)` | Add amount | Subtract old amount, add new amount | Old contribution by ID; exact numeric type |
| `COUNT(*)` | Add 1 | Subtract 1 if removed; same-group edit keeps count | Membership and before/after |
| `AVG(amount)` | Update `(sum,count)` | Subtract/add state then finalize | `sum` + `count`, not avg alone |
| `MIN/MAX` | Update extremum if needed | Deleting/editing extremum requires finding next candidate | Counted multiset, ordered index, or recompute |
| `COUNT(DISTINCT id)` | Add unseen ID | Decrement only when no record holds that ID | Per-group `Map<ID, referenceCount>`/set |
| `TOP K` | Compare against current candidates | Dropping/deleting top item needs replacement candidate | Ordered state, candidate index, or recompute |
| Exact median/percentiles | Update distribution | Needs order/multiset maintenance or recompute | Ordered multiset/index |
| Join-derived totals | Add/remove joined pairs | Must handle changes from **both sides** | Relational indexes, fan-out, reference versions |

### MIN/MAX: Unknown "Runner-Up" If Only One Number Is Stored

Suppose `MAX = 100` for `[70, 90, 100]`. After deleting 100, the new max is 90. Storing only 100 leaves you unable to deduce 90. Store value counts in a `TreeMap<Value,Count>`, use an ordered index, or re-read just the affected group.

### COUNT DISTINCT: Reference Counts Matter

An ID `x` appears in three valid records within the same group. Deleting **one** record containing `x` should not reduce distinct count while two others remain. Hence reference counting is needed instead of blindly removing the ID from a plain `Set` upon any single `DELETE`.

### AVG: Never Update Using Only the Old Mean

Storing `avg = 80` without `count` and `sum` cannot determine the new average after adding/removing a value. Even with running-mean formulas, precision and rounding drift; keeping base state and finalizing on each change is cleaner.

**Principle:** when a derived operation is not invertible with existing state, add **indexes/contribution details** or **recompute affected groups/windows** — never invent an approximate delta when reports require exactness.

## 9. When a Source Attribute Used in a Join Is Edited

Derived results can depend on **multiple tables**. Suppose payments join with `customers` for `region`, then group total revenue by region:

```text
payments(customerId, amount)
    JOIN customers(customerId, region)
    → groupBy(region) → sum(amount)
```

If `customers[c-01].region` changes from `HN` to `HCM`, all current payments for `c-01` may need to move **contributions from HN to HCM** — even though no payment changed. Listening only to `payments` CDC leaves the report wrong.

Solutions:

1. Maintain a **reverse index** from `customerId` to affected payments/aggregates to replay targeted adjustments.
2. Pre-aggregate **by customerId** with a derived region layer; when region changes, move the customer's total accordingly if business semantics permit.
3. Recompute affected regions/customers completely from a valid snapshot.
4. If the report tracks **region at payment time**, use `validFrom/validTo` history tables or temporal joins; editing current region does not alter past history.

`INNER JOIN`, `LEFT JOIN`, and one-to-many relationships have different cardinalities. A reference table update can change joined row counts, not merely display labels. Reconcile record counts and join keys as well as grand totals.

## 10. CDC: After-Only, Before/After, Deletes, and Event Ordering

Sources emit changes in varied shapes:

| Change shape | Event payload | Requirement to update results |
|---|---|---|
| Full snapshot row | Latest state at a point in time | Compare against prior state or rebuild report |
| After-only `UPSERT` | New record with full ID/version | Retain old record by ID to retract contribution |
| `UPDATE_BEFORE` and `UPDATE_AFTER` | Before/after pair | Pair cleanly per transaction and apply deltas atomically |
| `DELETE`/tombstone | ID/version indicating row removal | Look up old state, retract contribution, keep delete version |
| Delta event | "Increase/decrease amount by X" | Apply once per event ID in order; never treat as after-image |
| Historical correction | Edit to data already aggregated in a past period | Reopen/backfill or emit correction per period-close policy |

### Initial Snapshot Plus Continuous CDC

A standard approach to initialize a materialized view:

```text
Consistent snapshot at CDC position L
       ↓
Build current state and aggregates from snapshot
       ↓
Continue applying changes after L in order/version
```

The hard part is **neither missing nor duplicating changes at the snapshot–CDC boundary**. You need consistent snapshots and source-aligned read positions (log sequence/offset or equivalent protocol). Never treat the wall-clock timestamp when file copying began as a universally safe cut for databases.

### Tombstones Cannot Drop Version Metadata Too Early

In our example, deleting `p-03 v3` still keeps a tombstone record in `latestByPaymentId`. Wiping every trace immediately and later receiving `p-03 v2` would treat it as a new record and add 70.00 back. When bounding state with tombstone TTLs, tie TTLs to guarantees of **no stale replays beyond retention**, or rely on another source/version check strong enough to prevent resurrection.

## 11. Out-of-Order Events and Same-Version Arrivals

Suppose the source emits:

```text
p-01 v1: PAID 100
p-01 v2: PAID 90
```

Due to retries or transport paths, a worker may see `v2` before `v1`. Under a **full after-image** model, if `v2` becomes current state and `v1` is later discarded by version check, the final snapshot still reflects `v2`. Yet if the sink requires replaying **every intermediate state** and transition order, dropping `v1` is disallowed: sort by sequence or buffer.

Two events both stating `version=2` with differing amounts represent a data conflict. Never use arrival time to pick a winner randomly; either use a published tie-breaker or quarantine without altering state.

If versions are timestamps that may tie or fail strict monotonicity, determine:

- Source sequence or commit order number.
- Ordering among changes within the same transaction.
- Whether partitioning preserves per-key order.
- Whether recreating a deleted ID reuses old versions or creates a new generation.
- Replay policy when multiple processors handle a key.

**Never equate** `eventTime` (business time) with `version/commitSequence` (source update order). A payment corrected today may still belong to last week's business date.

## 12. Updating Time Windows When Source Data Is Corrected

In event-time streaming, derived results may be `(customerId, windowStart, windowEnd) → (sum,count)`. When `eventTime` is corrected, a record can shift from window A to window B.

Example:

```text
Before: p-01 PAID 100, eventTime = 10:04:59
After:  p-01 PAID 100, eventTime = 10:05:01
5-minute tumbling windows:
  A = [10:00, 10:05)
  B = [10:05, 10:10)
```

Correct update: A `-(100,1)` and B `+(100,1)`. Adding to B without subtracting from A breaks the combined sum across windows. Updating only the current record's timestamp without adjusting materialized windows also leaves historical numbers wrong.

### Closing Windows, Watermarks, and Late Corrections

An already-emitted window may receive late edits:

- **Updates allowed:** emit a new window version via upsert/changelog/retraction; retain state long enough.
- **Period-closed window:** post a correction to an approved adjustment period or backfill.
- **Beyond allowed lateness:** route to error/reconciliation sinks with clear metrics; never drop silently.

`Watermark` tracks engine event-time progress and **does not decide on its own** whether a business correction to a closed period may be recorded. Separately define `allowed lateness`, state TTL, sink versioning, and late-event handling.

With **sliding windows**, one payment contributes to multiple windows; an edit must retract/add across **all** affected windows. With session windows, editing event time can merge or split sessions — sometimes requiring recomputing entire affected sessions.

## 13. Incremental Batch: Recomputing Only Affected Subsets

Not every system runs continuous CDC streams. A daily batch job may receive:

- Delta files containing inserted, updated, and deleted IDs.
- New and old `current` snapshots to compute diffs.
- A list of partitions/days/customers needing reprocessing.

A batch workflow can be:

1. Freeze **old source snapshot** and **new source snapshot** across keys under comparison.
2. Collect old and new group keys for changed records.
3. Retract old contributions, add new contributions, or recompute **only affected groups**.
4. Publish a new report version via transaction/batch commit.
5. Reconcile changed-key lists, counts, sums, and the new snapshot.

If a payment shifts from `day=D1` to `day=D2`, mark **both D1 and D2** for recomputation. Selecting only the new day's partition leaves the old day's report holding the moved amount.

**Comparing snapshots** using `updated_at > lastRunTime` is not always enough: clocks drift, timestamps can be backdated, or writes straddle boundaries. Prefer change sequences/CDC tokens or verified range markers. With time-based high-water marks, use overlap windows and controlled deduplication.

## 14. Consistency When Updating State and Sinks

One business update may write:

1. `latestByPaymentId[p-01] = new revision`.
2. Delete or update old report group.
3. Insert or update new report group.
4. Save source progress/checkpoint.

If these four reside across separate systems, a mid-flight failure leaves state **half old, half new**. Choose an appropriate consistency protocol:

| Approach | Mechanism | Limitation |
|---|---|---|
| Single transaction in one database | Update current row, derived groups, offset/commit together | Requires all data inside one transactional boundary |
| Streaming engine checkpoint + state store | Recover operator state and source positions together | External sinks need compatible commit protocols |
| Idempotent upsert by key+version | Write **final state** of groups instead of blind additive deltas | Must prevent stale snapshots from overwriting newer ones |
| Transactional outbox | Update source and change event atomically, then relay | Requires idempotent consumers and relay monitoring |
| Periodic rebuild/backfill | Recompute from source of truth to fix drift | Costs I/O, time, and requires report versioning |

### Retrying a Delta Is Not Inherently Safe

An operation like `UPDATE total = total + 90` executed twice adds 180 from a single correction. You need per-revision/partial idempotency keys, transactions, or writes of **absolute totals** computed from confirmed state.

With snapshot upserts:

```text
(customerId, day, revision) → absolute sum/count
```

Consumers must check versions so **older results arriving late** cannot overwrite newer ones. When multiple distinct payments update one group, `payment.version` is not a global version for the whole group; you need a materialization sequence/epoch or per-key update serialization.

**Exactly-once** cannot be claimed merely because `apply()` in Java returns `DUPLICATE` for the same event. It depends on offsets, snapshots, sink transactions, producer retries, repartitioning, and crash recovery.

## 15. Distributed Systems: Keyed State, Repartitioning, and Multi-Group Updates

To avoid two workers concurrently mutating the same current-row state, architectures often partition changes by `paymentId` while partitioning group totals by `(businessDay,customerId)`. An edit changing customer or day must adjust **two groups on two different workers**:

```mermaid
flowchart TD
    C[(CDC payment revisions)] --> P["Keyed state by paymentId"]
    P --> B["Retract before: -amount / -1"]
    P --> A["Add after: +amount / +1"]
    B --> SH["Repartition deltas by group key"]
    A --> SH
    SH --> G["Aggregate state by day + customer"]
    G --> O[(Upsert report + version)]
```

One pattern emits two deltas with distinct IDs sharing `revisionId` and `side=BEFORE/AFTER`, routing each delta to its respective group worker. Consumers apply **each delta** once, and sinks/reports must avoid exposing inconsistent intermediate versions if the two deltas arrive apart.

**Order by `paymentId` does not mean order by group key.** A group receives deltas from many payments at varying speeds; exact `BigDecimal` addition is order-independent numerically, yet versioned atomic publication still needs management. If an aggregate has "last wins" logic, ordering becomes mandatory.

**Skew:** huge groups receive high delta volume, creating hot tasks. Sharded partial aggregation before merging helps, though retractions/key moves must track which shard holds each contribution and reconcile cleanly across rescales/retries.

**Backpressure:** do not enqueue unbounded deltas when sinks slow down. Bound buffers, in-flight events, state keys, and checkpoint intervals. Coalescing consecutive revisions of one payment into its latest version is valid only when contracts allow dropping intermediate states and no downstream needs every adjustment event.

## 16. Protecting Correctness Against Unexpected Source Corrections

Decide policies upfront for these cases:

| Case | Risk | Safeguard |
|---|---|---|
| Primary ID changed | Cannot look up `before` by old key | Model as delete old ID + insert new ID with audit link |
| Same version, different payload | State becomes arrival-order dependent | Raise conflict; never update arbitrarily |
| DELETE without `before` | Unknown which group to subtract | Look up old state or recompute affected scope |
| Correction changes timezone/day | Amount stays stranded in old group | Retract old key, add new key |
| Correction changes currency | Mixing USD/VND corrupts meaning | Include currency in keys and route per unit |
| Correction changes join key | Dimension grouping becomes stale | Recompute affected records/join pairs |
| Reference data changes independently | Derived report goes stale | Subscribe to reference table CDC as well |
| State TTL expires versions too early | Old replays resurrect deleted records | Match replay horizon or keep durable metadata |
| Data corrected after period close | Uncontrolled mutation of historical reports | Reopen/backfill/correction-version policy |
| Concurrent updates on same key | Lost updates or backward versions | Serialize per key, compare-and-set/transaction |
| Same partial reapplied on retry | Doubled SUM/COUNT | Idempotency keys, transactional commits, or absolute upserts |

### Negative Values and Refunds

In the example, `amountUsd >= 0` and eligible statuses explicitly define which payments count; `Stats.sum >= 0` is a matching invariant. If refunds or negative adjustments exist, clarify whether they are:

- Edits to an old payment's amount,
- Separate `refund` entries, or
- Retraction events pointing to a prior payment.

Never mix negative entries into a `PAID` report without defining **gross revenue**, **net revenue**, and transaction counts. If negative sums are valid, remove or adapt the "non-negative sum" invariant while still guarding against double-subtraction and wrong counts.

## 17. Reconciliation: From Current Rows to Materialized Groups

The strongest check for a current-row model asserts:

\[
\operatorname{MaterializedGroups}(\mathrm{latestSource})
=\operatorname{RebuildFromCurrentRows}(\mathrm{latestSource}).
\]

The left-hand side is incrementally updated state; the right-hand side is independently recomputed from **active revisions** after version/deletion rules. Compare per group key, not just global totals.

### Invariants to Verify

1. **One active revision per ID:** only the latest version becomes current-row; tombstones represent non-contributing state.
2. **Exact contributing set:** every active `PAID` current-row appears once in result state; `PENDING/CANCELLED/DELETE` are absent.
3. **Value conservation:** each group's sum equals the sum of current active payments in that group.
4. **Count conservation:** each group's count equals the count of active `PAID` payments in that group.
5. **No phantom empty groups:** groups with zero qualifying payments are deleted or handled per contract.
6. **Replay invariance:** reapplying the same revision leaves state unchanged.
7. **No resurrection:** lower revisions or older tombstones never overwrite newer state.
8. **Cross-ID order independence:** with increasing per-payment versions and full after-images, final snapshots match once all latest revisions arrive, provided conflicts are handled consistently.
9. **Output consistency:** exported snapshots share rule/version, key ordering, scale/encoding; if eventual consistency applies, disclose cut timestamps.

### Count Reconciliation Must Distinguish Revisions from Payments

Our example had **9 incoming revisions**:

```text
revisionsRead      = 9
revisionsApplied   = 7
revisionsDuplicate = 1
revisionsStale     = 1
currentPaymentIds  = 3      (p-03 is currently a tombstone)
activePaidPayments = 2      (p-01, p-02)
groups             = 2
```

Never compare `revisionsApplied=7` with `sum(count)=2`, because **editing one payment repeatedly changes its single contribution**. The proper check is `sum(currentGroupCounts) == count of eligible current-rows`, not CDC message counts.

### Monitoring Drift Against Recomputation

A scheduled reconciler can read a consistent snapshot, recompute a target set of keys/days, and compare with materialized state:

| Metric | Meaning |
|---|---|
| `cdc_messages_read`, `applied`, `duplicates`, `stale`, `conflicts` | Source health and version gate |
| `groups_changed`, `before_deltas`, `after_deltas` | State churn rate |
| `current_paid_count`, `sum_group_counts` | Active payment count alignment |
| `rebuild_mismatch_count` | Keys differing between rebuild and incremental |
| `reconciliation_lag` | Distance between source snapshot and derived output |
| `checkpoint_age`, `sink_commit_failures` | Recovery/commit risk |
| `late_corrections`, `reopened_windows` | Edits arriving after publication |
| `state_size_bytes`, `queue_depth`, `processing_latency` | Memory pressure, backpressure, and timing |

For mismatches, log `paymentId/revisionId`, old/new group keys, rule version, source snapshot/offset, and error codes. Avoid logging sensitive customer info publicly.

## 18. Recommended Test Suite

| Test case | Input | Expected outcome |
|---|---|---|
| Insert `PAID` | Absent → `PAID 100` | Add `(100,1)` |
| Update amount same group | `PAID 100 → 90` | Sum drops by 10; count unchanged |
| Status upgrade | `PENDING → PAID 70` | Sum +70, count +1 |
| Status downgrade from `PAID` | `PAID → CANCELLED` | Subtract old contribution |
| Change customerId | `c-01 → c-02` | Retract old group, add new group |
| Change eventTime past VN midnight | 16:55Z → 17:05Z | Shift from day 28 to 29 |
| DELETE `PAID` payment | Active row → tombstone | Retract contribution; keep delete version |
| DELETE `PENDING` row | Non-contributing → tombstone | Totals unchanged; current state updated |
| Replay same version & payload | `v2` twice | Adjusts only once |
| Stale arrives after newer revision | `v2` then `v1` | `v1` does not overwrite |
| Same version, different payload | `v2 amount=90` and `v2 amount=95` | Raise conflict |
| Delete then replay old UPSERT | `v3 DELETE` then `v2 UPSERT` | No resurrection |
| Concurrent updates across keys | Multiple distinct payments concurrently | No lost updates |
| Correction drops count to 0 | Delete last payment in group | Delete group / no divide-by-zero avg |
| Join reference update | Customer changes region | Region report adjusts accurately |
| Partial/delta replayed after checkpoint failure | Same revision redelivered | No double addition/subtraction |
| Closed window receives correction | Late-edited event | Follows reopen/correction/reject policy, never silent drop |
| Reorder revisions across distinct IDs | Independent streams | Final snapshot matches rebuild once versions complete |
| Invalid record | Bad amount scale, missing key | State unchanged, error reported |

To test more cases, generate small synthetic datasets with increasing versions and `UPSERT/DELETE` actions, maintain an independent **oracle current-map**, and compare incremental results against rebuilds. Vary batch splits, replay random revisions, and permute delivery order across distinct payments while respecting version and conflict assumptions.

## 19. Practical Workflow for Designing Incremental Updates

1. **Define source of truth:** current-row, immutable event log, or ledger? Decide whether `UPDATE/DELETE` are valid or new adjustment entries are required.
2. **Define derived outputs:** group keys, values, time semantics, windows, eligibility rules, and output ordering.
3. **Lock down change protocol:** full after-image, before/after, delta, delete, IDs, and version/commit sequence. Handle conflicts, replays, and late arrivals.
4. **Retain required state:** before-images by ID, group memberships, partial state, reverse join indexes; align TTLs with replay horizons.
5. **Design adjustments:** retract old contributions and add new ones; for non-invertible aggregates, index or recompute affected groups.
6. **Protect consistency:** per-ID locking, transactions/checkpoints, delta idempotency, versioned sinks, and controlled publication.
7. **Specify time policies:** event time, timezone, windows, watermarks, allowed lateness, and closed periods.
8. **Reconcile independently:** rebuild from current snapshots, compare per group, count, sum, and error logs; record rule/schema/reference metadata.
9. **Measure efficiency:** affected groups per correction, CPU, I/O, state size, checkpoint cost, lag, and backfill rate.

A reliable incremental design does more than run fast: it answers **"where was the old contribution, which revision is authoritative, which groups moved, and how do we prove the final output is right?"**.

## 20. Practice Exercises

**Exercise 1 — Hand-trace deltas.** Payment `p-10` starts as `PAID 200.00` for `c-01` on 28/11. A correction edits amount to 175.00, customer to `c-02`, and date to 29/11. List all `(sum,count)` deltas for old and new groups. If `p-10` was the old group's only payment, what happens to the old summary row?

**Exercise 2 — Java 17 testing.** Extend `IncrementalCorrectionExample` to generate 1,000 payments with increasing revisions, some tombstones, and day/customer edits. After each revision, compare `snapshot()` with `rebuild()`. Inject duplicates, stale events, and conflicts, verifying only conflicts throw.

**Exercise 3 — COUNT(DISTINCT).** Multiple transactions per `customerId` share a `promotionCode`. Design state to count distinct promotion codes per day; when deleting a transaction, when can the distinct count decrement? Explain why a plain `Set` without reference counts fails.

**Exercise 4 — Reference data joins.** A report sums `PAID` revenue by `customer.region`. Customer `c-01` moves from `HN` to `HCM` while no payments change. Propose a reverse index or customer-level pre-aggregation, and describe the deltas across both regions. Contrast reporting by current region vs. region at purchase time.

**Exercise 5 — Streaming and windows.** `p-01` sits in `[10:00,10:05)`, then an edit moves it to `[10:05,10:10)` after the first window emitted. Design handling using watermarks, allowed lateness, TTL, upsert/retraction, and period-close rules for very late edits.

**Exercise 6 — Failure recovery.** A worker updated group A's total yet failed before updating group B and saving its checkpoint. Explain why drift occurs, then design atomic commits, transactional outbox, or idempotent replays to keep results consistent on restart.

**Exercise 7 — Incremental batch.** Two snapshots differ on 300 payments out of 10 million. Design how to isolate changed scope, retrieve before/after images, mark all old/new keys, and recompute locally. Explain how to verify no corrections at watermark/high-water boundaries were missed.

### Takeaways

**When source data is corrected, updating derived results must replace old contributions with new ones — never stack edits onto existing totals.** Retain before-images or recompute mechanisms, manage versions/tombstones to block replays and out-of-order arrivals, update both old and new group keys, and protect state/sinks with checkpoints and idempotency. Incremental results are trustworthy only when reconcilable against rebuilding from current sources under identical data, time, and version contracts.
