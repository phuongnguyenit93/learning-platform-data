# Filtering by Key, Field, Path, or Relationship Pattern in NoSQL

## 1. Problem statement: "finding data" takes many forms

In an e-commerce application, users may ask:

- "Open the order with ID `ORD-1001`."
- "List paid orders for customer `C007`."
- "Find orders shipped to Hanoi."
- "Find orders containing **a line item** buying product `P10` with quantity at least 2."
- "Find all products purchased by customers who placed an order this month."

All of the questions above are **queries**, yet how matching records are identified varies greatly. Some queries know the **identifying key** upfront; some filter by **attributes**; some traverse **nested objects/arrays**; and some express **relationship patterns across multiple entities**.

In NoSQL, there is no single query mechanism shared across all database types:

- **Key–value** optimizes lookups by key.
- **Document databases** allow filtering by fields, nested paths, and array conditions.
- **Wide-column** stores usually require queries to match the chosen partition key and clustering keys.
- **Graph databases** represent relationships as edges and enable matching path patterns between nodes.

This lesson focuses on **choosing the right filtering style for the question and storage model**, then verifying execution efficiency rather than merely writing valid syntax.

## 2. Four core filtering styles

| Filtering type | Illustrative question | Matched unit | Points to watch |
|---|---|---|---|
| **By key** | What is order `ORD-1001`? | Identifying key or partition key | ID known upfront; usually a direct access path |
| **By field** | Which orders have `status = PAID`? | Flat attribute, numeric/date range, value set | Is there an index or must it scan? |
| **By path** | Which orders have `shipping.city = Hanoi`? | Nested attribute or array element | Do multiple conditions apply to the same array item? |
| **By relationship pattern** | Which products did customer C007 buy? | Nodes, edges, edge types, directions, paths | How many hops, and what is the fan-out? |

**Filtering** determines which items match a condition; **sorting** decides return order; **projection** selects which fields to output; **pagination** bounds the number of results per fetch. These four concerns are related but should not be conflated.

Example:

```text
filter: tenant = T01 AND status = PAID
    |
    v
sort: createdAt descending, _id descending
    |
    v
limit: 20 orders / page
    |
    v
projection: _id, createdAt, status, totalVnd
```

This is a concrete query pattern. To optimize it, you must know the **starting point, the candidate dataset examined, and the supporting index type**.

## 3. Illustrative order dataset

The MongoDB examples use the `orders` collection in `mongosh`, assuming an **empty test database**. The dataset contains four orders across two tenants:

```javascript
db.orders.insertMany([
  {
    _id: "ORD-1001",
    tenantId: "T01",
    customerId: "C007",
    status: "PAID",
    createdAt: ISODate("2026-11-10T08:30:00Z"),
    totalVnd: 520000,
    shipping: {
      recipient: "Mai",
      city: "Hanoi",
      district: "Cau Giay"
    },
    items: [
      { sku: "P10", quantity: 2, unitPriceVnd: 150000 },
      { sku: "P20", quantity: 1, unitPriceVnd: 220000 }
    ],
    labels: ["gift", "priority"]
  },
  {
    _id: "ORD-1002",
    tenantId: "T01",
    customerId: "C007",
    status: "PENDING",
    createdAt: ISODate("2026-11-11T10:00:00Z"),
    totalVnd: 420000,
    shipping: {
      recipient: "Mai",
      city: "Da Nang",
      district: "Hai Chau"
    },
    items: [
      { sku: "P10", quantity: 1, unitPriceVnd: 150000 },
      { sku: "P30", quantity: 3, unitPriceVnd: 90000 }
    ],
    labels: ["standard"]
  },
  {
    _id: "ORD-1003",
    tenantId: "T01",
    customerId: "C008",
    status: "PAID",
    createdAt: ISODate("2026-11-12T09:00:00Z"),
    totalVnd: 660000,
    shipping: {
      recipient: "Binh",
      city: "Hanoi",
      district: "Ba Dinh"
    },
    items: [
      { sku: "P20", quantity: 3, unitPriceVnd: 220000 }
    ],
    labels: ["gift"]
  },
  {
    _id: "ORD-2001",
    tenantId: "T02",
    customerId: "C007",
    status: "PAID",
    createdAt: ISODate("2026-11-13T14:00:00Z"),
    totalVnd: 600000,
    shipping: {
      recipient: "An",
      city: "Hanoi",
      district: "Dong Da"
    },
    items: [
      { sku: "P10", quantity: 4, unitPriceVnd: 150000 }
    ],
    labels: ["priority"]
  }
]);
```

This is learning data and omits full fees, discounts, taxes, and payment lifecycles. Both tenants can share `customerId = "C007"`; therefore **do not treat `customerId` alone as globally unique**.

Structure of one document:

```text
Order ORD-1001
├── tenantId: T01
├── customerId: C007
├── status: PAID
├── createdAt: Date
├── shipping: object
│   ├── recipient: Mai
│   ├── city: Hanoi
│   └── district: Cau Giay
├── items: array
│   ├── {sku: P10, quantity: 2, unitPriceVnd: 150000}
│   └── {sku: P20, quantity: 1, unitPriceVnd: 220000}
└── labels: ["gift", "priority"]
```

With this collection, we will analyze questions best answered by **key, field, and path**.

## 4. Filtering by key: knowing the exact identifier

### 4.1. MongoDB: lookup by `_id`

```javascript
db.orders.findOne({ _id: "ORD-1001" });
```

