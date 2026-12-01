# Data Compression, Batch Processing, and Vectorized Execution

## Lesson Objectives

Analytical workloads typically read massive volumes of data, scan multiple columns, and filter and aggregate millions of rows. If every byte must be read from storage, every row decoded individually, and every operation passed through many small processing layers, I/O and CPU costs can become bottlenecks. Data compression reduces bytes stored and transferred; batch processing reduces fixed per-call or per-transaction overhead; vectorized execution processes multiple values at once instead of iterating row by row.

Within the **Analytical Workloads** chapter of the **DATABASE_PERFORMANCE** module, this lesson explains how these three techniques work together to improve query and ingestion performance. The **DATABASE_PERFORMANCE** module trains a database performance tuning methodology grounded in workload measurement, execution plans, statistics, and data access mechanisms; its content guides index design, SQL improvement, identifying transaction contention, I/O bottlenecks, memory issues, and verifying results after tuning. Therefore, you cannot choose a codec, batch size, or execution mode solely by compression ratio or a single benchmark; you must measure CPU, memory, I/O, latency, throughput, and write costs.

After this lesson, you can:

- Explain columnar compression and common encodings used in analytical systems.
- Evaluate trade-offs between storage footprint, read speed, write speed, and decompression cost.
- Choose appropriate batch sizes for ingestion, updates, and batch queries.
- Distinguish application-layer batching from vectorized execution inside a query engine.
- Explain vectorized operators, selection vectors, SIMD, and late materialization.
- Identify scenarios where compression or vectorization provides no benefit.
- Design controlled benchmarks and verify results with execution plans and resource metrics.

## 1. Characteristics of Analytical Workloads

Analytical workloads typically differ from short transactional (OLTP) workloads:

| Characteristic | Transactional workload | Analytical workload |
|---|---|---|
| Access pattern | A few rows by key | Many rows, often scanning a large fraction of a table |
| Operations | Small reads/writes, state checks | Filter, join, group, aggregate, sort |
| Result size | Few rows | Can be a large result set or a small number of aggregated values |
| Primary goal | Per-transaction latency, consistency | Scan throughput, query duration, cost per GB |
| Dominant resources | Locks, round trips, index lookups | Sequential I/O, CPU, memory bandwidth, cache, and temp storage |

A monthly revenue report might read tens of millions of order rows, filter by date and status, join with line items, and aggregate by region. In this case, reducing bytes read, processing multiple values at once, and avoiding repeated round trips can yield substantial gains.

The three techniques in this lesson operate at different layers:

- **Data compression:** changes how data is represented and stored to reduce byte count.
- **Batch processing (batching):** groups multiple records or operations into one processing unit to amortize fixed overhead.
- **Vectorized execution:** the query engine applies an operator to a group of values at once, typically over column vectors or batches.

They complement each other but are not synonymous. An application can send a large batch to the database while the engine still processes tuple by tuple. An engine can vectorize scans and aggregates even when data is not ingested in batches from the application.

## 2. Data Compression in Analytical Systems

Data compression represents the same information using fewer bytes. When a query is limited by storage bandwidth, reading fewer bytes can reduce scan time. However, data must be decoded before or during processing, so compression also consumes CPU and can increase write overhead.

### 2.1. Row store vs. column store

In a row store, attributes of a single row are stored close together. This structure suits reading or updating one row by key.

```text
Row store:
  [id, date, region, status, amount]
  [id, date, region, status, amount]
  [id, date, region, status, amount]
```

In a column store, values of the same column are stored in contiguous regions or separate segments:

```text
Column store:
  id:      [ ... ][ ... ][ ... ]
  date:    [ ... ][ ... ][ ... ]
  region:  [ ... ][ ... ][ ... ]
  status:  [ ... ][ ... ][ ... ]
  amount:  [ ... ][ ... ][ ... ]
```

If a query only needs `date`, `region`, and `amount`, the column store can read just those columns instead of loading all attributes of every row. Values of the same column usually share data type and distribution, enabling more effective encoding.

