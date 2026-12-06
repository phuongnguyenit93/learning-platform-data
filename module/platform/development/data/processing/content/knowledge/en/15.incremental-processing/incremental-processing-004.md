# Reading Changes via Logs or Change Data Capture (CDC)

> **Chapter:** Incremental Processing  
> **Module:** DATA_PROCESSING  
> **Focus:** Reading data-source changes instead of scanning entire tables; handling inserts, updates, and deletes properly; preserving consistency across snapshots, logs, state, checkpoints, and aggregated results.

## Learning Objectives

After this lesson, you can:

1. Distinguish between **full snapshot reads**, **timestamp polling**, and **change log / Change Data Capture (CDC) reading**.
2. Explain the origin, role, and limits of **WAL, binlog, redo/transaction logs**, as well as log positions, offsets, transaction IDs, and commit times.
3. Design a **change event** contract including keys, operations, before/after values, schema versions, and traceability metadata.
4. Analyze how to combine **initial snapshot + log stream** without dropping or double-counting changes at the handoff boundary.
5. Maintain **materialized state** by key and update aggregates incrementally by **retracting old contributions + adding new contributions** on `UPDATE` or `DELETE`.
6. Write a **Java 17 example with Collections and the Stream API** classifying replays, version conflicts, gaps, and invalid data, reconciling final results against recomputation from state.
7. Describe additional requirements for **batch, streaming, and distributed processing**: state, ordering, windows, backpressure, checkpoints, idempotency, retention, and schema changes.

## 1. Why Read Changes Instead of Scanning Entire Data?

Suppose table `order_line` holds **20 million rows**. Each hour only 10,000 rows are inserted, updated, or deleted. If every report refresh runs:

~~~sql
SELECT order_id, sku, quantity, unit_price_vnd
FROM order_line;
~~~

the pipeline must transfer, parse, normalize, and reprocess all 20 million rows even though most data is unchanged. This can drive up DB load, report latency, network costs, and storage usage.

**Incremental processing** aims to process only changes since the prior progress marker. Two views of data must be distinguished:

- **Current state:** what rows does the table currently contain?
- **Change history:** from the prior marker until now, which rows were inserted, updated, or deleted, and in what order?

Querying the current table usually reveals only **latest values**. CDC can provide the sequence of actions transitioning from old state to new state, helping downstream maintain a **materialized view** instead of recomputing from scratch.

In **DATA_PROCESSING**, CDC serves as an input source for **normalization, filtering, transformation, joining, grouping, and aggregation**. Reading changes correctly is only step one: you must also design how to **apply changes effectively once in business impact** and verify results after failures.

### 1.1. Example: A Changing Sales Table

Initially:

| orderId | sku | quantity | unitPriceVnd | Current value |
| --- | --- | ---: | ---: | ---: |
| O-01 | PEN | 2 | 5,000 | 10,000 |
| O-02 | BOOK | 1 | 20,000 | 20,000 |
| O-03 | PEN | 1 | 5,000 | 5,000 |

Initial totals:

~~~text
PEN  = 15,000 VND
BOOK = 20,000 VND
TOTAL = 35,000 VND
~~~

Then the source emits three changes:

1. `UPDATE O-01`: PEN quantity from 2 to 4.
2. `DELETE O-02`: delete BOOK row.
3. `INSERT O-04`: insert BOOK, quantity 2, unit price 20,000.

Correct result:

~~~text
PEN  = 25,000 VND    (+10,000 over initial)
BOOK = 40,000 VND    (-20,000 then +40,000)
TOTAL = 65,000 VND
~~~

**Do not blindly add O-01's new value to the old total**: doing so turns PEN into 35,000 instead of 25,000. An `UPDATE` event typically represents a **state replacement**, not an independent new sale to add on top.

## 2. Ways to Detect Changed Data

| Method | How it works | Strengths | Risks and limitations |
| --- | --- | --- | --- |
| **Full snapshot** | Read whole table at a consistent cut | Simple to reason about; enables recompute and reconciliation | Expensive on large tables; hard to update continuously |
| **Polling via `updated_at`** | Query rows with timestamp newer than watermark | Minimal CDC infrastructure needed | Can miss DELETEs, timestamp ties, late commits, or rows updated without touching the column |
| **Polling via version/sequence** | Query rows with increasing version | Good when source has a version contract | Must manage version integrity and lifecycle; DELETEs still need traces |
| **Change table / trigger** | Source writes change copies to a dedicated table | Controls captured operation types | Adds transaction overhead; requires sync/cleanup |
| **Log-based CDC** | Reads changes written to transaction logs | Captures INSERT/UPDATE/DELETE; avoids continuous full table scans | Depends on DBMS, log permissions, retention, schema, and connector ops |
| **Transactional outbox** | Writes business data and outbox row in one transaction, then publishes | Ideal for application-defined **business events** | Requires managing outbox, publisher/CDC, idempotency, and retention lifecycle |

### 2.1. Why Timestamp Polling Easily Misses Rows

Suppose:

~~~sql
SELECT *
FROM order_line
WHERE updated_at > :last_seen_at;
~~~

If two rows share the same `updated_at` and the program saves only `MAX(updated_at)` of the prior batch, the next `>` query can skip rows committed late with that same timestamp. Using `>=` reduces some risk but causes replays needing deduplication; you must still examine commit order, timestamp precision, clocks, and composite cursors.

Additionally, a **physically deleted** row disappears from the table, so polling surviving rows never observes the `DELETE` action. Doing it right requires **tombstones, change tables, contracted soft deletes**, or log reading.

**Polling can suffice** when data is small, updates are slow, hard deletes do not occur, and the source provides a reliable monotonic cursor. Never claim a simple `updated_at` query offers CDC-grade guarantees equivalent to reading transaction logs.

## 3. Transaction Logs and CDC Streams

Many databases use a **transaction log** for durability and recovery. Depending on the engine, it is called **WAL** (write-ahead log), **binlog**, **redo log**, or an equivalent change log.

Conceptually:

~~~mermaid
flowchart LR
    A["App writes INSERT / UPDATE / DELETE"] --> B["DB transaction"]
    B --> C["Transaction log"]
    C --> D["CDC connector / log reader"]
    D --> E["Change events + source position"]
    E --> F["Broker / CDC batch"]
    F --> G["Normalize + validate + dedup"]
    G --> H["Materialized state"]
    H --> I["Aggregate / join / sink"]
~~~

A CDC connector reads committed source changes, converts them into **change events**, and tracks read positions. **Log format, retention policies, snapshot modes, and before-image availability depend on the specific database product and configuration**; do not infer from a generic diagram that every connector supplies every attribute.

### 3.1. Different Timestamps and Positions

| Field | Indicates | Do not confuse with |
| --- | --- | --- |
| **Log position / LSN** | Progress position in the source's log | An individual order's version |
| **Broker partition/offset** | Message position within a broker partition | Origin DB's LSN |
| **Transaction ID** | Group of changes in the same transaction | Global order directly comparable across all sources |
| **Commit time** | When a transaction committed per source capability | Business event time or absolute cross-partition ordering |
| **Event time** | When the business-meaningful event occurred | When the CDC connector read it |
| **Read/processing time** | When the pipeline observes or processes the message | Transaction commit time |
| **Entity version** | Row/entity version per application contract | DB log offset or transaction sequence |

