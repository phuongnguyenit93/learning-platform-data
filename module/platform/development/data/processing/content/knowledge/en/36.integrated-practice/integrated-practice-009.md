# Reconciling Incremental Processing Against Full Recomputation

## 1. Integrated Practice Problem

In the **Integrated Practice** chapter of the **DATA_PROCESSING** module, we have built pipelines for normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API. Systems must also handle batch, streaming, state, time windows, backpressure, and error recovery. A critical requirement before trusting production outputs is **proving that incremental processing never drifts from full recomputation over the source data**.

Suppose a revenue report is aggregated by category:

- **Full recomputation:** read a source snapshot, apply all rules, and recompute total revenue from scratch.
- **Incremental processing:** maintain existing result state and apply only changes since the previous checkpoint.

The two approaches differ sharply in cost. Full recomputation is simpler to reason about but consumes heavy I/O and CPU on large datasets. Incremental processing avoids redundant work but must handle updates, deletions, duplicate deliveries, event ordering, reference-data versions, and crash state recovery.

Example initial data:

| Record | Category | Amount (cents) | Included in total? |
| --- | --- | ---: | --- |
| A | `food` | 1.000 | Yes |
| B | `BOOKS` | 300 | Yes |
| C | `food` | 500 | Yes |
| D | `food` | -200 | No, due to `amount > 0` filter |

Initial result is `FOOD=(count=2,sum=1.500)`, `BOOKS=(count=1,sum=300)`.

Then the source emits changes:

1. A is updated from 1.000 to 1.200.
2. B is deleted.
3. C moves from FOOD to TECH, keeping amount 500.
4. E is added with FOOD=400, then updated to 0.
5. D is updated from -200 to 200.
6. Some events for A/B are redelivered or arrive late.

The expected final result is **`FOOD=(count=2,sum=1.400)`, `TECH=(count=1,sum=500)`**. A naive pipeline that only adds incoming amounts fails because it never subtracts the old contributions of A, B, C, and E.

**Learning objectives:** define the reconciliation contract, design state updates that can reverse prior contributions, write a Java 17 program comparing incremental vs. full recomputation at every step, diagnose mismatches, and establish a safe remediation workflow without data loss or duplicate publications.

## 2. Stating the Property to Verify

Let:

- `S_t`: the authoritative source state **right at point t** (a logical data snapshot, not the raw delivery log).
- `F(S_t, V)`: full recomputation over snapshot `S_t`, using rules and reference data version `V`.
- `I_t`: incremental processor state after applying confirmed changes up to the same point `t`.
- `finish(I_t)`: projects accumulated state into the business result to compare.

Core proposition:

```text
finish(I_t) == F(S_t, V)
```

Here `==` means **equivalence under the business contract**, not necessarily identical `HashMap` entry order or bit-identical floating-point representation.

For the comparison to be valid, both branches must align on:

1. **Input scope:** snapshot ID, partition set, high-watermark/offset, transaction sequence, or cut-off.
2. **Business logic:** normalization/filter versions, null handling, error classification, rounding rules, time zones, and window definitions.
3. **Reference data:** join table version or matching snapshot policy.
4. **Output grain:** keys, windows, output revisions, counts, and sums of the right type; distinguish publication attempts from active values.
5. **Consistent state:** committed progress, state store, and sink corresponding to the exact same completion boundary.

If the incremental branch processed up to offset 200 while the recomputation snapshot stops at offset 180, outputs will diverge **even if both algorithms are bug-free**. That is a reconciliation design error, not proof of a business-logic bug.

```mermaid
flowchart TD
    S["Snapshot S_t and config V"] --> F["Full recompute F(S_t, V)"]
    S --> C["Change stream / CDC up to same cutoff t"]
    C --> I["Apply delta onto state I_t"]
    I --> O["finish(I_t)"]
    F --> R{"Compare by key, value, version"}
    O --> R
    R -->|"Equal"| P["PASS: reconciliation"]
    R -->|"Diverge"| D["Diff → lineage, offset, rule, join, state"]
```

The CDC stream in the diagram represents changes *consistent* with the source snapshot; do not assume every source supports reading a snapshot and CDC at an exact consistent cut-off out of the box. Establishing that boundary depends on the source's protocol.

## 3. Choosing the Right Incremental Update Model

Not every pipeline shares the same update semantics.

