# Measuring Data Scanned vs. Data Actually Used

A query returns 20 records, yet to produce them the system may have read gigabytes from disk, decompressed unneeded columns, pulled cache lines full of cold data into the CPU, and allocated millions of temporary objects. A loop updating `Position` and `Velocity` might also touch bloated objects holding images, metadata, and components unused by motion math. **Few records returned does not prove the system processed little data.**

In **Data-Oriented Programming (DOP)**, a central diagnostic question is:

> **At each layer of the data path, how many bytes/elements are actually scanned, loaded, decoded, or transferred; and how many of those bytes/elements are required for a correct result?**

This topic belongs to the **Diagnostics** chapter of the **DATA_ORIENTED_PROGRAMMING** module. The module puts data and contracts first, curbs uncontrolled mutable state, separates processing from representation, and evaluates the impact of **memory layout, locality, ECS, batching, and SIMD**. When measuring data scanned, the goal is not merely plotting "fewer bytes," but pinpointing **which layer does redundant work**, verifying safe changes, and proving gains via metrics/benchmarks preserving semantics.

**Core thesis:** "bytes scanned" has no single meaning. Bytes requested at an API, logical column bytes, decompressed bytes, cache-line traffic, DRAM bus transfers, and physical SSD reads are **different quantities**. Dividing across mismatched layers produces meaningless amplification ratios.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **rows examined, rows retained, columns projected, logical bytes touched, physical I/O, cache-line traffic, DRAM traffic, and bytes returned**.
2. Define a **read/scan amplification** ratio with explicit numerator, denominator, scope, and units.
3. Estimate data touched vs. data needed for results using **row counts, row widths, selectivity, and column counts**.
4. Recognize **AoS scanning cold fields**, sparse access, SoA, columnar scans, and ECS archetypes/chunks in terms of byte traffic.
5. Design **predicate-first filtering**, column projection, late materialization, and batch execution without breaking business logic.
6. Write a TypeScript/Node.js example comparing an eager-materialization pipeline against a conditional-read pipeline, with **logical counters** and correctness checks.
7. Know which numbers can be measured via application counters vs. which require **query plans, profilers, or hardware counters**.
8. Explain the effects of cache lines, cache hits, prefetching, compression, index scans, memory mapping, and network transfer.
9. Avoid double-counting bytes across layers, inferring RSS from logical payloads, or equating one cache miss with one disk read.
10. Build a repeatable measure–hypothesis–change–re-measure diagnostic workflow.

## 2. A Story: Small Report, Huge Data Path

Suppose we want total amount for **paid orders within one tenant and time window**, grouped by customer. Each record holds:

| Field | Content | Needed for this illustrative calculation? |
|---|---|---|
| `tenant_id` | Authorized scope | Yes, for filtering and authorization. |
| `status` | Paid, pending, cancelled | Yes, for filtering. |
| `created_at` | Creation timestamp | Yes, for filtering. |
| `customer_id` | Group key | Yes, for grouping. |
| `amount_cents` | Integer amount in smallest unit | Yes, for SUM. |
| `memo` | Long notes | No. |
| `shipping_address` | Delivery address | No. |
| `metadata_json` | Varied metadata | No. |
| `document_blob` | Attached document | No. |

If the application issues `SELECT *`, materializes every row into full objects, and ends up using only customer ID and amount, network/heap traffic can vastly exceed the payload needed for the sum.

However, **you cannot conclude the DB definitely read every BLOB byte from disk**. A row store may store large values out-of-line; an index may satisfy part of the query; caches and column stores behave differently. So start by asking **"where are we measuring?"**

## 3. Map of Data Layers: One Query, Many Measurements

~~~mermaid
flowchart TD
    A["SSD / object store: physical bytes read"] --> B["Page cache / buffer pool"]
    B --> C["Decompression, decoding, column scan"]
    C --> D["Predicate + projection + join"]
    D --> E["Row/column batches in runtime"]
    E --> F["CPU caches / DRAM traffic"]
    D --> G["Aggregate and result rows"]
    G --> H["Encode / network bytes"]
    H --> I["Application decode and used results"]
~~~

Each edge can differ in **units, pass counts, compression, caching, reuse, and copies**. There is no universal formula like "total bytes scanned = disk bytes + DRAM bytes + network bytes" when those layers describe **the same data traversing multiple stages**.

| Measurement layer | Illustrative metric | What it does **not** mean |
|---|---|---|
| Query logic | Rows examined / rows emitted | Physical pages read. |
| Projection | Columns / payload bytes needed | CPU fetched that exact byte count. |
| Database buffers | Pages/blocks hit or read | Every hit reads SSD, or every read hits physical disk. |
| File/storage | Compressed bytes read/decompressed | Decompressed byte count. |
| App JVM/V8 | Objects/bytes allocated, heap retained | Bytes crossing the DRAM bus. |
| CPU cache | Cache lines, misses, refills (per counter) | All fetched bytes are useful to computation. |
| Memory controller | DRAM read/write traffic (if measurable) | File bytes read from disk. |
| Network | Bytes sent/received | CPU-processed bytes or disk bytes. |
| Result | Bytes returned / rows produced | Total work done to produce the result. |

**Reporting rule:** always state **metric name + layer + unit + measurement method + time scope**. Saying "the app materializes ~120 MB of intermediate payloads per request per schema" differs sharply from "the CPU read 120 MB from DRAM."

## 4. What Is "Data Actually Used"?

There is no single way to count without stating the goal:

1. **Result payload:** values appearing in the final output.
2. **Computation payload:** values genuinely needed to compute the correct result, including fields for predicates and joins.
3. **Selected-row payload:** output columns for rows passing predicates.
4. **Validation/security payload:** IDs, tenants, schemas/versions, or checksums required to enforce contracts even if absent from output.
5. **Operational payload:** metadata needed for recovery, auditing, transactions, or consistency.

For summing paid orders:

- `status` on rejected rows **is still needed** to decide rejection.
- `tenant_id` may be **mandatory** for authorization policy.
- `amount_cents` on pending rows is usually unnecessary for a paid SUM.
- `memo` is unused by the sum, yet **may be required** by a separate validation step if part of the published contract.

Thus, "absent from output" **does not mean** "safe to drop from the whole pipeline." To measure wasted work, separate **contract-mandated work** from **data carried along incidentally by layout/implementation**.

### Rule for documenting definitions alongside numbers

Example:

> `Result-driving payload = 16 × qualifying record count`, covering two fields `x` and `vx`, excluding `status` bytes read for filtering. This is a **logical analytical metric**, not DRAM bytes.

When an aggregate returns a single 8-byte sum, using "8 output bytes" as the denominator for scanning millions of records produces a huge ratio that **fails to separate mandatory scanning from wasted scanning**. Pick a denominator matching the engineering question.

## 5. Useful Ratios When Interpreted Properly

Let:

- `B_scan`: bytes at a **defined measurement layer**, e.g., logical column bytes read.
- `B_needed`: **required** payload bytes under an explicit definition.
- `R_scan`: rows examined.
- `R_keep`: rows kept after filtering.
- `B_output`: encoded final result bytes.

A **read/scan amplification** ratio can be defined as:

\[
A_{\text{scan}}=\frac{B_{\text{scan}}}{B_{\text{needed}}}.
\]

And **payload utilization efficiency**:

\[
U_{\text{payload}}=\frac{B_{\text{needed}}}{B_{\text{scan}}}.
\]

**Use these two ratios only when numerator and denominator measure compatible quantities** (e.g., same logical byte layer and same scope). If the denominator is 0, the ratio is **undefined** — never write "0% efficiency" or "∞×" without explanation.

A separate metric for row selection:

\[
s=\frac{R_{\text{keep}}}{R_{\text{scan}}}
\]

is called **selectivity** under the kept-fraction convention (some texts invert the term; always state your definition).

**Note:** `A_scan = 10×` does not mean "optimizing will yield a 10× speedup." I/O involves compression, page granularity, vectorization, cache reuse, CPU overhead, parallelism, and aggregation; only part of any byte reduction may lie on the critical path.

## 6. Numeric Example: 5 Million Rows and Cold Columns

Assume a **hypothetical model**, not measurements from a specific DBMS:

- `N = 5,000,000` rows.
- Full logical record width `W_full = 240` bytes/row.
- Predicate fields width `W_pred = 16` bytes/row.
- Value fields used only after filtering `W_value = 16` bytes/row.
- Selectivity `s = 8%`, so `R_keep = 400,000` rows.

If always materializing full records:

\[
B_{\text{wide}}=N\times W_{\text{full}}
=5{,}000{,}000\times240
=1{,}200{,}000{,}000\ \text{bytes}.
\]

If an engine can scan **only predicate fields** for all rows and read value fields only for selected rows, minimum modeled logical payload is:

\[
B_{\text{narrow}}
=N W_{\text{pred}}+sN W_{\text{value}}
=5{,}000{,}000\times16+400{,}000\times16
=86{,}400{,}000\ \text{bytes}.
\]

Ratio between the two models:

\[
\frac{B_{\text{wide}}}{B_{\text{narrow}}}
\approx13.89.
\]

The figure **13.89× is a modeled logical payload ratio**, **not a measured speedup**, nor physical bytes guaranteed to be read from SSD. Row stores or out-of-line fields behave differently; compressed columnar formats differ between on-disk and decompressed bytes.