Columnar layouts are especially useful for scans, filters, and aggregates on large datasets. Row stores usually fit single-row updates, short transactions, and queries needing most attributes of a record. Many systems combine both layouts or use a row store for fresh data before moving stabilized data into columnar storage.

### 2.2. Compression ratio and decompression cost

Compression efficiency can be expressed in two common ways:

\[
CompressionRatio = \frac{OriginalSize}{CompressedSize}
\]

\[
SpaceSaving = 1 - \frac{CompressedSize}{OriginalSize}
\]

For example, compressing 100 GB of data down to 25 GB gives a compression ratio of 4:1 and 75% space savings. This is only a storage ratio; it does not yet tell how much faster queries run.

To evaluate performance, inspect:

- Bytes read from storage before and after compression.
- Decompression throughput and CPU utilization.
- Number of rows decoded to produce one result.
- Ability to decompress per block or per column without decompressing the entire dataset.
- Compression cost during ingestion and cost of updating compressed data.
- Post-compression cache capacity and cache reuse rate.

If a workload is I/O-bound, compression usually helps by reducing bytes read. If a workload is already CPU-bound and the decompression codec consumes many cycles, heavy compression can slow queries down. Measure on actual storage and CPU.

## 3. Common Encoding and Compression Techniques

In columnar systems, data is typically transformed using an encoding matched to its type and value distribution before applying a general-purpose compression algorithm. Encoding exploits data structure; the compression codec further reduces bytes on that representation.

### 3.1. Dictionary encoding

Dictionary encoding replaces repeated values with small numeric codes. For example, a `status` column has only a few values:

```text
Original values: PAID, NEW, PAID, CANCELLED, NEW, PAID

Dictionary:
  0 = PAID
  1 = NEW
  2 = CANCELLED

Encoded:         0, 1, 0, 2, 1, 0
```

This technique suits low-cardinality columns such as status, event type, region code, or product category. It can also speed up filters by comparing dictionary codes instead of long strings.

If nearly every value is unique, the dictionary can grow large and save little space. For continuously changing data, dictionaries need updates or per-block scoping to avoid high management overhead.

### 3.2. Run-Length Encoding (RLE)

RLE stores a value alongside its consecutive repetition count instead of recording the value at every position:

```text
Values:  A, A, A, A, B, B, C, C, C
RLE:     (A, 4), (B, 2), (C, 3)
```

RLE is effective when data has many consecutive runs of repeated values. Sorting data by an appropriate column can increase opportunities for long runs, though re-sorting incurs write overhead and may make other queries less optimal.

### 3.3. Delta encoding

Delta encoding stores differences between consecutive values. For example, steadily increasing timestamps or sequence numbers:

```text
Values:  1000, 1005, 1010, 1015, 1020
Delta:   1000, 5, 5, 5, 5
```

Deltas are smaller than absolute values and can be encoded using fewer bits. This technique suits timestamps, sequences, or measurements whose values lie close together when data is ordered appropriately.

### 3.4. Bit packing and frame of reference

If integers within a block fall within a small range, the system can use just enough bits to store each value. For instance, region codes in the range 0–15 need only 4 bits per value instead of 32 bits.

Frame of reference stores a base value and encodes differences relative to that base. It is useful when numbers in a block cluster around a narrow interval.

These techniques are often combined with delta or dictionary encoding. When a large outlier appears, the block may need a fallback or splitting into smaller groups to avoid forcing every value to use too many bits.

### 3.5. General-purpose compression codecs

After encoding, the engine may apply codecs such as LZ4, Zstandard, or others depending on the platform. Codecs involve trade-offs:

| Codec group | Typical characteristics | When to consider |
|---|---|---|
| Speed-focused | Fast compression/decompression, moderate compression ratio | Workloads needing frequent decompression, limited CPU |
| Balanced | Moderate compression ratio and speed | Mixed workloads, long-term storage |
| Ratio-focused | Smaller footprint, though compression/decompression CPU can be higher | Infrequently modified data, archival storage, or expensive storage |