A log position can be ordered within **a single source stream**, yet once published across a multi-partition broker, comparing an offset in partition A with partition B has no meaning. To reproduce accurately, store **source namespace + partition/stream + position + transaction context**.

### 3.2. CDC Reflects Committed Changes, Not Automatically Business Events

A single SQL statement or internal job might update the same order multiple times; CDC emits table changes however the source wrote them. Never automatically interpret every `UPDATE` as "customer bought more."

Conversely, a **domain event** like `PaymentCaptured` is a business assertion that the app can write via a **transactional outbox**. CDC captures database mutations; an outbox lets the application control emitted message semantics. Both can be combined, yet they are **not identical**.

## 4. Contract for a Change Record

A reliable CDC message must provide enough to answer: **which row changed, how did it change, from which transaction/source, and how far have we processed?**

| Component | Example | Role |
| --- | --- | --- |
| `source` | `sales-db/order_line` | Data namespace |
| `sourcePosition` | `LSN-000104` | Illustrative log position, not a vendor-standard LSN format |
| `transactionId` | `tx-18` | Groups multiple changes in one transaction |
| `operation` | `SNAPSHOT`, `INSERT`, `UPDATE`, `DELETE` | Application semantics |
| `primaryKey` | `orderId=O-01` | Selects row in materialized state |
| `before` | `PEN,2,5000` | Old contribution/state, if source supplies it |
| `after` | `PEN,4,5000` | New contribution/state, if row survives |
| `sourceCommitTime` | `2026-11-01T10:05:00Z` | Commit timestamp info |
| `schemaVersion` | `order_line_v1` | Decodes structure and units accurately |
| `snapshotMarker` | `true/false` | Distinguishes snapshot rows from log events |

Example JSON using a **custom schema designed for this lesson**:

~~~json
{
  "source": "sales-db/order_line",
  "sourcePosition": "LSN-000104",
  "transactionId": "tx-18",
  "operation": "UPDATE",
  "primaryKey": {"orderId": "O-01"},
  "before": {
    "sku": "PEN", "quantity": 2, "unitPriceVnd": 5000
  },
  "after": {
    "sku": "PEN", "quantity": 4, "unitPriceVnd": 5000
  },
  "sourceCommitTime": "2026-11-01T10:05:00Z",
  "schemaVersion": "order_line_v1"
}
~~~

**This is not a mandatory universal CDC format.** Real connectors may use different operation names, wrap messages in distinct envelopes and transaction metadata, emit only `after` without `before`, or encode DELETEs as special tombstones.

### 4.1. Meaning of `before` and `after`

| Operation | `before` | `after` | Downstream meaning |
| --- | --- | --- | --- |
| **SNAPSHOT** | Usually absent | Row at consistent snapshot | Initialize state |
| **INSERT** | Absent | New row | Add state/contribution |
| **UPDATE** | Old row if supported | New row | Retract old contribution, add new contribution |
| **DELETE** | Old row if supported | Absent | Remove row from state and retract contribution |
| **Tombstone** | Protocol-dependent | May be null payload | Supports key deletion/compaction at transport layer; read schema carefully |

When the source omits `before`, downstream can retrieve the **prior state held by key** to compute deltas. Lacking both `before` and stored prior state, you cannot accurately retract the old contribution from an UPDATE's `after` alone.

### 4.2. Distinguishing NULL Values from DELETE Actions

A field `quantity = null` inside an **UPDATE record** does not imply row deletion. DELETE is an **operation**, not inferred from a column becoming null.

If the schema supports **partial updates** sending only changed columns, `after` is not necessarily a complete row. You must merge it cleanly with prior row state per contract rather than defaulting omitted columns to null.

## 5. Combining Initial Snapshot and Log Without Losing Changes

When enabling CDC on a pre-populated table, reading the log from **now** is not enough: downstream would miss all pre-existing rows. An **initial state bootstrap** phase is required.

~~~mermaid
flowchart TD
    A["Select consistent log marker / position"] --> B["Read table snapshot"]
    B --> C["Initialize materialized state"]
    C --> D["Apply changes after pinned marker"]
    D --> E["Track offset/LSN + checkpoint"]
    E --> F["Update continuously"]
    G["Log retained or buffered during snapshot"] --> D
~~~

### 5.1. The Dangerous Boundary

Suppose:

~~~text
10:00:00  Begin reading snapshot
10:00:01  App executes UPDATE O-01 from quantity=2 to quantity=4
10:00:04  Snapshot read finishes
10:00:05  Connector begins reading log
~~~

If the snapshot contains the **old** value while the log starts at 10:00:05, the 10:00:01 change is lost. If the snapshot already includes the **new** value and the connector replays the same UPDATE without consistent handling downstream, the change may be applied wrongly or twice.

### 5.2. A Principled Safe Design

Depending on source/connector capabilities, a strategy is:

1. Record the **log position** tied to a consistent snapshot.
2. Read the snapshot aligned to that cut, or **buffer/reconcile logs emitted during the snapshot** per connector protocol.
3. Apply only subsequent changes not already reflected in the initial state.
4. Persist the **snapshot marker, log position, and downstream state** sufficiently for recovery.
5. Verify row counts and values against a source snapshot at a comparable boundary.

**Not every database allows simply running "grab LSN then SELECT table"** to obtain an LSN-consistent snapshot. Locking, isolation levels, logical snapshots, buffering, and handoffs must follow the documentation of your specific engine/connector.

### 5.3. What If New Data Mutates During Bootstrap?

Options include:

- A connector with supported, tested **initial snapshot + log handoff**.
- A **log-first + buffer + snapshot reconciliation** design aligned by transaction marker.
- A consistent snapshot taken under a brief write freeze if business and source permit.

What you must never do is **scan the table once and assume all mid-scan changes will naturally appear in the next poll**. Deleted or overwritten updates may leave no trace in the current table.

## 6. From Changelog to Materialized State and Incremental Aggregation

An `order_line` row contributes revenue:

\[
contribution(row)=quantity\times unitPriceVnd
\]

We maintain:

- `currentByOrderId`: current row (or deleted status) by key.
- `revenueBySku`: total **current-state** revenue by SKU.
- `lastVersionByOrderId` or applied position/offset: guards change acceptance rules.

For a change from old row \(old\) to new row \(new\):

\[
Aggregate_{\mathrm{after}} =
Aggregate_{\mathrm{before}}
-contribution(old)
+contribution(new)
\]

Where `null` contributes 0, **and retractions/additions must target each matching SKU**. If `old.sku != new.sku`, subtract from the old group and add to the new group.

### 6.1. Operations and Deltas

| Operation | Old | New | Group delta |
| --- | --- | --- | --- |
| `INSERT` | None | PEN 2 × 5,000 | PEN **+10,000** |
| `UPDATE` same SKU | PEN 2 × 5,000 | PEN 4 × 5,000 | PEN **−10,000 + 20,000 = +10,000** |
| `UPDATE` changed SKU | PEN 2 × 5,000 | BOOK 1 × 20,000 | PEN **−10,000**, BOOK **+20,000** |
| `DELETE` | BOOK 1 × 20,000 | None | BOOK **−20,000** |

