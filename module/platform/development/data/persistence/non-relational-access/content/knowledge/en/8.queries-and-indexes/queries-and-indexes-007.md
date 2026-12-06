# Querying Nested Fields, Arrays, and Optional Attributes

## 1. Why Flexible Data Types Make Queries Easy to Get Wrong

In Java applications accessing NoSQL stores, a record can contain **nested objects**, **arrays**, and **optional fields**. For example, an order holds a shipping address inside the document, multiple line items, and a promotion code present only on some orders. This storage layout fits business domains naturally, yet querying is no longer simply comparing a flat column to a single value.

Three situations easily lead to incorrect results:

1. Wanting orders containing product `SKU-A` with quantity at least 2, yet the two predicates match **two different array elements**.
2. Wanting records “without a promo code”, yet the query confuses an **absent field**, a **null field**, and an **empty string**.
3. Indexing nested fields or arrays, yet queries still scan many documents due to **wrong index field order, missing predicates, or mismatched data organization**.

In the **Queries and Indexes** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, we learn to design and verify queries on MongoDB, then contrast them with Redis, Cassandra, and Neo4j. These four stores correspond to **document, key–value, wide-column, and graph**, offering fundamentally different representation and query capabilities. The goal is choosing **semantically accurate** access paths, measuring performance, using Java drivers safely, and knowing when to remodel data.

After this lesson, you will be able to:

- Write MongoDB queries using **dotted paths**, and use `$elemMatch` when multiple conditions must match the same array element.
- Distinguish `$exists`, `$type`, `null`, `$in`, `$all`, `$size`, and related limitations.
- Understand the role of **multikey indexes, compound indexes, partial indexes**, and `explain` output.
- Map query results and search options to the MongoDB Java Sync Driver without losing missing/null semantics.
- Choose corresponding read models when data lives in Redis, Cassandra, or Neo4j instead of assuming identical query syntax.

## 2. A Sample Dataset and Business Semantics

Suppose MongoDB collection `orders` contains these documents:

~~~javascript
{
  _id: "O-101",
  customerId: "C-7",
  createdAt: ISODate("2026-10-01T10:00:00Z"),
  shippingAddress: { city: "Hà Nội", district: "Ba Đình" },
  items: [
    { lineId: "L-1", sku: "SKU-A", quantity: 1 },
    { lineId: "L-2", sku: "SKU-B", quantity: 4 }
  ],
  tags: ["gift", "priority"],
  promotion: { code: "SAVE10", amount: 10000 }
}

{
  _id: "O-102",
  customerId: "C-7",
  createdAt: ISODate("2026-10-02T10:00:00Z"),
  shippingAddress: { city: "Hà Nội", district: "Đống Đa" },
  items: [
    { lineId: "L-1", sku: "SKU-A", quantity: 3 }
  ],
  tags: ["gift"]
  // No promotion field.
}

{
  _id: "O-103",
  customerId: "C-8",
  createdAt: ISODate("2026-10-03T10:00:00Z"),
  shippingAddress: { city: "Đà Nẵng" },
  items: [],
  tags: [],
  promotion: null
}
~~~

These are **illustrative documents in JavaScript shell syntax**, not strict JSON because of `ISODate` and comments. When testing, use real data with matching IDs, dates, and fields.

Read requirements:

| Business Question | Primary Access Path | Key Watchouts |
|---|---|---|
| Orders of customer `C-7` shipped to Hà Nội | `customerId` + `shippingAddress.city` | Nested fields and compound index |
| Orders containing `SKU-A` with quantity ≥ 2 **in the same line item** | `items` array | Requires `$elemMatch` |
| Orders having both `gift` and `priority` tags | `tags` array | `$all` to require both values |
| Orders **completely missing** the `promotion` field | Optional field path | `$exists: false` |
| Orders with `promotion` present and **value null** | Optional field path | `$type: "null"` on exact field |
| Orders with `promotion.code` | Optional nested document | Check nested path and data type |

First state clearly: **which orders should be returned?** A syntactically valid query returning the wrong result set is a business bug, no matter how fast it runs.

## 3. Querying Nested Documents in MongoDB

### 3.1. Dotted Path: Accessing Subfields

MongoDB uses dot notation to express a field path inside a document:

~~~javascript
db.orders.find({
  customerId: "C-7",
  "shippingAddress.city": "Hà Nội"
})
~~~

On the sample dataset, this returns **O-101 and O-102**. Filtering `shippingAddress.city` selects the `city` field inside `shippingAddress` without requiring other subfields to match.

This differs from matching an **entire subdocument**:

~~~javascript
db.orders.find({
  shippingAddress: { city: "Hà Nội", district: "Ba Đình" }
})
~~~

When matching a subdocument as a single value, structure and **field order** can affect exact BSON matching. When business logic only needs to compare one or more subfields, write explicit dotted paths rather than relying on whole-subdocument equality.

### 3.2. Multiple Conditions on Subfields

~~~javascript
db.orders.find({
  "shippingAddress.city": "Hà Nội",
  "shippingAddress.district": "Ba Đình"
})
~~~

