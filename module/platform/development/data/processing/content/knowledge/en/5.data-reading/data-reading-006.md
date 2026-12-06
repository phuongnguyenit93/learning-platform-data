# Choosing a Consistent Snapshot When the Source Is Changing

In a data processing pipeline, successfully reading each individual valid record does not guarantee that **the overall dataset read represents a real point-in-time state**. Reading the orders table at 09:00 and then reading order line items at 09:03 can join an old order header with new details. Paginating an actively updated table can skip or duplicate rows. Feeding such data into filtering, joining, grouping, and aggregation can still succeed technically while failing to reconcile with any actual point in time.

In the **Data Reading** chapter of **DATA_PROCESSING**, the goal is to choose a reading strategy that yields **a snapshot matching consistency requirements** while the source continuously inserts, updates, or deletes. Java Collections and the Stream API process the retrieved set; JDBC and the source's storage mechanisms determine which record versions are visible. For streaming, CDC, and distributed processing, progress boundaries, state, checkpoints, and cross-source coordination rules are also required.

## 1. What Does a "Consistent Snapshot" Mean?

Consider data state at successive points in time. A **point-in-time consistent snapshot** is a set of record versions corresponding to **a defined observation boundary**, such as a database snapshot created by MVCC at the logical start of a read transaction. A stage can query multiple pages or multiple tables while still observing that same boundary.

Suppose a system stores an order, its total, and two line items:

| Time | Data at source | Result if read across skewed times |
|---|---|---|
| T0 | `order.total=100`; items `40 + 60` | Consistent |
| T1 | Pipeline reads `orders`, gets `total=100` | Captured the old header |
| T2 | Another transaction atomically updates both order and items to `total=150`, `90 + 60` | Valid new state |
| T3 | Pipeline reads `order_items`, gets `90 + 60` | Pairs `100` with `150`, reconciliation fails |

Both read statements succeed independently; the bug lies in **combining two versions that do not belong to the same state**. A proper snapshot guarantees those queries observe the same data state, **within the guarantees provided by the source**.

Do not conflate the following concepts:

| Concept | Meaning |
|---|---|
| **Snapshot consistency** | Records are read from a single source-confirmed point of view or version |
| **Completeness** | No records belonging to the agreed scope are missing |
| **Freshness** | Lag between when events occur and when users receive results |
| **Business correctness** | Accurate status codes, units, currencies, time zones, join rules, and effective dates |
| **Reproducibility** | Ability to re-read the exact data version and processing rules used |

A snapshot can be perfectly consistent yet stale. It can also omit late events **relative to business completion**, even though the system captured source state cleanly. Therefore, define both technical boundaries and business semantics.

## 2. What Can Break When the Source Changes Between Reads?

### 2.1. Re-reads seeing different values and shifting sets

- **Non-repeatable read:** the same row is read twice, but another transaction commits an update in between, yielding different values.
- **Phantom:** running the same query condition twice sees rows appear or disappear due to concurrent inserts/deletes/updates matching the predicate.
- **Read skew:** reading related data at different times, breaking reconciliation invariants as in the order example above.
- **Duplicates or gaps during pagination:** row positions shift across pages due to inserts/deletes or unstable sorting.

Example query:

```sql
-- Pass 1
SELECT id, amount_cents FROM payments
ORDER BY created_at DESC LIMIT 100 OFFSET 0;

-- Pass 2, after a new payment is inserted at the top
SELECT id, amount_cents FROM payments
ORDER BY created_at DESC LIMIT 100 OFFSET 100;
```

If a new record is inserted ahead of page 1, older rows shift downward: the last row of page 1 may reappear on page 2. Deletes create gaps. Moreover, `ORDER BY created_at` is non-deterministic when timestamps tie. A stable sort key like `(created_at, id)` makes pagination deterministic, **but does not create a snapshot by itself**.

### 2.2. Multiple queries over a large set do not automatically form a snapshot

The following **are insufficient to guarantee a single point of view**:

- Running multiple `SELECT` statements inside a `READ COMMITTED` transaction when the engine assigns a fresh snapshot per statement.
- Opening separate JDBC connections per table and merging results; separate transactions do not automatically share a snapshot.
- Calling `OFFSET/LIMIT` or keyset pagination across multiple HTTP requests without an API snapshot token.
- Reading two files "updated around the same time" based on filenames or `lastModified`.
- Grabbing end offsets of every Kafka partition and calling that an atomic cross-table business snapshot.
- Calling `stream().toList()` and assuming Java snapped a consistent picture of a mutating database.

Common thread: **fetching records and guaranteeing version isolation are two separate responsibilities**.

## 3. Defining the Snapshot Contract Before Choosing a Technique

A read contract should answer:

1. **Scope:** one table, multiple tables in one database, multiple shards, or multiple independent systems? Must price, FX rate, or catalog lookup tables be included?
2. **Cutoff point:** transaction snapshot, commit sequence/LSN, export version, source-supported historical timestamp, manifest, or an offset set?
3. **Dataset:** filters on date/event-time range, status, tenant, business keys? Are deleted records included in reconciliation?
4. **Atomicity:** must cross-table updates from one transaction appear together, or is per-source cutoff enough?
5. **Freshness:** how much lag is acceptable? Should outputs carry `asOf` or `snapshotId` so consumers know the point of view?
6. **Resources:** how long does the snapshot live? Will long transactions impact vacuuming, log retention, memory, or write throughput?
7. **Recovery:** if the job fails on page 17, does it resume from the same snapshot or restart with a new one?
8. **Transition to stream:** how are changes occurring during backfill captured without gaps or double-counting?
9. **Reference data:** which versions of schemas, unit rules, join keys, and lookup tables are pinned?
10. **Evidence:** which snapshot ID/version, row counts, control totals, and progress markers must be persisted?

A contract might state: "Read all `SETTLED` payments within a single PostgreSQL transaction snapshot; persist the run's snapshot ID; sum `amount_cents`, and publish only after all pages complete and sink commits." That statement is testable; "read the table as fast as possible" is not.

## 4. Choosing Mechanisms by Data Source Type

| Source | Common mechanisms | Achievable consistency | Limits to verify |
|---|---|---|---|
| **MVCC database** | Read transaction at snapshot-capable isolation; snapshot export | Multiple queries share one view within transaction/snapshot scope | Engine specifics, isolation level, transaction duration, connection scope |
| **Time-travel database** | `AS OF` queries by system-managed version/timestamp | Re-reads historical state within retention window | Whether history is retained and whether all tables share the timestamp |
| **Transactional table / warehouse** | Table version or commit ID | Consistent multi-file view of one table version | Schema/metadata changes, multi-table rules, retention |
| **File / object storage** | Immutable files + manifest listing finalized objects/versions | Deterministic file set, verifiable completeness | Atomic manifest publishing; whether objects can be overwritten/deleted |
| **REST / GraphQL API** | Snapshot token, export job version, snapshot-pinned cursor | Stable pagination if guaranteed by API | Token TTL, permissions, mid-job expiration behavior |
| **Append-only log** | Per-partition offset positions, explicit commit boundaries | Well-defined event slice in log | Partition offsets do not automatically form atomic multi-source transactions |
| **Database + CDC** | Snapshot/backfill aligned with source CDC position | Consistent baseline followed by continuous changes | Preventing gaps/duplicates, ordered update/delete application |

**No single technique fits all sources.** Independent per-record filtering may not need a global snapshot. Reconciling balances or joining multiple tables for financial reports typically requires strong consistency boundaries.

## 5. Snapshots When Reading Databases: Transactions and MVCC

### 5.1. Isolation levels and commit visibility

Many databases store multiple row versions so readers and writers can run concurrently. **MVCC (Multi-Version Concurrency Control)** lets queries select row versions belonging to their snapshot; however, snapshot creation and retention depend on isolation level and engine.

