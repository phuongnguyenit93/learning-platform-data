# Building Indexes for Frequent Access Patterns

> **Chapter:** Data Relationships  
> **Module:** DATA_ORIENTED_PROGRAMMING — express explicit contracts, minimize mutable state, and separate processing operations from data models. Choosing indexes, memory layouts, locality, ECS, batch processing, and SIMD must rely on access patterns and measured costs.

## 1. Learning Objectives

After this lesson, you can:

1. Explain a **data index** as an auxiliary structure for finding or grouping data by an attribute or relationship without scanning the whole collection.
2. Distinguish source data, primary indexes, secondary indexes, and derived data; define the source of truth and consistency maintenance responsibilities.
3. Choose index keys by workload: ID lookups, attribute filtering, multi-condition queries, key grouping, or range searches.
4. Build one-to-one, one-to-many, and many-to-many indexes using Maps, Sets, and appropriate structures.
5. Update indexes properly upon insertions, updates, and deletions; handle duplicate keys, hot keys, and stale/non-existent references.
6. Evaluate trade-offs between read speed, write cost, memory, complexity, and the risk of stale indexes.
7. Relate indexes to databases, memory locality, SoA, ECS, and batch processing; know when sequential scans outperform adding more indexes.

## 2. What Problem Do Data Indexes Solve?

Suppose a system has one million order lines. Each line holds a line ID, order ID, product SKU, and quantity:

```ts
type OrderLine = Readonly<{
  lineId: string;
  orderId: string;
  sku: string;
  quantity: number;
}>;
```

Common questions include:

- Find the order line with a specific `lineId`.
- Retrieve all lines belonging to order `orderId`.
- Find all lines with a given `sku`.
- Find lines matching `(orderId, sku)`.
- Aggregate total quantity per SKU.

If stored only in an array where each query scans from start to end, cost scales with element count:

```ts
function findBySku(
  lines: readonly OrderLine[],
  sku: string
): OrderLine[] {
  return lines.filter((line) => line.sku === sku);
}
```

With `N` lines, a full scan takes roughly `O(N)` time. This is simple and often sensible for small sets or rare queries. Yet if the system repeatedly asks the same kind of question, we can build an **index** to locate candidate groups faster.

Example index by SKU:

```ts
const lineIdsBySku = new Map<string, Set<string>>();
```

It maps an SKU to a set of line IDs. To find lines with SKU `SP-01`, the system looks up key `SP-01` first, then retrieves the corresponding lines.

**An index does not replace source data.** It is an auxiliary structure reorganizing information to serve known access patterns.

### 2.1. An Index Is Not the Business Relationship Itself

Business relationships might state:

- An order contains many order lines.
- A product appears in many order lines.
- A customer has many orders.

An index is how information is organized to find those links. For instance, `orderId → Set<lineId>` serves the query "lines of an order," yet does not by itself prove those lines belong to a valid order or that the caller is authorized to view it.

Distinguish clearly:

| Concept | Role |
| --- | --- |
| **Entity / source record** | Data with business meaning managed under a contract |
| **Relationship** | Link between entities |
| **Index** | Structure supporting lookup or grouping by key/condition |
| **Query** | Question to answer over the data |
| **Derived result** | Value computed from source data or query results |

## 3. Start from the Workload, Not from the Structure

Do not index every field merely because you can. First inventory important queries:

| Query | Assumed Frequency | Items Returned | Goal |
| --- | ---: | ---: | --- |
| Find line by `lineId` | Very high | 1 or 0 | Exact lookup |
| Get lines by `orderId` | High | A few to a few hundred | One-to-many relationship |
| Get lines by `sku` | High | Potentially many | Group by attribute |
| Filter by `status` and time range | Medium | Potentially many | Combine condition and range |
| Full scan to compute totals | Each reporting run | Most of the data | Sequential aggregation |

Frequency and result size matter equally. If a query returns 70% of the dataset, an index may offer little over a sequential scan. If an ID lookup returns one record out of a million, an index is usually much more beneficial.

### 3.1. Describe the Workload Concretely

For each query, record:

- Lookup key or filter predicate.
- Execution frequency per second/minute/day.
- Average and maximum number of returned items.
- Whether sorting, range searches, or pagination is needed.
- Rate of insertions, updates, and deletions.
- Whether data is updated concurrently.
- Required freshness: immediate or eventual tolerance?
- Latency targets and memory limits.

For example, an index on `sku` helps repeated single-product lookups. Yet if each query must scan every line to sum revenue, a sequential loop over numeric arrays may fit better.

### 3.2. Estimate Read Gains vs. Maintenance Costs

An index can reduce items inspected during reads, yet increases work during writes:

- Insert record: add to source data and all affected indexes.
- Modify key: remove from old bucket and insert into new bucket.
- Delete record: remove from source and every referencing index.
- Rebuild index: read source, recompute keys, and allocate structures.

Treat indexes as a **read/write trade-off**. Never benchmark a single lookup while ignoring the cost of updating millions of records.

## 4. Common Index Types

### 4.1. Unique Index

Each key maps to at most one record:

```ts
const ordersById = new Map<string, Order>();

function addOrder(order: Order): void {
  if (ordersById.has(order.orderId)) {
    throw new Error("orderId already exists");
  }
  ordersById.set(order.orderId, order);
}
```

