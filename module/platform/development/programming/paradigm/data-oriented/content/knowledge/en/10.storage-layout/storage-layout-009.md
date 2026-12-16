# Choosing Storage Structures by Read, Write, and Index Maintenance Cost

In the **Storage Layout** chapter of **Data-Oriented Programming (DOP)**, an important decision is not merely "array or hash table?", but **by what patterns and at what costs will data be read, written, updated, and searched?** The same million records may fit a contiguous array when mostly scanned and computed over, yet require an ID index when users look up individual records. Every index added to accelerate reads typically adds maintenance work to writes.

DOP helps represent **data contracts, ownership, and transformations** explicitly. Data-Oriented Design (DOD) adds consideration of **memory layout, locality, access counts, batching, and SIMD potential**. The goal is not picking one universally "fastest" structure, but picking one **matched to the workload** and measuring its trade-offs.

**After this lesson**, you will be able to analyze access patterns; compare arrays, hash tables, ordered structures, B+ trees, LSM trees, and columnar storage; factor in write and index-maintenance costs; design consistent secondary indexes; and construct realistic experiments before optimizing.

## 1. Three Cost Groups to Evaluate Together

A storage structure usually serves three groups of operations:

1. **Reads:** point lookups by key, sequential scans, predicate filtering, range queries, sorting, or aggregations.
2. **Writes:** inserts, updates, deletes, element moves, buffer reallocations, logging, and transaction commits.
3. **Index maintenance:** inserting/deleting keys in auxiliary structures, updating search paths, refreshing derived views, reorganizing, or compacting data.

Adding an index can speed up queries while turning one logical update into writes across multiple places. In particular, **mutating an indexed field** costs more than mutating a field living solely in the primary record.

| Question | Example | Cost to examine |
|---|---|---|
| How frequent are ID lookups? | Fetch product by SKU | Hash lookup, B-tree lookup, cache misses |
| Do we scan all records? | Sum total inventory | Memory bandwidth, locality, bytes read |
| Do we run ordered range queries? | Orders within a time window | Tree depth, pages read, sorting |
| How frequent are inserts/updates/deletes? | Continuous stock updates | Element shifting, write amplification |
| Which fields change often? | Price vs. stock update rates differ | Maintenance cost on corresponding indexes |
| Do indexes live in RAM or on disk? | In-memory cache vs. database | Footprint, I/O, durability, and recovery |
| Are accesses concurrent? | API reads while workers write | Synchronization, transactions, snapshots, locks |

Optimizing **average read speed** is not enough if the app also demands bounded p99 write latency, zero data loss, and consistent reads.

## 2. Start from the Workload, Not the Structure Name

Describe the workload by **operation, frequency, size, and conditions**. Example inventory management system:

| Task | Illustrative rate | Data accessed | Access pattern |
|---|---:|---|---|
| Look up SKU for detail view | 6,000/sec | One product | Point lookup |
| Filter products by category | 1,000/sec | One product group | Secondary index + scan |
| Browse products by price range | 200/sec | Ordered results | Range query |
| Update stock quantity | 1,500/sec | One record by ID | Point update |
| Change product category | 20/sec | Record and category index | Indexed-field update |
| Full inventory audit | Hourly | Most records | Sequential scan / aggregation |

These numbers are **hypothetical figures for analysis practice**, not benchmarks. Even with the same million records, decisions differ depending on:

- result count per query (selectivity);
- key access skew, e.g., 5% hot SKUs receiving most traffic;
- update rates and types, especially on indexed columns;
- whether data/indexes fit in CPU cache or RAM;
- memory, I/O, latency, and durability constraints;
- which fields tend to be read together.

### Patterns to Distinguish

**Point lookup** finds one record by key; **range query** retrieves ordered records in an interval; **scan** traverses many records; **aggregation** computes sums/counts/extrema; **write-heavy** absorbs continuous mutations. Because their access patterns differ, there is no reason one layout must serve them all.