| Isolation | Typical meaning for read pipelines | Notes |
|---|---|---|
| `READ UNCOMMITTED` | May read uncommitted data where supported | Never use for reports requiring committed facts |
| `READ COMMITTED` | Avoids dirty reads; each statement may see newer commits | On PostgreSQL, each statement gets a fresh snapshot; multiple statements do not share a view |
| `REPEATABLE READ` | Stabilizes multiple reads within a transaction on some engines | **Read specific DB docs**: phantom/snapshot semantics vary across DBMSs |
| `SERIALIZABLE` | Outcomes equivalent to some serial execution order | May require retrying serialization failures; does not replace business rules |

In **PostgreSQL**, a `REPEATABLE READ` transaction observes a consistent snapshot across subsequent queries within that transaction, established at the first snapshot-taking query. Thus multiple pages and related tables can be read from the same view. Do not assume `REPEATABLE READ` guarantees identical behavior across all DBMSs. Nor does snapshot isolation guarantee all write invariants: concurrent writes under certain patterns can hit write skew requiring `SERIALIZABLE` or explicit locks/constraints.

### 5.2. Java 17 + JDBC example: reading multiple pages in one snapshot

This example **assumes PostgreSQL**, schema `payments(id BIGINT PRIMARY KEY, customer_id TEXT, amount_cents BIGINT, status TEXT)`, `id > 0`, and all `amount_cents` normalized to one currency. The goal is summing `status='SETTLED'` payments by customer within one snapshot even while other transactions concurrently insert/update/delete.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HashMap;
import java.util.Map;
import javax.sql.DataSource;

record SnapshotTotals(Map<String, Long> centsByCustomer, long rowCount) {}

class SnapshotPaymentReader {
    private static final int PAGE_SIZE = 500;

    static SnapshotTotals read(DataSource source) throws SQLException {
        try (Connection conn = source.getConnection()) {
            // Configure before the first query of the transaction.
            conn.setReadOnly(true);
            conn.setTransactionIsolation(Connection.TRANSACTION_REPEATABLE_READ);
            conn.setAutoCommit(false);

            Map<String, Long> totals = new HashMap<>();
            long count = 0;
            long lastId = 0; // Source contract guarantees positive ids.
            String sql = """
                SELECT id, customer_id, amount_cents
                  FROM payments
                 WHERE status = 'SETTLED' AND id > ?
                 ORDER BY id
                 LIMIT ?
                """;

            try {
                try (PreparedStatement ps = conn.prepareStatement(sql)) {
                    while (true) {
                        ps.setLong(1, lastId);
                        ps.setInt(2, PAGE_SIZE);
                        int pageRows = 0;

                        try (ResultSet rs = ps.executeQuery()) {
                            while (rs.next()) {
                                long id = rs.getLong("id");
                                String customerId = rs.getString("customer_id");
                                long cents = rs.getLong("amount_cents");
                                if (customerId == null || customerId.isBlank()
                                        || rs.wasNull() || cents < 0) {
                                    throw new IllegalStateException(
                                        "Invalid canonical payment, id=" + id);
                                }
                                totals.merge(customerId, cents, Math::addExact);
                                count = Math.addExact(count, 1L);
                                lastId = id;
                                pageRows++;
                            }
                        }
                        if (pageRows < PAGE_SIZE) {
                            break;
                        }
                    }
                }
                conn.commit();
                return new SnapshotTotals(Map.copyOf(totals), count);
            } catch (SQLException | RuntimeException ex) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
                throw ex;
            }
        }
    }
}
```

Why this preserves a single view (under PostgreSQL assumptions):

1. All page queries run on **the same `Connection`** and within one read-only `REPEATABLE READ` transaction; commits occurring after snapshot establishment do not alter visible rows.
2. `id` is a unique, monotonically increasing sort key; each page queries `id > lastId`, preventing re-reading IDs. `id` must remain stable and never be recycled in ways violating the contract.
3. `ORDER BY id` defines a unique order; `LIMIT` chunks reads so all rows need not fit in a `List`.
4. `Math.addExact` catches overflow; invalid domains throw instead of entering sums. `Map.copyOf` prevents mutation of the returned map reference.
5. `SnapshotTotals` is returned **only after all pages complete and commit**; mid-run page errors roll back the transaction and publish no partial totals.

**Code limitations:** this teaches consistent reading, not a complete ingestion library. It assumes positive stable `id`s, normalized data, a single PostgreSQL database, and one connection/transaction. It aggregates keys in memory, so very high key counts need spilling or DB-side aggregation. When reading multiple tables, place **all related queries inside the same transaction**. A separate `REPEATABLE READ` transaction on another connection does not automatically share the same snapshot.

Avoid keeping read transactions open too long: long snapshots pin old row versions, increasing vacuum/storage pressure and operational risk. For very large tables, consider **snapshot exports** or source-supported features to decouple reading from long transactions; sharing snapshots across connections and validity lifetimes must use the source's exact APIs. Configure query timeouts and monitor transaction durations and throughput to set appropriate bounds.

### 5.3. Keyset pagination stabilizes position, not isolation

In the example, subsequent pages filter by `id > lastId` instead of `OFFSET`. This prevents row-shift errors and typically indexes well. Yet **if each page runs under a different snapshot**, keyset pagination can still miss rows updated into the filter predicate or include newly inserted rows absent from page 1's view. Hence:

```text
Consistent snapshot   = version guarantee from source
Stable pagination     = unique ordering + next cursor/key
Complete read         = termination criteria + verification/reconciliation
```

These three properties complement one another and **cannot substitute for one another**.

## 6. Reading Files and Object Storage: Immutable Manifests

A batch pipeline may receive 1,000 Parquet/CSV files in a directory. If a writer is still creating files, `list` can observe an incomplete set; if existing files are overwritten during reading, contents can shift between opens.

A common pattern is: write data files as **immutable objects**, verify completion, and then **publish a manifest** pointing to the exact allowed file versions.

```text
Writer:
  data/part-0001-<version>.parquet
  data/part-0002-<version>.parquet
  ...
  manifests/batch-20261129-v3.json   <- lists objects + versions/checksums
  latest-manifest pointer            <- published after files complete

