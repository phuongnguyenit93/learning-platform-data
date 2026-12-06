# Limitations of Relying Solely on Update Timestamps for Change Detection

In **DATA_PROCESSING** pipelines, *incremental processing* aims to read and process only new or changed data instead of recomputing the entire dataset on every run. A very common implementation stores the last update timestamp, such as `updated_at`, and queries rows with newer timestamps:

~~~sql
SELECT *
FROM orders
WHERE updated_at > :last_updated_at;
~~~

This approach is easy to understand, **but it does not guarantee finding every change**. Records can be modified without updating `updated_at`; multiple records can share identical timestamps; write transactions can commit after the job has already scanned past; hard-deleted records are no longer present to query. If this incomplete result feeds filtering, joins, grouping, revenue totals, or current-state materialization, discrepancies can persist across runs.

This lesson in the **Incremental Processing** chapter analyzes the exact limitations of using `updated_at`, explains when time-based polling is acceptable, how to mitigate risks, and when you need **CDC (*Change Data Capture*)**, transaction logs, versions/sequences, or an event source with a stronger contract. Examples use **Java Collections, the Stream API, and SQL**, connecting to batch, streaming, distributed processing, state, backpressure, error handling, and output reconciliation.

## 1. Define What You Want to Detect Before Choosing a Cursor

"Changed" can mean at least three different things:

| Goal | Question to answer | Is `updated_at` alone enough? |
|---|---|---|
| **Latest record state** (*latest state*) | After reading, what state is each order in? | Possibly sufficient within narrow bounds if timestamp updates are reliable and hard deletes need not be detected |
| **Every transition** (*change history*) | How did an order progress through `CREATED → PAID → REFUNDED`? | **No**: a current row reflects only one state at read time |
| **Exact downstream impact** | Which values must be added, modified, or retracted for accurate reports? | Possible only with prior events/versions, stable keys, and proper idempotency/retraction mechanisms |

For example, table `orders` has row `O-101` whose status updates twice in one minute:

~~~text
10:00:00  O-101 = CREATED
10:00:10  O-101 = PAID
10:00:20  O-101 = REFUNDED
10:01:00  Polling job reads O-101 = REFUNDED
~~~

A latest-state polling job reads `REFUNDED` accurately, but **never observes the separate `PAID` event**. If the system only builds a current-state table, this may be acceptable. If it needs to post status transition ledgers, send payment alerts, or reconcile audits, losing an intermediate event is wrong.

**Principle:** querying rows that currently have an `updated_at` is not querying an **immutable change history**.

## 2. Time-Based Polling and Checkpoint Model

A simple job typically works like this:

~~~mermaid
flowchart TD
    A[Read previous checkpoint] --> B[Query rows with newer updated_at]
    B --> C[Parse and normalize data]
    C --> D[Filter, transform, join, group]
    D --> E[Write sink/aggregate]
    E --> F[Commit new checkpoint]
    F --> G[Wait for next cycle]
    G --> A
~~~

Suppose the job saved checkpoint `2026-11-29T03:00:00Z` on the last run (10:00 AM Vietnam time). Next, it runs:

~~~sql
SELECT order_id, status, amount, updated_at
FROM orders
WHERE updated_at > :checkpoint
ORDER BY updated_at, order_id;
~~~

This query **sees only surviving rows** matching `updated_at` at query time. It cannot answer:

- Were any rows deleted?
- Were any updates skipped because their timestamps were older than or equal to the checkpoint?
- Are any transactions currently open and uncommitted?
- Is the read table a lagging replica of the write table?
- Did any row change multiple times since the checkpoint?
- How many prior versions of the same row occurred but are no longer stored in the table?
- Did writing to the sink and saving the checkpoint succeed together?

Every incremental design must specify the **checkpoint definition**: is it "largest timestamp seen," "snapshot open time," "last position in source log," or "safely processed and committed position"? Those four concepts are **not equivalent**.

## 3. Limitation 1: Multiple Records Share the Same Update Timestamp

A source may store timestamps at second, millisecond, or microsecond resolution. Many records updated close together will share the same `updated_at` value.

For instance, the first page fetches only two rows:

| order_id | updated_at | amount |
|---|---|---:|
| O-101 | 10:00:00 | 100 |
| O-102 | 10:00:00 | 200 |
| O-103 | 10:00:00 | 300 |
| O-104 | 10:00:01 | 400 |

If page 1 reads O-101 and O-102 and saves checkpoint `10:00:00`, the subsequent query:

~~~sql
WHERE updated_at > '2026-11-29 10:00:00'
~~~

will **miss O-103**, because O-103's timestamp **equals** the checkpoint even though the record was never read.

Changing to `updated_at >= checkpoint` prevents missing boundary ties, but **re-reads O-101 and O-102**. If downstream only appends or adds amounts, re-reading causes double counting.

### Composite Cursor on Timestamp and Stable Key

Within a fixed snapshot, you can sort and paginate by the pair `(updated_at, id)`:

~~~sql
-- Keyset pagination example: id must have a stable order.
SELECT order_id, amount, updated_at
FROM orders
WHERE updated_at > :cursor_time
   OR (updated_at = :cursor_time AND order_id > :cursor_id)
ORDER BY updated_at ASC, order_id ASC
LIMIT :page_size;
~~~

After each page is safely processed and written, the cursor is the **pair** from the last row, e.g., `(10:00:00,O-102)`. The next page sees O-103 before O-104.

This is a major improvement for **paginating over a stable dataset**. However:

- If a new update commits **after** scanning past `(10:00:00,O-102)` with a smaller key, the composite cursor will still miss it.
- If a row's `updated_at` changes mid-scan, ordering can shift across pages read under different snapshots.
- If `id` is non-unique or mutable, the cursor is underspecified.
- Using `OFFSET` instead of keyset pagination while rows are inserted/deleted can repeat or skip rows as offsets shift.

