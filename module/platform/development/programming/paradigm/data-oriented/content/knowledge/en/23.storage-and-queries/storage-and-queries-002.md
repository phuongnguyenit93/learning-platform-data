# Row-Oriented vs. Column-Oriented Storage: Access Characteristics

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **row-oriented storage** from **column-oriented storage** by describing where values of the same record and values of the same attribute are placed.
2. Distinguish **logical relational model**, **DBMS physical layout**, **in-RAM data structures**, and **file formats**; avoid equating an SQL table with a specific byte storage layout.
3. Analyze costs of **single-record lookup**, **reading multiple attributes of one record**, **scanning a few columns across many records**, **filtering**, **aggregating**, **updating**, and **bulk inserting**.
4. Explain the relationship between **row store/AoS** and **column store/SoA**, cache locality, CPU prefetching, vectorization, compression, and memory bandwidth.
5. Understand **projection pushdown**, **predicate pushdown**, **partition pruning**, **row-group/segment pruning**, **late materialization**, and the differences between them.
6. Use a bytes/I/O/CPU cost model to evaluate when changing layout helps, and when **indexes, query plans, or algorithms** matter more.
7. Know the trade-offs of **OLTP**, **OLAP**, **MVCC**, point updates, delta stores, compaction, snapshots, and consistency.
8. Write a **Java 17** example having both Row/Column representations behind **one typed API**, querying and testing for equivalent results.
9. Design fair read/query benchmarks without mistaking **fewer fields in SELECT** for proof that the DB actually reads fewer bytes from storage.
10. Propose **row, column, or hybrid** solutions from real access patterns, accounting for concurrent workloads, response time, updates, operational complexity, and data contracts.

---

## 1. Ask Questions with Queries, Not the Slogan "Columnar Is Faster"

Suppose a service stores 10 million orders. Each order has an ID, timestamp, country, status, amount, and extensive metadata.

Two requests appear in the same system:

**Request A — View details of a single order:**

```sql
SELECT id, customer_id, occurred_at,
       country, status, amount_cents, shipping_address
FROM orders
WHERE id = 501234;
```

**Request B — Compute revenue by country:**

```sql
SELECT country, SUM(amount_cents) AS revenue_cents
FROM orders
WHERE status = 'paid'
  AND occurred_at >= :from_time
GROUP BY country;
```

Request A selects **a few records yet many fields**. Request B may need to inspect **very many records yet very few fields**.

Two common data layouts optimize for two different access patterns:

- **Row-oriented**: places values of one record close together. Reading a full order can be convenient.
- **Column-oriented**: places values of the same attribute close together. Scanning `status`, `occurred_at`, `country`, and `amount_cents` can avoid reading unnecessary metadata.

There is no rule that every point lookup on a row store is faster than every column store: **indexes, caches, compression, column counts, selectivity, and execution engines** can flip results. We must state **which query, on which layout, running under which conditions**.

This lesson **"Row-Oriented vs. Column-Oriented Storage: Access Characteristics"** belongs to the **Storage and Queries** chapter of the **DATA_ORIENTED_PROGRAMMING** module. Connections to the module:

- **Data-Oriented Programming (DOP)**: describes data/contracts, processing operations, validation, and explicit ownership; APIs should not force callers to depend on internal layout.
- **Data-Oriented Design (DOD)**: focuses on real access patterns, bytes moved, locality, batching, caches, SIMD, and structural change complexity.
- **System design**: considers transactions, snapshots, indexes, concurrency, hot/cold data, and operational costs—not just a microbenchmark over a `for` loop.

## 2. Same Logical Table, Two Different Physical Layouts

Consider a logical table with four records:

| ID | country | status | amount_cents | customer_name |
|---|---|---|---:|---|
| 101 | VN | paid | 12,500 | An |
| 102 | US | paid | 9,000 | Bo |
| 103 | VN | pending | 7,500 | Chi |
| 104 | VN | paid | 5,000 | Du |

### 2.1. Row-Oriented Storage

A simple mental picture of a record-oriented layout:

```text
[Row 101: ID | VN | paid    | 12500 | An ]
[Row 102: ID | US | paid    |  9000 | Bo ]
[Row 103: ID | VN | pending |  7500 | Chi]
[Row 104: ID | VN | paid    |  5000 | Du ]
```

To fetch **all fields of ID=103**, the system can read one record after locating its position via an index.

To compute `SUM(amount_cents)` by country across **every row**, the system may have to step through rows or pages containing many unused fields—depending on layout, late-fetch techniques, and the engine. Customer/name/address bytes may still reside in the same pages/buffers.

### 2.2. Column-Oriented Storage

A mental picture of a column-oriented layout:

```text
id:             [101 | 102 | 103 | 104]
country:        [ VN | US  | VN  | VN ]
status:         [paid|paid |pend.|paid]
amount_cents:   [12500|9000|7500 |5000]
customer_name:  [ An | Bo  | Chi | Du  ]
```

Statistical scans usually need only columns serving filters/groups/sums. The reader can skip `customer_name` payloads if the format and plan support **column projection**.

Yet to fetch a complete single order, values at the **same logical position** must be reassembled across multiple columns/segments. This can take more operations than reading one row record, especially when columns sit on different pages.

### 2.3. A Record Is a Logical Entity; Slot Is Not ID

In both layouts:

- ID 103 remains the exact same order.
- Physical order can change due to sorting, compaction, or index rebuilds.
- Slot number 2 is not a durable business ID.
- Columns must maintain a consistent **row identity/position mapping**.
- When reading a record across storage parts, the engine must preserve the right **snapshot/version**, never stitching fields from incompatible states.

**Do not expose physical offsets or array slots as public domain IDs** if the system needs sorting, compaction, or backend changes.

## 3. Distinguishing Four Architectural Layers

Saying "columnar storage" without specifying the layer easily leads to flawed comparisons.

| Layer | Row-oriented could mean | Column-oriented could mean |
|---|---|---|
| **Logical data model** | Record with ID and many attributes | Still **the same logical table/relation** |
| **Physical file/storage** | Records on pages, heap/clustered layout | Column segments, grouped chunks/pages |
| **Runtime memory** | `Order[]` holding object/record references | `long[] amounts`, `int[] countryCodes` |
| **API/query** | `findById`, `getOrder` | `scanRevenue`, projected batches |

SQL `SELECT ... FROM orders` does not reveal for certain whether the DBMS stores the table in a row store or column store. Two engines can return the exact same logical result from different layouts.

### 3.1. A Database Row Store Is Not Just a C Struct Array

Row stores typically include:

- Page/tuple headers, transaction metadata, or visibility markers.
- Variable-length fields for `VARCHAR`/`JSON`, null bitmaps, and possibly out-of-row storage for large values.
- Separate indexes to locate rows.
- Free space and page fragmentation.
- MVCC rules, update/delete handling, or redo/undo logs.

Hence, depicting "Row 101 sits as one contiguous byte sequence" is only a **conceptual diagram**; it does not claim every field lives on the same page or every DBMS writes tuples identically.

### 3.2. A Database Column Store Rarely Has One Array per Column

Columnar storage typically organizes data by **segments or row groups**:

```text
Row group 0: rows 0..9999
  country segment
  status segment
  amount segment
  customer segment

Row group 1: rows 10000..19999
  country segment
  status segment
  amount segment
  customer segment
```

Segments can:

- Be compressed independently by encoding/value distribution.
- Carry min/max metadata, null counts, dictionaries, or indexes.
- Be read as **vectorized batches**.
- Be bounded by row group size, page size, compression blocks, and cache.

Do not assume a column is one giant contiguous byte region spanning billions of rows.

### 3.3. AoS and SoA Are Analogies, Not DBMS Definitions

In RAM:

- **Array of Structures (AoS)**: `Order[]` or an array holding record/struct objects.
- **Structure of Arrays (SoA)**: multiple typed arrays aligned by position.

AoS/SoA clarify locality; yet SQL point-lookup and transaction capabilities also depend on indexes, storage engines, and snapshot isolation. **A Java loop over SoA does not prove a database column engine will achieve the same speed.**

## 4. Access Characteristics Summary Table

| Access pattern | Row-oriented tends to favor | Column-oriented tends to favor | What to check |
|---|---|---|---|
| Fetch 1 full row by PK | Often yes | May need to stitch many columns | Index, cache, point lookup latency |
| Update a few fields of 1 row | Often easy to organize | May need delta/update structures | MVCC/WAL, write amplification |
| Insert a small transaction | Often suitable | May need batching/memtable | Write latency, commit/fsync |
| Full table scan, 2/50 columns | May read many unused bytes | Often beneficial | Actual projection pushdown |
| SUM/AVG/COUNT on large data | Can use index or scan | Favorable for scan/vectorization | Selectivity, compression, nulls |
| SELECT many columns of many rows | Can fit well | May need to materialize rows | Column count, layout, and output |
| GROUP BY a few columns | Depends on index and algorithm | Often supports batch/dictionary well | Cardinality, hash aggregate memory |
| Point lookup 1% rows with good index | Often strongly competitive | No automatic advantage | Covering/column index, clustering |
| Large bulk append for analytics | Possible | Favorable for column batch compression | Ingest cost, row groups, compaction |
| Immediate read-after-write | Fits if transaction engine supports | Must inspect delta/visibility | Consistency SLA |
| Many small UPDATE/DELETEs | Often better suited for OLTP | Can increase rewrite/merge cost | MVCC, tombstones, background jobs |

These are **tendencies**, not a fixed ranking. A row store with a suitable covering index can serve narrow aggregations without touching the row heap. A column store with indexes/delta stores can support point updates within its designed envelope.