No single codec is best for every column. Numeric columns may suit delta/bit packing; low-cardinality string columns may suit dictionaries; text or JSON payloads may benefit from general-purpose codecs. Test on real data, accounting for distribution and entropy.

### 3.6. Block-level compression and selective reading

Columnar engines typically divide data into blocks, stripes, or row groups. Each block stores metadata such as min/max bounds, row counts, dictionaries, or column statistics. When a query has predicates, the engine can skip blocks guaranteed not to contain matching values (data skipping/zone maps) before decompressing.

For example, if a query filters `event_date` within a time window, blocks whose min/max dates fall completely outside that window can be skipped. Effectiveness depends on how data is sorted or clustered, block size, and predicate selectivity.

Strong compression with overly large blocks can force the engine to decompress excessive unneeded data. Overly small blocks increase metadata, I/O calls, and coordination overhead. Choose block sizes according to the engine and workload.

## 4. Choosing Data and Ordering for Effective Compression

### 4.1. Cardinality and value distribution

Cardinality is the number of distinct values in a column. Low-cardinality columns often compress well with dictionary encoding or RLE. High-cardinality columns with closely spaced values can compress well with delta encoding or frame of reference. Random, encrypted, or high-entropy data is typically hard to compress.

Do not choose a codec from cardinality alone. Inspect per-block distribution, consecutive repetition, correlation with other columns, and data ordering.

### 4.2. Sorting and clustering

Sorting data by date, tenant, or a common query dimension can:

- Increase block skipping via min/max bounds.
- Create longer runs for RLE.
- Make deltas between consecutive timestamps or keys smaller.
- Reduce blocks read for range queries.

However, a single physical ordering optimizes only certain query patterns. If workloads frequently filter across multiple independent dimensions, one ordering cannot serve all of them equally well. Reclustering or rewriting data also consumes I/O, CPU, and temporary storage.

### 4.3. Compression and data types

Choose appropriate data types before compressing:

- Use integer widths matching the value domain.
- Use `date`/`timestamp` instead of date strings when time operations are needed.
- Avoid storing numeric codes as long strings without a business reason.
- Factor repeated attributes into dimensions/dictionaries when suitable for the analytical model.
- Do not sacrifice arithmetic precision solely to save bytes if the business requires that precision.

Compression cannot fix a poor data model or overly wide data types. Optimizing logical representation typically helps storage, comparisons, and data transfer alike.

## 5. Batch Processing

Batching groups many small operations into a larger unit. The goal is to reduce fixed overhead such as network round trips, repeated parse/prepare steps, commits, function calls, and transaction coordination.

Batching can be applied at multiple layers:

- The application buffers multiple records before sending them to the database.
- The database ingests data via bulk load or `COPY`.
- One SQL statement processes many rows instead of issuing one statement per row.
- An analytical pipeline splits data into micro-batches.
- The query engine processes blocks/vectors internally.

These layers can coexist, but must be measured separately. Application-level batching does not automatically turn a query engine into a vectorized engine.

### 5.1. Why is batching faster than row-by-row?

Suppose an application needs to load 100,000 rows. Sending one request/transaction per row can incur:

- 100,000 round trips or driver calls.
- 100,000 parse/execute cycles if statements are not reused effectively.
- 100,000 commits if each row runs in its own transaction.
- Repeated authentication, logging, locking, and coordination overhead.

Grouping multiple rows into a batch amortizes fixed overhead. However, overly large batches lengthen transactions and increase memory usage, WAL volume, lock duration, and rollback cost on failure.

### 5.2. Batch size is a trade-off

| Small batch | Large batch |
|---|---|
| Lower per-batch latency | Better overhead amortization |
| Easier retries and smaller rollback scope | Fewer commits and round trips |
| More coordination/commits | Can increase throughput up to a point |
| Risks creating too many transactions | Long transactions, heavier WAL, longer locks |
| Lower memory per batch | Can hold large data in memory and create large temp usage |

There is no universal batch size. Test increasing sizes aligned with record width, network latency, WAL/storage capacity, and transaction limits. Track both throughput and p95/p99 along with batch completion time.