**A composite cursor solves timestamp ties during stable pagination; it does not solve commit ordering, hard deletes, or change history.**

## 4. Limitation 2: Update Timestamps Do Not Reflect Commit Order

This is a subtle bug with major consequences. Consider two transactions:

~~~text
10:00:00  T1 starts, sets O-101.updated_at = 10:00:00
10:00:02  T2 starts, sets O-102.updated_at = 10:00:02
10:00:03  T2 COMMITS
10:00:04  Polling job sees only O-102; saves checkpoint = 10:00:02
10:00:06  T1 finally COMMITS
10:00:10  Next polling job queries updated_at > 10:00:02
~~~

O-101 just committed yet still carries `updated_at=10:00:00`, **below the checkpoint**. The job may skip O-101 **forever**.

This happens even with **a single database's clock**, because timestamp assignment time and commit time differ. Fields set at transaction start, at `UPDATE` execution, or generated by the application can all appear **out of commit order**.

An `ORDER BY updated_at, id` cannot fix this discrepancy. Even database-generated timestamps are **not automatically commit timestamps**. A source log with a well-defined **commit/transaction position** provides stronger ordering, though CDC systems must still adhere to specific log and transaction contracts.

### Is an Upper Watermark Enough?

Choosing an interval:

~~~text
[lower_bound, upper_bound)
~~~

with `upper_bound` captured at job start helps **bound the query scope** and simplify retries, yet **remains insufficient** if an uncommitted transaction holds `updated_at < upper_bound`. When that transaction commits after the scan, it retains its old timestamp.

To guarantee no missed records, you need a reliable **source invariant**, such as "every change committed after cutoff must receive a cursor greater than cutoff in monotonic order," or use a CDC log with managed commit positions. In general-purpose DBs, simply calling `NOW()` and treating it as a safe boundary **does not create this invariant**.

## 5. Limitation 3: Clock Skew, Timezones, and Timestamp Precision

Update timestamps may be generated across multiple application hosts rather than a single authoritative clock:

~~~text
Worker A clock runs 4 minutes fast -> updated_at = 10:04
Worker B clock is on time         -> updated_at = 10:01
~~~

The job reads `10:04` and advances its checkpoint there. A change that truly **occurred later** on Worker B with timestamp `10:01` may never be read. NTP adjustments or system admin clock changes can also push timestamps **backward**.

Common pitfalls:

| Risk source | Example | Consequence |
|---|---|---|
| Clock skew across app servers | One server 4 minutes ahead | Cursor jumps into the future, dropping later real changes |
| Low-precision timestamps | Seconds instead of microseconds | Many rows share identical `updated_at` |
| Wrong timezone conversion | Storing `LocalDateTime` without zone | Two workers interpret the same timestamp as different instants |
| Differing truncation/rounding | Java nanoseconds vs. DB microseconds | Boundary rows filtered/paginated inconsistently |
| Backfilled timestamps | Historical data inserted with old times | Fails to cross current checkpoint |
| Missing or null values | `updated_at=null` | Excluded by comparison predicates |
| Session default timezone changes | One job reads/writes UTC, another local time | Same source changes interpreted differently |

Store and compare instants using `Instant` or explicit UTC offset/zone representations while understanding DB precision. Yet **timezone normalization only fixes instant interpretation**; it does not fix commit ordering or unreliable source clocks.

### Do Not Hack an "Epsilon" Onto Checkpoints

Subtracting a millisecond or adding an arbitrary margin to avoid skips fails if the DB uses microseconds or if records land inside the gap. Likewise, switching `>` to `>=` without idempotency merely trades the risk of **missing records** for **double counting**.

A proper solution combines **query predicates + dedup/upsert mechanisms** with an explicit timestamp contract, never ad-hoc error margins.

## 6. Limitation 4: DELETE Leaves No Row to Scan

Suppose `orders` initially holds:

~~~text
(O-101, amount=100, updated_at=10:00)
(O-102, amount=200, updated_at=10:00)
~~~

Then O-101 is deleted:

~~~sql
DELETE FROM orders WHERE order_id = 'O-101';
~~~

The next `updated_at` poll sees only **surviving rows**. O-101 has no new row announcing "deleted." If downstream keeps a copy in a data warehouse or summary table, it may **retain O-101 forever** and keep adding 100 to reports after the source row is gone.

Options to consider:

| Option | Observes deletes? | Conditions/constraints |
|---|---|---|
| Poll `updated_at` on current table | **Misses** hard deletes | Reflects surviving rows only |
| Soft delete (`deleted=true`, update `updated_at`) | Possible | All delete paths must update fields; timestamp polling risks remain |
| Tombstone/audit table | Possible | Deletes must write durable delete events in an appropriate transaction |
| Transaction-log CDC | Possible | Connector must emit DELETE events and retain enough log/recovery history |
| Full snapshot comparison | Can detect missing rows vs. prior snapshot | Resource-intensive; needs two consistent snapshots and absence-handling policy |

**Not every row absent from query results implies a DELETE.** A row could be filtered out of scope, unreadable due to errors, affected by permission changes, or uncommitted at the source. Distinguish **confirmed deletion** from **not observed**.

In a sink maintaining current state, a DELETE event can delete the row or write a tombstone by key/version; in an aggregated report, it may require subtracting the old contribution or recomputing affected groups.

## 7. Limitation 5: Data Updates That Do Not Modify `updated_at`

Every change needing detection must update `updated_at` **mandatorily and consistently**. In practice, this easily breaks:

- An admin script runs a direct `UPDATE` touching only `status` or `amount`.
- Bulk imports, backfills, ETLs, or migrations intentionally preserve old timestamps.
- A service forgets to update `updated_at` in certain application code paths.
- An ORM updates timestamps automatically in one path, while **raw SQL** in another bypasses the ORM.
- Triggers are missing on some tables/events or altered during schema upgrades.
- A child table changes without updating the parent record's timestamp.
- Derived data changes because a **reference table** changed while the main row stayed untouched.

For example, `order_lines` changes `quantity`, yet `orders.updated_at` does not change. Polling only `orders` misses child changes in a line-item revenue pipeline.

Similarly, when `product_prices` changes, an enriched order table joined against new prices may need **recomputing**. No change occurred to `orders.updated_at`, so polling orders alone cannot detect affected join outputs.

**Data dependencies** belong in the incremental contract: specify *changes in which tables/streams can alter which outputs*. Tracking timestamps on a single input table is insufficient for multi-source pipelines with joins, lookups, or aggregations.

## 8. Limitation 6: Seeing Only Latest State, Not Every Version

Polling current records can miss intermediate states even if every `UPDATE` advances `updated_at`. Suppose:

~~~text
08:00  account.balance = 100
08:01  account.balance = 70
08:02  account.balance = 90
08:05  Job reads account.balance = 90
~~~

If the goal is mirroring current account state, 90 may suffice. If the goal is **emitting balance change events**, auditing, counting transitions, or updating a ledger, seeing 90 cannot reconstruct the two intermediate movements.

Likewise, if a record flips from `status=ACTIVE` to `SUSPENDED` and back to `ACTIVE` between polls, even snapshot comparison may detect **no content difference at all**.

A timestamp meaning "last updated" does not record **how many updates occurred**; use an event log, version history, or change log whenever intermediate changes matter.

## 9. Limitation 7: Reading from Replicas, Snapshots, and Paginating While Data Mutates

A job may read from a replica to offload the primary source. Replicas can lag behind the writer in applying transactions:

~~~text
10:00:01  Writer commits event E1
10:00:02  Job reads replica; E1 not yet replayed to replica
10:00:03  Job advances checkpoint based on writer's clock/marker
10:00:10  Replica finally sees E1 with updated_at=10:00:01
~~~

Because the checkpoint already passed E1's timestamp, the job may miss E1. Safe replica reads require considering **replication lag, replay position, consistent snapshots**, and safe marker calculation; never assume a writer marker means the replica has caught up.

Even against the primary, paginating via multiple `SELECT` statements across separate snapshots can observe rows **shifting positions** between pages. `OFFSET/LIMIT` is especially vulnerable to mid-scan inserts/deletes. Keyset pagination solves some positional shifts, yet still needs snapshots/cutoffs and handling when updates mutate the sort key.

### What Can Snapshots Solve?

A consistent read snapshot/transaction guarantees pages within **one scan** see the same data version, depending on isolation level and DB mechanics. This helps:

- Avoid skipping rows **present in the snapshot** merely because positions shifted between pages.
- Freeze the dataset so a composite cursor applies cleanly.
- Make reconciliation against a read boundary reproducible.

However, a snapshot **cannot capture transactions committed after the snapshot** carrying timestamps below the checkpoint. To avoid losing changes between a snapshot and the next run, you need a reliable **handoff** between snapshot and change log, or an additional source guarantee.

## 10. Risk-Mitigation Strategies When Still Polling `updated_at`

When CDC is unavailable, polling can be a pragmatic choice. In that case, explicitly define the **guarantee scope** rather than labeling a timestamp scan "exactly-once all changes."

| Strategy | Risk reduced | What remains unsolved |
|---|---|---|
| Use `(updated_at,id)` composite cursor | Rows sharing timestamps in one snapshot | Late commits with old timestamps, DELETEs, intermediate states |
| Use `>=` at marker + upsert by ID | Skips on equal timestamps | Clock/timestamp regression past marker, hard deletes |
| Overlap scan (*lookback*) | Late changes within the **bounded** overlap | Transactions lagging beyond lookback |
| Pin fixed upper bound + keyset pagination | Scoped batch scans; clean retries | Post-snapshot commits timestamped before upper bound |
| Reliable server-side timestamp/trigger | Reduces clock skew and missed updates | Commit ordering, hard deletes, latest-state only |
| Index on `(updated_at,id)` | Improves query/pagination efficiency | Adds no correctness guarantee |
| Store source-generated version/tombstone | Better delete/update detection | Must ensure versions/tombstones are written and read completely |
| Periodic full scans for reconciliation | Detects existing drift | Cannot recover lost historical events |
| CDC/log position | Observes insert/update/delete via log | Depends on connector reliability, retention, and sink/transaction coordination |

### Overlap / Lookback Windows

Suppose a job runs every 5 minutes with a 15-minute lookback:

~~~text
Previous run: upper marker = 10:00
New run:
    lower = 10:00 - 15 minutes = 09:45
    upper = 10:05
Read [09:45, 10:05)
~~~

A record committing late at 10:02 with `updated_at=09:58` will be seen if published before the scan and scanned properly. Meanwhile, records from 09:45 to 10:00 are re-read; downstream must have **keys and idempotent version/upsert logic**.

Conditions for lookback to help:

1. There is a **reliable practical bound** on commit lag, clock skew, and transaction duration.
2. The lookback covers at least all cases within the guaranteed bound.
3. The job scans the full range, paginates safely, and never saves checkpoints pre-commit.
4. Replays are handled via durable keys/versions, not added as new events.
5. Metrics/reconciliation alert when lag exceeds the threshold.

**Lookback is not a proof of zero data loss.** A transaction open for two hours can still commit with an `updated_at` older than any 15-minute lookback.