When `shippingAddress` is a **single document** as shown, both paths refer to the same order's address object; the query returns O-101.

However, if `shippingAddresses` is an **array of addresses**, two dotted-path conditions can match two different array elements. In that case, use `$elemMatch` as shown next.

### 3.3. Indexing Nested Paths

~~~javascript
db.orders.createIndex({
  customerId: 1,
  "shippingAddress.city": 1,
  createdAt: -1
})

db.orders.find({
  customerId: "C-7",
  "shippingAddress.city": "Hà Nội"
}).sort({ createdAt: -1, _id: -1 }).limit(20)
~~~

This index is a **candidate** for equality conditions on customer and city followed by chronological sorting. If deterministic ordering across identical `createdAt` values is needed, consider adding `_id` to the index, e.g., `{customerId: 1, "shippingAddress.city": 1, createdAt: -1, _id: -1}`, and re-measure.

Creating an index does not prove it is used: inspect the execution plan, keys/documents examined, returned count, presence of `SORT`, and performance at scale.

## 4. Querying Arrays: Must Conditions Match the Same Element?

### 4.1. Single Condition on Elements

~~~javascript
db.orders.find({ "items.sku": "SKU-A" })
~~~

On an array of documents, `items.sku` finds orders having **at least one** element with `sku = "SKU-A"`. In our sample: O-101 and O-102.

When querying a single condition on elements, dotted-path syntax is typically sufficient.

### 4.2. Classic Trap: Two Independent Conditions on an Array

~~~javascript
db.orders.find({
  "items.sku": "SKU-A",
  "items.quantity": { $gte: 2 }
})
~~~

This query **does not require** `sku = "SKU-A"` and `quantity >= 2` to live in **the same line item**. Order O-101 has `SKU-A` with quantity 1 and another line `SKU-B` with quantity 4, so **O-101 still matches**. O-102 matches too.

If the true requirement is “has **one line item** with SKU-A and quantity ≥ 2”, use `$elemMatch`:

~~~javascript
db.orders.find({
  items: {
    $elemMatch: {
      sku: "SKU-A",
      quantity: { $gte: 2 }
    }
  }
})
~~~

Now **only O-102** matches. All conditions inside `$elemMatch` must hold on **a single array element**.

~~~mermaid
flowchart LR
    A["Order O-101"] --> B["Line 1: SKU-A, quantity=1"]
    A --> C["Line 2: SKU-B, quantity=4"]
    D["Two dotted-path predicates"] --> E["SKU-A on line 1 and quantity>=2 on line 2: MATCHES"]
    F["$elemMatch query"] --> G["No single line meets both conditions: NO MATCH"]
~~~

**Rule:** whenever a business rule says “the same element/line/address”, encode that boundary explicitly in the query rather than relying solely on dotted paths.

### 4.3. Arrays of Scalar Values: `$in`, `$all`, `$size`

~~~javascript
// Has at least one tag in this list.
db.orders.find({ tags: { $in: ["gift", "vip"] } })

// Has both "gift" and "priority" tags (order does not matter).
db.orders.find({ tags: { $all: ["gift", "priority"] } })

// Array tags has exactly 0 elements.
db.orders.find({ tags: { $size: 0 } })
~~~

- `$in` means **any value** in the given list matches the field, including array element matching.
- `$all` requires the array to contain **every specified value**, not just “at least one”.
- `$size` matches **exact array length** against a number; it is not equivalent to “missing field” or “null field”.

In MongoDB, a multikey index can assist many array queries, yet `$size` **cannot be satisfied directly by index bounds for exact array length**. If filtering frequently by element count, consider storing `tagCount` maintained synchronously by the authoritative write path. Adding a count field introduces a new invariant to protect.

### 4.4. Deeply Nested Array Fields

For example, a document containing:

~~~javascript
{
  _id: "O-201",
  deliveries: [
    { warehouse: "W1", packages: [{ sku: "SKU-A", weight: 4 }] },
    { warehouse: "W2", packages: [{ sku: "SKU-B", weight: 8 }] }
  ]
}
~~~

If the requirement is “has **a delivery at W1** containing a package of **SKU-A weighing at least 3**”, nest `$elemMatch` boundaries across **both array levels**:

~~~javascript
db.orders.find({
  deliveries: {
    $elemMatch: {
      warehouse: "W1",
      packages: {
        $elemMatch: {
          sku: "SKU-A",
          weight: { $gte: 3 }
        }
      }
    }
  }
})
~~~

Not all data belongs nested this deeply. Multi-level arrays complicate queries, multikey indexes, and element updates. If an array grows fast or packages need independent querying, consider modeling them as separate records.

### 4.5. Element Queries vs. Element Projection

A `find` filtering a document with `$elemMatch` **does not trim the returned array** down to only matching elements. To return only matching items from an API:

- Use **`$elemMatch` projection** to return the **first matching element** per projection rules.
- If **all matching elements** or transformations are needed, use **aggregation** with `$filter`, `$project`, and payload bounds.
- If returning the full order aggregate with all lines, keeping `items` intact is reasonable; document the API semantics clearly.