## 3. Comparison Table of Common Structures

Complexities below are **high-level models**, not actual latency forecasts. Specifically, hash table `O(1)` is expected-case under suitable hash functions and load factors; B+ trees, LSM trees, and databases also depend on pages/blocks, caching, compaction, and engine details.

| Structure / layout | Key lookup | Ordered traversal / range | Insert / update | Primary trade-off |
|---|---|---|---|---|
| **Unsorted array** | Usually `O(n)` | Scan `O(n)`; must sort if order needed | Append typically amortized `O(1)`; middle delete shifts elements | Strong contiguous scans, weak key lookup |
| **Key-sorted array** | Binary search `O(log n)` | Strong once start point is found | Insert/delete usually `O(n)` due to shifts | Read-heavy, rarely updated data |
| **Hash map / hash table** | Expected `O(1)` | No direct ordered range support | Expected `O(1)`; occasional costly rehash | Fast key lookup, metadata overhead and scattered memory access |
| **In-memory balanced tree** | `O(log n)` | Strong ordered traversal | `O(log n)` | Nodes/pointers/balancing; locality depends on implementation |
| **Paged B+ tree** | Tree-height traversal, typically few page reads | Strong range and ordered leaf scans | Page updates, possible split/merge | Suits many DB indexes; incurs page-write overhead |
| **LSM tree** | Probe memtable plus sorted levels/files with indexes/filters | Range scans may merge multiple sources | Strong sequential/buffered writes; background compaction | Write amplification, read amplification, and compaction cost |
| **Columnar / SoA** | Usually needs an ID → position map | Strong for scanning selected columns | Point updates / row moves can be complex | Cuts bytes read for analytics; requires keeping columns aligned |

**Never compare Big-O exponents mechanically.** A sorted array can beat a tree for a few thousand elements thanks to cache contiguity, even when the tree has better asymptotic insertion. Conversely, for large disk-resident data, page I/O, buffer pools, and synchronous writes dominate total time.

## 4. Contiguous Arrays: Great for Scans, Not Free for Key Lookups

Arrays and typed arrays fit processing **all or a contiguous slice** of data. Adjacent values sit near each other in memory, cutting random memory hops. That is the basis of *data locality*.

Example stock-quantity buffer:

```ts
const quantities = Int32Array.from([8, 0, 12, 4, 6]);

function totalStock(values: Int32Array): number {
  let sum = 0;
  for (let i = 0; i < values.length; i++) {
    sum += values[i];
  }
  return sum;
}

console.log(totalStock(quantities)); // 30
```

This function has a clear contract: accepts a sequence of numbers, returns their sum, reads no globals, and does not mutate inputs. `Int32Array` elements sit contiguously, making the loop scan-friendly.

**However**, if the app needs the stock count of SKU `"BOOK-42"`, the numeric array does not know where that SKU sits. You must:

- linearly scan a parallel ID array;
- keep arrays sorted by ID and binary search;
- or build an **ID → position index**, such as `Map<string, number>`.

Each adds cost. With ID → position, **swap-and-remove** keeps the array dense yet forces updating the moved ID's index. Otherwise the index points to the wrong data.

### Example of Shifting Cost on Ordered Insertion

Suppose a sorted array holds one million fixed-size elements. One insertion near the middle moves roughly **500,000 elements**. Binary search takes only a few dozen comparisons to find the spot, yet **the insertion itself** shifts half the array. That is why "fast lookup" never implies "fast writes."

## 5. Hash Maps: Adding an Index in Exchange for Maintenance

When primary-key lookup dominates, an in-memory `Map` or hash table can fit well:

```ts
type InventoryItem = Readonly<{
  sku: string;
  category: string;
  priceMinor: number;
  stock: number;
}>;

const bySku = new Map<string, InventoryItem>();

bySku.set("BOOK-42", {
  sku: "BOOK-42",
  category: "books",
  priceMinor: 120_000,
  stock: 8,
});

const book = bySku.get("BOOK-42"); // Single key lookup.
console.log(book?.stock);         // 8
```

