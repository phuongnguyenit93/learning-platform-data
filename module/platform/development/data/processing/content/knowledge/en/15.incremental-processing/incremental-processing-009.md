# Coordinating Live Processing with Backfills Without Wrong Overwrites

> **Incremental Processing · DATA_PROCESSING** — Data processing pipelines often run **live** (*live/incremental*) to ingest new records while also running **backfills** to fill historical gaps, fix results, or apply updated algorithms to old data. If both paths write to the same table, a late-arriving historical record can **overwrite newer state**, or backfill results can replace user-facing reports with incomplete data. This lesson explains how to define business ordering, enforce conditional writes, manage publication versions, and reconcile so live processing and backfills coexist safely. It sits within **DATA_PROCESSING**: designing pipelines for normalization, filtering, transformation, joining, grouping, and aggregation with Java Collections and the Stream API, while addressing batch, streaming, distributed execution, state, time windows, backpressure, and failures.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **live processing**, **historical backfills**, **failure replays**, **algorithmic rebuilds**, and **retroactive data corrections**.
2. Explain why **arrival order**, `processedAt`, offsets, or job completion times do not automatically represent the **latest business version**.
3. Design conditional update rules by **entity key + version**, handling redeliveries, stale records, same-version conflicts, and cancellations.
4. Update aggregate results by **retracting old contributions before applying new ones**, including when records shift days, regions, or statuses.
5. Distinguish **per-entity version order** from **run/published output generations**; use staging and cutover to prevent overwriting entire partitions with incomplete data.
6. Write a Java 17 example using `Map`, `record`, `BigDecimal`, `Instant`, and the Stream API to verify interleaved live and backfill arrivals.
7. Propose strategies for checkpoints, idempotent sinks, CDC offsets, watermarks, TTLs, backpressure, transactions, canaries, and rollbacks in batch, streaming, or distributed systems.

## 2. Why Must Live Processing Run Concurrently with Backfills?

Suppose a dashboard displays revenue by **business day and region**. A live stream continuously ingests order updates. A week later, the team discovers missing data over a time window due to a file read failure; operations triggers a backfill from historical storage.

While the backfill job re-reads order `O-101` at version 1, the live stream has already processed version 2 of that same order:

| Observed system order | Source | orderId | orderVersion | Status | Revenue |
|---:|---|---|---:|---|---:|
| 1 | Live | O-101 | 2 | PAID | 120000 VND |
| 2 | Backfill | O-101 | 1 | PAID | 100000 VND |

Using `last write wins` purely by **database write arrival time**, the second backfill row replaces `120000` with `100000`, even though it is older in business terms. The dashboard regresses.

An even more dangerous scenario occurs when a backfill overwrites an **aggregate table**:

- Live computed group `2026-11-02 / Nam` as `130000`.
- A historical job finishes later covering only a subset of orders and produces `90000`.
- The backfill job runs a **partition overwrite** on `2026-11-02 / Nam`.
- The dashboard drops back to `90000` despite zero actual refunds or edits.

**Core problem:** two data paths may each be valid within **their own scope**, yet a later write **is neither automatically newer nor more complete** than an earlier write.

### 2.1. Types of "Reruns" to Distinguish

| Scenario | Purpose | Source scope | Main risk |
|---|---|---|---|
| **Live / incremental** | Apply new records and updates | New event stream | Duplicates, out-of-order arrivals, lost offsets, partial writes |
| **Backfill** | Fill missing data for a range/group | Scoped history | Overwriting newer with older; incomplete backfill data |
| **Replay** | Re-read records after failures/checkpoints | Events that may already be processed | Applying an effect a second time |
| **Rebuild / recompute** | Recompute state or reports with new algorithms | Full snapshot/event log in scope | Mixing results from two algorithm versions |
| **Historical correction** | Fix wrong historical data | Versioned corrections/changelogs | Not knowing how to retract old contributions |

A single job may act as both backfill and rebuild, yet the **write protocol** must explicitly define: are we **filling missing records**, **updating entity state**, or **replacing an entire published result**?

## 3. Three Ordering Concepts Never to Conflate

Correctness requires separating at least three distinct concepts.

### 3.1. Business Version of an Entity

For example, `(sourceSystem, orderId, orderVersion)`. If the source guarantees versions **increase monotonically per order** and each version is a **full state snapshot**, version numbers can select current state.

```text
O-101/v1: PAID 100000
O-101/v2: PAID 120000  ← current state
O-101/v3: CANCELLED     ← newer state, retracts old contribution
```

Critical condition: `orderVersion` must be **reliably issued by the source system**. Never synthesize it from received timestamps or file ordering without an equivalent guarantee.

### 3.2. Source Position / Read Progress

For example, `(topic, partition, offset)`, CDC log sequence numbers, snapshot read tokens, or file offsets. They describe **how far reads have progressed** and support recovery, not necessarily **which entity version is newest** across multiple sources or partitions.

A historical record may sit at a newer backfill read offset yet hold stale business state. Conversely, the same event may be republished at a different offset.

### 3.3. Run Generation and Published Version

For example:

- `runId`: identifies one backfill execution.
- `algorithmVersion`: calculation rules applied.
- `reportGeneration` or `snapshotId`: result version currently under construction.
- `publishedGeneration`: version dashboards are allowed to read.

A backfill job started later does not inherently carry fresher data. A higher `reportGeneration` does not prove **accuracy or completeness** before reconciliation passes.

| Field | Used to decide what? | Never use instead of |
|---|---|---|
| `orderVersion` | Pick current state for the same order | Offsets, job `runId` |
| `eventId` | Prevent reprocessing the same logical event | Current order state identifier |
| `sourcePosition` | Resume reading, mark snapshot scope | Cross-source business versions |
| `eventTime` | Select business day/window | Picking winning record when source lacks order guarantee |
| `processedAt` | Monitor latency and operations | Picking newer state |
| `reportGeneration` | Isolate output builds and coordinate publication | Proving which entity version is right |

## 4. Two Data Models Require Two Different Strategies

### 4.1. State Snapshot: Each Record Is Full State

