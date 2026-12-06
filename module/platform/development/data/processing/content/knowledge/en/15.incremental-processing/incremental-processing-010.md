# Reconciling Incremental Results with Full Recomputation

A revenue dashboard updates immediately as new transactions arrive without rescanning full history on every event. That is **incremental processing**: keeping current state and applying only changes. Yet if a transaction is redelivered, its amount is edited, its status flips from `PAID` to `CANCELLED`, or its timestamp shifts to another day, simple addition easily causes reports to **drift away from reality**.

To catch and repair drift, we need an independent verification path: **recompute results from a pinned source dataset**, then compare against what the incremental pipeline accumulated for **that exact same dataset and rule version**. This is **incremental-versus-recompute reconciliation**.

This lesson belongs to the **Incremental Processing** chapter of **DATA_PROCESSING**. It connects normalization, filtering, transformation, joining, grouping, and aggregation in Java Collections and the Stream API with **batch, streaming, distributed processing, state, time windows, backpressure, checkpoints, errors, and correctness verification**. The focus is designing clearly scoped reconciliation, distinguishing real drift from unsynchronized snapshots, and establishing safe recovery.

## 1. Two Paths Producing the Same Result

Suppose the target metric is **revenue of orders currently in `PAID` status**, grouped by `(businessDay, tenantId, segment)`:

- **Incremental path:** on each event, look up the order's old contribution (if any), retract it from the old group, compute the new contribution, and add it to the new group. Only affected groups update.
- **Recompute path:** read changes from a pinned source snapshot, resolve **each order's final valid version**, and rebuild all groups and totals from scratch.

```mermaid
flowchart TB
    A["Immutable event source / pinned snapshot"] --> B["Normalization and version contract"]
    B --> C["Incremental path: state + retract/add deltas"]
    B --> D["Recompute path: resolve latest state from scratch"]
    C --> E["Incremental result snapshot at cutoff"]
    D --> F["Recomputed result at same cutoff"]
    E --> G{"Compare group keys, counts, sums, and versions"}
    F --> G
    G -->|"Match"| H["Mark reconciled"]
    G -->|"Mismatch"| I["Log diff, isolate scope, repair/backfill"]
```

Do not think of recomputation as calling another `sum()` over **the very `Map` you suspect is broken**. If incremental state dropped an event, "recomputing" from that same state merely repeats the wrong answer. The reference path must start from a **more authoritative origin**, such as raw logs, CDC changelogs, source table snapshots, or versioned ledgers.

| Criterion | Incremental | Recompute |
| --- | --- | --- |
| Input per run | New changes and prior state | Source dataset within pinned scope |
| Processing cost | Typically low when few keys change | Higher; may scan full relevant history |
| Risk of cumulative drift | Yes: skips, replays, bad retractions, checkpoint skew | Yes: source or formula bugs can still exist |
| Best suited for | Continuous dashboards, stateful streaming, incremental ETL | Periodic reconciliation, backfills, post-algorithm checks |
| What must be guaranteed | Exact effect of each change and state integrity | Result over a deterministic source/version set |

**Recomputation is not automatically "absolute truth."** If both paths share a bad join key, flawed money rule, or incomplete source input, they can match while both are wrong. You also need golden-dataset tests with known answers, external source checks, and business invariants.

## 2. Mandatory Precondition: Compare Identical Data Scope

A common error is comparing streaming totals updated through 10:12 against a batch job covering up to 10:00 and declaring a "12-minute data mismatch." **Reconciliation is meaningful only when both sides share the exact same boundary.**

### 2.1. Source Scope and Cutoff

For **files or snapshots**, boundaries may be `inputSnapshot=payments@v5`, business day, and file version lists. For **logs/CDC**, boundaries are usually **offset/LSN vectors** per source or partition, not a single shared timestamp:

```text
source = payments-topic
cutoffOffsets = { partition-0: 1050, partition-1: 990 }
snapshotVersion = customer-dimension@v8
ruleVersion = revenue-v3
businessZone = Asia/Ho_Chi_Minh
outputVersion = reconcile-20261129-01
```

Across partitioned logs, "read up to offset 1050" leaves other partitions unspecified. With CDC, align initial snapshots, subsequent deltas, transaction boundaries, and source ordering semantics.

For **event time**, watermarks reflect engine assumptions about stream progress; they **do not replace** pinning the exact events included in reconciliation. A day-28 event arriving on day 29 may belong in day-28 reconciliation once present at the source.

### 2.2. Rules and Reference Data Must Match

A transaction might map to segment `VIP` in today's customer snapshot yet `NEW` in a historical snapshot. If incremental used `customers@v1` while recompute used `customers@v2`, discrepancies reflect **rule/reference drift**, not an incremental algorithm bug.

| Factor to pin | Example | What happens if unpinned? |
| --- | --- | --- |
| Raw/changelog set | File versions, CDC LSNs, or per-partition offsets | One side reads more events than the other |
| Order/event identity | `(tenantId, orderId)`, revision, eventId | Duplicates or conflated orders |
| Schema and filters | `PAID`, invalid-record rules | Both sides filter different record sets |
| Edit order/versioning | Revisions, conflict-resolution policy | Both sides pick different final states |
| Join references | Customer snapshot, effective intervals | Transactions land in different groups |
| Time | Event time, business timezone, windows | Same transaction falls into different days/windows |
| Arithmetic | Currency, scale, rounding point/mode | Sums differ despite matching counts |
| Output version | `metricVersion`, provisional/final state | Mixing old and new results |