## 5. First Technique: Cut Bytes You Do Not Need to Read

Suppose a table has:

- \(N=10,000,000\) rows.
- \(C=20\) columns.
- Each value has an assumed average payload \(b=8\) bytes, ignoring length variance.
- The query needs only \(k=3\) columns.

**Payload under a simplified calculation:**

\[
B_{\mathrm{all}}=N\cdot C\cdot b
=10^7\cdot20\cdot8
=1{,}600{,}000{,}000\text{ bytes}.
\]

\[
B_{\mathrm{selected}}=N\cdot k\cdot b
=10^7\cdot3\cdot8
=240{,}000{,}000\text{ bytes}.
\]

The ratio \(B_{\mathrm{selected}}/B_{\mathrm{all}}=15\%\). In this ideal model, reading three columns takes **roughly 85% less payload** than reading all 20 columns.

**Do not conclude** "column store queries are 6.67x faster": total time also includes:

- Indexes, row-group metadata, and scan setup.
- Compression/decompression, null bitmaps, dictionaries, and column encodings.
- Bytes of additional columns needed for predicates/authorization.
- Cache hits, storage/network I/O, and parallelism.
- CPU for filtering/aggregation, branching, and vectorized execution.
- Output materialization and serialization cost.
- Real row-store layouts with out-of-row values, covering indexes, or late fetching.

These numbers are a **payload exercise**, not a benchmark measured on a DBMS.

### 5.1. SQL Projection

```sql
-- Needs only columns used for filtering and summing.
SELECT country, SUM(amount_cents) AS total_cents
FROM orders
WHERE status = 'paid'
GROUP BY country;
```

Even though output has only `country` and `total_cents`, the engine also needs **status** to filter unless an equivalent index/metadata satisfies it. Thus the column set used by the query is:

\[
\{\text{country},\text{amount\_cents},\text{status}\}.
\]

Do not count projection purely by columns after `SELECT`; include columns used in `WHERE`, `JOIN`, `GROUP BY`, `ORDER BY`, and access-control predicates.

### 5.2. Distinguish Logical Row Count from Physical Bytes

On a row store, very large fields may live out-of-page or compressed, while hot fields may live in an index. Selecting fewer columns **does not automatically** force the engine to read every byte of every field in the table. On a column store, the query may still read row IDs/positions, validity bitmaps, or metadata.

To confirm actual bytes, inspect query plans, I/O/CPU instrumentation, and cache hits on the target DBMS.

## 6. CPU Cache and Locality: Why Does SoA Often Favor Narrow Scans?

Suppose we want to sum all `amount_cents`.

### 6.1. Loop Over AoS Objects

```java
long sum = 0L;
for (Order order : orders) {
    sum = Math.addExact(sum, order.amountCents());
}
```

If `orders` is `Order[]`, array elements hold **references** to record objects (barring special internal runtime optimizations). The CPU must dereference each element; objects may scatter across the heap.

### 6.2. Loop Over a Primitive Column

```java
long sum = 0L;
for (long amount : amountCentsColumn) {
    sum = Math.addExact(sum, amount);
}
```

`long[]` stores primitive values at contiguous indexes, which typically favors:

- Spatial locality: one cache line brings multiple needed values.
- Hardware prefetching on sequential reads.
- Less pointer chasing.
- Batch processing and some auto-vectorization opportunities when semantics permit.
- Avoiding DTO construction per element in an internal aggregate.

Never claim `Math.addExact` definitely vectorizes: overflow checks, associativity, aliasing, and compiler optimizations can limit SIMD. If the contract demands overflow detection or deterministic summation order, never relax arithmetic just so the compiler emits vector instructions.

### 6.3. Reading Many Fields of One Row Tells a Different Story

Displaying a single order typically requires `id`, `customer`, `status`, `amount`, and `shippingAddress` together. A row representation can fetch adjacent fields together; a column representation may have to seek multiple segments/offsets and reconstruct a Row/DTO.

**Same data, two access patterns**:

```text
Point lookup:
    Row layout:       [ID | status | amount | customer | ...]
                        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    Column layout:    id[i], status[i], amount[i], customer[i], ...

Scan narrow columns:
    Row layout:       row1[... amount ...], row2[... amount ...], ...
    Column layout:    amounts[0..N)
```

Actual performance depends on compression, caches, and indexes; the diagram highlights **unnecessary data movement costs**.

## 7. Compression: Grouping Similar Values Creates Opportunities

Column-oriented layouts can improve compression ratios when values within a column share narrow domains and similar distributions.

### 7.1. Dictionary Encoding

A `status` column contains many repeats:

```text
paid, paid, pending, paid, cancelled, paid, ...
```

Instead of repeating whole strings:

```text
dictionary: 0 -> paid
            1 -> pending
            2 -> cancelled
codes:      0, 0, 1, 0, 2, 0, ...
```

Some filters can compare codes without decoding Strings per row, **provided the engine preserves dictionary mappings and semantics**.

### 7.2. Run-Length Encoding (RLE)

If data is sorted by time/country, long runs of `country=VN` may appear:

```text
VN, VN, VN, VN, VN, US, US, US, ...
=> (VN,5), (US,3), ...
```

RLE helps when runs are long; if values alternate constantly, RLE may not help.

### 7.3. Delta Encoding and Bit Packing

An ascending timestamp column can store differences between adjacent values. A column holding IDs/values in a small range can use bit packing.

Savings depend on **value distributions, sort order, codecs, and block sizes**; there is no guarantee "every column compresses well."

### 7.4. Compression Cuts I/O at a CPU Cost

Reading 100 MB compressed instead of 800 MB raw can lower I/O. Yet the engine must decompress/scan, spending CPU and possibly temporary buffers. For already CPU-bound workloads, an overly heavy codec can raise total runtime.

**Evaluate end-to-end cost:** bytes read from storage/network, decompression CPU, peak memory, and output serialization cost. Hot in-RAM data carries different trade-offs than cold data on object storage.

## 8. Row Groups, Segments, Zone Maps, and Skipping Data

A column store may store metadata per row group or segment, such as minimum/maximum values of a column.

Suppose three row groups are roughly ordered by `occurred_day`:

| Row group | Min day | Max day | Row count |
|---|---|---|---:|
| G0 | 2026-01-01 | 2026-01-05 | 10,000 |
| G1 | 2026-01-06 | 2026-01-10 | 10,000 |
| G2 | 2026-01-11 | 2026-01-15 | 10,000 |

Query:

```sql
SELECT SUM(amount_cents)
FROM orders
WHERE occurred_day >= DATE '2026-01-12';
```

If metadata is reliable and column/date semantics align:

- G0: max date before Jan 12 → skip.
- G1: max date before Jan 12 → skip.
- G2: may contain dates from Jan 12 onward → must read/check.

This is **segment/row-group pruning**. It can reduce I/O bytes without decoding individual values. However, if dates are randomly mixed across every group, min/max bounds become wide and pruning effectiveness drops.

### 8.1. Do Not Assume Min/Max Is Always Enough

Check:

- Nulls and special values/NaN under column semantics.
- Timezone, collation, case normalization, and data types.
- Missing, stale, or untrusted metadata.
- Predicates wrapping columns in transformations that prevent direct statistics usage.
- Schema or encoding variations.
- Uncompacted data/deltas not yet merged into main segments.

**Pruning is a semantics-preserving optimization**, never a license to skip rows that might satisfy the condition.

### 8.2. Four Techniques with Similar Names

| Technique | What is skipped/pushed down? | Example |
|---|---|---|
| **Projection pushdown** | Avoid reading unneeded columns | Read only `status` and `amount` |
| **Predicate pushdown** | Evaluate filters at reader/storage layer | `status='paid'` during scan |
| **Partition pruning** | Avoid opening irrelevant partitions | Only `2026-01` partition |
| **Row-group pruning** | Skip segments via metadata | Max `occurred_day` before cutoff |

Predicate pushdown may still **read data** to evaluate each row. Row-group pruning can skip an **entire block** without decoding individual values. Projection pushdown picks **columns**, not automatically **rows**.

## 9. Selectivity and Indexes Can Matter More Than Layout

**Selectivity** is roughly the fraction of rows matching a predicate out of total rows.

- `WHERE id = 501234` is usually highly selective when `id` is unique.
- `WHERE status = 'paid'` may match most of the table.
- `WHERE country='VN' AND amount>...` depends on data distribution.

### 9.1. When Only a Few Rows Are Needed: Index Lookup

A row store with an index on `id` locates the row quickly instead of scanning millions of rows. A column store can also build indexes or use specialized metadata. This situation depends on the **index access path**, not the row/column label alone.

### 9.2. Covering Indexes on a Row Store

An index can hold enough columns to serve a read operation:

```sql
-- General idea; INCLUDE syntax and index structure
-- depend on the DBMS in use.
CREATE INDEX idx_orders_status_country
  ON orders(status, country)
  INCLUDE (amount_cents);
```

If the DBMS supports it and the optimizer picks that path, a query filtering `status`, grouping `country`, and computing `SUM(amount_cents)` can be served **partially or wholly from the index** without loading the full row heap. However, visibility/MVCC rules may still require heap fetches on certain DBMSs or page states.

**Do not assume "row stores always read the whole row"** when covering indexes, projections, or out-of-row storage exist.

### 9.3. Indexes Have a Price Too

- Extra RAM/disk allocation.
- Maintenance on inserts, updates, or deletes.
- Higher write amplification.
- Potential lock/latch contention or slower ingest.
- More choices for the optimizer; stale statistics can lead to bad plans.
- Key ordering helps some queries, not all.

Design indexes around **actual query frequency and selectivity**, not every column combination.