`OrderChanged(orderId, version, status, amount, customerId, occurredAt)` holds the complete order state at that version.

Upon receiving a new version, the system can **replace the old order's entire contribution with the new contribution**. Here, keeping the highest version per order works if the source honors the contract.

### 4.2. Event Ledger: Each Record Is a Mutation

`PaymentCaptured` and `RefundIssued` are **two distinct transactions**; a refund does not "replace" the prior capture.

```text
PaymentCaptured(paymentId=P1, amount=120000)
RefundIssued(refundId=R1, paymentId=P1, amount=20000)
Net = 120000 - 20000 = 100000
```

Never pick "the latest event" and drop `PaymentCaptured`: doing so erases original revenue. For an event ledger, process **each unique business event** once and apply offsetting/retraction entries; when current state is needed, materialize across the full event sequence per domain rules.

The Java lab later uses **versioned order state snapshots**. That policy does **not apply by default** to ledgers, row-level CDC lacking complete before/after images, or sources without reliable increasing versions.

## 5. Core Principle: Never Overwrite by Completion Order

### 5.1. Defining the Winning State per Key

For each `orderId`:

- **Higher version**: replaces old state after full validation.
- **Lower version**: stale; never overwrites current state even if arriving later.
- **Same version, identical business payload**: replay; produces no extra effect.
- **Same version, differing payload**: **conflict**, must be quarantined/blocked; never pick first or last arbitrarily.
- **Same eventId, differing payload**: event identity conflict; never ignore silently.
- **Newer cancellation/tombstone version**: must retract old contributions, not just delete the current row and leave reports stale.

The state transition rule can be written as:

\[
\operatorname{apply}(S_{\text{current}}, e)=
\begin{cases}
e,&\operatorname{version}(e)>\operatorname{version}(S_{\text{current}}),\\
S_{\text{current}},&\operatorname{version}(e)<\operatorname{version}(S_{\text{current}}),\\
S_{\text{current}},&\text{same version and equivalent content},\\
\text{CONFLICT},&\text{same version and differing content}.
\end{cases}
\]

This rule applies to **full snapshots** with linear per-entity versions, not as a universal formula for every event stream.

### 5.2. Conditional Writes at the Sink, Not Only in RAM

A live worker and a backfill worker may both read an old version and write concurrently. The rule "write only if version is greater" must be **enforced atomically at durable storage** or via an equivalent coordination protocol.

PostgreSQL-style example:

```sql
INSERT INTO current_order AS cur (
    order_id, order_version, status, amount_vnd, customer_id
)
VALUES (
    :order_id, :order_version, :status, :amount_vnd, :customer_id
)
ON CONFLICT (order_id)
DO UPDATE SET
    order_version = EXCLUDED.order_version,
    status = EXCLUDED.status,
    amount_vnd = EXCLUDED.amount_vnd,
    customer_id = EXCLUDED.customer_id
WHERE cur.order_version < EXCLUDED.order_version
RETURNING order_id, order_version;
```

This statement blocks `v1` from overwriting a stored `v2`. However, note:

1. **Equal version with differing payload** is not caught by the `WHERE` clause; check payload fingerprints and route conflicts separately.
2. Returned rows indicate whether an insert/update occurred; **never** assume every skipped row was an exact duplicate.
3. **Revenue aggregates must stay synchronized** with `current_order` updates. Updating order status without adjusting old/new contributions in summary tables still breaks reports.
4. Writing multiple tables or emitting to brokers requires transactions, outbox patterns, changelogs, or exactly-once mechanisms within **actually supported system bounds**.
5. Increasing versions only help when all writers honor the same contract and keys. One unguarded `UPDATE` elsewhere can still corrupt state.

### 5.3. When No Reliable Business Version Exists

You can use a **source-committed sequence/LSN ordered per entity**, or a snapshot tied to a consistent CDC cut. Never infer business order solely from `eventTime` or `processedAt`:

- A device with a skewed clock can emit backward `eventTime`.
- A retried message receives a newer `processedAt`.
- A backfill file generated later can contain data older than live records.

If no trustworthy order exists at all, **partition write authority** by phase/snapshot, retain history for reconciliation, or require source versioning; never promise "automatically picking the true latest record" from missing information.

## 6. Incremental Aggregation: Retract Old, Add New

For a `PAID` revenue report keyed by `(businessDay, region)`, each current-state order contributes:

```text
Contribution(order) =
  if status == PAID and region joins:
       (groupKey=(businessDay, region), count=1, revenue=amount)
  otherwise:
       zero contribution to this report
```

When a newer `orderVersion` is accepted, never just run `SUM += new amount`. Update the **net difference**:

\[
\mathrm{AggregateNew}
=\mathrm{AggregateOld}
-\mathrm{Contribution(OldOrder)}
+\mathrm{Contribution(NewOrder)}.
\]

Examples:

| Valid mutation | Old value | New value | Exact impact |
|---|---:|---:|---|
| `O-101` v1 to v2, same group | 100000 | 120000 | **+20000**, not +120000 |
| `O-102` v1 to v2, same group | 80000 | 90000 | **+10000** |
| `O-103` `PAID` → `CANCELLED` | 50000 | Excluded | **−50000**, order count drops by 1 |
| Order moves region Bắc → Nam | 70000 in Bắc | 70000 in Nam | Bắc **−70000**, Nam **+70000** |
| Order changes day via edited `occurredAt` | 40000 on day A | 40000 on day B | Day A **−40000**, day B **+40000** |

Cross-group moves must update **both old and new keys**. Adding to the new group without retracting from the old group counts one order **twice**.

### 6.1. Why Is `MAX(version)` on a Report Group Insufficient?

`MAX(orderVersion)` for `(day, region)` cannot govern group state because **each order has its own version sequence**, and a new version can move to another group. Determine the **winning state at the entity level** first, then project active entity contributions into groups.

### 6.2. Computing Deltas vs. Writing Deltas Are Two Separate Problems

A pure function computing `oldContribution → newContribution` is easy to test. Writing deltas to summary tables is a **side effect**:

- Re-applying `+20000` after a retry doubles the amount without idempotency.
- A transaction updating only the entity without writing its delta leaves numbers out of sync.
- Two workers updating the same `orderId` without locks/version guards can both retract the same old contribution.
- A group-moving update must retract from A and add to B **within one valid commit unit**, or publish a reconciled result from staging.

To simplify operations, reports can be recomputed from a **normalized current-order table** per snapshot generation, or updated idempotently via **outbox/changelogs**. No single strategy suits every data volume.

## 7. Architecture Pattern: Live and Backfill Never Compete for Publish Authority

```mermaid
flowchart TB
    L["Live stream / CDC"] --> N["Validate + normalize<br/>business version + eventId"]
    B["Historical backfill / snapshot"] --> N
    N --> D["Dedup + conflict check<br/>conditional current-state update"]
    D --> C[("Canonical current state<br/>key=orderId, value=version+payload")]
    C --> A["Emit/adjust contributions<br/>count, revenue per group"]
    A --> S[("Serving output<br/>active generation")]
    B --> X["Isolated rebuild in staging<br/>snapshot + CDC catch-up"]
    X --> V["Completeness checks + reconciliation<br/>source position / contract version"]
    V --> P{"Approved to publish?"}
    P -->|Yes| G["Atomic switch<br/>published generation"]
    G --> S
    P -->|No| Q["Keep staging isolated<br/>resolve errors and retry"]
```

The diagram shows **two backfill patterns**:

- **Entity-level backfill:** both live and backfill flow into one version-checked materialization pipeline and commit point; stale versions never win.
- **Snapshot/generation-level report rebuild:** backfill builds a **separate result generation**, catches up with live changes, and **swaps the publication pointer** post-reconciliation rather than arbitrarily overwriting live report partitions.

Both can coexist in one architecture, provided user-facing records never mix with **unfinished staging state**.

## 8. Java 17: Interleaved Live and Backfill Data

The example below intentionally interleaves live and backfill records to prove that **arrival order never lets stale data beat newer versions**.

**Example assumptions:**

1. Each `Change` represents a **full state snapshot** of an order at an `orderVersion`. Versions increase reliably **per `orderId`**.
2. `eventId` identifies logical deliveries for replay detection; distinct `eventId`s sharing `(orderId,version)` and business payload are treated as duplicate deliveries by version.
3. A newer `CANCELLED` version **retracts** prior `PAID` contributions. This model does not replace complex payment/refund ledgers.
4. `amountVnd` is positive whole VND; regions join from a one-to-one `customerId → region` snapshot.
5. Report days derive from `Instant` using `ZoneId.of("Asia/Ho_Chi_Minh")`. Reference snapshots and zone rules stay fixed in this demo.
6. All writes run **in single-JVM memory**, guarded by `synchronized`. This is **not a durable transaction guarantee** across concurrent live/backfill processes writing to databases.
7. When equal versions carry differing payloads, the program **throws an exception** to block arbitrary selection; production should quarantine conflicting payloads and govern publish state.

### 8.1. Input Dataset and Expected Outcomes

| Arrival order | Path | eventId | orderId | version | status | amount | Expectation |
|---:|---|---|---|---:|---|---:|---|
| 1 | Live | E201 | O101 | 2 | PAID | 120000 | Accept v2 |
| 2 | Live | E202 | O102 | 1 | PAID | 80000 | Accept v1 |
| 3 | Live | E203 | O103 | 1 | PAID | 50000 | Accept v1 |
| 4 | Backfill | E101 | O101 | 1 | PAID | 100000 | **STALE**, does not replace O101/v2 |
| 5 | Backfill | E202 | O102 | 1 | PAID | 80000 | **REPLAY** by eventId |
| 6 | Backfill | E104 | O104 | 1 | PAID | 40000 | Accept missing order |
| 7 | Backfill | E103B | O103 | 1 | PAID | 50000 | **SAME_VERSION**, different eventId, identical payload |
| 8 | Live | E204 | O102 | 2 | PAID | 90000 | Replaces v1, adjusts +10000 |
| 9 | Live | E205 | O103 | 2 | CANCELLED | 50000 | Retracts 50000 from report |
| 10 | Late backfill | E102 | O102 | 1 | PAID | 80000 | **STALE**, does not replace O102/v2 |

Expected final state:

- `O101/v2`: `PAID 120000`, Bắc, day 2026-11-01.
- `O102/v2`: `PAID 90000`, Nam, day 2026-11-02.
- `O103/v2`: `CANCELLED`, **zero contribution**.
- `O104/v1`: `PAID 40000`, Nam, day 2026-11-02.

Current total revenue is **250000 VND** across **3 `PAID` orders**, split into two groups.

### 8.2. Complete Java 17 Program

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.*;
import java.util.stream.Collectors;

public class LiveBackfillDemo {
    enum Status { PAID, CANCELLED }
    enum Outcome { APPLIED, STALE, REPLAY, SAME_VERSION }

    record Change(
        String eventId,
        String orderId,
        long orderVersion,
        String customerId,
        Status status,
        BigDecimal amountVnd,
        Instant occurredAt
    ) {}

    record GroupKey(LocalDate day, String region) {}
    record Totals(long paidOrders, BigDecimal revenue) {}