**Comparing at the same cutoff** means more than running two jobs at the same wall-clock time. It means pinning the exact set of events and versions both may compute over. An incremental pipeline launched later might lag on one partition; without checking checkpoints, results will not match.

### 2.3. "Exact Equality" vs. "Acceptable Tolerance"?

For money using `BigDecimal`, identical units, and fixed rounding contracts, require **exact value equality** via `compareTo(...) == 0`. Record counts must match **absolutely**.

For approximate metrics like percentile sketches, HyperLogLog, or parallel `double` sums, slight variance may fall within approved tolerances. When so, specify explicitly:

```text
abs(actual - expected) <= absoluteTolerance
or
abs(actual - expected) / max(abs(expected), referenceFloor)
    <= relativeTolerance
```

Never apply one blanket tolerance across all metrics: a **1 VND** drift in a ledger is a bug needing fixing, while a 0.1% variance in an **approximate** distinct count may be valid. Tie tolerances to metric type, method, and business contract — never use them to mask logic bugs.

## 3. Correct Updates Require Knowing Prior Contributions

An edit event does not mean "add the new amount."

Example order `O1`:

| Delivery | Revision | Status | Amount VND | Business day | Correct action |
| --- | ---: | --- | ---: | --- | --- |
| Turn 1 | 1 | PAID | 1,000 | 28/11 | Add 1 transaction, 1,000 VND |
| Turn 2 | 2 | PAID | 1,200 | 28/11 | Retract 1,000, add 1,200: net delta +200 |
| Turn 3 | 2 (replay) | PAID | 1,200 | 28/11 | Leave metrics unchanged |

If order `O3` flips from `PAID 500` to `CANCELLED`, **retract 500** and **decrement count by 1**. If a timestamp edit moves `O2` from Nov 29 to Nov 28, **subtract from the Nov 29 group** and **add to the Nov 28 group**. Adding only the monetary diff without moving group keys is wrong.

Define an order state `s`'s contribution to the metric:

```text
contribution(s) =
    (groupKey(s), count=1, amount=s.amount)  if s.status = PAID
    zero contribution                        if s.status = CANCELLED
```

When replacing old state with new state:

```text
aggregate' =
    aggregate
    - contribution(oldState)
    + contribution(newState)
```

"Subtracting" and "adding" operate **per group key**; you cannot subtract old amounts from a different group when `groupKey` changes. For operations like `min/max`, distinct counts, medians, or Top-K, sums and counts alone are **insufficient** to retract extrema: maintain appropriate state or recompute affected groups.

### 3.1. One Record Differs from One Delivery Attempt

| Unit | Example | Role |
| --- | --- | --- |
| **Delivery/attempt** | Row 8 redelivered | Tracks receipts, retries, and audits |
| **Change/version** | `(T1, O1, revision=2)` | Identifies one logical modification |
| **Entity/business key** | `(T1, O1)` | Final state of one order |
| **Group key** | `(2026-11-28, T1, VIP)` | Where contributions land in reports |

The same `orderId` across different tenants represents distinct orders. Redelivering a change must not reapply it. An older revision arriving after a newer one must not overwrite state backward under highest-revision rules.

### 3.2. Decisions to Separate Cleanly

- `APPLIED`: valid change updating order state. Transitions from `PAID` to `CANCELLED` also count as applied.
- `DUPLICATE`: identical key, revision, and normalized content to the known version; produces no new contribution.
- `STALE`: revision lower than current revision; never overwrites newer state.
- `REJECTED`: violates amount, timestamp, key, or schema contracts, or lacks a customer reference in the pinned snapshot.
- `CONFLICT`: same key and revision with differing content; halt/quarantine/reconcile rather than picking randomly by arrival order.
- `PENDING`: structurally valid yet waiting on incomplete reference sources; do not misclassify as `REJECTED` without cause.

In the Java example, invalid records are excluded from the **valid change set** on both paths, so invalid revisions never overwrite previously accepted states. Financial systems may need to **block publication whenever invalid records remain**; that publication gate is separate from technical computation capability.

## 4. Reconcile Across Multiple Layers, Not Just One Grand Total

Two global sums can match even if two groups swapped amounts or one transaction vanished while another doubled. Compare layer by layer.

| Reconciliation layer | Target | What to verify |
| --- | --- | --- |
| **0. Source** | Raw snapshot, partitions/offsets | Are input sets and checksums/versions identical? |
| **1. Input decisions** | Received, applied, duplicate, stale, rejected, pending | Did every delivery get one classification with valid reason codes? |
| **2. Entity state** | Latest revision per business key | Does every order have the exact final state at cutoff? |
| **3. Contributions** | Eligible `PAID` records | Were edits/status flips/group moves retracted and added once? |
| **4. Groups** | `GroupKey -> (count,sum,...)` | Any missing groups, extra groups, or count/sum mismatches? |
| **5. Global** | Sum across all groups | Do total counts and money match total contributions? |
| **6. Published output** | Final metric table | Do versions, upserts, checkpoints, and finality states match? |

### 4.1. Comparing Over the Union of Keys

Iterate over the **union of group keys** from both sides, never solely `actual.keySet()` or keys present on one side only:

```text
allKeys = keys(incrementalResult) UNION keys(recomputedResult)

for each key in allKeys:
    if key missing on either side -> MISSING_GROUP or EXTRA_GROUP
    if count differs              -> COUNT_MISMATCH
    if amount differs             -> SUM_MISMATCH
    if other metrics differ       -> METRIC_MISMATCH
```