The result is document `ORD-1001` if it exists. In a standard MongoDB collection, `_id` has a unique index, so lookup by `_id` is a natural access path for a detail screen.

If the data source stores `_id` as a string, querying with `ObjectId("...")` cannot automatically match a string with similar text. **The key's data type is part of the matching condition.**

To look up by a business key pair, such as `tenantId + externalOrderNo`:

```javascript
db.orders.findOne({
  tenantId: "T01",
  externalOrderNo: "WEB-1234"
});
```

This query is only meaningful if the collection actually has an `externalOrderNo` field. In Section 3's sample data, that field does not exist yet so the result will be `null`. If this is a real business key, define a uniqueness rule and suitable index:

```javascript
db.orders.createIndex(
  { tenantId: 1, externalOrderNo: 1 },
  {
    unique: true,
    partialFilterExpression: {
      externalOrderNo: { $type: "string" }
    }
  }
);
```

This partial unique index applies only to documents where `externalOrderNo` is a string; whether to use it depends on data policy. Do not create an index just because you can write the condition—confirm **whether the query actually occurs in the application**.

### 4.2. Redis: retrieval by key

In Redis, a key–value design might store:

```redis
HSET order:T01:ORD-1001 status PAID customerId C007 totalVnd 520000
HGETALL order:T01:ORD-1001
HGET order:T01:ORD-1001 status
EXISTS order:T01:ORD-1001
```

Redis handles "I know key `order:T01:ORD-1001`, fetch the value" very well. However, for "find all hashes with `status=PAID`," core Redis does not automatically provide a general secondary index across arbitrary hash fields.

An application can maintain a key set manually:

```redis
SADD orders:by-status:T01:PAID order:T01:ORD-1001
SMEMBERS orders:by-status:T01:PAID
```

This is an **application-managed index**, not an automatic side effect of `HSET`. When order status changes, you must add/remove the corresponding members and manage consistency. With many members, `SMEMBERS` can return huge payloads; consider `SSCAN` or another access structure as needed.

### 4.3. DynamoDB: partition key and sort key

A DynamoDB table might choose keys:

```text
PK = "TENANT#T01#CUSTOMER#C007"
SK = "ORDER#2026-11-10T08:30:00Z#ORD-1001"
```

If you know **both PK and SK**, use an operation equivalent to `GetItem`. If you know PK and want to list a customer's orders, use `Query` with the partition key condition and, when needed, a sort key condition.

Pseudocode examples:

```text
GetItem(
  PK = "TENANT#T01#CUSTOMER#C007",
  SK = "ORDER#2026-11-10T08:30:00Z#ORD-1001"
)

Query(
  PK = "TENANT#T01#CUSTOMER#C007",
  SK begins_with "ORDER#"
)
```

If you only know `orderId` without PK/SK, the key design above is **not optimized for lookup by `orderId`**. You may need a mapping item from `orderId` → primary key, an appropriate GSI, or a revised access pattern. Never assume every attribute can be queried as efficiently as the primary key.

### 4.4. Logical keys vs physical keys

In distributed designs, two records can share the same "code" across two different tenants. For example, `C007` is insufficient to identify a customer if the system allows duplicate `customerId` values across tenants:

```text
tenant T01, customer C007 != tenant T02, customer C007
```

Therefore, lookups must preserve key scope:

```javascript
db.orders.find({
  tenantId: "T01",
  customerId: "C007"
});
```

Although it specifies two conditions, this is not a point lookup if a customer has many orders. It is a **collection-returning query** and generally requires a compound index on both fields to stay fast at scale.

## 5. Filtering by flat fields: equality, ranges, and value sets

Document databases support rich field-matching expressions. MongoDB uses filter objects and operators prefixed with `$`.

### 5.1. Equality and AND

```javascript
db.orders.find({
  tenantId: "T01",
  status: "PAID"
});
```

Conditions within the same object represent **AND**: belonging to tenant T01 and paid. On the sample data, this returns `ORD-1001` and `ORD-1003`; it excludes `ORD-2001` even though it is `PAID` because it belongs to another tenant.

### 5.2. OR and `$in` sets

```javascript
db.orders.find({
  tenantId: "T01",
  status: { $in: ["PAID", "PENDING"] }
});
```

Filters orders in tenant T01 whose status is in a set. To express two complex branches:

```javascript
db.orders.find({
  tenantId: "T01",
  $or: [
    { status: "PAID", totalVnd: { $gte: 500000 } },
    { status: "PENDING", totalVnd: { $lt: 450000 } }
  ]
});
```

`tenantId` applies to **both branches**, while each branch is its own AND group. This query is expected to return `ORD-1001`, `ORD-1002`, and `ORD-1003`.

Note: When combining a tenant condition with OR, place the tenant condition at the outer shared scope so no branch accidentally bypasses access boundaries.

### 5.3. Numeric and date range comparisons

```javascript
db.orders.find({
  tenantId: "T01",
  totalVnd: { $gte: 500000, $lt: 700000 }
});
```

The interval `[500000, 700000)` includes the lower bound and excludes the upper bound. Similarly, filtering orders in November 2026:

```javascript
db.orders.find({
  tenantId: "T01",
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt: ISODate("2026-12-01T00:00:00Z")
  }
});
```

Choosing a **[period start, next period start)** interval avoids guessing the last millisecond of a day or month. The example uses UTC; if "month" is defined in local time, convert the business timezone boundaries into exact UTC instants.

### 5.4. Data types and comparison semantics