Simply reading `after` and adding every change event's amount **miscalculates UPDATEs and fails on DELETEs**.

### 6.2. Principles for Applying a Change

~~~text
1. Read and decode the change envelope.
2. Validate schema, operation, key, and data domain.
3. Check replay, version/sequence, gaps, and before-image.
4. Compute new keyed state and aggregate deltas in a staging structure.
5. Check overflow, invariants, and affected groups.
6. Commit new state, aggregates, and source progress via an appropriate mechanism.
7. Publish results as snapshot/upsert or idempotent delta.
~~~

**Important:** This list describes business logic. In production systems, the commit step may require **transactions, checkpoints, and idempotent sinks**. Using `HashMap` or `TreeMap` in RAM does not turn multiple writes into a crash-durable transaction.

### 6.3. Which States Can Be Updated via Deltas?

| Aggregation | Convenient to update from deltas? | Required retained state |
| --- | --- | --- |
| `sum` | Yes: subtract old, add new | Per-key sum; overflow checks |
| `count` | Yes: INSERT +1, DELETE −1, UPDATE unchanged if scope unchanged | Per-group/scope count |
| `average` | Yes via `sum,count`, never edit mean directly | `(sum,count)` pair |
| `min/max` | Hard when deleting the min/max row | Multiset, auxiliary structure, or recompute |
| `distinct count` | Must handle key deletion/retraction | Reference counts or appropriate state |
| `p95/p99` | Needs structures supporting delete/update or recompute | Counted histogram, suitable sketch, or raw data |
| Join with changing table | Yes, if prior state and old results to retract are known | Keyed join state, revisions, and policy |

Not every algorithm has a trivial inverse. **Subtracting totals is necessary, yet insufficient to "undo" every statistic.**

## 7. Walkthrough Scenario: Eleven Change Deliveries and Exceptions

To illustrate clearly, assume `order_line` has **one row per `orderId`**. In a system allowing multiple line items per order, the proper key must be **`lineId` or `(orderId,lineId)`**; never conflate lines belonging to the same order.

**Exercise assumptions:** the source supplies **versions incrementing by 1 per `orderId` key**, including across DELETEs; UPDATE/DELETE carry full old rows; snapshots appear only at initialization. This is a **simulated contract for learning**, not an automatic guarantee of every CDC connector. In real applications, ordering must use **source position/transaction context** and state tailored to your chosen engine.

### 7.1. Eleven Change Event Deliveries

| Delivery | Order | Version | Operation | Old → New | Decision |
| --- | --- | ---: | --- | --- | --- |
| D-01 | O-01 | 1 | SNAPSHOT | null → PEN, 2 × 5,000 | APPLIED |
| D-02 | O-02 | 1 | SNAPSHOT | null → BOOK, 1 × 20,000 | APPLIED |
| D-03 | O-03 | 1 | SNAPSHOT | null → PEN, 1 × 5,000 | APPLIED |
| D-04 | O-01 | 2 | UPDATE | PEN, 2 × 5,000 → PEN, 4 × 5,000 | APPLIED |
| D-05 | O-01 | 2 | UPDATE | Identical to D-04 change | DUPLICATE |
| D-06 | O-01 | 2 | UPDATE | PEN, 2 × 5,000 → PEN, 3 × 5,000 | CONFLICT |
| D-07 | O-02 | 2 | DELETE | BOOK, 1 × 20,000 → null | APPLIED |
| D-08 | O-04 | 1 | INSERT | null → BOOK, 2 × 20,000 | APPLIED |
| D-09 | O-03 | 3 | UPDATE | PEN, 1 × 5,000 → PEN, 2 × 5,000 | PENDING (missing version 2) |
| D-10 | O-02 | 1 | SNAPSHOT | Old snapshot of O-02, after DELETE v2 | STALE |
| D-11 | O-05 | 1 | INSERT | null → PEN, **−1** × 5,000 | INVALID |

With six changes applied, final materialized state is:

| Order | Final state | Contribution |
| --- | --- | ---: |
| O-01 | PEN, 4 × 5,000 | 20,000 VND |
| O-02 | **Deleted**, still remembers version 2 | 0 VND |
| O-03 | PEN, 1 × 5,000 | 5,000 VND |
| O-04 | BOOK, 2 × 20,000 | 40,000 VND |

Final totals:

\[
PEN=20000+5000=25000\ \text{VND}
\]

\[
BOOK=40000\ \text{VND},\quad TOTAL=65000\ \text{VND}
\]

### 7.2. Timeline of Changes and Totals

| After APPLIED delivery | PEN | BOOK | Total |
| --- | ---: | ---: | ---: |
| D-01 | 10,000 | 0 | 10,000 |
| D-02 | 10,000 | 20,000 | 30,000 |
| D-03 | 15,000 | 20,000 | 35,000 |
| D-04 | 25,000 | 20,000 | 45,000 |
| D-07 | 25,000 | 0 | 25,000 |
| D-08 | 25,000 | 40,000 | **65,000** |

Deliveries `D-05`, `D-06`, `D-09`, `D-10`, and `D-11` **do not alter published state**. If a record remains `PENDING`, the program **cannot claim continuous processing of the entire source history**: it reports only the sum of safely applied changes.

Reconciling delivery counts:

\[
11=6_{\mathrm{applied}}+1_{\mathrm{duplicate}}+
1_{\mathrm{conflict}}+1_{\mathrm{stale}}+
1_{\mathrm{pending}}+1_{\mathrm{invalid}}
\]

**Units must stay consistent:** the table above counts **change deliveries**, not 11 distinct business transactions. `D-05` is a replay and `D-10` is a late old snapshot; neither increases the order count.

## 8. Java 17: Applying a Changelog to State and Aggregates

The program below uses **Java 17, `record`, `Map`, `List`, `TreeMap`, and `Collectors`**. It simulates single-process in-RAM state and classifies:

- `APPLIED`: valid change updating state.
- `DUPLICATE`: same version and identical content to the most recently accepted change.
- `CONFLICT`: same version with differing content, or before-image mismatch against state.
- `STALE`: version older than current state; **does not assert exact replay** because the demo does not retain full history.
- `PENDING`: missing base state or intermediate version; refuses to skip over gaps.
- `INVALID`: fails schema/domain validation.

In this code, `SNAPSHOT` is a **simulated dataset** operation used to initialize an order with no prior state. `deliveryId` tracks deliveries for reconciliation and must never serve as version or source log offset.

### 8.1. Complete Program