    static String normalizeId(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("MISSING_ID");
        }
        return value.strip().toUpperCase(Locale.ROOT);
    }

    static Change row(String eventId, String orderId, long version,
                      String customerId, Status status, String vnd,
                      String occurredAt) {
        if (version < 1) {
            throw new IllegalArgumentException("INVALID_VERSION");
        }
        BigDecimal amount = new BigDecimal(vnd.strip())
            .setScale(0, RoundingMode.UNNECESSARY);
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }
        return new Change(
            normalizeId(eventId), normalizeId(orderId), version,
            normalizeId(customerId), Objects.requireNonNull(status),
            amount, Instant.parse(occurredAt));
    }

    // Two distinct eventIds can carry the same business version.
    static boolean sameBusiness(Change a, Change b) {
        return a.orderId().equals(b.orderId())
            && a.orderVersion() == b.orderVersion()
            && a.customerId().equals(b.customerId())
            && a.status() == b.status()
            && a.amountVnd().compareTo(b.amountVnd()) == 0
            && a.occurredAt().equals(b.occurredAt());
    }

    static GroupKey groupOf(
        Change order, Map<String, String> regionByCustomer,
        ZoneId zone
    ) {
        String region = regionByCustomer.get(order.customerId());
        if (region == null) {
            throw new IllegalArgumentException(
                "MISSING_REGION: " + order.customerId());
        }
        return new GroupKey(
            order.occurredAt().atZone(zone).toLocalDate(), region);
    }

    static void applyDelta(
        Map<GroupKey, Totals> groups,
        GroupKey key,
        long countDelta,
        BigDecimal revenueDelta
    ) {
        Totals old = groups.getOrDefault(
            key, new Totals(0L, BigDecimal.ZERO));
        long newCount = Math.addExact(old.paidOrders(), countDelta);
        BigDecimal newRevenue = old.revenue().add(revenueDelta);

        if (newCount < 0 || newRevenue.signum() < 0) {
            throw new IllegalStateException("NEGATIVE_AGGREGATE");
        }
        if (newCount == 0) {
            if (newRevenue.signum() != 0) {
                throw new IllegalStateException(
                    "INCONSISTENT_EMPTY_GROUP");
            }
            groups.remove(key);
        } else {
            groups.put(key, new Totals(newCount, newRevenue));
        }
    }

    static final class MaterializedState {
        private final Map<String, String> regions;
        private final ZoneId zone;
        private final Map<String, Change> seenByEvent = new HashMap<>();
        private final Map<String, Change> currentByOrder = new HashMap<>();
        private Map<GroupKey, Totals> aggregates = new HashMap<>();

        MaterializedState(Map<String, String> regions, ZoneId zone) {
            this.regions = Map.copyOf(regions);
            this.zone = Objects.requireNonNull(zone);
        }

        synchronized Outcome accept(Change next) {
            Objects.requireNonNull(next);

            // Same eventId must match payload; mismatch signals source conflict.
            Change seen = seenByEvent.get(next.eventId());
            if (seen != null) {
                if (!seen.equals(next)) {
                    throw new IllegalStateException(
                        "CONFLICTING_EVENT_ID: " + next.eventId());
                }
                return Outcome.REPLAY;
            }

            Change old = currentByOrder.get(next.orderId());

            if (old != null && next.orderVersion()
                    < old.orderVersion()) {
                seenByEvent.put(next.eventId(), next);
                return Outcome.STALE;
            }

            if (old != null && next.orderVersion()
                    == old.orderVersion()) {
                if (!sameBusiness(old, next)) {
                    throw new IllegalStateException(
                        "CONFLICTING_BUSINESS_VERSION: "
                        + next.orderId() + "/" + next.orderVersion());
                }
                seenByEvent.put(next.eventId(), next);
                return Outcome.SAME_VERSION;
            }

            // Stage group updates separately before committing
            // (synchronized guards only this single-JVM demo).
            Map<GroupKey, Totals> draft =
                new HashMap<>(aggregates);

            if (old != null && old.status() == Status.PAID) {
                applyDelta(draft, groupOf(old, regions, zone), -1L,
                    old.amountVnd().negate());
            }
            if (next.status() == Status.PAID) {
                applyDelta(draft, groupOf(next, regions, zone), 1L,
                    next.amountVnd());
            }

            currentByOrder.put(next.orderId(), next);
            aggregates = draft;
            seenByEvent.put(next.eventId(), next);
            return Outcome.APPLIED;
        }

        synchronized Map<GroupKey, Totals> snapshotTotals() {
            return Map.copyOf(aggregates);
        }

        synchronized List<Change> snapshotOrders() {
            return List.copyOf(currentByOrder.values());
        }

        synchronized int seenEventCount() {
            return seenByEvent.size();
        }
    }

    // Independent recompute from current state to verify deltas.
    static Map<GroupKey, Totals> recompute(
        List<Change> current, Map<String, String> regions,
        ZoneId zone
    ) {
        return current.stream()
            .filter(c -> c.status() == Status.PAID)
            .collect(Collectors.toMap(
                c -> groupOf(c, regions, zone),
                c -> new Totals(1L, c.amountVnd()),
                (a, b) -> new Totals(
                    Math.addExact(a.paidOrders(), b.paidOrders()),
                    a.revenue().add(b.revenue()))
            ));
    }

    public static void main(String[] args) {
        Map<String, String> regions =
            Map.of("C01", "Bắc", "C02", "Nam");
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

        // Interleaved LIVE / BACKFILL / LIVE / BACKFILL stream.
        List<Change> incoming = List.of(
            // Live: may arrive ahead of historical data.
            row("E201", "O101", 2, "C01", Status.PAID,
                "120000", "2026-11-01T16:50:00Z"),
            row("E202", "O102", 1, "C02", Status.PAID,
                "80000", "2026-11-01T17:10:00Z"),
            row("E203", "O103", 1, "C01", Status.PAID,
                "50000", "2026-11-01T17:30:00Z"),

            // Backfill: two replay/stale records and one missing order.
            row("E101", "O101", 1, "C01", Status.PAID,
                "100000", "2026-11-01T16:50:00Z"),
            row("E202", "O102", 1, "C02", Status.PAID,
                "80000", "2026-11-01T17:10:00Z"),
            row("E104", "O104", 1, "C02", Status.PAID,
                "40000", "2026-11-01T18:00:00Z"),
            row("E103B", "O103", 1, "C01", Status.PAID,
                "50000", "2026-11-01T17:30:00Z"),

            // Live: updates and cancellations must fix old contributions.
            row("E204", "O102", 2, "C02", Status.PAID,
                "90000", "2026-11-01T17:10:00Z"),
            row("E205", "O103", 2, "C01", Status.CANCELLED,
                "50000", "2026-11-01T17:30:00Z"),

            // Late backfill: must not overwrite O102/v2.
            row("E102", "O102", 1, "C02", Status.PAID,
                "80000", "2026-11-01T17:10:00Z")
        );

        MaterializedState state = new MaterializedState(regions, zone);
        EnumMap<Outcome, Long> counters =
            new EnumMap<>(Outcome.class);
        for (Outcome outcome : Outcome.values()) {
            counters.put(outcome, 0L);
        }

        for (Change change : incoming) {
            Outcome outcome = state.accept(change);
            counters.merge(outcome, 1L, Long::sum);
        }

        List<Change> current = state.snapshotOrders();
        Map<GroupKey, Totals> report = state.snapshotTotals();
        Map<GroupKey, Totals> rebuilt =
            recompute(current, regions, zone);

        if (!report.equals(rebuilt)) {
            throw new AssertionError(
                "Incremental totals differ from full recompute");
        }

        long paid = current.stream()
            .filter(c -> c.status() == Status.PAID).count();
        BigDecimal revenue = report.values().stream()
            .map(Totals::revenue)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.printf(
            "input=%d applied=%d stale=%d replay=%d sameVersion=%d%n",
            incoming.size(),
            counters.get(Outcome.APPLIED),
            counters.get(Outcome.STALE),
            counters.get(Outcome.REPLAY),
            counters.get(Outcome.SAME_VERSION));

        System.out.printf(
            "currentOrders=%d paid=%d cancelled=%d " +
            "seenEventIds=%d groups=%d revenue=%s%n",
            current.size(), paid, current.size() - paid,
            state.seenEventCount(), report.size(),
            revenue.toPlainString());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> entry) ->
                    entry.getKey().day())
                .thenComparing(entry -> entry.getKey().region()))
            .forEach(entry -> System.out.printf(
                "%s | %s | orders=%d | revenue=%s%n",
                entry.getKey().day(), entry.getKey().region(),
                entry.getValue().paidOrders(),
                entry.getValue().revenue().toPlainString()));

        System.out.println(
            "RECOMPUTE_EQUALS_INCREMENTAL="
            + report.equals(rebuilt));
    }
}
```

### 8.3. Expected Output

```text
input=10 applied=6 stale=2 replay=1 sameVersion=1
currentOrders=4 paid=3 cancelled=1 seenEventIds=9 groups=2 revenue=250000
2026-11-01 | Bắc | orders=1 | revenue=120000
2026-11-02 | Nam | orders=2 | revenue=130000
RECOMPUTE_EQUALS_INCREMENTAL=true
```

### 8.4. Why Is This Result Correct?

- `O101/v2` arrived first, so `O101/v1` from backfill is flagged **STALE** and does not drop `120000` to `100000`.
- `E202` arrives again with the same payload: **REPLAY**; `80000` is not added twice.
- `O104/v1` was absent from current state, so the historical record fills **a missing gap**; total rises by `40000`.
- `E103B` carries a different eventId yet the exact version and content of `O103/v1`: **SAME_VERSION**, not a separate order.
- `O102/v2` supersedes `O102/v1`: adds only **the `10000` difference**, not all `90000`.
- `O103/v2` is `CANCELLED`: retracts `50000` from day 02/11, Bắc; that group reaches zero orders and disappears.
- Late `O102/v1` remains **STALE**, despite carrying a fresh `eventId`.
- Four current orders comprise three paid and one cancelled. Total revenue counts only the three `PAID` orders.

### 8.5. Input Classification and Result Reconciliation

```text
input = applied + stale + replay + sameVersion
      = 6 + 2 + 1 + 1
      = 10