This index fits unique identifiers. Uniqueness must be checked before writing. Across multiple processes or concurrent transactions, checking a local Map does not replace a unique constraint in the authoritative storage engine.

### 4.2. One-to-Many Index

One key can point to many records:

```ts
const lineIdsByOrder =
  new Map<string, Set<string>>();

function addToIndex(
  index: Map<string, Set<string>>,
  key: string,
  id: string
): void {
  let bucket = index.get(key);

  if (bucket === undefined) {
    bucket = new Set<string>();
    index.set(key, bucket);
  }

  bucket.add(id);
}
```

For example, `orderId → Set<lineId>`. Using a Set prevents accidentally storing duplicate IDs in the same bucket. If element ordering carries business meaning, a Set may be insufficient; use an order-preserving structure or store order separately.

### 4.3. Inverted Index

A value can appear in multiple documents or records. An inverted index maps from each value/term back to the IDs containing it.

Example finding documents by tag:

```ts
const documentIdsByTag =
  new Map<string, Set<string>>();

addToIndex(documentIdsByTag, "dop", "DOC-01");
addToIndex(documentIdsByTag, "typescript", "DOC-01");
addToIndex(documentIdsByTag, "dop", "DOC-02");
```

Looking up `dop` returns all documents carrying that tag. Inverted indexes commonly appear in text search, tagging systems, and data analytics.

### 4.4. Range Index

If queries ask "price between 10,000 and 50,000" or "events within a time window," a structure supporting only exact-key lookups falls short.

Common options:

- B-trees or B+ trees in databases for exact and range lookups.
- Sorted arrays for binary search when data rarely changes.
- Balanced tree structures or specialized indexes.
- Time-based partitioning paired with per-partition indexes.

With a sorted array, finding the starting point via binary search takes `O(log N)`, while inserting an element in the middle typically shifts many elements in `O(N)`. Thus, the right structure depends on read/write ratios.

### 4.5. Composite Index

A query may filter by multiple fields:

- `orderId` and `sku`.
- `customerId` and `createdAt`.
- `status` and `updatedAt`.

A composite index organizes by multiple keys. For example, nested Maps:

```ts
const lineIdsByOrderAndSku =
  new Map<string, Map<string, Set<string>>>();

function addOrderSkuIndex(
  orderId: string,
  sku: string,
  lineId: string
): void {
  let bySku = lineIdsByOrderAndSku.get(orderId);

  if (bySku === undefined) {
    bySku = new Map<string, Set<string>>();
    lineIdsByOrderAndSku.set(orderId, bySku);
  }

  addToIndex(bySku, sku, lineId);
}
```

Nesting avoids fabricating composite keys through naive string concatenation. Using `orderId + ":" + sku` requires escaping/encoding rules because keys themselves might contain the delimiter; otherwise two distinct pairs could collide onto the same string.

Field order inside an index also matters. In a B-tree, a composite index on `(customerId, createdAt)` typically serves queries filtering by `customerId` plus a `createdAt` range well, yet does not necessarily accelerate queries filtering solely by `createdAt`. Choose column order based on common filter predicates and query semantics.

### 4.6. Specialized Indexes

Some data types have distinct access patterns:

| Index Type | Query Pattern | Example |
| --- | --- | --- |
| Hash | Exact key match | Lookup by ID |
| B-tree / B+ tree | Exact match and ordered ranges | Timestamps, prices, sequence numbers |
| Inverted | Value → set of documents/records | Lookup by tag or keyword |
| Bitmap | Sets of low-cardinality conditions | Statuses, category flags |
| Spatial | Regions, points, spatial intersections | Coordinates, map regions |
| Full-text | Terms, tokens, relevance | Content search |

Exact names and implementation details depend on the database engine. Avoid rolling your own B-tree, bitmap, or spatial index if a storage system already provides a proven, well-tested implementation.

## 5. Choosing Index Keys: Uniqueness, Stability, and Normalization

An index key should match query needs:

- **Stable meaning:** avoid frequently changing fields when unnecessary.
- **Consistent normalization:** identical logical values must yield identical keys on write and query.
- **Sufficient discrimination:** if queries expect uniqueness yet keys can collide, use a one-to-many index or composite key.
- **Reasonable size:** overly long keys inflate memory and comparison cost.
- **No information leakage:** sensitive keys should not appear arbitrarily in logs or telemetry.

### 5.1. Key Normalization Must Be Symmetric

Suppose SKUs are case-insensitive. If indexing writes `"sp-01"` while querying searches `"SP-01"`, lookups fail without consistent normalization.

```ts
function normalizeSku(value: string): string {
  return value.trim().toUpperCase();
}

function indexSku(
  index: Map<string, Set<string>>,
  sku: string,
  lineId: string
): void {
  addToIndex(index, normalizeSku(sku), lineId);
}

function findSku(
  index: ReadonlyMap<string, Set<string>>,
  sku: string
): ReadonlySet<string> {
  return index.get(normalizeSku(sku)) ?? new Set();
}
```

Normalization is a business rule. Never silently lowercase, strip diacritics, or trim whitespace unless the contract permits it. For internationalized identifiers, choose Unicode and case-folding rules explicitly.

### 5.2. Do Not Build Composite Keys by Arbitrary String Concatenation

For example:

```ts
const key = orderId + ":" + sku;
```

If `orderId` or `sku` can contain `:`, concatenation can collide across distinct pairs. Instead:

- Use nested Maps as in Section 4.5.
- Encode each component with defined escaping and versioning.
- Use tuple/key objects with proper equality semantics in custom structures.
- Use native composite keys supported by the database engine.

A hash of multiple fields must still handle collisions: hashes are not inherently unique identifiers.

## 6. Complete Example: Indexing Order Lines

We manage a collection of order lines with primary ID storage and two secondary indexes:

- `linesById`: `lineId → OrderLine`.
- `lineIdsByOrder`: `orderId → Set<lineId>`.
- `lineIdsBySku`: `sku → Set<lineId>`.

### 6.1. Data Types and Store

```ts
type OrderLine = Readonly<{
  lineId: string;
  orderId: string;
  sku: string;
  quantity: number;
}>;

type LineStore = {
  linesById: Map<string, OrderLine>;
  lineIdsByOrder: Map<string, Set<string>>;
  lineIdsBySku: Map<string, Set<string>>;
};

function createLineStore(): LineStore {
  return {
    linesById: new Map(),
    lineIdsByOrder: new Map(),
    lineIdsBySku: new Map()
  };
}
```

In this example, `linesById` serves as primary in-memory lookup storage; the other two Maps are secondary indexes. In production systems, the source of truth may live in a database while these Maps act as an in-process cache/index.

### 6.2. Helpers to Add and Remove IDs in Buckets

```ts
function addId(
  index: Map<string, Set<string>>,
  key: string,
  id: string
): void {
  let ids = index.get(key);

  if (ids === undefined) {
    ids = new Set<string>();
    index.set(key, ids);
  }

  ids.add(id);
}

function removeId(
  index: Map<string, Set<string>>,
  key: string,
  id: string
): void {
  const ids = index.get(key);
  if (ids === undefined) return;

  ids.delete(id);

  if (ids.size === 0) {
    index.delete(key);
  }
}
```

Deleting empty buckets prevents retaining keys with zero elements, saves memory, and makes index state easier to inspect.

### 6.3. Inserting an Order Line

```ts
function insertLine(
  store: LineStore,
  line: OrderLine
): void {
  if (store.linesById.has(line.lineId)) {
    throw new Error("lineId already exists");
  }

  // Assumes line already passed validation:
  // non-empty strings and positive integer quantity.
  store.linesById.set(line.lineId, line);
  addId(store.lineIdsByOrder, line.orderId, line.lineId);
  addId(store.lineIdsBySku, normalizeSku(line.sku), line.lineId);
}
```

An insertion must update both the source and all related indexes. Updating only `linesById` while forgetting `lineIdsBySku` causes SKU queries to return stale results.

In real applications, encapsulate this operation behind a single API; do not let external modules mutate individual Maps directly. If updates can fail partway or multiple writers exist, apply appropriate transactions/synchronization.

### 6.4. Querying via Indexes

```ts
function findLinesBySku(
  store: LineStore,
  sku: string
): OrderLine[] {
  const ids =
    store.lineIdsBySku.get(normalizeSku(sku));

  if (ids === undefined) return [];

  const result: OrderLine[] = [];
  for (const id of ids) {
    const line = store.linesById.get(id);
    if (line !== undefined) {
      result.push(line);
    }
  }
  return result;
}

function findLinesByOrder(
  store: LineStore,
  orderId: string
): OrderLine[] {
  const ids = store.lineIdsByOrder.get(orderId);
  if (ids === undefined) return [];

  const result: OrderLine[] = [];
  for (const id of ids) {
    const line = store.linesById.get(id);
    if (line !== undefined) {
      result.push(line);
    }
  }
  return result;
}
```

If an SKU has `k` order lines, the query iterates roughly `k` IDs in the bucket and looks up each record. Expected cost depends on Map/Set implementation and result count; algorithmically, minimum work is proportional to the returned result count.

Do not describe this query simply as `O(1)`: only fetching the bucket is near constant expected time; fetching `k` records and constructing the output array still requires work proportional to `k`.

### 6.5. Deleting an Order Line and Maintaining All Indexes

```ts
function deleteLine(
  store: LineStore,
  lineId: string
): boolean {
  const line = store.linesById.get(lineId);
  if (line === undefined) return false;

  store.linesById.delete(lineId);
  removeId(store.lineIdsByOrder, line.orderId, lineId);
  removeId(
    store.lineIdsBySku,
    normalizeSku(line.sku),
    lineId
  );

  return true;
}
```

You must read the source record before deleting so you know which old keys to remove from each index. Deleting the source first loses `orderId` and `sku`, making index cleanup much harder.

### 6.6. Updating When Keys Change

If an order line changes from SKU `SP-01` to `SP-02`, remove the ID from the old bucket and add it to the new bucket. Updating `quantity` without changing SKU or orderId requires no updates to these two indexes.

```ts
function updateLine(
  store: LineStore,
  next: OrderLine
): void {
  const previous = store.linesById.get(next.lineId);

  if (previous === undefined) {
    throw new Error("Order line to update not found");
  }

  // Remove old keys currently tracked by indexes.
  if (previous.orderId !== next.orderId) {
    removeId(
      store.lineIdsByOrder,
      previous.orderId,
      previous.lineId
    );
  }

  if (normalizeSku(previous.sku) !== normalizeSku(next.sku)) {
    removeId(
      store.lineIdsBySku,
      normalizeSku(previous.sku),
      previous.lineId
    );
  }

  store.linesById.set(next.lineId, next);

  // Add new keys; Set.add does not create duplicate IDs.
  addId(store.lineIdsByOrder, next.orderId, next.lineId);
  addId(
    store.lineIdsBySku,
    normalizeSku(next.sku),
    next.lineId
  );
}
```