### 9.4. EXPLAIN Is Not a Single Universal Language Across DBMSs

Many engines offer `EXPLAIN` or query profiles/plans, yet:

- Operator names and cost units differ.
- Some statistics are estimates, not measured timings.
- `EXPLAIN ANALYZE` can actually execute the query and trigger side effects if misused on writes.
- Warm/cold caches, parallelism, and concurrency alter results.
- The same plan can take different times as data changes.

When comparing row/column setups, record **bytes read, rows scanned/returned, selectivity, operator times, buffers, CPU/GC, and latency under real load**.

## 10. Late Materialization: Assemble Rows Only When Truly Needed

A columnar query can operate on **row positions or selection vectors** first, assembling full objects/records only after knowing which rows pass filters.

```text
country codes: [VN, US, VN, VN, US, ...]
status codes:  [paid,paid,pending,paid,paid, ...]
amounts:       [12500,9000,7500,5000,8000, ...]

Step 1: evaluate predicates on country/status columns
        -> selected positions [0, 3, ...]

Step 2: read amounts at selected positions
        -> SUM or assemble output rows if needed.

Never build full Row objects for every position.
```

This is **late materialization**: deferring stitching column values into full records until needed. It differs from "lazy-loading an entire file" and is typically an engine strategy rather than an API controlled directly by the application.

### 10.1. When Does Reading Amounts After Filtering Pay Off?

If a predicate selects 0.01% of rows, reading `amount` at only those positions avoids decoding unused values. Yet if selected positions are heavily scattered, random gathers can hurt **cache/I/O compared to scanning the whole column sequentially**.

If a predicate selects 80% of rows, many engines scan the entire column in a vectorized pass and apply a mask rather than doing random positional lookups.

Thus read/decode ordering depends on **cardinality, locality, and format layout**.

### 10.2. Bitmaps and Selection Vectors

Two common representations for rows passing a condition:

- **Selection vector**: list of matching row indexes, e.g., `[0,3,9,20]`.
- **Bitmap**: one on/off bit per position, convenient for AND/OR combinations and block scans.

Neither is universally superior. With 4 matching rows out of 1 million, an index list is smaller than a bitmap. With multiple predicates and dense matches, a bitmap can be convenient.

### 10.3. Dictionary-Coded Predicates

If `country` is dictionary-encoded, filtering `country='VN'` can compare small integer codes. However, the code for VN must be interpreted against **the right dictionary** for that segment; different row groups can have different code mappings.

**Never merge codes from different dictionaries and treat them as the same semantic value.**

## 11. Updates, Inserts, and Deletes: Costs Do Not Stop at Reads

### 11.1. Why Do Row Stores Usually Suit OLTP?

An OLTP transaction typically:

1. Finds one row via PK/secondary index.
2. Reads a group of attributes from that row.
3. Checks business conditions.
4. Updates several fields.
5. Writes logs/commits and responds quickly.

When fields of a row live close together and indexes support point lookups, many transaction patterns take fewer accesses than modifying scattered column segments.

Still, do not assume a row store merely "writes 8 bytes in place": MVCC, WAL/redo logs, index maintenance, page splits, and transaction visibility can make actual costs much larger.

### 11.2. Why Do Column Stores Usually Suit OLAP?

OLAP workloads typically:

- Read many rows.
- Select relatively few columns.
- Filter/group/aggregate in batches.
- Rarely update a single row immediately after each query.
- Benefit from column compression, zone maps, vectorization, and parallel scans.

In return, **point updates** can demand extra architectural machinery:

- A delta store or write buffer absorbing fast updates.
- Delete bitmaps/tombstones marking replaced/deleted records.
- Background merges/compaction folding deltas into main segments.
- MVCC/snapshots ensuring readers combine base+delta at consistent versions.
- Indexes/catalogs locating which segment holds a row.

Never say "column stores cannot UPDATE": many systems support updates, yet cost/latency depend on design and workload.

### 11.3. Write Amplification and Compaction

Modifying one value inside a compressed column page rarely allows overwriting 8 bytes in place. The engine may write a delta, recompress a block, or write a new segment. Actual bytes written can exceed the logical payload changed.

One way to express it:

\[
\mathrm{write\ amplification}
=\frac{\text{actual bytes written to storage}}
{\text{logical payload bytes modified}}.
\]

Numbers depend on logs, checkpoints, compaction, indexes, and measurement methods. **Do not assume write amplification of every column store is always higher than every row store.**

### 11.4. MVCC and Consistent Snapshots Across Columns

Consider a transaction updating an order:

```text
Before commit:
  status = pending
  amount = 12500

After commit:
  status = paid
  amount = 12500
```

When the engine stores `status` and `amount` in two separate segments, a reader must never observe a mix of fields from incompatible transactions/versions under the isolation contract.

The storage engine must use transaction IDs, version chains, visibility masks, delta reconciliation, or equivalent techniques to read a consistent snapshot.

**DOP connects here:** immutability and explicit versions are not just pretty API design; they are essential so queries reflect a **valid state** even when a representation splits across multiple columns.

### 11.5. Batch Updates and Ownership

For in-RAM SoA, updating an entity may require updating:

```text
ids[i]
amounts[i]
status[i]
timestamps[i]
indexes/bitmaps...
```

Do not let multiple workers mutate these columns freely while readers run without a protocol. Use single ownership, locks, immutable snapshots, deferred commands, or versioned publication as appropriate.

Lessons on **ECS**, **batch processing**, **mark-and-sweep**, and **concurrency** in this module converge on one rule: **ownership and publication timing matter as much as byte layout**.

## 12. Hybrid Storage: Never Force Every System to Pick One Side

In practice, many systems combine row and column layouts differently:

- **Row store for transactions** plus a **columnar replica for reporting**.
- **Row-oriented write buffer** absorbing new data, periodically converted into column segments.
- **Columnar indexes** over hot columns alongside a row table.
- **Row groups with columns inside** (partitioned attribute/column arrangement).
- **MVCC base + delta** for both efficient scans and continuous updates.
- **Dedicated projections/caches** for repeated queries.
- **HTAP** (hybrid transactional/analytical processing) combining transactional and analytical workloads via specialized mechanisms.

Do not think in terms of only "row DB A" or "column DB B"; each DBMS differs in features, maturity, query limits, and semantics.

### 12.1. Are CQRS and Read Models Always Column Stores?

**Command–Query Responsibility Segregation (CQRS)** separates the write model from the read model. It **does not require** one side to be row-based and the other column-based.

Example:

```text
Transactional source of truth (row / indexed)
         |
         | CDC / event stream / batch replication
         v
Analytical read model (columnar)
         |
         v
Aggregation APIs / dashboards
```

Potential benefits:

- Transaction path serves small updates with suitable latency.
- Query path stores columns/compression/indexes tailored to read patterns.
- Storage layouts can differ without forcing the domain model to change.

Key trade-offs:

- Synchronization lag between the two models.
- Consistency: dashboards may read an older snapshot than the transactional DB.
- Retries, duplicate change events, and idempotency.
- Rebuilds/backfills and schema versioning.
- Dual storage cost, operations, and lag monitoring.

Never serve results from an analytical replica as instant transactional truth when the **business contract** demands read-after-write or serializable consistency the replica cannot provide.

### 12.2. Small Systems May Need Only a Row Store and Indexes

If a table has only 50,000 rows, reports run hourly, and transactional point updates run continuously, a row store + covering indexes/materialized summaries can be plenty.

Do not add data pipelines and columnar warehouses just to chase trends. Weigh build, sync, failure-handling, and operational team costs first.

### 12.3. Large Analytical Systems May Not Need a Row Model

If data is mostly appended into object storage, point updates are rare, and daily jobs run many group/sum queries over a few columns across billions of rows, a columnar file/table format can fit best from day one.

Even then, ensure schemas, partitioning, delete/update semantics, compaction, data governance, and result verification.

## 13. Choosing Representations from Measured Access Patterns

Do not ask "is row or column faster?" in the abstract. Measure **workload weights**:

\[
W=\{(q_i,\, f_i,\, C_i,\, S_i,\, L_i)\}_{i=1}^{m},
\]

where:

- \(q_i\): query or operation kind.
- \(f_i\): execution frequency.
- \(C_i\): number of columns read/written.
- \(S_i\): selectivity and involved row count.
- \(L_i\): latency/consistency requirements.

Two systems with the same \(N\) and schema yet different \(W\) can choose different storage layouts.

### 13.1. Three Contrasting Workloads

**A — Order Lookup and Status Update API**

```text
90% point lookups by ID, returning 12/15 fields
 8% transactional single-order updates
 2% daily total reports
Strict read-after-write required, tight p95.
```

Reasonable starting point: **row-oriented transactional store** with indexes plus a summary/report projection if reporting gets heavy.

**B — Daily Analytics**

```text
80% full/large scans of only 3/60 columns
15% GROUP BY country, channel
 5% exporting several thousand rows
Batch appends, ingest lag tolerated.
```

Candidate worth evaluating: **column-oriented analytical store**, partitioning/row groups, predicate pushdown, and compression.

**C — Service Handling Both Heavy Writes and Live Reporting**

```text
Continuous order writes, immediate detail queries needed.
Dashboards scan massive data every minute.
Transaction latency must not degrade.
```

Candidate: **row source of truth + columnar read model**, or a proven hybrid engine; define replica lag, versioning, and fallbacks.

### 13.2. "Hot" and "Cold" Data Need Not Share One Layout

A record has 50 fields, yet hot paths read only 5 numeric fields.

You can separate:

```text
Hot:
  row identity, timestamp, amount, status, country

Cold:
  notes, address, metadata JSON, diagnostics
```

