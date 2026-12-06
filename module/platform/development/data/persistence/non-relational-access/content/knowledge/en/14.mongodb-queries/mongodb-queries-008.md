# `$lookup` Joins and Trade-Offs vs. Embedded Documents

A Java API needs to return a list of orders alongside customer names. MongoDB allows storing the customer's name directly inside the order document (**embedding**) or storing only a reference and using the aggregation `$lookup` stage to fetch details from the `customers` collection (**referencing + join**). The first option can read faster and preserve a purchase-time snapshot while requiring duplicate-data management; the second avoids duplicating master data and makes customer profile updates straightforward, while introducing join cost, indexing, and consistency considerations.

This lesson belongs to the **MongoDB Queries** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The module explores how Java applications access document, key–value, wide-column, and graph NoSQL stores while evaluating reads/writes, indexes, consistency, transactions, scaling, and error handling. This content focuses deeply on **MongoDB `$lookup` vs. embedded documents**; Redis, Cassandra, and Neo4j serve strictly as architectural context when workloads demand different access models, never implying MongoDB automatically joins across disparate systems.

After this lesson, you will be able to:

- Explain `$lookup` as a **left outer join** in an aggregation pipeline returning an **array of matches**, and know when `$unwind` is required.
- Write equality `$lookup` and pipeline `$lookup` using `let`, `$expr`, tenant filters, sorts, and limits.
- Weigh **data size, cardinality, update frequency, data lifecycle, indexing, pagination, and consistency** when choosing embedding, referencing, or a hybrid model.
- Write MongoDB Java Driver queries with `Aggregates.lookup` and `Document`/`Bson`, while inspecting `explain` and handling data anomalies.
- Design benchmarks, detect orphan records, prevent cross-tenant leaks, and evaluate behavior under concurrent updates.

## 1. The Problem: One Business Domain Has Multiple Representations

Suppose a sales system models orders, customers, and line items. At least three layouts exist:

### 1.1. Embedding a Customer Snapshot Inside the Order

```json
{
  "_id": "T-1:O-101",
  "tenantId": "T-1",
  "status": "PAID",
  "totalMinor": 430000,
  "currency": "VND",
  "customer": {
    "customerId": "C-9",
    "displayName": "Minh",
    "tierAtPurchase": "GOLD"
  },
  "createdAt": {"$date": "2026-11-20T08:30:00Z"}
}
```

A single read from `orders` retrieves everything needed to render an invoice. Name and tier at purchase time can be **deliberate historical facts**: when the customer later changes name or tier, past invoices should not necessarily rewrite themselves.

However, if the requirement is "always show the customer's current name", embedding copies forces updating many orders or tolerating stale names. That is a business semantics choice, not purely a query-tuning decision.

### 1.2. Storing a Reference and Joining on Read

`orders` collection:

```json
{
  "_id": "T-1:O-101",
  "tenantId": "T-1",
  "customerRef": "T-1:C-9",
  "status": "PAID",
  "totalMinor": 430000,
  "currency": "VND",
  "createdAt": {"$date": "2026-11-20T08:30:00Z"}
}
```

`customers` collection:

```json
{
  "_id": "T-1:C-9",
  "tenantId": "T-1",
  "customerId": "C-9",
  "displayName": "Minh",
  "currentTier": "PLATINUM",
  "deletedAt": null
}
```

When reading orders, an aggregation can join `orders.customerRef` with `customers._id`. Here, the reference key `tenantId:customerId` is **server-constructed from the authenticated context** to prevent colliding with customers sharing the same ID in other tenants. Never rely on a client-declared `tenantId` or trust an unverified composite key.

### 1.3. Hybrid Model: Snapshot + Reference

```json
{
  "_id": "T-1:O-101",
  "tenantId": "T-1",
  "customerRef": "T-1:C-9",
  "customerSnapshot": {
    "displayNameAtPurchase": "Minh",
    "tierAtPurchase": "GOLD"
  },
  "status": "PAID",
  "totalMinor": 430000,
  "currency": "VND"
}
```

A hybrid model fits well when **invoices need an immutable snapshot**, while customer support views need up-to-date contact details. Invoice APIs read the snapshot; admin APIs join `customers` when truly needed. Clearly distinguish whether copied fields are a **historical snapshot or a derived cache**, preventing future developers from mistakenly synchronizing historical snapshots.

## 2. How Does `$lookup` Work?

`$lookup` is an **aggregation pipeline** stage joining documents from a source collection with documents from another collection in the **same MongoDB database** using supported syntax. Common equality form:

```javascript
{
  $lookup: {
    from: "customers",
    localField: "customerRef",
    foreignField: "_id",
    as: "customer"
  }
}
```

Meaning:

- For **each document** flowing through the pipeline, read `customerRef`.
- Find `customers` documents whose `_id` matches under MongoDB equality rules.
- Attach the array of matches to the `customer` field on the output document; empty array if none match.
- The left-side document is preserved: this is a **left outer join**, not an inner join by default.
- If `customer` already existed on the source document, `as: "customer"` **overwrites** it in the aggregation output. Pick output names carefully so needed fields are not clobbered.

Full example:

```javascript
db.orders.aggregate([
  {
    $match: { tenantId: "T-1", status: "PAID" }
  },
  {
    $lookup: {
      from: "customers",
      localField: "customerRef",
      foreignField: "_id",
      as: "customer"
    }
  },
  {
    $project: {
      _id: 1,
      status: 1,
      totalMinor: 1,
      currency: 1,
      "customer.displayName": 1,
      "customer.currentTier": 1
    }
  }
]);
```

Typical result:

```json
{
  "_id": "T-1:O-101",
  "status": "PAID",
  "totalMinor": 430000,
  "currency": "VND",
  "customer": [
    {
      "displayName": "Minh",
      "currentTier": "PLATINUM"
    }
  ]
}
```

`$lookup` **is not a foreign key constraint**. MongoDB does not prevent an order from storing a `customerRef` pointing to a nonexistent customer; it does not cascade deletes/soft deletes; and it does not wrap writes across two collections in a transaction automatically. Referential invariants must be managed via application logic, unique indexes, and/or transactions as appropriate.

### 2.1. Non-Matches, Null, and Missing Fields

In equality `$lookup`, MongoDB has special rules for **missing** fields and `null` values. A missing local field can be treated like `null` when matching, and missing foreign fields can participate under the same rules. Therefore, with nulls or missing fields present, do not assume "no `customerRef`" always yields an empty array.

You can validate that `customerRef` is always a valid string or filter out unreferenced documents explicitly:

```javascript
db.orders.aggregate([
  { $match: {
      tenantId: "T-1",
      customerRef: { $type: "string" }
  }},
  { $lookup: {
      from: "customers",
      localField: "customerRef",
      foreignField: "_id",
      as: "customer"
  }}
]);
```

However, filtering this way **excludes orders without `customerRef`**, so apply it only if the API contract permits. To retain guest-checkout orders lacking a customer, handle guest branches explicitly or model a dedicated guest schema. Test null, missing, and mismatched types separately.

### 2.2. One Local Field Can Match Multiple Documents

An equality lookup does not guarantee `1:1` cardinality unless the foreign key is uniquely constrained, such as `_id`. Joining on `customerId` when `customers` holds duplicate records produces multiple elements in `customer`. In multi-tenant systems, a foreign key holding just `"C-9"` without tenant scope risks joining another tenant's records.

Large join result arrays can bloat intermediate documents. If one order links to tens of thousands of records, query separately, bound fan-out, or remodel the schema.

## 3. `$unwind`: Turning a Joined Array into Rows

`$lookup` always produces an **array**, even for one-to-one customer relationships. `$unwind` flattens each array element into a separate pipeline document, useful for flat DTOs, post-join grouping/sorting, or filtering.

```javascript
db.orders.aggregate([
  { $match: { tenantId: "T-1" } },
  { $lookup: {
      from: "customers",
      localField: "customerRef",
      foreignField: "_id",
      as: "customer"
  }},
  { $unwind: {
      path: "$customer",
      preserveNullAndEmptyArrays: true
  }},
  { $project: {
      _id: 1,
      status: 1,
      customerName: "$customer.displayName"
  }}
]);
```

- `preserveNullAndEmptyArrays: true` keeps orders **that matched no customer**, useful for orphan detection or guest orders.
- Omitting that option or setting `false` drops orders with empty match arrays, making the join **behave like an inner join**.
- If `customer` holds multiple documents, `$unwind` emits multiple output documents for **the same order**—a frequent source of wrong counts and broken pagination.

For instance, if one order joins three shipments, counting rows after `$unwind` counts three pipeline rows, **not three orders**. To count unique orders, count prior to `$unwind` or `$group` by order key / `$addToSet` as appropriate.

### Anti-Join: Finding Orders with Invalid References

```javascript
db.orders.aggregate([
  { $match: {
      tenantId: "T-1",
      customerRef: { $type: "string" }
  }},
  { $lookup: {
      from: "customers",
      localField: "customerRef",
      foreignField: "_id",
      as: "matchedCustomers"
  }},
  { $match: { matchedCustomers: { $eq: [] } } },
  { $project: {
      _id: 1,
      customerRef: 1
  }}
]);
```

This query illustrates auditing **orphan references**. On large datasets, run it in bounded/indexed audit jobs accounting for concurrent mutations rather than running collection-wide checks on online request paths.