## 11. SQL: Incremental Scan Pattern with Upper Bound and Keyset

A more controllable polling design than unbounded scanning defines a **scan range** and paginates within it.

Assuming `orders(order_id,updated_at,amount,status)` with unique `order_id`, non-null `updated_at`, and a stable read snapshot across the scan:

~~~sql
SELECT order_id, updated_at, amount, status
FROM orders
WHERE updated_at >= :lower_bound
  AND updated_at <  :upper_bound
  AND (
      :cursor_time IS NULL
      OR updated_at > :cursor_time
      OR (
          updated_at = :cursor_time
          AND order_id > :cursor_id
      )
  )
ORDER BY updated_at ASC, order_id ASC
LIMIT :page_size;
~~~

**Usage:**

1. Set `lower_bound` including any overlap; pick a fixed `upper_bound` for the scan.
2. Set `cursor_time = NULL` for the first page; subsequent pages use the `(updated_at,order_id)` pair of the prior page's last row.
3. Maintain the **same snapshot** if DB and job design permit; otherwise document the limits of cross-snapshot pagination.
4. Write received data to the sink using idempotent keys or an appropriate transaction mechanism.
5. Save the completed checkpoint **only after results for the range are safely committed**.
6. On job failure, rescan from the prior marker or checkpointed cursor with a non-duplicating retry strategy.

This is **illustrative SQL using named parameters**; placeholder syntax, timestamp types, transaction isolation, and snapshot retention vary by RDBMS. The query sees only rows **present at the snapshot**; it captures neither hard deletes nor intermediate states.

### Why Is `ORDER BY updated_at` Alone Insufficient?

When multiple rows share the same timestamp, their ordering can vary without a tie-breaker key. After `LIMIT`, an unread row could sort **ahead** of rows already selected on the next page. The `(updated_at,order_id)` pair establishes a stable total order if `order_id` is unique and immutable during the snapshot.

### How to Choose an Upper Bound?

`upper_bound` should come from a defined checkpoint/snapshot process: a consistent data snapshot, a trusted source cutoff, or an overlapped scan interval. Never claim that reading `CURRENT_TIMESTAMP` from the DB guarantees **commit ordering**.

With pre-commit timestamps, the upper bound needs additional guarantees that no open transaction holds a timestamp below the bound if zero-loss is promised. Many applications cannot prove that condition, so CDC or periodic full reconciliation is needed.

## 12. Java 17: Why Saving Only the Last Timestamp Loses Data

The standalone example below runs in `TimestampCursorDemo.java`. The dataset is fixed to illustrate **tie-timestamp pagination issues**; it does **not** claim to solve late-committing transactions.

~~~java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

public final class TimestampCursorDemo {

    record Row(String id, Instant updatedAt, long amountCents) {
        Row {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(updatedAt, "updatedAt");
        }
    }

    record Cursor(Instant time, String id) {
        Cursor {
            Objects.requireNonNull(time, "time");
            Objects.requireNonNull(id, "id");
        }
    }

    static final Comparator<Row> ORDER = Comparator
            .comparing(Row::updatedAt)
            .thenComparing(Row::id);

    static boolean afterCursor(Row row, Cursor cursor) {
        if (cursor == null) {
            return true;
        }
        int cmp = row.updatedAt().compareTo(cursor.time());
        return cmp > 0 || (cmp == 0 && row.id().compareTo(cursor.id()) > 0);
    }

    // Fixed snapshot; rows do not mutate during the scan.
    static List<Row> page(
            List<Row> snapshot, Cursor cursor, int pageSize) {
        if (pageSize <= 0) {
            throw new IllegalArgumentException("pageSize must be positive");
        }
        return snapshot.stream()
                .filter(row -> afterCursor(row, cursor))
                .sorted(ORDER)
                .limit(pageSize)
                .toList();
    }

    public static void main(String[] args) {
        Instant t0 = Instant.parse("2026-11-29T03:00:00Z");
        Instant t1 = Instant.parse("2026-11-29T03:00:01Z");

        List<Row> snapshot = List.of(
                new Row("O-101", t0, 100),
                new Row("O-102", t0, 200),
                new Row("O-103", t0, 300),
                new Row("O-104", t1, 400));

        // Wrong way: page 1 takes 2 rows, then filter > last timestamp.
        List<Row> firstPage = page(snapshot, null, 2);
        Instant lastTimeOnly = firstPage.get(firstPage.size() - 1)
                .updatedAt();

        List<Row> naiveRemainder = snapshot.stream()
                .filter(r -> r.updatedAt().isAfter(lastTimeOnly))
                .sorted(ORDER)
                .toList();

        System.out.println("First page: "
                + firstPage.stream().map(Row::id).toList());
        System.out.println("Naive remainder: "
                + naiveRemainder.stream().map(Row::id).toList());

        // Right way WITHIN A FIXED SNAPSHOT: (timestamp, id) cursor.
        Cursor cursor = null;
        while (true) {
            List<Row> currentPage = page(snapshot, cursor, 2);
            if (currentPage.isEmpty()) {
                break;
            }
            System.out.println("Cursor page: "
                    + currentPage.stream().map(Row::id).toList());
            Row last = currentPage.get(currentPage.size() - 1);
            cursor = new Cursor(last.updatedAt(), last.id());
        }
    }
}
~~~

Expected output:

~~~text
First page: [O-101, O-102]
Naive remainder: [O-104]
Cursor page: [O-101, O-102]
Cursor page: [O-103, O-104]
~~~

O-103 is **missing** in `naiveRemainder` because its timestamp matches the prior page's last row. A composite cursor reads O-103 **within the fixed snapshot**.

### What Problem Remains Unsolved by the Example?