At the domain API, callers still receive typed `OrderView` or stable query results. In storage, hot scan paths do not have to read cold data.

**DOP preserves the contract; DOD decides the layout near the computation.**

## 14. Java 17 Example: One Typed API, Two Representations

The purpose of this example is to **prove result equivalence**, not claim one backend is definitively faster. We store an immutable order table in RAM with:

- `id`: positive, unique integer.
- `countryCode`: small integer code (`VN=1`, `US=2`).
- `amountCents`: non-negative cents stored in `long`.
- `paid`: boolean.
- `occurredAtMillis`: non-negative epoch milliseconds timestamp.

Two query operations:

1. `summarize(Query)`: scans by country, paid condition, and minimum timestamp; returns matching row count and total cents.
2. `findById(int)`: looks up one row and returns `Optional<Order>`.

Two implementations:

- `RowStore` holds `Order[]`; each element is a Java record.
- `ColumnStore` holds `int[]`, `long[]`, and `byte[]` aligned at the same slot.

Both use `Map<Integer,Integer>` to support point lookup in the demo. That does not claim real databases use this exact index.

### 14.1. Typed Contract and Validation

Code in Sections 14.1–14.4 belongs to **one file** named `RowColumnAccessDemo.java`. The snippets concatenate in order inside the public class, closing the class only in Section 14.4.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

public final class RowColumnAccessDemo {
    private RowColumnAccessDemo() {}

    public static final int VN = 1;
    public static final int US = 2;

    private static void requireCountry(int code) {
        if (code != VN && code != US) {
            throw new IllegalArgumentException(
                "Unsupported country code: " + code
            );
        }
    }

    public record Order(
        int id,
        int countryCode,
        long amountCents,
        boolean paid,
        long occurredAtMillis
    ) {
        public Order {
            if (id <= 0) {
                throw new IllegalArgumentException("ID must be positive");
            }
            requireCountry(countryCode);
            if (amountCents < 0 || occurredAtMillis < 0) {
                throw new IllegalArgumentException(
                    "Amount and timestamp must be non-negative"
                );
            }
        }
    }

    public record Query(
        int countryCode,
        boolean paidOnly,
        long fromMillisInclusive
    ) {
        public Query {
            requireCountry(countryCode);
            if (fromMillisInclusive < 0) {
                throw new IllegalArgumentException(
                    "fromMillisInclusive must be non-negative"
                );
            }
        }
    }

    public record Summary(
        long selectedCount,
        long totalCents
    ) {}

    public interface Store {
        Summary summarize(Query query);
        Optional<Order> findById(int id);
        int size();
    }

    private static List<Order> checkedInput(List<Order> input) {
        Objects.requireNonNull(input, "input");

        // Snapshot references; Order is a record containing only
        // primitives so each Order payload is immutable.
        List<Order> copy = List.copyOf(input);

        Set<Integer> ids = new HashSet<>();
        for (Order order : copy) {
            if (!ids.add(order.id())) {
                throw new IllegalArgumentException(
                    "Duplicate ID: " + order.id()
                );
            }
        }

        return copy;
    }

    private static boolean matches(
        Order order,
        Query query
    ) {
        return order.countryCode() == query.countryCode()
            && (!query.paidOnly() || order.paid())
            && order.occurredAtMillis()
                >= query.fromMillisInclusive();
    }
```

**Immutability:** `Order` is a record containing only primitives, with no mutable arrays/maps. `List.copyOf` freezes membership/references after copying, provided callers do not mutate the source list during copying. If `Order` later holds mutable objects, `List.copyOf` is not enough for a deep snapshot.

**Query contract:** `paidOnly=false` means **do not filter by paid**; `true` means select only paid orders. Never equate `false` with "unpaid only."

### 14.2. RowStore: Object Records per Row

```java
    private static final class RowStore implements Store {
        private final Order[] rows;
        private final Map<Integer, Integer> indexById;

        RowStore(List<Order> input) {
            List<Order> checked = checkedInput(input);

            rows = checked.toArray(Order[]::new);
            Map<Integer, Integer> indexes = new HashMap<>();

            for (int i = 0; i < rows.length; i++) {
                indexes.put(rows[i].id(), i);
            }

            indexById = Map.copyOf(indexes);
        }

        @Override
        public Summary summarize(Query query) {
            Objects.requireNonNull(query, "query");
            long count = 0;
            long total = 0;

            for (Order row : rows) {
                if (!matches(row, query)) continue;

                count = Math.addExact(count, 1L);
                total = Math.addExact(
                    total,
                    row.amountCents()
                );
            }

            return new Summary(count, total);
        }

        @Override
        public Optional<Order> findById(int id) {
            Integer position = indexById.get(id);
            return position == null
                ? Optional.empty()
                : Optional.of(rows[position]);
        }

        @Override
        public int size() {
            return rows.length;
        }
    }
```

`RowStore` does not expose `Order[]`; callers see only typed `Store`. On point lookup, the map gives the slot and we return the existing immutable record.

### 14.3. ColumnStore: One Primitive Array per Field

```java
    private static final class ColumnStore implements Store {
        private final int[] ids;
        private final int[] countryCodes;
        private final long[] amountsCents;
        private final byte[] paidFlags;
        private final long[] occurredAtMillis;
        private final Map<Integer, Integer> indexById;

        ColumnStore(List<Order> input) {
            List<Order> checked = checkedInput(input);
            int n = checked.size();

            ids = new int[n];
            countryCodes = new int[n];
            amountsCents = new long[n];
            paidFlags = new byte[n];
            occurredAtMillis = new long[n];

            Map<Integer, Integer> indexes = new HashMap<>();
            for (int i = 0; i < n; i++) {
                Order order = checked.get(i);

                ids[i] = order.id();
                countryCodes[i] = order.countryCode();
                amountsCents[i] = order.amountCents();
                paidFlags[i] = (byte) (order.paid() ? 1 : 0);
                occurredAtMillis[i] =
                    order.occurredAtMillis();

                indexes.put(order.id(), i);
            }

            indexById = Map.copyOf(indexes);
        }

        @Override
        public Summary summarize(Query query) {
            Objects.requireNonNull(query, "query");
            long count = 0;
            long total = 0;

            // Hot scan: does not allocate Order per slot.
            for (int i = 0; i < ids.length; i++) {
                if (countryCodes[i] != query.countryCode()) {
                    continue;
                }
                if (query.paidOnly() && paidFlags[i] == 0) {
                    continue;
                }
                if (occurredAtMillis[i]
                        < query.fromMillisInclusive()) {
                    continue;
                }

                count = Math.addExact(count, 1L);
                total = Math.addExact(
                    total,
                    amountsCents[i]
                );
            }

            return new Summary(count, total);
        }

        @Override
        public Optional<Order> findById(int id) {
            Integer position = indexById.get(id);
            if (position == null) {
                return Optional.empty();
            }

            // Point lookup assembles columns at the same slot.
            int i = position;
            return Optional.of(new Order(
                ids[i],
                countryCodes[i],
                amountsCents[i],
                paidFlags[i] != 0,
                occurredAtMillis[i]
            ));
        }

        @Override
        public int size() {
            return ids.length;
        }
    }
```

**Crucial invariants:**

\[
|ids|
=|countryCodes|
=|amountsCents|
=|paidFlags|
=|occurredAtMillis|.
\]

For every valid slot `i`:

\[
indexById.get(ids[i])=i.
\]

If deletes/sorting/swap-remove are added later, all columns and indexes must update under the same transaction/owner. The demo is read-only after construction, so there are no update races across arrays.

### 14.4. Shared Interface and Contract Checks

```java
    public static Store rows(List<Order> source) {
        return new RowStore(source);
    }

    public static Store columns(List<Order> source) {
        return new ColumnStore(source);
    }

