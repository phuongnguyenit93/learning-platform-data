# Aggregation Pipelines with Filtering, Transformation, Grouping, and Summarization

When a Java application needs a filtered list of orders, `find()` is usually sufficient. But when an API needs **revenue per customer, daily order counts, units sold per product, top-N leaderboards, or multi-step summaries across a dataset**, pulling every document into Java and looping with `for` increases network traffic, memory pressure, and CPU work. MongoDB provides the **aggregation pipeline**: an ordered sequence of *stages* running on the server to receive documents, filter, reshape, group, compute, and return results.

This lesson belongs to the **MongoDB Queries** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The focus is on understanding `$match`, `$project`, `$set`, `$unwind`, `$group`, `$sort`, `$limit`, and related aggregation stages; applying them via the **MongoDB Java Sync Driver**; reading `explain`; choosing indexes; and managing memory, consistency, and timeouts. This sits alongside Redis, Cassandra, and Neo4j in Java NoSQL access: never assume every datastore offers an equivalent aggregation language.

## 1. What Is a Pipeline? One Stage's Output Is the Next Stage's Input

A pipeline is an **ordered array** of stages. Each stage is a document keyed by an operator such as `$match`, `$group`, or `$project`. Input typically starts from documents in a collection; output may be original documents, reshaped documents, one summary row per group, or an ordered subset.

```mermaid
flowchart LR
    A[(orders collection)] --> B["$match<br/>tenant, status, time"]
    B --> C["$group<br/>customerId, sum, count"]
    C --> D["$project<br/>rename output fields"]
    D --> E["$sort<br/>revenue descending"]
    E --> F["$limit<br/>20 customers"]
    F --> G[Java API: report DTO]
```

**Stage order affects both correctness and performance.** Placing `$limit: 20` *before* `$group` aggregates only 20 input orders rather than all qualifying orders. Placing selective `$match` stages early gives MongoDB the chance to shrink documents entering expensive later stages. MongoDB's pipeline optimizer can reorder certain operations **when semantics are preserved**, yet you should never rely on the optimizer to rescue a broken pipeline design.

In the MongoDB shell:

```javascript
db.orders.aggregate([
  { $match: { status: "PAID" } },
  { $group: { _id: "$customerId", orderCount: { $sum: 1 } } },
  { $sort: { orderCount: -1 } },
  { $limit: 20 }
]);
```

This is a **read and compute** query. Special stages such as `$merge` or `$out` **write data**, so never treat every `aggregate()` call as purely read-only.

## 2. Sample Dataset and Business Contract

Suppose `orders` stores one order per document with these fields:

| Field | Expected BSON type | Meaning |
| --- | --- | --- |
| `_id` | String (this sample) | Unique order ID in the collection |
| `tenantId` | String | Tenant / organization data boundary |
| `customerId` | String | Customer placing the order |
| `status` | String | `PAID`, `CANCELLED`, `REFUNDED`… |
| `placedAt` | Date | Order placement instant, stored in UTC |
| `total` | Decimal128 | Total amount computed per business rules |
| `items` | Array of documents | Line items: SKU, quantity, unit price |

Sample data in `mongosh`:

```javascript
db.orders.insertMany([
  {
    _id: "o101", tenantId: "t1", customerId: "u42",
    status: "PAID", placedAt: ISODate("2026-11-28T08:00:00Z"),
    total: NumberDecimal("120.50"),
    items: [
      { sku: "C17", qty: 2, unitPrice: NumberDecimal("50.00") },
      { sku: "C18", qty: 1, unitPrice: NumberDecimal("20.50") }
    ]
  },
  {
    _id: "o102", tenantId: "t1", customerId: "u42",
    status: "PAID", placedAt: ISODate("2026-11-29T08:00:00Z"),
    total: NumberDecimal("35.00"),
    items: [
      { sku: "C19", qty: 1, unitPrice: NumberDecimal("35.00") }
    ]
  },
  {
    _id: "o103", tenantId: "t1", customerId: "u55",
    status: "PAID", placedAt: ISODate("2026-11-29T09:00:00Z"),
    total: NumberDecimal("70.00"),
    items: [
      { sku: "C17", qty: 1, unitPrice: NumberDecimal("70.00") }
    ]
  },
  {
    _id: "o104", tenantId: "t1", customerId: "u42",
    status: "CANCELLED", placedAt: ISODate("2026-11-29T10:00:00Z"),
    total: NumberDecimal("50.00"),
    items: [
      { sku: "C18", qty: 1, unitPrice: NumberDecimal("50.00") }
    ]
  }
]);
```

To avoid floating-point rounding errors in monetary examples, the data uses `Decimal128` rather than `double`. In real applications, align on **currency units, currency codes, rounding rules, taxes, fees, refunds, and order statuses**. Summing `total` over `PAID` orders is not automatically "net accounting revenue" unless refunds and discounts match the product definition.

**Expected:** `u42`'s two `PAID` orders sum to `155.50`; `u55`'s one `PAID` order sums to `70.00`. Cancelled order `o104` is **excluded** when filtering `PAID`.

## 3. `$match`: Filtering the Right Data Up Front

`$match` uses query filter syntax similar to `find`, passing only qualifying documents to subsequent stages. Example filtering paid orders for tenant `t1` in November 2026:

```javascript
db.orders.aggregate([
  {
    $match: {
      tenantId: "t1",
      status: "PAID",
      placedAt: {
        $gte: ISODate("2026-11-01T00:00:00Z"),
        $lt: ISODate("2026-12-01T00:00:00Z")
      }
    }
  }
]);
```

### 3.1. Why Use Half-Open Intervals `[from, to)`?

Combining `$gte` start bound and `$lt` end bound avoids guessing BSON Date millisecond granularity or writing `23:59:59.999` per period. If the requirement is "month in Vietnam time", the **UTC instants for the start and end of the month in `Asia/Ho_Chi_Minh`** must be calculated in the application layer; never label `00:00Z` as midnight local time.

Date predicates must use BSON Date values, never comparing `"2026-11-01"` strings against a Date field. For legacy documents missing `placedAt` or having mixed types, standardize schemas and handling rules before aggregating.

### 3.2. Never Omit Tenant Scope and Access Control

When `tenantId` comes from a **verified authentication context**, read stages must preserve that constraint. Never accept an arbitrary `tenantId` from a query string as proof of access. When using `$lookup` into another collection, also enforce tenant/permission checks on the joined data; filtering orders by tenant while joining users across tenants leaks data.

Not every `$match` can use an index. When `$match` sits at the pipeline start—or gets pushed back by the optimizer—MongoDB can use suitable indexes; when a predicate depends on a field computed in `$set`, it generally cannot exploit an index on the raw field for that expression.

### 3.3. `$match` Cannot Always Sit Before Every Stage

Suppose you want customers with revenue over 100:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  { $group: { _id: "$customerId", revenue: { $sum: "$total" } } },
  { $match: { revenue: { $gt: NumberDecimal("100.00") } } }
]);
```

`revenue` **does not exist** prior to `$group`. Hence the `$match` on `revenue` must come **after** grouping. Conversely, `tenantId` and `status` filters belong ahead of `$group` to shrink its input.

## 4. `$project`: Selecting, Renaming, and Computing Output Fields

`$project` reshapes each document: keeping specific fields, dropping unneeded ones, renaming fields, or adding computed fields.

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  {
    $project: {
      _id: 0,
      orderId: "$_id",
      customerId: 1,
      placedAt: 1,
      total: 1,
      isHighValue: { $gte: ["$total", NumberDecimal("100.00")] }
    }
  }
]);
```

Meaning:

- `_id: 0` omits `_id` from the output; `_id` is otherwise included by default unless suppressed.
- `orderId: "$_id"` maps the ID value to a field name matching the API DTO.
- `customerId: 1` and `total: 1` retain fields from the source document.
- `isHighValue` is computed at query time and **never written** back to the collection.

Within a single `$project`, MongoDB restricts mixing inclusion and exclusion; generally do not mix `1` and `0` on arbitrary fields aside from the `_id: 0` exception. Prefer explicitly listing fields to return rather than excluding a long list of fields with unclear ownership.

### 4.1. Projection Does Not Replace Authorization

Dropping `email` or `paymentToken` reduces bytes on the wire, yet **does not replace** API-level authorization. Another pipeline or direct read path could still expose those fields if access isn't restricted. Always pair projections with tenant/authorization checks and output schema validation.

### 4.2. Is Dropping Fields Early Always Faster?

Not necessarily. MongoDB's optimizer automatically tracks which fields later stages need; adding an early `$project` sometimes adds zero benefit because the optimizer already prunes fields. Early projection can also accidentally strip a field needed by a later stage. Design pipelines cleanly and verify with `explain` and measurements rather than treating "put `$project` as early as possible" as a rigid rule.

## 5. `$set`/`$addFields`, `$unset`, and Transformation Expressions

`$set` (an alias for `$addFields`) adds or overwrites fields **on documents flowing through the pipeline**. `$unset` drops fields no longer needed by later stages.

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  {
    $set: {
      orderDay: {
        $dateToString: {
          format: "%Y-%m-%d",
          date: "$placedAt",
          timezone: "Asia/Ho_Chi_Minh"
        }
      },
      isHighValue: { $gte: ["$total", NumberDecimal("100.00")] },
      channel: { $ifNull: ["$channel", "UNSPECIFIED"] }
    }
  },
  { $unset: ["items", "paymentInternalNotes"] },
  {
    $project: {
      _id: 1, customerId: 1, total: 1,
      orderDay: 1, isHighValue: 1, channel: 1
    }
  }
]);
```

Notes:

- `$dateToString` formats dates as strings in a timezone; handy for DTO output, though grouping/sorting on strings requires understanding string format semantics.
- `$ifNull` substitutes a fallback when the first expression evaluates to `null` or is missing, per operator rules. Replacing missing data with defaults must reflect **sound business semantics** rather than distorting reports.
- These stages **do not modify source documents**. Writing pipeline results requires explicit output mechanisms—never confuse aggregation `$set` with `updateOne`.
- Conversions like `$toInt`/`$toDecimal` fail on malformed strings; for messy inputs, consider `$convert` with `onError`/`onNull` and monitor data quality errors.

### 5.1. Transformations Must Preserve Units and Meaning

If `total` is `Decimal128` in VND or USD, never cast it to Java `double` and round casually. Keep uniform numeric schemas and explicit currencies; never sum amounts across different currencies. Expressions like `$multiply`, `$subtract`, and `$divide` must handle nulls, zero divisors, and numeric types. MongoDB provides arithmetic operators, yet **does not define your valid revenue formula**.

## 6. `$group`: Grouping by Key and Using Accumulators

`$group` collapses multiple documents into **one document per group key**. The `_id` field inside `$group` is the **group key**, not necessarily the source document's `_id`.

Example computing per-customer revenue and `PAID` order count:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  {
    $group: {
      _id: "$customerId",
      paidOrderCount: { $sum: 1 },
      revenue: { $sum: "$total" },
      averageOrderValue: { $avg: "$total" },
      firstPaidAt: { $min: "$placedAt" },
      lastPaidAt: { $max: "$placedAt" }
    }
  },
  {
    $project: {
      _id: 0,
      customerId: "$_id",
      paidOrderCount: 1,
      revenue: 1,
      averageOrderValue: 1,
      firstPaidAt: 1,
      lastPaidAt: 1
    }
  },
  { $sort: { revenue: -1, customerId: 1 } }
]);
```