seenEventIds = input - replay
             = 10 - 1 = 9

currentOrders = 4
paidOrders = 3
cancelledOrders = 1

SUM(report.paidOrders) = 1 + 2 = 3
SUM(report.revenue) = 120000 + 130000 = 250000

Full recompute from current-order snapshot
= incremental report after all updates
= 250000 VND
```

This is **logic reconciliation on sample data**, not proof that external transactions/sinks outside the JVM are safe. `recompute` recalculates from the same current-state map to verify contribution math; if **the current-state map itself lost records upstream**, both results match while still being wrong. End-to-end verification requires reconciling against source snapshots/changelogs and pinned progress markers.

### 8.6. Limitations to State Clearly Before Production

- `MaterializedState.accept` uses `synchronized` and in-memory maps. It **does not handle distributed transactions**, process restarts, checkpoints, or two machines writing to a sink concurrently.
- The demo fingerprints **seen eventIds** only, not payloads of **all older versions** per business key. A stale `v1` discarded after `v2` won may not have been conflict-checked across differing `v1` payloads. If audit rules require that, keep version history or a separate historical reconciliation stream.
- Code assumes `Change` comes from `row` with valid IDs, money, and timestamps; real inputs must be normalized and validated completely upfront.
- `regionByCustomer` is a fixed snapshot. If customer regions change retroactively, version reference tables and **recompute join-dependent contributions** with the matching version.
- `CANCELLED` here uses full state snapshots; ledger-based refunds require a distinct model. Never treat this demo as a full accounting ledger processor.
- `seenByEvent` grows with ID count; streaming requires TTLs and state backends aligned to replay rules. Too short a TTL lets late duplicates look fresh.
- Real systems must **commit/recover** `currentByOrder`, totals, dedup indexes, and source progress consistently. Checking versions in application memory without storage CAS/transactions still races.
- When same-version payloads differ, the demo throws; production must persist payloads, reason codes, sources, positions, and decide whether to block publication or quarantine affected scopes.

## 9. When Backfills Replace Whole Report Tables: Staging and Cutover

A large backfill may **recompute entire partitions/days** instead of updating single orders. Here, guarding `orderVersion` on the entity table alone is **not enough**: an old report job can still overwrite a serving `report_generation`.

Recommended general protocol:

```mermaid
flowchart LR
    H["Pin consistent snapshot<br/>and CDC position H"] --> B["Backfill snapshot to H<br/>into staging generation G2"]
    B --> C["Replay/catch-up CDC after H<br/>with version/idempotency"]
    C --> V["Reconcile scope + metrics<br/>and verify zero gaps"]
    V --> G{"Safe to cut over?"}
    G -->|No| X["Keep G1 serving<br/>continue catch-up / fix errors"]
    G -->|Yes| P["Atomic pointer switch<br/>published G1 → G2"]
    P --> L["Only authorized writers<br/>continue updating G2"]