## 4. Pipeline `$lookup`: Conditional Joins by Tenant and Attributes

Simple equality fits when the foreign key is self-contained and unique. When joining on multiple conditions or retrieving a filtered subset, use `let` with a foreign `pipeline`.

For example, fetching active customers, verifying **same tenant**, and projecting only needed fields:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "T-1", status: "PAID" } },
  {
    $lookup: {
      from: "customers",
      let: {
        customerKey: "$customerRef",
        sourceTenant: "$tenantId"
      },
      pipeline: [
        {
          $match: {
            $expr: {
              $and: [
                { $eq: ["$_id", "$$customerKey"] },
                { $eq: ["$tenantId", "$$sourceTenant"] }
              ]
            },
            deletedAt: null
          }
        },
        {
          $project: {
            _id: 1,
            displayName: 1,
            currentTier: 1
          }
        }
      ],
      as: "activeCustomer"
    }
  }
]);
```

In `let`, `$customerRef` and `$tenantId` read from the **current source document**. Inside the foreign pipeline, `$$customerKey` and `$$sourceTenant` reference those variables. `$expr` compares foreign document fields against variables passed from the source document.

**Security note:** the tenant check inside `$lookup` only guards **data already authorized for processing**; it does not replace authentication/authorization in the application. Verify the caller may read that tenant's orders and which `customers` fields may be exposed. Prevent client-supplied `customerRef` values from pointing into another tenant by validating both on write and on join.

### 4.1. Which Conditions Can Leverage Indexes?

You can create indexes on the foreign collection:

```javascript
db.customers.createIndex(
  { tenantId: 1, customerId: 1 },
  { unique: true }
);

db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 }
);
```

When joining on `_id`, MongoDB already maintains the default `_id` index. The composite index `(tenantId, customerId)` helps queries matching **those two fields**—do not assume it automatically improves equality lookups comparing `_id`. Verify query shapes with `explain`.

In pipeline `$lookup`, `$expr` comparisons between an **indexed field** and a **constant variable bound per lookup** can leverage foreign collection indexes, subject to important caveats around empty/missing operands, expression shape, multikey indexes, and MongoDB version. Comparing **two dynamic fields** does not share the same indexability. Never assume a complex pipeline uses an index solely because an index exists.

For multi-tenant systems, a more predictable pattern is constructing a server-validated composite identifier like `tenantId:customerId`, running a simple equality lookup on `_id`, and still enforcing tenant checks in the application/query per security requirements. That is a **schema trade-off**, not a shortcut to bypass authorization.

### 4.2. Using a Pipeline to Fetch Bounded Recent Items

Suppose `order_items` stores:

```json
{
  "_id": "I-9001",
  "tenantId": "T-1",
  "orderRef": "T-1:O-101",
  "sku": "SKU-A",
  "quantity": 2,
  "createdAt": {"$date": "2026-11-20T08:31:00Z"}
}
```

On the order list page, show at most the three most recent lines:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "T-1" } },
  { $sort: { createdAt: -1, _id: -1 } },
  { $limit: 20 },
  {
    $lookup: {
      from: "order_items",
      let: { orderKey: "$_id", tenant: "$tenantId" },
      pipeline: [
        { $match: { $expr: {
            $and: [
              { $eq: ["$orderRef", "$$orderKey"] },
              { $eq: ["$tenantId", "$$tenant"] }
            ]
        }}},
        { $sort: { createdAt: -1, _id: -1 } },
        { $limit: 3 },
        { $project: { sku: 1, quantity: 1, createdAt: 1 } }
      ],
      as: "recentItems"
    }
  }
]);
```

The outer `$limit: 20` picks **20 orders** before joining. The inner `$limit: 3` caps **at most three items per order**. This generally outperforms joining every item and slicing in application code **when** the read path truly wants only three items.

To test performance, try a foreign index:

```javascript
db.order_items.createIndex(
  { tenantId: 1, orderRef: 1, createdAt: -1, _id: -1 }
);
```

Verify with `explain` whether the query planner exploits this index for `$expr`/sort; you might still consider normalizing join keys for simple equality lookup or reshaping the query. An index never automatically eliminates join overhead or all in-memory sorts.

## 5. How Embedding and Referencing Differ Across Key Axes