Never return a document with full `items` and implicitly assume every element satisfies the filter.

## 5. Optional Attributes: Absent, Null, Empty, and Wrong Type

### 5.1. Four Distinct States

~~~javascript
{ _id: "A" }                               // promotion absent
{ _id: "B", promotion: null }              // promotion present, null
{ _id: "C", promotion: {} }                // promotion is empty object
{ _id: "D", promotion: { code: "" } }      // code present, empty string
~~~

These can carry different business meanings:

- **Absent:** legacy document lacking the field, or feature not applicable.
- **Explicit null:** writer explicitly recorded “unknown”/“none”.
- **Empty object/array:** container created with zero subfields/elements.
- **Empty string:** string value of length 0, not null.

Do not collapse all of them into one state without an explicit data contract.

### 5.2. Accurate MongoDB Query Table

| Goal | Illustrative Query | Notes |
|---|---|---|
| Field **exists**, including null | `{ promotion: { $exists: true } }` | Matches B, C, D |
| Field **does not exist** | `{ promotion: { $exists: false } }` | Matches A |
| Field equals null **or is absent** | `{ promotion: null }` | Matches A and B per MongoDB query semantics |
| Field is present and BSON null type | `{ promotion: { $type: "null" } }` | Targets explicit null, excludes absent field |
| Subpath exists | `{ "promotion.code": { $exists: true } }` | Matches D; empty code still exists |
| Non-empty string code | `{ "promotion.code": { $type: "string", $ne: "" } }` | Check schema if mixed types exist |

If a field is an **array** on some records, type operators can carry array-element semantics. This table assumes `promotion` is a **scalar null or document**, matching the sample data; test separately if schemas allow arrays too.

**Critical note:** `{field: null}` is not an “explicit null only” query. It also matches documents **missing that field**. When distinguishing them, use `$exists` or `$type` appropriately and test with sample records.

### 5.3. `$ne` Does Not Imply “Field Exists”

~~~javascript
db.orders.find({ "promotion.code": { $ne: "SAVE10" } })
~~~

On a scalar path like this example, “not equal to SAVE10” also **matches documents missing the field**. Therefore, if the rule is “has a promo code, and it is not SAVE10”, specify explicitly:

~~~javascript
db.orders.find({
  "promotion.code": {
    $exists: true,
    $ne: "SAVE10"
  }
})
~~~

To enforce **non-empty and string-typed**, add type and value filters or manage via schema validation. Never assume negation operators are automatically safe on optional fields.

### 5.4. Data Types Matter to Queries

MongoDB stores typed BSON. `"10"` (string) and `10` (number) are not identical; comparisons, collations, and BSON type-bracketing rules alter outcomes. Store dates as date types when running range queries rather than mixing date strings in varying formats.

Example type check for legacy records:

~~~javascript
db.orders.find({ "promotion.amount": { $type: "number" } })
~~~

If documents contain string or object `promotion.amount`, plan a **migration**, invalid-data handling, or read-model contract; never silently coerce every value to `double`, which corrupts currency precision.

## 6. Designing MongoDB Indexes for Nested Fields and Arrays

### 6.1. Dot Notation in Indexes

Index paths must align with query paths:

~~~javascript
db.orders.createIndex({
  customerId: 1,
  "shippingAddress.city": 1,
  createdAt: -1,
  _id: -1
})
~~~

This index is a candidate when filtering by `customerId` and `shippingAddress.city` and sorting `createdAt` descending, `_id` descending. **Field order inside a compound index dictates usability** for filtering/sorting. An index is not “optimal for every query containing the same set of fields”.

### 6.2. Multikey Indexes for Arrays

When indexing an array field, MongoDB creates a **multikey index** covering its elements. Example:

~~~javascript
db.orders.createIndex({
  customerId: 1,
  "items.sku": 1
})
~~~

Queries combining `customerId` and `items.sku` can leverage this index. However:

- A document with many array items generates more index entries and write work.
- A **compound multikey index** restricts indexing **multiple independent array fields** in the same document. Never carelessly combine two parallel arrays in one compound index.
- When multiple conditions target an array of documents, `$elemMatch` structure and index paths shape how *index bounds* combine.
- Queries returning documents may still **FETCH** documents to verify predicates or project fields; an index scan does not equal a covered query.

To search lines satisfying both `sku` and `quantity`, evaluate a compound index on subfields under `items`, but **verify with `explain` and real data**. Adding an index alone never fixes logic bugs from forgetting `$elemMatch`.

### 6.3. Partial Indexes and Sparse Indexes

Optional fields may appear on few documents. Indexing every record can waste space and write effort.

~~~javascript
db.orders.createIndex(
  { "promotion.code": 1 },
  {
    partialFilterExpression: {
      "promotion.code": { $exists: true }
    }
  }
)
~~~

A **partial index** includes only documents matching the configured filter. Queries must supply predicates **sufficient for the optimizer to prove no results are missed** before the index is eligible. Check with `explain`; never assume every non-null query uses a partial index.