This example assumes single-process execution with synchronous Map/Set operations. In multi-process, multi-worker, or durable storage environments, appropriate transactions and consistency protocols are required. Never treat three independent Map calls as an automatic transaction.

## 7. Invariants Between Source Data and Indexes

A correct index accurately reflects source data under defined key rules.

For the order-line example, invariants include:

1. Each `lineId` appears at most once in `linesById`.
2. For every `line` in `linesById`, its ID must be present in bucket `normalizeSku(line.sku)`.
3. For every line, its ID must be present in bucket `line.orderId`.
4. No ID exists in an SKU/order bucket without existing in `linesById`.
5. When a bucket becomes empty, its key is removed from the Map.
6. Any operation modifying source keys updates all secondary indexes accordingly.

### 7.1. Consistency Verification Function

```ts
function assertIndexConsistency(store: LineStore): void {
  for (const [lineId, line] of store.linesById) {
    if (
      !store.lineIdsByOrder.get(line.orderId)?.has(lineId)
    ) {
      throw new Error("Missing order index for " + lineId);
    }

    if (
      !store.lineIdsBySku
        .get(normalizeSku(line.sku))
        ?.has(lineId)
    ) {
      throw new Error("Missing SKU index for " + lineId);
    }
  }

  for (const ids of store.lineIdsByOrder.values()) {
    for (const id of ids) {
      if (!store.linesById.has(id)) {
        throw new Error("Order index contains orphan ID: " + id);
      }
    }
  }

  for (const ids of store.lineIdsBySku.values()) {
    for (const id of ids) {
      if (!store.linesById.has(id)) {
        throw new Error("SKU index contains orphan ID: " + id);
      }
    }
  }
}
```

This is a full check taking linear time in total records and index links. It is useful in tests, debugging, post-migration checks, or periodic reconciliation; it does not need to run after every production lookup.

### 7.2. Rebuilding Indexes from the Source of Truth

Because indexes are derived data, we can rebuild them from source data:

```ts
function rebuildIndexes(
  lines: readonly OrderLine[]
): LineStore {
  const store = createLineStore();

  for (const line of lines) {
    insertLine(store, line);
  }

  assertIndexConsistency(store);
  return store;
}
```

Rebuildability is a major advantage: if an index corrupts or normalization rules change, it can be regenerated from the authoritative source. Still, account for rebuild time, memory, load on the source, and safe cutover from old to new indexes.

### 7.3. Never Expose Internal Mutable Maps to Callers

Exposing `store.lineIdsBySku` directly to other modules allows them to delete IDs or inject bogus IDs, breaking invariant protection.

Encapsulate the store inside a class/module exposing only controlled operations:

```ts
class OrderLineIndex {
  private readonly store = createLineStore();

  add(line: OrderLine): void {
    insertLine(this.store, line);
  }

  remove(lineId: string): boolean {
    return deleteLine(this.store, lineId);
  }

  bySku(sku: string): OrderLine[] {
    return findLinesBySku(this.store, sku);
  }

  byOrder(orderId: string): OrderLine[] {
    return findLinesByOrder(this.store, orderId);
  }
}
```

This encapsulates ownership. However, TypeScript's `private` is primarily a compile-time check (unless using runtime mechanisms like `#private`), and `readonly` on `OrderLine` does not freeze the underlying object. Consider defensive copies/snapshots or runtime immutability as required by sharing boundaries.

## 8. Secondary Indexes Are Derived Data

A secondary index is typically computed from fields of source records. For example:

```text
Source:
  lineId → {orderId, sku, quantity}

Indexes:
  orderId → Set<lineId>
  normalizedSku → Set<lineId>
```

If source data changes without updating the index, you get a **stale index**. If an index points to deleted IDs, you get orphan references. If an ID is missing from a bucket, queries silently omit records.

### 8.1. The Source of Truth Must Be Defined

A system may use:

- A database as the source of truth, with in-memory Maps as caches.
- An event log as the source of truth, with indexes as query projections.
- An in-process store as the source of truth for the application's lifetime.

Never maintain two independent authoritative records for the same attribute without conflict-resolution rules.

### 8.2. Synchronous vs. Asynchronous Consistency

**Synchronous updates:** source and indexes update within the same operation/transaction before results are published. Queries immediately afterward see the new state.

**Asynchronous updates:** events are emitted and consumers update indexes later. There may be a window where indexes do not yet reflect new data (*eventual consistency*).

When choosing asynchronous updates, define:

- Acceptable lag bounds.
- How to detect and handle dropped, duplicated, or out-of-order events.
- Retry and dead-letter mechanisms.
- How to rebuild or reconcile indexes.
- How to respond to users while indexes are still catching up.

### 8.3. Multi-Structure Updates Require Atomicity

Changing an SKU updates at least the source, old SKU index, and new SKU index. An error midway can leave inconsistent state.