On the sample data:

| customerId | paidOrderCount | revenue | averageOrderValue |
| --- | ---: | ---: | ---: |
| `u42` | 2 | 155.50 | 77.75 |
| `u55` | 1 | 70.00 | 70.00 |

`$sum: 1` counts **documents entering the group**, not necessarily unique customers or line items. `$sum: "$total"` sums numeric field values per document. `$avg` averages numeric values per document, not a per-item weighted average.

### 6.1. Common Accumulators and Semantic Traps

| Accumulator | Purpose | Warning |
| --- | --- | --- |
| `$sum: 1` | Count documents in group | After `$unwind`, counts line items instead of orders |
| `$sum: "$total"` | Sum numeric values | Missing or non-numeric values do not automatically become valid revenue |
| `$avg: "$total"` | Average numeric values | Not the average of per-person totals when grouping at order level |
| `$min`, `$max` | Minimum/maximum of expression | For dates, timezone only matters when transforming into local calendar components |
| `$first`, `$last` | First/last value in arrival order | Without deterministic input sort, never rely on these for "newest" |
| `$push` | Collect values into array (allows duplicates) | Huge arrays consume memory and hit document size limits |
| `$addToSet` | Collect distinct values into array | Does not guarantee element order; can consume heavy memory |

Notably, **`$group` does not preserve output order**. A pipeline with `$group` followed by `$limit: 20` without `$sort` does not yield "top 20". To get "newest order per customer", you may need `$sort` on `placedAt` + `_id` tie-breaker **before** `$group` with `$first` (or newer version-appropriate accumulators), and still sort the final output for display.

### 6.2. Missing or Null Group Keys

If some orders lack `customerId`, grouping by `"$customerId"` produces an `_id: null` bucket for incomplete records. Rendering that group as a "real customer" is wrong. Decide explicitly: filter invalid documents in `$match`, bucket into an explicit `"UNKNOWN"` group, or raise a data-quality error.

In multi-tenant systems, prefer grouping by **tenant and customer** rather than `customerId` alone whenever a pipeline spans multiple tenants:

```javascript
{
  $group: {
    _id: { tenantId: "$tenantId", customerId: "$customerId" },
    revenue: { $sum: "$total" }
  }
}
```

This does not replace authorization; it prevents merging records from two tenants that happen to share customer IDs when a pipeline legitimately processes multiple tenants.

## 7. `$sort`, `$skip`, `$limit`: Ordering and Bounding Results

`$sort` establishes order. `$limit` only caps documents **emitted by that stage**, never guaranteeing only that many documents were read. `$skip` discards a number of leading documents before returning results.

To fetch top customers by revenue:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  { $group: { _id: "$customerId", revenue: { $sum: "$total" } } },
  { $sort: { revenue: -1, _id: 1 } },
  { $limit: 20 }
]);
```

All qualifying orders still generally need aggregation before the highest-revenue customers are known. An index on order amounts **cannot** directly sort by `revenue` computed per customer group: that field is synthesized after `$group`.

In an order-list pipeline sorted by timestamp:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  { $sort: { placedAt: -1, _id: -1 } },
  { $limit: 20 },
  { $project: { _id: 1, placedAt: 1, customerId: 1, total: 1 } }
]);
```

When `$match` and `$sort` align with an index, the database can avoid sorting large sets in memory. **Always include a deterministic tie-breaker** like `_id` when timestamps can collide.

### 7.1. Why Not Put `$limit` Before `$group`?

```javascript
// WRONG if you want revenue across ALL PAID orders:
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  { $limit: 20 },
  { $group: { _id: "$customerId", revenue: { $sum: "$total" } } }
]);
```

This groups at most 20 incoming documents. Without `$sort`, those 20 documents are not even "the 20 newest". If business rules explicitly call for **stats over a bounded sample**, limiting before grouping can be intentional, provided it is clearly documented as a sample rather than full totals.

### 7.2. Offset vs. Keyset Pagination

Large `$skip` values typically walk past many preceding entries/documents. For lists ordered directly on source fields, prefer keyset pagination on `(placedAt, _id)`. For `$group` leaderboards, keyset on a **computed field** differs from keyset on a source index; every page may still need to recompute totals across the dataset. For large, high-traffic leaderboards, consider a materialized read model with explicit update and lag SLAs.