    private static void require(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<Order> source = List.of(
            new Order(10, VN, 12_500, true, 100),
            new Order(11, US, 9_000, true, 110),
            new Order(12, VN, 7_500, false, 120),
            new Order(13, VN, 7_500, true, 130),
            new Order(14, VN, 2_000, true, 50)
        );

        Store rowStore = rows(source);
        Store columnStore = columns(source);

        Query q = new Query(VN, true, 90);

        Summary a = rowStore.summarize(q);
        Summary b = columnStore.summarize(q);

        require(a.equals(b),
            "Row and Column returned different results");
        require(a.selectedCount() == 2,
            "Must select exactly two orders");
        require(a.totalCents() == 20_000,
            "Total must equal 20,000 cents");

        require(rowStore.size() == columnStore.size(),
            "Row counts must match");

        for (Order order : source) {
            require(
                rowStore.findById(order.id()).equals(
                    columnStore.findById(order.id())
                ),
                "Lookup differed at ID " + order.id()
            );
        }

        require(
            rowStore.findById(999).isEmpty()
                && columnStore.findById(999).isEmpty(),
            "Missing ID must return Optional.empty"
        );

        Store emptyRows = rows(List.of());
        Store emptyColumns = columns(List.of());
        require(
            emptyRows.summarize(q).equals(new Summary(0, 0))
                && emptyColumns.summarize(q)
                    .equals(new Summary(0, 0)),
            "Query on empty store must return 0"
        );

        System.out.println(
            "Row/Column contract: PASS " + a
        );
    }
}
```

The example requires Java 17+ because of `record` and `List.copyOf`. Put the four snippets in `RowColumnAccessDemo.java` in exact order; learners can then try:

```bash
javac --release 17 RowColumnAccessDemo.java
java RowColumnAccessDemo
```

This lesson **does not claim to have run `javac` or benchmarks** locally: the snippets illustrate structure and serve as a foundation for self-testing.

### 14.5. Characteristics Visible in Code

| Property | RowStore | ColumnStore |
|---|---|---|
| Hot scan | Iterates `Order` records | Iterates primitive columns |
| Point lookup | Returns existing `Order` record | Constructs `Order` from 5 columns |
| Each field in RAM | Fields inside object | Separate arrays, aligned by slot |
| ID index | `Map<Integer,Integer>` | Same |
| Data after construction | No mutation via API | No mutation via API |
| Query contract | Typed `Summary` | Identical |
| SIMD guarantee | **Not guaranteed** | **Not guaranteed** |
| Thread safety | Safe if immutable after build/safe publish | Same, with safe publication |

**Note:** the Java Memory Model requires **safe publication** of the store after construction when shared across threads. Both implementations use `final` fields and never mutate contents after construction, yet callers should still publish objects properly in Java; do not treat `final` as license to ignore all concurrency rules.

### 14.6. Same Result Does Not Mean Same Cost

- For `summarize`, `ColumnStore` reads numeric columns sequentially and avoids allocating `Order` per iteration.
- For `findById`, `ColumnStore` must allocate a new `Order`; `RowStore` returns a reference to an existing immutable record.
- `ColumnStore` spends time building columns and arrays; `RowStore` builds `Order[]` from the existing source.
- If the caller already holds `List<Order>`, the cost of converting to `ColumnStore` may **not be amortized** for a single query.
- If the original source is **already columnar** from a file/DB, reverse conversion can be avoided; benchmarks must reflect the real pipeline.

This is an **in-memory** demo; it does not simulate transaction logs, page caches, compression, file I/O, or a DBMS query optimizer.

## 15. Equivalence Testing and Commonly Missed Edge Cases

A 5-record sample does not prove two backends are equivalent in all situations. Also test:

### 15.1. Edge Cases

| Case | Expectation |
|---|---|
| N=0 | `Summary(0,0)`, empty lookup |
| N=1, matches | Count 1, sum equals amount |
| N=1, no match | Count 0, sum 0 |
| Two rows with same ID | Reject at construction |
| Unknown ID | `Optional.empty()` |
| amount = 0 | Valid; matching row still increments count |
| Invalid country code | Reject in constructor |
| `fromMillisInclusive` equals timestamp | Row must be selected (because of `>=`) |
| `paidOnly=false` | Includes both paid and unpaid if other conditions match |
| amount < 0 | Reject per demo contract |
| `long` sum overflow | `Math.addExact` throws |
| Input contains null | `List.copyOf` rejects |
| Source list mutated after copy | Store remains unchanged |
| Source mutated **during copy** | Caller must synchronize; do not assume safe |
| Reversed input order | Sum stays exact; `findById` unaffected |
| Multiple concurrent readers on published store | No internal writers; requires safe publication |

### 15.2. Differential Testing

A general test can:

1. Generate many valid `Order`s with unique IDs.
2. Load the same source into `RowStore` and `ColumnStore`.
3. Generate many valid `Query` instances.
4. Compare `Summary` across both implementations.
5. Compare `findById` for present and absent IDs.
6. Verify both implementations reject invalid inputs under the same policy.

Across 10,000 random queries, differential testing can catch index-mapping bugs or boundary errors. Yet it cannot prove **both are right** if both share a bug; add a **simple reference function and hand-checked cases**.

### 15.3. Never Use Runtime Speed as Proof of Correctness

An implementation that drops the last few rows looks "faster" because it does less work. Benchmarks are meaningful only when:

- Examined/selected row counts are verified.
- Monetary totals use proper units.
- Duplicate IDs and overflows are handled identically.
- Null/missing/invalid inputs fail consistently.
- Snapshots/versions and ordering (if any) obey the contract.

## 16. Query Plans: From SQL to Physical Access Paths

Given the query:

```sql
SELECT SUM(amount_cents) AS total_cents
FROM orders
WHERE country = 'VN'
  AND status = 'paid'
  AND occurred_at >= :cutoff;
```

An engine may pick various paths depending on the DBMS and statistics:

### 16.1. Row Table Scan

```text
Scan row pages
  -> read country/status/time
  -> if matched, read amount
  -> accumulate SUM
```

The bottleneck can be reading many pages filled with unneeded metadata, especially on large data using few fields. Yet if the entire table sits in cache or the query is very selective, outcomes differ.

### 16.2. Index Scan Then Fetch Row

```text
Index on (country,status,occurred_at)
  -> locate candidate keys / row locations
  -> fetch matching rows to get amount
  -> SUM
```

If only a few rows match, this path can be very efficient. If very many rows match across scattered pages, random I/O can cost more than a sequential scan.

### 16.3. Covering Index Scan

If the index also includes `amount_cents`:

```text
Covering index entries
  -> evaluate predicates
  -> aggregate amount
  -> can avoid many heap fetches
```

It **may** skip fetching base rows for columns; however, visibility checks and specific engine semantics may still require touching base rows/pages.

### 16.4. Column Scan with Projection

```text
Read country, status, occurred_at columns
  -> selection bitmap/vector
Read amount_cents for selected positions
  -> vectorized SUM
```

The engine reads only needed columns, leveraging compression and late materialization. Yet at moderate/high selectivity, random gathers on `amount` can be expensive; the engine may scan the whole `amount` column or pick another plan.

### 16.5. Column Scan with Pruning

If data is partitioned by month and carries min/max metadata on `occurred_at`:

```text
Prune partitions and row groups
  -> scan only selected column chunks
  -> aggregate
```

Verify that pruning actually happens via query plans/profiles instead of inferring it merely from having a timestamp column.

### 16.6. No Plan Is Universally Optimal

Data changes cause the optimizer to shift plans:

- After ingest, the paid/VN ratio shifts.
- An index becomes less selective.
- Row groups are not yet sorted/compacted.
- Statistics go stale.
- Cache is evicted by other workloads.
- A query adds a column not covered by the index.
- Higher concurrency creates I/O/CPU contention.

Therefore profile and measure on **the actual workload**, rather than arguing from one example.

## 17. Memory, GC, and Locality: Bounded Estimates

### 17.1. Payload Estimate for ColumnStore in the Demo

Each row stores primitive columns:

- `int id`: 4 payload bytes.
- `int countryCode`: 4 bytes.
- `long amountCents`: 8 bytes.
- `byte paidFlag`: 1 byte.
- `long occurredAtMillis`: 8 bytes.

Total payload:

\[
4+4+8+1+8=25\text{ bytes/row}.
\]

For \(N=1,000,000\), column payload is about **25 decimal MB**.

**This is not total heap/RSS**: array headers/alignment, the `Map` index, boxed `Integer` keys/values, retained source data, JVM metadata, GC, fragmentation, and result objects also add memory.

### 17.2. Estimating RowStore Is More Complex

`Order[]` holds references to record objects. Total RAM depends on:

- JVM/HotSpot version, object headers, alignment, and compressed references.
- `Order` record layout and JIT optimizations.
- Whether source `List<Order>` stays alive.
- `Map<Integer,Integer>` and boxing.
- Escape analysis, GC, and heap overhead.

Never claim a Java record always sits on the stack or an object array packs records contiguously like C structs.

### 17.3. Cache Lines and False Sharing

Sequential reads over `long[]` usually have good locality. Yet multiple workers writing interleaved slots within the same cache line can cause **false sharing**, even when each worker uses distinct indexes.

For parallel processing, consider contiguous range partitioning, ownership, and thread-local results. Parallelizing an already memory-bandwidth-bound column scan may help little once multiple cores saturate DRAM.

### 17.4. Huge Columns Still Cost Memory

A `String` column holding long strings is still an array of object references to `String` objects; it does not magically become a dictionary-encoded binary segment just by living in a separate array.

To achieve analytical-DB compression/vectorization, **true encodings** (dictionaries, bit packing, validity bitmaps, blocks/pages) are needed, not just splitting fields into `String[]`.

## 18. Vectorized Reads, Batch Processing, and SIMD

Column-oriented layouts often fit **vectorized execution** because an operator can process batches of identically typed values.

Conceptual example:

```text
Input batch: 4096 row positions

countryCodes[0..4095]   -> compare with code VN
paidFlags[0..4095]      -> compare with 1
timestamps[0..4095]     -> compare with cutoff

Combine masks:
   selected = isVN & isPaid & isRecent

Apply selected mask to amounts[0..4095]:
   sum / count / group
```

An engine can use:

- Simple loops over primitive arrays.
- SIMD comparisons across multiple lanes simultaneously.
- Bitmaps and selection vectors.
- Late materialization to avoid building Row objects for rejected items.
- Chunking to control cache and memory footprint.

### 18.1. Not Every Operator Vectorizes

- Transformations with cross-row dependencies may need specialized algorithms.
- Floating-point reductions can change addition order, altering low-order bits.
- UDFs performing per-row I/O or throwing per-row exceptions can block vectorization.
- Null bitmaps and dictionary encodings require full semantics handling.
- Very high-cardinality group-bys can bottleneck on hash table contention.

**Do not assume "columnar = CPU SIMD always active."** Inspect profilers, disassembly, or query engine execution metrics when drawing instruction-level conclusions.

### 18.2. Batch Tail Elements

If a batch has \(N\) elements and a vector has \(W\) lanes, a kernel processes \(\lfloor N/W\rfloor\) full vectors and handles the remaining \(N\bmod W\) tail elements with scalar code or masked lanes.

```text
N = 19, W = 8
  full vectors = 2
  tail = 3