If a group holds two events `+100` and `-100` (when contract permits), `sum=0` while `count=2`. Dropping zero-sum groups loses information. Explicitly distinguish **truly empty groups** (`count=0`) from **net-zero groups**.

With `BigDecimal`, distinguish **numeric value** from **scale representation**: `1.0` and `1.00` compare equal (`compareTo=0`) yet differ in scale; validate fixed output scales separately if required by schema.

### 4.2. Aggregation Invariants

For a snapshot with mutually exclusive classification rules:

```text
received = applied + duplicate + stale + rejected
              # when no separate pending, retry, or conflict buckets apply

currentEntityCount = distinct business keys with valid latest state
paidEntityCount    = latest states having status PAID

sum(group.count) = paidEntityCount
sum(group.amount) = sum(amount across latest PAID states)

for each groupKey:
    incremental.count = recomputed.count
    incremental.sum   = recomputed.sum
```

**`applied` count does not equal `PAID` order count.** One order may apply several revisions before finally becoming `CANCELLED`; every applied change is a processing decision, whereas only its latest state drives active contributions.

If a metric tracks **immutable ledger postings** rather than current-state orders, never apply latest-revision replacement to erase historical revenue. Reconcile by **individual posting contributions**, treating adjustments as separate offsetting entries.

## 5. Sample Dataset: Amount Edits, Cancellations, Date Moves, and Replays

Assume an immutable order changelog ordered by arrival within a source snapshot. Customers map to segments via **a pinned reference table**:

| Customer key | Segment |
| --- | --- |
| T1/C1 | VIP |
| T1/C2 | NEW |
| T1/C3 | VIP |
| T2/C1 | TRIAL |

All amounts are non-negative whole VND; source timestamps include offsets and report days use `Asia/Ho_Chi_Minh`. Only `PAID` contributes; `CANCELLED` contributes nothing. Orders use composite key `(tenantId,orderId)`; higher versions replace older states.

| Delivery | Order | Rev | Status/amount | Notable change |
| ---: | --- | ---: | --- | --- |
| 1 | T1/O1 | 1 | PAID 1000 | Day 28, VIP group |
| 2 | T1/O2 | 1 | PAID 2000 | Day 29, NEW group |
| 3 | T1/O3 | 1 | PAID 500 | Day 29, VIP group |
| 4 | T1/O1 | 2 | PAID 1200 | Edit amount: retract 1000, add 1200 |
| 5 | T1/O3 | 2 | CANCELLED 500 | Retract 500 and decrement count |
| 6 | T1/O4 | 1 | PAID 300 | Day 29, VIP |
| 7 | T1/O2 | 2 | PAID 2000 | Edit event time: move NEW from day 29 to day 28 |
| 8 | T1/O1 | 2 | PAID 1200 | Replay with different offset formatting representing same Instant |
| 9 | T1/O4 | 2 | PAID 400 | Edit amount: retract 300, add 400 |
| 10 | T1/O5 | 1 | CANCELLED 700 | Valid order that never contributed |
| 11 | T2/O6 | 1 | PAID 1000 | Day 29, TRIAL group |
| 12 | T1/O2 | 1 | PAID 2000 | Stale revision arriving after rev 2, ignored |
| 13 | T2/O7 | 1 | PAID -50 | Violates non-negative money contract, quarantined |

**Two sample reconciliation checkpoints:**

| Delivery cutoff | Active PAID orders | Current total | Explanation |
| ---: | ---: | ---: | --- |
| 7 | 3 | 3,500 VND | O1=1200, O2=2000, O4=300; O3 cancelled |
| 13 | 4 | 4,600 VND | O4 raised to 400, O6=1000 added; duplicates/stale/invalid skipped |

At cutoff 13, final groups are:

| Day | Tenant | Segment | Count | Sum (VND) |
| --- | --- | --- | ---: | ---: |
| 2026-11-28 | T1 | NEW | 1 | 2,000 |
| 2026-11-28 | T1 | VIP | 1 | 1,200 |
| 2026-11-29 | T1 | VIP | 1 | 400 |
| 2026-11-29 | T2 | TRIAL | 1 | 1,000 |
| **Total** | | | **4** | **4,600** |

Day 29/T1/NEW vanished when O2 moved days, and O3 disappeared upon cancellation. If the incremental path forgot to retract O2's old contribution before moving groups, results might look superficially plausible while retaining a phantom group and an extra 2,000 VND.

## 6. Java 17: Reconciling Incremental State Against Full Rebuild

The program below is **self-contained**, using `record`, `Map`, `TreeMap`, `BigDecimal`, Java Time, and `Collectors.groupingBy`. It executes **two distinct calculation paths**:

1. `Incremental` streams the changelog in arrival order, keeps latest per-order state, and retracts old / adds new contributions in `Map<GroupKey,Totals>`.
2. `recompute` reads **the entire prefix from source**, picks the highest revision per order, and runs `groupingBy` from scratch, **never touching Incremental's group map**.
3. `diff` compares the **union of all group keys** for both counts and amounts. It also injects a synthetic bug into a copied map to prove the diff catches phantom groups.

Both share one schema parser and segment snapshot so the comparison stays identically scoped. In production, add an **implementation-independent** check (such as SQL over source snapshots plus golden datasets) because sharing normalization helpers can hide shared bugs.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Collectors;