## 8. `$unwind`: One Document Can Expand into Many Rows

`$unwind` deconstructs an array field so each element produces its own output document. It fits aggregating by **line item** instead of by order.

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  { $unwind: "$items" },
  {
    $group: {
      _id: "$items.sku",
      unitsSold: { $sum: "$items.qty" },
      grossLineValue: {
        $sum: {
          $multiply: ["$items.qty", "$items.unitPrice"]
        }
      }
    }
  },
  { $sort: { unitsSold: -1, _id: 1 } }
]);
```

On the sample data:

| SKU | unitsSold | grossLineValue |
| --- | ---: | ---: |
| `C17` | 3 | 170.00 |
| `C18` | 1 | 20.50 |
| `C19` | 1 | 35.00 |

This shows **gross line-item value by SKU** in the example, not automatically order `total` after discounts, taxes, refunds, or shipping. If orders allocate discounts across lines, follow your product's accounting rules.

### 8.1. Duplicate-Counting Trap After `$unwind`

Suppose order `o101` has two line items. After `$unwind`, it emits **two documents**. Using:

```javascript
{ $group: { _id: "$customerId", orderCount: { $sum: 1 } } }
```

immediately after unwind causes `orderCount` to count **order lines**, not orders. Depending on requirements, you can:

- Count orders **before** unwinding.
- Collect distinct order `_id`s with an appropriate accumulator/grouping pattern, watching memory usage.
- Perform two-stage grouping: first by `(customerId, orderId)`, then by `customerId`, if both order count and item stats are needed.

### 8.2. Empty Arrays, Null, and Missing Fields

By default, `$unwind: "$items"` **drops** documents where `items` is an empty array, null, or missing per operator semantics. To retain itemless orders for data-quality auditing:

```javascript
{
  $unwind: {
    path: "$items",
    preserveNullAndEmptyArrays: true
  }
}
```

When retaining them, never let empty `items.sku` group into a real SKU bucket. Add a post-unwind `$match`/guard or a separate anomaly branch. `includeArrayIndex` can expose element position when needed, yet never turn array index into a unique business key.

## 9. Grouping by Day and Timezone with `$dateTrunc`

Reports by **local calendar day** easily go wrong when taking UTC dates directly. MongoDB provides `$dateTrunc` on supported versions to align timestamps to bucket starts.

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  {
    $group: {
      _id: {
        $dateTrunc: {
          date: "$placedAt",
          unit: "day",
          timezone: "Asia/Ho_Chi_Minh"
        }
      },
      paidOrders: { $sum: 1 },
      revenue: { $sum: "$total" }
    }
  },
  { $sort: { _id: 1 } }
]);
```

The returned `_id` is a Date representing **the start of the day in the specified timezone**, displayed in UTC per BSON storage. If the API expects `"2026-11-29"`, format that instant in the same timezone inside `$project` or in Java. Using `timezone` during grouping does not replace computing **accurate `placedAt` filter bounds** in the product's timezone.

Never group solely by `$dayOfMonth`: November 29 and December 29 would merge into one bucket. Likewise, weekly/monthly reports must define week-start days and timezones. If supporting older MongoDB versions lacking `$dateTrunc`, pick a tested expression or data model alternative.

### 9.1. Late-Arriving Events and Consistency

A daily report computed at `T1` can differ from one run at `T2` if orders change status, get refunded, or arrive late. Running an aggregation on a collection does not automatically act as an immutable snapshot across API calls. For closed financial periods, consider closing books, persisting results, using appropriate transactions/read concerns, or adopting an event-time model with reconciliation.

## 10. `$lookup`: Joining Data Across Collections

MongoDB provides `$lookup` to combine documents with another collection. This **does not turn a document database into an RDBMS where every join is cheap**. Cost depends on input document count, indexes on the joined collection, result fan-out, and cluster topology.

Suppose `users` stores customer `_id`, `tenantId`, and `displayName`. We want to attach customer names to per-customer revenue totals:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  {
    $group: {
      _id: { tenantId: "$tenantId", customerId: "$customerId" },
      revenue: { $sum: "$total" },
      orderCount: { $sum: 1 }
    }
  },
  {
    $lookup: {
      from: "users",
      let: {
        tenant: "$_id.tenantId",
        user: "$_id.customerId"
      },
      pipeline: [
        {
          $match: {
            $expr: {
              $and: [
                { $eq: ["$tenantId", "$$tenant"] },
                { $eq: ["$_id", "$$user"] }
              ]
            }
          }
        },
        { $project: { _id: 0, displayName: 1 } }
      ],
      as: "matchedUsers"
    }
  },
  {
    $set: {
      customerName: { $arrayElemAt: ["$matchedUsers.displayName", 0] }
    }
  },
  { $unset: "matchedUsers" }
]);
```

`let` binds variables for the foreign pipeline; inside `$expr`, `$$tenant` and `$$user` reference those variables. When customer records are isolated by tenant, checking tenant inside `$lookup` prevents accidentally joining a matching user ID from another tenant. However, **authorization still applies**: join predicates are only one layer of scope control.

### 10.1. Which Indexes Does `$lookup` Need?

If `users._id` has its unique index and IDs are selective, ID-based lookups can leverage it; `$expr` index usability still depends on the expression, indexability rules, MongoDB version, and planner. Inspect `explain` on the real pipeline. A `$lookup` from hundreds of thousands of groups into an unindexed collection can be prohibitively expensive.

When displaying a customer's name on an order, **denormalizing a snapshot of the display name at order time** sometimes reflects business reality better than joining current profile names. The choice hinges on the data contract (historical snapshot vs. current state), not performance alone.

### 10.2. `$lookup` Always Outputs an Array

`$lookup` writes matched records into an array, even when business rules expect at most one user. You can extract via `$arrayElemAt`, `$first` in supported contexts, or `$unwind` with null handling. If dirty data or non-unique join keys match multiple users, blindly taking element 0 **hides uniqueness bugs**. For critical data, enforce unique indexes and test both zero-match and multi-match cases.

## 11. `$count`, `$sortByCount`, `$bucket`, and `$facet`

### 11.1. Counting Documents After Filtering

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  { $count: "paidOrderCount" }
]);
```