### 5.3. Bulk loading in PostgreSQL with COPY

For high-volume ingestion, PostgreSQL supports `COPY` to transfer many rows more efficiently than individual `INSERT` statements per row.

```sql
COPY staging_events (event_id, event_time, tenant_id, event_type, amount)
FROM STDIN WITH (FORMAT csv, HEADER true);
```

`COPY FROM STDIN` is typically used through a driver to stream data from the application. `COPY FROM '/path/file'` reads a file from a filesystem accessible to the server and requires appropriate privileges; do not confuse client filesystem permissions with server permissions.

A common ingestion workflow:

1. Load into a staging table with appropriate structure and constraints.
2. Validate row counts, malformed data, and duplicate keys.
3. Move valid data to the target table using `INSERT ... SELECT` or an appropriate merge operation.
4. Update statistics with `ANALYZE` when needed.
5. Monitor WAL, replication lag, index maintenance, and disk space during loading.

Example moving validated data:

```sql
INSERT INTO fact_events
    (event_id, event_time, tenant_id, event_type, amount)
SELECT
    event_id, event_time, tenant_id, event_type, amount
FROM staging_events
WHERE is_valid = true;
```

To guard against duplicate loads, use unique keys and `ON CONFLICT` or appropriate staging/deduplication strategies. Do not drop data constraints without an equivalent validation step.

### 5.4. Splitting batches across transactions

A batch can contain many rows within one transaction, yet an entire file need not reside in a single transaction. Splitting into micro-batches can:

- Bound lock and snapshot hold times.
- Limit WAL volume to process on a single failure.
- Give replication and autovacuum breathing room to keep up.
- Allow partial retries when idempotency is supported.

In return, data can be committed incrementally. If business rules require all-or-nothing atomicity, keep a single atomic transaction or design staging with an atomic publish step. Clarify consistency requirements before splitting batches.

### 5.5. Batch updates and deletes

Avoid sending thousands of single-row updates when a set-based operation can express the change. For example:

```sql
UPDATE orders
SET archived = true
WHERE created_at < DATE '2025-01-01'
  AND archived = false;
```

For very large datasets, a single statement can create a long-running transaction and heavy WAL generation. You can chunk updates into batches by a stable key, committing between batches while monitoring locks/WAL. When running multiple workers, partition work cleanly so workers do not contend on the same rows.

### 5.6. Micro-batching and streaming

Streaming processes each event upon arrival; micro-batching accumulates events over a short window and processes them together. Micro-batching reduces overhead and leverages bulk operations, while adding collection latency.

For example, a system might buffer events for 500 ms or until 5,000 records arrive, whichever comes first. Time windows and max batch sizes must fit SLAs and ingestion rates.

To operate safely, micro-batching needs:

- Checkpoint offsets or watermarks to track how far processing has progressed.
- Idempotency or deduplication when batches are replayed.
- Bounded retries and dead-letter handling for bad records.
- Backpressure when input rates exceed processing capacity.
- Metrics for batch size, batch duration, lag, and retry counts.

## 6. Vectorized Execution

In a row-at-a-time execution model, the engine invokes operators for each tuple. Each call can incur type checks, branching, pointer dereferencing, control flow, and data movement between operators.

**Vectorized execution** processes a group of values together. The engine reads a column batch or vector, applies comparisons, expressions, or aggregates across many elements, and passes the result to the next operator.

### 6.1. Row-at-a-time vs. vectorized

```text
Row-at-a-time:
  row 1 -> filter -> project -> aggregate
  row 2 -> filter -> project -> aggregate
  row 3 -> filter -> project -> aggregate
  ...

Vectorized:
  batch [row 1 ... row N]
        |
        v
      filter vector
        |
        v
      project vector
        |
        v
      aggregate vector
```

Vectorization reduces operator invocation counts and can leverage SIMD (Single Instruction, Multiple Data) to apply the same operation across multiple values. It also improves locality and uses memory bandwidth more efficiently when data is laid out appropriately.

### 6.2. Vectors and selection vectors