The main win is avoiding full scans per SKU lookup. Trade-offs include:

- memory for buckets, metadata, keys, and objects;
- random memory access and potential cache misses;
- periodic latency spikes from rehashing as capacity grows;
- `Map` iteration does not yield sorted key or price order;
- category filters still scan everything without a **secondary index**.

An SKU index built for `WHERE sku = ?` does not optimize `WHERE category = ? ORDER BY price`. Decide whether to add secondary indexes based on actual query demand.

## 6. Secondary Indexes: Speeding Up Reads Makes Writes More Expensive

A **primary index** typically locates records by primary key; a **secondary index** supports lookups by other fields. For example:

- `bySku: sku → InventoryItem` to look up one product;
- `skusByCategory: category → Set<sku>` to filter by category;
- optionally an ordered structure on `(category, priceMinor, sku)` if price-range queries are common.

```mermaid
flowchart TD
    Q1["SKU query"] --> P["Primary index: sku → item"]
    Q2["Category query"] --> S["Secondary index: category → SKUs"]
    S --> P
    W["Update item"] --> P
    W --> M["Maintain affected indexes"]
    M --> S
```

Initial construction scans the dataset. Thereafter, every mutation to an **indexed key field** must update affected entries:

| Mutation | Primary index | Category secondary index |
|---|---|---|
| Add product | Insert `sku → item` | Add SKU to category group |
| Update `stock` | Replace record by SKU | Usually no group change needed |
| Update `category` | Update record | Remove SKU from old group, add to new group |
| Delete product | Remove record | Remove SKU from its group |
| Update price | Update record | Category index unchanged; **must update** any price index |

**Maintenance occurs beyond simple inserts.** Changing an indexed key, deleting records, compacting/rebuilding, and error recovery all touch multiple structures.

## 7. TypeScript Example: Keeping Primary and Secondary Indexes Consistent

The code below illustrates an **in-memory, single-process** store. It is not a transactional or crash-durable database. Its goal is to expose **read and write paths**, especially when an SKU changes category.