On the sample data, this returns one document with `paidOrderCount: 3`. When zero documents enter `$count`, it does not return `{ paidOrderCount: 0 }`; it emits **zero output documents**. Java must handle an empty cursor without treating it as a database error.

### 11.2. Counting by Status

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1" } },
  { $sortByCount: "$status" }
]);
```

`$sortByCount` concisely groups by an expression, counts documents, and sorts descending by count. It differs from a pipeline-wide `$count`.

### 11.3. Bucketing Numeric Ranges with `$bucket`

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  {
    $bucket: {
      groupBy: "$total",
      boundaries: [0, 50, 100, 200],
      default: "OTHER",
      output: {
        orders: { $sum: 1 },
        revenue: { $sum: "$total" }
      }
    }
  }
]);
```

Consecutive buckets are **lower-bound inclusive, upper-bound exclusive**; e.g., `70` lands in the bucket starting at `50`, not `0`. `default` catches out-of-range values when configured. For monetary fields, align boundary types and units with real stored data, and never mix currencies or units inside one histogram.

### 11.4. `$facet`: Multiple Aggregations Over One Input Stream

`$facet` runs multiple sub-pipelines over **the same incoming document stream** and outputs each branch into a distinct array field. For example, returning a page of orders alongside a total count:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  { $sort: { placedAt: -1, _id: -1 } },
  {
    $facet: {
      page: [
        { $skip: 0 },
        { $limit: 20 },
        { $project: { _id: 1, placedAt: 1, total: 1 } }
      ],
      total: [
        { $count: "count" }
      ]
    }
  }
]);
```

The output is **one single document** containing a `page` array and a `total` array (with one count object or empty). Because `$facet` has its own memory limits and its single output document must fit within the BSON document size limit, never stuff huge lists into a facet or treat it like a streaming API. `allowDiskUse` does not bypass `$facet` stage memory limits; bound output sizes and measure empirically.

Place `$match` before `$facet` so indexes can narrow inputs instead of putting `$facet` first over huge scans. With large `$skip`, this pagination pattern stays expensive; consider keyset pagination or materialized views depending on access patterns.

## 12. Pipelines in the MongoDB Java Sync Driver

The Java Sync Driver offers builders—`Aggregates`, `Filters`, `Accumulators`, `Projections`, and `Sorts`—to assemble `List<Bson>`; raw `Document`s can express operators lacking dedicated builders.

Example computing the **top 20 customers by `PAID` order revenue** within a date window. `placedAt` stores BSON Date and `total` stores `Decimal128`. This snippet sits in a method using a `MongoCollection<Document> orders` from a shared `MongoClient`:

```java
import com.mongodb.client.AggregateIterable;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import com.mongodb.client.model.Accumulators;
import com.mongodb.client.model.Aggregates;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.conversions.Bson;
import org.bson.types.Decimal128;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.concurrent.TimeUnit;

Instant from = Instant.parse("2026-11-01T00:00:00Z");
Instant until = Instant.parse("2026-12-01T00:00:00Z");

// Obtain tenantId from verified authentication context.
String tenantId = "t1";

List<Bson> pipeline = List.of(
    Aggregates.match(Filters.and(
        Filters.eq("tenantId", tenantId),
        Filters.eq("status", "PAID"),
        Filters.gte("placedAt", Date.from(from)),
        Filters.lt("placedAt", Date.from(until))
    )),
    Aggregates.group("$customerId",
        Accumulators.sum("paidOrderCount", 1),
        Accumulators.sum("revenue", "$total"),
        Accumulators.max("lastPaidAt", "$placedAt")
    ),
    Aggregates.project(Projections.fields(
        Projections.excludeId(),
        Projections.computed("customerId", "$_id"),
        Projections.include(
            "paidOrderCount", "revenue", "lastPaidAt")
    )),
    Aggregates.sort(Sorts.orderBy(
        Sorts.descending("revenue"),
        Sorts.ascending("customerId")
    )),
    Aggregates.limit(20)
);

AggregateIterable<Document> aggregation = orders.aggregate(pipeline)
    .maxTime(2, TimeUnit.SECONDS)
    .allowDiskUse(true)
    .batchSize(100);