| Source / workload type | Update strategy | Requirements for accurate reconciliation |
| --- | --- | --- |
| **Append-only** | Add new records only | Source truly never edits/deletes; guard against duplicate deliveries |
| **Upsert (full-row replacement)** | Subtract old contribution, add new contribution | Know prior state and have a stable row key |
| **Delete** | Remove row from active state and subtract contribution | Tombstone/version so stale events cannot resurrect the row |
| **Field-level delta CDC** | Apply per-field changes | Ordering/versions and before/after images or full state reconstruction |
| **Join with time-varying reference table** | Recompute affected outputs | Lineage/reverse index or snapshot policy |
| **Windowed with late data** | Update/retract window outputs | Explicit watermarks, allowed lateness, and revisions |
| **Batch backfill or rule change** | Rebuild affected partitions or full dataset | Pin rule version and data cut-off per comparison |

This exercise uses **full-row upsert + delete** with per-key monotonic `version`. This clearly illustrates "subtract old, add new" and verifies directly against a current snapshot. Do not apply the exact same logic blindly to unordered deltas like `INCREMENT_BALANCE_BY(10)` or `SET_FIELD_X`; those delta types require different contracts.

### 3.1. Local Contributions and Contribution Reversal

For a positive `amount`, a record contributes to group `category`:

```text
contribution(sale) = (count=1, amountCents=amount)
```

If non-positive under the **illustrative rules**, the record contributes nothing:

```text
contribution(sale) = (count=0, amountCents=0)
```

When a row transitions `old -> new`, the exact update is:

```text
aggregate := aggregate - contribution(old) + contribution(new)
```

On category change, subtract from **the old group key** and add to **the new group key**. On deletion, only subtract the old contribution. When transitioning from `amount=0` to positive, the record begins contributing and increments `count`. When transitioning from positive to non-positive, the prior contribution must be retracted.

"Subtracting the old contribution" is possible only if state retains enough information about the prior row. Holding only a running group total without knowing what each record contributed prevents subtracting the right amount on edits or deletions.

## 4. State Design and Idempotency

An incremental pipeline minimally needs three pieces of state:

| State | Key | Purpose |
| --- | --- | --- |
| `currentRows` | `recordId` | Active row for determining old and new contributions |
| `lastVersion` | `recordId` | Last applied version; retained even after deletion |
| `aggregate` | `groupKey` | Incremental aggregated results (`count`, `sum`) |

Use `recordId` as the logical business key, while `attemptId` tracks only technical retries. An event may be delivered multiple times due to worker retries, lost ACKs, or rebalances. If `version` has already been applied, subsequent deliveries must **leave results unchanged**.

Example:

```text
A@v2 UPSERT amount=1200  -> apply
A@v2 UPSERT amount=1200  -> replay, ignore
B@v2 DELETE              -> subtract contribution and retain tombstone version=2
B@v1 UPSERT amount=300   -> arrives late, does not resurrect B
```

Retaining `lastVersion` after deletion is crucial. Deleting B's version history lets a late `UPSERT B@v1` accidentally recreate B. In production, tombstone/version retention must outlast the window during which stale events can still be replayed, or use controlled snapshot/replay boundaries.

**Not all versions are comparable.** This example assumes per-key ordered, monotonically increasing versions. If a source has only unordered timestamps, or multiple writers emit conflicting updates, use sequence/transaction ordering, conflict resolution, or a contract tailored to that source.

### 4.1. Updates Require an Atomic Boundary

Updates to `currentRows`, `lastVersion`, `aggregate`, and checkpoints must be consistent. Crashing after subtracting the old contribution but before adding the new one, or advancing offsets before persisting state, causes reconciliation drift on restart.

In the Java code below, operations run **sequentially in one JVM**, computing a candidate `aggregate` before swapping the in-memory reference. That illustrates logic clearly, **not durable transactional guarantees**. Production systems need recoverable state stores/transactions/checkpoints, plus idempotency for external sink side effects.

## 5. Building Two Independent Reconciliation Branches

A common mistake is computing `fullRecompute` from the very `aggregate` under test. The two branches are then coupled and can **fail together silently**.

In practice, design:

- **Reference branch (authoritative snapshot):** reflects source state at a cut-off; recomputes from **all current source rows** using the Java Stream API.
- **Incremental branch:** consumes the change stream, retains old rows/versions, and applies exact deltas to aggregates.
- **Reconciler:** compares key sets, counts, and sums; records step-by-step outcomes; includes at least one fixture with a hand-calculated answer.

The Java example simulates the source snapshot with a separate `SourceSnapshot` class. That is an **in-memory logical oracle**, not a real database snapshot. In production, obtain the source snapshot from a system guaranteeing consistent read points rather than assuming a CDC stream and DB query always align automatically.