```ts
type InventoryItem = Readonly<{
  sku: string;
  category: string;
  priceMinor: number;
  stock: number;
}>;

class InventoryIndex {
  private readonly bySku = new Map<string, InventoryItem>();
  private readonly skusByCategory = new Map<string, Set<string>>();

  constructor(items: ReadonlyArray<InventoryItem> = []) {
    for (const item of items) {
      if (this.bySku.has(item.sku)) {
        throw new Error("Duplicate SKU: " + item.sku);
      }
      this.upsert(item);
    }
  }

  private validate(item: InventoryItem): void {
    if (!item.sku.trim() || !item.category.trim()) {
      throw new Error("SKU and category must not be empty");
    }
    if (!Number.isSafeInteger(item.priceMinor) ||
        item.priceMinor < 0 ||
        !Number.isSafeInteger(item.stock) ||
        item.stock < 0) {
      throw new Error("Price and stock must be non-negative safe integers");
    }
  }

  private removeFromCategory(category: string, sku: string): void {
    const group = this.skusByCategory.get(category);
    if (group === undefined) return;
    group.delete(sku);
    if (group.size === 0) this.skusByCategory.delete(category);
  }

  upsert(item: InventoryItem): void {
    this.validate(item); // Validate at the store's write boundary.

    const previous = this.bySku.get(item.sku);
    const copy = Object.freeze({
      sku: item.sku,
      category: item.category,
      priceMinor: item.priceMinor,
      stock: item.stock,
    });

    if (previous !== undefined &&
        previous.category !== copy.category) {
      this.removeFromCategory(previous.category, item.sku);
    }
    if (previous === undefined ||
        previous.category !== copy.category) {
      let group = this.skusByCategory.get(copy.category);
      if (group === undefined) {
        group = new Set<string>();
        this.skusByCategory.set(copy.category, group);
      }
      group.add(item.sku);
    }
    this.bySku.set(copy.sku, copy);
  }

  getBySku(sku: string): InventoryItem | undefined {
    return this.bySku.get(sku);
  }

  getByCategory(category: string): InventoryItem[] {
    const ids = this.skusByCategory.get(category);
    if (ids === undefined) return [];

    const result: InventoryItem[] = [];
    for (const sku of ids) {
      const item = this.bySku.get(sku);
      if (item === undefined) {
        throw new Error("Inconsistent secondary index");
      }
      result.push(item);
    }
    return result;
  }

  delete(sku: string): boolean {
    const previous = this.bySku.get(sku);
    if (previous === undefined) return false;
    this.removeFromCategory(previous.category, sku);
    this.bySku.delete(sku);
    return true;
  }

  // Invariant check for tests or diagnostics;
  // do not call after every hot-path lookup.
  audit(): boolean {
    for (const [sku, item] of this.bySku) {
      if (!this.skusByCategory.get(item.category)?.has(sku)) {
        return false;
      }
    }
    for (const [category, ids] of this.skusByCategory) {
      for (const sku of ids) {
        if (this.bySku.get(sku)?.category !== category) {
          return false;
        }
      }
    }
    return true;
  }
}

const inventory = new InventoryIndex([
  { sku: "A", category: "books", priceMinor: 50_000, stock: 3 },
  { sku: "B", category: "books", priceMinor: 80_000, stock: 8 },
  { sku: "C", category: "office", priceMinor: 40_000, stock: 2 },
]);

console.log(inventory.getBySku("B")?.stock);      // 8
console.log(inventory.getByCategory("books").length); // 2

inventory.upsert({
  sku: "B", category: "office", priceMinor: 80_000, stock: 8
});
console.log(inventory.getByCategory("books").length); // 1
console.log(inventory.getByCategory("office").length); // 2

inventory.delete("A");
console.log(inventory.audit()); // true
```

### Cost Analysis of the Example

- `getBySku`: one hash-map lookup; expected near `O(1)`.
- `getByCategory`: locate group, then iterate `k` SKUs in that group; roughly `O(k)` plus map lookups and output array allocation.
- `upsert`: update primary record; if category changed, remove from old group and add to new group; expected near constant time for hash operations, **excluding** memory management and rehash spikes.
- `delete`: must update both primary and secondary indexes.
- `audit`: traverses entries of both structures, roughly linear in total entry count; never run on every read.

**Limitations of this approach:** write methods are synchronous without intermediate `await`s, so in single-threaded JS they do not yield to other JS code mid-update. That **does not** provide durable cross-process atomicity, power-loss safety, or safety over memory shared across workers. Real databases require transactions/concurrency control ensuring source data and indexes reflect the same update atomically.

`Set` order is not price order; if `ORDER BY priceMinor` is needed, this implementation must still sort results or maintain an additional ordered index. `Object.freeze` protects shallow primitive fields in this example; it does not deep-freeze nested objects or indexes.

## 8. Range Queries: Why Ordered Structures Differ from Hash Tables

A hash map handles `sku = "A"` well, yet cannot directly "jump to the first key with price ≥ 100,000 and scan upward by price." When queries look like:

```sql
SELECT sku, price_minor
FROM products
WHERE category = 'books'
  AND price_minor BETWEEN 100000 AND 200000
ORDER BY price_minor, sku
LIMIT 50;
```

consider an ordered index on `(category, price_minor, sku)`. The leading column narrows to one category, while the next columns support the range filter and ordering within that category.

```sql
CREATE INDEX idx_products_category_price_sku
ON products (category, price_minor, sku);
```