| Criterion | Embedded documents / subdocuments | Referencing + `$lookup` |
| --- | --- | --- |
| **Single-aggregate read** | Usually one read fetches all embedded data | Must combine collections when related data is needed |
| **Freshness of dependent fields** | Copy can go stale; also works well for deliberate historical snapshots | Can read current values from source collection at query time |
| **Atomicity** | Updates within **one document** are atomic in MongoDB | Cross-document edits may need transactions or eventual consistency |
| **Updating a shared entity** | Must update many copies (fan-out write cost) | Edit one customer document; referencing orders stay untouched |
| **Storage space** | Repeated data across many documents | Less data duplication, though extra reference keys/indexes |
| **Document size** | Large embedded arrays risk hitting the BSON size limit | Smaller individual documents, though join outputs can still bloat |
| **Paginated / filtered related reads** | Local data returned with aggregate; filtering embedded arrays requires multikey awareness | Adds join complexity and post-join sort/filter constraints |
| **Referential integrity** | Intra-document consistency is straightforward | Must manage orphans, cascade/soft delete, and unique keys |
| **System trade-off** | Higher write/update fan-out across copies | Higher read complexity and latency on joined paths |
| **Schema evolution** | Migrations may need to rewrite many copies | Source migrations stay decoupled, yet DTO/join contracts can shift |

**There is no rule that "embedding is always fast" or "joins are always slow".** Heavy embedding causing frequent rewrites or unbounded arrays can cost far more than referencing. Conversely, a 1:1 `$lookup` by `_id` over 20 orders with proper indexes can easily meet SLOs. Decide from **real workloads and data**.

### 5.1. Document Size Limits

MongoDB enforces a standard **16 MiB** BSON document size limit. Embedding unbounded events or line items eventually drives documents into that ceiling. `$lookup` can also produce an **output document** whose joined array exceeds size limits between stages; do not reference only to blindly stuff millions of child documents into one joined array.

Common strategies:

- Embed **small, bounded** sets usually read together with the parent document.
- Store **separate collections** for unbounded child sets, queried with pagination on the link key.
- Keep a **summary or bounded preview** in the parent document and full history in another collection.
- Never dump all revisions, events, and activity logs into one embedded array.

### 5.2. One-to-One, One-to-Few, One-to-Many

- **1:1** (a shipping address snapshot at purchase time): embedding is simple when data belongs to the aggregate and shares its lifecycle.
- **1:few bounded** (three product thumbnails): embedding works well when read together and updated rarely.
- **1:many or unbounded** (login history, millions of comments): split into a separate collection and paginate.
- **N:N** (products in many campaigns, users with many roles): referencing avoids uncontrolled duplication while requiring indexes and queries for each read direction.

Never judge by demo item counts. Estimate growth, business caps, daily update rates, read/write ratios, and BSON footprint at scale.

## 6. Deciding by Data Lifecycle and Consistency

A pivotal question is **what point in time the data represents**.

### 6.1. Historical Snapshot vs. Current Profile Data

On invoices, `customerSnapshot.displayNameAtPurchase` and `unitPriceMinorAtPurchase` should reflect facts at transaction time. Joining live customer profiles and current price lists would retroactively mutate old invoices when customers rename themselves or prices change.

Conversely, APIs asking "how many orders does this customer currently have" or customer-support screens need live `customers` data, making referencing/`$lookup` natural. Hybrid models store both an **immutable snapshot** and a **canonical foreign key** on the order.

### 6.2. No Automatic Foreign Keys

When a customer is deleted:

- Orders retain `customerRef`, even with no matching customer left.
- `$lookup` returns an empty array, which careless application logic might misinterpret as guest/anonymous.
- With **soft delete** (`deletedAt`), a bare lookup still returns the customer unless filtered out.
- Hard deletion may be prohibited by legal/compliance rules, or PII may need anonymization while retaining invoice totals.

Define an explicit policy: **restrict, anonymize, soft delete, detach reference, archive**, or controlled cascade. MongoDB will not decide this business policy for you.

### 6.3. Do Updates Across Two Collections Require a Transaction?

Suppose creating an order also updates a customer's `totalOrders` counter, or transitioning order status writes an outbox event. Two writes to two different documents/collections **do not form a single atomic document update**. When invariants require all-or-nothing, evaluate MongoDB transactions against server support and real cost.

`$lookup` performs a **joined read**, not a write transaction or multi-collection snapshot. An aggregation without suitable read concern/transactions cannot promise "all collections observed at one exact transactional instant". When cross-collection read snapshots are required, evaluate `readConcern: "snapshot"` and sessions/transactions alongside commit write concerns.

If one collection is a derived read model/cache, eventual consistency may suffice: write the source + outbox inside a transaction, then let consumers update the projection idempotently using `eventId`/`version`. That is a distinct trade-off from synchronous in-database joins.

## 7. Indexing: Optimizing Both Sides of the Join