### Count what predicates require too

Do not treat `400,000 × 16` as the entire "necessary bytes": the 400,000 qualifying rows **cannot be identified** unless the system evaluates predicates on rejected rows somehow (index, metadata, scan, or filter). In the narrow model, `N × W_pred` **is still necessary work** under that scan strategy.

## 7. AoS: Stride, Cold Fields, and Locality

Suppose runtime data uses Array of Structures:

~~~cpp
struct Entity {
    double x;
    double y;
    double vx;
    double vy;
    unsigned char health;
    // Other metadata and fields...
};

for (const Entity& e : entities) {
    sum += e.x + e.vx * dt;
}
~~~

This loop **only references** `x` and `vx` in source. If each struct has a large size/stride, needed fields sit scattered across different cache lines.

In Structure of Arrays:

~~~cpp
struct World {
    std::vector<double> x;
    std::vector<double> vx;
    // Other columns stored separately.
};

for (std::size_t i = 0; i < world.x.size(); ++i) {
    sum += world.x[i] + world.vx[i] * dt;
}
~~~

The two columns scan sequentially, potentially improving **spatial locality** when a kernel needs only two of many fields.

### Never say "AoS definitely reads every byte of the struct"

CPUs load **cache lines** at hardware/cache-hierarchy granularity; there is no rule forcing reads of every field just because they share a struct. A compiler may emit loads only for those two fields, yet **the cache-line fill brings in neighboring bytes sharing the same line**.

For object graphs in JVM/JavaScript, each object also carries headers, references, heap placement, and GC metadata depending on runtime. You cannot take C++ `sizeof` and apply it directly as the cost of a JavaScript object.

## 8. A Cache-Line Example: 64 Bytes as an Illustration, Not a Universal Constant

Many modern systems commonly use **64-byte** cache lines, yet **not every CPU/cache is identical**. For illustrative arithmetic:

- Each AoS record has a 64-byte stride, aligned cleanly.
- The kernel uses one 8-byte field `x` per record.
- Records are scanned sequentially without touching other fields.

When filling a 64-byte line containing `x`, only 8 bytes are **direct computation payload**:

\[
U_{\text{line,payload}}=\frac{8}{64}=12.5\%.
\]

With a dense `double[]` column, one 64-byte cache line holds **8 `double` values**. If all are used, cache-line payload utilization approaches 100% in the ideal model.

**Additional caveats:** cache hits, prefetching, alignment, load instructions, reuse, cache compression (if any), which cache level already holds the line, and thread contention. The 12.5% figure **does not mean the CPU always reads 8× more DRAM** in every case. If data is already hot in cache, DRAM traffic differs substantially.

### The reverse case

If each operation needs **all fields of an entity** together, AoS can serve data well: a single cache line or two delivers all needed fields without jumping across many separate columns. What matters is the **access pattern**, not the AoS/SoA label.

## 9. Three Ways of Talking About One Memory Read

| Statement | Accurate interpretation |
|---|---|
| "Load 8 bytes of `x`" | Logical instruction/access path requests an 8-byte value. |
| "Fill a cache line" | A cache level receives a line at hardware granularity larger than 8 bytes. |
| "Read from DRAM" | Data crosses the memory controller; affected by caches and hardware prefetching. |

Counting `x[i]` accesses in code **does not tell you cache misses**. Counting cache misses **does not tell you SSD bytes**. And `perf stat` or a profiler is just **one measurement tool with its own event definitions and limits**.

### Data can be read many times yet fetched from RAM once

If an array fits in cache:

~~~text
iteration 1: reads x[i] and brings cache lines into cache
iteration 2: rereads x[i], likely cache hit
iteration 3: rereads x[i], likely cache hit
~~~

Logical reads rise with every loop pass while DRAM traffic does not scale proportionally. Never divide `N × 8 × passes` by hardware DRAM bytes and conclude one counter is "wrong." **They measure two different things.**

## 10. Predicate First, Values After: Avoid Reading Costly Columns Needlessly

In a pipeline scanning primitive columns:

~~~text
status[]       ─┐
                ├─> evaluate qualifying predicate
positionX[]   ─┘
                       |
                       v
              only qualifying rows
                       |
                       v
                read velocityX[]
                       |
                       v
                  add to result
~~~

If code reads `velocityX[i]` for every row before checking that `status[i]` is pending, that is an opportunity to drop **unnecessary logical reads** (provided no mandatory side effect or validation applies).

### Two versions of the logic

~~~typescript
// A: prepare all three values before the predicate.
const s = statuses[i];
const p = positions[i];
const v = velocities[i];
if (s === 1 && p >= threshold) {
  sum += p + v * dt;
}

// B: read velocity only for qualifying rows.
if (statuses[i] !== 1) continue;
const p = positions[i];
if (p < threshold) continue;
sum += p + velocities[i] * dt;
~~~

**Do not infer machine code solely from source structure:** compilers/JITs may automatically defer or sink the load of `v` in A because `v` is unused on rejected rows. Proving **physical traffic dropped** requires measuring with appropriate tooling, not counting source load lines.

### When early filtering is invalid

- If reading `velocity` carries an independent validation obligation for **every row**, skipping it alters error behavior.
- If predicates have side effects, changing evaluation count or order alters semantics.
- Arbitrarily reordering around `LEFT JOIN`, `HAVING`, `LIMIT`, or window queries can change results.
- If tenant filtering happens too late, unauthorized data may already cross security boundaries.

**Eliminate bytes only when they are truly unneeded by contracts and security boundaries.**

## 11. Column Projection and Early Filtering in SQL

A query pulling unnecessary data:

~~~sql
-- Easily ships far too many fields to the application.
SELECT *
FROM orders
WHERE tenant_id = $1
  AND status = 'paid'
  AND created_at >= $2;
~~~

If the program only groups by customer and sums, let the DB aggregate:

~~~sql
-- Parameters $1/$2 are bound via driver, never raw SQL concatenation.
SELECT customer_id,
       COUNT(*) AS paid_orders,
       SUM(amount_cents) AS total_cents
FROM orders
WHERE tenant_id = $1
  AND status = 'paid'
  AND created_at >= $2
GROUP BY customer_id;
~~~

The application receives **group count** instead of every qualifying row, slashing network bytes. Even so, the SQL engine may still scan many rows to compute the sum. **Fewer bytes returned does not prove the DB read less disk or fewer CPU bytes.**

### Dropping columns vs. dropping rows

**Projection / column pruning:** keep `memo`, `metadata`, or BLOBs out of operators that do not need them.

**Predicate pushdown:** filter tenant/status/time at the earliest layer where semantics remain identical.

**Aggregation pushdown:** group and sum at the source rather than shipping individual rows to the client.

Each technique reduces **a different kind of traffic**. Inspect row counts, bytes read, and bytes returned at their respective layers.

## 12. Row Stores, Column Stores, and Indices Behave Differently

| Organization | What it can help with | What to measure |
|---|---|---|
| Row-oriented table | Accessing most fields of a few rows, key lookups. | Page reads/hits, heap fetches, network bytes. |
| Columnar format | Reading a few columns across many rows, homogeneous compression. | Column chunks read, compressed/decompressed bytes. |
| Covering / index-only access | Serving query fields directly from index under valid conditions. | Index pages, heap fetches, actual plan. |
| Partitioned data | Skipping data regions that cannot match the predicate. | Partitions/files/row groups skipped. |
| Memory-mapped file | Access via page mapping, lazy faults/page cache. | Page faults, resident set, actual I/O. |
| In-memory SoA | Scanning contiguous primitive columns. | CPU cache/memory traffic, cycles, allocations. |

`SELECT customer_id` on a row store **does not mean the database reads only that column's bytes from SSD**: pages hold entire rows, and indices may or may not help. Conversely, a column store may read only needed column chunks yet **must decompress an entire block** even to use a handful of rows.

### Index scans are not always faster than sequential scans

For a predicate selecting 95% of rows, a sequential scan can beat traversing an index and fetching scattered heap pages. An index cuts **rows searched** in some workloads while increasing **random I/O, CPU, memory footprint, and write amplification** in others.

**Never conclude "few rows returned → use an index."** Inspect data distribution, query plan, page-level I/O, and actual execution time.

## 13. Row Groups and Predicate Pushdown in Analytical Files

In columnar formats with per-row-group metadata:

~~~text
File 1
  Row group A: created_at min=Jan 01, max=Jan 31
  Row group B: created_at min=Feb 01, max=Feb 28
  Row group C: created_at min=Mar 01, max=Mar 31

Query: created_at in March
  -> can skip A and B if metadata is accurate
  -> read needed columns of C
~~~

Conditions to verify:

1. Are min/max/statistics present and applied with matching data types and timezones?
2. Is the predicate expressed in a range form the engine understands?
3. Do false positives still force reading some row groups?
4. How do compression, encoding, and bloom filters affect skipping?
5. Do large vs. small row groups alter metadata overhead and pruning granularity?

**"Skipped 9/10 row groups" does not automatically mean skipping 90% of bytes**, because row groups vary in size, column widths, and compression ratios. Report both **skipped groups and actual bytes read** when tooling provides them.