**Sparse indexes** omit documents missing the indexed field, but offer less control than partial indexes. On a single-field index, a sparse index typically stores only documents containing that field (including explicit null). Never rely blindly on a sparse index when querying for **absent** fields. For compound/special indexes, verify exact semantics against documentation and version.

### 6.4. Indexes Are Not Free

| Factor | Impact |
|---|---|
| Index count | Increases write cost and storage; pressures RAM/working set |
| Large arrays | Generates many index entries and slows updates |
| Skewed data | Index can be unselective, forcing many document reads |
| Rare optional fields | Partial indexes shrink footprint when queries match |
| Sorting and pagination | Requires ordered index/tie-breaker, not just filter field indexes |
| Schema evolution | Old queries/indexes may become suboptimal or semantically wrong |

Pick **fewer indexes aligned to critical queries**, not “index every field” just in case.

## 7. Using `explain` to Prove the Access Path

Example:

~~~javascript
db.orders.find({
  customerId: "C-7",
  "shippingAddress.city": "Hà Nội"
}).sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats")
~~~

Metrics to inspect in real output:

| Metric / Concept | Question It Helps Answer |
|---|---|
| `winningPlan` | Which access strategy did the database pick? |
| `IXSCAN`, `COLLSCAN`, `FETCH`, `SORT` | Where do index scans, collection scans, document fetches, and sorting happen? |
| `totalKeysExamined` | How many index keys were inspected? |
| `totalDocsExamined` | How many documents were inspected? |
| `nReturned` | How many documents were returned? |
| `executionTimeMillis` | What runtime was observed on this execution? |

Output details and field locations can vary across MongoDB versions and execution engines; avoid brittle parsing tied to an unverified JSON path. On tiny collections, `COLLSCAN` is not necessarily wrong; at millions of documents, that scan becomes a bottleneck.

**Diagnostic reasoning:** if a query returns 20 documents after examining 500,000 documents, revisit the access pattern, index, predicates, array sizes, and selectivity. If `totalDocsExamined` is low while the API stays slow, check network, connection pools, payload sizes, serialization, and other request queries.

Measure **p50/p95/p99 at the repository/API under real load** rather than relying on a single `explain` timing as sole proof of meeting SLOs.

## 8. Java Sync Driver Example: Combining Nested Paths and `$elemMatch`

The snippet below uses the MongoDB Java Sync Driver with an application-managed `MongoCollection<Document>`. It finds orders for a customer in a city containing **a single line item** matching `sku` and `quantity`.

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.conversions.Bson;

import java.util.ArrayList;
import java.util.List;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.elemMatch;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Projections.fields;
import static com.mongodb.client.model.Projections.include;
import static com.mongodb.client.model.Sorts.orderBy;
import static com.mongodb.client.model.Sorts.descending;

final class MongoOrderQueryAdapter {
    private final MongoCollection<Document> orders;

    MongoOrderQueryAdapter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    List<Document> findMatchingOrders(
        String customerId,
        String city,
        String sku,
        int minQuantity,
        int limit
    ) {
        if (minQuantity < 1 || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid query limits");
        }

        Bson filter = and(
            eq("customerId", customerId),
            eq("shippingAddress.city", city),
            elemMatch("items", and(
                eq("sku", sku),
                gte("quantity", minQuantity)
            ))
        );

        Bson projection = fields(
            include("_id", "customerId", "createdAt",
                    "shippingAddress", "items")
        );

        return orders.find(filter)
            .projection(projection)
            .sort(orderBy(
                descending("createdAt"),
                descending("_id")
            ))
            .limit(limit)
            .into(new ArrayList<>());
    }
}
~~~

Notes:

1. `elemMatch` guarantees **sku and quantity belong to the same item**, preventing false positives like O-101.
2. The `projection` above **still returns the full `items` array** of matched documents, not just the matched item.
3. `limit` must be **enforced on the server**, not by loading all results into Java and calling `subList`.
4. With `_id` as a sort tie-breaker, evaluate indexes aligned with both filters and sort order.
5. The snippet uses `Document` to focus on the query; production adapters should map to validated DTOs/domain types.
6. Driver, pools, timeouts, TLS, authentication, and client lifecycle belong to infrastructure; never instantiate a new `MongoClient` per request.

Calling `include("_id", ...)` retains `_id` in the response. If only a subset of the array is needed, use appropriate projections or aggregations instead of slicing unbounded payloads after download.

### 8.1. An Optional Filter Should Not Mean `null`

A search API may allow **omitting the city condition**, which differs from querying `shippingAddress.city = null`. Model cleanly by separating **unrequested filter** from **filtering for a specific value**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import org.bson.conversions.Bson;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

final class OrderSearchFilters {
    private OrderSearchFilters() {}

    static Bson orderSearchFilter(
        String customerId,
        Optional<String> city
    ) {
        List<Bson> conditions = new ArrayList<>();
        conditions.add(eq("customerId", customerId));
        city.ifPresent(value ->
            conditions.add(eq("shippingAddress.city", value))
        );
        return and(conditions);
    }
}
~~~