Save as **CdcIncrementalDemo.java** and run on **Java 17 or later**:

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class CdcIncrementalDemo {
    enum Operation { SNAPSHOT, INSERT, UPDATE, DELETE }
    enum Outcome {
        APPLIED, DUPLICATE, CONFLICT, STALE, PENDING, INVALID
    }

    record Line(String sku, long quantity, long unitPriceVnd) {
        long amountVnd() {
            return Math.multiplyExact(quantity, unitPriceVnd);
        }
    }

    record Change(
        String deliveryId,
        String orderId,
        long version,
        Operation operation,
        Line before,
        Line after
    ) {}

    // Business signature of a change, EXCLUDING deliveryId.
    record Signature(
        long version, Operation operation, Line before, Line after
    ) {
        static Signature of(Change e) {
            return new Signature(
                e.version(), e.operation(), e.before(), e.after());
        }
    }

    // Retains version even after row is DELETEd.
    record RowState(
        long lastVersion, Line current, Signature lastAccepted
    ) {}

    record Decision(
        String deliveryId, Outcome outcome, String reason
    ) {}

    static Line normalizeLine(Line line) {
        if (line == null) return null;
        return new Line(
            line.sku() == null ? null
                : line.sku().trim().toUpperCase(Locale.ROOT),
            line.quantity(), line.unitPriceVnd());
    }

    static Change normalize(Change e) {
        if (e == null) return null;
        return new Change(
            e.deliveryId() == null ? null : e.deliveryId().trim(),
            e.orderId() == null ? null : e.orderId().trim(),
            e.version(), e.operation(),
            normalizeLine(e.before()), normalizeLine(e.after()));
    }

    static String validateLine(Line line) {
        if (line == null) return null;
        if (line.sku() == null
            || !Set.of("PEN", "BOOK").contains(line.sku())) {
            return "INVALID_SKU";
        }
        if (line.quantity() <= 0L) return "INVALID_QUANTITY";
        if (line.unitPriceVnd() <= 0L) return "INVALID_PRICE";
        try {
            line.amountVnd();
        } catch (ArithmeticException ex) {
            return "LINE_AMOUNT_OVERFLOW";
        }
        return null;
    }

    static String validationError(Change e) {
        if (e == null) return "NULL_CHANGE";
        if (e.deliveryId() == null || e.deliveryId().isBlank()) {
            return "MISSING_DELIVERY_ID";
        }
        if (e.orderId() == null || e.orderId().isBlank()) {
            return "MISSING_ORDER_ID";
        }
        if (e.version() <= 0L) return "INVALID_VERSION";
        if (e.operation() == null) return "MISSING_OPERATION";

        boolean shapeOk = switch (e.operation()) {
            case SNAPSHOT, INSERT ->
                e.before() == null && e.after() != null;
            case UPDATE ->
                e.before() != null && e.after() != null;
            case DELETE ->
                e.before() != null && e.after() == null;
        };
        if (!shapeOk) return "INVALID_CHANGE_SHAPE";
        String beforeError = validateLine(e.before());
        if (beforeError != null) return "BEFORE_" + beforeError;
        String afterError = validateLine(e.after());
        if (afterError != null) return afterError;
        return null;
    }

    static Decision decision(
        Change e, Outcome outcome, String reason
    ) {
        return new Decision(
            e == null ? "<null>" : e.deliveryId(), outcome, reason);
    }

    static final class Engine {
        final Map<String, RowState> state = new LinkedHashMap<>();
        final Map<String, Long> revenueBySku = new TreeMap<>();

        // Only call on valid lines with positive amounts.
        static void applyContribution(
            Map<String, Long> agg, Line line, boolean add
        ) {
            long amount = line.amountVnd();
            long oldTotal = agg.getOrDefault(line.sku(), 0L);
            long nextTotal = add
                ? Math.addExact(oldTotal, amount)
                : Math.subtractExact(oldTotal, amount);
            if (nextTotal < 0L) {
                throw new IllegalStateException(
                    "NEGATIVE_AGGREGATE_INCONSISTENCY");
            }
            if (nextTotal == 0L) agg.remove(line.sku());
            else agg.put(line.sku(), nextTotal);
        }

        Decision apply(Change raw) {
            Change e = normalize(raw);
            String error = validationError(e);
            if (error != null) {
                return decision(e, Outcome.INVALID, error);
            }

            RowState previous = state.get(e.orderId());
            Signature signature = Signature.of(e);

            if (previous == null) {
                if (e.version() != 1L) {
                    return decision(
                        e, Outcome.PENDING, "MISSING_BASE_VERSION");
                }
                if (e.operation() != Operation.SNAPSHOT
                    && e.operation() != Operation.INSERT) {
                    return decision(
                        e, Outcome.PENDING, "MISSING_INITIAL_STATE");
                }
            } else {
                if (e.version() < previous.lastVersion()) {
                    return decision(
                        e, Outcome.STALE, "STALE_VERSION");
                }
                if (e.version() == previous.lastVersion()) {
                    return previous.lastAccepted().equals(signature)
                        ? decision(
                            e, Outcome.DUPLICATE, "EXACT_REPLAY")
                        : decision(
                            e, Outcome.CONFLICT,
                            "SAME_VERSION_CONFLICT");
                }
                if (previous.lastVersion() == Long.MAX_VALUE) {
                    return decision(
                        e, Outcome.CONFLICT, "VERSION_EXHAUSTED");
                }
                if (e.version() != previous.lastVersion() + 1L) {
                    return decision(
                        e, Outcome.PENDING, "VERSION_GAP");
                }
                if (e.operation() == Operation.SNAPSHOT) {
                    return decision(
                        e, Outcome.CONFLICT,
                        "SNAPSHOT_AFTER_INITIAL_STATE");
                }
            }

            Line oldRow = previous == null
                ? null : previous.current();
            if (!Objects.equals(oldRow, e.before())) {
                return decision(
                    e, Outcome.CONFLICT,
                    "BEFORE_IMAGE_MISMATCH");
            }

            // Stage calculations: on arithmetic overflow, leave state intact.
            // Not a durable transaction across crashes/workers.
            Map<String, Long> nextAgg = new TreeMap<>(revenueBySku);
            if (oldRow != null) {
                applyContribution(nextAgg, oldRow, false);
            }
            if (e.after() != null) {
                applyContribution(nextAgg, e.after(), true);
            }
            // Protect overall fan-in sum across multiple SKUs as well.
            nextAgg.values().stream()
                .reduce(0L, Math::addExact);

            // Commit locally after all calculations succeed.
            revenueBySku.clear();
            revenueBySku.putAll(nextAgg);
            state.put(
                e.orderId(),
                new RowState(
                    e.version(), e.after(), signature));
            return decision(e, Outcome.APPLIED, "APPLIED");
        }
    }

    static Line line(String sku, long qty, long price) {
        return new Line(sku, qty, price);
    }

    static Change e(
        String delivery, String orderId, long version,
        Operation op, Line before, Line after
    ) {
        return new Change(
            delivery, orderId, version, op, before, after);
    }

    public static void main(String[] args) {
        Line pen2 = line("PEN", 2, 5_000);
        Line pen4 = line("PEN", 4, 5_000);
        Line pen3 = line("PEN", 3, 5_000);
        Line pen1 = line("PEN", 1, 5_000);
        Line book1 = line("BOOK", 1, 20_000);
        Line book2 = line("BOOK", 2, 20_000);

        List<Change> input = List.of(
            e("D-01", "O-01", 1,
                Operation.SNAPSHOT, null, line(" pen ", 2, 5_000)),
            e("D-02", "O-02", 1,
                Operation.SNAPSHOT, null, book1),
            e("D-03", "O-03", 1,
                Operation.SNAPSHOT, null, pen1),
            e("D-04", "O-01", 2,
                Operation.UPDATE, pen2, pen4),
            e("D-05", "O-01", 2,
                Operation.UPDATE, pen2, pen4),
            e("D-06", "O-01", 2,
                Operation.UPDATE, pen2, pen3),
            e("D-07", "O-02", 2,
                Operation.DELETE, book1, null),
            e("D-08", "O-04", 1,
                Operation.INSERT, null, book2),
            e("D-09", "O-03", 3,
                Operation.UPDATE, pen1, pen2),
            e("D-10", "O-02", 1,
                Operation.SNAPSHOT, null, book1),
            e("D-11", "O-05", 1,
                Operation.INSERT, null, line("PEN", -1, 5_000))
        );

        Engine engine = new Engine();
        List<Decision> decisions = new ArrayList<>();
        for (Change c : input) {
            decisions.add(engine.apply(c));
        }

        Map<Outcome, Long> counts = decisions.stream()
            .collect(Collectors.groupingBy(
                Decision::outcome,
                () -> new EnumMap<>(Outcome.class),
                Collectors.counting()
            ));
        long applied = counts.getOrDefault(Outcome.APPLIED, 0L);
        long duplicate = counts.getOrDefault(Outcome.DUPLICATE, 0L);
        long conflict = counts.getOrDefault(Outcome.CONFLICT, 0L);
        long stale = counts.getOrDefault(Outcome.STALE, 0L);
        long pending = counts.getOrDefault(Outcome.PENDING, 0L);
        long invalid = counts.getOrDefault(Outcome.INVALID, 0L);

        // Independent recomputation from current row state.
        Map<String, Long> recomputed = engine.state.values().stream()
            .map(RowState::current)
            .filter(Objects::nonNull)
            .collect(Collectors.toMap(
                Line::sku,
                Line::amountVnd,
                Math::addExact,
                TreeMap::new
            ));
        long total = engine.revenueBySku.values().stream()
            .reduce(0L, Math::addExact);
        long activeOrders = engine.state.values().stream()
            .filter(s -> s.current() != null)
            .count();

        if (input.size()
                != applied + duplicate + conflict
                    + stale + pending + invalid
            || applied != 6 || duplicate != 1
            || conflict != 1 || stale != 1
            || pending != 1 || invalid != 1
            || engine.state.size() != 4 || activeOrders != 3
            || !engine.revenueBySku.equals(recomputed)
            || !Long.valueOf(25_000L).equals(
                engine.revenueBySku.get("PEN"))
            || !Long.valueOf(40_000L).equals(
                engine.revenueBySku.get("BOOK"))
            || total != 65_000L) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        engine.revenueBySku.forEach((sku, value) ->
            System.out.printf(
                Locale.ROOT, "%s=%d VND%n", sku, value));
        System.out.printf(
            Locale.ROOT,
            "input=%d applied=%d duplicate=%d"
                + " conflict=%d stale=%d pending=%d invalid=%d%n",
            input.size(), applied, duplicate,
            conflict, stale, pending, invalid);
        System.out.printf(
            Locale.ROOT,
            "activeOrders=%d retainedKeys=%d%n",
            activeOrders, engine.state.size());
        System.out.printf(Locale.ROOT, "total=%d VND%n", total);
        decisions.stream()
            .filter(d -> d.outcome() != Outcome.APPLIED)
            .forEach(d -> System.out.printf(
                Locale.ROOT,
                "issue.%s=%s:%s%n",
                d.deliveryId(), d.outcome(), d.reason()));
        System.out.println("recomputedStateCheck=PASS");
    }
}
~~~