In an aggregation such as:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "T-1", status: "PAID" } },
  { $sort: { createdAt: -1, _id: -1 } },
  { $limit: 20 },
  { $lookup: {
      from: "customers",
      localField: "customerRef",
      foreignField: "_id",
      as: "customer"
  }}
]);
```

There are two distinct access paths:

1. **Source path**: locate 20 orders matching tenant, status, and order. An index like `{tenantId:1,status:1,createdAt:-1,_id:-1}` can assist filter, sort, and limit.
2. **Foreign path**: look up customers by `_id`. The default `_id` index usually handles this efficiently.

Size and select indexes based on **real predicates**: if source queries also filter `deletedAt:null`, evaluate live/deleted skew too. Indexes cost RAM/disk and slow writes, so never blindly create permutations.

### Stage Ordering Matters

- To return the 20 **newest orders** enriched with customer info, keep `$match → $sort → $limit` before `$lookup`.
- If the requirement is "20 newest orders of customers currently in tier GOLD", **decide whether GOLD means current tier or purchase-time snapshot**; current tier may require filtering after `$lookup`. Pushing `$limit` ahead of a join when filters depend on the foreign collection breaks correctness by returning fewer than 20 qualifying orders.
- `$project` shrinks outputs, yet the optimizer often prunes unused fields automatically; never assume adding an early `$project` automatically speeds up execution.
- `$unwind` before `$limit` shifts pagination granularity from "orders" to "joined rows"—watch out on 1:N joins.

### Indexing and Sorting on the Foreign Collection

To fetch the newest items per order, `{tenantId:1,orderRef:1,createdAt:-1,_id:-1}` is worth testing. Yet inside pipeline `$lookup` using `$expr`, index and sort exploitation **has limits**. Verify via `explain`; sometimes switching to a normalized composite key with equality lookup or rethinking the query shape helps.

**Never confuse source indexes with foreign indexes:** creating `{customerRef:1}` on `orders` does not speed up looking up `customers` by `_id`; it serves reverse queries like "find all orders of a customer" or source filters on `customerRef`.

## 8. Measuring `$lookup` Performance with `explain` and Benchmarks

Syntactic validity never proves production readiness. Use `explain` to inspect the query plan and execution stats:

```javascript
db.orders.explain("executionStats").aggregate([
  { $match: { tenantId: "T-1", status: "PAID" } },
  { $sort: { createdAt: -1, _id: -1 } },
  { $limit: 20 },
  { $lookup: {
      from: "customers",
      localField: "customerRef",
      foreignField: "_id",
      as: "customer"
  }}
]);
```

Check (exact fields and plan structures vary by version and engine):

| Observed data | Question |
| --- | --- |
| `totalDocsExamined`, `totalKeysExamined`, or equivalents | Is it scanning far more than the number of orders returned? |
| Index scan / collection scan stages | Do both source and foreign collections use proper access paths? |
| Document counts entering/leaving `$lookup` | Is fan-out larger than expected? |
| Foreign collection/index stats in explain if shown | Is the join scanning large foreign sets repeatedly? |
| Memory, sort, execution time, spill if reported | Risk of heavy RAM or disk usage as data grows? |
| P50/P95/P99 latency measured from Java | Does it meet SLOs under concurrent load, not just in shell? |

MongoDB releases introduce varying optimizations and plan shapes, including executing eligible `$lookup` stages on the **slot-based execution engine**. Never assume every `$lookup` uses one fixed algorithm or that `let` pipelines optimize identically to equality joins. Inspect `explain` on your target server version and re-verify after upgrades.

### Benchmarks Must Compare Equivalent Business Semantics

Comparing two approaches:

- **Embedding**: read 20 orders already containing customer snapshots in `orders`.
- **Referencing**: read 20 orders then look up current customers from `customers`.

If the embedded version holds purchase-time snapshots while the referenced version returns live names, the two queries **do not return the same business data**. Before comparing latency, lock down identical semantics (either both live names or both historical snapshots) and implement two semantically equivalent variants.

Measure **write paths** too: when a customer changes their name, how many orders must embedding rewrite? If none (because snapshots are immutable), don't penalize embedding with unnecessary updates. With referencing, reads pay join overhead while profile edits touch one document.

## 9. Java Driver: Equality Lookup, Unwind, Sort, and Pagination

The MongoDB Java Sync Driver exposes builders in `com.mongodb.client.model.Aggregates` and `Bson` types. Example reading up to 20 recent active orders for a tenant, joined with customer info if present:

```java
import java.util.ArrayList;
import java.util.List;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Aggregates;
import com.mongodb.client.model.UnwindOptions;
import org.bson.Document;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Projections.fields;
import static com.mongodb.client.model.Projections.include;
import static com.mongodb.client.model.Sorts.descending;
import static com.mongodb.client.model.Sorts.orderBy;

public final class MongoOrdersWithCustomers {
    private final MongoCollection<Document> orders;