In a database, transactions ensure all changes commit or roll back together. In memory, you can prepare the new state and swap snapshots, or encapsulate synchronous updates with recovery steps. In distributed systems, rely on event models, outbox/inbox patterns, idempotency, and reconciliation rather than assuming one transaction spans all services.

## 9. Composite Indexes and Multi-Condition Queries

Suppose a frequent query is: "get lines of order `C-102` having SKU `SP-01`." You can:

1. Use `orderId → Set<lineId>` and filter lines by SKU.
2. Use a composite index `(orderId, sku) → Set<lineId>`.
3. If each order has very few lines, scanning within the order group is simple and fast enough.

Choose based on data distribution and query frequency. If each order has only 3 lines, a composite index may not justify maintenance overhead. If an order has tens of thousands of lines and pair queries run constantly, a composite index can pay off.

### 9.1. Optimizing Condition Ordering

With two independent indexes, a system can fetch two ID sets and intersect them:

```ts
function intersectIds(
  left: ReadonlySet<string>,
  right: ReadonlySet<string>
): Set<string> {
  const result = new Set<string>();
  const [smaller, larger] =
    left.size <= right.size ? [left, right] : [right, left];

  for (const id of smaller) {
    if (larger.has(id)) result.add(id);
  }

  return result;
}
```

Iterating over the smaller set reduces membership checks. However, if intersections are computed frequently, a composite index saves repeated intersection work at the expense of higher update cost and memory.

### 9.2. Ordered Composite Indexes in Databases

With a B-tree composite index on `(status, createdAt)`, queries filtering `status` plus a `createdAt` range generally fit well. Queries filtering only `createdAt` may fail to use the index effectively because the leading column is unconstrained.

The "leftmost prefix" rule is central to many composite B-tree indexes: column order determines which query prefixes are supported. Exact behavior depends on the DBMS and query planner; inspect via explain/query plans rather than guessing.

## 10. Cardinality, Selectivity, and Hot Keys

Not all keys match the same number of records.

- `sku=SP-01` might appear in 40% of order lines.
- `sku=SP-99` might appear only once.
- `status=pending` might cover 90% of orders.
- `customerId` might follow a highly skewed distribution.

**Cardinality** is the number of distinct values of a key/attribute. **Selectivity** describes how narrowly a filter predicate trims the dataset (proportion of selected rows or selectivity metric depending on convention). In practice, a low-selectivity key often matches many records; use consistent terminology in reports.

### 10.1. Skewed Distributions Change Index Utility

An index can perform great on rare keys yet return nearly the entire table on common keys. If `status=pending` matches 90% of the table, a sequential scan can beat traversing the index and jumping around to read nearly every record.

Never evaluate an index using only one convenient key. Benchmark:

- Rare keys.
- Medium-frequency keys.
- Popular keys.
- Skewed distributions across customers, devices, or tenants.
- Hot keys hit by many concurrent requests.

### 10.2. Hot Keys and Update Contention

In concurrent systems, a huge bucket or frequently updated key can become a hotspot. Workers may contend on locks, cache lines, or update queues.

Workload-dependent mitigations:

- Partition data by tenant or key.
- Use local counters merged in batches.
- Shard buckets when a single key runs too hot.
- Shift to append-only ingestion followed by aggregation.
- Accept asynchronous updates where the contract allows.

Do not shard arbitrarily if merging results or preserving order becomes more complex than the gain achieved.

## 11. Database Indexes vs. In-Memory Indexes

The index concept shares the same goal across layers, yet operates differently.

| Aspect | In-App Memory Index | Database Index |
| --- | --- | --- |
| Scope | Usually single process or worker | Managed by storage engine |
| Lifecycle | Lost on process restart | Durable with database |
| Consistency | Application must sync with source data | Database handles transactions/index maintenance |
| Memory cost | Uses application heap/RAM | Uses database buffer pool/cache and disk |
| Querying | Application code decides combination strategy | Optimizer picks query plans |
| Distribution | Requires manual sync across processes | May support replication/partitioning depending on system |
| Best suited for | Caches, hot lookups, small/medium data, projections | Durable data, varied queries, integrity constraints |

Creating a Map inside every worker does not create a shared system-wide index. If workers ingest data at different times, they can return different answers. You need sync mechanisms or an authoritative query source.

### 11.1. Not Every Index Belongs in Application Code

If a database already supports B-tree, unique, full-text, or spatial indexes, evaluate native capabilities before rebuilding them in RAM. Application indexes make sense for hot caches or specialized projections, provided invalidation, rebuilds, and observability are in place.

## 12. The Costs of an Index

Indexes are never free. Major costs include:

1. **Memory:** keys, buckets, IDs, nodes, and metadata.
2. **Extra writes:** a single data change may update multiple indexes.
3. **Allocations:** creating new Sets/Maps/buckets and freeing empty buckets.
4. **Complexity:** keeping multiple structures synchronized.
5. **Startup:** reading source data and building indexes.
6. **Staleness:** queries can observe lagged data if updated asynchronously.
7. **Operations:** monitoring size, skew, rebuilds, and reconciliation.

### 12.1. Rough Memory Estimation

A one-to-many index stores one key per bucket and one ID per link. With 1 million lines, each appearing in both an SKU index and an order index, link entries roughly total 2 million, plus Map/Set, string, and object overhead from the runtime.

You cannot calculate JavaScript memory accurately from key character bytes alone; engines maintain internal metadata and representations. Measure heap/RSS in the real runtime with both source and indexes resident together.