Run:

~~~bash
javac CdcIncrementalDemo.java
java CdcIncrementalDemo
~~~

Expected output:

~~~text
BOOK=40000 VND
PEN=25000 VND
input=11 applied=6 duplicate=1 conflict=1 stale=1 pending=1 invalid=1
activeOrders=3 retainedKeys=4
total=65000 VND
issue.D-05=DUPLICATE:EXACT_REPLAY
issue.D-06=CONFLICT:SAME_VERSION_CONFLICT
issue.D-09=PENDING:VERSION_GAP
issue.D-10=STALE:STALE_VERSION
issue.D-11=INVALID:INVALID_QUANTITY
recomputedStateCheck=PASS
~~~

### 8.2. Role of Each Component

| Component | Responsibility | Limitation |
| --- | --- | --- |
| `Change` | Models operation, key, version, old/new | Lacks real log position, partition, and transaction ID |
| `normalize` | Normalizes SKU per contract | Does not auto-uppercase `orderId` |
| `validationError` | Rejects invalid operations, negative quantities/prices | Assumes `Line` is already typed data |
| `Signature` | Compares replays against **last accepted version** | Does not retain full historical chain |
| `RowState` | Keeps version and current row even after DELETE | In-RAM state without retention management |
| `PENDING` | Refuses to apply v3 when v2 is missing | Does not implement durable pending queue/replay |
| `applyContribution` | Retracts old contribution, adds new by SKU | Does not handle negative amounts/out-of-contract corrections |
| `recomputed` | Recomputes totals from **current state** | Accurate only if state reflects all source rows in scope |

### 8.3. Limitations That Must Not Be Ignored

1. **Per-entity versions are an example assumption.** Database log positions do not usually increment by 1 per order revision; never apply `version + 1` directly to an LSN or broker offset that can jump.
2. **`RowState` keeps a tombstone after DELETE** to block stale replays. If version metadata is purged after a TTL, stale events could be accepted as new INSERTs; you need state retention policies and an additional idempotency layer.
3. **`before` must match current state.** Real CDC may lack full before-images; in that case validate against source, version, and current state without assuming full fields.
4. **The example processes sequentially in RAM.** Mutating two maps in sequence is not atomic across crashes or concurrent access. Copying a `TreeMap` before every change does not scale to large volumes; production requires a proper state backend/transaction or staging mechanism.
5. **Classifying `STALE` does not verify an identical replay.** Proving an old event matches an already-applied event requires retaining history or source traces.
6. **Source offsets, transaction grouping, schema evolution, backpressure, retries, and durable sinks are not modeled** in this code. Those belong to real pipeline architecture rather than Java Collections.
7. When arithmetic **overflows or produces a negative total violating contract**, the example **throws and halts** instead of marking the delivery APPLIED. Production must report the aggregation error and hold checkpoints/sinks per policy.

## 9. Ordering, Replay, Gaps, and Transactional Consistency

### 9.1. Ordering Matters for UPDATE and DELETE

For an order with quantity 2:

~~~text
UPDATE v2: quantity 2 → 4
DELETE v3: delete order
~~~

If `DELETE v3` is applied before `UPDATE v2` and downstream keeps using UPDATE's `after` value, it may **resurrect the deleted row**. You need:

- Key routing ensuring operations on the same entity process in committed order.
- Normalized sequences/versions or source positions scoped properly.
- Policies for **gaps, conflicts, out-of-order arrivals, and incomplete transactions**.
- Never relying solely on `commitTime` for comparison when the source does not guarantee sufficient precision/uniqueness.

### 9.2. What If the Source Has Non-Contiguous Versions?

Not every table has a `version` column. Even when present, it may increment in non-contiguous steps. **Waiting for `version + 1` works only if the producer commits contiguous per-entity versions.**

Alternatives:

- Use **ordered log positions** per partition/stream, combined with transaction metadata and connector guarantees.
- Use monotonic **row versions** (not necessarily contiguous) with stale-update rejection; detecting a **missing intermediate change** requires separate information.
- Use **before-images** to detect state mismatches.
- When missing data is detected due to log retention or an inconsistent snapshot, **resnapshot/backfill** from a safe cut instead of skipping ahead and claiming completeness.

### 9.3. Atomicity of Multi-Row Transactions

A source transaction may simultaneously perform:

~~~text
UPDATE inventory_sku_A
INSERT order_line
INSERT payment_record
COMMIT
~~~

If downstream applies each message and publishes reports immediately while observing only part of the transaction, temporary joins or aggregates may **not reflect a consistent committed state of the entire transaction**.

You must decide whether downstream:

- Is allowed to emit **PROVISIONAL** outputs while processing individual committed messages?
- Must wait for the **complete source transaction** before publishing consistent state?
- Can obtain **transaction boundaries/metadata** from the connector?
- Spans multiple partitioned tables, requiring **transactional apply** or another reconciliation approach?

Never assume from "CDC emits only committed changes" that **every downstream automatically applies an entire transaction atomically**.

## 10. Checkpoints, Acks, and Crash Safety

CDC typically runs continuously, so failures must be designed for upfront. A pipeline may read a message, update state, and crash **before committing the offset**:

~~~mermaid
sequenceDiagram
    participant DB as Source DB
    participant CDC as CDC Reader
    participant APP as Processor
    participant SINK as Result Sink
    DB->>CDC: Committed UPDATE O-01
    CDC->>APP: Change + sourcePosition
    APP->>APP: Compute delta and new state
    APP->>SINK: Write new aggregate
    SINK-->>APP: Success
    Note over APP: Crash before checkpoint/ack
    CDC->>APP: Replay change
    Note over APP: Risk of applying delta twice
~~~

### 10.1. What Needs to Be Committed

| Step | Requirement |
| --- | --- |
| **Read change** | Record exact source/partition/position and schema |
| **Apply state** | By key and proper order; guard against duplicates/conflicts |
| **Write sink** | Idempotent upsert by key+version or transaction if required |
| **Checkpoint** | Synchronize processed progress with durably stored state |
| **Source ack/commit** | Never confirm progress past data not yet protected per system guarantees |
| **Recovery** | Restore state and resume reading from matching position; safe replay |
| **Retention** | Source log retained long enough for post-incident replay or resnapshot support |

A common pattern is **at-least-once delivery + idempotent sink**. Some systems support transactional/exactly-once processing within defined boundaries, but you must verify the **guarantee scope of your framework, connector, and sink**, not rely on API names alone.

### 10.2. Why Saving Only the Offset Is Not Enough

If you save the processed offset yet lose `currentByOrderId`, a post-restart UPDATE will not know the old value to compute its delta. Conversely, if new state is saved while the checkpoint remains old, replayed changes risk double-counting if dedup state is inaccurate.

Therefore **state and progress** must recover consistently, or outputs must be designed so replaying from an older marker produces no duplicate side effects.

### 10.3. Log Retention and Resnapshot

If a connector stops for too long, the saved source position may **expire from the transaction log** due to retention/rotation. You must never jump to the latest log position and pretend the pipeline is complete.

The system must:

1. Detect that the log position is no longer serviceable.
2. Mark state as **INCOMPLETE/NEEDS_RESNAPSHOT**.
3. Perform a consistent snapshot/backfill supported by the source.
4. Reconcile against current results and emit a newly versioned output.
5. Declare completion only after the change scope has been properly restored.

## 11. CDC in Batch, Micro-Batch, Streaming, and Distributed Processing

| Dimension | Incremental Batch | Micro-Batch CDC | Streaming CDC | Distributed Processing |
| --- | --- | --- | --- | --- |
| **Input** | Log/changelog segments by progress marker | Offset ranges on short intervals | Continuous change stream | Multiple partitions/workers |
| **Processing unit** | Change batch | Micro-batch | Individual message or small group | Keys and partitions |
| **State** | Loadable from snapshot/DB | State across micro-batches | Long-lived keyed state | Sharded state needing migration |
| **Ordering** | By source and transaction within batch | Cannot reorder same entity across batches | Must handle out-of-order/gaps | Same key must route consistently |
| **Checkpoint** | Committed batch end marker | Offset + state per micro-batch | Continuous progress | Partitioned snapshots/checkpoints |
| **Backpressure** | Bound batch size | Adjust size/frequency | Bounded queues, flow control | Worker throttling and hot keys |
| **Late events** | Periodic data backfill | Arrival and event time may diverge | Watermarks/allowed lateness | Window/fan-in synchronization |
| **Failure** | Idempotent rerun | Replay full or partial batch | Segment replay | Rebalance/recovery/shard failure |

### 11.1. Incremental Batch: Less Work, Yet Needs an Exact Cursor

Given a pinned batch from position A to B:

1. Confirm source/position range **(A,B]** per contract.
2. Read all committed changes in range completely.
3. Decode and apply by key, computing deltas/aggregates.
4. Reconcile total input messages against applied, duplicate, pending, and error counts.
5. Write validated state/sink before marking position B complete.

If a batch has pending gaps, decide whether to **block progress**, **durably store for replay**, or **resnapshot**. Never mark `(A,B]` complete merely because all bytes were read.

### 11.2. Streaming: Database Changes and Business Time Are Two Axes

`sourceCommitTime` or when CDC emitted a message may differ from an **order's event time**. For example, an order occurred at 10:04 yet had its status updated at 10:08; an aggregation over window `[10:00,10:05)` may need to **retract/update** the old window.

If downstream keeps state only by **processing time**, metrics silently change definitions. The contract must define:

- Event-time vs. processing-time windows.
- Rules for retracting old contributions when an UPDATE changes timestamp/window.
- Watermarks/allowed lateness and PROVISIONAL/FINAL states.
- Re-emission behavior when windows already evicted state or finalized.
- Handling for overdue records falling outside policy.

### 11.3. Distributed: Keyed Routing Still Requires Consistency

For changes sharing an `orderId`, systems route them to the **same state shard** to preserve per-entity order. However:

- Partitioning by `sku` instead of `orderId` can send an SKU-changing UPDATE to another worker before the old state is retracted.
- Repartitioning/rebalancing must migrate compatible state and offsets.
- Two workers writing the same order can race; single-writer ownership, CAS/versioning, or transactions are needed.
- Fan-in aggregations must prevent double-adding partial state across retries.
- When a transaction updates multiple orders, processing orders independently may not preserve **whole-transaction consistency** at publish time.