```

A batch filter may select fewer than N rows. When compacting into output buffers, distinguish **input lane count, selection mask, and output count**. Never store all W lanes when only a few lanes are valid.

### 18.3. When Data Is Sparse

If only 10 out of 1 million rows match an indexed ID set, scanning an entire column can lose to index lookup. Data-oriented design does not mean **always scan sequentially**; it demands choosing the access pattern that **reads only the bytes needed** for the use case.

## 19. SQL Semantics: NULL, Data Types, and Row Identity

Changing layout must never alter the SQL contract.

### 19.1. NULL Is Not Zero

With a nullable `amount_cents`:

```sql
SELECT SUM(amount_cents), COUNT(*), COUNT(amount_cents)
FROM orders;
```

These operators mean different things:

- `SUM(amount_cents)` in standard SQL ignores NULL values; when all inputs are NULL, the result is typically NULL, not 0.
- `COUNT(*)` counts rows.
- `COUNT(amount_cents)` counts non-NULL values.

Switching from a row store to a column store must preserve **validity/null bitmaps and three-valued logic** in predicates. In the Java demo, `amountCents` is intentionally **non-nullable** to focus on layout; do not apply the demo directly to nullable tables without adding presence representation/policy.

### 19.2. Positional Semantics Across Columns

A column store can reorganize rows into row groups, reorder by sort key, or compact segments. When joining columns:

- Use the same valid row position/row ID mapping.
- Combine only compatible versions.
- Never join `amounts[i]` from snapshot A with `country[i]` from snapshot B if positions shifted.
- If delete bitmaps exist, deleted rows must be excluded according to visibility rules.

This bug is subtler than an "out-of-bounds loop": values stay properly typed and sized yet **belong to the wrong entity**.

### 19.3. Decimal/Money Should Not Become Floating Point

If a system stores integer cents in `BIGINT` or `DECIMAL`, never convert to `double[]` just to enable SIMD when summing revenue. That alters rounding/precision and breaks audit requirements.

Choose integer cents in a proven overflow-safe domain, fixed-point/decimal, or summation with an explicit overflow policy. **Arithmetic contracts take precedence over layout.**

### 19.4. Collation, Timezone, and Predicate Types

A query using `country='vn'` in a case-insensitive collation differs from a vector loop comparing Strings with `equals("VN")`. Likewise, timestamps with timezones, locale/string collations, and Unicode handling require explicit policy.

When moving queries to a different engine, verify **filter semantics** before comparing performance.

## 20. Fair Benchmarks: Measure Both Point Lookup and Narrow Scan

A measurement running `summarize()` on `ColumnStore` against `findById` on `RowStore` tells nothing about layout choice. Compare **the exact same work**.

### 20.1. Formulate Testable Hypotheses

**Hypothesis H1:** For large \(N\), narrow scans of `country, paid, time, amount` in `ColumnStore` will cut CPU time and cache misses compared to scanning `RowStore` objects.

**Hypothesis H2:** For point ID lookups, `RowStore` may cut allocations by returning an existing immutable record, while `ColumnStore` constructs a result record.

**Hypothesis H3:** If source data already exists as `Order` objects and only one query runs, time to construct `ColumnStore` may exceed scan savings.

All three must **be measured**, not treated as laws.

### 20.2. Illustrative Java 17 JMH Benchmark

The example below requires **JMH** (Java Microbenchmark Harness) dependencies/configuration. It is a separate file **for learners**, distinct from the demo code; it reuses `RowColumnAccessDemo` from Section 14.

```java
import java.util.ArrayList;
import java.util.List;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class RowColumnQueryBenchmark {
    @Param({"100", "10000", "1000000"})
    public int count;

    private List<RowColumnAccessDemo.Order> source;
    private RowColumnAccessDemo.Store rows;
    private RowColumnAccessDemo.Store columns;
    private RowColumnAccessDemo.Query query;
    private int lookupId;

    @Setup
    public void setup() {
        source = new ArrayList<>(count);
        for (int i = 0; i < count; i++) {
            source.add(new RowColumnAccessDemo.Order(
                i + 1,
                i % 3 == 0
                    ? RowColumnAccessDemo.US
                    : RowColumnAccessDemo.VN,
                100 + (i % 1000),
                i % 4 != 0,
                i
            ));
        }
        rows = RowColumnAccessDemo.rows(source);
        columns = RowColumnAccessDemo.columns(source);
        query = new RowColumnAccessDemo.Query(
            RowColumnAccessDemo.VN,
            true,
            0
        );
        lookupId = count == 0 ? 1 : count / 2 + 1;
    }

    @Benchmark
    public RowColumnAccessDemo.Summary rowScan() {
        return rows.summarize(query);
    }

    @Benchmark
    public RowColumnAccessDemo.Summary columnScan() {
        return columns.summarize(query);
    }

    @Benchmark
    public Object rowLookup() {
        return rows.findById(lookupId);
    }

    @Benchmark
    public Object columnLookup() {
        return columns.findById(lookupId);
    }

    @Benchmark
    public RowColumnAccessDemo.Store buildColumns() {
        return RowColumnAccessDemo.columns(source);
    }
}
```

**Critical interpretation notes:**

- `@Setup` builds `source` and both stores **outside** scan/lookup measurements; `buildColumns` measures conversion separately.
- `source` consists of `Order` objects, giving `RowStore` a startup advantage compared to when initial sources are columnar files.
- JMH handles warm-up, forks, and measurement modes, yet the runner must configure them properly.
- `Scope.Thread` prevents JMH workers from colliding on shared state; production shares stores across threads and requires separate load testing.
- Methods return results for the harness to consume; still verify **result equivalence** in non-benchmark tests.
- `findById` uses the exact same hash map index on both paths. If production uses different indexes, benchmarks must model that accurately.
- For end-to-end evaluation, also measure reading sources, parsing, building, querying, serializing, and cleanup.

### 20.3. Workloads to Test

| Variable | Cases |
|---|---|
| Size N | 0, 100, 10k, 1M, 10M if RAM fits |
| Columns read | 1/50, 5/50, 40/50 |
| Point lookup hit/miss | 100% hit, 50% hit, 100% miss |
| Predicate selectivity | 0.01%, 1%, 50%, 95% |
| Clustering/order | Random, sorted by date/country |
| Output | Small aggregate, 1 row, many rows |
| Compression | Uncompressed, dictionary/RLE/delta |
| Query frequency | Once after ingest, thousands of times |
| Update ratio | Read-only, 5% updates, heavy point writes |
| Concurrency | Single job, many requests, mixed OLTP/OLAP |
| Cache | Cold, warm, dataset larger than RAM |
| Indexes | None, selective, covering |
| Environment | CPU, memory quota, storage/network |

To decide on a row/column database, benchmark **the actual DBMS** rather than extrapolating from a Java demo.

### 20.4. Metrics to Collect

- **Latency** for point lookups, narrow scans, wide reads, and updates/commits.
- **Throughput** in queries/s, rows/s, bytes/s under concurrency.
- **Rows examined / rows returned** and filter selectivity.
- **Actual bytes read** from disk/object storage/network, buffer cache hit rates.
- **CPU time, cycles, memory stalls, cache misses**.
- **Allocations/GC** in Java or query engine memory.
- **Peak memory** during scans, ingest, and merges/compaction.
- **Storage footprint** before/after compression and secondary indexes.
- **Write amplification, compaction backlog, replication lag**.
- **p95/p99** of both queries and transactions under mixed workloads.
- **Correctness**: nulls, rounding, ordering, permissions, snapshots.

An optimization cutting analytical query latency that doubles transactional p99 may **fail product goals**.

## 21. Combined Cost Model by Workload and Lifetime

To justify a new representation, do not compare \(T_{\mathrm{scan}}\) alone. Account for conversion and query counts.

Suppose:

- \(T_{\mathrm{build}}\): time to convert source into column form.
- \(Q\): number of scan queries executed.
- \(T_{\mathrm{row}}\): time per scan on row representation.
- \(T_{\mathrm{col}}\): time per scan on column representation.

Ignoring updates and other I/O, switching layouts pays off when:

\[
T_{\mathrm{build}} + Q T_{\mathrm{col}}
< Q T_{\mathrm{row}}.
\]

Thus:

\[
Q >
\frac{T_{\mathrm{build}}}
{T_{\mathrm{row}}-T_{\mathrm{col}}},
\quad
\text{when } T_{\mathrm{row}}>T_{\mathrm{col}}.
\]

### 21.1. Hypothetical Numerical Example

Suppose conversion takes 40 ms, each row scan takes 8 ms, and each column scan takes 3 ms:

\[
40+3Q<8Q
\Rightarrow 40<5Q
\Rightarrow Q>8.
\]

For integer \(Q\), **9 or more scans** are needed to break even under this model.

If each scan also needs point lookups, updates, or result materialization, add their respective costs. If the source is already columnar, `T_build` as assumed may not apply. These numbers are not benchmarks.

### 21.2. Capacity and Retention Problem

A columnar analytical replica serving dashboards can raise total storage costs despite good column compression, because the system still maintains the row source of truth, WALs, snapshots, indexes, and backups.

Evaluate:

\[
\mathrm{TotalCost} \approx
\mathrm{Storage}
+\mathrm{Ingest/Compute}
+\mathrm{Replication}
+\mathrm{Operations}
+\mathrm{ReliabilityRisk}.
\]

This is a conceptual formula, not a monetary sum of unnormalized quantities. Each component needs its own criteria and measurement units.

### 21.3. Memory Bandwidth Ceiling

Scanning 240 MB of columns when effective workload RAM bandwidth is \(B\) bytes/s has an ideal **lower bound** purely for moving payload:

\[
T_{\mathrm{memory}}\gtrsim\frac{240{,}000{,}000}{B}.
\]

If \(B=24{,}000{,}000{,}000\) bytes/s **assumed**, payload transfer takes at least roughly 0.01 s. This is an ideal lower bound excluding CPU, caches, compression, indexes, and contention. Adding more workers after bandwidth saturates may not speed up scans.

## 22. Migration: Changing Layout Without Breaking Read/Write Contracts

Moving from row to column or adding an analytical replica requires an explicit plan.

### 22.1. Identify the Source of Truth

First decide:

- Which backend receives authoritative writes?
- Which replicas are read-only?
- When replication fails, how stale can client reads be?
- Is read-your-writes/read-after-write required?
- Does a version/watermark publish snapshot freshness?
- How is CDC replayed without applying updates twice?

You cannot just "write to both tables" and assume they stay synchronized if a crash happens between calls.

### 22.2. Backfill and Change Capture

A migration plan may include:

```mermaid
flowchart TD
  A["Row source of truth"] --> B["Snapshot/backfill"]
  A --> C["Change log / CDC"]
  B --> D["Column representation"]
  C --> E["Apply changes idempotently"]
  E --> D
  D --> F["Validate counts/aggregates/version"]
  F --> G["Serve analytical queries"]