`totalVnd: "520000"` is a **string**, different from `totalVnd: 520000` which is a **number**. Do not expect range filters to automatically coerce strings to numbers. Likewise, non-normalized date strings can break time-range queries. Enforce data types and run migrations when schemas evolve.

### 5.5. Null, missing, and empty string

MongoDB distinguishes a missing field, an explicit null, and an empty string. On scalar fields:

```javascript
// Null OR missing field.
db.orders.find({ couponCode: null });

// Only missing field.
db.orders.find({ couponCode: { $exists: false } });

// Only explicit BSON null.
db.orders.find({ couponCode: { $type: "null" } });

// Only empty string.
db.orders.find({ couponCode: "" });
```

In the sample data, all four documents are **missing** `couponCode`. They match the first two queries, but not the last two. "Field exists" does not mean "has a useful value," and setting `null` is not equivalent to deleting a field.

## 6. Filtering by path: nested objects

A document can contain a nested object:

```javascript
{
  _id: "ORD-1001",
  shipping: {
    recipient: "Mai",
    city: "Hanoi",
    district: "Cau Giay"
  }
}
```

In MongoDB, **dot notation** accesses subfields:

```javascript
db.orders.find({
  tenantId: "T01",
  "shipping.city": "Hanoi"
});
```

Result: `ORD-1001` and `ORD-1003`.

Filtering on two conditions within a nested object:

```javascript
db.orders.find({
  tenantId: "T01",
  "shipping.city": "Hanoi",
  "shipping.district": "Cau Giay"
});
```

Result narrows to `ORD-1001`.

### Dot notation vs whole-object matching

The following two queries **do not mean the same thing**:

```javascript
// Only requires subfield city to match.
db.orders.find({ "shipping.city": "Hanoi" });

// Matches the entire shipping object by exact structure.
db.orders.find({
  shipping: {
    recipient: "Mai",
    city: "Hanoi",
    district: "Cau Giay"
  }
});
```

The first query can match a `shipping` object that gains new fields like `postalCode`. The second matches an embedded document value against the exact provided structure; extra/missing fields or field ordering can affect whole-object matching in MongoDB.

For "shipped to Hanoi," querying by child path is usually more accurate and resilient to schema evolution. Never match a whole object just to check one attribute.

### Deeply nested paths and field names

Example:

```javascript
db.orders.find({
  "shipping.geo.regionCode": "NORTH"
});
```

This query only returns results if the actual data has the `shipping.geo.regionCode` structure. Dot notation is a **data path**, not a join mechanism across collections.

In other storage engines, path expressions may use JSONPath, attribute expressions, or engine-specific APIs. Never blindly apply MongoDB `"shipping.city"` syntax to every NoSQL engine.

## 7. Filtering inside arrays: the cross-element trap

Documents have an `items` field that is an **array of objects**:

```javascript
items: [
  { sku: "P10", quantity: 1 },
  { sku: "P30", quantity: 3 }
]
```

### 7.1. Finding arrays containing a value

```javascript
db.orders.find({
  tenantId: "T01",
  "items.sku": "P10"
});
```

Results are `ORD-1001` and `ORD-1002`. With this single condition, **at least one element** having `sku = P10` is enough.

Scalar arrays can also be queried by membership:

```javascript
db.orders.find({
  tenantId: "T01",
  labels: "gift"
});
```

This matches orders whose `labels` array contains `"gift"`; on the sample data, `ORD-1001` and `ORD-1003`.

### 7.2. Two array conditions can match two different items

Consider the query:

```javascript
db.orders.find({
  tenantId: "T01",
  "items.sku": "P10",
  "items.quantity": { $gte: 2 }
});
```

It can return **both `ORD-1001` and `ORD-1002`**:

- `ORD-1001` has item P10 with quantity 2.
- `ORD-1002` has item P10 with quantity 1 **and an item P30 with quantity 3**.

When conditions are placed separately on `items.sku` and `items.quantity`, MongoDB does not require them to match **the same array element**. This is a query bug that can corrupt filter screens, analytics, or discount rules.

### 7.3. Using `$elemMatch` to bind conditions to the same element

If the actual question is "orders containing a P10 line item with quantity at least 2," write:

```javascript
db.orders.find({
  tenantId: "T01",
  items: {
    $elemMatch: {
      sku: "P10",
      quantity: { $gte: 2 }
    }
  }
});
```

Result is **only `ORD-1001`**. `$elemMatch` forces both `sku` and `quantity` to apply to **the same element**.

### When arrays have multiple levels

For structures like `orders[].items[]` or documents with multiple array nesting levels, be precise about which conditions must belong to the same object at which level. You may need `$elemMatch` at the right array level or a revised storage model if queries become hard to control.

**Query reading rule:** ask "do these conditions only need to hold somewhere in the document, or must they hold together on one specific item?". The answer determines whether to use plain dot notation or `$elemMatch`.

## 8. Path filtering and index optimization

MongoDB can create indexes on nested fields:

```javascript
db.orders.createIndex({
  tenantId: 1,
  "shipping.city": 1
});
```

This index can support the query pattern:

```javascript
db.orders.find({
  tenantId: "T01",
  "shipping.city": "Hanoi"
});
```

For arrays, you can index a path:

```javascript
db.orders.createIndex({
  tenantId: 1,
  "items.sku": 1
});
```

Because `items` is an array, the index can become a **multikey index**. It helps find documents containing the matching SKU; **it does not turn each line item into a separate result document**.

### Not every compound index with arrays is valid