Reader:
  (1) read manifest version v3 once
  (2) read only objects explicitly named in the manifest
  (3) verify version/checksum/rowCount per contract
  (4) aggregate and write results tagged with snapshotId=v3
```

Illustrative manifest:

```json
{
  "snapshotId": "batch-20261129-v3",
  "schemaVersion": 2,
  "businessDate": "2026-11-29",
  "objects": [
    {
      "path": "data/part-0001-v3.parquet",
      "version": "obj-version-a",
      "rows": 1000,
      "sha256": "checksum-calculated-at-publish"
    },
    {
      "path": "data/part-0002-v3.parquet",
      "version": "obj-version-b",
      "rows": 800,
      "sha256": "checksum-calculated-at-publish"
    }
  ],
  "totalRows": 1800
}
```

The `version` and `sha256` strings above are **illustrative placeholders**; real implementations must use genuine version IDs and checksums. `totalRows` reflects row count prior to business filters if specified by contract.

**Preconditions for this model:** manifests must be published atomically per storage capabilities; every referenced object must be readable at its published version; manifests must never be silently edited. If writers reuse fixed names and overwrite objects without versioning, a manifest containing only paths is **insufficient** to guarantee immutability. A reliable strategy writes new versions, verifies them, and updates the manifest pointer conditionally/atomically as supported by the store.

If a job crashes after file 527, it can restart with **the exact same `snapshotId`** and immutable manifest, resuming from a file, line, or row-group checkpoint. Re-listing the directory instead could pick up newer files and break snapshot identity.

## 7. Paginated APIs: Snapshot Token or Export Job?

An API returning `nextPageToken` does not guarantee that the token is pinned to a snapshot. Some APIs use tokens merely as offsets into a live mutating list. Read the API contract before treating pages as a coherent whole.

Example API with a snapshot token:

```http
POST /exports
Content-Type: application/json