List<Document> resultRows = new ArrayList<>();
try (MongoCursor<Document> cursor = aggregation.iterator()) {
    while (cursor.hasNext()) {
        Document row = cursor.next();

        String customerId = row.getString("customerId");
        Decimal128 revenue = row.get("revenue", Decimal128.class);
        // In the sample schema, revenue is Decimal128.
        // If real data has mixed money types, normalize beforehand.
        resultRows.add(row);
    }
}
```

Important details:

- `List<Bson>` specifies **exact stage ordering**. Builders prevent malformed BSON syntax, yet do not pick indexes or validate business formulas.
- `Aggregates.group("$customerId", …)` assigns the group key to `_id`; `Projections.computed("customerId", "$_id")` renames it in the output.
- `maxTime(2, TimeUnit.SECONDS)` sets a server-side execution limit where supported; it **does not replace** server-selection, pool-wait, network timeouts, or overall HTTP deadlines.
- `allowDiskUse(true)` permits memory-bound stages to use temporary disk files per version/config, **without making heavy pipelines cheap or unbounded**.
- `batchSize(100)` tunes cursor batch delivery, not how many orders `$group` reads at a time.
- Always close `MongoCursor`; avoid accumulating unbounded rows in a `List` when streaming or pagination is needed. Here `limit(20)` bounds memory.

### 12.1. Passing Safe, Properly Typed Parameters

Use `Filters.eq("tenantId", tenantId)` and normalized `Date`/`Decimal128` values. Never build pipelines from raw JSON strings containing user expressions, and **never let clients supply arbitrary BSON pipelines** when an API is meant to serve a fixed revenue report: callers could read sensitive fields, craft expensive expressions, or invoke forbidden stages.

Validate order status against supported values, bound date ranges, cap `limit`, enforce tenant scope, enforce deadlines, and allowlist group-by fields before calling the driver.

### 12.2. Mapping to DTOs Instead of Exposing `Document`

In the application layer, use domain records or DTOs:

```java
import java.math.BigDecimal;
import java.time.Instant;

record CustomerRevenue(
    String customerId,
    long paidOrderCount,
    BigDecimal revenue,
    Instant lastPaidAt
) {}
```

Counts from accumulators can arrive as different BSON integer types depending on magnitude, so never blindly call `getInteger` everywhere. Read `Number` or use an explicit codec; e.g., `((Number) row.get("paidOrderCount")).longValue()` after verifying non-null numeric type. For `Decimal128` money, call `revenue.bigDecimalValue()`; never route through `double` when exact precision matters. Read `Date` and call `toInstant()` per schema convention.

## 13. Indexes, Stage Order, and `explain`: Don't Tune Only in Java

Aggregation pipelines shrink bytes sent to Java, yet **do not guarantee low server cost** if stages scan huge collections or hold massive group tables in memory.

### 13.1. Indexing Source Filters and Sorts

For reporting by `tenantId`, `status`, and `placedAt`:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  placedAt: 1
});
```