## 14. Selection Vectors, Bitmaps, and Data Actually Carried Forward

A batch-processing engine can store **indices of matching rows** instead of copying full records:

~~~text
status:          [1, 0, 1, 1, 0, 1, 0, 1]
x:              [8, 2, 5, 9, 1, 4, 7, 6]
predicate:       status=1 AND x>=6
selection idx:  [0, 3, 7]
~~~

Suppose `vx[]` is needed only after filtering. The engine can process just `vx[0]`, `vx[3]`, and `vx[7]` via the selection vector.

| Selection representation | Illustrative payload bytes | Tradeoff |
|---|---|---|
| `Uint32Array` of K indices | `4K` bytes, excluding capacity/metadata. | Good when few rows pass; uses gather access by index. |
| N-bit bitmap | Roughly `N/8` payload bytes, plus alignment/metadata. | Easy to combine masks; must locate set bits. |
| Contiguous range `[begin, end)` | One pair of indices per span. | Efficient on clustered/sorted data; poor for scattered matches. |
| Fused filter+aggregate | May need no selection buffer. | Unsuitable if downstream operators reuse the same selection. |

### Do not allocate a buffer larger than the savings

If `N = 1,000,000` and only 10 rows pass, allocating `Uint32Array(1_000_000)` and returning `subarray(0, 10)` can pin a **4 MB backing buffer** for a 10-element view. Views share buffers; they do not copy.

Alternatively, use a batch-sized selection buffer (e.g., 4,096 indices) reused per batch, or aggregate immediately when a row passes if no downstream selection is needed.

**Logical bytes saved does not automatically equal reduced peak memory.** Account for **lifetimes, capacities, retained backing buffers**, and control metadata overhead.

## 15. Setting the Contract for the Node.js Example: Scanning `status`, `x`, and `vx`

The example has three columns:

- `status: Uint8Array`, one byte per element, `1` = active, `0` = inactive.
- `x: Float64Array`, eight bytes per element, coordinate.
- `vx: Float64Array`, eight bytes per element, velocity.

We compute:

\[
S=\sum_{\substack{i:\ status_i=1\\x_i\ge q}}
(x_i+v_{x,i}\Delta t),
\]

while counting selected rows, where `q` is the position threshold. Two processing paths:

1. **Eager materialization:** build an object for **every** row containing ID, status, x, and vx; then filter and sum.
2. **Conditional streaming scan:** read `status` first, read `x` if active, read `vx` only if above threshold; aggregate directly.

For measurement, we separate the **logical byte-read model** from wall-clock timing. In the model:

| Field | Payload/element |
|---|---:|
| ID `Uint32`, used only in the wide-materialization path | 4 bytes |
| Status `Uint8` | 1 byte |
| `x`, `Float64` | 8 bytes |
| `vx`, `Float64` | 8 bytes |

Thus, the eager version models **21 payload bytes/row**, whereas conditional scan models:

\[
B_{\text{conditional}}=N\times1+
N_{\text{active}}\times8+
N_{\text{selected}}\times8.
\]

Payload of the two values used directly in the sum per selected row:

\[
B_{\text{result-driving}}=N_{\text{selected}}\times(8+8).
\]

**Crucial distinction:** this is **logical payload accounting**. It does not measure object overhead, cache lines, DRAM transfers, disk reads, or loads hoisted/eliminated by the JIT. Counting `x` in `B_result-driving` reports **bytes of values participating in the formula**, even though `x` was loaded earlier to evaluate the full predicate.

## 16. Node.js: Deterministic Input Generation and Contract Verification

The `javascript` snippets in Sections 16–20 can be concatenated in order into `scan-diagnostics.mjs` and run with `node scan-diagnostics.mjs` on modern Node.js.

~~~javascript
import { performance } from "node:perf_hooks";

const N = 240_000;
const DT = 0.125;
const THRESHOLD = 40;

let seed = 0x31415927;
function nextU32() {
  seed ^= seed << 13;
  seed ^= seed >>> 17;
  seed ^= seed << 5;
  return seed >>> 0;
}

const columns = {
  id: new Uint32Array(N),
  status: new Uint8Array(N),
  x: new Float64Array(N),
  vx: new Float64Array(N)
};

for (let i = 0; i < N; i++) {
  columns.id[i] = i + 1;
  // Roughly 2 out of 10 random values active;
  // exact 20% split is not guaranteed on this sample.
  columns.status[i] = nextU32() % 10 < 2 ? 1 : 0;
  columns.x[i] = ((nextU32() % 2001) - 1000) / 4;
  columns.vx[i] = ((nextU32() % 201) - 100) / 8;
}

function validateColumns(c) {
  const n = c.id.length;
  if (!(c.id instanceof Uint32Array) ||
      !(c.status instanceof Uint8Array) ||
      !(c.x instanceof Float64Array) ||
      !(c.vx instanceof Float64Array) ||
      c.status.length !== n ||
      c.x.length !== n ||
      c.vx.length !== n) {
    throw new Error("Missing or mismatched column lengths");
  }
  for (let i = 0; i < n; i++) {
    if (c.id[i] !== i + 1 ||
        (c.status[i] !== 0 && c.status[i] !== 1) ||
        !Number.isFinite(c.x[i]) ||
        !Number.isFinite(c.vx[i])) {
      throw new Error("Input violates example contract");
    }
  }
}

validateColumns(columns); // Validate once before timing.
~~~

**Stated limitations:**

- Deterministic PRNG is for benchmark data generation only, not cryptographic security.
- ID equals `i + 1` only **within this immutable test dataset**; in an ECS using swap-remove, never treat row index as a persistent ID.
- Dataset validity is **checked prior to timing**; the conditional path is allowed to skip reading ID because this sum contract does not use ID once the source is validated.
- A system accepting untrusted data must enforce lengths, valid IDs, and numeric types **at the input boundary**; never omit validation just to trim kernel bytes.
- `Uint32Array` holds IDs for small N; it does not represent every ID type in real systems.

## 17. Node.js: Eager Materialization Before Filtering

~~~javascript
function queryEager(c, threshold, dt) {
  const n = c.id.length;
  const materialized = new Array(n);

  // Intentionally build a full object per row.
  for (let i = 0; i < n; i++) {
    materialized[i] = {
      id: c.id[i],
      status: c.status[i],
      x: c.x[i],
      vx: c.vx[i]
    };
  }

  let sum = 0;
  let count = 0;
  for (const row of materialized) {
    if (row.status !== 1 || row.x < threshold) continue;
    sum += row.x + row.vx * dt;
    count++;
  }
  return { sum, count };
}
~~~

Creating `materialized[]` guarantees at the **algorithm's logical representation level** that all fields of every row are placed into objects, even though many rows are later discarded.

Costs arise from:

- Reading all columns to build objects.
- Allocating the reference array and objects (subject to JIT optimizations).
- Applying the predicate in a second pass over materialized objects.
- Keeping intermediate objects alive until aggregation finishes.

**Never call `21N` actual heap usage**: beyond payload, there are array element backing storage, object headers/field representations, and allocator overhead; V8 can also optimize or alter structures. Use heap profilers/allocation tools to measure rather than estimating from typed-array widths.

## 18. Node.js: Conditional Scan and Fused Processing

~~~javascript
function queryConditional(c, threshold, dt) {
  let sum = 0;
  let count = 0;

  for (let i = 0; i < c.status.length; i++) {
    if (c.status[i] !== 1) continue;

    const pos = c.x[i];
    if (pos < threshold) continue;

    sum += pos + c.vx[i] * dt;
    count++;
  }
  return { sum, count };
}

function queryReference(c, threshold, dt) {
  // Independent traversal style compared to wide materialization.
  // Oracle goal: clear semantics, not optimization.
  const chosen = [];
  for (let i = 0; i < c.id.length; i++) {
    const status = c.status[i];
    const pos = c.x[i];
    const vel = c.vx[i];
    if (status === 1 && pos >= threshold) {
      chosen.push([c.id[i], pos + vel * dt]);
    }
  }
  return {
    count: chosen.length,
    sum: chosen.reduce((total, row) => total + row[1], 0)
  };
}

function assertSame(a, b) {
  if (a.count !== b.count ||
      !Number.isFinite(a.sum) ||
      !Number.isFinite(b.sum) ||
      Math.abs(a.sum - b.sum) >
        1e-12 * Math.max(1, Math.abs(a.sum), Math.abs(b.sum))) {
    throw new Error("Numeric mismatch or non-equivalent row set");
  }
}

const expected = queryReference(columns, THRESHOLD, DT);
assertSame(expected, queryEager(columns, THRESHOLD, DT));
assertSame(expected, queryConditional(columns, THRESHOLD, DT));
~~~

Here both pipelines visit qualifying rows **in the same order** using identical binary64 arithmetic, so floating-point divergence stays tiny. The tolerance in `assertSame` is a numeric check for this exercise, **not an error contract suitable for every application**.

### Why a sum oracle is insufficient for every bug

A sum remains unchanged even if velocities are swapped across IDs:

\[
\sum_i(x_i+v_i\Delta t)
=\sum_i x_i+\Delta t\sum_i v_i.
\]