{"resource":"payments","filters":{"status":"SETTLED"}}
```

Suppose the API returns `exportId`/`snapshotId` and `nextCursor`, and the client simply reads:

```http
GET /exports/{exportId}/pages?cursor={nextCursor}
```

This is an **illustrative protocol design**, not a specific vendor endpoint. The contract must specify:

- When does the export freeze data? Is it consistent across related resources?
- Is `cursor` a position within an immutable set or just an offset over live state?
- How long does the token remain valid, can it survive restarts, and what happens on expiration?
- Does the last page mark completion, total record count, export ID, and checksum?
- How do deletes, updates, permission changes, or rate limits behave?

If an API **lacks snapshots**, accept *eventual consistency* within explicit bounds, run multi-pass reconciliation, or request a consistent export endpoint from the source owner. Filtering by `updatedAt <= now` is trustworthy only if the source defines that field, clock semantics, concurrent updates, versioning, and deletes; client-side timestamp filters do not replicate transactional snapshots.

## 8. From Snapshot to CDC: Handling Changes During Backfill

Snapshots excel at building **initial state**, yet reading them takes time. During backfill, the source keeps changing. To transition seamlessly into streaming without gaps, pair the snapshot with **Change Data Capture (CDC)** or a positioned change log.

```text
Source database
  |                         |
  | state at cut C          | change log in commit order
  v                         v
[Snapshot/backfill C]   [CDC from boundary aligned with C]
  |                         |
  +------------+------------+
               |
       [dedupe + apply changes]
               |
       [canonical current state]
               |
       [normalize -> filter -> group/join -> aggregate]
```

The contract must pick a **snapshot/CDC boundary pair supported by the source system**. Taking a snapshot at time S and starting CDC at an arbitrary later offset loses updates in the gap. Starting CDC before the snapshot introduces overlaps with snapshot rows, requiring merge rules and version/commit-position overwrite protection.

Conceptual implementation flow:

1. Anchor the CDC start position using the database/connector's snapshot mechanism. Never arbitrarily match application wall-clock timestamps against log offsets.
2. Read initial state at the chosen boundary; record `snapshotId` and progress.
3. Capture and buffer changes occurring during backfill in the source's commit order.
4. Apply `INSERT`, `UPDATE`, and **`DELETE/tombstone`** by key and version order, resolving overlaps and duplicates. Deletes are state changes that must be applied, not ignored.
5. Once initial state and buffered changes join seamlessly without gaps, switch to normal CDC consumption; checkpoint source positions and processing state per delivery guarantees.

Example: payment `P1` has `amountCents=1000` in the snapshot, then CDC emits an update to `1500`. If the goal is **current-state totals**, update the contribution from 1000 to 1500 (or recompute)—**do not add 1500** to get 2500. If the goal is an append-only ledger, an "edit" might instead be modeled as an adjustment entry; **source semantics govern aggregation**.

Metrics to track: `source_lag`, CDC/WAL retention window, backfill row count, pending change count, duplicates/conflicts, tombstones applied, and time to catch up. If logs expire before catching up, missing history will not magically appear; restart from a fresh snapshot.

## 9. Append-Only Logs and Distributed Systems: A Cut Is a Position Vector

In a multi-partition log, a read position is typically represented by an **offset vector**, e.g.:

```text
topic payments
  partition-0: [0, 1, 2, 3, ...]  cut=120
  partition-1: [0, 1, 2, 3, ...]  cut=205
  partition-2: [0, 1, 2, 3, ...]  cut=97

