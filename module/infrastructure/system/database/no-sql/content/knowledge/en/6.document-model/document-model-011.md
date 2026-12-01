# Indexing Fields, Arrays, or Paths and Update Costs in Document Databases

A document database lets you store flexible structured objects: scalar fields, nested objects, arrays of values, and arrays of embedded documents. That flexibility enables one document to express a complete business entity, while raising an important question: **how do you locate the right documents without scanning the entire dataset, and what price do you pay when adding or changing indexes?**

In many document systems, an **index** is an auxiliary data structure that locates documents from one or more field values. In MongoDB, indexes are typically organized using B-tree structures, alongside specialized index types depending on features. An index can target a scalar field like `customerId`, a nested path like `shipping.city`, or values inside an array like `items.sku`. Indexes speed up reads for matching queries while increasing storage footprint, working memory usage, and write overhead.

This lesson uses **MongoDB and mongosh syntax** for concrete examples. Concepts around paths, nested structures, updates, and index overhead apply broadly, though you should not assume every document database shares MongoDB's exact indexing capabilities or query optimizer. Numeric figures used in examples are synthetic assumptions for reasoning, not real benchmark measurements.

## 1. Map Queries Before Creating Indexes

Assume an e-commerce system has an `orders` collection. Each order stores customer identity, creation timestamp, status, shipping address, and a list of items at purchase time.

~~~javascript
// Illustrative document in the orders collection.
{
  _id: "o1001",
  customerId: "c42",
  status: "PAID",
  createdAt: ISODate("2026-11-14T08:00:00Z"),
  totalAmount: 580000,
  shipping: {
    city: "Da Nang",
    district: "Hai Chau",
    addressType: "HOME"
  },
  tags: ["fragile", "priority"],
  items: [
    { sku: "SKU-A", quantity: 1, unitPrice: 400000 },
    { sku: "SKU-B", quantity: 2, unitPrice: 90000 }
  ],
  payment: {
    method: "CARD",
    providerRef: "tx-8801"
  }
}
~~~

The application runs the following queries:

| ID | Business Need | Filter / Sort | Assumed Frequency |
|---|---|---|---|
| Q1 | List a customer's 20 most recent orders | `customerId`, `createdAt DESC` | High |
| Q2 | List paid orders, newest first | `status`, `createdAt DESC` | Medium |
| Q3 | Filter orders shipped to a city | `shipping.city`, optionally with `status` | Medium |
| Q4 | Filter orders tagged fragile | `tags` contains `fragile` | Low |
| Q5 | Find orders containing a specific SKU | `items.sku` | Medium |
| Q6 | Find orders where one line item matches both SKU and quantity | `items.sku` and `items.quantity` in **the same array element** | Low |
| Q7 | Reconciliation lookup by payment reference | `payment.providerRef` | Low, but high correctness requirement |

You cannot pick a single index merely because it lists many field names. An index is valuable only when its **key order, filtering, sorting, selectivity, and actual data distribution** align with the target queries. Therefore, your first artifact should be a query-pattern matrix like the one above, including frequencies and latency targets.

Questions to record for each query:

- Which conditions are **always** present in the filter, and which are optional?
- Is there a `sort`, `limit`, pagination, or range lookup?
- Does the query return 1 document, 20 documents, or tens of thousands of documents?
- Is the filtered field top-level, nested in an object, or inside an array?
- Does the field have high selectivity, or do most documents share the same value?
- How often is the field updated, and how many array elements does each update touch?

## 2. How Do Indexes Speed Up Reads?

Without an appropriate index, the database may scan many documents to find matches, often shown as a `COLLSCAN` stage in MongoDB query plans. An index stores organized key values paired with references to the corresponding documents, enabling the engine to jump to relevant key ranges and read a smaller set.

~~~mermaid
flowchart TD
    A["Query: customerId = c42"] --> B{"Useful index available?"}
    B -->|Yes| C["Look up keys in index"]
    C --> D["Locate matching documents"]
    D --> E["Apply remaining filters & return results"]
    B -->|No| F["Scan many documents in collection"]
    F --> E
~~~

A simple example:

~~~javascript
// Without an index on customerId, the query may scan many documents.
db.orders.find({ customerId: "c42" });

// Create an index on customerId to support queries filtering by this field.
db.orders.createIndex(
  { customerId: 1 },
  { name: "ix_orders_customer" }
);
~~~

`1` specifies ascending key order in the index; `-1` specifies descending order. An index does not automatically guarantee fast queries: if a predicate matches nearly the whole collection, must return many documents, or must fetch huge payloads, gains may be smaller than expected. The query optimizer can also choose a collection scan when it estimates that to be cheaper.

**An index is not a full copy of the collection.** It is an auxiliary data structure that must be maintained whenever tracked field values change.

## 3. Single-Field Indexes

A single-field index is the simplest starting point. It works well when an application frequently filters by one field and the result set is sufficiently selective.

~~~javascript
db.orders.createIndex(
  { customerId: 1 },
  { name: "ix_customer" }
);

// Can use the customerId index.
db.orders.find({ customerId: "c42" });

// Another single-field index for reconciliation references.
db.orders.createIndex(
  { "payment.providerRef": 1 },
  { name: "ix_payment_provider_ref" }
);
~~~