`Optional.empty()` here means **do not filter by city**. It does not mean “find missing city”. If the API needs `IS_MISSING`, `IS_NULL`, and `HAS_VALUE`, model an explicit multi-state filter type such as an enum or sealed type.

### 8.2. Distinguishing Absent and Explicit Null When Reading BSON

~~~java
import org.bson.Document;

static String promotionState(Document order) {
    if (!order.containsKey("promotion")) {
        return "ABSENT";
    }
    Object value = order.get("promotion");
    if (value == null) {
        return "EXPLICIT_NULL";
    }
    if (!(value instanceof Document)) {
        return "INVALID_TYPE";
    }
    Document promotion = (Document) value;
    return promotion.containsKey("code")
        ? "OBJECT_WITH_CODE_FIELD"
        : "OBJECT_WITHOUT_CODE_FIELD";
}
~~~

This illustrates **field presence**; `OBJECT_WITH_CODE_FIELD` can still hold `code = null` or an empty string. For strict validation, check types, lengths, and invariants further. Unconditional `getString("promotion")` or unchecked casts throw exceptions on schema drift.

## 9. Redis: Key Lookups Are Not a Document Query Engine

Core Redis centers on **keys** and structures like String, Hash, List, Set, and Sorted Set. You cannot directly translate MongoDB examples into `WHERE shippingAddress.city=...` over a Redis JSON String without additional indexing/query capabilities.

### 9.1. Three Common Representations

~~~text
# 1. Store full JSON (Redis String):
SET order:O-101:json '{"customerId":"C-7","shippingAddress":{"city":"Hà Nội"}}'

# 2. Flat Hash selecting frequently read fields:
HSET order:O-101:summary customerId C-7 shippingCity "Hà Nội" status PAID

# 3. Application-maintained secondary index sets:
SADD customer:C-7:orders O-101 O-102
SADD city:Hanoi:orders O-101 O-102
~~~

In the examples:

- With **JSON Strings**, core Redis creates no index on `shippingAddress.city`. Filtering inside requires reading/parsing values in the app (unsuitable across many keys) or using JSON search modules configured for your version.
- With **Hashes**, `shippingCity` is a flat application-defined field; Hash fields do not create store-wide query indexes.
- With **Sets**, the app can intersect ID sets with `SINTER` and then fetch per-ID data. Yet every mutation to source data and index sets must stay **synchronized, reconciled, and recoverable**.

`SCAN` iterates keys via cursor, **not as a query index returning arbitrary attribute matches immediately**. Never run `KEYS *` for live production searches.

### 9.2. Sets and Optional Attributes

~~~text
SADD order:O-101:tags gift priority
SISMEMBER order:O-101:tags gift
HGET order:O-101:summary promotionCode
HEXISTS order:O-101:summary promotionCode
~~~

`SISMEMBER` checks Set membership, unordered. `HEXISTS` distinguishes **whether a Hash field is present**. Redis Hashes have no BSON-like null field value; if explicit null is needed, define custom encoding/schema and never pick an arbitrary sentinel string that could collide with real values.

**Important difference:** storing `promotionCode` in a Redis Hash vs. a MongoDB document gives distinct representations. Never assume empty strings, absent fields, and `null` carry identical semantics across both systems.

### 9.3. RedisJSON and Query Modules

Where infrastructure includes RedisJSON or JSON search/indexing capabilities, you can access paths inside JSON rather than reading whole Strings. Still, **syntax, indexing, consistency, and deployment availability** depend on product, module, and version—not core Redis defaults.

In Java, pick Lettuce/Jedis or supported integrations; design indexes before serving flexible attribute queries. If access patterns require ad-hoc multi-field optional filtering, consider a dedicated search/read model instead of growing complex manual Redis index sets.

## 10. Cassandra: Collections/UDTs Do Not Equal Arbitrary Nested Filtering

Cassandra is a **wide-column database** oriented around **primary keys/partition keys**. CQL supports `list`, `set`, `map`, and `udt`, yet does not turn a Cassandra table into a document collection supporting arbitrary nested-path queries.

### 10.1. Designing Tables Around Questions to Answer

If the app frequently asks: “Customer C-7's orders in Hà Nội, newest first”, a read model can use:

~~~sql
CREATE TABLE orders_by_customer_city (
    customer_id text,
    city text,
    created_at timestamp,
    order_id text,
    status text,
    PRIMARY KEY ((customer_id, city), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);

SELECT order_id, status, created_at
FROM orders_by_customer_city
WHERE customer_id = 'C-7'
  AND city = 'Hà Nội'
LIMIT 20;
~~~

This schema is **designed for a specific query**, using composite partition key `(customer_id, city)` and chronological clustering. If a customer/city accumulates huge order counts, add a **time bucket** to the partition key to cap partition size; multi-bucket queries must then be coordinated. Decide using real data skew, retention, and p99 latency.

To filter by `items.sku`, do not expect Cassandra to scan a UDT list via `WHERE items.sku = ...` like MongoDB. Consider:

- An **`orders_by_sku` table** or SKU-keyed projection if that query is frequent.
- A search/index capability supported by your version/deployment, evaluated for cost independently.
- A companion search engine when flexible multi-predicate querying is vital.

### 10.2. CQL Collections, Indexes, and Limits

Cassandra supports operators and index types on collections in specific configurations/versions, yet **never assume every `CONTAINS`, `CONTAINS KEY`, or UDT/collection path query works and scales well**. Indexes may be SAI/secondary indexes with schema, partition, and data-type constraints.

Before indexing collections/UDTs:

1. Verify exact available **Cassandra version, driver version, and index type**.
2. Test exact subfield query syntax/support on real schemas.
3. Measure selectivity, touched partitions, and p95/p99.
4. Assess large collection updates, tombstones/compaction, and index storage cost.

`ALLOW FILTERING` does not make a path-less query cheap; it executes via broader filtering/scanning. Never use it as a Band-Aid for partition-key design under heavy workloads.

### 10.3. Optional Columns Differ from MongoDB Absent/Null

In Cassandra, missing, deleted, or null column values follow cell/tombstone semantics and driver bind behavior; you cannot replicate MongoDB's BSON explicit-null vs. absent distinction verbatim.

With Java Driver 4.x:

- `setToNull(...)` signals writing null in supported operations, potentially generating deletes/tombstones per Cassandra semantics.
- `unset(...)` means **leave that parameter/column untouched** in supported contexts, not “write null”.
- `Optional<T>` at the application layer expresses only part of the intent; patch updates must distinguish **do not change**, **clear value**, and **set new value**.

Never write an API `updateCustomer(Optional<String> city)` that defaults `Optional.empty()` to deleting the column; callers intending to skip updating a field would lose data.

## 11. Neo4j: Scalar Properties, List Properties, and Graph Relationships

Neo4j stores **nodes/relationships and properties**. Properties can be scalars or lists of supported types; **arbitrary nested maps or lists of nested documents are not stored verbatim as BSON-like properties**. In Cypher, lists/maps can act as **parameters and intermediate values** to construct nodes/relationships.

### 11.1. Querying Optional Properties

~~~cypher
MATCH (o:Order)
WHERE o.promotionCode IS NOT NULL
RETURN o.id, o.promotionCode;

MATCH (o:Order)
WHERE o.promotionCode IS NULL
RETURN o.id;
~~~

In Neo4j graph properties, **null generally means the property is absent**; setting a property to `null` removes it per Cypher semantics. Thus you cannot apply MongoDB's “explicit null vs. absent” distinction to Neo4j properties directly. If business logic must distinguish “not entered” from “confirmed none”, store a **separate status property** or a dedicated node/relationship representing that fact.

### 11.2. Querying Tags in List Properties

~~~cypher
MATCH (o:Order)
WHERE $tag IN coalesce(o.tags, [])
RETURN o.id;
~~~

This checks membership in a list property. `coalesce(o.tags, [])` turns a missing field into an empty list for **this filtering purpose** without conflating those states in the domain model. For multiple required tags, use `all(tag IN $requiredTags WHERE tag IN coalesce(o.tags, []))` and measure the execution plan. When tags carry their own identities, attributes, and query relationships, modeling `Tag` nodes and `HAS_TAG` relationships often fits better.

### 11.3. Nested Business Objects as Nodes and Relationships

~~~cypher
MATCH (o:Order {id: $orderId})-[:HAS_LINE]->(line:OrderLine)
WHERE line.sku = $sku AND line.quantity >= $minimum
RETURN o.id AS orderId, collect(line.id) AS matchingLineIds;
~~~

Both `sku` and `quantity` predicates bind to the **same `line` variable**, matching the intent of MongoDB's `$elemMatch` on a document array element.

If address is an optional node:

~~~cypher
MATCH (o:Order {id: $orderId})
OPTIONAL MATCH (o)-[:SHIP_TO]->(address:Address)
RETURN o.id AS orderId, address.city AS city;
~~~

`OPTIONAL MATCH` preserves the `Order` row when no relationship exists, returning null for unmatched pattern variables. Place `WHERE` predicates carefully so you do not accidentally turn an optional relationship into a required one or drop orders lacking addresses.

### 11.4. Indexes and Traversal

~~~cypher
CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order) REQUIRE o.id IS UNIQUE;

CREATE INDEX line_sku_index IF NOT EXISTS
FOR (line:OrderLine) ON (line.sku);
~~~

Indexes/constraints locate **starting nodes** fast. They do not make wide relationship traversals or huge node counts cheap. Use `EXPLAIN` or `PROFILE` to inspect plans, estimated/actual rows, page cache hits, and degrees; bound traversal depth and result counts where needed.

## 12. Comparing Four Stores Across Business Questions