Certain combinations of multiple array fields in the same compound index are restricted by multikey index rules. Furthermore, having an index does not guarantee that every multi-condition array query will automatically optimize efficiently. When conditions must apply to the same element, `$elemMatch` is both **semantically right** and affects how the optimizer uses index bounds.

**Indexes are chosen based on query patterns and real data**, not merely because a field exists.

## 9. Sorting, projection, and pagination after filtering

Suppose a screen requests "the 20 newest orders for customer C007 in tenant T01":

```javascript
db.orders
  .find(
    { tenantId: "T01", customerId: "C007" },
    {
      _id: 1,
      status: 1,
      createdAt: 1,
      totalVnd: 1
    }
  )
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
```

- `find()` specifies the **candidate documents** and projection.
- `sort()` orders newest first, using `_id` as a tie-breaker so ordering is deterministic when timestamps collide.
- `limit(20)` caps the number of returned documents.
- Projection reduces fields sent over the wire, though it **does not guarantee** avoiding reading the full document; that depends on the execution plan and index.

### Index matching filter and sort

```javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  createdAt: -1,
  _id: -1
});
```

This index is tailored for exact equality on `tenantId` + `customerId`, followed by descending sort on `createdAt` and `_id`.

If another screen continually filters on `status = PAID` as well, consider another index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
```

Do not proliferate redundant indexes indiscriminately: every index consumes disk, RAM, and write maintenance overhead.

### Keyset pagination instead of large skips

`skip(100000)` can force the query to walk past many preceding results. With sort `createdAt DESC, _id DESC`, use the cursor from the last returned item:

```javascript
const cursorTime = ISODate("2026-11-11T10:00:00Z");
const cursorId = "ORD-1002";

db.orders
  .find({
    tenantId: "T01",
    customerId: "C007",
    $or: [
      { createdAt: { $lt: cursorTime } },
      { createdAt: cursorTime, _id: { $lt: cursorId } }
    ]
  })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
```

Cursor predicates must preserve the **exact sort order**. The example assumes `_id` is a string and compares matching types. If new documents are inserted or `createdAt` changes between pages, keyset pagination avoids many offset pitfalls **but does not automatically provide an immutable snapshot**. Use a dedicated strategy if users need point-in-time consistency.

## 10. Verifying query plans instead of guessing

In MongoDB, use `explain("executionStats")`:

```javascript
db.orders
  .find({
    tenantId: "T01",
    customerId: "C007",
    status: "PAID"
  })
  .sort({ createdAt: -1, _id: -1 })
  .explain("executionStats");