## 12. Schema Evolution, Deletions, and CDC Limitations

### 12.1. Schema Changes

Sources may add fields, widen numeric types, rename columns, or change currency units from whole VND to smaller denominations. CDC messages need **schema ID/version** so decoders interpret old/new values accurately.

| Change | Risk | Mitigation |
| --- | --- | --- |
| Add optional column | Can old code ignore it? | Compatibility rules and defaults |
| Rename `order_id` | State key may break | Explicit mapping/versioning |
| `int` to `bigint` | Downstream cast/overflow | Type and range validation |
| Change currency unit | Wrong totals despite valid parsing | Contract version and migration |
| Change primary key | Tombstones/rekeys corrupt state | Rekeying and backfill policy |
| `before` no longer complete | Cannot compute deltas directly | Use current state, verify, resnapshot if needed |

**Never infer field semantics blindly under a new schema.** Mixing whole-VND events with sub-unit events works mathematically yet yields completely wrong business numbers.

### 12.2. DELETE and Downstream Retention

A source DELETE may require:

- Deleting rows from materialized views and retracting aggregates.
- Retaining **tombstone/version** metadata briefly to block stale replays.
- Fulfilling personal-data retention/erasure mandates properly.
- Evicting keys from caches and related join results.

**Do not model DELETE as an "amount=0 row" while still counting it as an active order.** If reporting active order counts, DELETE must decrement count. If tracking **historical gross order volume**, that is a separate business metric and cannot be inferred solely from summing current `order_line` state.

### 12.3. CDC Does Not Automatically Solve Privacy and Security

Transaction logs can carry sensitive data, including old/new personal columns. You must:

- Enforce least-privilege log/replication permissions and manage connector secrets.
- Encrypt transport, storage, and error/quarantine channels per policy.
- Emit only fields downstream actually needs; mask/redact sensitive data appropriately.
- Define retention limits for change logs, tombstones, replicas, and snapshots.
- Avoid dumping raw CDC payloads into public debug logs.
- Audit who reads, edits, replays, and deletes data.

## 13. Performance, Backpressure, and Monitoring

A CDC stream may keep up on average yet fall behind when the source executes **a large transaction**, backfills many rows, or hits a hot key.

### 13.1. Common Bottlenecks

| Bottleneck | Symptom | Remediation |
| --- | --- | --- |
| Slow log reader | Source holds logs long, lag grows | Tune connector/permissions/throughput per engine |
| Full broker or queue | Backpressure, rising wait times | Bounded buffers, source throttling, storage sizing |
| Heavy schema decoding | Rising parse latency | Cache schemas/versions, optimize converters |
| Slow state store | High lookup/upsert p95 | Tune backend, caching, partitioning, controlled batching |
| Hot `orderId` | Single worker lags behind | Preserve per-key order; investigate hot-key causes |
| Heavy aggregate merges | Fan-in lag, heavy checkpoints | Partial aggregates with contracts and idempotency |
| Unresponsive sink | Growing pending writes, retries | Bounded retries/backoff, circuit breakers, DLQ per policy |
| Unpruned state/windows | Unbounded RAM/disk growth | TTL/retention matched to replay and late-event horizons |

**Backpressure is not corrupt data.** It signals the system cannot sustain load; never silently drop change events to make dashboards look fresh. If consumption must pause, ensure log retention/queues cover the gap or prepare a resnapshot plan.

### 13.2. Metrics to Collect

| Metric | Question to answer |
| --- | --- |
| `source_log_lag_bytes`, `source_log_lag_seconds` | Is the CDC reader keeping up with the source? |
| `broker_consumer_lag` | Is the processor keeping up with published messages? |
| `applied_change_count_by_op` | How many INSERT/UPDATE/DELETEs were applied? |
| `duplicate_count`, `stale_count` | Are replays or stale arrivals spiking? |
| `version_gap_count`, `pending_age` | Are changes missing or waiting too long? |
| `before_image_mismatch_count` | Has state drifted from source or misordered? |
| `schema_decode_error_count` | Are there incompatible schema changes? |
| `checkpoint_age`, `checkpoint_duration` | How fresh is safe progress and recovery readiness? |
| `state_size_bytes`, `active_keys`, `tombstone_count` | State footprint and retention cost |
| `source_to_sink_latency_p95` | Latency from commit to publication |
| `reconciliation_mismatch_count` | Does incremental output still match source? |
| `resnapshot_required_count` | Was log history lost or continuous recovery broken? |

**Metrics must share the same scope:** delivery counts, DB transaction counts, changed row counts, and surviving order counts are distinct quantities; never add or compare them without aligning semantics.

## 14. Verification and Reconciliation

### 14.1. Classification Invariant

Within an input segment where every delivery receives exactly one outcome:

\[
N_{\mathrm{input}}=
N_{\mathrm{applied}}+N_{\mathrm{duplicate}}+
N_{\mathrm{conflict}}+N_{\mathrm{stale}}+
N_{\mathrm{pending}}+N_{\mathrm{invalid}}
\]

This is a **delivery-count invariant**; it **does not guarantee** state completeness while `PENDING` items, log gaps, or incomplete snapshots exist.

### 14.2. Materialized View Invariant

For the current state set of surviving rows:

\[
Aggregate_{\mathrm{incremental}}=
\operatorname{groupSum}(\operatorname{currentRows})
\]

This is a strong check comparing:

- **Delta updates** from the change stream.
- **Recomputation from current materialized state**.

Yet if **both materialized state and aggregates missed the same change**, both still match. Confirming **zero missed source changes** requires reconciling against a **consistent source DB snapshot at a comparable boundary**, verifying log positions and transaction coverage.

### 14.3. Recommended Test Suite

| Scenario | Expected result |
| --- | --- |
| Initial snapshot | Downstream state matches source snapshot at cut |
| New INSERT | Row created and contribution added accurately |
| UPDATE same SKU | Old retracted then new added, no double-add |
| UPDATE changed SKU | Old group subtracted, new group added |
| DELETE | Current row removed, contribution retracted, version/tombstone retained per policy |
| Replay same version/payload | State and aggregates unchanged |
| Same version, different payload | CONFLICT or official versioned correction handling |
| Lower version | STALE, does not overwrite newer state |
| Missing intermediate version | PENDING; never skip gaps under contiguous version contract |
| Before-image mismatch | Halt apply / quarantine change for reconciliation |
| Bad types / negative quantity | INVALID, source trace preserved |
| Valid INSERT after DELETE | Recreate per new version and source policy |
| Crash after sink commit before checkpoint | Replay does not duplicate impact |
| Log purged before checkpoint position | Detect NEEDS_RESNAPSHOT, never silently skip |
| Multi-change transaction | Do not publish "final" on partial transaction if contract requires atomicity |
| Schema/unit change | Decoder and aggregates follow new version without mixing units |
| Event time moves to another window | Retract from old window, add to new window per lateness policy |
| Retries fill queues | Backpressure engages without dropping changes |
| Compare against source snapshot | Results match at the same boundary/data version |

### 14.4. Practical Implementation Checklist