This is a strong candidate to narrow two equalities plus a date range. However, if APIs primarily list **newest orders** ordered `placedAt:-1, _id:-1`, a matching descending index may fit better:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  placedAt: -1,
  _id: -1
});
```

**Never create every suggested index automatically.** Indexes raise write, disk, and RAM overhead, and prefixes can overlap. Choose based on measured primary queries, tenant skew, status ratios, and update costs.

A common pitfall: an index on `placedAt` aids `$match` at the pipeline start, **not `$sort: { revenue: -1 }` after `$group`** when `revenue` is newly computed. For continuously queried large-scale leaderboards, maintain a read model pre-accumulated by customer key.

### 13.2. Running `explain("executionStats")` on Real Pipelines

```javascript
db.orders.explain("executionStats").aggregate([
  {
    $match: {
      tenantId: "t1",
      status: "PAID",
      placedAt: {
        $gte: ISODate("2026-11-01T00:00:00Z"),
        $lt: ISODate("2026-12-01T00:00:00Z")
      }
    }
  },
  { $group: { _id: "$customerId", revenue: { $sum: "$total" } } },
  { $sort: { revenue: -1 } },
  { $limit: 20 }
]);
```

When inspecting the execution plan, verify:

| Signal / attribute | What to verify |
| --- | --- |
| `IXSCAN`, `COLLSCAN`, engine operators | Are source documents accessed via a matching index rather than broadly scanned? |
| `totalKeysExamined` / `totalDocsExamined` where reported | How many index entries/documents were examined to produce the result? |
| `nReturned` or inter-stage document counts | Did `$match` prune enough? How much did `$unwind` multiply rows? |
| Is `$sort` a blocking sort? | Is it sorting large numbers of groups or documents? |
| Does `$group` have high group-key cardinality? | Risk of memory pressure or spilling? |
| Disk-spill / `usedDisk` metrics when reported | Did a stage exceed memory and spill to temp files? |
| Shard targeting / merge | Did the pipeline aggregate across multiple shards? |

Plan structures differ across MongoDB versions and engines; never couple parsers to one rigid plan tree. Running `executionStats` on heavy pipelines also consumes real server work: run it in environments capable of handling the load with tight bounds.

### 13.3. The Bottleneck Is Not Always the Network

A pipeline scanning 10 million orders, grouping across 2 million customers, and returning top 20 sends **just 20 rows** to Java while consuming huge server CPU, I/O, and RAM. Measure **latency, server resources, group counts, examined documents, output sizes, and concurrent load**. Small projected responses do not eliminate high-cardinality grouping costs.

## 14. Memory, Disk Spill, Result Size, and Sharding

Certain stages must buffer data to produce final outputs: `$group`, unindexed `$sort`, `$bucket`, or certain window operations. These are **blocking** (or partially blocking).

- **Memory:** MongoDB enforces per-stage memory limits; in modern versions/configurations, eligible stages can spill to disk when enabled. Exact limits and `allowDiskUseByDefault` vary by server version.
- **BSON document limit:** output documents must still obey the BSON size limit (typically 16 MiB per document). `$group` with `$push: "$$ROOT"` collecting hundreds of thousands of orders into **one** document quickly hits this cap.
- **`$facet`:** enforces its own stage memory limit; `allowDiskUse` does not bypass it.
- **Cursors and batches:** streaming results keeps Java heap bounded, yet does not mean the server avoids processing the entire dataset before emitting row 1.
- **Sharding:** pipelines can execute partially on shards and merge elsewhere; network/merge and merger memory costs can dominate. Routing depends on shard keys, while local indexes and shard partitioning are separate design concerns.

Establish **limits on input range, runtime, memory, group counts, result size, and concurrency**, rather than flipping `allowDiskUse(true)` and walking away. For heavy periodic reports, scheduled jobs, time bucketing, or incremental read models often beat recomputing from scratch on every HTTP request.

### 14.1. Replica Reads and Report Consistency

An aggregation reading from a secondary can observe data lagging behind the primary. Even if every stage computes flawlessly, results may be **stale**. `readPreference`, `readConcern`, snapshot timing, and replica health must match product contracts.

Never assume a single pipeline automatically enforces a transactional snapshot across all scanned documents or blocks concurrent writes. When cross-collection or multi-step consistency is required, evaluate supported transactions/read concerns or period-closed reporting mechanisms—each carrying its own costs and constraints.

## 15. When to Use `$merge`/`$out` or a Read Model?

`$merge` and `$out` are special stages that **write aggregation output to a collection**, completely unlike read-only cursor pipelines. They help materialize dashboard summary tables when update rules are clearly specified.

Suppose dashboards constantly request per-customer revenue. Instead of scanning old orders on every HTTP request, maintain a summary collection:

```text
customer_revenue_by_month
  key: (tenantId, customerId, yearMonth)
  paidOrderCount
  revenue
  updatedAt
  sourceCheckpoint