Therefore, if a benchmark moves from computing a sum to **updating per-entity state**, add property tests comparing **outputs keyed by persistent ID**. Defeating DCE and counting bytes do not prove correct entity mapping.

## 19. Node.js: Logical Counters Separated from the Timed Region

To learn **how many rows passed each predicate**, count in a separate pass. Placing counters inside a hot kernel can distort JIT, register pressure, branching, and timing; keep **logical diagnostics** separate from latency timing in this experiment.

~~~javascript
function logicalAccounting(c, threshold) {
  const n = c.id.length;
  let active = 0;
  let selected = 0;

  for (let i = 0; i < n; i++) {
    if (c.status[i] !== 1) continue;
    active++;
    if (c.x[i] >= threshold) selected++;
  }

  const eagerPayloadBytes = n * (4 + 1 + 8 + 8);
  const conditionalPayloadBytes =
    n * 1 + active * 8 + selected * 8;
  const selectedValueBytes = selected * (8 + 8);

  return {
    rowsExamined: n,
    rowsActive: active,
    rowsSelected: selected,
    selectivity: n === 0 ? null : selected / n,
    eagerPayloadBytes,
    conditionalPayloadBytes,
    selectedValueBytes,
    modeledReadReduction:
      conditionalPayloadBytes === 0 ? null :
      eagerPayloadBytes / conditionalPayloadBytes,
    // Can exceed 1 under other definitions;
    // here compares selected payload against full payload.
    selectedPayloadFraction:
      eagerPayloadBytes === 0 ? null :
      selectedValueBytes / eagerPayloadBytes
  };
}

const logical = logicalAccounting(columns, THRESHOLD);
console.log("Logical accounting:", logical);
~~~

**Reading the output fields properly:**

- `rowsExamined`: rows whose status was checked, not necessarily rows from disk.
- `rowsActive`: rows passing the status predicate.
- `rowsSelected`: rows passing both status and `x` threshold.
- `eagerPayloadBytes`: schema-based bytes across columns materialized into wide objects.
- `conditionalPayloadBytes`: bytes under the **logical load plan** of the conditional loop.
- `selectedValueBytes`: `x`/`vx` payload of rows contributing to the result.
- `modeledReadReduction`: ratio between two **logical payload** models, not a speedup.

A CPU cache line holds multiple elements, and the JIT can relocate loads. Therefore **never label these fields `actualDRAMBytes` or `ssdBytesRead`**.

### A common double-counting error when summing payloads

`selectedValueBytes` **already includes `x` of selected rows** counted in `conditionalPayloadBytes`; never compute:

~~~text
wrongTotal = conditionalPayloadBytes + selectedValueBytes
~~~

as "total bytes read." That double-counts `x`/`vx` used in the output. Treat `selectedValueBytes` as **a slice of logical payload** for computing ratios, not an extra traffic layer.

## 20. Node.js: Timing Without Counters Inside Hot Loops

~~~javascript
function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
}

const WARMUP = 6;
const REPEATS = 4;
const ROUNDS = 7;
let sink = 0;

function sample(fn) {
  const start = performance.now();
  for (let i = 0; i < REPEATS; i++) {
    const value = fn(columns, THRESHOLD, DT);
    sink += value.sum + value.count * 1e-9;
  }
  return (performance.now() - start) / REPEATS;
}

// Warm up both kernels without measuring initial runs.
for (let i = 0; i < WARMUP; i++) {
  assertSame(expected, queryEager(columns, THRESHOLD, DT));
  assertSame(expected, queryConditional(columns, THRESHOLD, DT));
}

const eagerSamples = [];
const conditionalSamples = [];
for (let round = 0; round < ROUNDS; round++) {
  if (round % 2 === 0) {
    eagerSamples.push(sample(queryEager));
    conditionalSamples.push(sample(queryConditional));
  } else {
    conditionalSamples.push(sample(queryConditional));
    eagerSamples.push(sample(queryEager));
  }
}

assertSame(expected, queryEager(columns, THRESHOLD, DT));
assertSame(expected, queryConditional(columns, THRESHOLD, DT));

console.log("Eager median ms/query:",
            median(eagerSamples));
console.log("Conditional median ms/query:",
            median(conditionalSamples));
console.log("Eager all samples:", eagerSamples);
console.log("Conditional all samples:", conditionalSamples);
console.log("Sink:", sink);
~~~

**Run command:**

~~~bash
node scan-diagnostics.mjs
~~~

**This experiment compares two pipelines from input columns to reduction**, differing by more than just logical field reads:

- Eager **materializes an object array**, while conditional does not.
- Timing differences can come from object allocations, GC, JIT, pass count, caches, and other operations.
- `logicalAccounting` is a **model**, not hardware counters; measured time is a **runtime observation**. View both side by side to form hypotheses.
- `sink` is accumulated and printed after timing, and outputs are verified outside timed loops. That reduces dead-code elimination risk, though **it does not prevent valid JIT optimizations**.
- Alternating order reduces ordering bias; single-process warm-up does not guarantee stability across processes and thermal states.
- Faster execution here **does not prove SoA always beats AoS**, since both read the same source typed arrays while eager adds wide object construction.

### How to isolate the effects?

Run at least three variants:

1. **Same SoA, different load order:** conditional scan vs. loading all values eagerly, checked with a profiler because compilers can sink loads.
2. **Pre-built AoS vs. pre-built SoA:** excluding conversion, two kernels performing identical arithmetic.
3. **End-to-end:** real source data → parse/validate → layout → kernel → encode/commit.

Comparing the theoretical ratio in `logicalAccounting` against pipeline timings alone **is not enough to assign causation**.

## 21. Should You Count Bytes Inside Hot Loops?

Sometimes direct instrumentation is needed to verify logical decisions hard to infer from static inspection, such as:

- Row groups actually skipped.
- Records passing each stage.
- Compressed and decompressed bytes per block.
- Buffers allocated vs. reused.
- Batches spilled to disk.

Yet **how you place counters affects measurements**:

~~~typescript
for (const row of input) {
  diagnostics.rowsExamined++;
  diagnostics.bytesModeled += logicalRowWidth(row);
  // Business condition...
}
~~~

Counting per row adds writes, branches, and cache traffic to the hot loop. Alternatives:

1. Count **per batch** (known row count, length/byte totals).
2. Read **built-in engine/DBMS counters**.
3. Run a separate **diagnostic build** and disclose overhead.
4. Use **sampling** if counters are expensive, stating error bounds.
5. Instrument during profiling passes, then verify timings uninstrumented.

**Separate directly observed counters from formula-based estimates.** If `bytesModeled = rows × assumedWidth`, it remains modeled bytes even if incremented at runtime.

## 22. PostgreSQL: Reading Query Plans for Rows and Pages Touched

With PostgreSQL, a common inspection tool is:

~~~sql
-- Illustrative: EXPLAIN ANALYZE actually executes the query.
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id,
       COUNT(*) AS paid_orders,
       SUM(amount_cents) AS total_cents
FROM orders
WHERE tenant_id = 42
  AND status = 'paid'
  AND created_at >= TIMESTAMPTZ '2026-11-01T00:00:00Z'
GROUP BY customer_id;
~~~

**Caution:** `EXPLAIN (ANALYZE)` **executes** the query. In production, verify permissions, load budget, and safety; never run it carelessly on write statements or massive queries.

Key values to inspect:

| Plan/metric | Question |
|---|---|
| `actual rows` per node | How many rows actually flowed through each operator? |
| `Rows Removed by Filter` | How many rows were read/examined yet discarded? |
| `Seq Scan` / `Index Scan` / `Bitmap Heap Scan` | Which access path did the planner choose? |
| `Index Only Scan` / `Heap Fetches` | Did it truly avoid heap fetches under current visibility? |
| `Buffers: shared hit/read` | How many blocks did the node touch via buffer/cache paths? |
| `temp read/written` if present | Did sorts/hash aggregates spill to temporary storage? |
| Sort/Aggregate memory | Did group cardinality push memory usage high? |
| Estimated vs. actual rows | Are planner statistics/selectivity badly skewed? |
| Execution time | Actual runtime in the test environment, not just byte counts. |

**Do not take `shared hit + read`, multiply by 8 KiB, and call it "SSD bytes."** A buffer hit is already in PostgreSQL's shared buffers; a read may still be served from the OS page cache, and the same page can be touched multiple times. Block size depends on build/DBMS configuration and must be verified rather than assumed everywhere.

In PostgreSQL, `Buffers` counts blocks across node accounting rules with specific inclusion semantics across parent/child nodes. **Never blindly sum every node to report one physical read number.**

### Checking which layer projection actually helps

Compare the plan and numbers of:

~~~sql
SELECT *
FROM orders
WHERE tenant_id = 42 AND status = 'paid';
~~~

against:

~~~sql
SELECT customer_id, amount_cents
FROM orders
WHERE tenant_id = 42 AND status = 'paid';
~~~

Record network result size, planning/execution time, and page/heap accesses. If both scan the same row-store pages, **disk/page reads may barely change** even though network bytes and object decoding drop. That is an expected finding, not proof that projection is "useless."

## 23. Columnar Engines: Bytes Scanned and Bytes Returned Are Not Synonymous

A columnar analytics engine may report:

- Bytes scanned/billed (per service definition).
- Physical storage bytes read (often compressed).
- Logical/uncompressed bytes processed.
- Bytes shuffled between workers.
- Output rows.
- Slot-ms / CPU time or memory spill.

Do not assume these metrics agree. For example, a service may bill by **logical bytes of read columns**, while physical storage fetches **compressed blocks** and cache hits. "Bytes billed" can **differ from actual bytes transferred from SSD/cloud storage**.

### Example separating columns and rows

~~~text
10 million rows × 20 columns
Query only needs:
  WHERE status = 1
  SELECT customer_id, amount
~~~

Column pruning can skip decoding 17 unneeded columns, while the predicate still needs `status` and any contract-required columns. When chunks compress well, bytes on disk are much smaller than decoded data. Conversely, a many-to-many join can explode intermediate rows **after** a lean scan.

**Always inspect both inputs and intermediate operators**, not only initial scan bytes.

## 24. Linux Performance Counters and Hardware: Understanding Event Semantics

To investigate CPU/memory performance, tools like Linux `perf`, JVM profilers, vendor hardware tools, or sampling profilers are helpful.

**Illustrative command example, not a guarantee it runs on every host:**

~~~bash
# Run on Linux with perf_events permissions.
perf stat -e cycles,instructions,cache-references,cache-misses \
  -- ./your-benchmark
~~~

These counters:

- Depend on **architecture, kernel, hypervisor, permissions, and event mapping**.
- `cache-misses` is a generic metric, **not automatically DRAM reads**.
- Counts can be multiplexed/scaled and affected by other threads or processes.
- Require checking exact event names, user/kernel modes, process/thread scope, and PMU support.

Estimating **DRAM bandwidth/traffic** typically requires **memory-controller counters or specialized hardware-supported tools**; do not generalize `cache-misses × 64` as DRAM bytes.

### Why is `cache-misses × cacheLineSize` not always DRAM bytes?

- A miss at one cache level may hit at the next cache level.
- Hardware prefetching fetches lines differently from demand misses.
- Writebacks, write-allocates, and store traffic follow different rules than reads.
- Some cache lines reside in another core's cache.
- Memory hierarchies and CPU microarchitectures define levels/events differently.

**PMU metrics are microarchitecture-specific observations**, not universal formulas across all machines.

## 25. JVM/V8: Do Not Confuse Allocated Bytes with Bytes Read

A Java loop allocating temporaries drives up allocation rate; an SoA loop scanning typed arrays repeatedly may have **low allocations** yet **still generate heavy memory-bandwidth traffic**.

| Metric | What it tells you | What it does not prove |
|---|---|---|
| Allocated bytes | Newly allocated bytes per profiler definition. | Bytes read by CPU from RAM. |
| Heap used | Size of objects occupying the active heap. | That every byte was read by the kernel. |
| Retained size | Live data pinned by specific reference paths. | Loop memory-bus traffic. |
| RSS | Process resident memory per OS definition. | Pure JavaScript/Java heap bytes. |
| External / array buffers | Off-managed-heap regions or buffer APIs. | That every region was touched in this query. |
| GC pause | Time spent reclaiming memory. | That it occurred solely from "scanning many columns." |

In Node.js, `process.memoryUsage()` reports fields like `rss`, `heapUsed`, `external`, and `arrayBuffers` (per version/runtime). **Never mechanically sum `external + arrayBuffers`**, because array buffers may already be included inside `external`; RSS also encompasses multiple kinds of resident memory.

To find **peak memory**, sample over a timeline or use a profiler; calling `memoryUsage()` after a query finishes **does not guarantee capturing the peak** while intermediates were alive.

## 26. ECS: Which Chunks, Columns, and Entities Are Scanned?

In Entity–Component–System (ECS), a movement system needs only:

~~~text
Position { x, y }
Velocity { vx, vy }
~~~

Yet the world also contains:

~~~text
Health, Inventory, Sprite, Name, AIState,
AudioSource, NetworkReplica, ...
~~~

An archetype-based ECS groups entities sharing component sets into chunks. The system queries archetypes **having both `Position` and `Velocity`**, then touches only those columns.

~~~mermaid
flowchart LR
    A["World with many archetypes"] --> B{"Has Position + Velocity?"}
    B -->|No| C["Skip archetype/chunk"]
    B -->|Yes| D["Fetch Position, Velocity columns"]
    D --> E["Filter per-entity state if needed"]
    E --> F["Batch movement kernel"]
~~~

### Useful counters

| Counter | Meaning |
|---|---|
| `archetypesChecked` | Archetypes inspected when building/reading query plan. |
| `matchingArchetypes` | Archetypes matching the component signature. |
| `chunksVisited` | Chunks actually traversed. |
| `entitiesExamined` | Entities where row-level predicates are evaluated. |
| `entitiesUpdated` | Entities actually updated. |
| `componentsAccessed` | Columns/components read or written by the kernel. |
| `componentPayloadBytes` | Computed logically from element types and accessed counts. |

**Do not lump all of these into "ECS scanned bytes."** Checking archetype metadata, scanning entity rows, and streaming cache lines into the CPU are three distinct costs.

### Costs hidden from a single hot scan

If a system maintains an `ActiveMovement` tag to skip checking `isActive` every frame, also measure:

- Cost of adding/removing components as active state changes.
- Entity migration across archetypes/chunks.
- Updating `persistent ID → runtime handle → row`.
- Fragmentation, compaction, and many tiny chunks.
- Query plan cache invalidation when world structure changes.

A system with `entitiesExamined / entitiesUpdated ≈ 1` can still run slower if maintaining the active group **costs more than the branch it eliminated**.

## 27. ECS: Example Comparing "Scan All" vs. "Scan Matching Group"

Suppose:

- World has 1,000,000 entities.
- 250,000 entities have `Position + Velocity`.
- Of those, 100,000 entities are active.
- Each active entity reads `x/y/vx/vy`: four `float32` numbers = 16 payload bytes.

If an algorithm scans **all entities with a 128-byte wide logical record**, modeled payload is:

\[
B_{\text{naive}}=1{,}000{,}000\times128
=128{,}000{,}000\text{ bytes}.
\]

If ECS iterates only the 250,000 matching entities, checks active state, and reads the four values only when active, an illustrative column model gives:

\[
B_{\text{specialized}}
=250{,}000\times1+100{,}000\times16
=1{,}850{,}000\text{ bytes},
\]

assuming **1 active-flag byte per matching entity** and conditional loads of the four columns, ignoring all metadata/chunk overhead. This is an **idealized payload model**, not real byte traffic.

### Why not announce "69× faster"?

\[
\frac{128{,}000{,}000}{1{,}850{,}000}\approx69.19
\]

is the ratio of **two different byte-accounting models**. It **does not** prove the CPU runs 69× faster. One side may not actually read every record byte, cache lines have fixed granularity, and ECS adds query/migration/batching overhead. Only end-to-end benchmarks with identical semantics reveal real gains.

To measure properly:

1. Count valid and updated entities.
2. Compare `Position` results by persistent ID.
3. Profile cache/DRAM/CPU of the kernel.
4. Also measure archetype/index maintenance and component moves.
5. Test varying active ratios over time.

## 28. SIMD: Reducing Wasted Bytes or Just Processing Bytes Faster?

SIMD applies an operation across multiple elements in parallel. It **does not necessarily reduce total bytes read**: adding two `Float32Array`s with SIMD still reads every input element and writes every output element.

Cases where SIMD helps reduce wasted bytes:

- SoA layout packs **needed** values adjacently in cache lines.
- Masks/selections avoid materializing per-element objects.
- Batch kernels avoid intermediate unpack/repack passes.

Cases where SIMD **does not** reduce bytes:

- Data is already contiguous; vector instructions merely replace scalar instructions.
- The kernel still reads all inputs and writes all outputs per contract.
- Values are already cached; cycles drop without noticeably changing DRAM traffic.

### Tails and masks

If a loop processes 8 elements at a time and N is not divisible by 8, the remainder needs scalar/tail-mask handling. Testing `N = 7, 8, 9, 15, 16, 17` uncovers tail overhead or off-by-one bugs.

Never interpret a **wide vector load** as 100% useful bytes if a mask selects only one lane; nor does "wider vector" automatically mean higher bandwidth efficiency. Track **lane utilization, memory accesses, and preserved results**.

## 29. Do Not Forget Writes: Write Traffic Amplifies Too

"Scanned vs. used" often focuses on reads, yet update-heavy systems can be dominated by writes.

Example:

~~~cpp
for (std::size_t i = 0; i < n; ++i) {
    x[i] += vx[i] * dt;
}
~~~

The kernel reads `x` and `vx`, then writes `x`. Logical payload:

- 8 bytes read for `x`.
- 8 bytes read for `vx`.
- 8 bytes written for `x`.

That is **24 bytes of logical payload accesses per element** in the source model, **not 24 DRAM bytes per element**. CPUs have caches and write policies; a store miss can trigger **read-for-ownership/write-allocate**, and dirty lines are written back later. Depending on workload, DRAM bytes differ from the source model.

### False sharing: right data, extra coherence traffic

Two workers may update **two distinct variables** sharing a cache line. Cache-coherence protocols bounce line ownership between cores, creating traffic that does no useful work for the other worker.