    public MongoOrdersWithCustomers(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public List<Document> latestWithCustomer(String tenantId) {
        List<Bson> pipeline = List.of(
            Aggregates.match(and(
                eq("tenantId", tenantId),
                eq("deletedAt", null)
            )),
            Aggregates.sort(orderBy(
                descending("createdAt"),
                descending("_id")
            )),
            Aggregates.limit(20),
            Aggregates.lookup(
                "customers", "customerRef", "_id", "joinedCustomer"
            ),
            Aggregates.unwind(
                "$joinedCustomer",
                new UnwindOptions().preserveNullAndEmptyArrays(true)
            ),
            Aggregates.project(fields(include(
                "_id", "tenantId", "customerRef", "status",
                "totalMinor", "currency", "createdAt",
                "joinedCustomer.displayName",
                "joinedCustomer.currentTier"
            )))
        );
        return orders.aggregate(pipeline).into(new ArrayList<>());
    }
}
```

Key considerations:

- MongoDB's `eq("deletedAt", null)` also matches missing fields; define the contract between missing and explicit null.
- `customerRef` is treated as a server-issued per-tenant unique key. If the schema uses `ObjectId` or another type, pass the exact **BSON type**; a hex string does not match an `ObjectId`.
- `$unwind` does not multiply rows when foreign `_id` is unique; joining on a non-unique field can turn "20 orders" into more than 20 rows.
- This method omits authorization; the application must supply the authenticated tenant. Never join or leak sensitive customer data based on a client-supplied tenant ID.
- This returns raw `Document`s; production code usually maps to DTOs to control nulls, numeric types, and exposed fields.

### 9.1. Java with Pipeline Lookup Using `let`/`$expr`

When simple equality does not suffice, construct the stage with `Document` to express MongoDB syntax directly. Example fetching up to three newest items per order while enforcing tenant and order keys:

```java
import java.util.ArrayList;
import java.util.List;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Aggregates;
import org.bson.Document;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.eq;

public final class MongoRecentItemsQuery {
    private final MongoCollection<Document> orders;