```

Critical requirements:

- Choose offset/snapshot boundaries so changes between backfill and CDC are **neither lost nor duplicated**.
- Define ordering for updates on the same ID.
- Handle deletes/tombstones and schema evolution.
- Verify row counts, per-chunk checksums/hashes, and aggregates.
- Maintain rebuild/reconcile tooling.
- Monitor lag/backlogs, compaction, memory, and disk.

### 22.3. Preserve Correctness at the Read-Model Boundary

A dashboard may tolerate 2-minute lag; a payment confirmation screen cannot. **Route queries by consistency contract**, never by "whichever endpoint is faster."

### 22.4. Canary/Rollback

During rollout:

1. Run both query paths in parallel on sample batches and compare outputs.
2. Log discrepancies in nulls, timestamps, duplicates, timezones, and arithmetic.
3. Gate analytical read paths behind feature flags where appropriate.
4. Ramp traffic gradually.
5. Keep rollback to the known-good source ready if metrics degrade or data mismatches appear.
6. Decommission the old representation only after reader/replay/backup lifecycles are verified.

When migrations alter storage schemas, account for **peak disk/RAM** while both versions coexist, not only steady state.

## 23. Case Study: Order System Combining Transactions and Reporting

A business has:

- 10 million orders.
- Hundreds of requests/s reading and updating individual orders.
- Revenue reports by hour, country, and status.
- Data requiring tenant isolation.
- Transaction confirmations requiring freshly committed data.
- Dashboards tolerating a few minutes of lag.

### 23.1. Simple Initial Design

A row-oriented transactional DB with:

- PK/index on order ID.
- Indexes on lookup columns and a few frequent reports.
- Separating overly cold/bulky metadata from hot queries when appropriate.
- Explicit column projections in reports, never `SELECT *`.
- Clear money/transaction contracts.

If reports are small and fast, do not introduce a second system yet.

### 23.2. When Reporting Starts Hurting Transactions

Warning signs:

- Large scans fill buffer caches and evict the OLTP working set.
- Analytical queries run long, increasing lock/CPU/IO contention.
- Order update p99 breaches SLA.
- A few covering indexes can no longer serve flexible GROUP BY queries.
- Reporting requires years of history and computed columns unused by transactional APIs.

A **columnar analytical read model** can then be evaluated, accounting for:

- Lag from the authoritative row DB.
- CDC/retries/idempotency.
- Partitioning and row-group clustering by time/tenant.
- Compaction and delete handling.
- Schemas and migrations.
- Tenant authorization enforcement on the read model too.
- Reconciling totals against the source of truth.

### 23.3. Two Queries Should Take Two Different Paths

**Confirming one order:**

```sql
SELECT id, status, amount_cents
FROM orders
WHERE id = :order_id
  AND tenant_id = :tenant_id;
```

Requires the primary source or a read path honoring the transaction's consistency contract.

**Revenue report:**

```sql
SELECT tenant_id, country, SUM(amount_cents)
FROM analytical_orders
WHERE occurred_day >= :from_day
  AND occurred_day < :to_day
  AND status = 'paid'
  AND tenant_id = :tenant_id