| Question | MongoDB | Core Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| Subfield `address.city` | Dotted path, subfield index | Flat Hash/key or JSON parse; no default nested query | Keyed read model; UDTs do not create general filter paths | Property on Address node or relationship |
| Single item matching SKU and quantity | `$elemMatch` | Must model keys/sets/JSON extensions | Item-keyed table/query model or supported index | Same `line` variable in one pattern |
| Array containing two tags | `$all` | Sets + membership/intersection | Collection query per index/version; prefer query-driven model | List property with `all` or HAS_TAG edges |
| Absent field | `$exists:false` | Key/Hash field absent via `EXISTS`/`HEXISTS` | Column value/UNSET/tombstone per CQL semantics | `IS NULL` for absent property |
| Explicit null distinct from absent | Distinguished via `$type:"null"` and `$exists` | Needs custom encoding; Redis Hash has no BSON null | Different from BSON; use domain status if needed | No stored null property like BSON |
| Indexes | B-tree/multikey/partial per query | Key lookup or app/module-maintained indexes | Partition/clustering, version-specific index features | Property indexes/constraints + graph traversal |

**General lesson:** the same domain object does not require identical query representations across all four systems. Use application ports/contracts expressing **read intent**, letting each adapter pick queries suited to its store's mechanics.

## 13. Workflow from Query to Model and Indexes

~~~mermaid
flowchart TD
    A["Describe business question + expected result"] --> B{"Filtering a subfield, array, or optional field?"}
    B --> C["Nested path: pick predicate and index"]
    B --> D["Array: same element required?"]
    B --> E["Optional: absent/null/empty/value"]
    D --> F{"Same element?"}
    F -- "Yes" --> G["$elemMatch or same-variable pattern"]
    F -- "No" --> H["Independent conditions as required"]
    C --> I["Choose access path per database"]
    E --> I
    G --> I
    H --> I
    I --> J["Verify correctness with control/counterexample data"]
    J --> K["Index/query plan + real load"]
    K --> L["Measure p95/p99, resources, costs"]
    L --> M["Finalize schema, migration, API contract"]
~~~

Apply these steps:

1. **Translate the business question into logical conditions**, e.g., “there exists *one* line item with SKU-A and quantity≥2”.
2. **Design negative control cases**, e.g., O-101 having SKU-A on one line and quantity≥2 on another. If the query returns O-101, it is wrong.
3. **Specify optional field semantics**, covering null, absent, empty object, empty string, and invalid types.
4. **Pick representations and access paths** fitting MongoDB/Redis/Cassandra/Neo4j instead of translating command names literally.
5. **Select indexes for filter + sort + pagination**, then measure under realistic data and skew.
6. **Define write ownership and consistency** for indexes/read models/caches, especially across stores.
7. **Verify failure and migration cases**, checking what legacy documents lacking new fields produce.

## 14. Testing Semantics, Consistency, and Query Errors

### 14.1. Minimal Test Matrix

| Input / Record | Assertion |
|---|---|
| `items` has SKU-A qty=1 and SKU-B qty=4 | Same-element query must **not** match SKU-A qty≥2 |
| `items` has SKU-A qty=3 | Same-element query matches |
| `items=[]` | Must not match as a valid line item |
| `promotion` completely missing | `$exists:false` matches; `{promotion:null}` can also match |
| `promotion=null` | `$exists:true` and `$type:"null"` match |
| `promotion={}` | Object exists, `promotion.code` missing |
| `promotion.code=""` | Field exists as empty string |
| `promotion.amount` stored as string instead of number | Never silently coerced to valid money value |
| Multiple documents sharing `createdAt` | Deterministic pagination via tie-breaker |
| Order mutates between two reads | API specifies snapshot/consistency or tolerates live shifts |

### 14.2. When Data Mutates During Pagination

Large `skip` values waste work skipping documents. Moreover, inserts/deletes between pages cause duplicates or omissions. For lists sorted by `createdAt DESC, _id DESC`, **keyset pagination** uses the key pair to identify subsequent pages; comparisons must align with sort order and types. When an invariant snapshot across multiple requests is mandatory, keyset alone is insufficient: apply snapshot/version policies or matching business strategies.

In Cassandra, use driver paging state aligned with the query and configuration; never treat it as an immutable snapshot across mutations. In Neo4j, specify explicit `ORDER BY` and evaluate keyset/consistency as needed.

### 14.3. Indexes Do Not Fix Stale Reads

Reads from replicas, Redis caches, or Cassandra/Neo4j read models can observe stale data despite great indexes. Correctness requires separating:

- **Query correctness:** selecting the right documents/elements for the observed data.
- **Read consistency:** whether the node/replica/read model is fresh enough.
- **Schema semantics:** whether missing/null/invalid types are interpreted accurately.
- **Write synchronization:** whether secondary indexes/projections keep up with the source of truth.

In Java applications, timeouts or connection failures must never be interpreted as empty results. Separate `not found` from I/O errors, codec/schema errors, and authorization denials.