```

### 9.1. Step 1: Pin Snapshot and Progress Marker

A **high-water mark** `H` should come from a source-supported consistent snapshot + CDC mechanism: `snapshot(H)` reflects source state up to `H`, and changes after `H` replay from the log to catch up.

To be right, confirm:

- Which **source and partition** does `H` belong to; is it scalar or a position vector?
- Are snapshots across order and reference tables **transactionally consistent**?
- Can changes occur between snapshot start and `H` capture without landing in either snapshot or CDC?
- Is the CDC log after `H` retained long enough for the entire backfill?

Never pick "job start time" and assume a consistent snapshot. Across multiple partitions, multiple databases, or unreliable CDC, use source-issued barriers, snapshot isolation, or reconciliation protocols.

### 9.2. Step 2: Build in an Isolated Namespace

V2/staging should write to:

```text
report_generation = G2
status = BUILDING
source_snapshot = H
algorithm_version = v2
scope = days/regions targeted for rebuild
```

Dashboards keep reading published `G1`. **Never let G2 overwrite G1 rows piecemeal** while building.

Backfills must record **scope completeness** — verifying all contracted partitions, days, regions, and reference tables finished. A report job finishing cleanly while missing 30% of files remains **BUILDING/FAILED**, never ready to replace live data.

### 9.3. Step 3: Catch Up Live Changes After Snapshot

After computing the snapshot up to `H`, read changes from `H` onward and apply them to G2 using identical dedup, version, and update/retraction rules. If an event appears in both the snapshot and overlapping CDC, stable keys ensure it is **never added twice**.

Meanwhile, G1 can continue receiving live updates so dashboards stay current. G2 must **catch up to a verifiable boundary** or use a dual-write/barrier protocol so no data drops during cutover.

### 9.4. Step 4: Reconcile and Atomically Switch Published Generation

Flip `publishedGeneration=G1` to `G2` only when:

1. Staging scope is marked complete.
2. Source logs up to the cutover cut are caught up with zero gaps.
3. Invalid/duplicate/conflicting records are resolved per policy.
4. Counts and sums by key reconcile or carry **approved explanations** for algorithmic changes.
5. Sinks/readers switch all queries cleanly from G1 to G2.

A general pattern uses a **generation pointer**:

```text
report_pointer:
  metric="daily_paid_revenue"
  publishedGeneration="G1"

candidate:
  generation="G2"
  state="READY"
  sourcePosition=H2
  contractVersion="revenue-v2"

Cutover:
  CAS(publishedGeneration == "G1", set to "G2")
```

Afterward **readers query only one generation**, never UNIONing G1 and G2 fragments. Implementing CAS, transactions, and writer authorization depends on your storage engine; the above is a **conceptual protocol**, not portable SQL/commands.

### 9.5. Blocking Stale Writers Post-Cutover (*Fencing*)

An older backfill or live worker might still be running after `G2` goes live. If it still holds write access to the pointer or table, it can cause **backward overwrites**.

Safeguards include:

- **Monotonic fencing tokens / writer epochs:** the sink rejects writes carrying expired epochs.
- **Per-generation write isolation:** G1 writers can write only G1, never G2.
- **CAS with `expectedGeneration`:** swap pointers only when still at the expected generation.
- **Leases checked at the sink:** verify tokens at storage, not only in worker RAM.

**Stopping old workers via signals alone** does not block in-flight write requests already sent over the network arriving late at the DB. The sink must enforce fencing.

## 10. Timeline Example of a Generation Overwrite Bug

```text
T0: G1 (live) serves Nov 02 revenue = 90000.
T1: Backfill B starts recomputing Nov 02 from a snapshot lacking O104.
T2: Live receives O104=40000; G1 rises to 130000.
T3: Backfill B finishes with 90000 and directly overwrites
    the serving report table.
    → BUG: dashboard reverts to 90000.

Safe approach:
T1: B writes only to staging G2=90000.
T2: Live writes G1=130000 while CDC captures O104.
T3: G2 replays/catches up O104 → 130000.
T4: Reconcile G2 completeness and matching source position.
T5: Atomically swap publishedGeneration G1→G2.
    → CORRECT: users see 130000, never incomplete 90000.