## 6. Complete Java 17 Example: Incremental vs. Full After Every Change

This standalone **Java 17+** program uses `record`, `Map`, `List`, `Collectors.groupingBy`, and `Collectors.reducing`. Money is represented in **whole cents** so addition and subtraction stay exact without floating-point drift.

Key points:

- `SourceSnapshot` applies event versions to maintain a logical source snapshot, then **recomputes from scratch using the Stream API**.
- `IncrementalView` tracks active rows and aggregates, **retracting old contributions and adding new ones**.
- `reconcile` runs after **every single event**, comparing incremental against full recompute.
- The fixture tests insert/upsert, delete, group changes, filter-boundary crossings, duplicates, and stale events.
- The final answer is checked against hand-calculated figures so shared bugs cannot pass undetected.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class IncrementalFullReconciliationDemo {
    enum Kind { UPSERT, DELETE }

    record Sale(String id, String category, long amountCents) {}

    record Change(String id, long version, Kind kind, Sale sale) {
        Change {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(kind, "kind");
            if (id.isBlank() || version <= 0) {
                throw new IllegalArgumentException("Invalid change key/version");
            }
            if (kind == Kind.UPSERT &&
                    (sale == null || !id.equals(sale.id())
                        || sale.category() == null)) {
                throw new IllegalArgumentException(
                    "UPSERT needs complete matching row");
            }
            if (kind == Kind.DELETE && sale != null) {
                throw new IllegalArgumentException(
                    "DELETE must not contain a row");
            }
        }

        static Change upsert(long version, Sale sale) {
            return new Change(sale.id(), version, Kind.UPSERT, sale);
        }

        static Change delete(String id, long version) {
            return new Change(id, version, Kind.DELETE, null);
        }
    }

    record Totals(long count, long amountCents) {
        static final Totals ZERO = new Totals(0L, 0L);

        Totals plus(Totals other) {
            return new Totals(
                Math.addExact(count, other.count),
                Math.addExact(amountCents, other.amountCents)
            );
        }
    }

    static String groupKey(Sale sale) {
        return sale.category().strip().toUpperCase(Locale.ROOT);
    }

    static boolean accepted(Sale sale) {
        return sale.amountCents() > 0;
    }

    // Reference branch: maintains source snapshot and recomputes from scratch.
    static final class SourceSnapshot {
        private final Map<String, Sale> rows = new HashMap<>();
        private final Map<String, Long> versions = new HashMap<>();

        void reflect(Change change) {
            long previousVersion = versions.getOrDefault(
                change.id(), 0L);
            if (change.version() <= previousVersion) {
                return; // Retry or stale update; snapshot unchanged.
            }
            if (change.kind() == Kind.DELETE) {
                rows.remove(change.id());
            } else {
                rows.put(change.id(), change.sale());
            }
            versions.put(change.id(), change.version());
        }

        Map<String, Totals> fullRecompute() {
            return rows.values().stream()
                .filter(IncrementalFullReconciliationDemo::accepted)
                .collect(Collectors.groupingBy(
                    IncrementalFullReconciliationDemo::groupKey,
                    Collectors.reducing(
                        Totals.ZERO,
                        sale -> new Totals(1L, sale.amountCents()),
                        Totals::plus
                    )
                ));
        }

        int currentRowCount() {
            return rows.size();
        }
    }

    // Branch under test: updates aggregates via deltas.
    static final class IncrementalView {
        private final Map<String, Sale> currentRows = new HashMap<>();
        private final Map<String, Long> lastVersion = new HashMap<>();
        private Map<String, Totals> aggregate = new HashMap<>();

        // direction = -1: retract contribution; +1: add contribution.
        private static void adjust(
                Map<String, Totals> target,
                Sale row, int direction) {
            if (row == null || !accepted(row)) return;

            String group = groupKey(row);
            Totals delta = new Totals(
                direction,
                Math.multiplyExact(row.amountCents(), direction)
            );
            Totals next = target
                .getOrDefault(group, Totals.ZERO)
                .plus(delta);

            if (next.count() < 0 || next.amountCents() < 0) {
                throw new IllegalStateException(
                    "Inconsistent aggregate: " + group);
            }
            if (next.count() == 0L) {
                if (next.amountCents() != 0L) {
                    throw new IllegalStateException(
                        "Non-zero sum with zero count");
                }
                target.remove(group);
            } else {
                target.put(group, next);
            }
        }

        boolean apply(Change change) {
            long previousVersion = lastVersion.getOrDefault(
                change.id(), 0L);
            if (change.version() <= previousVersion) {
                return false; // Do not double-apply contribution.
            }

            Sale previous = currentRows.get(change.id());
            Sale replacement =
                change.kind() == Kind.UPSERT ? change.sale() : null;

            // Compute on a draft map before replacing in-memory state.
            Map<String, Totals> candidate = new HashMap<>(aggregate);
            adjust(candidate, previous, -1);
            adjust(candidate, replacement, +1);

            aggregate = candidate;
            if (replacement == null) {
                currentRows.remove(change.id());
            } else {
                currentRows.put(change.id(), replacement);
            }
            // Retain version even after DELETE (tombstone).
            lastVersion.put(change.id(), change.version());
            return true;
        }

        Map<String, Totals> view() {
            return Map.copyOf(aggregate);
        }

        int currentRowCount() {
            return currentRows.size();
        }
    }

    static void reconcile(
            int step, Change change,
            SourceSnapshot source, IncrementalView incremental) {
        Map<String, Totals> expected = source.fullRecompute();
        Map<String, Totals> actual = incremental.view();

        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Mismatch after step " + step
                + ", change=" + change.id() + "@v"
                + change.version()
                + ", expected=" + new TreeMap<>(expected)
                + ", actual=" + new TreeMap<>(actual)
            );
        }
        if (source.currentRowCount()
                != incremental.currentRowCount()) {
            throw new AssertionError("Source row count mismatch");
        }
    }

    public static void main(String[] args) {
        List<Change> changes = List.of(
            Change.upsert(1, new Sale("A", "food", 1000)),
            Change.upsert(1, new Sale("B", "BOOKS", 300)),
            Change.upsert(1, new Sale("C", "food", 500)),
            Change.upsert(1, new Sale("D", "food", -200)),

            Change.upsert(2, new Sale("A", " food ", 1200)),
            Change.delete("B", 2),
            Change.upsert(2, new Sale("C", "tech", 500)),
            Change.upsert(1, new Sale("E", "FOOD", 400)),

            // At-least-once: replay exact update A@v2.
            Change.upsert(2, new Sale("A", " food ", 1200)),
            // B@v1 arrives after B@v2 DELETE: tombstone prevents resurrection.
            Change.upsert(1, new Sale("B", "BOOKS", 300)),

            Change.upsert(2, new Sale("E", "FOOD", 0)),
            Change.upsert(2, new Sale("D", "FOOD", 200))
        );

        SourceSnapshot source = new SourceSnapshot();
        IncrementalView incremental = new IncrementalView();
        int applied = 0;
        int skipped = 0;

        for (int i = 0; i < changes.size(); i++) {
            Change change = changes.get(i);
            source.reflect(change);
            if (incremental.apply(change)) {
                applied++;
            } else {
                skipped++;
            }
            reconcile(i + 1, change, source, incremental);
        }

        // Fixed oracle independent of both algorithms.
        Map<String, Totals> knownAnswer = Map.of(
            "FOOD", new Totals(2L, 1400L),
            "TECH", new Totals(1L, 500L)
        );
        if (!knownAnswer.equals(source.fullRecompute())
                || !knownAnswer.equals(incremental.view())) {
            throw new AssertionError("Fixture result is wrong");
        }
        if (applied != 10 || skipped != 2
                || source.currentRowCount() != 4) {
            throw new AssertionError("Wrong transition/attempt counts");
        }

        System.out.println("events=" + changes.size()
            + " applied=" + applied + " skipped=" + skipped);
        System.out.println("currentRows=" + source.currentRowCount());
        System.out.println(
            "totals=" + new TreeMap<>(incremental.view()));
        System.out.println("PASS: incremental == full at every step");
    }
}
```

Expected output:

```text
events=12 applied=10 skipped=2
currentRows=4
totals={FOOD=Totals[count=2, amountCents=1400], TECH=Totals[count=1, amountCents=500]}
PASS: incremental == full at every step
```

Run with JDK 17+ in a practice folder with the matching filename:

```text
javac IncrementalFullReconciliationDemo.java
java IncrementalFullReconciliationDemo
```

### 6.1. Analyzing Tricky Cases in the Fixture

| Event | Naive incremental bug | How the example handles it |
| --- | --- | --- |
| A from 1.000 to 1.200 | Adds 1.200 while keeping 1.000 | Subtracts 1.000, adds 1.200 |
| B deleted | Fails to remove contribution | Subtracts 300 and keeps `lastVersion[B]=2` |
| C changes FOOD to TECH | Leaves C in FOOD | Subtracts 500 from FOOD, adds 500 to TECH |
| E from 400 to 0 | Retains contribution even though excluded by filter | Subtracts 400, adds no new contribution |
| D from -200 to 200 | Skipped because previously excluded | Adds 200 contribution once passing filter |
| A@v2 redelivered | Adds 1.200 again | Ignored because version already applied |
| B@v1 arrives after DELETE@v2 | Falsely resurrects B | Ignored due to tombstone version |

`SourceSnapshot.reflect` and `IncrementalView.apply` use **two distinct computation strategies**: the reference branch scans current rows and groups via collector; the incremental branch updates the map by delta. Both still share **business definitions** for group keys and filters, which is why a hand-calculated fixture oracle and standalone tests for `groupKey`/`accepted` remain necessary. In production, the full branch should read from the authoritative source rather than reconstructing solely from the same event stream under test.

### 6.2. Program Limitations

- This is an **in-memory sequential** simulation. `Map.copyOf`, `HashMap`, and assigning `aggregate=candidate` do not survive crashes or coordinate across multiple JVMs.
- `version` increases per key and `UPSERT` replaces **the entire row**, not a single-field patch; late events are dropped under *last version wins*.
- It does not simulate invalid parsing, quarantine, multi-system transactions, changing reference sources, many-to-many joins, windows, or asynchronous outputs. Those require extended tests.
- In the example, `Totals` stores count and sum. If `average` is needed, compute `sum/count` **after finishing updates**, never by averaging per-batch averages.
- `Math.addExact` and `Math.multiplyExact` expose integer overflow. When production scale exceeds `long`, change the numeric type or domain limits per business rules.
- Running `reconcile` after every event suits small fixtures; on large stores, sample, reconcile by partition/window, or run full recomputation periodically against a pinned snapshot.

## 7. How to Compare Outputs Without False Positives or False Negatives

### 7.1. Comparing Keys, Counts, and Values

For totals keyed by `(category, window)`, every output record should have a normalized key. The comparator must detect:

- **Missing keys:** keys present in full but absent in incremental.
- **Unexpected keys:** keys present in incremental but absent in full.
- **Value mismatch:** same key with differing count, sum, or other fields.
- **Duplicate output:** one logical key appearing multiple times in the sink even if the state map holds one entry.
- **Version mismatch:** the two branches used different revisions/commits/cutoffs or different rule versions.

When outputs are an unordered `List`, do not compare only `Set`: that hides multiplicity. Build a multiset `Map<Row, Long>` or canonicalize outputs by key + version. When order is part of the contract, compare order explicitly.

With floating-point `double`, merge order can alter the trailing digits due to rounding. Specify an explicit tolerance per business rules; for money, prefer integer cents or `BigDecimal` with fixed precision and rounding. Never accept arbitrary tolerances just to mask an incremental calculation bug.

### 7.2. Distinguishing Data Divergence from Publication State Divergence

Suppose incremental state computed `sum=1400`, yet the sink has not committed the update. Comparing **internal state** against full PASSES, while comparing the **published report table** against full FAILS. These are two distinct checks:

```text
internal_state_at_checkpoint  vs  full_recompute_at_checkpoint
published_sink_at_commit      vs  expected_published_view_at_commit
```

Store `checkpointId`, `outputRevision`, or `sinkCommitId` accordingly. A lost ACK can cause the same update to be resent: if the sink lacks key+revision idempotency/upserts, the target table may hold duplicate rows even when internal state is accurate.

### 7.3. Minimal Diff Report

A reconciliation report should include:

```json
{
  "runRef": "recon-042",
  "snapshotRef": "source-snapshot-2026-11-29",
  "rulesetVersion": "sales-v7",
  "referenceSnapshot": "customers-s42",
  "groupKeyVersion": "category-normalize-v3",
  "sourceCutoff": "partition-0:offset-120",
  "comparedGroups": 250,
  "missingGroups": 1,
  "unexpectedGroups": 0,
  "valueMismatches": 2,
  "status": "FAILED"
}
```

Values in this JSON are **illustrative only**. Never attach emails, account numbers, or raw payloads to metric labels or reconciliation logs. When investigating a specific row, store access-controlled references rather than copying sensitive data to dashboards.

## 8. When Divergence Occurs: Isolating Root Causes by Layer

An effective debugging workflow traces from data boundaries down to computation:

| Symptom | Common hypothesis | Check to run |
| --- | --- | --- |
| Many keys lower than full | Missed changes, checkpoint ahead of state, dropped batch | Compare high-watermark, input manifest, lag, and checkpoint |
| Total higher than full on one key | Replay double-counted, failed to retract old value | Inspect contribution ID, version, update count |
| Old key remains and new key also appears | Group change only added to new key | Inspect before/after state of the same `recordId` |
| Deleted record still appears | Missing tombstone or stale event resurrected it | Verify `lastVersion` retained post-delete |
| Only certain groups differ after rule update | Incremental used a different ruleset than full | Pin ruleset, normalization, locale, filter |
| Divergence after dimension update | Incremental did not reprocess affected facts | Compare reference snapshot and join lineage |
| Errors near time boundaries | Timezone, watermark, or window-policy mismatch | Compare event time, cutoff, allowed lateness |
| Internal full and incremental match, sink wrong | Publish retry, revision, or ACK inconsistency | Inspect output keys, sink commits, outbox, dedup |
| Divergence after restart/rescale | State/checkpoint out of sync, lost or replayed events | Inspect state snapshots, checkpoints, epochs, replay logs |
| Tiny discrepancies with `double` | Addition order or rounding drift | Check tolerance and numeric policy |

**Never patch incremental totals with a manual adjustment number** before understanding the root cause and recording an audit trail. A manual patch may make current numbers match full while causing future updates to subtract/add against corrupted state.

### 8.1. Narrowing Divergence by Scope Reduction

On large datasets, reconcile hierarchically:

1. Compare `rowCount`, group key count, and total volume at the same cut-off.
2. Compare checksums/totals by partition or key range to localize the diverging slice.
3. Within that slice, compare each group key and accumulator field.
4. Trace lineage from the output key back to contributing `recordId` values.
5. Replay a small event subset with full `before/after` images, versions, and checkpoints in a test environment.
6. Run the oracle to recompute just that slice and pinpoint the faulty transformation.

Checksums only help localize discrepancies; matching hashes do not guarantee full data equality, and inconsistent serialization/key ordering can trigger false positives. If using checksums, canonicalize key order, numeric formats, nulls, and encoding first.

## 9. Reconciling in Batch and Streaming

### 9.1. Incremental Batch by Segment

Suppose batch 1 processed file A, followed later by files B and C. Computing deltas only on B/C is accurate **only if** the source is truly append-only or edits/overwrites are explicitly represented. If file B is silently replaced, processing only "new files" will never retract old contributions.

A batch manifest should record:

- `snapshotId` or `fileId`/checksum of each data segment;
- lists of added, replaced, or deleted files;
- duplicate-record handling rules;
- `batchId`, `pipelineVersion`, `rulesetVersion`;
- state and result commit markers.

Run full reconciliation against a locked manifest rather than scanning a folder being mutated concurrently and calling it a snapshot.

### 9.2. Streaming by Offset/Checkpoint

In streaming, there is no "entire dataset" if the source is unbounded. Choose a **closed boundary**: offsets up to `o`, transactional snapshots, or watermark-closed windows.

For Kafka consumers, committed offsets typically represent **the next offset to read**; if code tracks `lastProcessedOffset`, convert transparently to avoid off-by-one errors. For instance, finishing offset 100 means Kafka commits 101, while a record-level report may log `lastProcessed=100`.

If offsets 101 and 103 finished while 102 is still pending, a contiguous-prefix checkpoint must never advance to 104 just because 103 completed. Reconciliation must account for in-flight records and replays rather than treating a live stream like a closed batch.

### 9.3. Windows with Late Events

Windowed totals should be keyed by `(groupKey, windowStart, windowEnd, revision)` or an equivalent contract. Both branches must agree on:

- event time vs. processing time;
- time zone and half-open windows `[start,end)`;
- watermarks and allowed lateness;
- whether published windows may be amended;
- how output updates/retractions are represented.

For instance, an event at `10:04:59` belongs to `[10:00,10:05)`, whereas `10:05:00` belongs to `[10:05,10:10)`. Comparing an incremental branch before a late event arrives against a full recompute that already includes it creates a timing skew, not necessarily an algorithm bug.

### 9.4. Joining with Changing Reference Data

If revenue groups by customer segment, a transaction can change groups even when **the transaction record itself never changed**, simply because the customer's segment updated from STANDARD to VIP.

Two distinct policies:

1. **As-of join:** preserve the segment effective at transaction time using reference history.
2. **Current-snapshot join:** aggregate using the segment in the current customer snapshot.

Pick and document one policy. For current-snapshot joins, consuming transaction CDC alone **is insufficient**; when a dimension updates, affected transactions must be reprocessed or tracked via materialized views with reverse dependencies. For as-of joins, retain time-effective dimension history to resolve the right row.

A reconciliation suite testing only new fact events while ignoring dimension updates can PASS on simple fixtures and FAIL when reference data changes in production.

## 10. Recovering When Reconciliation Detects Drift

Never overwrite user-facing production tables directly with an in-progress recomputation. Design a safe recovery flow:

```mermaid
flowchart TD
    A["Detect mismatch at cutoff C"] --> B["Freeze input snapshot, ruleset, reference"]
    B --> D["Run full recompute into isolated staging"]
    D --> E["Compare and check schema, count, hash, lineage"]
    E --> G{"Criteria met?"}
    G -->|"No"| H["Keep current output, investigate"]
    G -->|"Yes"| J["Swap revision/manifest atomically"]
    J --> K["Sync incremental checkpoint and state"]
    K --> L["Resume CDC after cutoff C"]