Fields with **high cardinality** (many distinct values) generally enable more selective equality queries than fields with only a few values, such as `status` (`CREATED`, `PAID`, `CANCELLED`). Still, looking at distinct value count alone is insufficient: skewed data distributions, query mix, and accompanying predicates also affect whether an index helps.

A common question: should you create `{status: 1}`? If 90% of orders have `status = PAID`, `{status: "PAID"}` matches nearly the entire collection, so that index offers little value. Conversely, `{status: "PAYMENT_FAILED"}` matching 0.1% of records could benefit much more. Measure per value skew and account for `sort`/`limit`.

For `_id`, MongoDB creates a default unique index on standard collections. Adding another redundant index over `_id` without a new purpose only increases storage and write costs.

## 4. Compound Indexes and Field Ordering

When a query both filters and sorts, a compound index is usually far more effective than separate single-field indexes. For Q1, the app knows `customerId`, wants the 20 newest orders, and can use `_id` as a tie-breaker to guarantee deterministic order when timestamps collide.

~~~javascript
db.orders.createIndex(
  { customerId: 1, createdAt: -1, _id: -1 },
  { name: "ix_customer_recent" }
);

db.orders.find({ customerId: "c42" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
~~~

The key order is deliberate:

1. `customerId` is an equality filter, narrowing down to one customer's orders.
2. `createdAt DESC` aligns with returning newest orders first.
3. `_id DESC` breaks ties within identical timestamps and enables stable pagination.

Putting `createdAt` first in another index changes the scan scope: the engine may have to inspect orders from many customers before isolating the target customer. Never assume two indexes containing the same fields in reversed order have comparable cost.

### 4.1. The Prefix Principle

The index `{customerId: 1, createdAt: -1, _id: -1}` helps queries filtering on `customerId` or on `customerId` plus `createdAt`. Conversely, a query filtering **only** on `createdAt` without `customerId` generally cannot exploit the same global ordering as an index leading with `createdAt`.

| Query | Fit with `(customerId, createdAt DESC, _id DESC)` |
|---|---|
| `customerId = c42` | Can leverage the leading prefix |
| `customerId = c42`, newest orders | Fits both filter and sort |
| `customerId = c42`, `createdAt >= t` | Can scan the timestamp range within that customer |
| 20 newest orders across all customers | Does not provide a global timestamp order under this key |
| Filter only `status = PAID` | Does not serve the primary lookup path directly |

A helpful heuristic for ordering compound index keys is **Equality → Sort → Range (ESR)**, though it is an initial design guideline rather than an absolute rule. With highly selective ranges, specific sort targets, or skewed cardinalities, another order can perform better; verify with `explain` and benchmarks.

### 4.2. Sort Directions

In compound indexes, sort directions matter. An index can be traversed forward or fully reversed; however, mixed multi-field sort directions must align with the index's key directions. `{a: 1, b: -1}` is not equivalent for all queries to `{a: 1, b: 1}`.

An index can eliminate a separate blocking sort stage in the query plan, depending on equality predicates, filters, collations, and planner selection.

## 5. Dotted Path Indexes on Nested Objects

A document can contain nested objects, for example:

~~~javascript
{
  _id: "o1002",
  shipping: {
    city: "Ha Noi",
    district: "Ba Dinh",
    recipient: {
      name: "Lan",
      verified: true
    }
  }
}
~~~

MongoDB lets you reference deep fields using **dotted paths**:

~~~javascript
// Index on a specific field inside a nested object.
db.orders.createIndex(
  { "shipping.city": 1 },
  { name: "ix_shipping_city" }
);

db.orders.find({
  "shipping.city": "Ha Noi"
});
~~~

Dot notation specifies a path into the object. It does **not** mean "automatically index every child field." An index on `shipping.city` does not serve `shipping.district` or `shipping.recipient.verified`. When queries combine city and status, consider a compound index:

~~~javascript
db.orders.createIndex(
  { "shipping.city": 1, status: 1, createdAt: -1 },
  { name: "ix_city_status_recent" }
);

db.orders.find({
  "shipping.city": "Ha Noi",
  status: "PAID"
}).sort({ createdAt: -1 }).limit(30);
~~~

With nested data, understand how queries treat missing fields, `null` values, and differing types. For example, a document missing `shipping.city` is not equivalent to `shipping.city: ""`. Test index choices alongside partial predicates, sparse options, and query logic against real data, since fields may be absent in older schema versions.

### 5.1. Index the Whole Object or a Child Field?

There is an important difference between:

~~~javascript
db.orders.createIndex({ shipping: 1 });
db.orders.createIndex({ "shipping.city": 1 });
~~~

An index on the `shipping` object itself helps predicates matching **the entire object value**, including exact field order semantics in object equality; it does not replace a targeted path index for city lookups. An index on `shipping.city` directly targets city queries. Assuming "indexing a parent object makes all child field queries fast" is wrong.

## 6. Scalar Arrays and Multikey Indexes

Documents often contain arrays:

~~~javascript
{
  _id: "o1001",
  tags: ["fragile", "priority", "gift"]
}
~~~

When creating an index on a field holding an array, MongoDB builds a **multikey index**. The idea: a single document can contribute multiple index keys, one per array element value (details like deduplication and key generation depend on structure and index rules).

~~~javascript
db.orders.createIndex(
  { tags: 1 },
  { name: "ix_tags" }
);

db.orders.find({ tags: "fragile" });
~~~

Conceptual diagram:

~~~text
Document o1001
  tags = ["fragile", "priority", "gift"]
          |          |          |
          v          v          v
       fragile     priority     gift
          \          |          /
             points to -> o1001
~~~

Here **one document becomes reachable through multiple index keys**, not three separate documents. If an array holds one million elements, the storage engine must manage an enormous number of index keys. Costs accrue not only on reads, but also during index builds, array element inserts/removals, index storage, and maintenance.

Very long arrays are usually a sign to revisit **aggregate boundaries**: should one document hold the entire history, or should history live in separate documents, another collection, or size-bounded buckets?

### 6.1. Querying One vs. Multiple Values

~~~javascript
// Document containing "gift" in tags.
db.orders.find({ tags: "gift" });

// Contains at least one of the listed tags.
db.orders.find({
  tags: { $in: ["gift", "priority"] }
});

// Must contain both tags (under $all semantics).
db.orders.find({
  tags: { $all: ["gift", "priority"] }
});
~~~

These queries do not share the same selectivity or execution path across datasets. An index can locate candidate keys, while queries like `$all` may still require inspecting additional document conditions. Never assume performance solely because "there is an index on `tags`."

### 6.2. Multikey Indexes and Uniqueness

If you create a **unique multikey index**, uniqueness is enforced **across documents** based on how MongoDB generates index keys. It is not a validator ensuring every element inside the array of **the same document** is distinct. For instance, a single document containing duplicate values in its own array is not automatically rejected by a unique multikey index. To forbid duplicates inside one array, enforce explicit data/validation rules.

## 7. Arrays of Embedded Documents and Element Paths

In `orders`, each order holds an `items` array of objects:

~~~javascript
{
  _id: "o1003",
  items: [
    { sku: "SKU-A", quantity: 1, unitPrice: 400000 },
    { sku: "SKU-B", quantity: 3, unitPrice: 90000 }
  ]
}
~~~

The application can look up orders containing a specific SKU via a dotted path into the array:

~~~javascript
db.orders.createIndex(
  { "items.sku": 1 },
  { name: "ix_items_sku" }
);

db.orders.find({
  "items.sku": "SKU-A"
});
~~~

An index on `items.sku` is multikey because `items` is an array of objects. SKU values across different elements generate index keys pointing back to the same document.

An order with 3 line items has a very different index maintenance cost from an order with 5,000 line items. Adding, removing, or changing a line item's SKU can mutate that document's set of index keys. Still, **do not claim update cost always equals exact array length**: update algorithms vary by engine, array layout, and change scope; what matters is monitoring extra index entries and potential write amplification when editing large arrays.

### 7.1. Two Conditions Can Match Two Different Elements

This is a common **query correctness** pitfall. Consider:

~~~javascript
{
  _id: "o1004",
  items: [
    { sku: "SKU-A", quantity: 1 },
    { sku: "SKU-B", quantity: 5 }
  ]
}
~~~

The query:

~~~javascript
db.orders.find({
  "items.sku": "SKU-A",
  "items.quantity": { $gte: 3 }
});
~~~

matches because **one element** has `SKU-A` while **another element** has `quantity >= 3`. It does not guarantee a single line item with `SKU-A` and quantity at least 3.

To apply both conditions to **the same element** of `items`, use `$elemMatch`:

~~~javascript
db.orders.find({
  items: {
    $elemMatch: {
      sku: "SKU-A",
      quantity: { $gte: 3 }
    }
  }
});
~~~

On `o1004` above, the `$elemMatch` query does not match. This is not merely a performance trick; it is essential for expressing the business requirement accurately.

### 7.2. Compound Indexes Within the Same Element Array

You can consider a compound index over two paths within the same array of objects:

~~~javascript
db.orders.createIndex(
  { "items.sku": 1, "items.quantity": 1 },
  { name: "ix_item_sku_quantity" }
);
~~~

Distinguish two layers:

- **Query semantics:** `$elemMatch` binds conditions to the same array element.
- **Index access path:** the query optimizer can leverage that binding to tighten index key bounds, depending on expressions, key order, and selected plan.

Having a compound index does not make MongoDB assume two dotted-path predicates apply to the same element; without `$elemMatch` in the query, logical results can still match across separate elements.

### 7.3. Compound Multikey Restrictions on Parallel Arrays

You cannot arbitrarily create a compound index spanning multiple independent array fields in the same document. For example, if a document has both `tags` as an array and `couponCodes` as an array, a compound index over both violates MongoDB's **parallel arrays** restriction, because it would have to index a Cartesian explosion of key pairs.

~~~javascript
// The following is disallowed if documents have both fields as arrays:
db.orders.createIndex({
  tags: 1,
  couponCodes: 1
});
~~~

Check version-specific limits and distinguish **paths within one embedded-document array** from **two independent arrays**. Note also that if an index succeeds initially while existing documents lack parallel arrays, future writes introducing parallel arrays into that collection will be rejected.

## 8. Multikey Indexes Do Not Preserve Array Element Order

Suppose `items` preserves the order in which a customer added products. Indexing `items.sku` accelerates SKU lookups; **it does not make the index return elements in their original array order**. Similarly, `sort` on array fields follows array-specific sort value and multikey rules, rather than sorting by array element position.

If business logic needs "a user's 5 newest events" and events grow continuously, embedding a giant array and indexing a sub-field may be a poor fit. A separate collection with one document per event and a compound index on `userId` and `createdAt` scales more cleanly.

Alternative model example:

~~~javascript
{
  _id: "event-10001",
  userId: "u42",
  occurredAt: ISODate("2026-11-14T08:20:00Z"),
  type: "LOGIN",
  payload: { deviceType: "mobile" }
}
~~~

~~~javascript
db.userEvents.createIndex(
  { userId: 1, occurredAt: -1, _id: -1 },
  { name: "ix_user_events_recent" }
);

db.userEvents.find({ userId: "u42" })
  .sort({ occurredAt: -1, _id: -1 })
  .limit(5);
~~~

The trade-off is more documents and potentially extra reads or linking to fetch parent data. The decision depends on co-read patterns, maximum element counts, atomicity needs, and growth profiles.

## 9. Dynamic Paths: Wildcard Indexes for Evolving Schemas

Some systems store user-defined extensible attributes:

~~~javascript
{
  _id: "p1001",
  category: "electronics",
  attributes: {
    color: "black",
    warrantyMonths: 24,
    screenSize: 13.3
  }
}

{
  _id: "p1002",
  category: "clothing",
  attributes: {
    color: "blue",
    material: "cotton",
    size: "M"
  }
}
~~~

If new fields keep appearing under `attributes`, predicting every field name for dedicated indexes can be difficult. MongoDB supports **wildcard indexes** to index multiple paths under a subtree:

~~~javascript
db.products.createIndex(
  { "attributes.$**": 1 },
  { name: "ix_product_attributes_wildcard" }
);
~~~

Example query:

~~~javascript
db.products.find({
  "attributes.material": "cotton"
});
~~~

Wildcard indexes help when queried paths vary dynamically and cannot all be known upfront. However, they incur update/storage overhead when documents have many attributes, and do not support every sort, filter, and compound combination that a tailored compound index handles. For high-traffic queries with stable shapes, compare against dedicated indexes.

Remember: **wildcard indexes do not solve every kind of search**. Full-text search, vector similarity, geospatial queries, and heavy analytical scans rely on dedicated index types and engines—not standard dotted-path indexes.

## 10. Partial and Sparse Indexes: Indexing Only What Matters

When only a subset of documents needs to be queried along a given path, indexing every document wastes space and write work. Use a **partial index** to restrict which documents generate index entries.

Example: frequently querying only `PAID` orders by city and timestamp:

~~~javascript
db.orders.createIndex(
  { "shipping.city": 1, createdAt: -1 },
  {
    name: "ix_paid_city_recent",
    partialFilterExpression: { status: "PAID" }
  }
);

db.orders.find({
  status: "PAID",
  "shipping.city": "Da Nang"
}).sort({ createdAt: -1 }).limit(20);
~~~

The index stores only documents matching `status: "PAID"` under partial filter semantics. The optimizer generally uses a partial index only when the query guarantees its matches are a subset of the indexed filter; if the query **omits** that `status` constraint, using the partial index could miss results, so the planner avoids it.

**Account for state-transition costs:** a document transitioning from `CREATED` to `PAID` enters the partial index; moving out of `PAID` removes it. Even when `status` is not in the index key pattern, it still governs membership and triggers index updates.

**Sparse indexes** are a different mechanism that primarily omit documents missing the indexed field per product rules. Do not treat sparse and partial as identical, especially regarding `null`, missing fields, and multi-field conditions. For complex criteria, define explicit partial filter expressions and test matching queries.

### 10.1. Uniqueness and Missing Data

A `unique` index can enforce uniqueness of reference codes within a designed scope. However, for optional paths, **missing fields or `null` must be handled deliberately**, because standard single-key unique indexes have specific rules for those values.

Example enforcing uniqueness only among orders that carry a valid string payment reference:

~~~javascript
db.orders.createIndex(
  { "payment.providerRef": 1 },
  {
    name: "ux_payment_provider_ref",
    unique: true,
    partialFilterExpression: {
      "payment.providerRef": { $type: "string" }
    }
  }
);
~~~

This index enforces uniqueness of `providerRef` only across documents matching the partial filter. If the system integrates multiple payment providers whose references can collide across providers, adjust the **uniqueness scope** (such as provider + ref). Unique indexes alone also do not solve idempotency, multi-document transactions, or races across external systems.

## 11. Index Costs on INSERT, UPDATE, and DELETE

Every index is a structure that must be kept up to date. Adding indexes reduces documents scanned on reads while increasing work on the write path.

~~~mermaid
flowchart TD
    A["App inserts or updates document"] --> B["Check constraints & determine changes"]
    B --> C["Update data record"]
    B --> D["Update affected indexes"]
    D --> E["Insert / delete / update index entries"]
    E --> F["Higher I/O, CPU, memory, and storage"]
    C --> G["Complete operation per write concern"]
    F --> G
~~~

Impact table:

| Operation | Possible Index Work | What to Observe |
|---|---|---|
| `INSERT` a document | Inserts entries into all relevant indexes; multikey can add multiple entries per document | Write latency, index footprint, selectivity |
| Update an **indexed field** | Removes/replaces old entries and inserts new ones; for partial indexes, can change membership | Write latency, contention, compaction/logging |
| Update an **unindexed field** | Usually skips unrelated indexes, though document mutation still incurs cost | Document rewrite/relocation, write latency |
| Append element to an indexed array | Can add multikey entries and alter structure | Element count, index key count, document size |
| Remove array element | Can remove obsolete index entries | Delete/update overhead, data history |
| `DELETE` document | Removes entries across all indexes | Index count, multikey entry count |
| Create new index on existing data | Builds index by scanning existing collection | Build duration, CPU, RAM, I/O, live load impact |

Never claim that **every UPDATE touches every index**. If you update `shipping.recipient.name` and the only index is on `customerId`, MongoDB does not need to update the `customerId` index. Still, document updates carry their own cost, and indexes with membership filters like partial indexes must be analyzed carefully.

### 11.1. Write Amplification

**Write amplification** occurs when a small logical business change triggers substantially more storage I/O, logging, or data-structure work than the size of the logical change itself. Indexes are a major contributor.

Suppose a collection has 1.5 million documents and eight indexes. Inserting a new order with 100 line items in `items` creates entries in standard indexes plus potentially many SKU keys in a multikey index on `items.sku`. If each order has only 2–3 line items, the profile looks completely different. Actual entry counts depend on duplicate values, data shape, and index type; measure rather than relying blindly on a naive formula like "indexes × elements."

The key question is: do the p95/p99 read gains justify the **extra index storage, slower writes, and long-term maintenance overhead**?

### 11.2. Frequently Updated Fields

If `status` transitions multiple times over an order's lifecycle, putting `status` into many indexes carries ongoing write cost. By contrast, `createdAt` is usually written once and never modified, so `createdAt` indexes incur no post-creation updates from that field. Factor this business lifecycle distinction into cost analysis.

Nested paths can also be updated: modifying `shipping.city` updates the `shipping.city` index, whereas modifying `shipping.recipient.name` does not touch the city index. On arrays, adding elements or changing indexed values alters multikey entry counts and can be pricier than scalar updates.

## 12. Indexes and Document Size

A large document does not automatically produce a large index if only a small scalar field is indexed, yet **indexing long arrays, objects with many paths, or wide compound keys** inflates index key counts substantially. Distinguish:

1. **Document size:** cost of storing and reading the base payload; updates can grow documents.
2. **Index size:** total keys and auxiliary structures; depends on key fields, document count, array values, cardinality, and index type.
3. **Number of indexes on the collection:** a single write must maintain multiple structures.
4. **Hotness of queries and working set:** indexes help most when the hot working set fits in memory; once indexes exceed RAM, index reads incur disk I/O.
5. **Result payload cost:** even when an index finds the exact document, returning a massive document wastes network and decoding CPU.

For example, a query only needs `orderId`, `status`, and `createdAt`, yet the API returns the entire `items` array of 3,000 items; even with an ideal index, the response stays slow. Use an appropriate **projection**:

~~~javascript
db.orders.find(
  { customerId: "c42" },
  { _id: 1, status: 1, createdAt: 1, totalAmount: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(20);
~~~

Projection shrinks returned fields. In some cases, when an index already contains every field the query needs, MongoDB can execute a **covered query** without fetching the base document. Still, check actual index keys, `_id`, collations, and multikey restrictions—never assume projection guarantees a covered query.

## 13. Reading Execution Plans to Verify Real Index Usage

In MongoDB, inspect execution paths with `explain`. Example:

~~~javascript
db.orders.find({
  customerId: "c42"
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20).explain("executionStats");
~~~

Key fields to inspect (exact structure can vary across versions and engines):

| Metric or Stage | Question to Answer |
|---|---|
| `IXSCAN` | Did it actually scan an index, and which index was chosen? |
| `COLLSCAN` | Is it scanning documents across the collection? |
| `FETCH` | Must it fetch full documents after scanning the index? |
| `SORT` | Is an extra blocking sort needed, or did index order suffice? |
| `nReturned` | How many documents were returned? |
| `totalKeysExamined` | How many index keys were scanned during execution? |
| `totalDocsExamined` | How many documents were examined during execution? |
| `executionTimeMillis` | Engine-reported execution time in the explain context |

A query returning 20 documents after scanning 2 million index keys is not well-tuned even though the stage says `IXSCAN`. The goal is not merely seeing `IXSCAN`, but **minimizing total read work required to return correct results in production workloads**.

Similarly, `totalDocsExamined = 0` may indicate a covered query, though you should inspect the full plan and query semantics to confirm. `executionTimeMillis` from a single `explain` does not replace end-to-end p95/p99 latency under concurrent driver and network load.

### 13.1. Commands for Inspecting Indexes

~~~javascript
// List existing indexes.
db.orders.getIndexes();

// Inspect index usage statistics via aggregation.
db.orders.aggregate([{ $indexStats: {} }]);

// View collection and aggregate index size stats.
db.orders.stats();

// Inspect query plan for an array-element condition.
db.orders.find({
  items: {
    $elemMatch: {
      sku: "SKU-A",
      quantity: { $gte: 2 }
    }
  }
}).explain("executionStats");
~~~

Statistics reflect the observation window and counter rules of each mechanism. For example, usage counters reflect only time since stats initialized or reset; an index rarely hit during daytime traffic might still be critical for a month-end batch job. Diagnostic tools also have overhead and should be used judiciously in production.

## 14. Why More Indexes Do Not Equal Higher Performance

Adding indexes to every field raises write and storage costs without speeding up critical queries. A collection with 20 indexes still suffers large scans if none of those indexes match the key order or prefix needed by the query.

Engines can sometimes combine multiple indexes in one query (*index intersection*), but never assume the planner will always choose intersection or match the efficiency of a purpose-built compound index. For critical queries, compare **one access-pattern compound index** against **multiple single-field indexes** using execution plans and real data.

For example, Q1 and Q2 need two distinct access paths:

~~~javascript
// Q1: history by customer.
db.orders.createIndex(
  { customerId: 1, createdAt: -1, _id: -1 },
  { name: "ix_customer_recent" }
);

// Q2: orders by status.
db.orders.createIndex(
  { status: 1, createdAt: -1, _id: -1 },
  { name: "ix_status_recent" }
);
~~~

Both indexes share the timestamp tail, yet serve queries with different equality prefixes. If Q2 is rare or `status` has massive ties, verify whether the cost is worthwhile. Never blindly add a second index just because one code path calls `find({status:...})`.

A **redundant index** may be one already covered by a wider compound index for your workload, yet before dropping an index, check all queries, sorts, collations, unique/partial/TTL constraints, and operational jobs—never drop an index based solely on similar names.

## 15. Forming Hypotheses to Measure Read Gains and Update Costs

Sound index design must be validated by measuring **both reads and writes**. Suppose we test with 2 million orders: 95% have 1–8 `items`, 4.9% have 20–200 `items`, and 0.1% have up to 1,000 items. These numbers are **purely a synthetic dataset** to model skewed workloads.

Three configurations:

- **A — Baseline:** only the default `_id` index.
- **B — Read-focused:** compound index for Q1 and dotted-path index `items.sku` for Q5.
- **C — Read-heavy:** adds `status + createdAt`, `shipping.city + status`, and compound multikey `items.sku + items.quantity`.

Falsifiable hypotheses:

> H1: At 500 Q1 reads/second, the `(customerId, createdAt DESC, _id DESC)` index will reduce p95 history-read latency compared to baseline A by avoiding collection scans and in-memory sorts.

> H2: Adding extra indexes in C will increase INSERT and `status` update latency compared to B under identical hardware, even though Q2/Q3 run faster.

> H3: As `items` grows from 5 to 500 elements, updating indexed array items and index storage grow enough to warrant splitting part of the data.

A benchmark spec should specify query mix, write rates, duration, warm-up, and data distributions:

~~~yaml
experiment: order-index-tradeoff
dataset:
  orders: 2000000
  itemCountDistribution: "95%: 1-8; 4.9%: 20-200; 0.1%: up-to-1000"
  statuses: ["CREATED", "PAID", "SHIPPED", "CANCELLED"]
workload:
  readRequestsPerSecondTarget: 500
  writeRequestsPerSecondTarget: 100
  queryMix:
    Q1_customer_recent: 0.50
    Q2_status_recent: 0.20
    Q3_city_status: 0.10
    Q5_item_sku: 0.10
    Q6_same_item_condition: 0.10
  mutations:
    - create_order
    - update_status
    - append_item
    - modify_item_quantity
compare: ["A_baseline", "B_targeted_indexes", "C_more_indexes"]
measure:
  - query_p50_p95_p99
  - write_p50_p95_p99
  - operation_errors
  - achieved_throughput
  - keys_examined_and_docs_examined
  - index_size_and_build_time
  - cpu_memory_disk_io
~~~

This YAML describes an experiment design, **not a runnable config file for a specific benchmark tool**. In practice, build matching load generators, data seeders, and telemetry. Never report these synthetic assumptions as real measurements.

### 15.1. Comparison Procedure

1. Record hardware, MongoDB version, topology/replicas, cache settings, driver, and baseline dataset.
2. Seed a dataset with realistic or accurately modeled array lengths and customer skew, including hot customers and missing fields.
3. Run the baseline after warm-up; record p50/p95/p99, error rates, CPU, RAM, I/O, and achieved throughput.
4. Build each index set, tracking **index build time** and live system impact during builds.
5. Re-run the identical workload across multiple trials to separate real differences from noise.
6. Separately measure `INSERT`, indexed-field updates, unindexed-field updates, and long-array updates.
7. Inspect query plans and compare index footprint in RAM/disk; draw conclusions strictly within the test scope.

Never generalize from a single query on 100 records. If the load generator saturates below target RPS, report both **offered load** and **achieved throughput**—never claim the database sustained the target load unverified.

### 15.2. Illustrative Report Table

| Synthetic Metric | A | B | C | Interpretation |
|---|---:|---:|---:|---|
| Q1 p95 | 520 ms | 65 ms | 70 ms | B/C benefit Q1 |
| Q5 p95 | 390 ms | 55 ms | 52 ms | `items.sku` index benefits Q5 |
| Q2 p95 | 420 ms | 415 ms | 75 ms | C improves Q2 |
| INSERT p95 | 12 ms | 18 ms | 31 ms | More indexes increase document creation cost |
| Update `status` p95 | 9 ms | 10 ms | 22 ms | Multiple indexes on `status` increase write cost |
| Extra index storage | 0 GiB | 1.8 GiB | 4.1 GiB | C consumes significantly more space |

**All numbers in this table are synthetic examples for practicing interpretation**, not real MongoDB measurements or promised latencies. Real benchmark reports must include load conditions, trial counts, variance, errors, and supporting metrics; C may be worthwhile if Q2 is business-critical, or wasteful if Q2 is rare.

## 16. Array Updates and Concurrency: Checking Correctness

Indexes locate documents; they do not automatically guarantee array-element updates hit the intended invariant. For example, incrementing the quantity of `SKU-A` in order `o1001`:

~~~javascript
db.orders.updateOne(
  {
    _id: "o1001",
    items: { $elemMatch: { sku: "SKU-A" } }
  },
  {
    $inc: { "items.$.quantity": 1 }
  }
);
~~~

This uses the positional `$` operator targeting the first matching array element within the query context. If business rules forbid two line items with the same SKU in one order, **enforce that invariant explicitly**; an index on `items.sku` does not prevent duplicate SKUs inside a single document.

When multiple elements must update conditionally, MongoDB supports array filters in supported versions:

~~~javascript
db.orders.updateOne(
  { _id: "o1001" },
  { $set: { "items.$[line].unitPrice": 95000 } },
  {
    arrayFilters: [{ "line.sku": "SKU-B" }]
  }
);
~~~

An update within **one document** is atomic at the document level per MongoDB guarantees, whereas updating `orders` and an `inventory` collection together spans multiple documents and may require transactions or compensating workflows depending on requirements. Indexed fields inside `items` can also trigger index updates; never judge write cost solely by `matchedCount`.

### 16.1. Replacing the Whole Document Increases Cost

A pattern that loads JSON into the app, modifies one field, and calls `replaceOne` on the whole document incurs far more payload transfer and mutation work than targeted `$set`, `$inc`, or `$push` updates. Under concurrent edits, it also risks overwriting another client's changes without version/conditional checks. Indexes help locate documents, not prevent lost updates.

Optimistic concurrency example with a version field:

~~~javascript
db.orders.updateOne(
  { _id: "o1001", version: 7 },
  {
    $set: { status: "SHIPPED" },
    $inc: { version: 1 }
  }
);
~~~

If no document matches, handle missing-document vs. stale-version conflicts instead of retrying blindly forever. Do you need a separate index on `version`? When the query already filters by unique `_id`, an extra index on `version` is typically unnecessary for this pattern; understand the query predicates before adding indexes.

## 17. Operational Considerations When Managing Indexes

Creating an index on a tiny collection in a lab finishes instantly. In production with tens of millions of documents, **building, modifying, or dropping indexes is a planned operational change**. Index builds consume CPU, RAM, and I/O and can impact live traffic; rolling/background build behavior and limits depend on MongoDB version, topology, and configuration.

Items to document in an index change ticket:

| Item | Details to Specify |
|---|---|
| Target query | Query ID, caller, frequency, and latency SLO |
| Proposed index | Key pattern, sort direction, name, unique/partial/collation options |
| Data profile | Document count, missing-field rate, array lengths, value distributions |
| Expected benefit | Lower keys/docs examined, sort elimination, lower p95/p99 |
| Cost | Disk footprint, build time, higher write latency, backup/recovery impact |
| Rollout | Maintenance window, monitoring dashboards, abort thresholds |
| Rollback | When to drop/hide index, query impact, rollback sequence |
| Verification | `explain` output and before/after load metrics |

Some MongoDB versions support **hidden indexes** to evaluate query-plan impact before permanently dropping an index; check exact version support. Never drop an index merely because recent counters look low—it might serve a critical periodic job or enforce a constraint.

Limits on index counts, key sizes, multikey combinations, array indexing rules, and query support vary across versions. Never copy numeric limits from another product or another release.

### 17.1. When Collections Are Sharded

In a sharded cluster, collection indexes and the **shard key** are related yet distinct design choices. A query with a great index can still scatter-gather across many shards if it lacks routing predicates on the shard key. Total cost then includes network hops and cross-shard coordination. Unique indexes also carry shard-key and topology rules depending on version. Therefore, on sharded collections, evaluate **query routing**, **write distribution**, and **local indexes** together rather than reading a single-node execution plan in isolation.

## 18. Common Mistakes When Indexing Fields, Arrays, and Paths

| Misconception | Why It Is Wrong | Better Approach |
|---|---|---|
| "Documents are flexible, so indexes auto-discover all fields" | Indexes must still be defined explicitly or via specific features | Catalog query patterns and create targeted indexes |
| "Indexing a parent object covers all child fields" | Path `shipping.city` differs from whole-object `shipping` | Create dotted-path indexes for queried fields |
| "Array indexes work like scalar indexes: one entry per document" | Multikey indexes can generate many keys per document | Measure array lengths and index cost under real distributions |
| "Two predicates on `items.sku` and `items.quantity` match the same element" | They can match two separate objects in the array | Use `$elemMatch` when same-element binding is required |
| "With a compound index, MongoDB binds dotted-path predicates to one element" | Indexes do not alter query semantics | Write the exact query semantics first, then inspect bounds/plans |
| "Indexing every field always makes things faster" | Raises write and storage costs; wrong prefixes go unused | Index selectively for real workloads and measure before/after |
| "If the plan shows `IXSCAN`, the query is already optimal" | It might still scan millions of keys or fetch huge numbers of docs | Check `keysExamined`, `docsExamined`, `nReturned`, and latency |
| "Using projection guarantees a covered query" | May still need `FETCH`, especially with multikey or unindexed fields | Inspect the full execution plan |
| "If an index wasn't queried this week, it's safe to drop" | Periodic batch jobs or uniqueness constraints may rely on it | Review full operational usage and constraints |
| "Measure reads only; no need to measure writes" | Indexes impact INSERT, DELETE, and indexed/array updates | Benchmark both read and write paths |
| "An unboundedly growing array is fine as long as it's indexed" | Document size, multikey limits, and array updates grow costly | Enforce bounds or split into separate entities |
| "Missing fields and `null` mean the same thing to every index" | Missing/null/partial/sparse have distinct semantics | Check schema, predicates, and missing-field cases |

## 19. Practice Lab: From Requirements to Evidence-Backed Indexes

**Prompt:** You are building a MongoDB order-management service. The dataset includes regular customers and a few high-volume buyers; some orders have 1 line item, while others have hundreds; `shipping` may be missing on digital orders.

### Part A — Index Design

1. Write a query fetching a customer's 20 newest orders using `createdAt` and `_id` for deterministic ordering. Propose a compound index and explain why `customerId` comes first.
2. Write a query for paid orders by city sorted by timestamp. Propose a dotted-path compound index, and explain when a separate index might not be warranted.
3. Create an index on `tags`. Explain why this becomes a multikey index when storing arrays.
4. Create an index on `items.sku` and write a query finding orders containing `SKU-A`.
5. Insert a document with two line items: `SKU-A` quantity 1 and `SKU-B` quantity 5. Compare two plain dotted-path conditions vs. `$elemMatch` to find orders with `SKU-A` and quantity at least 3.
6. Propose how to handle orders with 10,000 line items instead of relying solely on array indexes.

### Part B — Measure and Explain

Run in your MongoDB test environment:

~~~javascript
// 1. Inspect existing indexes.
db.orders.getIndexes();

// 2. Run explain on the customer history read path.
db.orders.find({ customerId: "c42" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");

// 3. View index usage statistics.
db.orders.aggregate([{ $indexStats: {} }]);

// 4. Inspect collection stats.
db.orders.stats();
~~~

Then answer:

- Without a matching index, how many documents did the engine examine in the query plan?
- After adding the index, how did `totalKeysExamined` and `totalDocsExamined` change? Did a `SORT` stage appear?
- Did p95/p99 latency improve under concurrent requests through the application/driver?
- After adding 500 elements to `items` on several orders, how did index size and update latency change?
- Does an additional compound index speed up its target query enough to justify build time, RAM, disk, and write latency?

### Part C — Design Scenario

Suppose the order service exposes three APIs:

~~~text
GET /customers/{id}/orders?limit=20
GET /orders?city=DaNang&status=PAID&limit=20
GET /orders?sku=SKU-A&minQuantity=3
~~~

Write the three corresponding MongoDB queries. For the third API, ensure SKU and quantity belong to **the same line item**—never use two independent array-path predicates if that yields wrong matches.

Design an index for each API where justified by measurements, and describe how you verify index usage, write costs when orders mutate, and when you would revisit the underlying data model.

## 20. How to Reason About Indexes for the Document Model

The most effective workflow is:

1. **Analyze domain and query patterns.** Identify equality filters, ranges, sorts, limits, and same-element array predicates.
2. **Inspect document structure.** Scalar fields, nested objects, scalar arrays, object arrays, and dynamic paths have distinct indexing traits.
3. **Choose targeted index keys.** Use single-field, compound, dotted-path, multikey, partial, or wildcard indexes for concrete reasons.
4. **Measure the read path.** Inspect execution plans, keys/docs examined, and p95/p99 latency under realistic load.
5. **Measure the write path.** Evaluate INSERT, UPDATE, DELETE, array mutations, index footprint, and build/maintenance impact.
6. **Refine the data model when needed.** If arrays grow unboundedly or conflicting queries demand excessive indexes, consider splitting entities, creating dedicated read projections, or offloading parts of the workload to specialized engines.

A good index does more than make a query fast on a handful of sample documents. It must **preserve exact query semantics, incur acceptable write overhead, and stay efficient as documents, arrays, and traffic scale**.