```

Key metrics to inspect:

- `nReturned`: number of returned documents.
- `totalKeysExamined`: number of index entries scanned.
- `totalDocsExamined`: number of documents read for evaluation.
- Stages such as `IXSCAN` or `COLLSCAN`: data access strategy.
- Extra sort, fetch, or filter steps performed outside the index.

With **only four sample documents**, a collection scan can be a completely reasonable choice. Do not treat MongoDB choosing `COLLSCAN` on a tiny dataset as proof that an index is broken. Evaluate against representative data volumes and real application load.

An intuitive metric:

\[
\text{Selectivity} =
\frac{\text{number of records matching condition}}
{\text{number of records in examined scope}}
\]

If a condition matches only 1% of data, an index can sharply narrow the candidate set; if it matches 90%, an index is not necessarily better than a sequential scan. The conclusion still depends on record size, sort order, value distribution, and the concrete execution plan.

### Reading and filtering do not always happen in the same place

In some APIs, filters **narrow data before reading** via an index; in others, they are applied **after a volume of data has already been read**. The exact same expression "`status = PAID`" can carry vastly different costs across MongoDB, DynamoDB, and Cassandra.

## 11. Wide-column: queries must follow the partition key

In Cassandra, query patterns must be considered when designing tables. Suppose you need to list orders by customer and time:

```sql
CREATE TABLE orders_by_customer (
    tenant_id text,
    customer_id text,
    created_at timestamp,
    order_id text,
    status text,
    total_vnd bigint,
    PRIMARY KEY ((tenant_id, customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

The key splits into:

```text
Partition key: (tenant_id, customer_id)
Clustering keys: created_at, order_id
```

Natural query for this design:

```sql
SELECT order_id, status, created_at, total_vnd
FROM orders_by_customer
WHERE tenant_id = 'T01'
  AND customer_id = 'C007'
  AND created_at >= '2026-11-01T00:00:00Z'
  AND created_at < '2026-12-01T00:00:00Z'
LIMIT 20;
```

Because the partition key is known, Cassandra locates the target partition directly. Clustering keys support ordering and range predicates along the chosen key layout. Exact valid query forms still depend on Cassandra version and CQL restrictions on clustering columns.

### What if only status is known?

```sql
-- Poor query pattern for a table partitioned by customer:
SELECT *
FROM orders_by_customer
WHERE status = 'PAID';
```

`status` is a non-key column in this table. CQL does not allow efficient arbitrary-field queries without knowing the partition key by default. Forcing `ALLOW FILTERING` on broad queries can read massive amounts of data and cause unpredictable load; it is not a general index design solution for arbitrary access patterns.

If the business continually needs "PAID orders by tenant and month," you may need a **query-driven table**, such as:

```sql
CREATE TABLE orders_by_status_month (
    tenant_id text,
    status text,
    month_bucket text,
    created_at timestamp,
    order_id text,
    customer_id text,
    total_vnd bigint,
    PRIMARY KEY ((tenant_id, status, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

This is **another representation** of order data. The application must keep it updated when status changes, orders are canceled, or data is edited. Monthly partitions can still grow too large for heavy tenants; time bucketing or load partitioning must match real volume.

**Wide-column takeaway:** filtering by partition key is the primary query path; non-key fields generally require another query table, capable indexes, or data-model redesign.

## 12. DynamoDB: `KeyConditionExpression` vs `FilterExpression`

DynamoDB also centers on keys:

```text
PK = TENANT#T01#CUSTOMER#C007
SK = ORDER#2026-11-10T08:30:00Z#ORD-1001
```

A `Query` call can express:

```javascript
// Pseudocode referencing Query API structure;
// independent of any specific SDK version.
{
  TableName: "Orders",
  KeyConditionExpression:
    "PK = :pk AND begins_with(SK, :prefix)",
  ExpressionAttributeValues: {
    ":pk": "TENANT#T01#CUSTOMER#C007",
    ":prefix": "ORDER#"
  }
}
```

`KeyConditionExpression` determines which item range can be retrieved along the table's or index's key structure.

### Adding a filter on a non-key attribute

```javascript
{
  TableName: "Orders",
  KeyConditionExpression:
    "PK = :pk AND begins_with(SK, :prefix)",
  FilterExpression: "#st = :paid",
  ExpressionAttributeNames: {
    "#st": "status"
  },
  ExpressionAttributeValues: {
    ":pk": "TENANT#T01#CUSTOMER#C007",
    ":prefix": "ORDER#",
    ":paid": "PAID"
  }
}
```

`FilterExpression` filters items already retrieved by key. It is **not equivalent** to an automatic secondary index and **does not reduce consumed read capacity just because many items are filtered out**. In DynamoDB, `Query` reads up to a page size limit, applies the filter to the read items, and returns the page; thus a page can return very few or even zero items while more pages remain.

When paginating, track `LastEvaluatedKey` and continue until it is absent. Never conclude "no more matching data" simply because one page returned an empty `Items` array while a continuation token remains.

### Global Secondary Indexes when another access path is needed

If you frequently need "orders by status within a tenant," consider a **GSI** with suitable keys, e.g., `GSI1PK = TENANT#T01#STATUS#PAID` and a sort key combining time + order ID.

GSIs must be maintained as source data changes and have their own consistency/capacity characteristics; GSI queries typically offer **eventual consistency**, unlike strongly consistent reads available on some base table operations. A status-keyed GSI can develop hot partitions if too many writes hit one partition key; evaluate time buckets or write sharding.

**DynamoDB takeaway:** key conditions bound the access path; filter expressions do not replace designing primary keys/GSIs around access patterns.

## 13. Graph: filtering by relationship patterns, not just fields

With a graph database, a question might be:

> "Which PAID orders did customer C007 in tenant T01 place that include a P10 line item with quantity at least 2?"

We can model it as:

```text
(Customer C007/T01)
        |
        | PLACED
        v
   (Order ORD-1001)
        |
        | HAS_LINE
        v
   (OrderLine L1001-A) --OF_PRODUCT--> (Product P10)
     quantity = 2
```

Here:

- `Customer`, `Order`, `OrderLine`, `Product` are node labels.
- `PLACED`, `HAS_LINE`, `OF_PRODUCT` are directed relationship types.
- `tenantId`, `customerId`, `orderId`, `sku`, `quantity`, `status` are properties.
- `OrderLine` is a separate node because each line item has its own identity and quantity. Another model might store `quantity` on a `CONTAINS` edge; stay consistent with your chosen model.

### 13.1. Illustrative data in Cypher

Assuming Neo4j in a test database, run these statements once:

```cypher
CREATE (c:Customer {
  tenantId: 'T01',
  customerId: 'C007',
  name: 'Mai'
});

CREATE (o:Order {
  tenantId: 'T01',
  orderId: 'ORD-1001',
  status: 'PAID',
  totalVnd: 520000
});

CREATE (p:Product {
  tenantId: 'T01',
  sku: 'P10',
  name: 'Product P10'
});

CREATE (line:OrderLine {
  tenantId: 'T01',
  lineId: 'L1001-A',
  quantity: 2,
  unitPriceVnd: 150000
});

MATCH (c:Customer {tenantId: 'T01', customerId: 'C007'})
MATCH (o:Order {tenantId: 'T01', orderId: 'ORD-1001'})
MATCH (p:Product {tenantId: 'T01', sku: 'P10'})
MATCH (line:OrderLine {tenantId: 'T01', lineId: 'L1001-A'})
CREATE (c)-[:PLACED]->(o);

MATCH (o:Order {tenantId: 'T01', orderId: 'ORD-1001'})
MATCH (line:OrderLine {tenantId: 'T01', lineId: 'L1001-A'})
CREATE (o)-[:HAS_LINE]->(line);

MATCH (line:OrderLine {tenantId: 'T01', lineId: 'L1001-A'})
MATCH (p:Product {tenantId: 'T01', sku: 'P10'})
CREATE (line)-[:OF_PRODUCT]->(p);
```

This is minimal setup for syntax demonstration, **not an idempotent production write workflow**. Re-running `CREATE` can create logically duplicate nodes/edges unless appropriate constraints and write rules are applied.

### 13.2. MATCH on a fixed path pattern

```cypher
MATCH (c:Customer {tenantId: 'T01', customerId: 'C007'})
      -[:PLACED]->(o:Order)
      -[:HAS_LINE]->(line:OrderLine)
      -[:OF_PRODUCT]->(p:Product)
WHERE o.tenantId = 'T01'
  AND line.tenantId = 'T01'
  AND p.tenantId = 'T01'
  AND o.status = 'PAID'
  AND p.sku = 'P10'
  AND line.quantity >= 2
RETURN DISTINCT o.orderId, o.status, p.sku, line.quantity;
```

The query describes a **three-hop relationship pattern**:

1. Start from customer C007 of tenant T01.
2. Follow `PLACED` to the order.
3. Follow `HAS_LINE` to the order line.
4. Follow `OF_PRODUCT` to product P10.
5. Filter further on order status and line quantity on their respective nodes.

With the graph created above, this returns `ORD-1001`. `DISTINCT` avoids duplicate output rows when a pattern matches multiple paths; however, it carries cost and must not be used to hide disallowed duplicate data in the model.

### 13.3. Edge direction and role of labels

The pattern:

```cypher
MATCH (c:Customer)-[:PLACED]->(o:Order)
RETURN c, o;
```

matches only edges of type `PLACED` from Customer to Order. You can traverse a stored edge in reverse:

```cypher
MATCH (o:Order {orderId: 'ORD-1001'})<-[:PLACED]-(c:Customer)
RETURN c.customerId;
```

Reversing the **arrow in the query pattern** does not mean the graph stores an extra symmetric edge. For directional relationships like `FOLLOWS`, `PAYMENT_FOR`, or `DEPENDS_ON`, edge direction is an essential part of the question.

### 13.4. Relationship queries are not free joins

Graph patterns express link semantics cleanly, yet latency still depends on:

- Number of starting nodes matching the initial condition.
- Number of edges per node (**degree/fan-out**).
- Path length and narrowing predicates.
- Indexes on labels/properties used to locate starting nodes.
- Number of intermediate results and deduplication.

A node with millions of outgoing edges can make even a one-hop query expensive. Graph queries do not guarantee "traversing arbitrarily many relationships is always fast".

## 14. Variable-length relationship patterns: bounding hops to prevent explosion

Beyond fixed paths, an infrastructure management application might ask:

> "Which services does the API service depend on directly or indirectly, within at most three hops?"

Diagram:

```text
(Service API) -[:DEPENDS_ON]-> (Service AUTH)
      |                            |
      |                            +--[:DEPENDS_ON]-> (Service DB)
      |
      +--[:DEPENDS_ON]-> (Service CACHE)
```

Cypher example with common variable-length path syntax:

```cypher
MATCH p = (start:Service {serviceId: 'API'})
          -[:DEPENDS_ON*1..3]->(target:Service)
RETURN target.serviceId, length(p) AS hops
ORDER BY hops, target.serviceId
LIMIT 100;
```

`*1..3` traverses from one to three matching relationships. Variable-length syntax and path declarations in newer Neo4j/Cypher versions may offer other options; verify against your target engine version.

**Important:** putting `LIMIT 100` on the output does not guarantee the prior path expansion work stays small. On graphs with high branching and cycles, queries need bounds on edge types, depth, starting node, node/relationship predicates, and potentially node/path uniqueness policies as required.

If you need "each target service once," design with `DISTINCT` or shortest-path/minimum-distance semantics accordingly. The same target can be reached via multiple paths of varying hop counts; returning "100 paths" is not the same as "100 services".

## 15. Labels/relationship types and indexes in graphs

In Neo4j, you can create constraints/lookup indexes for business keys. For a multi-tenant system, for example:

```cypher
CREATE CONSTRAINT customer_tenant_id_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;

CREATE CONSTRAINT order_tenant_id_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
```

Unique constraints prevent two nodes with the same label from sharing the **declared property tuple** when properties are provided. They do not prove every node necessarily has both fields; existence requirements must be enforced separately or via supported property-existence constraints.

A query starting with:

```cypher
MATCH (c:Customer {tenantId: 'T01', customerId: 'C007'})
RETURN c;
```

can be served efficiently by an appropriate unique constraint/index. After finding the starting node, subsequent steps still must **traverse edges**. Indexing `Customer` does not imply the number of `PLACED` edges is small.

For queries starting from Product SKU, also provide a precise lookup by business ID. Never use `name` or a label as an ID if they can collide or change.

## 16. Same question, different NoSQL model implementations

Consider the requirement:

> "Fetch PAID orders for customer C007 in tenant T01 during November, newest first."

| Model | Suggested access approach | Trade-off |
|---|---|---|
| Key–value | Maintain ID lists by customer/status or a key holding a view | Must manage extra indexes/views |
| Document | `find` on `tenantId`, `customerId`, `status`, date range | Compound index matching filter + sort |
| DynamoDB | `Query` on customer PK and date SK; status filter or GSI | `FilterExpression` does not replace an index |
| Cassandra | Table `orders_by_customer` partitioned by customer + time clustering | May need a separate status table for efficient reads |
| Graph | Start at Customer, follow `PLACED` to Order, filter status/date | Natural traversal; watch fan-out and start-node index |

**Do not try to reproduce arbitrary SQL queries verbatim on every NoSQL store.** Identify which data is accessed frequently, via which keys/paths/relationships, and choose the right data model or read projection.

### Query-driven denormalization

If you store orders by customer for order history and also store orders by status for a dashboard, the same order appears in multiple representations:

```text
orders_by_customer[tenant,customer,time] ---> customer's order list
orders_by_status[tenant,status,month,time] -> status-based order list
```

When an order transitions from `PENDING` to `PAID`, the status-based representation must update accurately. That is the consistency cost of query-driven design. Depending on architecture, you can use events/outbox/CDC, idempotency, versioning, and reconciliation; never assume synchronization happens automatically.

## 17. Multi-condition queries: get the logic right before optimizing

A complex query often looks like:

```text
(tenantId = T01)
  AND
(status IN {PAID, PENDING})
  AND
(createdAt >= start AND createdAt < end)
  AND
(exists item with sku=P10 AND quantity>=2)
```

MongoDB representation:

```javascript
db.orders.find({
  tenantId: "T01",
  status: { $in: ["PAID", "PENDING"] },
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt: ISODate("2026-12-01T00:00:00Z")
  },
  items: {
    $elemMatch: {
      sku: "P10",
      quantity: { $gte: 2 }
    }
  }
});
```

On the sample data, only `ORD-1001` matches. Each condition group has a clear purpose:

- `tenantId` scopes the data boundary.
- `status` restricts to states valid for the view.
- `createdAt` bounds the time window.
- `$elemMatch` ensures SKU and quantity belong to **a single line item**.

A poor pattern is omitting tenant on one branch, using two separate array conditions, and then patching the results on the client. **Semantically accurate conditions must be established before thinking about indexes and performance.**

## 18. Multi-tenant authorization: filters are not just convenience

In a multi-tenant system, `tenantId` is a **data security boundary**, not merely a UI filter.

Wrong:

```javascript
// Dangerous if users can submit an arbitrary tenantId.
db.orders.find({
  tenantId: request.body.tenantId,
  status: request.body.status
});
```

A safer flow:

```javascript
const tenantId = authenticatedPrincipal.tenantId;
const allowedStatus = ["PAID", "PENDING", "CANCELLED"];

if (!allowedStatus.includes(requestedStatus)) {
  throw new Error("Invalid status");
}

const query = {
  tenantId: tenantId,
  status: requestedStatus
};

db.orders.find(query);
```

This illustrates the concept; real applications must authenticate users, authorize each action, and potentially check per-order permissions. **Never treat a client-supplied `tenantId` as authoritative**.

### Controlling dynamic queries

Do not assemble query strings or arbitrary query objects directly from user input:

- In MongoDB, prevent clients from supplying operators like `$where` or non-allowlisted expressions.
- In Cypher, use **parameterized queries** instead of string concatenation from input; dynamic parts like labels/relationship types generally require strict allowlists or safe query builders.
- In Redis, never let users control key prefixes containing unauthorized tenants.
- In DynamoDB/Cassandra, restrict the query patterns the API exposes; do not build a "generic query endpoint" permitting broad scans across all data.

A syntactically valid query filter can still **leak data or cause overload** if callers are not authorized to run it.

## 19. Consistency caveats for query results

### 19.1. Newly updated data may lag in secondary indexes

Some NoSQL engines distribute or sync secondary indexes and read models asynchronously. For example, DynamoDB GSIs are eventually consistent; an event-driven search index can also lag behind the source.

If the application needs **read-your-writes**, return fresh state from the source after commit or use an appropriate version barrier/fallback. Never equate "absent from index query" with "write failed".

### 19.2. Multi-step queries do not form cross-system transactions

Example:

```text
1. Query order IDs from an index
2. Fetch details for each order from the source database
3. Fetch current prices and inventory from another service
```

Between step 1 and step 3, data can change. When results drive payment confirmation or order placement, perform conditional checks at commit time on the authoritative source rather than relying solely on an earlier view snapshot.

### 19.3. Null, missing, and stale caches

A query returning no document may mean the ID does not exist, the filter did not match, it belongs to another tenant, the projection lags, or the data logically expired. APIs must return appropriate business responses without leaking forbidden facts like "this ID exists in another tenant".

## 20. Access-pattern-driven query design process

A practical workflow:

1. **Write the business question** in user terms: look up order by ID, list customer orders, products in category, service dependency path.
2. **Identify inputs and scope:** tenant, user/role, known keys, mandatory filters.
3. **Define the output:** single record, list, path, aggregate; sorting and pagination needs?
4. **Classify filtering type:** key lookup, field/range, nested path/array, or graph pattern.
5. **Choose data boundaries:** read one document, one partition, an ID list, or traverse multiple edges?
6. **Build structures/indexes for read patterns:** compound indexes, partition+clustering keys, GSIs, application-managed key sets, graph node constraints.
7. **Verify semantics:** AND/OR, same-element `$elemMatch`, edge direction, null/missing, read timing.
8. **Verify security:** server-enforced tenant and permissions; prevent query injection, enforce limits and timeouts.
9. **Measure with representative data:** query plan, scanned records/index entries, fan-out, p95/p99 latency, and index write cost.
10. **Define read-model updates:** if denormalized, provide synchronization, replay, and reconciliation mechanisms.

### Query design specification sheet

```text
Query name: OrdersForCustomer
Inputs: tenantId (from auth), customerId, cursor, limit
Output: orderId, createdAt, status, totalVnd
Conditions: tenantId = ?, customerId = ?
Sort: createdAt DESC, orderId DESC
Frequency: high, order history screen
Target latency: per application SLA
Model: document / wide-column / DynamoDB access pattern
Index/partition: (tenantId, customerId, createdAt DESC, orderId DESC)
Pagination: appropriate keyset or continuation token
Access guard: client cannot override tenant
Consistency: explicitly define whether index lag is acceptable
```

Writing this sheet before implementation avoids the "data is already in the DB, just filter any field" mindset, which produces costly scans or business-logic bugs.

## 21. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Knowing only `status` but scanning a customer-partitioned table globally | Slow or unsupported query | Design tables/indexes around access patterns |
| Using DynamoDB `FilterExpression` instead of a GSI | Still reads many items before filtering | Choose proper key conditions/GSI |
| Running `KEYS *` or scanning all Redis keys to filter by field | High load and hard to control | Lookup by key or maintain business index |
| Filtering two array-object conditions via two independent dot paths | Conditions can match different elements | Use `$elemMatch` when same element is required |
| Matching an entire embedded object just to filter by city | Breaks with new fields and key order/structure | Use dot notation on the subfield |
| Relying on one index for every filter and sort | Performance misses expectations | Design for actual equality/range/sort predicates |
| Using deep `skip` | Walks through large amounts of prior results | Use keyset/continuation pagination |
| Omitting tenant condition inside one `$or` branch | Can expose out-of-scope records | Place tenant filter at outer shared scope |
| Using display name as graph node identifier | Duplicates and renames break queries | Stable business ID and unique constraint |
| Unbounded multi-hop graph traversal | Intermediate result explosion | Bound hops/types/start node/fan-out |
| Letting client input choose query operators/labels | Query injection or overly broad queries | Parameterize, allowlist, and authorize |
| Treating immediate GSI/search reads as final transaction truth | Stale data and race conditions | Verify authoritative source at commit |
| Over-trusting `explain` on a handful of records | Non-representative performance conclusions | Measure on realistic data and load |

## 22. Practice exercises

### Exercise 1 — Filtering by key and field

Using the sample dataset in Section 3, write:

1. MongoDB lookup for `ORD-1003` by `_id`.
2. Query for `PAID` orders belonging to tenant T01.
3. Query for `C007` orders in T01, sorted newest `createdAt` first.

**Hints:**

```javascript
db.orders.findOne({ _id: "ORD-1003" });

db.orders.find({ tenantId: "T01", status: "PAID" });

db.orders.find({
  tenantId: "T01",
  customerId: "C007"
}).sort({ createdAt: -1, _id: -1 });
```

### Exercise 2 — Conditions on nested objects

Find orders in tenant T01 shipped to Hanoi, in Cau Giay district. Write the condition using dot notation and explain why matching the entire `shipping` object can fail when a `postalCode` field is added.

### Exercise 3 — `$elemMatch` and subtle wrong results

Compare:

```javascript
// Approach A
db.orders.find({
  tenantId: "T01",
  "items.sku": "P10",
  "items.quantity": { $gte: 2 }
});

// Approach B
db.orders.find({
  tenantId: "T01",
  items: { $elemMatch: { sku: "P10", quantity: { $gte: 2 } } }
});
```

Explain why Approach A can return `ORD-1002` while Approach B does not. Which approach matches "one P10 line item with quantity at least 2"?

### Exercise 4 — Index design

The order history page constantly runs:

```javascript
db.orders.find({
  tenantId: "T01",
  customerId: "C007",
  status: "PAID"
}).sort({ createdAt: -1, _id: -1 }).limit(20);
```

Propose a compound index and run `explain("executionStats")` to inspect the plan. Why are four demo documents insufficient to prove its benefit?

### Exercise 5 — DynamoDB FilterExpression

A partition contains 10,000 orders, of which only 100 are PAID. A developer uses `Query` by PK with `FilterExpression status = PAID`. Explain why the filter does not turn this into a status-index query. Propose a GSI or data access model if PAID queries are frequent. When must you follow `LastEvaluatedKey` even if a page contains zero matching items?

### Exercise 6 — Cassandra partition key

Design `orders_by_customer` keyed by `(tenant_id, customer_id)` and clustered by `created_at`. A report needs all PAID orders for a tenant in a given month, without knowing customer IDs. Why is the current table unsuitable? Propose a table keyed by `(tenant_id, status, month_bucket)` and explain synchronization responsibilities when status changes.

### Exercise 7 — Cypher relationship pattern

Given the graph:

```text
(Customer C007) -PLACED-> (Order O1001)
(Order O1001) -HAS_LINE-> (OrderLine L1 {quantity: 2})
(OrderLine L1) -OF_PRODUCT-> (Product P10)
```

Write a Cypher query finding `Order` nodes of C007 having a line item for P10 with `quantity >= 2`. Specify the direction of each edge and the role of `WHERE`.

### Exercise 8 — Tenant protection

An order search endpoint accepts `tenantId` and arbitrary filter expressions from the client. Identify the security issues and replace the contract with allowlisted filter fields, tenant derived from authentication, capped page size, and parameterized queries.

## 23. Conclusion

In NoSQL, "filtering data" is not just adding a `WHERE` clause. Four query styles must be distinguished:

1. **By key:** locate the exact record/key/partition using a known identifier.
2. **By field:** filter values, value sets, numeric ranges, or date intervals; efficiency depends on indexes and partitioning models.
3. **By path:** query nested attributes and array elements; requires understanding dot notation vs `$elemMatch`.
4. **By relationship pattern:** match nodes/edges along a directed path; watch starting points, hop counts, and fan-out.

MongoDB supports expressive filter predicates directly on documents; Redis primarily looks up by key; DynamoDB and Cassandra emphasize keys/partitions aligned with access patterns; Neo4j expresses node conditions and relationship patterns in Cypher. Each system has its **own fast paths and constraints**.

When building a real query, start from the **business question, known keys, and required output**, then pick the appropriate data structure, indexes, pagination, consistency level, and authorization guards. A query **returning the right rows on four demo documents** is not enough: it must stay accurate for array cases, multi-tenancy, freshly updated data, and scale cleanly as the system grows.