cut = {p0:120, p1:205, p2:97}
```

Clarify whether an offset is **last read** or **next to read**. In Kafka, *committed consumer offsets* usually indicate the **next record offset** to process. Hence `cut` above illustrates the idea rather than prescribing API syntax.

Recording an offset vector lets a batch job fix its log slice and read deterministically. Yet snapping offsets across partitions **does not automatically represent an atomic cross-partition business state**. If a producer emits transactions spanning partitions or topics, proper transaction/commit-visibility support is required. Kafka `read_committed` has specific semantics returning only committed transactional records; reports must still define the cross-record scope and guarantees promised.

When multiple shards or databases mutate together, obtaining a true global consistent snapshot requires source support for **distributed snapshots, global transaction timestamps, or consistent cuts**, or an application-level coordination protocol. Snapshotting each shard independently at different times must be labeled accurately as a **per-source snapshot collection**, recording each timestamp and bounded skew—never advertised as a globally atomic snapshot.

## 10. Choosing Snapshots in Batch and Streaming Pipelines

| Task | Reasonable reading approach | When to strengthen guarantees? |
|---|---|---|
| Normalize rows of closed, immutable files | Read via manifest/file version | When joining against mutable reference data |
| Customer revenue report on live writing DB | Read transaction snapshot within DB scope | When spanning multiple DBs/shards or exceeding retention |
| Large initial import followed by live updates | Snapshot/backfill aligned with CDC position | When updates/deletes occur and current state needs zero loss |
| Crawl continuously changing product API | Export/snapshot token if API supports it | When exact counts without page drift are required |
| 5-minute event-time statistics | Stream + windows + watermark/late-data policy | When final outputs must reconcile against historical snapshots |
| Near-real-time analytics tolerating slight staleness | Bounded staleness with explicit `asOf` label | When reports require strict point-in-time cutoffs |

**Event-time windows differ from database snapshots.** A `[10:00, 10:05)` window groups events by occurrence time; watermarks decide when results can be emitted per policy. A DB snapshot determines which committed row versions are visible. A snapshot at 10:06 may still omit an event that occurred at 10:04 yet arrived from a device at 10:07. Therefore, event-time reporting requires both **snapshot/input rules** and **late-event rules**.

In Java, `List.copyOf(source)` creates only a **shallow copy of references** from an existing collection at copy time; it does not freeze mutable element objects, synchronize a concurrently modified list, or snapshot a database. Likewise, a terminal operation on `java.util.stream.Stream` reads from its supplied spliterator; it **does not grant** transaction isolation, CDC checkpoints, or cross-source consistency.

## 11. Reproducibility, Reconciliation, and Read Provenance

Emit a **read manifest / run metadata** alongside outputs, containing at minimum:

| Field | Purpose |
|---|---|
| `runId` / `snapshotId` | Identifies the read run and fixed boundary |
| `sourceSystem` / `sourceVersion` | Identifies the source and schema/version used |
| `snapshotPosition` or `asOf` | Transaction snapshot, table version, manifest, or offset vector |
| `readStartedAt`, `readFinishedAt` | Tracks runtime; **does not substitute for snapshot position** |
| `filters` and `businessZone` | Explains data scope and reporting period |
| `inputRows`, `acceptedRows`, `rejectedRows` | Reconciles row counts per stage |
| `controlTotals` / checksum | Detects missing files, missing pages, or arithmetic drift |
| `referenceVersions` | Versions of mappings, price tables, FX rates, or conversion contracts |
| `checkpoint` and publish status | Recovers from read/write failures without publishing partial results |

For instance, a report logs `snapshotId=batch-20261129-v3`, `inputRows=1800`, `acceptedRows=1780`, `rejectedRows=20`. If the contract routes every input into exactly one branch, assert `1800 = 1780 + 20`. In streaming with replays/at-least-once delivery, agree beforehand whether counters track **processing attempts** or **unique events** before reconciling.

To recompute last month's report, you must retain **source snapshots alongside normalization logic versions and reference data**. Saving only the final report file or job start timestamp cannot prove which inputs produced it.

## 12. Common Mistakes and Mitigations

| Mistake | Consequence | Proper mitigation |
|---|---|---|
| Multiple `SELECT`s under `READ COMMITTED` assumed to share a snapshot | Version skew across pages/tables | Use snapshot-capable isolation or source snapshot API, and verify guarantees |
| Using `OFFSET` while rows insert/delete | Duplicate or skipped rows | Keyset + stable snapshot, or API snapshot cursor |
| Treating `ORDER BY created_at` as unique ordering | Non-deterministic pagination on timestamp ties | Add stable tie-breaker, e.g. `(created_at, id)` |
| Calling `new ArrayList<>(rows)` a database snapshot | Copies only RAM references | Snapshot at the source; synchronize in-RAM copies if concurrent |
| Snapshotting files by listing an active write folder | Missing or partial files | Immutable manifests, completion markers, versions/checksums |
| Continuing API pagination with a fresh token after expiry | Mixes two snapshots | Restart per policy; never blend results silently |
| Snapshot at S, CDC starting after S | Loses changes in the gap | Pair snapshot and commit position via supported APIs |
| Handling only CDC inserts/updates | Deleted rows linger in analytics state | Handle deletes/tombstones and reconcile |
| Fixing partition offsets independently and claiming global atomicity | Slices across multi-partition transactions | Use consistent cut/global protocols or narrow claimed scope |
| Writing to sink without snapshot ID | Hard to distinguish reruns | Store `runId`, version, snapshot position, and idempotent keys |
| Holding read transactions open for hours unmonitored | Version bloat, timeouts | Bound duration; use exports or time travel where supported |

## 13. Verifying Consistency Boundaries

Effective tests must **mutate the source while the reader is running**. Testing solely against static files misses the core failure modes.

| Test | How to trigger | What to prove |
|---|---|---|
| Read two related tables | Reader reads header, writer commits header + detail update, reader reads detail | If snapshot consistency is required, both sides match one version |
| Insert between pages | Reader finishes page 1; writer inserts row; reader reads page 2 | No duplicates or gaps relative to the fixed snapshot |
| Delete/update at page boundary | Writer deletes/updates row near page boundary | Results reflect exact committed source version |
| Identical `created_at` | Multiple rows share timestamp | Ordering and page boundaries deterministic via tie-breaker |
| Interrupted job | Kill after 3/10 files; restart | Resumes or re-reads the exact same snapshot without partial publish |
| Missing manifest file | Manifest file unreadable or checksum mismatch | Fails loudly; never publishes completed report |
| Snapshot + CDC overlap | Updates occur during backfill | Zero lost changes; zero double-counting |
| CDC delete | Snapshot row deleted in log after cutoff | Current state removes row; totals update cleanly |
| Late source data | Older event-time arrives post-cutoff | Handled per late-data policy and reconciled |
| Multi-source skew | Source A cuts before B on cross-source transactions | Not claimed as global atomic snapshot; skew bounds documented |
| Expired retention | Snapshot token/log position purged | Detected and triggers controlled restart |

Beyond correctness, measure **snapshot hold time**, read rate, source write impact, old-version storage growth, retries, CDC lag, backlog, and drift between `readFinishedAt` and `asOf`. If snapshot overhead exceeds limits, change architecture (immutable exports or revised backfill strategy) rather than silently lowering isolation and breaking consistency.

### Self-Check Questions

1. Why can two individually valid `SELECT` queries still produce a broken join when the source updates continuously?
2. Does keyset pagination eliminate all issues from data changing between pages? Why must it be distinguished from a snapshot?
3. In PostgreSQL, what must be maintained so multiple paginated queries read from the same transaction snapshot?
4. A manifest lists filenames, yet files can be overwritten in place. Why is that not a reliable snapshot?
5. If backfill captures state at S while CDC starts after S, what happens to events in the gap?
6. How should current totals be updated when CDC reports an amount modification or record deletion?
7. Why might a vector of offsets across three partitions not represent an atomic state for distributed transactions?
8. Does an event-time window timestamp solve the same problem as a database snapshot?
9. What metadata must be saved so a report can be audited and reproduced months later?

**Design principle:** before reading a changing source, determine **which versions must be observed together**, **what evidence proves the full set was read**, and **how post-cutoff changes attach**. Choose transaction snapshots, table versions, manifests, snapshot tokens, or CDC according to source capabilities and business scope; only then execute filtering, joining, grouping, and aggregation.