## 15. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Two dotted paths on a document array when same item is required | False positives | Use `$elemMatch` |
| Using `{field:null}` to match **only** explicit null | Matches missing-field documents too | Use `$type:"null"` on exact schema |
| Using `$ne` assuming field exists | Matches documents missing the field | Add `$exists:true`/validation if needed |
| Confusing `$all` and `$in` | Wrong AND/OR set relation | Build expected-result truth table first |
| Assuming an index makes every array query fast | Scans many index entries / heavy FETCH | Inspect `explain`, selectivity, array lengths |
| Using `$size` expecting direct index filtering | Expensive document scans | Re-measure; denormalize count only when vital and keep synced |
| Moving MongoDB JSON into Redis Strings and querying with SCAN | Full key scans, slow and unstable | Design secondary keys/indexes or fitting read model |
| Using `ALLOW FILTERING` instead of Cassandra partition keys | Large scans, poor p99 | Design query tables or evaluated indexes |
| Storing arbitrary nested maps as Neo4j properties | Type errors / no real graph traversal | Use nodes and relationships or intentional modeling |
| Mixing `null`, absent, and empty in Java mappers | Lost meaning or accidental deletions | Schema contracts and per-state tests |
| Adding every conceivable index | Inflated write cost, RAM, storage | Keep indexes backed by measured workloads |
| Skipping post-migration query checks | Legacy records silently dropped | Test multi-version data, backfills, and monitoring |

## 16. Hands-On Practice

**Context:** A Java service uses MongoDB as the order source of truth; Redis caches summaries; Cassandra stores per-customer history; Neo4j models customer–product relationships. The API must support search criteria:

- Filter by `customerId` (required).
- Optional filter by `shippingAddress.city`.
- Optional SKU and minimum quantity **in a single line item**.
- Filter orders carrying both `gift` and `priority` tags.
- Filter orders that **have never had** a `promotion` field.
- Return the 20 newest orders with stable pagination when creation timestamps collide.

**Tasks:**

1. Write a MongoDB query filtering SKU-A, `quantity >= 2` in the **same item**, and explain why O-101 must not match.
2. Write MongoDB predicates selecting orders with **both tags** and another selecting **at least one** of the two tags.
3. Write three queries distinguishing absent `promotion`, explicit null, and present `promotion.code`.
4. Propose two candidate compound indexes for queries with and without the SKU condition. Explain filter order, sorting, and multikey indexing.
5. Show how a Java port expresses an unrequested `city` filter distinctly from requiring `city` to be absent in the database.
6. If Redis stores only JSON Strings and Cassandra partitions by `customerId`, state which queries can be served directly and which need suitable read models/indexes.
7. For Neo4j, write a pattern ensuring `sku` and `quantity` apply to the **same line-item node**. Show how to model an optional address.
8. Draft a performance validation plan covering `explain`, docs/keys examined, p95/p99, cache lag, and stale-projection drift.

### Guided Answers with Explanations

**Question 1:**

~~~javascript
db.orders.find({
  items: {
    $elemMatch: {
      sku: "SKU-A",
      quantity: { $gte: 2 }
    }
  }
})
~~~

O-101 has SKU-A with quantity 1, so no single item meets both conditions. O-102 has SKU-A with quantity 3 and matches.

**Question 2:** use `{tags: {$all:["gift","priority"]}}` for **both**, and `{tags: {$in:["gift","priority"]}}` for **at least one**. Specify business rules for missing or mistyped tags.

**Question 3:** use `{promotion: {$exists:false}}`, `{promotion: {$type:"null"}}`, and `{"promotion.code": {$exists:true}}`. Never use `{promotion:null}` when targeting only explicit null.

**Question 4:** one candidate is `{customerId:1, "shippingAddress.city":1, createdAt:-1, _id:-1}` for city-filtered queries; another is `{customerId:1, "items.sku":1, createdAt:-1, _id:-1}` for SKU queries. When adding `$elemMatch` quantity and sorting, test filter/sort efficiency and multikey behavior; you may need another index or bounded sorting. Never assume either index optimizes all filter combinations automatically.

**Question 5:** use a filter type representing an unrequested state (e.g., `Optional.empty()` for **omit filter**, plus a separate enum if the API supports **IS_MISSING**) instead of ambiguous `null` arguments.

**Question 6:** Redis needs secondary keys/indexes or search extensions. Cassandra works well when queries start with the designed partition key; arbitrary filtering by city, SKU, or tags usually requires query-driven read models or verified indexing capabilities.

**Question 7:** use `MATCH (o:Order)-[:HAS_LINE]->(line:OrderLine) WHERE line.sku=$sku AND line.quantity >= $minQuantity`; both conditions apply to `line`. Use `OPTIONAL MATCH` for the address relationship to retain orders without addresses.

**Question 8:** run control datasets, inspect plans and examined keys/documents, measure end-to-end API latency, error rates, and read-model sync lag. A fast index never proves a query is right if conditions accidentally mix across separate elements.

## 17. Key Takeaways

**Nested fields** demand explicit query paths; **arrays** demand knowing whether predicates must match **the same element**; **optional fields** demand distinguishing **absent, null, empty, and wrong types**. In MongoDB, the core tools are dotted paths, `$elemMatch`, `$exists`, `$type`, array operators, multikey indexes, and `explain`.

In Java applications accessing **MongoDB, Redis, Cassandra, and Neo4j**, never force identical syntax across four storage models. Start from **the business question and exact expected result set**, choose fitting representations and indexes, enforce query bounds, and verify performance on realistic data. Finally, confirm consistency contracts, data ownership, and error handling so queries are both **correct** and **operationally reliable**.