### 12.2. When Is Scanning Better Than Indexing?

Sequential scans often win when:

- The dataset is small.
- Most or all records must be processed.
- Queries run rarely.
- Data mutates so rapidly that indexes are hard to keep up.
- Extra memory is constrained.
- Data is laid out contiguously and arithmetic can vectorize.

For instance, summing quantities across every line in a batch generally suits a linear loop better than building an index and querying line by line.

**An index optimizes for one access pattern, not for every access pattern.**

## 13. Combining Indexes with DOP Data Layouts

A system can use Maps for ID lookups alongside contiguous arrays for batch processing. The two approaches are not mutually exclusive.

### 13.1. Mapping ID → Array Position

Example store with an array of order lines and a position-lookup Map:

```ts
type CompactLine = Readonly<{
  lineId: string;
  skuId: number;
  quantity: number;
}>;

const lines: CompactLine[] = [
  { lineId: "L-01", skuId: 10, quantity: 2 },
  { lineId: "L-02", skuId: 20, quantity: 1 }
];

const positionById = new Map<string, number>();

for (let i = 0; i < lines.length; i++) {
  positionById.set(lines[i].lineId, i);
}

function findLine(
  id: string
): CompactLine | undefined {
  const position = positionById.get(id);
  return position === undefined ? undefined : lines[position];
}
```

This decouples identity from position. However, if removing an element shifts the array, later elements change positions and the index must update. Options include tombstones, swap-remove with index patching, or other storage structures depending on ordering needs.

### 13.2. Swap-Remove and Index Updates

If ordering does not matter, deleting an element by moving the last element into the vacated slot avoids shifting the entire tail:

```ts
function removeById(
  values: CompactLine[],
  indexById: Map<string, number>,
  id: string
): boolean {
  const position = indexById.get(id);
  if (position === undefined) return false;

  const lastIndex = values.length - 1;
  const last = values[lastIndex];

  values.pop();
  indexById.delete(id);

  if (position !== lastIndex) {
    values[position] = last;
    indexById.set(last.lineId, position);
  }

  return true;
}
```

Deletion takes near-constant expected time with a Map lookup, though ordering changes. If business ordering matters, do not use this without an explicit order field or restoration rule.

### 13.3. SoA for Scanning, Map for Lookup

For workloads that both look up by ID and scan quantities:

- A Map can translate ID → index.
- Typed arrays hold contiguous numeric fields.
- A string array or ID table manages identifiers.
- Any deletion or sort must update all linked representations together.

This hybrid model combines indexes with SoA. It pays off for repeated computations over large datasets, at the cost of extra invariants to maintain. Encapsulate changes behind an API and write reconciliation tests between the Map and columns.

## 14. Indexes and ECS

In Entity–Component–System:

- An Entity is an identifier.
- Components hold typed data such as Position, Velocity, and Health.
- Systems query entities carrying a matching component set.

Some ECS engines maintain indexes or archetype tables to quickly locate groups of entities by component set. For instance, a system requiring both Position and Velocity benefits when entities of the same archetype are packed together for fast iteration.

Component indexes accelerate queries, yet must update whenever entities add/remove components or migrate archetypes. Frequent queries may justify specialized organization; rare queries may accept simple scans or filtering.

Measure separately:

- Cost of finding matching entity groups.
- Cost of iterating and updating components.
- Cost of adding/removing components.
- Cost of moving entities between archetypes.
- Memory and latency when entity counts fluctuate.

Not every application with data relationships needs ECS. ECS fits workloads with many entities and systems processing component groups; standard business CRUD apps often fare better with simpler relational/object models.

## 15. Batch Processing and Index Updates

When receiving thousands of new records, you can update indexes item by item or batch operations:

- Validate all records and check duplicate keys.
- Group key–ID pairs into buckets.
- Update source data and indexes within a single transaction or controlled commit step.
- Reconcile counts and invariants afterward.
- Publish the new state for queries.

Batching reduces coordination overhead and allows sorting/grouping updates before applying them. Yet overly large batches raise temporary memory and latency; if partial acceptance is used, track offsets, errors, and idempotency carefully.

### 15.1. Example: Grouping IDs by Key Before Writing Indexes

```ts
type PendingLine = Readonly<{
  lineId: string;
  sku: string;
}>;

function groupLineIdsBySku(
  lines: readonly PendingLine[]
): Map<string, Set<string>> {
  const grouped = new Map<string, Set<string>>();

  for (const line of lines) {
    addId(grouped, normalizeSku(line.sku), line.lineId);
  }

  return grouped;
}
```

This is a temporary index built from the batch. Before merging into the main store, verify:

- Do any IDs collide with existing data?
- Are keys normalized identically to the active index?
- Does the batch contain the same ID in two buckets?
- Are referenced relationships valid?
- If commit fails, is the temporary index discarded or safe to retry?

## 16. Choosing Structures by Query Pattern