```

If G2 changes tax calculation logic, its valid output may **legitimately differ from 130000**. Never blindly assert `G1 == G2`; reconcile against **V2 metric definitions**, inputs, and components explaining the difference.

## 11. When to Use Deltas vs. When to Rebuild?

| Need | Suitable approach | Condition |
|---|---|---|
| Fill a few missing versioned orders | Conditional per-order upsert + adjust contributions | Keys/versions exist; old/new contributions known |
| Redelivery after crash | Idempotent event processing | `eventId`/idempotency key + consistent state/commit |
| Edit order amount/status/region | Retract old + add new | Prior state or ledger suffices for delta |
| Add new report group from historical attributes | Rebuild from raw/validated detail | Raw retains needed fields at valid versions |
| Change key normalization or timezone | Usually rebuild or proven migration | Verify whether old state holds info to regroup |
| Recompute entire day after pipeline bug | Staging generation + catch-up + cutover | Snapshot/CDC available without gaps |
| Replace `SUM/COUNT` with exact median | Rebuild or maintain richer state structure | Old sum/count lacks distribution |
| Backfill without source order/version | Isolate by period or fix source | Cannot pick winner by arrival time alone |

Notably, **changing algorithms** differs from **missing data under the same algorithm**. Comparing per-order versions guards against stale records, yet never ensures two report rows share **the same business meaning**. Never mix `algorithmVersion=v1` and `v2` in one group without an explicit conversion rule.

## 12. Streaming: Event Time, Windows, and Retroactive Records

In streaming, live processing maintains `(region, windowStart)` state while backfills may deliver events belonging to **already-closed windows**.

### 12.1. Identify Which Timestamp Is Business Time

- **Event time (`occurredAt`):** when the transaction happened; used for daily/windowed grouping when contracted.
- **Ingestion time (`receivedAt`):** when the system received the message.
- **Processing time (`processedAt`):** when the job executes; backfills running today get today's processing time.

If backfills use `processedAt` to assign sales dates, last week's transactions get booked into today's revenue. Always preserve **original event time** and `ZoneId` rules during reprocessing.

### 12.2. Watermarks Do Not Decide "Winning Version"

**Watermarks** manage estimated event-time progress and window closure/triggers. They **do not** replace business versions, eventIds, or source sequences.

An `O101/v1` arriving past a window's watermark does not become newer than `O101/v2`. Conversely, a **correction v3** with a very old event time can still be the newest business update requiring retroactive reporting policy.

When backfilling events past the live engine's lateness horizon:

- **Recompute historical partitions in a new generation**, or
- Emit **corrections/upserts/retractions** if state and sinks support it.
- If state expired past TTL, never assume you can subtract old contributions without raw source or detail tables.
- If policy forbids editing closed periods, specify **accounting period locks and post-close adjusting entries**, rather than quietly rewriting old reports.

### 12.3. State TTL, Replays, and Cancellations

Align TTLs for dedup state and aggregate state with:

- Maximum source delay.
- Allowed backfill/replay window.
- Allowed correction horizon on published windows.
- Read-back retention on brokers/files/object storage.
- Evidence obligations and storage limits.

A `Set<eventId>` kept for 24 hours cannot deduplicate an event backfilled 30 days later. You may need **durable unique constraints at the sink**, versioned current-state tables, or generation-based rebuilds.

## 13. Distributed Processing and Write Races

### 13.1. Same Key Must Have One Commit Rule

If live worker A and backfill worker B both modify `O101`:

```text
A reads state O101/v1
B reads state O101/v1
A prepares update O101/v2
B prepares backfill write O101/v1
```

If both execute unguarded writes, B can win last. Even if A checked `v2>v1` in RAM, B's write can land afterward.

Enforce consistency at storage/processors:

- Partition/assign ownership by `orderId` and process sequentially under a checkpointed owner, or
- Use **CAS/conditional updates/transactions** on `orderVersion` at the sink, or
- Build isolated generations published via barriers and fencing.
- For summary tables, guarantee **atomicity of retract/add contributions** or idempotent recomputation.

### 13.2. Fan-Out, Skew, and Backpressure

A single change can shift groups or trigger multi-source joins. Backfilling millions of rows alongside live traffic can cause:

- Queue buildup, high consumer lag, and stalled watermarks.
- Bloated state stores, slow checkpoints, or timeouts.
- Hot-key contention on heavily updated entities.
- Sink overload from `UPSERT`/delta storms.
- Inconsistent reference cache refreshes between live and backfill jobs.

Throttle **backfill rates** to match downstream capacity; prioritize live streams when SLAs require. Track queue lag, throughput, p95/p99 latency, checkpoint duration, state size, retry rate, sink conflicts, and catch-up time. **Never overwrite event time with processing time** just to dodge late events or shrink state.

### 13.3. Never Substitute `parallelStream()` for Orchestration

Java's `parallelStream()` runs multi-threaded **inside one JVM**. It provides no database version constraints, durable checkpoints, watermarks, or source progress coordination. Avoid racing on shared `HashMap`s in lambdas by using proper collectors; business versioning and publication policies still require separate architectural design.

## 14. Error Handling: Never Let Bad Records Corrupt Current State

A sound pipeline classifies cleanly:

| Category | Example | Handling |
|---|---|---|
| **Invalid input** | Non-numeric amount, missing orderId | Quarantine with reason; leave state untouched |
| **Exact event replay** | Same eventId, same payload | Do not reapply delta |
| **Stale version** | O101/v1 arrives after O101/v2 | Record stale metric; never decrement current version |
| **Same business version** | Different eventId, same version & payload | Do not double-add; log delivery proof |
| **Conflict** | Same orderId/version, differing amount | Block or quarantine; never choose arbitrarily |
| **Missing reference** | Customer C99 has no region | Never guess; wait/report unmatched per contract |
| **Transient I/O** | Timeout, sink disconnect | Bounded retry, idempotency, backoff |
| **Partial commit** | Current order updated, aggregate missed | Transaction/outbox/reconcile/rebuild per contract |
| **Incomplete backfill** | Missing partition, file, or CDC gap | Keep in staging; block publication |
| **Stale writer** | G1 job writes after G2 cutover | Fencing tokens, write ACLs, generation CAS |

Never catch everything with `catch (Exception) { return false; }`, hiding whether records failed due to bad data or infrastructure errors. That destroys reconciliation and lets backfills report "complete" while missing records.

## 15. Pre-Publish Consistency Verification

### 15.1. Reconciling Current State Against Reports

Key invariant:

\[
\mathrm{Aggregate}(g)
= \sum_{\substack{o \in \mathrm{CurrentOrders}\\
\mathrm{status}(o)=\mathrm{PAID},\;\mathrm{group}(o)=g}}
(\mathrm{count}=1,\mathrm{amount}(o)).
\]

In words: every **current** `PAID` order contributes **exactly once** to one group when join and group contracts are unique.

In the Java demo:

```text
10 deliveries
= 6 applied
+ 2 stale
+ 1 replay
+ 1 same business version

4 current orders
= 3 PAID + 1 CANCELLED

Report after all events:
Bắc / 01-11 = 120000
Nam / 02-11 = 90000 + 40000 = 130000