This is a conceptual SQL example; actual index usage, index-only scans, query plans, `NULL` handling, and collation depend on the DBMS, statistics, and exact query. A composite index `(category, price_minor)` mainly serves **prefixes starting with category**; never assume it optimizes arbitrary price-only filters.

**Column order matters.** If most queries look up a unique `sku`, a primary key/index on SKU is still needed. If most filter by price without constraining category, evaluate a separate index. Having both is not free: changing category or price updates every affected index.

### B+ Trees and LSM Trees Are More Than Complexity Notation

- **B+ tree:** keeps sorted keys in pages; tree lookups and ordered leaf scans excel at range queries. Inserts/deletes can trigger page splits/merges and multi-page writes.
- **LSM tree:** buffers writes in memory, flushes sorted files, and compacts/merges in the background. This can boost write throughput in write-heavy workloads at the cost of extra read/compaction work and temporary disk usage.

Knowing whether a database uses a B+ tree or LSM tree **does not by itself tell you which is faster**: buffer caches, storage layer, WAL, MVCC, compression, compaction, query patterns, and hardware all matter.

## 9. Write Amplification, Read Amplification, and Space Amplification

Three "amplifications" frame the right questions once data extends beyond RAM:

**Write amplification:** to persist a unit of logical data, the system performs extra physical writes: WALs, index pages, replicas, compaction, or materialized view updates. One small app update can trigger many written bytes.

**Read amplification:** to read needed data, the system scans or fetches extra data: LSM levels, index pages, unneeded row columns, or repeated reads due to a missing index.

**Space amplification:** storing more bytes than the logical payload due to indexes, old row versions, free gaps, logs, compaction intermediates, or caches.

Practical example when a product changes category:

```text
Logical operation: Update product B: category = "office"

Potential work triggered:
1. Write new version of product record
2. Remove B from index category="books"
3. Add B to index category="office"
4. Write log / transaction metadata for recovery
5. Invalidate cache or refresh related read models
```

Those five steps are an illustrative model, not a fixed I/O count across every DBMS. **Every secondary index adds potential write-path cost**, especially when indexed columns change. Not every update touches every index: updating `stock` leaves a `category` index untouched.

### Do Not Ignore Tail Latency

LSM compaction, hash-map rehashing, B+ tree page splits, and garbage collection create uneven bursts of work. A system with great average read latency can suffer terrible p99 latency under frequent compaction or I/O contention. Benchmarks should measure **both throughput and latency percentiles**, not averages alone.

## 10. Row-Oriented, Column-Oriented, AoS, and SoA

**How fields are grouped in memory and on disk** governs how much irrelevant data a query reads:

| Layout | Often well-suited pattern | Trade-offs |
|---|---|---|
| **Row-oriented / AoS** | Fetching and updating many fields of one record | Scanning one column across many rows reads unneeded fields |
| **Column-oriented / SoA** | Aggregating or filtering a few fields across many rows | Multi-field single-record updates, whole-row queries, deletions, and row alignment cost more |
| **Hybrid / AoSoA / chunk** | Scanning batches while keeping co-accessed fields near | Must size chunks and manage offsets/unused tail slots |

For example, reading one million products needing only `stock` and `priceMinor` to compute inventory value. In SoA, two columns scan contiguously:

```ts
type InventoryColumns = Readonly<{
  priceMinor: Float64Array;
  stock: Int32Array;
}>;

function inventoryValue(columns: InventoryColumns): number {
  if (columns.priceMinor.length !== columns.stock.length) {
    throw new Error("Column row counts do not match");
  }
  let value = 0;
  for (let i = 0; i < columns.stock.length; i++) {
    value += columns.priceMinor[i] * columns.stock[i];
  }
  return value;
}

const columns: InventoryColumns = {
  priceMinor: Float64Array.from([100, 250, 50]),
  stock: Int32Array.from([2, 4, 10]),
};
console.log(inventoryValue(columns)); // 1700
```

Here values are summed directly over columnar buffers without allocating an intermediate object per record. Still, watch out for:

1. **Positional alignment:** `priceMinor[i]` and `stock[i]` must belong to the same product.
2. **ID lookup:** if SKU point lookups are needed, maintain an ID → offset map across adds, deletes, and moves.
3. **Precision:** `Float64Array` stores IEEE 754 floats; this example uses small integers for illustration. Accurate monetary systems need safe integers, overflow guards, decimal rules, or suitable numeric types.
4. **Missing values and deletions:** if tombstones or gaps exist, loops must skip or handle them properly.
5. **Concurrency:** reading two columns from mismatched versions yields wrong totals; use snapshots or ownership.

With one million rows and four `Float32Array` columns, raw numeric buffers take about **16,000,000 bytes (~15.3 MiB)**. That **is not total app memory**: IDs, indexes, metadata, spare buffers, runtime overhead, and copies all add up.

### Connections to ECS, Batching, and SIMD

In **Entity Component System (ECS)**, movement systems typically read Position + Velocity, whereas rendering reads Position + RenderAppearance. Component/chunk layouts let systems scan co-accessed fields. Entity → component or entity → offset indexes must update if components migrate across chunks/archetypes.

Contiguous data and uniform loops enable batching and **SIMD**, yet typed arrays or SoA **do not guarantee the runtime auto-emits SIMD**. Beyond compute cycles, measure layout reorganization, allocation, synchronization, and index-update costs.

## 11. When to Choose Secondary Indexes, Composite Indexes, or Materialized Views?

**Never index every field.** Each auxiliary structure should justify itself against concrete queries.

| Need | Candidate approach | Risk |
|---|---|---|
| `WHERE id = ?` | Primary key or hash index | Key/index memory |
| `WHERE category = ?` | Category index; in-memory ID groups | Cost on category change; huge results if selectivity is low |
| `WHERE category = ? ORDER BY price` | Composite ordered index `(category, price)` | Writes/price updates maintain ordering |
| `WHERE status = 'PENDING'` when few rows are pending | Partial/filtered index (if supported by DBMS) | Predicate must match; status transitions add write work |
| Multiple flag filters or low-cardinality values | Bitmap index on suitable workloads | Bitmap update cost and engine support |
| Keyword search in descriptions | Full-text / inverted index | Footprint, tokenization updates, search semantics |
| Frequent daily summary dashboards | Materialized aggregate / read model | Sync lag, stale data, recovery, and rebuild |
| Scanning a few numeric columns at large scale | Columnar / SoA | Point updates and row reconstruction can be expensive |

A **low-selectivity** field (e.g., a boolean flag where 95% of rows share one value) rarely benefits from a plain B-tree index across general queries. The query planner may choose a sequential scan anyway because too many rows match. Partial indexes or batch layouts sometimes fit better.

**Covering indexes** store enough fields for certain queries to avoid fetching the base row. Yet adding columns enlarges the index and slows writes; whether an index-only scan occurs still depends on DBMS visibility/MVCC state and execution plans.

## 12. A Cost Model for Decision Making

To compare alternatives, tabulate operations over the **same representative workload**. A guiding model:

\[
C_{\mathrm{time}} \approx \sum_{q \in Q} f_q \cdot t_q
\;+\; \sum_{u \in U} f_u \cdot (t_{u,\mathrm{data}} + t_{u,\mathrm{index}})
\]

Where:

- `Q` is the set of query types; `f_q` is frequency, and `t_q` is mean execution time per query;
- `U` is the set of update types; `f_u` is frequency; `t_{u,data}` and `t_{u,index}` represent data-mutation and index-maintenance work respectively.

When `f` is ops/sec and `t` is sec/op, the sum roughly reflects **total compute time spent per second** in a simple model; it does not directly translate to real latency under parallelism, queueing, or contention. Use it to spot dominant cost terms, **not to predict p99 latency**.

Alongside time, enforce independent constraints:

- `M_{\mathrm{data}} + M_{\mathrm{index}} + M_{\mathrm{temp}} <= M_{\mathrm{budget}}`: data, indexes, and scratch memory stay within budget.
- Write volume / IOPS, bandwidth, and device endurance.
- p95/p99 latency for critical reads and writes.
- Correctness, transactions, isolation level, and recovery time.
- Cost to rebuild indexes or materialized views as data scales.

### Illustrative Quantitative Example

Suppose 1 million products, 6,000 SKU lookups/sec, and 1,500 stock updates/sec:

- **Array without SKU index:** an unsuccessful lookup checks up to one million IDs; at thousands of lookups/sec, total work is massive.
- **Hash index on SKU:** average lookup touches few hash slots, trading off index memory.
- **Secondary index on category:** speeds up category queries; because most updates only change `stock`, the category index **does not even need updating** per stock change.
- **Index on `(category, price)`:** helps if price-range filters and sorting are hot; if prices change constantly, maintenance rises.

You cannot pick the optimal design from a frequency table alone; record size, cache hit rate, selectivity, SKU/category counts, returned rows, growth rate, and hardware all matter. Evaluate the **minimal viable option** first, adding indexes only with evidence.

## 13. Keeping Data and Indexes Consistent

A secondary index can be fast yet **dangerous if out of sync** with the source. For example, product B moves from `books` to `office` while the old index keeps B under `books`. Then:

- category queries return wrong results;
- items may be double-counted or dropped from reports;
- caches/read models keep serving stale data;
- a subsequent update can amplify corruption.

Common safeguards:

1. **Centralized write ownership:** never let consumers mutate `bySku` and `skusByCategory` independently.
2. **Transactions / atomic updates:** source and indexes reflect the same change; pick primitives suited to your DB or runtime.
3. **Versioning / snapshots:** queries needing consistency read data and indexes from compatible versions.
4. **Rebuild procedures:** regenerate indexes from the source of truth on schema changes or detected drift.
5. **Periodic audits:** cross-check ID → index and index → source; do not run full audits on hot lookups.
6. **Idempotency:** replayed queue updates must not double-apply or corrupt entries.

If secondary indexes or read models update **asynchronously**, they can lag the source. Query contracts must declare acceptable staleness and monitor lag. Never label an eventually consistent event-driven index as "transactionally consistent."

**Security and multi-tenancy note:** a global SKU index can leak data across tenants unless queries constrain tenant ID. A composite key `(tenantId, sku)` and explicit authorization checks may be required. Indexes are search structures, **not replacements for access control**.

## 14. Benchmarks Must Include Index Maintenance

A benchmark calling `getBySku` one million times may conclude hash maps are fast while omitting load time, index build, updates, deletes, and memory. For a fair test:

| Step | How to execute |
|---|---|
| **Choose workload** | Capture or synthesize realistic mix: point, range, scan, insert, update, delete |
| **Set data scale** | 10k, 1M, multi-million records; realistic field count and sizes |
| **Key distribution** | Random, hot keys, skewed categories, hit/miss ratio |
| **Warm-up and caching** | Separate cold vs. warm reads and document conditions |
| **Measure full lifecycle** | Index build/rebuild time, read latency, write latency, allocations, RAM, I/O |
| **Measure percentiles** | p50, p95, p99 and throughput; watch rehash/compaction/background work |
| **Verify correctness** | All layouts return identical results; indexes stay consistent after edits/deletes |
| **Repeat runs** | Multiple trials on fixed configs; never conclude from one run |

Test **multiple read/write ratios**: e.g., 95% read / 5% write, 50%/50%, or write-heavy, since an index suited to the first can bottleneck the last.

In JavaScript benchmarks, account for JIT warm-up, garbage collection, object shapes, allocations, and numeric bounds; database benchmarks must inspect buffer cache, transactions, connection counts, disk, batch sizes, and query plans. Above all, **correctness comes first**, not raw speed.