    public MongoRecentItemsQuery(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public List<Document> recentItemsForTenant(String tenantId) {
        Document join = new Document("$lookup",
            new Document("from", "order_items")
                .append("let", new Document("orderKey", "$_id")
                    .append("tenant", "$tenantId"))
                .append("pipeline", List.of(
                    new Document("$match", new Document("$expr",
                        new Document("$and", List.of(
                            new Document("$eq",
                                List.of("$orderRef", "$$orderKey")),
                            new Document("$eq",
                                List.of("$tenantId", "$$tenant"))
                        ))
                    )),
                    new Document("$sort",
                        new Document("createdAt", -1)
                            .append("_id", -1)),
                    new Document("$limit", 3),
                    new Document("$project",
                        new Document("sku", 1)
                            .append("quantity", 1)
                            .append("createdAt", 1))
                ))
                .append("as", "recentItems"));

        List<Bson> pipeline = List.of(
            Aggregates.match(eq("tenantId", tenantId)),
            Aggregates.limit(20),
            join
        );
        return orders.aggregate(pipeline).into(new ArrayList<>());
    }
}
```

This illustrates the `Bson/Document` API; the outer `limit(20)` here **lacks a deterministic `sort`**, so do **not** use it verbatim for a "20 newest orders" endpoint. For paginated/ordered endpoints, add `sort(createdAt,-1,_id,-1)` before `limit` and test matching indexes. What this demonstrates is **scoping `$limit` inside the foreign pipeline** and passing `let` variables into `$expr`.

When building queries from external inputs, pass values strictly as data via safe APIs, allowlist sortable/filterable fields, and never concatenate client strings as field names or operators—especially inside dynamic pipelines.

## 10. Pagination and 1:N Joins: Avoiding Row Multiplication

Suppose an order has 200 items. If an API wants 20 orders, this pipeline is broken:

```javascript
db.orders.aggregate([
  { $lookup: {
      from: "order_items",
      localField: "_id",
      foreignField: "orderRef",
      as: "items"
  }},
  { $unwind: "$items" },
  { $limit: 20 }
]);
```

`$limit: 20` caps **unwound item rows**, not 20 orders; it might return items from **just the first order**. Undefined ordering also makes results unstable.

If the UI wants 20 orders with three preview items each, use the Section 4 pattern:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "T-1" } },
  { $sort: { createdAt: -1, _id: -1 } },
  { $limit: 20 },
  { $lookup: {
      from: "order_items",
      let: { orderKey: "$_id", tenant: "$tenantId" },
      pipeline: [
        { $match: { $expr: { $and: [
          { $eq: ["$orderRef", "$$orderKey"] },
          { $eq: ["$tenantId", "$$tenant"] }
        ] } } },
        { $sort: { createdAt: -1, _id: -1 } },
        { $limit: 3 },
        { $project: { sku: 1, quantity: 1, _id: 1 } }
      ],
      as: "recentItems"
  }}
]);
```

When the UI needs all items of **one order**, query `order_items` directly by `orderRef` with indexed pagination—using keyset pagination on `(createdAt, _id)` instead of large `skip` where applicable. For total order counts, never count post-unwind rows; use `countDocuments` on the source collection with the matching filter.

### Does `$lookup` Solve N+1 Queries?

A well-indexed `$lookup` can replace N application-side `findCustomer(id)` calls in a loop with a single aggregation, cutting round-trips. Yet if each source document triggers costly foreign lookups or high fan-out, total database work remains heavy; fewer round-trips do not equal zero CPU/I/O. An alternative is **batch fetching**: collect the 20 distinct customer IDs, run one `$in` query, and merge in Java. Benchmark both and weigh consistency requirements.

## 11. Consistency and Data Errors in Joins

### 11.1. When Customers Change Concurrently with Order Reads

Joined reads can encounter:

- An order references a recently soft-deleted customer; the filtered foreign pipeline returns an empty array.
- A customer updates their name between operations; live display name diverges from invoice snapshots.
- Copied names in `orders` lag behind an async sync job; embedded copies diverge from source.
- An uncommitted multi-document transaction or an unsuitable read policy causes reporting inconsistencies.
- Read preference routes queries to a lagging secondary, returning older state than expected.

**Never promise that `$lookup` automatically delivers a consistent cross-collection snapshot under all configurations.** If the contract demands reading multiple collections at a single consistent point, design sessions/transactions with supported read concerns and evaluate topology and cost; if catalogs tolerate slight staleness, state acceptable staleness bounds explicitly.

### 11.2. Unique Indexes and Integrity

For non-`_id` foreign keys, enforce matching uniqueness rules:

```javascript
db.customers.createIndex(
  { tenantId: 1, customerId: 1 },
  { unique: true }
);
```

This unique index prevents two customers from sharing `customerId` within a tenant, yet **does not** guarantee every `orders.customerRef` points to an existing customer. Enforce write-time checks, use transactions where invariants demand them, and run periodic orphan audits.

### 11.3. Result Sizing and Handling Missing Data

When `$lookup` returns empty, distinguish:

- Guest checkout legitimately having no customer.
- Soft-deleted or deliberately anonymized customer.
- Corrupted reference or out-of-policy deletion.
- Read concern/replica lag or pipeline filter hiding the record.

Never silently default `customerName = ""` as valid data. DTOs can expose `Optional<CustomerSummary>` and an explicit link status code. Log orphan warnings without exposing PII, and avoid spamming millions of duplicate log lines on every request.

## 12. MongoDB Sharding, Query Limits, and Scaling Impact

In sharded clusters, joins incur extra cost depending on data locality, source/foreign shard keys, and cross-shard coordination. MongoDB supports `$lookup` against sharded `from` collections starting in newer server releases (MongoDB 5.1+); **never assume identical capabilities or limits across all versions**.

### Checklist for Your Architecture Plan

- **MongoDB version:** join features, pipeline `$lookup`, sharded source/foreign support, indexability, and stage limits vary by version.
- **Shard key and tenant scope:** do equality filters isolate a single shard or scatter across shards?
- **Hot data:** does one tenant or customer own huge order volumes, creating massive fan-out?
- **Read/write concern and routing:** can the API tolerate stale reads; is write acknowledgment strong enough?
- **Memory/disk:** sort, group, and lookup stages consume heavy resources; know spill rules and non-spillable stages per version.
- **BSON and document size limits:** avoid unbounded joined arrays or embedded arrays.
- **Upgrades/migrations:** re-verify plans and outputs after upgrades rather than carrying over standalone assumptions to sharded clusters.

Never treat `allowDiskUse: true` as a cure-all for expensive joins. Depending on stage and version, some limits cannot be bypassed via spilling, and disk writes hurt latency and I/O. Often the right fix is **bounding fan-out, reshaping queries, adding indexes, or changing the data model**.

### MongoDB vs. Other NoSQL Models

If the domain revolves around **deep, multi-hop relationship traversals**, a graph database like Neo4j fits evaluating; for fast key lookups/caches, Redis serves a distinct role; Cassandra optimizes partition-keyed access paths. Still, changing datastores never turns cross-product operations into atomic transactions. Before introducing another store, measure real needs and weigh operational complexity, derived data, and synchronization lag.

## 13. Decision Framework and Testing Before Choosing Embedding vs. `$lookup`

A practical selection process:

1. **Write the query contract**: which fields does the API need, historical snapshot or live data, which tenant, is staleness allowed?
2. **Measure cardinality and growth**: items per order today and in a year; orders per customer?
3. **Determine bounded vs. unbounded**: are child counts hard-capped by business rules?
4. **Calculate read/write amplification**: hourly join reads vs. customer/order updates requiring copy fan-out.
5. **Choose schema**: embed for shared-lifecycle, frequently co-read bounded parts; reference for shared/unbounded parts; hybrid for snapshot + live state.
6. **Choose indexes and query shapes**: source filter/sort/limit, foreign join key, foreign pipeline sort, pagination.
7. **Specify consistency**: single-document atomicity, multi-document transactions, or eventual propagation; deletion/restoration policies.
8. **Test on representative data and topology**: correctness, speed, fan-out, replica lag, malformed records, and tenant isolation.
9. **Monitor post-deploy**: P95/P99, documents examined, returned joined row counts, orphan rates, and document sizes.

### Test Matrix

| Scenario | Test setup | Expected |
| --- | --- | --- |
| 1:1 lookup | Order pointing to valid same-tenant customer | Single-element join array |
| Nonexistent customer | Order with orphan `customerRef` | Empty array; `$unwind` with preserve keeps order |
| Missing/null reference | Missing or null `customerRef` | Matches tested MongoDB semantics; no accidental cross-joins |
| Multi-tenant collision | Two tenants sharing `customerId` | Zero leakage of other tenant's data |
| Foreign duplicates | Joining on non-unique field | Multi-element array detected; prevent row multiplication |
| Soft-deleted customer | `customers.deletedAt` populated | Filtered pipeline lookup excludes deleted customer |
| Large one-to-many | Order with thousands of items | Preview/paginated reads bounded within limits |
| Pagination | 20 orders, many items each | Returns 20 orders in order, not 20 item rows |
| Snapshot mutation | Customer renames after purchase | Invoices keep snapshot; live views follow contract |
| Concurrent writes | Order and customer mutated during read | Consistency matches read concern/session/transaction |
| Missing index | Drop foreign index in test env | `explain` and latency expose cost instead of hiding scans |
| Sharding/failover | Sharded foreign / replica lag in authorized topology | Correct semantics, clear read-path and error logging |
| Data compatibility | Mixed key types, legacy schema fields | Mapper detects and planned migration addresses |

### Exercise: Designing Order History and Invoice Pages

A Java application has:

- `customers` with one million customers, each having a few or thousands of orders.
- `orders` with multi-year order history; invoices must keep **customer name and tier at purchase time**.
- `order_items` can contain hundreds of items on large orders; list views show only three preview lines.
- Support screens must show the **current customer name**, while never reading customers from other tenants.
- `GET /orders` returns up to 20 orders per page, newest first; soft deletes and orphaned customer references can occur.

**Tasks:**

1. Propose an embedded, referenced, or hybrid schema for `orders`, identifying snapshot fields vs. live fields.
2. Write an aggregation fetching the 20 newest orders for a tenant, joining live customer details and capping items at three per order. Predict behavior when a customer is missing or soft-deleted.
3. Choose indexes on `orders`, `customers`, and `order_items`, distinguishing source-filter indexes from foreign-lookup indexes.
4. Explain why `$unwind: "$items"` followed by `$limit: 20` fails to return 20 orders, and give the corrected pipeline.
5. Design tests guarding against multi-tenant leaks, duplicate foreign keys, null/missing refs, a 50,000-item order, and concurrent customer updates.
6. Run `explain("executionStats")` and Java benchmarks measuring P95/P99 for embedding vs. referencing under **identical semantics**, basing conclusions on data rather than the prejudice that "joins are always slow".

**Reference guidance:** A hybrid schema keeps `customerSnapshot` in `orders` plus `customerRef` for live joins. Invoices never depend on `customers` still existing; support screens use `$lookup` filtering by tenant and `deletedAt:null`. Source queries `$match` tenant/status, `$sort` deterministically on `createdAt,_id`, and `$limit:20` before joining whenever filters don't depend on foreign fields. Foreign `order_items` uses a pipeline `$match` on order/tenant, `$sort`, and `$limit:3`; full item lists paginate separately. Verify all indexes with `explain`, especially when `$expr` and sharding affect the optimizer. Specify explicit rules for orphans, soft deletes, version drift, and tenant authorization.

**Key takeaway:** `$lookup` **assembles documents at query time**, whereas embedding **co-locates data along aggregate/lifecycle boundaries**. Choose based on data shape, fan-out, read/write ratios, snapshot vs. live semantics, indexing, and consistency. In Java applications, an effective join gets **semantics, tenant scope, cardinality, and pagination order** right before optimizing latency.