~~~text
One cache line:
  counterWorkerA | counterWorkerB
     A writes        B writes

Two workers edit two logically independent variables,
yet cache-line ownership may ping-pong back and forth.
~~~

**False sharing is not necessarily a data race**, nor can it be diagnosed just by counting variables. Diagnosing it requires multi-threaded workloads, memory layouts, suitable counters/profilers, and benchmark controls with padding/partitioning — preserving semantics.

## 30. Compression: Fewer Storage Bytes Can Still Mean Heavy Decoding

A columnar file has:

~~~text
Compressed bytes on disk: 40 MB
Decompressed logical payload: 200 MB
Result bytes: 8 MB
~~~

If a query decompresses a large block only to use a small slice:

- Disk/network bytes can be **small**, thanks to compression.
- CPU and decompression memory writes can be **large**, from restoring the whole block.
- Cache traffic can stay high despite tiny final output.

**Do not treat `200 / 40 = 5×` as wasted scan amplification.** That is **compression ratio** (uncompressed vs. compressed size). To find "wasted bytes," measure how many columns/rows inside those 200 MB are actually needed and whether block decompression can be skipped.

### Three numbers to report

1. **Compressed bytes fetched** from storage.
2. **Decompressed/decoded bytes produced** at runtime.
3. **Projected/selected bytes consumed** by downstream operators.

With 40 MB fetched, 200 MB decoded, and 8 MB selected, **late materialization** can slash decoded bytes even when compressed fetches stay constant. That can lower CPU and peak memory even without faster disk throughput.

## 31. Network: Shrinking Result Bytes Is Not Enough If the Server Still Scans Huge Data

A service returns 20 customers:

~~~text
Database:
  Scans 10 million orders
  Aggregates into 20 groups

Network:
  Sends 20 groups × a few fields
~~~

Network bytes are tiny while the DB still burns heavy CPU/I/O. Another implementation pulls all 10 million orders to the app and aggregates client-side, inflating network bytes and object allocations.

### Two choices, two different resource hotspots

| Strategy | Where traffic drops | What may remain expensive |
|---|---|---|
| Aggregate in DB | Network and app-side decode. | DB scan, grouping, sort/spill. |
| Push filter/projection to storage | Can cut rows/columns before network and heavy operators. | Storage engine may still touch pages/indices. |
| Fetch all rows to app | Guarantees no reduction; useful only for specialized app algorithms. | Network, serialization, heap, GC. |

Never look at **response payload = 2 KB** and assume the query is lightweight. Inspect **operator scan bytes, group cardinality, spills, latency, and bottleneck source**.

### Retries and paging can multiply bytes traversed

An API returning 100 rows per page can force the backend to rerun the same large scan on every page without proper keyset/cursor paging. Total bytes scanned across **an entire user session** can dwarf a single request. Choose diagnostic scope deliberately:

- Per request.
- Per page.
- Per session.
- Per complete workflow.

**Never compare bytes/request between two solutions if one requires 100 requests to achieve the same result.**

## 32. Disk I/O, Page Cache, and "Where Did the Read Come From?"

File I/O passes through several layers:

~~~text
Application read()
    |
    v
OS page cache (hit / miss)
    |
    v
Filesystem + block layer
    |
    v
SSD/HDD or network filesystem
~~~

When `read()` returns 1 MB, **the SSD did not necessarily read 1 MB** on that call: pages may come from the OS page cache. If an app reads just 8 bytes from a memory-mapped file, the OS faults/maps an entire page whose size depends on platform.

### Page-level read amplification

Suppose 100 needed bytes are scattered across 10 distinct pages, with an illustrative 4 KiB page size. If all 10 pages must be loaded completely, physical page payload is:

\[
10\times4096=40{,}960\text{ bytes}.
\]

Relative to the 100 bytes needed by the app, that is 409.6× **in a single-load page model**. That still does not give exact SSD bytes across every filesystem/cache, nor imply all of it is easily avoidable wasted work: page granularity is a system constraint.

**Diagnostic insight:** small amounts of data scattered across many pages can incur more I/O and page faults than larger contiguous reads. Measure locality, pages touched, reuse, and index layout.

## 33. Arithmetic Intensity and Bottleneck Location

A data-scanning kernel can be bounded by:

- **Compute throughput:** CPU performs heavy arithmetic per element.
- **Memory bandwidth:** moving many bytes per operation.
- **Latency:** random accesses, pointer-chasing chains, or lack of memory-level parallelism.

**Arithmetic intensity** is commonly described as operations per byte of traffic at a chosen memory level:

\[
I=\frac{\text{floating-point operations}}
{\text{bytes transferred at chosen memory level}}.
\]

In a simple **roofline** model:

\[
P\ \le\
\min\left(P_{\text{peak}},\ I\times B_{\text{bandwidth}}\right).
\]

Where:

- `P` is achieved compute throughput.
- `P_peak` is the corresponding compute ceiling.
- `I` is arithmetic intensity using a **consistent byte layer**.
- `B_bandwidth` is bandwidth at that same memory level.

**Never put API bytes returned in the denominator while using DRAM bandwidth on the right-hand side.** Mixing layers invalidates the model.

### Why fewer logical scanned bytes does not always cut latency

If a kernel is already **compute-bound**, cutting a few bytes barely changes runtime. If **memory-bound**, column pruning/SoA can yield large gains. If **pointer-chasing latency-bound**, reducing total bytes may not break dependency chains.

Sound measurements combine **bytes, cycles, bandwidth, allocations, and time** rather than relying on one ratio.

## 34. Timing Models to Distinguish Causes

An approximate breakdown:

\[
T_{\text{total}}
=T_{\text{scan}}+T_{\text{filter}}+T_{\text{decode}}
+T_{\text{aggregate}}+T_{\text{serialize}}+T_{\text{sync}}.
\]

This additive model is **conceptual only**: real pipelines overlap CPU and I/O, so stages do not necessarily sum linearly like strictly sequential execution.

For bandwidth-limited kernels:

\[
T_{\text{memory}}
\gtrsim\frac{B_{\text{traffic}}}
{BW_{\text{effective}}},
\]

where `B_traffic` is actual bytes crossing the limiting tier and `BW_effective` is sustained throughput at that tier. The `\gtrsim` sign denotes an **approximate lower bound** in the simple model, not total latency.

### Initialization cost of an optimization

If we must convert data to columnar layout on every run:

\[
T_{\text{new}}=
T_{\text{convert}}+T_{\text{kernel,new}}.
\]

Compared against:

\[
T_{\text{old}}=T_{\text{kernel,old}}.
\]

Converting pays off within that scope only when:

\[
T_{\text{convert}}+T_{\text{kernel,new}}
<T_{\text{kernel,old}}
\]

while satisfying correctness, latency, and memory budgets. If the new layout is reused `K` times:

\[
T_{\text{new per use}}
=\frac{T_{\text{convert}}}{K}
+T_{\text{kernel,new}}.
\]

**`K` is actual reuse count.** If mutations force frequent SoA rebuilds, never plug an optimistic large `K` into the model without evidence.

## 35. Repeatable Diagnostic Workflow

A sound workflow does not start by converting all data to SoA. It starts with **a measurable bottleneck** and a testable hypothesis.

~~~mermaid
flowchart TD
    A["Select workload and output contract"] --> B["Measure end-to-end baseline"]
    B --> C["Place counters at matching layers"]
    C --> D["Analyze rows, columns, and bytes"]
    D --> E{"Redundant traffic hypothesis?"}
    E -->|Insufficient evidence| F["Add profiling/tracing"]
    F --> D
    E -->|Yes| G["Change exactly one factor"]
    G --> H["Test semantic equivalence"]
    H --> I["Re-measure on identical workload"]
    I --> J["Compare time, bytes, CPU, RSS"]
    J --> K["Decide to keep, tune, or roll back"]
~~~

### Step 1 — Lock the contract

Specify:

- Which row set / IDs must be processed.
- Which predicates apply and which access controls are enforced.
- Which fields participate in computation vs. validation.
- Whether outputs are ordered or keyed sets.
- Numeric types, units, and precision.
- Side effects, auditing, or transactions.

Never "improve byte efficiency" by **dropping mandatory validation** or omitting valid rows.

### Step 2 — Measure baseline across the full path

Collect both timing and per-layer metrics:

- Workload ID / query ID / batch ID and time window.
- Rows examined, rows retained, output rows.
- Columns and payload bytes required for predicates/values.
- Actual bytes read/decoded/returned if reported by the engine.
- CPU cycles, I/O, allocations, peak RSS, and GC where relevant.
- p50/p95/p99 latency and throughput at target load.

### Step 3 — Form a concrete hypothesis

Example:

> "In this query, over 80% of decoded payload is metadata absent from calculations. Pushing projection down to the scanner will cut decoded bytes and allocations without changing outputs; end-to-end latency should drop if decoding sits on the critical path."

This hypothesis has **falsification conditions**:

- Byte counters fail to drop as predicted.
- Duration fails to drop because another bottleneck dominates.
- Semantic output mismatch.
- Peak memory or index maintenance cost blows budget.

### Step 4 — Change one factor

Examples of single changes:

- `SELECT *` → projection.
- Late materialize a large text column.
- Group-by in DB instead of shipping rows to the app.
- Scan two SoA columns instead of an array of wide records.
- Iterate only matching ECS archetypes.
- Fuse `filter` and `aggregate` without intermediate arrays.

Changing too many variables simultaneously makes **causal attribution** impossible when numbers shift.

### Step 5 — Verify and re-measure

Use the exact same snapshot/dataset or controlled sampling method; run:

1. Unit and property tests comparing outputs by ID.
2. Baseline and candidate with identical environment configurations.
3. Multiple runs/forks/processes, recording variance.
4. Layer-specific counters, never vague cross-layer totals.
5. End-to-end latency/throughput and peak memory.

Final results must answer **both "did wasted bytes decrease?" and "did the product actually improve?"**

## 36. Experiment Matrix: Test Across Multiple Data Distributions

The usefulness of projection and early filtering depends on **selectivity, row width, accessed column count, batch size, and locality**.

| Variable | Cases to test | Why it matters |
|---|---|---|
| `N` row count | 0, 1, 4K, 64K, 1M, multi-million if resources permit. | Loop overhead, cache residency, DRAM-bound behavior. |
| Selectivity | 0%, 1%, 10%, 50%, 90%, 100%. | Value rows loaded; branch/mask cost. |
| Record width | 24, 64, 256, 1024 bytes, with/without BLOBs. | Room to skip cold fields. |
| Needed columns | 1, 2, 8, nearly all. | When SoA/projection genuinely helps. |
| Clustering | Qualifying rows contiguous vs. scattered. | Sequential vs. random/gather, page/line utilization. |
| Distribution | Uniform, hot keys, heavy skew. | Group cardinality, caches, branches. |
| Source type | Already in RAM, disk, compressed files, network. | Different bottleneck layers. |
| Concurrency | 1 worker, multiple workers, contention. | Coherence, ownership, merge/copy. |
| Batch size | 1, 31, 32, 33, 4096 and boundary neighbors. | Setup/tail, selection buffers. |
| Reuse | Single scan vs. many repeated frames. | Amortizing conversion, cache residency. |

A **0% selected** case can slash value loads yet still evaluate predicates or indices. A **100% selected** case can turn masks/selection vectors into pure overhead. Testing both reveals crossover thresholds.

### Avoid invalid benchmarks

- Never compare an AoS app doing validation/commits against an SoA version skipping them.
- Never let the candidate use `float32` while baseline uses `float64` without specifying error tolerance.
- Never feed all-zero data to only one variant.
- Never measure loops whose results are dead-code eliminated by the JIT/compiler.
- Never cherry-pick the single fastest run as evidence.
- Never add per-element logging to the instrumented variant and compare its timing against an uninstrumented run.

## 37. Sample Byte-Diagnostic Report Template

The template below is a **suggested reporting format only**, not measured data:

~~~text
Workload:
  Sum PositionX + VelocityX*dt over active entities.
  Same snapshot, same numeric types, same output semantics.

Input:
  N = ...
  active rows = ...
  selected rows = ...
  stride/columns and types = ...

Logic:
  eager logical payload modeled = ... bytes
  conditional logical payload modeled = ... bytes
  selected value payload = ... bytes
  ratio = ... (explicitly define numerator/denominator)

Engine (if applicable):
  scanned rows / emitted rows = ... / ...
  blocks read/hit = ... / ...
  decoded bytes = ...
  result bytes = ...
  spill bytes = ...

CPU (if applicable):
  cycles/instructions = ...
  cache/DRAM traffic per supported events = ...

Runtime:
  allocated bytes/request = ...
  peak RSS = ...
  GC time = ...

Latency:
  p50, p95, p99, throughput; N runs and variance.

Correctness:
  golden + ID-matched semantic equality = PASS/FAIL.

Conclusion:
  Which layer saw byte reduction?
  Did end-to-end improve?
  Do conversion/index/migration costs pay off?
~~~

### Example of a well-scoped conclusion

> "On workload A, the column-projected variant reduced modeled decoded payload and allocations compared to baseline; DB block reads barely changed due to row-oriented page access. End-to-end latency improved under measured conditions. We make no claim about reduced DRAM traffic because suitable PMU counters were unavailable."

This states **scoped, evidence-backed conclusions**, avoiding claims like "10× fewer bytes" presented as "10× faster CPU."

## 38. Common Diagnostic Mistakes

| Mistake | Why it is wrong | How to handle it |
|---|---|---|
| Calling `N × sizeof(record)` SSD bytes read. | Storage uses pages, compression, caches, and indices. | Label "modeled logical payload"; measure physical I/O separately. |
| Calling 8-byte load count cache-line reads. | Cache granularity differs from load instructions. | Use PMU/profilers with explicit event definitions. |
| Calling every cache miss a DRAM miss. | Cache hierarchies and prefetchers intervene. | Pick level-specific events; check hardware docs. |
| Adding DB buffer hits, disk bytes, and network bytes. | Counts the same data repeatedly across layers. | Report each metric separately along the flow. |
| Dividing bytes scanned by 8-byte result payload and calling the rest waste. | Predicates/aggregates require examining inputs. | Use computation payload and explicit scope definitions. |
| Treating `SELECT *` as reading every BLOB byte by default. | Values may be out-of-line/lazy-fetched. | Inspect actual plan, results, and LOB I/O. |
| Assuming column pruning always cuts disk I/O. | Row stores may still read the same pages. | Separate disk, decoded, and network layers. |
| Assuming SoA always improves cache efficiency. | Kernels may need most fields or use gather access. | Compare working set and actual access patterns. |
| Treating a small `subarray` as a small allocation. | Views can pin large backing buffers. | Check retained memory and lifetimes. |
| Measuring only at function end and calling it peak RAM. | Temporary buffers may already be collected. | Use heap timelines / high-water profilers. |
| Treating `cache-misses × 64` as exact DRAM bytes. | Not guaranteed across events/architectures. | Use counters supporting the target layer. |
| Looking only at rows returned. | DB may scan millions of rows before grouping. | Inspect rows examined and plan operators. |
| Filtering early in ways that alter `LEFT JOIN`/`HAVING`/`LIMIT`. | Changes semantics; invalid optimization. | Test semantic equivalence and verify algebraic laws. |
| Cutting read bytes by skipping tenant validation. | Breaks security/contracts. | Keep checks at authoritative boundaries. |
| Replacing exact sums with undisclosed approximations. | Alters output quality. | Use approximations only when contracts permit. |
| Using byte ratios as speedups. | CPU, I/O, overhead, and concurrency scale non-linearly. | Measure timing and profiles independently. |
| DCE makes a candidate look "blazingly fast." | Work eliminated because output went unused. | Consume and verify outputs at proper granularity. |
| Measuring only kernel microbenchmarks. | Omits conversion, allocation, GC, and sync costs. | Measure both end-to-end and kernel-only. |

## 39. Practice Exercises

### Exercise 1 — Distinguishing byte categories

An app reads a 20 MB compressed file, decompresses 100 MB of column data, uses 8 MB for computation, and emits 100 bytes of results.

**Task:** Name all four byte quantities accurately without adding them into one "scanned" total.

**Guidance:** Compressed fetched = 20 MB; decoded/uncompressed payload = 100 MB; selected computation payload = 8 MB per problem definition; result payload = 100 bytes. To know how much is wasted, check whether full-block decompression was mandatory.

### Exercise 2 — AoS and SoA payloads

A record is 128 bytes wide; the kernel needs two 8-byte `double`s across 1 million records. Under **full-record materialization** vs. **two dense columns**, what are the logical payloads?

**Answer:** `128 × 1,000,000 = 128,000,000` bytes and `16 × 1,000,000 = 16,000,000` bytes; 8× ratio. **Do not call this a speedup or measured DRAM traffic.**

### Exercise 3 — Row filtering with two predicates

`N = 2,000,000`; each row reads 1-byte status. 100,000 are active, of which 20,000 meet threshold `x`. `x`/`vx` are 8-byte doubles in a conditional pipeline. Compute logical payload bytes.

**Answer:**

\[
B=2{,}000{,}000\times1
+100{,}000\times8+20{,}000\times8
=2{,}960{,}000\text{ bytes}.
\]

Materializing ID + status + x + vx for all rows models `N × 21 = 42,000,000` bytes. Modeled ratio is `42 / 2.96 ≈ 14.19×`, which does not mean latency drops by the same factor.

### Exercise 4 — Do rejected rows still require reading status?

A SUM counts only paid orders, returning a single `double`. Can you claim "only 8 bytes need to be read"?

**Answer:** No. Determining which orders are paid requires checking status via some strategy (scan, index, metadata, etc.). Result bytes differ from computation/scan bytes.

### Exercise 5 — 64-byte cache line

Suppose 64-byte cache lines; each AoS line brings one 8-byte `x` used by the kernel, while remaining bytes are unused. Compute cache-line payload utilization.

**Answer:** `8 / 64 = 12.5%` in the model. Do not infer total DRAM traffic from this without knowing cache reuse, prefetching, and data placement.

### Exercise 6 — One column yet identical page reads

Two SQL queries on a row store: `SELECT *` and `SELECT amount_cents`; both use the same filter and touch the same storage pages, yet the second sends far fewer bytes over the network.

**Question:** Is projection useless here?