## 15. Common Mistakes

**"Hash maps are O(1) so they always beat arrays."** False. Hash maps excel at key lookup; contiguous arrays often beat them at scans and multi-element math due to locality and minimal metadata.

**"Adding an index makes every query fast."** False. Indexes accelerate matching query patterns; low selectivity, mismatched sort orders, or extra filters can still force scans.

**"More indexes only cost memory."** False. Indexes also add write-path, transaction, logging, rebuild, and compaction costs.

**"Updating a non-indexed field never affects indexes."** Not always. It may appear in a covering index, partial-index predicate, or materialized view; inspect the actual schema.

**"You can choose between B+ trees and LSM trees using O(log n) alone."** False. Read/write amplification, page I/O, compaction, tail latency, and hardware are decisive in practice.

**"SoA is always faster than AoS."** False. If tasks regularly need many fields per record, AoS may fit better; SoA must keep columns aligned and sometimes map IDs.

**"Secondary indexes can always update asynchronously for speed with no downside."** Only when eventual consistency and bounded lag are acceptable. Transactional requirements demand consistent updates.

**"Having typed arrays guarantees SIMD."** False. SIMD depends on compiler/runtime, operation shape, and data; measure in the target environment.

## 16. Applied Scenarios

### Scenario A — Read-Heavy, Rarely Updated Data

A set of 100,000 region codes is loaded at startup, then looked up by code and occasionally listed in sorted order. Only a few updates happen per month. Sorted array or hash map?

> **Hint:** Both are candidates. A sorted array supports binary search and range scans well, and O(n) inserts may be fine given rare updates. A hash map excels at point lookups but needs sorting for ordered listings. Measure at actual size and RAM budget; never choose on Big-O alone.

### Scenario B — Write-Heavy Inventory

A system has millions of SKUs, frequent SKU lookups, continuous stock updates, and very rare category changes. Would you create indexes on `stock` and `category`?

> **Hint:** A primary SKU index is clearly valuable. A category index makes sense if category queries are frequent and selective enough. A stock index is worthwhile only if a real query urgently needs it; since `stock` mutates constantly, it brings heavy write maintenance.

### Scenario C — Analytical Reporting

Every night an app scans 50 million transactions to sum daily revenue, while during the day APIs read individual transactions by ID. Must one single structure serve both?

> **Hint:** Not necessarily. Use row/indexed storage for online transactions and a read model or columnar aggregate for reports. Define source of truth, refresh cadence, cancellations/refunds, idempotency, and derived-view build costs.

### Scenario D — Desynchronized Index After Category Change

Product B moved from `books` to `office`. Filtering by `books` still returns B, while SKU lookup shows `office`. Where is the bug?

> **Hint:** The secondary index is out of sync with the primary index. Ensure a single update mutates both via transactions or centralized write ownership; add audits and tests covering category changes, deletes, and rebuilds.

### Scenario E — SoA Buffers in ECS

A simulation stores positions in numeric columns plus `entityId → offset`. After deleting an entity via swap-and-remove, the render system reads another entity's position. What needs fixing?

> **Hint:** Moving the last element into the deleted slot requires updating `entityId → offset` for the moved entity and removing the deleted entity's entry. Check column index alignment, snapshot rules, and write ownership under concurrent systems.

## Conclusion

**Choosing storage structures by read, write, and index-maintenance cost** starts from **access patterns**, not technology labels. Arrays and SoA favor scans; hash maps support key lookup; ordered structures/B+ trees serve range queries; LSM trees trade sequential writes against background compaction; secondary indexes and materialized views speed up reads while demanding proper maintenance and accounting for writes, memory, recovery, and concurrency. DOP clarifies source data, contracts, transformations, and ownership, while DOD evaluates locality, batching, ECS, and SIMD. **Pick the minimal design meeting requirements, benchmark with representative workloads, and add auxiliary structures only when read gains outweigh write and maintenance costs.**