GROUP BY tenant_id, country;
```

The columnar read model reads narrow columns, prunes partitions/segments, and returns a watermarked snapshot. Do not assume both queries observe the same millisecond state.

### 23.4. Invariants That Must Never Break

- Same `order_id` and `tenant_id` identify the same business record.
- Amounts use consistent units, currency, and rounding policies.
- Transaction status/version never mixes across two versions.
- Deletes/refunds/chargebacks are reflected per reporting policy.
- Other tenants' data never leaks through the second query engine.
- Duplicate CDC events never double-count revenue.
- Read-model lag is explicitly exposed or observable.
- Every summary result reconciles with the canonical source.

## 24. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| "Columnar is faster than row" everywhere | Poor choice for point lookup/OLTP | Measure query mix and access paths |
| Equating SQL tables with physical row layout | Wrong I/O assumptions | Inspect storage engine and query plans |
| Equating Java `Order[]` with DB row pages | Wrong cache/transaction estimates | Separate RAM and DB layers |
| Counting columns only from `SELECT` | Forgets filter/join/group fields | Count all fields required by the query |
| Claiming row stores always read entire rows | Ignores indexes/late fetches | Check covering/index-only paths |
| Claiming Parquet always skips every block | Pruning doesn't actually happen | Verify metadata and reader plans |
| Dropping null bitmaps when moving to SoA | Breaks `COUNT`/`SUM` | Preserve NULL semantics |
| Joining columns from different snapshot versions | Reads mismatched state | Versioning/visibility/ownership |
| Using array slot as domain ID | Reorder/compaction scrambles records | Stable identity and mapping |
| Using `double` for money to get SIMD | Precision/rounding errors | Fixed-point/decimal contracts |
| Skipping indexes because "it's columnar" | Point lookups scan entire tables | Index when workload requires |
| Creating indexes for every combination | Writes and storage get expensive | Profile queries and index purposefully |
| Measuring scans without conversion cost | Bad choice for few queries | Include build+scan+update costs |
| Measuring file compression without decode CPU | Wrong speed conclusions | Measure I/O + CPU + end-to-end |
| Benchmarking when one version skips validation | Comparing different problems | Contract tests first |
| Running big analytics on busy OLTP primary | Transaction p99 degrades | Workload isolation/read models |
| Treating columnar replicas as instant | Read-after-write errors | Watermarks and SLA-based routing |
| Non-idempotent CDC | Double-counted report data | Offsets/versions/deduplication |
| Planning only steady-state RAM | Migration/compaction OOMs | Measure peak memory/storage |
| Overusing DTOs from column stores | High allocation/GC | Projected aggregates/late materialization |
| Spawning too many workers for memory-bound scans | Contention without speedup | Profile bandwidth, chunking |
| Picking an engine from one dataset benchmark | Production skew differs | Test skewed distributions and concurrency |

## 25. Practice Exercises

### Exercise 1 — Represent the Same Table Two Ways

Given four rows with `id`, `country`, `status`, and `amount`, draw row-oriented and column-oriented diagrams. Explain why slot order should not become a business ID.

**Hint:** place attributes of each row adjacent in row layout; place values of the same column adjacent in column layout.

### Exercise 2 — Point Lookup and Full Scan

An API has 95% queries finding one product by ID and returning all 18 fields; the remaining 5% compute SUM over one field.

**Task:** pick a starting architecture, place indexes, and explain when a columnar read model is needed.

**Hint:** point lookups/indexes and transaction SLAs dominate; avoid a second pipeline before a bottleneck exists.

### Exercise 3 — Hypothetical Payload Calculation

A table has 10 million rows, 20 columns averaging 8 bytes each. A query needs only 3 columns.

**Task:** calculate full payload and three-column payload; list at least five costs ignored by this model.

**Hint:** 1.6 GB and 240 MB; compression, metadata, indexes, cache, validity, predicates, CPU.

### Exercise 4 — Count All Needed Columns

```sql
SELECT country, SUM(amount_cents)
FROM orders
WHERE status = 'paid' AND occurred_at >= :cutoff
GROUP BY country;
```

**Task:** list every data field the query must examine and explain why it is not just the two columns after `SELECT`.

**Hint:** `country`, `amount_cents`, `status`, `occurred_at`.

### Exercise 5 — Covering Index

A row store has an index on `(status,country)` with `INCLUDE (amount_cents)`.

**Task:** will a query summing by country always avoid heap fetches? Which conditions affect this?

**Hint:** engine/index visibility, predicates, MVCC, and missing columns.

### Exercise 6 — Zone Maps

Three row groups have max dates Jan 05, Jan 10, and Jan 15. A query requests dates from Jan 12 onward.

**Task:** pick which groups can be pruned and which must be inspected. Why are stale metadata or wrong timezones dangerous?

**Hint:** prune the first two groups if conditions/metadata are trustworthy; the last group may hold results.

### Exercise 7 — Dictionary Compression

A `status` column has 1 million values yet only 3 distinct states.

**Task:** describe dictionary encoding, the code stream, and how `status='paid'` can use codes. What must you watch if each segment has a different dictionary?

**Hint:** the same code number can map to different semantic values across segments.

### Exercise 8 — NULL Semantics

A table has three rows with `amount_cents` equal to 10, NULL, and 20.

**Task:** find `SUM(amount_cents)`, `COUNT(*)`, and `COUNT(amount_cents)` under standard SQL semantics.

**Hint:** 30, 3, 2. If all amounts are NULL, SUM is typically NULL.

### Exercise 9 — Late Materialization

A predicate selects 0.01% of a very large table.

**Task:** propose a selection vector/bitmap and when to read the `amount` column. When can random gathers lose to scanning the entire column?

**Hint:** when selected rows are dense or heavily scattered, locality drops.

### Exercise 10 — Updates and MVCC

A transaction changes `status` and `amount`, which live in different segments.

**Task:** why can a reader observe an invalid state without a version protocol? Propose a snapshot model.

**Hint:** MVCC/transaction IDs, base+delta visibility, or synchronized snapshots.

### Exercise 11 — Comparing Java RowStore and ColumnStore

Using the code in Section 14, modify the query to `paidOnly=false`, `fromMillisInclusive=0`.

**Task:** compute VN row count and sum; verify both backends return the same result.

**Hint:** data has 4 VN rows totaling 29,500 cents, including unpaid.

### Exercise 12 — Duplicate IDs

Add two `Order`s with the same ID but different amounts.

**Task:** what happens if a Map is built by silently overwriting keys? Why must construction check for duplicates?

**Hint:** ID → slot points to the wrong row; one record is masked, breaking the contract.

### Exercise 13 — Overflow Conditions

Suppose `amount` is `long` and the sum may exceed `Long.MAX_VALUE`.

**Task:** distinguish `long` overflow from float rounding; propose checks for money budgets.

**Hint:** `Math.addExact`, fixed-point/decimal, and error policies; do not switch arbitrarily to `double`.

### Exercise 14 — Conversion Cost

Converting AoS to SoA takes 40 ms. Each AoS scan takes 8 ms, SoA takes 3 ms.

**Task:** how many scans are needed for SoA to take less total time, ignoring updates/output?

**Hint:** 9 or more scans.

### Exercise 15 — Measuring the Same Work

Benchmark A runs RowStore `findById`, benchmark B runs ColumnStore `summarize`, and concludes B is faster.

**Task:** identify the benchmark design flaw. Propose four paired measurements for identical tasks.

**Hint:** `rowScan/columnScan`, `rowLookup/columnLookup`, plus build and end-to-end.

### Exercise 16 — Column Compression and CPU

A file compresses from 800 MB raw down to 100 MB, yet decompression uses substantial CPU.

**Task:** when is the compressed version faster, and when can it be slower?

**Hint:** distinguish I/O-bound vs. CPU-bound, warm/cold cache, codec costs.

### Exercise 17 — Data Skew

A table has 99% of orders with `status='paid'`. Is an index selective for `WHERE status='paid'`?

**Task:** reason why the optimizer may prefer a scan, and what conditions would flip that decision.

**Hint:** low selectivity; random index lookups can cost more than a sequential scan.

### Exercise 18 — Changing Layout in ECS

An ECS stores `position[]` and `velocity[]` in columns yet exposes slot indexes to external APIs.

**Task:** after swap-remove, what goes wrong? Design typed handles/domain IDs and mappings to prevent bugs.

**Hint:** generational/ID mappings; never treat physical slots as durable identities.

### Exercise 19 — Row Source and Column Replica

A dashboard tolerates 120 seconds of lag, yet a payment confirmation screen cannot be stale.

**Task:** route both queries, design watermarks and replication lag metrics.

**Hint:** payment reads the authoritative store; dashboard reads the read model with displayed lag.

### Exercise 20 — Migration with Retries

Backfill finishes at log offset 1000; CDC has events 1001..1500; worker crashes after applying event 1250 before ACKing.

**Task:** propose checkpoints/idempotency to replay without double-applying updates, especially for revenue sums.

**Hint:** per-record version/offset and deduplication; commit together with checkpoint if possible.

### Exercise 21 — Choosing Architecture by SLA

Workload has 100 point lookups/s, 1,000 updates/s, and one analytical query scanning 100 million rows every minute.

**Task:** design a row, column, or hybrid approach; state selection criteria and metrics to measure.

**Hint:** mixed queries can hurt transactions; consider a columnar read replica, isolation, and operational cost.

### Exercise 22 — Inspecting Physical Plans

A Parquet query selects only 3 columns yet engine profiling shows all 50 columns read from file.

**Task:** propose inspection points: adapters, filter expressions, `SELECT *`, output materialization, reader projection support, and schema mapping.

**Hint:** do not assume I/O reduction from SQL syntax if the engine did not push down projection.

## 26. Checklist for Choosing Row/Column from Access Characteristics

- [ ] Defined **logical model** separately from **physical layout** and APIs.
- [ ] Known row count, column count, and field sizes/domains.
- [ ] Categorized point lookups, wide row reads, narrow scans, aggregates, updates, and ingests.
- [ ] Measured frequencies, filter selectivity, read/write ratios, and p95/p99 requirements.
- [ ] Checked indexes/covering indexes/partitions before switching storage engines.
- [ ] Listed all columns used in outputs, filters, joins, groups, sorts, and authorization.
- [ ] Inspected query plans, I/O bytes, cache hits, rows scanned, and CPU.
- [ ] Considered dictionary/RLE/delta compression and decompression CPU.
- [ ] Verified predicate pushdown, partition/row-group pruning, and statistics.
- [ ] Understood when late materialization/selection vectors help.
- [ ] Verified null bitmaps, SQL semantics, numeric precision, and collation.
- [ ] Protected domain identities from slot/row positions.
- [ ] Protected cross-column alignments and per-row versions/snapshots.
- [ ] Considered UPDATE/DELETE, MVCC, delta logs, compaction, and write amplification.
- [ ] Evaluated narrow-many-row queries alongside wide-few-row queries.
- [ ] Included build/conversion, materialization, indexes, and storage footprint.
- [ ] Benchmarked on identical datasets, identical outputs, and representative workloads.
- [ ] Measured mixed workloads and analytical impact on OLTP p99.
- [ ] If using a separate read model, defined source of truth, lag, idempotency, and rollback.
- [ ] Checked peak memory/disk during migration/backfill/compaction.
- [ ] Ensured typed APIs and business contracts do not leak physical representations.
- [ ] Applied complex optimizations only when measured gains justify maintenance costs.

## 27. Glossary

| Term | Meaning |
|---|---|
| **Row-oriented storage** | Places multiple fields of the same record close together |
| **Column-oriented storage** | Places values of the same attribute close together |
| **AoS** | Array of Structures; each element is a record/struct/object |
| **SoA** | Structure of Arrays; each field has its own array |
| **OLTP** | Online transaction processing, typically small low-latency lookups/updates |
| **OLAP** | Online analytical processing, typically scanning/grouping/aggregating many rows |
| **Projection** | Selecting only fields/columns needed for processing |
| **Predicate pushdown** | Pushing filter conditions down to the reader/storage |
| **Partition pruning** | Skipping partitions guaranteed not to match |
| **Zone map** | Min/max or statistical metadata enabling segment skipping |
| **Row group** | A group of rows stored as per-column segments/pages |
| **Late materialization** | Deferring assembly of columns into full rows |
| **Selection vector/bitmap** | Representation of row positions selected after filtering |
| **Dictionary encoding** | Encoding repeated values as codes referencing a dictionary |
| **RLE** | Run-length encoding, compressing consecutive runs of identical values |
| **MVCC** | Multi-Version Concurrency Control, managing multiple versions for isolation |
| **Delta store** | Area holding changes before merging into base segments |
| **Compaction** | Merging/rewriting storage to reduce fragmentation/deltas |
| **Write amplification** | Ratio of actual bytes written to logical payload changed |
| **Covering index** | Index holding enough fields to satisfy a query under engine conditions |
| **HTAP** | Hybrid transactional and analytical processing |
| **CDC** | Change Data Capture, streaming changes from a source to another system |

## 28. Takeaways

- **Row stores favor accessing many fields of a few records**, especially with indexes and transactional updates; **column stores favor scanning many records over few fields**, especially with compression and vectorized execution.
- Both layouts are **physical strategies**, not replacements for the logical relational model or SQL contracts. DBMS row/column storage differs from in-RAM AoS/SoA.
- Columnar layout gains come from **fewer wasted bytes read, locality, compression, and batch processing**; they do not guarantee every query runs faster.
- **Selecting fewer columns after SELECT is not enough**: account for filter, join, group, and permission fields; the engine must actually push projection down to storage to save I/O.
- **Indexes and selectivity can decide the winner**. A row store with a well-chosen covering index can serve narrow queries very effectively.
- **Zone maps, row-group/partition pruning, and predicate pushdown** can cut data read; verify metadata, null semantics, and execution plans.
- **Late materialization** defers building Row/DTO objects until needed, though random gathers carry costs when selected positions scatter.
- **Updates/transactions go beyond byte layout**: MVCC, deltas, compaction, visibility, write amplification, and snapshots must preserve consistency.
- **Java RowStore/ColumnStore can share a typed API**, yet lookup, scan, construction, and heap costs differ; in-memory demos do not replace database benchmarks.
- **Hybrid can be a pragmatic choice** for combined OLTP and OLAP; manage lag, source of truth, CDC, and rollbacks.
- **Choose from workloads and evidence**: scan/lookup/update ratios, I/O bytes, cache, CPU, GC, throughput, p99, consistency, and operations.

In Data-Oriented Programming, the goal is not turning all data "columnar," but **keeping data contracts clear and arranging data so the most critical access patterns move as little unnecessary information as possible**. Start from real queries, separate logical relations from physical storage, preserve identities/snapshots accurately, and measure overall performance. Done this way, row-oriented, column-oriented, and hybrid become **evidence-based choices**, rather than technology labels applied by gut feeling.