Suppose after the loop completes, a new row `O-050` commits with `updated_at=t0`. While the cursor stands at `(t1,O-104)`, the post-cursor predicate still **excludes O-050**. No logic can deduce that record from an advanced cursor unless the source provides history/commit order or a suitable re-read/reconciliation mechanism exists.

This proves a central point: **good sorting cannot compensate for missing change information at the source**.

## 13. Java 17: Pattern for Applying Versioned Change Events and DELETE

For **latest-state** downstream sinks, an idempotent sink can use entity keys and reliable versions. The next example assumes a **change event source** emitting `UPSERT`, `DELETE`, and versions **strictly increasing per entity**. This precondition must be **guaranteed by the source** and cannot be inferred from an unreliable `updated_at`.

~~~java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class VersionedChangeApplier {

    enum Operation { UPSERT, DELETE }

    record Change(
            String entityId,
            long version,
            Operation operation,
            BigDecimal amount) {
        Change {
            Objects.requireNonNull(entityId, "entityId");
            Objects.requireNonNull(operation, "operation");
            if (entityId.isBlank() || version < 0) {
                throw new IllegalArgumentException("Invalid key/version");
            }
            if (operation == Operation.UPSERT && amount == null) {
                throw new IllegalArgumentException(
                        "UPSERT requires amount");
            }
        }
    }

    // Tombstone keeps version to block stale event replays.
    record State(long version, boolean deleted, BigDecimal amount) {}

    static void apply(Map<String, State> current, Change incoming) {
        State proposed = new State(
                incoming.version(),
                incoming.operation() == Operation.DELETE,
                incoming.operation() == Operation.DELETE
                        ? null : incoming.amount());

        current.compute(incoming.entityId(), (key, previous) -> {
            if (previous == null) {
                return proposed;
            }
            if (proposed.version() < previous.version()) {
                return previous;  // Stale event arriving late.
            }
            if (proposed.version() == previous.version()) {
                if (!proposed.equals(previous)) {
                    throw new IllegalStateException(
                            "Conflicting payload for same version: " + key);
                }
                return previous;  // Identical replay -> no-op.
            }
            return proposed;      // Higher version.
        });
    }

    public static void main(String[] args) {
        List<Change> changes = List.of(
                new Change("O-101", 1, Operation.UPSERT,
                        new BigDecimal("100")),
                new Change("O-101", 2, Operation.UPSERT,
                        new BigDecimal("150")),
                new Change("O-101", 3, Operation.DELETE, null),
                new Change("O-101", 2, Operation.UPSERT,
                        new BigDecimal("150"))  // Stale replay.
        );

        Map<String, State> current = new HashMap<>();
        changes.forEach(change -> apply(current, change));
        System.out.println(current.get("O-101"));
        // State[version=3, deleted=true, amount=null]
    }
}
~~~

This illustrates **version selection rules**, not a complete transactional state store:

- `HashMap` and `Map.compute` are invoked **sequentially**. Across multiple workers, enforce state/transactions at the sink rather than sharing a `HashMap` across machines.
- If version 3 is a **delta** depending on version 2, you cannot skip intermediate versions like latest-snapshot selection. This example fits **full-state UPSERTs** only.
- On DELETE, the sink can remove the visible row yet still retain a **tombstone/version** in a tracking layer to prevent a late version-2 event from resurrecting the row.
- If the source emits conflicting payloads or fails to ensure ordering/uniqueness, handle conflicts via audit or a trusted log order.
- To aggregate accurately across updates/deletes, you must **retract old contributions** (`old amount`) or recompute affected groups; a `Map` of latest states does not automatically fix cumulative revenue tables.
- Source checkpoints, state updates, and sink commits must be coordinated; `apply` logic alone does not guarantee exactly-once.

## 14. CDC and Log Positions: When Is a Stronger Solution Needed Than Timestamps?

**Change Data Capture (CDC)** reads the change stream from a source mechanism, typically a transaction log or change-stream infrastructure. Depending on the product/connector, CDC can provide:

- `INSERT`, `UPDATE`, and `DELETE` events with keys and before/after values as configured.
- Log positions or sequences to resume reading.
- Transaction info and commit boundaries.
- Cursor recovery across restarts.
- Support for syncing **initial snapshot + continuous change stream**.

Conceptual flow:

~~~text
Initial snapshot (up to LSN X)
                 |
                 v
CDC from position aligned with snapshot
                 |
                 v
INSERT / UPDATE / DELETE
                 |
                 v
Validate → dedup/version → transform/join/aggregate
                 |
                 v
Idempotent/transactional sink + checkpoint log position
~~~

**Log position** differs from `updated_at`: it represents a position in the change stream defined by the source system rather than a column on a current row. Still, do not assume every CDC system provides **one global sequence**: many systems guarantee order only per partition, shard, table, or stream. Understand your specific connector semantics, retention, and transaction log behavior.

### Snapshot + CDC Must Have a Consistent Handoff Point

If a snapshot reads the whole table and CDC starts **too late**, changes occurring in between are missed. If CDC starts **too early**, the same state may be processed twice. A sound design needs a **handoff mechanism** between snapshot and log (log marker, watermark, or specific protocol), and sinks supporting dedup/upsert to handle replays.

Additional considerations:

- Logs can expire via retention/compaction if consumers stay offline too long; detect expired cursors and define a resnapshot/recovery procedure.
- CDC may omit `before` images under some configurations, affecting aggregate retraction.
- Large transactions can generate event bursts, requiring backpressure and sensible checkpointing.
- Schema changes, type conversions, or key changes need migration rules.
- CDC **does not guarantee** valid output if downstream joins incorrectly, drops event IDs, double-processes, or miscommits.