| Access Pattern | Structures to Consider | Notes |
| --- | --- | --- |
| Find one entity by unique ID | Map / hash index | Check uniqueness and missing keys |
| Find many records by one key | Map → Set/List of IDs | Cost scales with bucket size |
| Find by multiple exact keys | Nested Maps or composite index | Avoid unsafe string concatenation |
| Range queries on time/price | B-tree, sorted array, time partition | Ordering and write rate matter |
| Find documents by keyword/tag | Inverted index | Handle tokenization, normalization, and updates |
| Membership check in a set | Set / bitmap | Bitmaps shine for small/dense ID domains |
| Spatial location queries | Spatial index | Requires explicit coordinate model and reference frame |
| Scan most data for aggregation | Array/SoA + loop | Indexes may not help |
| Query entities by component | ECS / archetype / query cache | Account for component add/remove cost |
| High churn, rare queries | Scan or minimal index | Avoid write amplification |

This table suggests starting points, not automatic prescriptions. Measure representative workloads before adding structures.

## 17. Testing and Reconciling Indexes

An index may pass small unit tests yet fail after sequences of updates. Tests should therefore cover **operation sequences**, not just one-off build-and-query checks.

### 17.1. Cases to Test

| Case | Operation | Invariant to Assert |
| --- | --- | --- |
| Insert new | Add unused ID | Present in source and every bucket |
| Duplicate ID | Add existing ID | Reject; never silently overwrite |
| Key lookup hit | Query SKU/order | Returns exact ID set |
| Key lookup miss | Query unknown key | Returns empty list |
| Edit non-key field | Change quantity | Index unchanged, source updated |
| Edit key | Change SKU/orderId | Removed from old bucket, added to new bucket |
| Delete existing ID | Delete | Gone from source and all buckets |
| Delete missing ID | Delete | Returns false, state unchanged |
| Delete last item in bucket | Delete | Empty bucket removed |
| Key normalization | Write/query varying case | Matches per normalization rules |
| Duplicate batch | Multiple records sharing ID | Handled per uniqueness policy |
| Rebuild | Rebuild from source | Query outputs match old index |
| Mid-update failure | Simulate commit error | Never leaves half-old, half-new state |
| Hot key | Concurrent writers/queries on one key | No data corruption; measure contention and latency |

### 17.2. Comparing Against Scan as an Oracle

In tests, a simple scan function can serve as the reference oracle:

```ts
function scanBySku(
  lines: readonly OrderLine[],
  sku: string
): OrderLine[] {
  const key = normalizeSku(sku);
  return lines.filter(
    (line) => normalizeSku(line.sku) === key
  );
}
```

Across many datasets and generated operation sequences:

1. Apply inserts/updates/deletes to both the store and the reference model.
2. Query via the index.
3. Query via the scan.
4. Compare ID sets (order-independent if using Sets).
5. Run the consistency checker after steps.

This uncovers subtle index-update bugs much more reliably than fixed examples alone.

### 17.3. Testing Rebuilds and Migrations

When changing SKU normalization rules or index layouts:

- Build the new index from a source snapshot.
- Compare old and new query results across representative workloads.
- Check whether new normalization causes key collisions.
- Plan query cutover to the new index.
- Keep rollback or rebuild capability if defects arise.
- Measure rebuild duration and resource pressure.

Never change a normalization function while continuing to query an old index; keys inside the old index were generated under the previous rules.

## 18. Benchmarking: Is an Index Worth It?

A fair experiment must compare **identical data and identical semantics**:

- Full scan of data by SKU.
- Bucket lookup via SKU index.
- Inserts/updates/deletes with index maintenance enabled.
- Building the index from scratch.
- Querying popular and rare keys.
- Queries returning few vs. many results.
- Memory footprint when source and indexes coexist.

### 18.1. Metrics to Record

| Metric | Purpose |
| --- | --- |
| Lookup latency p50/p95/p99 | Query response time |
| Throughput | Queries or records/second |
| Write latency | Index add/update/delete overhead |
| Rebuild time | Time to regenerate |
| Peak memory / heap | Memory cost |
| Allocation / GC | Allocations and garbage collection |
| Index hit/miss | How effectively queries utilize the index |
| Bucket size distribution | Group-size skew and hot keys |
| Staleness | Update lag if asynchronous |
| End-to-end latency | From source update to user-visible result |

### 18.2. Benchmark Datasets Need Realistic Distributions

Large row counts alone are not enough. Include:

- Low and high cardinality.
- Uniform and skewed distributions.
- Empty buckets, small buckets, and huge buckets.
- Varying read/write ratios.
- Inserts, key edits, and deletes.
- Queries returning 1 item, a small group, or most of the set.
- Multiple tenants/partitions and hot-key scenarios.
- Rebuild runs while data grows.

If every SKU appears only once, a one-to-many index looks deceptively efficient while hiding popular-SKU behavior.

### 18.3. Never Infer Performance Solely from Big-O Complexity

Maps offer near-constant expected lookup time in many runtimes, yet hashing, key comparisons, bucket allocations, and cache misses still cost real cycles. Scans are `O(N)` yet access memory sequentially, leveraging caches and vectorization. On small sets, scans are often both faster and simpler.

Benchmark on your target runtime, data, and hardware, counting index-maintenance cost and memory.

## 19. Decision Table: Should You Add an Index?

Before adding a new index, answer:

| Question | If Yes | If No |
| --- | --- | --- |
| Is the query frequent with a clear target? | Continue evaluating index | Scanning may suffice |
| Does the query filter out most records? | Index may help | Scanning may be competitive |
| Is the key stable and normalizable? | Easy to maintain | Redesign the key |
| Is the write rate low enough relative to reads? | Maintenance cost acceptable | Beware write amplification |
| Can consistent updates be guaranteed? | Safe to implement | Risk of stale index |
| Does memory budget cover the index? | Proceed to benchmark | Scan or smaller index |
| Can it be rebuilt and reconciled? | Easy recovery | High operational risk |
| Have end-to-end gains been measured? | Grounded decision | Do not add indexes on intuition alone |

An index earns its keep only when query savings outweigh memory, write, and operational costs over the data lifecycle.

## 20. Practice Exercises

### Exercise 1 — Choosing Keys and Index Types

A system holds 5 million orders and frequently queries by `customerId`, `status`, and a `createdAt` range. Propose two useful indexes and explain key ordering. Name a query poorly served if key order is chosen badly.

### Exercise 2 — One-to-Many Index

Write a TypeScript structure mapping `categoryId` to a set of `productId`. How do you handle missing categories, duplicate productId additions, and removing the last item in a bucket?

### Exercise 3 — Consistency on Key Change

An order line shifts from `sku=A` to `sku=B`. List the structures requiring updates and the invariants that must hold afterward. What happens if only the source record updates?

### Exercise 4 — Scan or Index?

You have 20,000 records and run one query per minute scanning 80% of the data. Should you index the filter field? List measurements to gather before deciding.

### Exercise 5 — Composite Key

Why can `orderId + ":" + sku` collide? Write a representation using nested Maps or an unambiguous reversible encoding rule.

### Exercise 6 — Reconciling an Index

Design a randomized test generating add/update/delete sequences and comparing index queries against a scan function. Specify the seed, invariants, and artifacts saved on failure.

### Exercise 7 — Asynchronous Index

A service emits events so a consumer updates an index 2 seconds later. How should the read UI handle this delay right after a write? State consistency options and observability signals.

### Exercise 8 — Indexes in ECS

A system regularly queries entities having Position and Velocity; entities can add/remove components every frame. Propose benchmark metrics comparing archetype queries against simple scan/filter loops.

<details>
<summary>Answer Hints</summary>

**Exercise 1.** Try a composite index `(customerId, createdAt)` if per-customer time-range queries are common; a separate or composite index `(status, createdAt)` if status-and-date reports are frequent. Base choices on distribution, selectivity, and query plans; an index starting with `customerId` will not effectively serve `createdAt`-only queries.

**Exercise 2.** Use `Map<string, Set<string>>`. When adding, create a Set if absent then call `add`; when removing, call `delete` and delete the Map entry if the Set becomes empty. If the product is already present, Set prevents duplicates.

**Exercise 3.** Remove lineId from SKU A's bucket, add it to SKU B's bucket, and update the source record. Afterward, the ID exists only in bucket B and remains in the order index. Updating only the source causes queries for A to return the modified line and queries for B to miss it.

**Exercise 4.** Not enough info to justify an index. A query returning 80% of rows gains little from an index; measure scan vs. index latency, write cost, memory, selectivity, frequency, and record-fetch cost after getting IDs.

**Exercise 5.** Components containing the delimiter can yield identical strings for distinct pairs. Use nested Maps or encode each component with defined length prefixes or escaping.

**Exercise 6.** Generate deterministic seeded add/update/delete commands, maintain a simple reference array, compare index ID sets with scans after queries, and run consistency checks. On failure, save the seed, minimal repro sequence, source snapshot, and expected vs. actual outputs.

**Exercise 7.** Read from the primary source for read-after-write, show a "updating" indicator, wait for projection confirmation, or accept eventual consistency if business rules allow. Monitor lag, offsets, consumer errors, and retry counts.

**Exercise 8.** Measure component query time, system iteration time, add/remove component cost, archetype migration cost, memory, allocations/GC, entity count, and component churn rate. Test workloads with varied distributions rather than uniform entity sets.

</details>

## 21. Key Terms to Remember

- **Index:** auxiliary structure helping locate or group data by key/condition.
- **Primary/unique index:** index for a key uniquely identifying records per contract.
- **Secondary index:** auxiliary index built on another attribute or relationship.
- **One-to-many index:** maps one key to multiple IDs.
- **Inverted index:** maps values/terms to records containing them.
- **Composite index:** index across multiple fields in a defined order.
- **Range query:** query matching values within an interval.
- **Cardinality:** count of distinct key/attribute values.
- **Selectivity:** degree to which a predicate narrows a dataset; state the measurement convention.
- **Hot key:** key accessed or updated significantly more often than others.
- **Stale index:** index not yet reflecting the latest source data.
- **Write amplification:** one data change triggering multiple auxiliary write operations.
- **Rebuild:** regenerating an index from the source of truth.
- **Source of truth:** authoritative data source.
- **Locality:** spatial closeness of accessed data, impacting cache performance.
- **SoA / AoS:** columnar / record-oriented layouts.
- **ECS:** Entity–Component–System model with component data and querying systems.
- **Backpressure:** regulating ingestion rates when consumers fall behind.

**Conclusion:** An index is an auxiliary representation serving frequent access patterns. To build it properly, start from the workload, choose stable and consistently normalized keys, identify the source of truth, and preserve invariants across inserts, updates, and deletions. Indexes cut read work at the cost of memory, write overhead, and operational complexity. In Data Oriented Programming, a good choice satisfies key queries while preserving clear contracts, clear state ownership, and verified performance on representative data.