public class IncrementalReconciliationDemo {
    record CustomerKey(String tenant, String customer) {}
    record OrderKey(String tenant, String orderId) {}

    record RawChange(String sourceRef, String tenant, String orderId,
                     long revision, String customer, String status,
                     String amountVnd, String eventTime) {}

    record OrderState(OrderKey key, long revision, String customer,
                      String segment, String status, BigDecimal amountVnd,
                      Instant eventTime) {}

    record GroupKey(LocalDate day, String tenant, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int d = day.compareTo(other.day);
            if (d != 0) return d;
            int t = tenant.compareTo(other.tenant);
            return t != 0 ? t : segment.compareTo(other.segment);
        }
    }

    record Totals(long count, BigDecimal amount) {
        static Totals zero() {
            return new Totals(0, BigDecimal.ZERO);
        }
        Totals plus(Totals other) {
            return new Totals(count + other.count,
                              amount.add(other.amount));
        }
    }

    record Reference(Map<OrderKey, OrderState> latest,
                     Map<GroupKey, Totals> groups) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }

    static final ZoneId REPORT_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    // Shared validation for both paths; never reads incremental state.
    static OrderState normalize(
            RawChange raw, Map<CustomerKey, String> segments) {
        String tenant = required(raw.tenant(), "MISSING_TENANT");
        String orderId = required(raw.orderId(), "MISSING_ORDER_ID");
        String customer = required(raw.customer(), "MISSING_CUSTOMER");
        if (raw.revision() <= 0) {
            throw new DataProblem("INVALID_REVISION");
        }
        String status = required(raw.status(), "MISSING_STATUS")
                .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }
        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);

        Instant time;
        try {
            time = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }
        String segment = segments.get(new CustomerKey(tenant, customer));
        if (segment == null) {
            throw new DataProblem("UNKNOWN_CUSTOMER");
        }
        return new OrderState(new OrderKey(tenant, orderId),
                              raw.revision(), customer, segment,
                              status, amount, time);
    }

    static GroupKey groupOf(OrderState state) {
        return new GroupKey(
            state.eventTime().atZone(REPORT_ZONE).toLocalDate(),
            state.key().tenant(), state.segment());
    }

    // Cancelled states contribute nothing to revenue.
    static void adjust(Map<GroupKey, Totals> groups,
                       OrderState state, int direction) {
        if (state == null || !state.status().equals("PAID")) return;
        if (direction != 1 && direction != -1) {
            throw new IllegalArgumentException("INVALID_DIRECTION");
        }
        GroupKey key = groupOf(state);
        Totals before = groups.getOrDefault(key, Totals.zero());
        Totals after = before.plus(new Totals(
            direction, state.amountVnd()
                            .multiply(BigDecimal.valueOf(direction))));

        if (after.count() < 0) {
            throw new IllegalStateException("NEGATIVE_GROUP_COUNT");
        }
        if (after.count() == 0) {
            if (after.amount().compareTo(BigDecimal.ZERO) != 0) {
                throw new IllegalStateException("NONZERO_EMPTY_GROUP");
            }
            groups.remove(key);
        } else {
            groups.put(key, after);
        }
    }

    static final class Incremental {
        final Map<OrderKey, OrderState> latest = new HashMap<>();
        final Map<GroupKey, Totals> groups = new TreeMap<>();
        final Map<CustomerKey, String> segments;
        long received, applied, duplicate, stale, rejected;

        Incremental(Map<CustomerKey, String> segments) {
            this.segments = segments;
        }

        void accept(RawChange raw) {
            received++;
            OrderState next;
            try {
                next = normalize(raw, segments);
            } catch (DataProblem ex) {
                // Invalid records leave accepted order state untouched.
                // Production must log sourceRef + reason to audit/quarantine.
                rejected++;
                return;
            }

            OrderState previous = latest.get(next.key());
            if (previous != null) {
                if (next.revision() < previous.revision()) {
                    stale++;
                    return;
                }
                if (next.revision() == previous.revision()) {
                    if (next.equals(previous)) {
                        duplicate++;
                        return;
                    }
                    // Same-revision conflict must not pick by arrival.
                    throw new IllegalStateException(
                        "CONFLICTING_REVISION at " + raw.sourceRef());
                }
            }

            // Delta: retract old value from old group, apply new value.
            adjust(groups, previous, -1);
            adjust(groups, next, 1);
            latest.put(next.key(), next);
            applied++;
        }
    }

    // Reference path: scan raw from start, pick highest valid revision.
    static Reference recompute(
            List<RawChange> rawSnapshot,
            Map<CustomerKey, String> segments) {
        Map<OrderKey, OrderState> selected = new LinkedHashMap<>();
        for (RawChange raw : rawSnapshot) {
            OrderState state;
            try {
                state = normalize(raw, segments);
            } catch (DataProblem ex) {
                continue; // Same quarantine policy as incremental path.
            }
            OrderState old = selected.get(state.key());
            if (old == null || state.revision() > old.revision()) {
                selected.put(state.key(), state);
            } else if (state.revision() == old.revision()
                    && !state.equals(old)) {
                throw new IllegalStateException(
                    "REFERENCE_REVISION_CONFLICT at " + raw.sourceRef());
            }
        }

        Map<GroupKey, Totals> recomputed = selected.values().stream()
            .filter(state -> state.status().equals("PAID"))
            .collect(Collectors.groupingBy(
                IncrementalReconciliationDemo::groupOf,
                TreeMap::new,
                Collectors.reducing(
                    Totals.zero(),
                    state -> new Totals(1, state.amountVnd()),
                    Totals::plus
                )
            ));
        return new Reference(selected, recomputed);
    }

    // Check keys present on either side only as well.
    static List<String> differences(
            Map<GroupKey, Totals> actual,
            Map<GroupKey, Totals> expected) {
        Set<GroupKey> allKeys = new TreeSet<>();
        allKeys.addAll(actual.keySet());
        allKeys.addAll(expected.keySet());
        List<String> result = new ArrayList<>();
        for (GroupKey key : allKeys) {
            Totals a = actual.get(key);
            Totals e = expected.get(key);
            if (a == null || e == null || a.count() != e.count()
                    || a.amount().compareTo(e.amount()) != 0) {
                result.add(key + " incremental=" + a
                           + " recomputed=" + e);
            }
        }
        return result;
    }

    static long paidCount(Map<GroupKey, Totals> groups) {
        return groups.values().stream().mapToLong(Totals::count).sum();
    }

    static BigDecimal totalAmount(Map<GroupKey, Totals> groups) {
        return groups.values().stream().map(Totals::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    static void reconcileAt(
            List<RawChange> history, int cutoff,
            Map<CustomerKey, String> segments) {
        Incremental incremental = new Incremental(segments);
        for (int index = 0; index < cutoff; index++) {
            incremental.accept(history.get(index));
        }
        Reference full = recompute(history.subList(0, cutoff), segments);
        List<String> diffs = differences(incremental.groups, full.groups());

        if (incremental.received != incremental.applied
                + incremental.duplicate + incremental.stale
                + incremental.rejected
                || !incremental.latest.equals(full.latest())
                || !diffs.isEmpty()
                || paidCount(incremental.groups)
                    != paidCount(full.groups())
                || totalAmount(incremental.groups).compareTo(
                       totalAmount(full.groups())) != 0) {
            throw new IllegalStateException(
                "RECONCILIATION_FAILED: " + diffs);
        }

        System.out.printf(
            "cutoff=%d applied=%d duplicate=%d stale=%d rejected=%d "
            + "paid=%d total=%s differences=%d%n",
            cutoff, incremental.applied, incremental.duplicate,
            incremental.stale, incremental.rejected,
            paidCount(incremental.groups),
            totalAmount(incremental.groups).toPlainString(),
            diffs.size()
        );

        if (cutoff == history.size()) {
            incremental.groups.forEach((key, value) ->
                System.out.printf(
                    "%s | %s | %s | count=%d sum=%s VND%n",
                    key.day(), key.tenant(), key.segment(),
                    value.count(), value.amount().toPlainString()
                ));

            // Inject synthetic fault on a copy; leave real output intact.
            Map<GroupKey, Totals> simulatedWrong =
                new TreeMap<>(incremental.groups);
            simulatedWrong.put(
                new GroupKey(LocalDate.parse("2026-11-29"), "T1", "NEW"),
                new Totals(1, new BigDecimal("2000"))
            );
            System.out.println("injectedDifferenceKeys="
                + differences(simulatedWrong, full.groups()).size());
        }
    }

    public static void main(String[] args) {
        Map<CustomerKey, String> segments = Map.of(
            new CustomerKey("T1", "C1"), "VIP",
            new CustomerKey("T1", "C2"), "NEW",
            new CustomerKey("T1", "C3"), "VIP",
            new CustomerKey("T2", "C1"), "TRIAL"
        );

        List<RawChange> history = List.of(
            new RawChange("changes#1", "T1", "O1", 1, "C1", "PAID",
                "1000", "2026-11-28T15:30:00Z"),
            new RawChange("changes#2", "T1", "O2", 1, "C2", "PAID",
                "2000", "2026-11-28T17:10:00Z"),
            new RawChange("changes#3", "T1", "O3", 1, "C3", "PAID",
                "500", "2026-11-28T17:20:00Z"),
            new RawChange("changes#4", "T1", "O1", 2, "C1", "PAID",
                "1200", "2026-11-28T15:30:00Z"),
            new RawChange("changes#5", "T1", "O3", 2, "C3", "CANCELLED",
                "500", "2026-11-28T17:20:00Z"),
            new RawChange("changes#6", "T1", "O4", 1, "C1", "PAID",
                "300", "2026-11-28T18:00:00Z"),
            new RawChange("changes#7", "T1", "O2", 2, "C2", "PAID",
                "2000", "2026-11-28T16:55:00Z"),
            new RawChange("changes#8", "T1", "O1", 2, "C1", " paid ",
                "1200", "2026-11-28T22:30:00+07:00"),
            new RawChange("changes#9", "T1", "O4", 2, "C1", "PAID",
                "400", "2026-11-28T18:00:00Z"),
            new RawChange("changes#10", "T1", "O5", 1, "C2", "CANCELLED",
                "700", "2026-11-28T19:00:00Z"),
            new RawChange("changes#11", "T2", "O6", 1, "C1", "PAID",
                "1000", "2026-11-28T18:30:00Z"),
            new RawChange("changes#12", "T1", "O2", 1, "C2", "PAID",
                "2000", "2026-11-28T17:10:00Z"),
            new RawChange("changes#13", "T2", "O7", 1, "C1", "PAID",
                "-50", "2026-11-28T18:00:00Z")
        );

        reconcileAt(history, 7, segments);
        reconcileAt(history, history.size(), segments);
    }
}
```

Compile and run when practicing in Java 17:

```text
javac IncrementalReconciliationDemo.java
java IncrementalReconciliationDemo
```

**Expected output** (group key ordering determined by `TreeMap`):

```text
cutoff=7 applied=7 duplicate=0 stale=0 rejected=0 paid=3 total=3500 differences=0
cutoff=13 applied=10 duplicate=1 stale=1 rejected=1 paid=4 total=4600 differences=0
2026-11-28 | T1 | NEW | count=1 sum=2000 VND
2026-11-28 | T1 | VIP | count=1 sum=1200 VND
2026-11-29 | T1 | VIP | count=1 sum=400 VND
2026-11-29 | T2 | TRIAL | count=1 sum=1000 VND
injectedDifferenceKeys=1
```

**Explanation:** After 7 turns, O3 was cancelled, O1 updated to 1,200, and O2 moved from day 29 to day 28. After 13 turns, O4 rose from 300 to 400 and O6 added 1,000; replaying O1 rev 2 left state unchanged, stale O2 did not overwrite newer state, and the negative-amount record was quarantined. Active orders comprise **6 business keys** (**4 PAID, 2 CANCELLED**). Both methods match across every group, count, and sum.

`injectedDifferenceKeys=1` proves that if you **forget to retract O2's old contribution from day 29/T1/NEW**, union-key diffing catches **the phantom group**, even though every remaining group matches. The faulty copy is built only after verification and never touches real state.

### 6.1. Intentional Limitations of the Example

- `List<RawChange>` in RAM is a **demo source**, not durable log storage. Production needs immutable raw logs/CDC snapshots, offsets or LSNs, manifests, and proper access control.
- The incremental processor stores latest order and group state in `HashMap/TreeMap` **without checkpoint transactions**. Crashing after writing a sink yet before committing offsets can double-apply effects without idempotency.
- Both paths share **normalization and lookup snapshots**. That keeps scopes consistent yet can mask **shared logic bugs**; use independent SQL/reference queries or golden data in critical systems.
- Revision policy is **higher supersedes lower**; equal versions with differing content halt the program. Systems with retroactive corrections, compensating events, soft deletes, or effective-time rules need tailored contracts.
- Invalid records are **counted** here rather than persisted to durable quarantine/audits. Before publishing financials, account for all quarantined records against completeness criteria.
- In-RAM `Map`s have no key cap. At millions of orders, use state backends supporting spilling, partitioning, bounded caches, and retention policies.
- The example does not use parallel streams to replace a distributed engine; Collections/Stream API here expresses only bounded core computation.

## 7. How to Make the Recompute Path Truly Trustworthy?

**Source independence and implementation independence** are distinct. If incremental and recompute both query the same broken derived table, comparison is pointless. If both read raw data using the same broken grouping helper, they may agree while still being wrong in business terms.

Multi-layered reconciliation can combine:

| Check | Reference source | Catches best |
| --- | --- | --- |
| **Replay from immutable changelog** | Log snapshot with offsets/LSNs | Dropped updates, out-of-order application, duplicates |
| **Rebuild from current-state source** | Trusted orders table snapshot | Wrong final entity states |
| **Independent SQL aggregation** | Same source snapshot, separate implementation | Collector/delta/group-map bugs |
| **Golden dataset with known answers** | Hand-crafted fixtures with revisions, lateness, conflicts | Shared contract misunderstandings across both paths |
| **Ledger/external reconciliation** | Independent business metrics | Missing sources, wrong revenue definitions |

When rebuilding from a current-state table, you avoid scanning full logs, yet must confirm the table reflects the **exact cutoff**. A current-state table at a newer instant is not a snapshot at an older offset; nor can it restore historical states if versions are not kept.

### 7.1. What Makes Replay Deterministic?

For identical raw inputs to produce identical outputs, pin:

- **Rule versions:** normalization, filters, joins, metric definitions, rounding;
- **References:** dimension snapshots, FX rates, timezones, and effective-version selection;
- **Version resolution:** revision ordering, conflict rules, duplicate semantics;
- **Ordering where required:** "keep first seen" logic needs stable source order; if unguaranteed, define deterministic tie-breakers;
- **Output semantics:** full snapshots, keyed upserts, or delta changelogs; never sum snapshots as independent events.

With `BigDecimal`, summing whole VND values reproduces cleanly compared to `double`. When dividing or rounding, pin **stage and rounding mode** before comparing. For approximate metrics, tolerances must be stated in the contract.

## 8. Detecting Drift and Planning Repairs

**Drift** is divergence between current results and a reference over the same scope. Classify by symptom to avoid fixing the wrong thing:

| Symptom | First causes to check |
| --- | --- |
| Incremental lacks a group present in recompute | Failed state init, dropped events, overly short TTL, retracted wrong group |
| Incremental has an extra group | Forgot to retract old contribution on day/segment move or cancellation |
| Counts differ while sums match | One record dropped while another added an equal balancing amount; zero-amount duplicates |
| Counts match while sums differ | Wrong money delta, wrong FX rate, rounding stage/scale mismatch |
| Global totals match while individual groups differ | Differing group key, timezone, or join dimension version |
| Drift equals a retry-sized jump | Duplicate sink write, double-applied partial spill, uncoordinated checkpoints |
| Drift appears only post-backfill | Differing rules/snapshots, snapshot–CDC overlap |
| Temporary drift that self-heals | Both paths not at identical cutoff yet, or late data still arriving |

A reconciliation record should capture:

```text
reconciliationRunId
sourceSnapshot / offsetVector
ruleVersion / referenceSnapshot
groupKey
incrementalCount, recomputedCount
incrementalSum, recomputedSum
countDelta, sumDelta
status: MATCH / MISMATCH / NOT_COMPARABLE / PENDING
diagnosticSourceRefs (if authorized)
createdAt, resolvedAt, repairVersion
```

**NOT_COMPARABLE** differs from **MISMATCH**: if two sides lack a common snapshot or one remains pending, report inability to compare rather than raising a false business defect.

### 8.1. Controlled Remediation Steps

1. **Isolate:** identify cutoff, groups, days, tenants, partitions, rule/reference versions, and blast radius.
2. **Halt publication or flag provisional outputs** if mandatory quality gates fail. Never erase audited output history without an adjustment policy.
3. **Verify authoritative source:** inspect raw/snapshot/ledger records to separate bad events, replays, edits, and lateness.
4. **Build new reference output:** full rebuild or scoped backfill written to staging with `repairRunId`.
5. **Re-verify counts, sums, keys, and lineage**; promote new data only after all checks pass.
6. **Publish versioned output:** upsert/replace group snapshots, or emit compensating changelogs if required by consumers. Never let consumers sum old and new versions.
7. **Catch up post-cutoff changes:** for live systems, replay logs from the pinned boundary via consistent protocol to prevent gaps between rebuilds and live updates.
8. **Verify post-repair and document root cause:** add regression tests, metrics/alerts, and audit trails of who/what changed.

Never "patch drift" by manually adding an unsourced delta row into production tables and closing the ticket. A repair delta is safe only with **identity, source provenance, versioning, and replay guards**.

## 9. How Reconciliation Differs Across Batch, Streaming, and Distributed Systems

### 9.1. Incremental Batch

Daily batch or micro-batch may track:

```text
lastProcessedSnapshot = batch-2026-11-28
newBatch = batch-2026-11-29
incrementalStateVersion = 42
recomputeSourceSnapshot = source@42
```

Each batch processes new changes. Afterward, run **periodic snapshot rebuilds** — e.g., daily or every N batches — to compare. Batch boundaries must handle late inputs or old-date corrections; "process only today's dated records" misses historical edits.

Large full rebuilds can use partitions/chunks and external aggregation. Reading all raw data into RAM is unnecessary; stream rows, run bounded `groupingBy`, spill to disk, or use distributed engines. When both paths publish, distinguish **result snapshots** from **update deltas** to avoid double counting.

### 9.2. Streaming: Checkpoints, Watermarks, and Late Updates

In continuous streams, reconciliation often aligns on **checkpoint/offset vectors** or **event-time windows** with publication states:

```text
windowKey = (tenant, segment, [10:00,10:05))
status = PRELIMINARY | FINAL | CORRECTED
sourceOffsets = {p0:..., p1:...}
stateCheckpoint = checkpoint-108
outputVersion = 4
```

An event with `eventTime=10:03` arriving at `processingTime=10:12` still belongs to `[10:00,10:05)` for event-time metrics. If the window emitted a preliminary result, the late event triggers an **upsert**/retraction rather than creating a stray new group. Watermarks estimate engine event-time progress and **never prove zero older events remain**; define allowed lateness and post-eviction backfill policies cleanly.

Reconciling a `FINAL` window against a `PRELIMINARY` window naturally shows expected diffs; align both state and update scope first. When retroactive revisions move days, retract from the old window via designed compensation paths even if already published.

### 9.3. Checkpoints and Exactly-Once Effect

A worker can **write outputs** then crash **before committing offsets**. On restart, changes replay. If state fails to recognize applied revisions, or the sink appends rows instead of keying upserts, effects double.

Verification must pair with runtime guarantees:

- **Durable state:** latest per-order revisions, group aggregates, dedup metadata, and checkpoints.
- **Source progress:** offsets/LSNs committed alongside durable state, never ahead of durable effects.
- **Sink semantics:** idempotent upserts or supported transactions preventing duplicate outputs across retries.
- **Replay policy:** dedup TTLs covering the replay window; never rely on an in-RAM `HashSet` for crash recovery.

Periodic reconciliation **detects** double counting, yet does not **prevent** it. Build safe checkpointing and writes upfront.

### 9.4. Distributed Processing: Scoping and Avoiding False Mismatches

Across multiple workers, `(tenant, orderId)` partitions across shards. For accurate revisions, updates on the same key must reach the **same logical state** or migrate consistently during repartitioning. Across rescales, validate state handoff so two workers never concurrently emit contributions for one order.

Practical distributed reconciliation workflow:

1. Compare **counts/sums/checksums** per partition or hash bucket at an identical cutoff.
2. Isolate mismatched buckets, then inspect detailed **business keys and group keys**.
3. For hot keys or massive groups, use partial aggregation and external merges rather than pulling all rows into one worker's `Map`.
4. Accept only **committed task attempts** as official output; discard speculative/failed attempt outputs per protocol.
5. Track per-partition snapshot/offset references; a lagging partition is backlog, not missing events.

Backpressure, bounded queues, and slow sinks place two pipelines at **different progress cuts** despite matching wall-clock times. Distinguish backlog lag from real drift. If input rates persistently exceed processing rates, scale resources or optimize pipelines; loosening reconciliation tolerances never fixes backlogs.

## 10. Tests That Build Trust in Reconciliation

| Scenario | Expected outcome |
| --- | --- |
| Ingest new PAID event | Count and sum rise by one order in exact group |
| Redeliver same revision/payload with differing offset format | Detected as DUPLICATE after normalization, no double add |
| Older revision arrives after higher revision | Flagged STALE, never overwrites final state |
| Same revision, differing amount | Raises CONFLICT without arbitrary publication |
| Edit amount within same group | Retract old amount, add new amount; count unchanged |
| Edit timestamp shifting `businessDay` | Decrement/remove old group, add to new group |
| Flip PAID to CANCELLED | Retract both count and sum; prune empty group if contracted |
| Flip CANCELLED to PAID | Add one contribution; create group if needed |
| Edit/delete zero-amount record | Reconcile counts too, not sums alone |
| One extra group and one missing group balancing total | Union-key diff detects both |
| Differing source snapshot/`ruleVersion` | Returns `NOT_COMPARABLE`, not `MISMATCH` |
| Changing join reference | Uses pinned version/as-of or compensates reclassification |
| Stream receives late event post-emission | Upsert/retraction or quarantine per lateness policy |
| Crash after sink write before offset commit | Replay causes no extra effect or duplicate snapshot |
| Distributed task executes twice | Only official committed attempt counts |
| Millions of orders/groups in state | Spills/partitions/uses state backend, never unbounded heap Map |

### 10.1. Metrics to Monitor

| Metric | Meaning |
| --- | --- |
| `last_reconciled_offset/lsn` | How far reconciliation has verified in the source |
| `reconciliation_lag_seconds` | Delay between live state and last reconciliation |
| `mismatch_group_count` | Number of mismatched group keys |
| `mismatch_count_total` / `mismatch_amount_total` | Total count/money variance by unit and sign |
| `missing_group_count` / `extra_group_count` | Groups absent or extra between paths |
| `duplicate_delivery_count` / `stale_revision_count` | Replay activity and version ordering |
| `rejected_change_count{reason}` | Whether rejections compromise completeness |
| `correction_retraction_count` | Frequency of group retractions/adjustments |
| `pending_reference_count` / `late_event_count` | Scope not yet comparable definitively |
| `state_bytes` / `checkpoint_duration` / `backpressure_lag` | State pressure or progress lag making checks stale |

Distinguish **mismatch count** (number of differing groups) from **sum of signed deltas** (where opposite errors cancel). For instance, `+500` and `-500` across two groups sum to 0 signed delta yet represent two real errors. Track **sum of absolute differences** broken down by source, tenant, and day.

## 11. Practice Exercises

**Exercise 1 — Revisions and deltas.** Order `A` has rev 1: `PAID 100` on day 28; rev 2: `PAID 130` on day 29; rev 2 replays and rev 1 arrives late. List every retract/add action and final counts/sums of both groups.

**Exercise 2 — Zero net difference.** Day-28 VIP overstates by 200; day-29 NEW understates by 200. What happens if you check only global revenue? Write the union-key comparison detecting both.

**Exercise 3 — Cutoffs.** A source has two Kafka partitions. Incremental processed `p0=120, p1=90`; full rebuild used `p0=120, p1=95`. Can you call differing totals a bug? What must happen before comparing?

**Exercise 4 — Full rebuild.** From turns 1–13 in the example, determine final revisions of O1–O6, which are PAID, which are CANCELLED, the day/segment revenue table, and why O7 is excluded under the sample contract.

**Exercise 5 — Streaming corrections.** Event-time window `[10:00,10:05)` emitted 1,000 VND. An edit moves a 300 VND order from that window into `[10:05,10:10)`. Describe updates to both windows, output versions, and watermark/lateness state.

**Exercise 6 — Independent verification.** If both incremental and full recompute wrongly use UTC instead of `Asia/Ho_Chi_Minh`, will they still match? Propose an independent test to catch the bug.

**Exercise 7 — Post-failure repair.** On rerunning a partition, a system writes partial aggregations twice. Explain how to detect and repair using checkpoints/source offsets/partial IDs/commit status without adding a third time.

**Verification hints:** Ex 1 retracts `100` from day 28, adds `130` to day 29; duplicate and stale cause no changes. Ex 2 global delta is 0 while **two groups drift**. Ex 3 align both paths to the identical cutoff vector. Ex 4 final PAID: O1=1200, O2=2000, O4=400, O6=1000, total 4,600 VND; O3/O5 CANCELLED, O7 rejected for negative amount. Ex 5 retract 300 from old window and add 300 to new window, never update only one side. Ex 6 requires golden data near midnight Vietnam time or an independent date oracle. Ex 7 apply only committed partials/attempts once, then reconcile from source.

### Takeaways

- **Incremental processing** saves work via state and deltas; **full recomputation** rebuilds from pinned sources. Comparing both catches cumulative drift yet never replaces an independent business oracle.
- Reconcile only with **identical dataset/cutoff, reference snapshots, `ruleVersion`, revision semantics, timezones, and rounding**. Unaligned cutoffs are not automatic logic bugs.
- On edits or cancellations, **retract old contributions by old group key** before **adding new contributions by new group key**; adding new amounts alone fails.
- Compare **latest state, union of group keys, counts, sums, and publication status**. Equal global totals do not guarantee per-group accuracy.
- Across batch, streaming, and distributed systems, design **checkpoints, watermarks, allowed lateness, state backends, idempotency, backpressure, retries, and versioned repairs** so incremental results remain accurate across corrections, replays, and failures.