```

Two broad approaches:

1. **Batch rebuild:** run an aggregation from the authoritative source and merge/replace summaries. Account for rebuild consistency, runtime, cost, mid-run failures, and newly arriving orders.
2. **Incremental projection:** consume order events and update counters keyed by `orderId`/`eventId`, with idempotency, versioning, and refund/cancellation rules. Monitor checkpoints and read-model lag.

**Never drop `$merge` into production casually** just to "cache results"—it has side effects and strict rules regarding target collections, `on`/unique indexes, key collisions, sharding, and failover behavior. Plan migrations, write concerns, error handling, and reconciliation. For important reports, store `sourceCheckpoint` or last-updated timestamps so users know data freshness.

Compared with other NoSQL models: Redis sorted sets serve application-updated leaderboards, Cassandra favors query-specific tables by access pattern, Neo4j excels at relationship traversals, and MongoDB aggregation fits document transformations and filtered summaries. **No store gives free correctness or free cross-store synchronization.**

## 16. Errors, Timeouts, Retries, and Protecting Sources During Pipelines

Read pipelines can run slowly due to missing indexes, high group cardinality, expensive `$lookup`s, or resource contention. Java must distinguish:

| Case | Meaning | Handling |
| --- | --- | --- |
| Pipeline returns **0 rows** | No matching documents, or `$count` emitted nothing when empty | Return empty list / 0 per contract; never treat as a DB error |
| `$group` produces `_id: null` | Documents missing the group key or holding null | Check schema; never display as a valid customer |
| Timeout / execution limit | Incomplete within deadline or pipeline too heavy | Tune plan, narrow range, surface recoverable error; never return 404 |
| No suitable MongoDB node | Network/topology/replica failure or read policy unmet | Bounded retry, circuit breaker, dependency readiness check |
| Memory / disk limit | Pipeline exceeded resources or non-spillable stage | Fix pipeline, shrink group cardinality, partition, or use read model |
| `$lookup` misses user | Join found no target | Apply explicit skip / null / data-inconsistency policy |
| `$merge` / `$out` fails mid-run | Target collection may be partially modified per stage semantics | Do not retry like pure reads; run explicit reconciliation |

Protect the database with **deadlines**, concurrency bulkheads for heavy reports, bounded queues, and dedicated report metrics. A 5-second pipeline at 1 req/s may be fine in a background job yet cripple the cluster at 500 req/s.

### 16.1. Retries Are Only Safe When Scope and Outcomes Are Understood

For pure read pipelines, bounded retries on transient errors while budget remains can make sense—yet retrying heavy scans when the source is overloaded worsens congestion. Pipelines with `$merge`/`$out` perform writes and need idempotency, replacement semantics, and dedicated reconciliation. Never equate `aggregate()` with a guaranteed side-effect-free call.

Important reports should also declare **reporting period, cutoff timestamp, applied filters, currency, and freshness** in responses or metadata. Two identical totals computed over different cutoffs or filters are not directly comparable.

## 17. Practice Exercise: Learning Progress Dashboard

A Java learning platform stores `lesson_events`:

```javascript
{
  _id: "evt-900",
  tenantId: "t1",
  userId: "u42",
  courseId: "c17",
  lessonId: "l03",
  type: "LESSON_COMPLETED",
  occurredAt: ISODate("2026-11-29T09:30:00Z"),
  durationSeconds: 480,
  tags: ["java", "nosql"]
}
```

Dashboard requirements:

1. Count `LESSON_COMPLETED` events per `courseId` for the current tenant and selected month.
2. Sum `durationSeconds` per `userId`; exclude invalid events or negative values from study time.
3. Group events by calendar day in `Asia/Ho_Chi_Minh` and sort ascending by day.
4. Find the top 5 most frequent tags in a course; do not confuse tag occurrences with unique events.
5. Fetch `displayName` from `users` after grouping, verifying same-tenant scope and join key indexing.
6. Return both the data page and total matching row count; evaluate `$facet` and its memory limits.
7. Implement with the Java Sync Driver using `List<Bson>`, proper cursor closing, `maxTime`, and result DTOs.
8. Inspect the query plan; never abuse `allowDiskUse` to hide full collection scans.

**Hints:**

- Start with `$match`: tenant, course, type, `occurredAt` interval as BSON Dates.
- Use `$group` for counts/sums, `$dateTrunc` for daily buckets, and `$sort` for order.
- For top tags, use `$unwind: "$tags"` then group, count, sort descending, `$limit: 5`. If one event can repeat a tag in its array, clarify whether to count tag occurrences or distinct events.
- For prolific users, avoid `$push: "$$ROOT"` into giant documents.
- Candidate filter index: `{tenantId:1, courseId:1, type:1, occurredAt:1}`; verify against real queries and data.
- If results immediately confirm lesson completion right after saving, evaluate read concern or causal sessions to avoid lagging read models or secondaries.

### 17.1. Double-Check the Sample Order Dataset

Before finishing, calculate manually on `orders` from Section 2:

| Question | Expected answer |
| --- | --- |
| How many `PAID` orders for `t1`? | 3 |
| `PAID` revenue for `u42`? | `120.50 + 35.00 = 155.50` |
| `PAID` revenue for `u55`? | `70.00` |
| How many documents after `$unwind` of the three `PAID` orders? | 4 line items |
| Total units of SKU `C17`? | 3 |
| Total line value of `C17`? | `2×50.00 + 1×70.00 = 170.00` |
| Total orders for `u42` if status filter omitted? | 3, including the `CANCELLED` order |

If your results differ, check `$match`, `$unwind`, `$group` order, currency/`Decimal128` handling, tenant predicates, and data types before suspecting the driver.

## 18. Checklist for a Reliable Aggregation Pipeline

1. **Intent:** Does the API need raw lists, full-set stats, top-N, or a materialized report?
2. **Scope:** Are `tenantId`, status, time window, and access control enforced at the source?
3. **Stages:** Does the order of `$match`, `$unwind`, `$group`, `$project`, `$sort`, and `$limit` preserve the exact formula?
4. **Counting unit:** Is `$sum: 1` counting orders, line items, events, or customers? Is distinctness required?
5. **Arithmetic:** Are `Decimal128`/currency, nulls, malformed types, rounding, and refunds explicitly specified?
6. **Time:** Do filtering and grouping share the exact timezone/period; do sorts have tie-breakers?
7. **Performance:** Does `explain` show indexes serving filter/sort, or wide scans and high-cardinality sorts/groups?
8. **Memory:** Are there giant `$push` arrays, oversized `$facet`s, unindexed `$lookup`s, or disk spills?
9. **Distribution:** Do shard targeting, read preference/read concern, replica freshness, and snapshots satisfy the contract?
10. **Java:** Are typed BSON builders/codecs, cursor closing, overall timeouts, and explicit DTO mapping used?
11. **Errors:** Are empty results distinct from timeouts; do `$merge`/`$out` pipelines have write-safe handling?
12. **Verification:** Tested on sample and large data, timezone boundaries, cancelled orders, empty arrays, missing fields, and multiple tenants?

## 19. Conclusion

**A MongoDB aggregation pipeline is a staged data-processing program, not merely a longer `find`.** `$match` selects inputs; `$set`/`$project` reshape documents and compute fields; `$unwind` shifts granularity from document to array element; `$group` and accumulators aggregate by key; `$sort`/`$limit` define order and output bounds; `$lookup`/`$facet` handle joins and multi-branch stats when genuinely needed.

In Java, start from the **exact business metric definition**, assemble clearly scoped stages, measure performance, and attach consistency and timeout policies. A pipeline returning just 20 rows is not automatically cheap; a syntactically valid sum is not business-accurate if it miscounts units, timezones, or tenants. What separates a working report from a dependable NoSQL query is **verified semantics, efficient access paths, and operational resilience as data scales**.