A vector can hold values for one column, such as 1,024 timestamps or 1,024 amounts. A filter operator evaluates the predicate over the vector and produces a selection vector/mask indicating which elements satisfy the condition.

Logical example:

```text
amount:       [10, 80, 25, 120, 45]
predicate:    amount >= 50
selection:    [1, 3]
result:       [80, 120]
```

A selection vector allows subsequent operators to process only selected positions, reducing data copying. Engines may use bit masks, selection arrays, or bitmaps depending on architecture.

### 6.3. SIMD

SIMD lets a single CPU instruction operate on multiple data elements packed into a vector register. For instance, comparing multiple integers against a single threshold can execute in parallel within a few instructions.

SIMD works well for simple operations on uniform data types such as integers, floats, or suitably represented timestamps. It is less effective for complex logic, variable-length strings, unpredictable branches, or data requiring multi-step decoding.

Not every query engine vectorizes every operator. A query may use a vectorized scan yet switch to a row-based operator for a specialized function or data type.

### 6.4. Pipeline execution

In pipelined execution, operators pass result batches directly to the next operator instead of materializing full intermediate results in memory or on disk. For example, scan -> filter -> project -> aggregate can execute batch by batch.

Pipelining reduces intermediate data reads/writes and improves locality. However, some operators require large state or must wait for all inputs, such as global sorts, hash builds, or certain window operations. These operators create pipeline breakers and require memory or temporary storage.

### 6.5. Late materialization

Late materialization defers fetching wide columns or large payloads until the necessary row subset has been filtered. For example, a query needs only `event_time` and `tenant_id` to filter millions of rows; only after selecting 1% of rows does the engine fetch `payload` for the surviving rows.

This technique is especially helpful in columnar storage because it avoids reading or decoding unneeded columns. If a query needs nearly all columns up front, the benefit is smaller.

## 7. How Do Compression and Vectorization Work Together?

Columnar storage typically compresses each column or block. A vectorized engine decodes blocks into vectors and applies filters/aggregates across multiple elements. Some engines can evaluate predicates directly on encoded representations to avoid decoding all data.

An analytical pipeline may include:

```text
Read block metadata (min/max, row count)
        |
        v
Skip blocks failing predicate
        |
        v
Read compressed column segment
        |
        v
Decode into vectors or filter directly on encoding
        |
        v
Apply selection mask
        |
        v
Project required columns
        |
        v
Aggregate by batch
        |
        v
Merge batch results
```

Synergistic benefits can come from:

- Fewer bytes read due to compression.
- Fewer blocks read due to min/max bounds and data skipping.
- Lower operator overhead due to vector processing.
- Less intermediate data due to pipelining and late materialization.
- Smaller memory footprint when batch sizes are properly bounded.

Additional costs may still appear:

- Codec decompression consuming CPU.
- Overly large batches causing memory pressure or spills.
- Dictionaries ill-suited for column cardinality.
- Unsorted/unclustered data weakening data skipping.
- A non-vectorized operator forcing the pipeline to switch modes or materialize data.

## 8. Analytical Query Example

Suppose an events table has columns `event_time`, `tenant_id`, `event_type`, `amount`, and `payload`. A report needs revenue by tenant and event type for one month:

```sql
SELECT
    tenant_id,
    event_type,
    SUM(amount) AS total_amount,
    COUNT(*) AS event_count
FROM fact_events
WHERE event_time >= TIMESTAMP '2026-10-01 00:00:00'
  AND event_time <  TIMESTAMP '2026-11-01 00:00:00'
GROUP BY tenant_id, event_type;
```

Key observations:

- `payload` does not appear in the query, so a columnar engine can skip reading it.
- The time filter can enable partition pruning or data skipping if data is partitioned/clustered appropriately.
- `event_type` may have low cardinality and suit dictionary encoding.
- `event_time` may suit delta encoding if data is roughly ordered by time.
- `SUM` and `COUNT` can run per batch and merge partial aggregates.