```

A safe remediation procedure:

1. **Freeze scope:** record snapshot, cutoff, ruleset, reference snapshot, schema, and code version; never change multiple variables at once.
2. **Separate compute bugs from publish bugs:** compare incremental state, source snapshot, current sink, and commit markers.
3. **Recompute in staging:** avoid disrupting active reports; run invariant checks and per-key comparisons.
4. **Publish by revision:** where supported, swap pointers/manifests or table versions atomically. `atomic swap` support depends on the storage engine—never assume every store supports it.
5. **Sync state and checkpoints:** never publish a new full snapshot while leaving incremental state on the old version. Rebuild state as of cutoff C and replay CDC from after C if needed.
6. **Re-verify:** reconcile subsequent checkpoints and monitor duplicate outputs, lag, retries, and drift to confirm the discrepancy does not recur.
7. **Log audit trail:** root cause, blast radius, old/new revisions, operator, and remediation timestamp.

If the source does not retain history long enough to replay from C, recovery may require a fresh snapshot paired with a gapless CDC handoff mechanism. Never bridge that gap by reading "whatever changes happen to be around" and assuming consistency.

## 11. Automated Testing and Operational Monitoring

### 11.1. Change-Sequence Test Fixtures

The test suite should cover at least:

| Test case | Condition | Expected |
| --- | --- | --- |
| Positive insert | Key does not exist | `count` +1, `sum` increases accordingly |
| Amount update | Both old and new positive | Subtract old, add new |
| Group key change | FOOD → TECH | Old group decreases, new group increases |
| Update crossing out of filter | Positive → 0/negative | Contribution retracted; current row still stored |
| Update crossing into filter | 0/negative → positive | Begins contributing to totals |
| Delete | Existing row present | Retract contribution, record tombstone/version |
| Duplicate event | Same key + version | State and totals unchanged |
| Stale event | Lower version after delete | Deleted row does not resurrect |
| Crash restart | Unacknowledged replay | No duplicate contributions |
| Overflow / invalid schema | Out of bounds or unparseable | No half-committed state; errors classified properly |
| Grouping / join | One-to-many, many-to-one | Output matches contract, full lineage |
| Window late event | Near boundary or late | Matches revision and watermark policy |

Extend with **property-based testing**: randomly generate valid insert/upsert/delete sequences, replays, and permitted reorderings, verifying incremental against full at every step. Save the random seed on failures to reproduce minimal counterexamples.

**Important note:** testing `UPSERT@v3` before `UPSERT@v2` works in this example because it uses **full-row replacement** prioritizing the highest version, so v3 wins. However, for **additive deltas** or order-dependent patches, skipping v2 loses required effects. Tests must reflect the actual source contract rather than forcing last-write-wins onto every CDC format.

### 11.2. Metrics and Alert Thresholds

| Metric | Meaning | Diagnostic hint |
| --- | --- | --- |
| `reconcile_runs_total` by outcome | Reconciliation run counts and statuses | Detects stalled reconciliation schedules |
| `reconcile_mismatched_groups` | Group keys with discrepancies | Scopes impact |
| `reconcile_missing_keys` | Groups present only in full | Lost updates or join bugs |
| `reconcile_extra_keys` | Groups present only in incremental | Missing retractions, stale state |
| `reconcile_amount_delta` | Total discrepancy in business units | Quantifies drift; handle signs and overflow |
| `checkpoint_lag` | Lag behind source cut-off | Indicates why comparison or publication should wait |
| `duplicate_event_attempts_total` | Replays detected | Monitors at-least-once / retry pressure |
| `late_events_total` | Late-arriving events | Checks watermark/window policies |
| `state_restore_duration` | Time to restore state | Tracks restart/rescale impact |
| `sink_commit_failures_total` | Publication commit errors | Separates sound computation from broken publishing |

Never put `recordId`/emails into metric labels due to sensitive data risks and high cardinality. For drill-downs, store access-controlled diffs tagged by `runRef`, `snapshotRef`, `groupRef`, and reason codes.

Set thresholds according to pipeline type. In monetary systems using integer cents and closed input sets, the expected discrepancy is typically **zero**. In approximate systems like distinct sketches or floating point, define explicit error contracts; never use `epsilon` to mask dropped rows or idempotency bugs.

## 12. Common Anti-Patterns to Watch For

| Anti-pattern | Why it fails | Fix |
| --- | --- | --- |
| `sum += newAmount` on UPSERT | Fails to subtract old contribution | Store before-image/state; subtract old + add new |
| Deleting `lastVersion` on DELETE | Old events can resurrect deleted records | Tombstone/version retention |
| Comparing incremental offset 200 vs. full offset 180 | Different input scopes | Align on the exact same snapshot/cutoff |
| Comparing only system-wide grand total | Opposite errors across groups cancel out | Compare per key, count, sum, revision |
| Computing full from the aggregate map itself | Oracle is not independent | Read source snapshot and recompute from source rows |
| Treating duplicate attempts as new records | Replays double-count | Idempotency by input key/version |
| Processing only fact CDC when dimensions change | Joins/outputs remain tied to stale dimensions | Track reverse dependencies or rebuild affected slices |
| Ignoring pending/uncertain ACKs | Internal state and sink diverge | Separate committed state, published sink, retry/reconcile |
| Hand-patching production totals directly | Subsequent deltas drift further | Staging + revision + consistent state/checkpoint |
| Comparing `HashMap.toString()` | Map iteration order is unspecified | Compare key sets and values semantically |
| Using `double` while demanding bit-exactness | Addition order alters floating-point results | Define tolerance or use exact numeric types |
| Raising parallelism without checking state | Races, duplicate writes, or reordering bugs | Keyed state, transactions, invariants, fault injection |

## 13. Extension Exercises

**Exercise A — Reconciling edits and deletes:** starting from the Java 17 program, add `F@v1` with FOOD=700 followed by `F@v2 DELETE`. Verify full equals incremental at every step and final FOOD remains 1.400.

**Exercise B — Error classification:** add validation for blank `category` and out-of-range amounts. Invalid changes must route to quarantine or technical errors per contract **without partially updating aggregates or versions**. Redesign the update transaction if needed.

**Exercise C — Catching deliberate bugs:** remove `adjust(candidate, previous, -1)` from the incremental branch. Run the fixture and identify the exact first event where `reconcile` fails. Analyze the diff by key and amount.

**Exercise D — Reconciling snapshot joins:** suppose a customer table has a `segment` field and reports group by segment. Add an event changing a customer's `segment` while transactions stay unchanged. Implement updating affected facts and prove the output matches full recompute under the same reference snapshot.

**Exercise E — Streaming and windows:** generate events with event times near 5-minute window boundaries; vary worker counts and permitted arrival orders. Compare incremental state against full recomputation **only for finalized windows** under the same watermark, while testing late events and retractions.

**Exercise F — Checkpoint recovery:** simulate a successful sink write followed by a lost ACK before checkpointing. Replay the same changes and confirm idempotency, zero duplicate outputs, and progress matching the committed scope.

## 14. Practice Completion Checklist

Before declaring an incremental pipeline trustworthy, verify:

1. A defined **snapshot/cutoff** shared by both branches.
2. A full-recomputation oracle reading from an authoritative source or independent source model.
3. Identical versions for normalization, filtering, joins, grouping/windows, nulls, time zones, and numeric precision.
4. State storing before-images, last versions/tombstones, accumulators, and checkpoints per contract.
5. Tests covering UPSERT, DELETE, group changes, filter crossings, and duplicates/retries.
6. Comparisons across every key and business field, not only grand totals or row counts.
7. Clear separation between **valid internal state** and **durably published sink results**.
8. A recovery plan for mismatches: isolate, freeze cutoff, stage recompute, verify, and publish revisions safely.
9. Metrics/alerts, logs free of sensitive data, lineage, and reproducible failure cases.
10. Tests for restarts, rebalances, late events, and schema/ruleset changes matching real operations.

**Conclusion:** incremental processing is truly reliable only when you can prove that, at **the exact same data point and business contract**, results derived from accumulated state and deltas **equal full recomputation**. That verification binds together Java Collections/Stream API, state management, streaming, joins, time windows, retries, data quality, and operational observability in DATA_PROCESSING.