1. Which tables and operation types does the source emit? Are DELETEs included?
2. Is there a consistent initial snapshot and associated log position?
3. Is ordering guaranteed **per-key, per-partition, or per-transaction**?
4. Are `before`/`after` complete; if not, where does the old row come from?
5. Can change events arrive duplicated, late, out of order, or missing?
6. What is the materialized state key; how are primary-key changes handled?
7. Which aggregates update via deltas, and which need recomputation?
8. How do source progress, state, and sink commit/recover together?
9. If the connector loses logs to retention, how does the system detect and resnapshot?
10. What are the SLOs for latency, throughput, state budget, and backpressure?
11. How are schema versions, units/currencies, and sensitive fields governed?
12. What evidence proves **incremental** results match a source snapshot at the same boundary?

## 15. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "CDC means no initial snapshot is needed." | Existing tables usually need a bootstrap or equivalent state source. |
| "Polling `updated_at > lastSeen` is always enough." | Can miss equal timestamps, late commits, and DELETEs. |
| "A log position is a per-order version incrementing by 1." | No; sequential versions in the demo were an application-specific assumption. |
| "A CDC event is a new sales transaction." | UPDATE/DELETE are table state changes; not every message adds revenue. |
| "UPDATE just needs adding the `after` amount." | Must retract the old contribution before adding the new one. |
| "DELETE means amount equals 0." | Must remove the row from state, retract aggregates, and handle counts/tombstones. |
| "If a message contains NULL, it's a DELETE." | Nulls can be column values; read operations/tombstones per protocol. |
| "Same offset on two partitions means same source position." | Offsets are scoped per partition/stream; never compare directly across streams. |
| "CDC emits only committed data, so downstream automatically gets transaction atomicity." | Must handle group/transaction boundaries and consistent publication. |
| "Once offsets checkpoint, state/sink are guaranteed right." | Must coordinate state, offsets, and sink idempotency/transactions. |
| "Replaying after restart can apply deltas a second time." | Not if correctness matters; detect replays and avoid duplicate impact. |
| "If old logs are lost, just start from the newest log." | Changes are lost; must resnapshot/reconcile and disclose gaps. |
| "Java Stream API reads WAL/CDC logs." | Stream API processes Java collections/streams; it does not provide CDC connectors/checkpoints. |
| "Incremental matching current state proves zero missed changes." | Both could miss the same update; reconcile against a consistent source boundary. |

## 16. Self-Check

### Questions

1. Why is reading an entire table every minute wasteful when only a small fraction of rows change?
2. Which DELETE case is hard for `updated_at` polling to catch? Why does `updated_at > lastSeen` also risk dropping same-timestamp rows?
3. Distinguish **log position**, **broker offset**, **transaction ID**, **entity version**, and **event time**.
4. Why is an **initial snapshot** needed before reading only the change log?
5. If an UPDATE occurs while a connector scans the snapshot, what is required to neither drop nor double-count it?
6. O-01 currently contributes 10,000 VND; an UPDATE raises it to 20,000 VND. What is the correct delta? Why is adding 20,000 directly wrong?
7. If an UPDATE changes SKU from PEN to BOOK, which aggregate groups must update?
8. If DELETE O-02 removes old BOOK 20,000 VND, can we just set amount=0 while leaving `activeOrders` unchanged?
9. A new change record has version 3 while materialized state sits at version 1, and the source guarantees +1 versions. How should it be handled?
10. Why does `STALE` not automatically equal `DUPLICATE`?
11. If the sink applied a delta but the processor crashed before checkpointing, what risk arises upon re-reading CDC?
12. When the source purges logs at the old checkpoint position, what should the system do?
13. Why can two workers handling the same `orderId` without state coordination corrupt a materialized view?
14. In our 11-delivery example with 6 APPLIED and one of each of the five exceptions, what is the reconciliation invariant?
15. Why is reconciling incremental aggregates against current materialized state **still insufficient** to prove no source changes were missed?
16. When computing p95 on a table with DELETEs, why can't you update a single stored p95 number using simple addition/subtraction?

### Suggested Answers

1. Because read, transfer, parse, and recomputation costs scale with full table size rather than actual change volume.
2. Hard deletes remove rows completely; polling current tables sees no delete action. Identical timestamps or late commits cause `>` to skip unread rows.
3. Log position tracks source progress; broker offset is message position per partition; transaction ID groups changes in one transaction; entity version governs per-key revisions; event time is business occurrence time.
4. Because reading logs from now captures only **future changes**, never pre-existing rows.
5. A consistent snapshot bound to a log marker or connector-protocol buffering/reconciliation, plus idempotency to prevent double-apply.
6. **+10,000 VND**: subtract old 10,000 then add new 20,000. Adding `after` alone leaves the old contribution counted.
7. **Both PEN and BOOK**: subtract old contribution from PEN, add new contribution to BOOK, and update counts/units.
8. **No.** DELETE removes the row from materialized state, retracts its contribution, and decrements active count per contract.
9. Mark **PENDING/VERSION_GAP**, wait/replay version 2 or recover state properly; never skip across gaps.
10. STALE only means the version is older than state; without full history it does not prove the old payload matches a previously processed event.
11. **Replay may apply the delta twice**; coordinate state/offset checkpoints with an idempotent sink or transaction.
12. Raise **NEEDS_RESNAPSHOT**, backfill/reconcile from a valid new source cut instead of jumping to the latest log.
13. Two workers may read differing row versions, apply UPDATE/DELETE out of order, and overwrite each other. Key routing or concurrency control is needed.
14. **11 = 6 APPLIED + 1 DUPLICATE + 1 CONFLICT + 1 STALE + 1 PENDING + 1 INVALID**.
15. Both state and aggregates could lack the exact same change. You must also compare against a **consistent source snapshot and log position**.
16. Percentiles depend on full distribution ranks; deleting one value can shift ranks across the set. State supporting deletions/retractions or recomputation is required.

## Takeaways

- **CDC captures committed changes**, typically from transaction logs, though you must understand each source's capabilities and quirks.
- **Initial snapshots and log handoffs must be consistent**; otherwise boundary changes are dropped or misapplied.
- **INSERT, UPDATE, and DELETE carry distinct semantics**. UPDATE must retract old and add new; DELETE must retract old contributions.
- **Change envelopes need keys, operations, before/after or equivalent state, source positions, transaction context, and schema versions** for traceability.
- **Log positions are not entity versions**; ordering, gaps, and replays need separate rules scoped by source/partition.
- **Changelogs, state, checkpoints, and sinks must work together** to prevent lost or duplicated effects across retries and crashes.
- **Java Collections and the Stream API** cleanly demonstrate materialized views and incremental aggregates, yet do not supply log readers, watermarks, backpressure, or exactly-once guarantees on their own.
- Across **batch, streaming, and distributed processing**, you must address retention, resnapshots, late events, transaction atomicity, schema changes, hot keys, and reconciliation.

In **DATA_PROCESSING**, incremental processing is not merely "reading less data." A correct pipeline must reconstruct **current source state from snapshots and change sequences**, then accurately maintain **normalization, filtering, transformation, joins, grouping, and aggregations** as records are inserted, updated, or deleted.