Total = 250000
```

If a report shows `330000`, `O102/v1`'s `80000` was likely never retracted before adding `O102/v2`. If `300000`, `O103/v2 CANCELLED` likely failed to retract `50000`. Specific mismatch amounts help pinpoint bugs fast.

### 15.2. Operational Metrics

| Metric | Meaning |
|---|---|
| `live_input_count`, `backfill_input_count` | Volume contributed by each path |
| `applied_count`, `stale_count`, `replay_count`, `same_version_count` | Explains records that did not mutate state |
| `conflict_count`, `invalid_count`, `unmatched_count` | Data quality and investigation scope |
| `current_order_count`, `paid_order_count` | Current state counts by business key |
| `aggregate_count`, `aggregate_amount` | Validates deltas and group outputs |
| `source_checkpoint/position` | Proves read and catch-up progress |
| `backfill_scope_complete`, `staging_ready` | Proves generation eligibility for publish |
| `published_generation`, `writer_epoch` | Guards against stale-writer overwrites |
| `watermark_lag`, `consumer_lag`, `state_size` | Tracks lateness and resource usage |
| `sink_write_conflict`, `retry_count`, `checkpoint_failure` | Surfaces transaction/idempotency issues |

Monitor **per group key** and per source/partition rather than summing globally; opposite-sign errors across regions can cancel out in grand totals while breaking per-group accuracy.

### 15.3. Minimum Test Suite

1. **Stale backfill after newer live:** `O101/v2` beats `O101/v1` regardless of arrival order.
2. **Same `eventId` redelivery:** produces no second delta.
3. **Same version, different payload:** catches `CONFLICTING_BUSINESS_VERSION`, never picks silently.
4. **Same `eventId`, different payload:** catches `CONFLICTING_EVENT_ID`.
5. **New version edits amount:** total shifts only by the **net difference**.
6. **New version changes day/region group:** old group drops, new group rises, global order count unchanged.
7. **Order cancellation:** retracts group contribution; empty groups clean up properly.
8. **Order absent from live yet present in backfill:** filled exactly once.
9. **Late event past TTL:** follows documented policy without falsely claiming eternal deduplication.
10. **Crash between current-state and aggregate updates:** transactions, replays, or reconciliation prevent drift.
11. **Backfill missing a partition:** G2 stays `BUILDING/FAILED` and cannot publish.
12. **G1 writes late post-cutover:** sink rejects via fencing/epoch.
13. **V1/V2 algorithm difference:** differences explained by metric version rather than blending results.
14. **Replay after restore:** final output matches rebuild from identical source/version without retry inflation.

## 16. Common Mistakes

- **"Written later means newer":** false when backfills carry older versions.
- **"Backfill ran later so its output is more complete":** it may have read only a partial snapshot.
- **"`eventTime` alone picks the newest record":** event time does not guarantee business state mutation order.
- **"Higher offset means higher `orderVersion`":** offsets measure read position, not entity version.
- **"`DISTINCT` is enough":** fails on updates, cancellations, and same-ID payload conflicts.
- **"Adding a new record just adds its new amount":** forgets retracting the prior contribution.
- **"Region edits only update the customer field":** must migrate contributions from old group to new group.
- **"CAS on the order table guarantees aggregates are right":** aggregate/report deltas must synchronize too.
- **"Every event is a full snapshot":** ledger captures/refunds cannot use max-version selection.
- **"Partition-overwriting during backfill is safe":** unsafe without full live catch-up and controlled publish.
- **"Having checkpoints prevents double writes":** requires source, state, and sink coordination.
- **"Switching `reportGeneration` automatically makes data right":** generations only isolate boundaries; reconciliation is still mandatory.
- **"Stopping G1 workers is enough":** in-flight writes from G1 can arrive late; enforce sink fencing.
- **"Checking only global totals":** misses offsetting errors across days, regions, and versions.
- **"Running backfills as fast as possible":** starves live streams and overloads state/checkpoints.

## 17. Self-Practice Exercises

1. Live processes `O101/v5` first; backfill sends `O101/v4` later. If both run unguarded `UPSERT`, what can happen? Write the proper conditional write clause.
2. Two records share `(orderId,version)` with amounts `100000` and `110000`. Why shouldn't you pick the newer `processedAt` unless contracted?
3. `O102` changes from `PAID 80000` to `PAID 90000`. Compute the exact delta and explain why adding `90000` again is wrong.
4. `O103` shifts from `PAID` to `CANCELLED` after its report day closed. Propose two policies: **amending old reports** vs. **posting current-period adjustments**.
5. An order changes `customerId`, changing its region. Write the update formulas for both groups using `oldContribution` and `newContribution`.
6. The same `eventId` is published at two different offsets. Can offsets serve as business deduplication keys? Why or why not?
7. A backfill snapshots up to `H`, yet CDC resumes at `H+10`. What do those 10 missing positions cause? How do you prove zero gaps?
8. Live shows report revenue `130000`, while staging backfill holds `90000`. Which checks must pass before switching `publishedGeneration`?
9. A G1 worker sends late writes after G2 published. Design sink-level fencing tokens or `expectedGeneration` checks.
10. Stored state keeps only `SUM/COUNT`, yet a new algorithm groups by `currency`. Can old state split by currency simply by changing keys? What source is needed?
11. Propose metrics distinguishing records skipped due to `STALE`, `REPLAY`, `CONFLICT`, and `INVALID`.
12. Write a Java test permuting live/backfill order while preserving reliable versions, verifying **current state and group totals**. Handle conflict cases separately.
13. An old-date event arrives past watermarks and aggregate state TTL. Under what conditions do you backfill via a new generation, update directly, or reject with a reason code?
14. Explain why `RECOMPUTE_EQUALS_INCREMENTAL=true` in the demo is a useful check yet **insufficient** to prove source snapshots, CDC offsets, and sinks are all correct.

**Takeaway:** To coordinate **live processing and backfills** without wrong overwrites, separate three axes: **entity business version**, **source progress/offset**, and **published output generation**. For state snapshots, accept only newer versions under reliable ordering, catch duplicates and conflicts, and **retract old contributions before adding new ones**. For batch backfills, build in **staging**, catch up live updates, reconcile, and publish via **fenced atomic cutovers**. In `DATA_PROCESSING`, this keeps Java Collections/Stream API, batch, streaming, and distributed pipelines accurate across retries, late data, windows, state, backpressure, and algorithm changes.