### When Is Timestamp Polling Still Acceptable?

Polling can be reasonable when **contractually verified** that:

1. Only **latest state** is needed, not every intermediate event.
2. Every relevant modification updates the timestamp accurately and consistently.
3. No hard deletes need detecting, or deletes use soft deletes/tombstones.
4. Commit lag and clock skew have practical bounds covered by lookback, with reconciliation when exceeded.
5. Record keys, versions/revisions, and idempotent sinks handle overlapping scans.
6. Periodic verification runs against full snapshots or audit sources.
7. Any remaining drift window (if any) is **accepted and disclosed**, not presented as an absolute guarantee.

If financial reporting or downstream requires zero missed changes, a design unable to prove the above conditions cannot sustain that reliability commitment.

## 15. Outbox, Triggers, Audit Tables, and Monotonic Versions

When transaction-log CDC is unavailable, consider:

| Approach | Idea | Conditions for reliability |
|---|---|---|
| **Transactional outbox** | Write core business data and an event/outbox row in the same transaction | Relay reads/pushes events with retries, dedup, and safe commit state |
| **Audit/change table** | Triggers/app write INSERT/UPDATE/DELETE rows to a history table | Every write path generates logs and rows are not purged before consumers read |
| **Source with change sequence** | Each change gets a sequence in a defined scope | Sequence follows publication/commit order, not pre-commit allocation |
| **Soft delete + version** | Retain rows with `deleted=true` and higher revision | All delete paths comply; rows are never hard-deleted out of band |
| **Snapshot comparison** | Compare keys/hashes between two consistent snapshots | Moderate data size, bounded cost, no full transition history needed |

**Important note on sequences:** auto-increment IDs **allocated before commit** suffer the same flaw as timestamps: transaction A takes 100 yet commits after transaction B takes 101. A job checkpointed at 101 may skip 100. Thus "using a sequence instead of a timestamp" is genuinely stronger only with a matching **commit/read-order guarantee**.

A transactional outbox can also redeliver duplicates if the relay crashes; consumers must deduplicate by event ID. Writing an outbox in the same transaction solves the producer's **dual-write** problem, not the consumer's checkpoint and sink guarantees.

## 16. Incremental Aggregations: Updating a Row Is Not Just Adding

Suppose a dashboard tracks current revenue by region. Source table has:

~~~text
O-101: region=VN, amount=100, version=1
~~~

Next time the order updates:

~~~text
O-101: region=VN, amount=150, version=2
~~~

If an incremental job reads the new state and runs:

~~~text
sumVN = sumVN + 150
~~~

the result becomes **250** while the order's current contribution is only **150**. Accurate aggregate updates require:

- Knowing the **prior** contribution (100) to apply the delta `-100+150`; or
- Maintaining a latest-state copy by `orderId` and recomputing relevant totals; or
- Using a well-defined additive event model without confusing snapshots with deltas.

If the order moves region from VN to SG, subtract 100 from VN and add 150 to SG; if deleted, retract its contribution from the appropriate group. The `updated_at` field of a new row **neither holds the "previous value"** nor captures hard deletes.

### Joins and Enrichment

If row `O-101` joins with `customers` on customer status, an update in `customers` may invalidate outputs even when `orders.updated_at` is unchanged. Polling orders alone misses needed updates. Design a **dependency graph**:

~~~text
orders (changes) ------------\
                              +--> join --> groupBy --> aggregate
customers (changes) ---------/
~~~

When either side changes, the pipeline must identify which join keys and groups need updating or recomputing. Dependency maps and retraction strategies are essential to incremental aggregation.

## 17. Batch: Safe Checkpoints and Per-Run Reconciliation

For a batch job running every 10 minutes while still using timestamp polling, a recommended workflow is:

1. **Read the committed checkpoint** from the previous run, never simply "current job time."
2. Determine the **scan range** including policy lookback and a fixed upper bound.
3. Record run metadata: `runId`, lower/upper bounds, source/snapshot version, schema/policy version.
4. Scan by `(updated_at,id)` using controlled pagination and validate key/timestamp fields.
5. Deduplicate/upsert with reliable versions, or store and compare payload hashes to detect conflicts.
6. Transform, join, and update the sink; when aggregates change, use corrections/retractions rather than re-adding snapshots.
7. Only after the sink commits successfully, **checkpoint scan progress**; failures must retry cleanly without multiplying results.
8. Reconcile against full snapshots/audits periodically and track data discovered outside the lookback window.

No `updated_at` column can replace **tracking which pages a job processed and how far it safely wrote**.

### A Drift Scenario After Retry

~~~text
10:00  Job reads 100 orders -> writes to sink successfully
10:01  Worker crashes before saving checkpoint
10:02  Restarts from old checkpoint -> re-reads the 100 orders
~~~

This is normal behavior under **at-least-once** execution. If the sink uses `INSERT` with a unique key and versioned upsert, final state may avoid duplication. If the sink runs `total = total + amount` per read, totals inflate wrongly. Thus **tolerating re-reads is not the same as tolerating double counting**.

## 18. Streaming and Distributed Systems: Event Time, Partition Offsets, and Checkpoints

In streaming systems, separate two layers of time/progress:

- **Event time**: when the business event occurred; used for windows, temporal joins, and reporting logic.
- **Update time**: when the source record was modified per source clock/metadata.
- **Commit/log position**: a position in the change stream used to resume reads and track progress.
- **Processing time**: when the consumer actually processes it; used for latency monitoring and some processing-time TTLs.

Using `updated_at` as a cursor can drop late events. Using **log offsets** to read completely does not mean using offsets as event time; records from logs still retain original business timestamps for window assignment.

### Watermarks Do Not Fix Source Read Failures