**Answer:** No. Projection reduces network, serialization, and client memory/GC even when disk page reads stay constant. Measure each layer.

### Exercise 7 — Hits and reads in PostgreSQL

A plan reports high `shared hit` and low `shared read`. Can you conclude most data was read from SSD during this query?

**Answer:** No. `shared hit` blocks were already in shared buffers; `read` does not equate directly to physical SSD because of the OS page cache and storage layers. Understand metric definitions.

### Exercise 8 — Index scan vs. table scan

A predicate matches 95% of rows in a small table. Will adding an index definitely cut I/O and latency?

**Answer:** No. Index traversal and scattered page fetches can cost more than a sequential scan. Measure query plans in a representative environment.

### Exercise 9 — Selection buffer retaining RAM

An engine creates `Uint32Array(1_000_000)`, only 10 rows pass, and it returns `subarray(0, 10)`. Why might RAM stay holding a huge buffer?

**Answer:** `subarray` shares the backing buffer. Retaining the view pins the entire one-million-element buffer; use batch-sized buffers or small copies for long-lived retention.

### Exercise 10 — ECS: updating an active component

An ECS has 500,000 entities, only 20,000 active. Moving active entities to a separate archetype scans fewer rows, yet 10,000 entities toggle active state every frame. What must you measure?

**Guidance:** Rows/chunks skipped; logical/physical bytes; migration counts, bytes copied, index updates, cache misses, frame latency, and ID-matched correctness. Do not decide from `20,000 / 500,000` alone.

### Exercise 11 — SIMD runs faster yet bytes stay unchanged

Scalar and SIMD kernels both read and write all elements of three primitive columns. SIMD runs faster; does that prove scanned bytes dropped?

**Answer:** No. SIMD raises compute throughput with similar byte traffic. Measure byte counters separately; inspect vectorized machine code to confirm the mechanism.

### Exercise 12 — Counts across layers

An app reports `500 MB logical payload`, a profiler reports `3 GB cache-level accesses`, and storage reports `80 MB physical reads`. Is there a contradiction?

**Answer:** Not necessarily. The same data can be accessed repeatedly in cache, while storage uses compression or cache hits. State scopes and event meanings carefully.

### Exercise 13 — Computing conversion cost

Old kernel takes 12 ms. SoA kernel takes 4 ms, but layout conversion costs 9 ms each time. For a single use, which is faster? For `K = 3` reuses of the same layout, which has lower total time (ignoring other factors)?

**Answer:** Single use: SoA 13 ms, slower than 12 ms. Three uses: SoA `9 + 3 × 4 = 21 ms`, old `3 × 12 = 36 ms`; SoA wins in this scope if data stays valid for reuse and conversion runs once.

### Exercise 14 — Out-of-line BLOBs

A table has a large `document_blob`; a query reads only `status` and `amount`. Why can you not assume `sizeof(blob) × rows` bytes came from disk?

**Guidance:** BLOBs may live out-of-line, be lazily fetched, or remain unmaterialized; inspect query plans and storage I/O counters.

### Exercise 15 — Validation absent from output

A report aggregates by tenant, yet an optimized version drops tenant filtering because `tenant_id` is not in the output. Bytes drop; is this valid?

**Answer:** No if tenant scoping is an authorization/input constraint. Security-mandated fields remain required computation/validation payload even when omitted from output.

### Exercise 16 — Result payload vs. aggregation

A query returns an 8-byte sum over 10 million rows. The "bytes scanned / 8" ratio is huge. Does that mean most scanning was useless?

**Answer:** No. Summing inherently inspects many inputs; output size cannot serve as a universal denominator. Separate mandatory predicate/key/value bytes from cold fields dragged along needlessly.

### Exercise 17 — False sharing

Two workers update distinct counters residing on the same cache line. Logic is bug-free. Why can latency still rise?

**Guidance:** Coherence / line ownership can ping-pong across CPUs, creating extra traffic. Test line-separated placement and measure counters/latency in real multi-threaded workloads.

### Exercise 18 — End-to-end benchmarks

A microbenchmark shows an SoA kernel cuts time by 30%, yet service throughput barely moves. Which causes should you check?

**Guidance:** Small kernel share, serialization/copying/conversion, GC, I/O, contention, or another critical-path stage. Measure end-to-end, allocations, queueing, peak memory, and apply Amdahl's Law.

### Exercise 19 — Node.js experimental exercise

Run `scan-diagnostics.mjs` with:

1. Changing active ratio from ~20% to 100%.
2. Changing `THRESHOLD` to select roughly 0%, 50%, and 100% of active rows.
3. Scaling N from a few thousand to hundreds of thousands as resources allow.
4. Recording `rowsActive`, `rowsSelected`, `eagerPayloadBytes`, `conditionalPayloadBytes`, and median timings per case.

**Question:** Is the relationship between logical byte ratio and timing ratio linear? Why or why not?

**Guidance:** Not necessarily. Object allocations, GC, branch prediction, JIT, caches, call overhead, and memory bandwidth do not scale linearly with modeled payload bytes.

### Exercise 20 — Planning production diagnostics

A service has slow p95, `SELECT *`, 2 million rows examined, and only 100 rows returned. Propose a measurement plan before editing code.

**Guidance:** Lock query/contract/tenant; inspect plan, rows examined/filtered, response bytes, network, buffer hits/reads, decoded/allocated bytes, spills, and latency; form projection/filter/index hypotheses; compare outputs and re-measure. Never assume the bottleneck solely from 100 rows returned.

## 40. Checklist: Did You Measure Data Scanned vs. Data Actually Used Properly?

1. **Are workload and scope defined?** Per query, frame, batch, request, or full session?
2. **What does "scanned" mean?** Rows examined, logical column bytes, decoded bytes, cache, DRAM, disk, or network?
3. **What does "used" mean?** Result payload, value payload, predicate/key data, or contract-mandated validation data?
4. **Is security/validation data counted?** Are tenants, schemas, IDs, checksums, and relations protected?
5. **Are numerator and denominator on the same layer?** Never divide bytes returned by DRAM traffic and call it cache utilization.
6. **Is zero denominator handled?** Never report meaningless ratios on empty datasets.
7. **Are N, active, selected, and distinct keys U recorded?** Is intermediate cardinality logged?
8. **Are projection and predicate distinguished?** Dropping columns differs from dropping rows; both may help.
9. **Was the actual physical plan inspected?** Index, seq scan, partition pruning, row-group skipping, spill?
10. **Is compression/decompression accounted for?** Compressed bytes differ from uncompressed/decoded bytes.
11. **Is page/cache-line granularity accounted for?** Logical 8-byte loads differ from DRAM/cache traffic.
12. **Are allocated, retained, RSS, and memory bandwidth distinguished?** Never add overlapping metrics.
13. **Are writes and coherence counted?** Read-for-ownership, dirty lines, and false sharing when applicable?
14. **Are buffer lifetimes measured?** Are selection views, backing arrays, or output queues retained too long?
15. **Do AoS/SoA/ECS match the access pattern?** Does code touch few columns or whole records?
16. **Were multiple sizes and selectivities benchmarked?** 0%, 100%, chunk tails, cache regimes?
17. **Did instrumentation distort timings?** Were counting passes and timed passes separated when needed?
18. **Is semantic equivalence proven?** Same IDs, outputs, precision, ordering, and side effects?
19. **Were both kernel-only and end-to-end measured?** Are conversion, GC, I/O, and commits properly included?
20. **Are conclusions bounded to what was actually measured?** Never convert byte ratios into speedups without timing data.

## 41. Summary

- **"Scanned" spans multiple layers:** logical field loads, decoded bytes, cache-line traffic, DRAM transactions, disk reads, and network bytes all differ. Never add or divide across them without explicit definitions.
- **"Actually used" follows the contract:** predicate, ID, validation, and security fields can still be mandatory even when absent from final output. Small result payloads do not prove redundant scanning.
- **AoS/SoA, row/column stores, and ECS** alter layout and access patterns. Touching few fields inside large objects can waste cache-line space, yet you cannot assume the CPU or SSD reads every byte of every record.
- **Projection, predicate pushdown, late materialization, and batch fusion** can cut payload bytes and logical work; actual gains depend on storage engines, caches, selectivity, and materialization cost.
- **Measure each layer with the right tool:** application counters for logical rows/stages, query plans for DBs, profilers/PMUs for CPU-memory, I/O counters for storage, and network metrics for wire payloads.
- **A single metric is insufficient:** combine rows examined/selected, decoded bytes, allocations/peak memory, cycles/bandwidth, spills, and end-to-end latency.
- **Fewer bytes does not guarantee proportional speedup:** compression, cache reuse, JIT, branches, indices, conversion, and synchronization can dominate performance.
- **Always verify correctness:** never strip validation/tenant checks, corrupt ID mappings, or substitute undisclosed approximations for exact math.
- **Reliable workflow:** measure baseline → locate redundant bytes at one layer → change one factor → test semantic equivalence → re-measure both the targeted layer and the whole application.

**Closing question:** When a query or loop emits a tiny result after touching millions of items, can you state **which bytes are required by contract, which bytes are carried along by layout/plan, which layer your numbers measure, how to eliminate redundant bytes safely, and what evidence proves both output correctness and end-to-end improvement**?