SQL only describes the logical result. Whether the engine uses columnar scans, compression, vectorized aggregation, or SIMD depends on the DBMS, version, data types, and execution plan.

### 8.1. Reading plans and verifying the engine actually uses these techniques

In PostgreSQL, use:

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    tenant_id,
    event_type,
    SUM(amount) AS total_amount,
    COUNT(*) AS event_count
FROM fact_events
WHERE event_time >= TIMESTAMP '2026-10-01 00:00:00'
  AND event_time <  TIMESTAMP '2026-11-01 00:00:00'
GROUP BY tenant_id, event_type;
```

Inspect scan types, partition pruning, rows before/after filtering, hash/sort aggregates, memory, temp spills, buffers, and per-node timing. Core PostgreSQL uses a tuple-at-a-time executor for standard plans; do not conclude that a PostgreSQL query used SIMD/vectorized execution merely because it reads storage in batches or performs aggregation.

Data warehouses or columnar engines may expose dedicated details for vectorized operators, row group/segment pruning, compressed bytes, decoded bytes, and SIMD. Use the target engine's own explain/profile tools to verify.

## 9. Batch Size, Memory, and Spill

Batch size affects both throughput and memory footprint. If a batch holds N rows, each carrying many columns and wide payloads, the required memory can be much larger than the compressed file size.

### 9.1. Batch too small

- Increases driver calls, commits, or batch handoffs.
- Increases coordination and metadata overhead.
- May underutilize bulk writes or vector operators.
- Creates many tiny transactions if each batch commits individually.

### 9.2. Batch too large

- Increases memory footprint and risk of spilling to disk.
- Lengthens transactions, holding locks/snapshots longer.
- Increases WAL volume and rollback scope on error.
- Increases latency for the first record if waiting to fill a batch.
- Can make replication lag or autovacuum fall behind.

### 9.3. Choosing batch size through measurement

Test an increasing range of sizes, such as 256, 1,024, 4,096, or 16,384 rows depending on record size and engine. These are illustrative test points, not universal defaults. For vectorized engines, internal batch sizes are typically managed by the engine; do not force application SQL batches to match internal vector sizes.

Record:

- Rows/second and bytes/second.
- Per-batch duration and p95/p99.
- Peak memory and memory bandwidth.
- Temp bytes/files and spill counts.
- WAL bytes, commit latency, and lock duration.
- CPU utilization and storage latency.
- Queue depth, consumer lag, and replication lag.

Choose a batch size in the high-throughput region that keeps latency, memory, and I/O within operational limits.

## 10. Limits and Cases Where Techniques Are Ineffective

### 10.1. Incompressible data

Images, video, ciphertext, already-compressed data, or random strings usually have high entropy and little repetition. Additional compression may save few bytes while still costing CPU. For already-compressed binary data, store as-is or use a lightweight codec as required.

### 10.2. Workloads needing continuous row-by-row updates

Columnar storage and block compression fit rarely modified or batch-ingested data. Updating a single small value inside a compressed block may require decoding, modifying, and rewriting the block or maintaining delta structures depending on the engine. For OLTP workloads with frequent row-level updates, a row store may be more suitable.

### 10.3. Queries needing almost all columns

Column stores excel when reading only a subset of columns. If a query needs every column for every row, the engine must read many segments and may incur extra row reconstruction cost. A row store may perform better depending on the system.

### 10.4. Batches creating transaction pressure

An oversized ingestion transaction can hold snapshots for a long time, generate massive WAL, make rollbacks costly, and trigger replication lag. Splitting into smaller batches improves controllability, provided idempotency and data publishing rules are preserved.

### 10.5. Vectorization does not help every operator

Arithmetic, comparisons, and aggregates on uniform data types usually vectorize well. Complex UDFs, variable-length string processing, branch-heavy logic, or non-vectorized operators can erode gains. Converting between vector and row representations can also be costly.

## 11. Differences Between PostgreSQL Row Store and Columnar Engines

Core PostgreSQL primarily stores tables as row-oriented heaps. It compresses certain large values via TOAST; depending on version and configuration, compression methods such as PGLZ or LZ4 may be used. TOAST does not turn a heap table into a column store, nor does it mean core PostgreSQL's query executor runs full vectorized execution.

To serve large analytical workloads, a system can use:

- Partitioning and pruning in PostgreSQL to limit data regions read.
- Materialized views or summary tables to reduce repeated scans.
- Extensions or columnar storage solutions compatible with PostgreSQL.
- ETL/ELT into a columnar data warehouse or query engine.
- Object storage with columnar formats like Parquet queried directly by an engine.

For a PostgreSQL row store, tuning typically focuses on indexes, partition pruning, parallel queries, aggregates, `COPY`, statistics, and memory/temp usage. For columnar engines, also evaluate encoding, compression, row groups, vectorized execution, and data skipping.

Do not apply settings meant for a columnar engine to core PostgreSQL if they do not exist. Verify exact features and versions before configuring.

## 12. Workflow for Optimizing an Analytical Pipeline

**Step 1 — Characterize the workload.** Identify input data, rows/day, record width, read/write ratio, key queries, SLAs, and concurrency.

**Step 2 — Capture baseline.** Measure ingestion time, query latency, throughput, CPU, memory, I/O, WAL, temp spills, and storage footprint.

**Step 3 — Choose layout and data types.** Evaluate row/column stores, partitioning, clustering, numeric/date-time types, and required columns. Avoid keeping wide payloads on the scan path unless needed.

**Step 4 — Test encoding/compression.** Take a representative dataset, test codecs/encodings by cardinality and distribution, and measure compression ratio, decompression speed, CPU, and bytes read.

**Step 5 — Optimize batch ingestion.** Test bulk load or `COPY`, varying batch sizes, staging, and batch commits. Monitor duplicates, retries, WAL, locks, and replication lag.

**Step 6 — Inspect query plans.** Verify filter pushdown, partition/data skipping, columns read, aggregates, sorts, joins, and temp spills.

**Step 7 — Verify vectorization.** Use the engine's profiler/explain to confirm which operators run vectorized and whether any fallbacks or representation conversions occur.

**Step 8 — Tune memory.** Bound batch sizes, concurrency, and per-operator memory; check spills and total footprint under concurrent queries.

**Step 9 — Run mixed benchmarks.** Run ingestion and analytical queries concurrently under hot/cold caches and representative data distributions.

**Step 10 — Validate correctness.** Compare row counts, checksums, or aggregates between source and target; check timezones, NULLs, precision, duplicates, and event ordering.

**Step 11 — Evaluate system-wide impact.** Compare throughput, p95/p99, CPU, memory, I/O, WAL, temp, replication lag, storage size, and operational cost.

**Step 12 — Deploy with rollback capability.** Save previous settings, test on one partition or small workload, monitor, and expand gradually once targets are met.

## 13. Designing Controlled Benchmarks

A reliable benchmark holds comparison factors constant:

- Identical dataset or identical data snapshot.
- Identical queries and filter conditions.
- Identical page cache/storage cache state, or explicitly documented warm/cold cache states.
- Identical worker counts and concurrency.
- Identical CPU, memory, and storage configurations.
- Multiple runs, excluding warm-up when appropriate, and reporting percentiles.

Do not compare average runtime alone. A configuration with higher throughput yet sharply higher p99 may be unsuitable for shared-resource workloads. A codec saving 70% storage while doubling CPU may suit long-term archival warehouses yet hurt interactive queries.

### 13.1. Sample benchmark matrix

| Experiment | Change | Key metrics |
|---|---|---|
| Baseline | Uncompressed, current batch, default execution | Elapsed time, throughput, CPU, I/O, memory |
| Compression | Test alternative encodings/codecs | Compressed bytes, decode throughput, CPU, query latency |
| Batch size | Increase/decrease batch size | Rows/s, batch duration, memory, WAL, lock time |
| Vectorized path | Toggle or compare engines/operators if supported | CPU cycles/row, vector batches, throughput, spill |
| Mixed workload | Concurrent ingestion and dashboards | Read/write p95/p99, total throughput, resource saturation |

### 13.2. Correctness checks

Compression and batch processing must never alter logical data. Pay special attention to:

- Decimals and floats: avoid rounding errors from type changes or reordered operations.
- Timestamps: preserve timezones and sub-second precision.
- NULLs: never turn NULL into 0 or empty strings when encoding.
- Duplicates: batch retries must not duplicate events.
- Ordering: if a pipeline depends on order, use explicit sequence/version fields rather than assuming batch order.
- Late-arriving data: delayed records must update the right partitions or aggregates.
- Partial failures: partially committed batches need checkpoints for safe resumption.

## 14. Common Misconceptions

- **“Stronger compression is always faster.”** Compression lowers I/O but raises decode CPU; identify the bottleneck first.
- **“A high compression ratio proves queries are fast.”** Measure bytes read, decode cost, CPU, and actual latency.
- **“A column store is always better than a row store.”** Column stores suit scans/aggregates; row stores usually suit row-level updates and lookups.
- **“Dictionary encoding suits every column.”** High-cardinality or rapidly changing columns can make dictionaries expensive.
- **“RLE does not depend on data ordering.”** RLE excels when identical values appear consecutively; clustering can lengthen runs.
- **“Bigger batches are always better.”** Overly large batches increase memory, WAL, lock duration, rollbacks, and latency.
- **“Application batching equals vectorized execution.”** Batching groups requests; vectorization is how the query engine executes operators.
- **“SIMD is automatically used for every query.”** Only supported operators and data types leverage SIMD.
- **“Vectorized execution needs no memory limits.”** Large batches and operator state can still cause memory pressure or spills.
- **“Core PostgreSQL is a columnar engine.”** Default heap storage is row-oriented; TOAST compression does not make a heap a column store.
- **“Adding partitions automatically speeds up scans.”** Predicates enabling pruning and an appropriate partition layout are required.
- **“Benchmarking one query is enough.”** Measure concurrent read/write load, cache states, and representative concurrency.
- **“Constraints can be dropped to load faster.”** Bulk loads need equivalent data validation and integrity guarantees.

## 15. Compression, Batching, and Vectorization Checklist

- [ ] Determined whether the workload leans toward scans/aggregates or row-level lookups/updates.
- [ ] Selected row store, column store, or hybrid model based on query patterns.
- [ ] Analyzed cardinality, entropy, and per-block data distribution.
- [ ] Tested suitable encodings such as dictionary, RLE, delta, or bit packing.
- [ ] Measured compressed size, decode throughput, CPU, and bytes read.
- [ ] Checked data skipping, partition pruning, and blocks actually read.
- [ ] Chosen batch size via benchmarking, bounding memory and transaction duration.
- [ ] Considered `COPY`/bulk load, staging, deduplication, and idempotency.
- [ ] Distinguished application-layer batching from engine-level vectorized execution.
- [ ] Confirmed which operators actually run vectorized/SIMD using engine tools.
- [ ] Checked pipeline boundaries, late materialization, and temp spills.
- [ ] Benchmarked mixed workloads for p95/p99, throughput, CPU, memory, I/O, and WAL.
- [ ] Cross-checked data correctness after compression, batching, and retries.
- [ ] Prepared a rollback plan and post-deployment monitoring.

## Conclusion

Data compression reduces storage bytes and I/O but requires CPU for decoding. Columnar layouts combining dictionary, RLE, delta, bit packing, and codecs can be especially effective for analytical data with suitable structure and distribution. Batching reduces round trips and fixed overhead during ingestion or processing, though oversized batches increase memory, WAL, lock duration, and rollback scope. Vectorized execution processes multiple values together, reducing operator overhead and potentially leveraging SIMD, while effectiveness depends on the engine, data types, and operators.

Choose techniques based on measured bottlenecks. Measure compression ratios alongside decode costs, tune batch sizes for throughput and latency, confirm vectorized paths via execution profiles, and benchmark mixed read/write workloads. A change is beneficial only when it improves overall performance while preserving correctness, recoverability, and system resource limits.