Watermarks reflect event-time progress as estimated by the engine, usually paired with out-of-order/lateness policies. They help decide when to emit or evict window state. If a record was never polled because its `updated_at` fell below the cursor, watermarks **cannot reconstruct** the lost record.

### Per-Partition Positions

In distributed logs, offsets may only be meaningful **within each partition**. Do not treat offset 500 of partition A as occurring before or after offset 500 of partition B in any global order. Checkpoints typically store positions **per partition**, plus epoch/ownership/rebalance metadata when required by the framework.

Risks:

| Situation | Risk | Mitigation |
|---|---|---|
| One partition/replica lags | Committed data not yet observed | Monitor lag; do not finalize global cutoffs prematurely |
| Worker rebalance | Cursor/state lived on old worker | Restore checkpoint, ownership/fencing |
| Replay duplicates | Same event delivered multiple times | Durable event IDs, idempotent sinks |
| Event-time out-of-order | Late event belongs to old window | Watermarks, allowed lateness, retractions |
| Update/delete after window finalized | Old aggregate needs fixing | Choose correction/backfill or output versioning |
| State TTL too short | Lost version/old contribution info | Size retention to SLO and replay horizon |
| Backpressure | Consumer falls behind, log retention expires | Monitor backlog and log retention |
| Inconsistent timezone/schema | Workers decode cursors differently | Unified protocol and schema/policy versions |

**Correct read order** and **correct processing semantics** are independent requirements. An ordered log still yields wrong figures if the consumer sums UPSERTs as deltas.

## 19. Defining Guarantees in a Verifiable Way

An incremental design doc should never just state "read new records." Specify:

| Contract element | Example answer needed |
|---|---|
| Unit of change | Current row, entity version, or change event? |
| Source of truth | OLTP primary, replica, outbox, or CDC log? |
| Identity | `(source,eventId)`, `(entityId,revision)`, or log position |
| Inserts/updates/deletes | Are INSERT/UPDATE/DELETE all captured? |
| Ordering | By transaction commit, partition offset, or timestamp? |
| Maximum lag | How late can commits/deliveries arrive; is it guaranteed? |
| Replay horizon | How long are history/tombstones/CDC logs kept? |
| Checkpoint timing | After which sink commit and state update? |
| Replay policy | Upsert, dedup, conflict detection, retraction, transaction |
| Guaranteed completeness | Approximate latest state, reconciled latest state, or full change history? |
| Lost-cursor recovery | How do resnapshot, full reconciliation, and backfill run? |
| Verification metrics | Record count, checksum, lag, mismatch, stale age, retries |

Contrast two statements:

- "The job reads rows with `updated_at` in the last 15 minutes, writes by `orderId`, and reconciles fully daily; updates delayed over 15 minutes may be missed until reconciliation." This is **a limited yet honest contract**.
- "The job guarantees detecting 100% of all INSERT/UPDATE/DELETEs solely via `WHERE updated_at > watermark`." This is **not a provable guarantee** for a general OLTP table.

## 20. Error Observability: Measure Both Lag and Completeness

Metrics should separate **scan progress** from **data correctness**:

| Metric | Meaning |
|---|---|
| `incremental_rows_scanned_total` | Rows queried across ranges |
| `incremental_rows_emitted_total` | Records forwarded downstream |
| `incremental_duplicates_total` | Re-reads of the same key/version |
| `incremental_conflicts_total` | Same key/version with conflicting payload |
| `incremental_missing_timestamp_total` | Rows with null or malformed `updated_at` |
| `incremental_cursor_age_seconds` | Time from cursor to now; **does not** prove completeness |
| `incremental_snapshot_lag_seconds` | Delay or lag observed on source/replica |
| `incremental_lookback_seconds` | Configured overlap length |
| `incremental_late_commit_detected_total` | Late commits caught via reconciliation/logs |
| `incremental_reconciliation_mismatch_total` | Differences against reconciliation source/snapshot |
| `incremental_reconciliation_last_success_timestamp` | Timestamp of last full reconciliation |
| `incremental_delete_events_total` | Delete events processed from logs/tombstones |
| `incremental_checkpoint_failure_total` | Progress persistence failures |
| `incremental_sink_commit_failure_total` | Output write failures |
| `incremental_backlog_records` | Log/queue backlog awaiting processing |

Never attach raw `orderId` or `eventId` as metric labels; use controlled logs/traces/audits to inspect specific cases. A job reporting **lag=0** can still miss rows if the cursor jumped past a late-committing transaction's timestamp. Thus you must reconcile **content**, not merely monitor cursors.

### Example Reconciliation Strategy

For a latest-state pipeline, periodically compare:

1. Active key counts between source and sink under identical filters.
2. Checksums or hashes per partition/key range computed on consistent snapshots.
3. Set differences of IDs between source and sink.
4. Missing record counts caused by hard deletes or related table edits.
5. Grouped and periodic aggregate results, including record counts, not sums alone.

When drift is found, **repair/backfill** workflows must carry state and version IDs to avoid introducing duplicates when rewriting.

## 21. Test Suite for Timestamp Polling Limitations

| Scenario | How to simulate | System expectation |
|---|---|---|
| Two rows sharing timestamp | Two IDs at 10:00, page size 1 | Composite cursor fetches both within snapshot |
| Three rows sharing timestamp | Three IDs at 10:00, page size 2 | Third ID is not lost |
| New update commits with old timestamp | T1 timestamp 10:00 commits after job passed 10:02 | Test demonstrates timestamp-only can miss it |
| App clock ahead | Future timestamp appears early | Cursor does not jump and drop subsequent data |
| App clock moves backward | Later update carries smaller timestamp | Reconciliation strategy or alternative source catches it |
| Second-level precision | Multiple UPDATEs within one second | No skips from `>` boundary condition |
| Java UTC / DB timezone | Timestamps crossing two zones | Identical instant, no boundary shift |
| Row updated without touching `updated_at` | Script edits amount keeping old time | Caught via audit/full reconciliation |
| Hard delete | Delete source row | Polling misses it; CDC/tombstone/full diff handles it |
| Multiple updates between polls | CREATED → PAID → REFUNDED | Latest-state sees only final; history requires log |
| Child table change | Edit line item, parent timestamp unchanged | Join/aggregate output updated via dependencies |
| Replica lag | Writer committed, replica not yet replayed | Do not checkpoint past safe read position |
| OFFSET during inserts/deletes | Data shifts during pagination | Keyset/snapshot avoids skips/duplicates in committed scope |
| 15-minute overlap | Late commit within window | Re-read and upsert without double count |
| Commit later than lookback | Commit delayed 2 hours | Limit/mismatch is surfaced |
| Sink succeeds, checkpoint fails | Restart re-reads same rows | No duplicated latest state or aggregates |
| Checkpoint advances too early | Sink uncommitted | No lost changes after restart |
| UPSERT changes amount | 100 → 150 | Current total is 150, not summed to 250 |
| DELETE after UPSERT | Version 3 deletes | Downstream retracts or tombstones properly |
| Stale replay after DELETE | Version 2 arrives again | Deleted row is not resurrected |
| Same revision, different payload | Two distinct version 3 events | Conflict raised, never arbitrarily overwritten |
| Log retention expired | Consumer offline too long | Alert and resnapshot/repair per runbook |
| Streaming late event | Old event time arrives later | Assigned to proper event-time window if policy allows |
| Partition count changes | Rebalance/restore | Per-partition cursors/state preserved |

Tests should use deterministic **IDs and versions**, deliberately inject faults at commit/checkpoint boundaries, and reconcile source against sink. A test merely confirming "job read some new rows" does not prove incremental processing is complete.

## 22. Common Mistakes

1. **Using `WHERE updated_at > last_timestamp` and assuming zero missed rows.** Easily drops tie timestamps or late commits.
2. **Storing only a timestamp without a tie-breaker key.** Cannot paginate cleanly when multiple rows share the same instant.
3. **Assuming a composite cursor solves everything.** It cannot recover late-committed rows bearing older keys.
4. **Assuming DB-assigned timestamps always rise in commit order.** Not necessarily true.
5. **Treating `NOW()` as a safe watermark for all active transactions.** Offers no protection against later commits holding older timestamps.
6. **Forgetting hard deletes.** Sinks retain records deleted at the source.
7. **Assuming parent-row UPDATEs cover all child-table changes.** Joins or aggregations can turn stale.
8. **Assuming wider lookbacks provide exactly-once.** Only lowers risk for bounded lag and introduces re-reads.
9. **Lacking idempotency during overlapping scans.** A single record gets added repeatedly to aggregates.
10. **Using `updated_at` to reconstruct event history.** Cannot recover intermediate states.
11. **Observing replica lag=0 once and trusting all future snapshots.** Needs formal progress and consistency protocols.
12. **Checkpointing before safe sink writes.** Crashes cause lost output.
13. **Mixing business timestamps with offsets/commit positions.** Corrupts both event windows and source progress.
14. **Using pre-commit sequences as commit order.** Also drops slow transactions.
15. **Not checking drift between source and sink.** Jobs stay green while data stays wrong.
16. **Having no plan when CDC cursors expire retention.** Restarts fail or resnapshots go inconsistent.
17. **Failing to track deletes/versions across replays.** Old states resurrect.
18. **Relying solely on read row counts to judge completeness.** You cannot see rows that never passed the predicate.

## 23. Checklist Before Using `updated_at` for Incremental Processing

- [ ] Clarified whether **latest state** or **every change event** is needed; never conflated the two.
- [ ] Every insert/update/delete needing detection has an explicit source representation.
- [ ] `updated_at` is mandatory, non-null, timezone/precision-consistent, and enforced across **all write paths**.
- [ ] Evaluated late-committing transactions, clock skew, and backward timestamps; guarantee limits are documented.
- [ ] Pagination uses a unique, stable secondary key with an appropriate snapshot/cutoff.
- [ ] If using lookback, lag bounds are evidenced, measured, and paired with idempotent sinks.
- [ ] Hard-delete detection exists via CDC, tombstones, soft deletes, or snapshot comparison.
- [ ] Policies cover reference/child-table changes and their effects on joins/aggregates.
- [ ] Reliable versions/change IDs, conflict rules, and late/replay handling are defined.
- [ ] Explicit upper bounds, checkpoints, and commit conditions exist; progress never saves before safe sink writes.
- [ ] Plans exist for full reconciliation, drift repair, backfill, and lost-cursor/log recovery.
- [ ] For streaming, event time, update time, processing time, and log position are strictly separated; watermarks never mask unread data.
- [ ] For distributed systems, per-partition checkpoints, state recovery, retention/backpressure, and rebalance handling are in place.
- [ ] Tested timestamp ties, late commits, clock skew, DELETEs, bulk updates, retries, rollbacks, replica lag, and aggregate drift.

**Takeaway:** `updated_at` is **an attribute of record state**, not complete proof of **all committed changes**. Composite cursors, overlapping scans, and upserts make polling practical and safer within bounds, yet cannot independently recover hard deletes, intermediate events, or out-of-bounds late commits. In **DATA_PROCESSING**, accurate incremental processing requires choosing appropriate change sources and progress positions, defining keys/versions, checkpointing safely, applying retractions on aggregates, and reconciling outputs — from batch to streaming and distributed systems.
