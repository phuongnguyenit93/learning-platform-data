# JOIN, NEST, and UNNEST in SQL++ Queries with Spring Data Couchbase

Couchbase stores data as JSON documents, yet SQL++ still lets you **combine multiple data sources** and **query nested structures**. Three operations that are frequently confused are `JOIN`, `NEST`, and `UNNEST`. They differ in much more than name: **result shape**, **intermediate row counts**, **data access paths**, and **index optimization strategies** can vary significantly.

To build a data access layer with **SPRING_DATA_COUCHBASE**, you need to know which choice fits when a repository handles an order with embedded line items, an order referencing a customer by document ID, or a wishlist containing IDs of multiple products. A syntactically valid SQL++ query using the wrong combination operator can return too many rows, silently drop unrelated documents, duplicate records during pagination, or place heavy load on the Query Service.

This lesson belongs to the **Relationships and JOINs** chapter. The examples apply the same principles across repositories, `CouchbaseTemplate`, and the Java SDK, while situating queries within buckets/scopes/collections, GSIs, TTL, CAS, transactions, scan consistency, and reactive APIs. The material explains common SQL++ capabilities in modern Couchbase; **exact syntax, operator names in `EXPLAIN`, and specific optimizer options must be verified against your Couchbase and Spring Data versions**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Interpret the exact semantics and output shapes of `JOIN`, `NEST`, and `UNNEST`.
2. Distinguish **lookup join/nest by document ID** via `ON KEYS` from **condition-based ANSI joins** via `ON`.
3. Understand the difference between `INNER` and `LEFT OUTER` when related data is absent.
4. Avoid `LIMIT`, `ORDER BY`, `WHERE`, and right-side filtering pitfalls that alter cardinality or outer join semantics.
5. Design indexes per keyspace for the scan side of queries, using `EXPLAIN` and Query Profile to locate cost drivers.
6. Integrate SQL++ into Spring Data Couchbase without confusing entity mapping with ORM automatic relationship loading.
7. Choose among KV lookups, `JOIN`, `NEST`, `UNNEST`, or a read model based on real workloads.

## 2. Preparing the Data Model: Three Relationship Scenarios

In the `commerce` bucket, we have the following collections:

```text
commerce
├── sales
│   └── orders                 # Orders with embedded items
├── crm
│   └── customers              # Independent customers
└── catalog
    ├── products               # Independent products
    └── wishlists              # Lists of productIds
```

### 2.1. Order: References Customer, Embeds Items

ID `order::1001` in `commerce.sales.orders`:

```json
{
  "_class": "salesOrder",
  "tenantId": "TENANT-A",
  "customerId": "customer::C-42",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "total": 1500000,
  "items": [
    {
      "lineId": "L1",
      "productId": "product::SKU-42",
      "sku": "SKU-42",
      "quantity": 2,
      "unitPriceAtPurchase": 350000
    },
    {
      "lineId": "L2",
      "productId": "product::SKU-18",
      "sku": "SKU-18",
      "quantity": 1,
      "unitPriceAtPurchase": 800000
    }
  ]
}
```

The order holds a **reference ID** to Customer, while `items` is an **embedded array of objects inside the same document**. `unitPriceAtPurchase` is the locked-in price of the order and should not always be replaced by the current catalog price.

### 2.2. Customer: An Independent Document

ID `customer::C-42` in `commerce.crm.customers`:

```json
{
  "_class": "customer",
  "tenantId": "TENANT-A",
  "displayName": "Nguyen An",
  "email": "an@example.test",
  "customerCode": "C-42"
}
```

When an order needs the current customer name, the application can **read the Customer via KV** or use **SQL++ `JOIN ... ON KEYS`** to fetch it alongside the order list. Because the order stores the Customer's exact document ID, there is no need to search for the customer by email.

### 2.3. Wishlist: Array of IDs Referencing Products

ID `wishlist::W-9` in `commerce.catalog.wishlists`:

```json
{
  "_class": "wishlist",
  "tenantId": "TENANT-A",
  "ownerUserId": "user::U-9",
  "productIds": [
    "product::SKU-42",
    "product::SKU-18"
  ]
}
```

Two documents in `commerce.catalog.products`:

```json
{
  "_class": "product",
  "tenantId": "TENANT-A",
  "sku": "SKU-42",
  "name": "Insulated bottle",
  "currentPrice": 390000,
  "status": "ACTIVE"
}
```

```json
{
  "_class": "product",
  "tenantId": "TENANT-A",
  "sku": "SKU-18",
  "name": "Travel backpack",
  "currentPrice": 800000,
  "status": "ACTIVE"
}
```

The wishlist **does not embed Product JSON**: it stores an array of **document IDs of independent Products**. This is a useful case to illustrate `NEST ... ON KEYS`: one Wishlist is combined with matching Products and returned as an **array**.

## 3. Quickly Distinguishing the Three Operations by Output Shape

| Operation | Data Source | Typical Output Shape | Cardinality to Watch |
| --- | --- | --- | --- |
| `JOIN` | Two sources/document sets | **One row per matching pair** | One left item matching many right items produces many rows |
| `NEST` | Two sources/document sets | **One row per left item**, right items grouped into an **array** | Matching count determines array length, not parent row count |
| `UNNEST` | One source with an array inside each row | **One row per array element** | A parent document with N elements can produce N rows |

All three can serve a "read related data" requirement, yet their return contracts differ.

```mermaid
flowchart TD
    A["Orders + Customers are two collections"] --> B["JOIN: order + customer as rows"]
    C["Wishlist contains productIds"] --> D["NEST: wishlist + array of Product documents"]
    E["Order has embedded items JSON"] --> F["UNNEST: each item becomes a row"]
```

**Practical rule:** Before picking an operator, sketch the JSON response you want the API to return. If you want **20 orders** with customer info, keep rows at the order grain. If you want **each line item** for aggregation, expand the array. If you want **one wishlist** with a Product array, a nested result is more natural than receiving multiple rows and grouping them in Java.

## 4. `JOIN`: Combining Rows from Two Sources

### 4.1. Lookup `JOIN ... ON KEYS` by Document ID

Query fetching Orders with Customer names:

```sql
SELECT META(o).id AS orderId,
       o.status,
       o.createdAt,
       META(c).id AS customerId,
       c.displayName AS customerName
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A"
  AND c.tenantId = o.tenantId
ORDER BY o.createdAt DESC
LIMIT 20;
```

Key details:

- `o` is the left alias; `c` is the right alias.
- `ON KEYS o.customerId` uses the **ID value on Order** to look up the corresponding Customer document.
- `META(c).id` is the Customer's document ID; it differs from a regular field like `customerCode`.
- `c.tenantId = o.tenantId` enforces that both sides belong to the same tenant per business rules.
- `JOIN` defaults to an inner join in this form: an Order without a matching Customer will not appear.

**Not every `JOIN` needs an index on the Customer key.** When using a document-ID lookup join, the Customer side can be accessed via key lookup. The Order side still needs an **appropriate scan path** to find Orders matching `tenantId`, `ORDER BY`, and `LIMIT`.

### 4.2. Result Shape of `JOIN`

A result row may look like:

```json
{
  "orderId": "order::1001",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "customerId": "customer::C-42",
  "customerName": "Nguyen An"
}
```

If the left side has 20 Orders and each points to exactly one Customer, you generally get at most 20 matching rows (before other filters/steps). If each Order can match multiple right-side documents, `JOIN` can **multiply row counts**.

Do not infer that `JOIN` enforces uniqueness: joining on a non-unique field can cause the same Order to appear multiple times.

### 4.3. `INNER JOIN` vs. `LEFT JOIN`

An **inner join** keeps only matching pairs. For an Order referencing a deleted Customer, that Order drops out of the result.

To preserve the Order and fall back to the purchase-time snapshot name:

```sql
SELECT META(o).id AS orderId,
       o.customerNameAtPurchase,
       c.displayName AS currentCustomerName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A"
ORDER BY o.createdAt DESC
LIMIT 20;
```

When the Customer is absent, fields from `c` may be `MISSING` or omitted from the result object depending on projection and SQL++ semantics. Design fallback logic in SQL++/service code and test **missing references**, never assuming `c` always has all fields populated.

**Common pitfall:** Adding `AND c.tenantId = o.tenantId` to the `WHERE` clause of a `LEFT JOIN` typically filters out unmatched Orders because the predicate on `c` fails. To keep unmatched Orders while enforcing tenant boundaries, place predicates/validation carefully; never expose Customer fields from another tenant simply because an ID was stored on the Order.

### 4.4. `JOIN ... ON` by Attribute: ANSI JOIN

When the linking key is **not a document ID**, use a field condition with `ON`:

```sql
SELECT META(o).id AS orderId,
       c.displayName,
       c.customerCode
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON o.customerCode = c.customerCode
 AND o.tenantId = c.tenantId
WHERE o.tenantId = "TENANT-A";
```

This illustrates a **different** schema from one storing only `customerId`: here Order must also store `customerCode`. If the business key `customerCode` is not unique within a tenant, one Order can join multiple Customers. Enforce uniqueness in the domain/data layer—do not treat a regular index as a unique constraint.

Unlike an `ON KEYS` lookup, a field-based join may require a supporting secondary index on `customers`:

```sql
CREATE INDEX ix_customers_by_tenant_code
ON `commerce`.`crm`.`customers`(
    `tenantId`,
    `customerCode`
);
```

The Query Service still chooses join/scan plans based on data and statistics; creating an index does not force the optimizer to pick it.

### 4.5. Do Not Confuse `JOIN` with Fetching Related Data When IDs Are Already Known

If an API needs **one** specific Order:

```text
KV GET order::1001
    -> read order.customerId
    -> KV GET customer::C-42
    -> assemble DTO in service
```

this can be simpler than a SQL++ Join, especially for ID-only lookups. However, for a paginated Order list displaying Customers, calling `findById(customerId)` per Order can lead to N+1 KV reads. In that situation, SQL++ `JOIN`, bulk reads, or a read model are all candidates worth benchmarking.

## 5. `NEST`: Grouping Multiple Related Documents into an Array

### 5.1. Problem: Wishlist Holds an Array of Referenced Product IDs

Wishlist `wishlist::W-9` contains:

```json
{
  "productIds": [
    "product::SKU-42",
    "product::SKU-18"
  ]
}
```

If you use a join that emits one row per Product, Java has to regroup rows by wishlist. `NEST` expresses the requirement directly: **one Wishlist accompanied by an array of resolved Product documents**.

### 5.2. Lookup `NEST ... ON KEYS`

```sql
SELECT META(w).id AS wishlistId,
       w.ownerUserId,
       p AS products
FROM `commerce`.`catalog`.`wishlists` AS w
NEST `commerce`.`catalog`.`products` AS p
  ON KEYS w.productIds
WHERE w.tenantId = "TENANT-A"
  AND META(w).id = "wishlist::W-9";
```

In this example:

- `w.productIds` is an **array of document IDs**; `ON KEYS` specifies the Product keys to look up.
- Alias `p` in `NEST` resolves to **the array of matching Products** for each Wishlist.
- `NEST` does not physically embed data back into the Wishlist document; it only **shapes the query output**.
- When a Product does not exist, no placeholder Product is synthesized; the application needs a missing-reference policy.

Illustrative result:

```json
{
  "wishlistId": "wishlist::W-9",
  "ownerUserId": "user::U-9",
  "products": [
    {
      "_class": "product",
      "tenantId": "TENANT-A",
      "sku": "SKU-42",
      "name": "Insulated bottle",
      "currentPrice": 390000,
      "status": "ACTIVE"
    },
    {
      "_class": "product",
      "tenantId": "TENANT-A",
      "sku": "SKU-18",
      "name": "Travel backpack",
      "currentPrice": 800000,
      "status": "ACTIVE"
    }
  ]
}
```

This example only shows the **desired shape**; the order of Products inside the `NEST` array should not be assumed to match `productIds` unless the query explicitly sorts them. Also verify duplicate-ID and missing-ID behavior in your actual environment and version.

### 5.3. `NEST` vs. `JOIN` on the Same Keys

Compare with `JOIN` over the ID array:

```sql
SELECT META(w).id AS wishlistId,
       META(p).id AS productId,
       p.name AS productName
FROM `commerce`.`catalog`.`wishlists` AS w
JOIN `commerce`.`catalog`.`products` AS p
  ON KEYS w.productIds
WHERE META(w).id = "wishlist::W-9";
```

The result can contain **multiple rows for one Wishlist**—one row per matching Product. `NEST`, by contrast, preserves one row per Wishlist and places matching Products inside an array.

| Operation | Example Output for Wishlist W-9 |
| --- | --- |
| `JOIN` | Row 1: W-9, Product SKU-42; Row 2: W-9, Product SKU-18 |
| `NEST` | One row W-9, `products: [SKU-42, SKU-18]` |

The difference is **result shape**, not an assumption that NEST is always faster than JOIN. Measure documents touched, bytes returned, and assembly cost in the Query Service.

### 5.4. `LEFT NEST` and Lists Without Matching Products

Inner `NEST` may omit a Wishlist when no Product matches. If you need to **keep the Wishlist even when it has no Products**, use:

```sql
SELECT META(w).id AS wishlistId,
       p AS products
FROM `commerce`.`catalog`.`wishlists` AS w
LEFT NEST `commerce`.`catalog`.`products` AS p
  ON KEYS w.productIds
WHERE META(w).id = "wishlist::W-9";
```

This is a **left outer nest**: it keeps the left-side record and represents the right side as an empty array / no matching elements according to your version's exact output. Test wishlists with `productIds: []`, missing `productIds`, non-existent IDs, and large ID counts.

Do not blindly add `WHERE p.status = "ACTIVE"` without checking outer nest semantics. Alias `p` is an **array**, not a single Product object as in `JOIN`. To filter individual Products inside the nested array, use array expressions or structure the query appropriately.

### 5.5. NEST Does Not Replace Pagination for Large Relationships

A Wishlist with 10 Products is fine to `NEST` whole. But if a resource holds **100,000 reference IDs** and the API needs 20 Products, returning the entire array via NEST wastes resources and bloats responses.

When relationships grow unbounded and need pagination, consider a link collection:

```text
catalog.wishlist_items:
  { wishlistId, productId, addedAt, position }
```

Query a page of `wishlist_items` by `wishlistId`/`addedAt` using a suitable index, then fetch Products by ID for those 20 entries. A massive NEST is not the answer for every 1:N or N:M relationship.

## 6. `UNNEST`: Flattening an In-Document Array into Multiple Rows

### 6.1. `items` Array Is Already Embedded, No Items Collection Exists

Order `order::1001` contains two items. To produce one row per item:

```sql
SELECT META(o).id AS orderId,
       o.status,
       i.lineId,
       i.sku,
       i.quantity,
       i.unitPriceAtPurchase
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.items AS i
WHERE o.tenantId = "TENANT-A";
```

`UNNEST` iterates over each element of `o.items` and binds it to alias `i`. If an Order has two items, this produces **two rows** from that Order.

Unlike `NEST`, `UNNEST` **does not look up the Product collection** just because each item has `productId`. It operates purely on the JSON array already stored inside the Order.

### 6.2. Distinguishing `UNNEST` from `ANY ... SATISFIES`

Two different business questions:

**A — Which Orders contain at least one SKU-42 item?**

```sql
SELECT META(o).id AS orderId
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND ANY i IN o.items
      SATISFIES i.sku = "SKU-42"
      END;
```

**B — Which specific SKU-42 line items belong to Orders?**

```sql
SELECT META(o).id AS orderId,
       i.lineId,
       i.sku,
       i.quantity
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.items AS i
WHERE o.tenantId = "TENANT-A"
  AND i.sku = "SKU-42";
```

If one Order has two lines with SKU-42:

- Query A selects the **Order** once because the existence predicate is satisfied.
- Query B can return **two Item rows** because both elements match.

**`ANY` filters at the parent document level; `UNNEST` changes the output granularity.** Never swap Query A for Query B if the API contract calls for a list of distinct Orders.

### 6.3. `LEFT UNNEST` with Empty or Missing Arrays

Inner `UNNEST` can drop parent documents that have no elements to expand. When you want to keep Orders that have no items yet:

```sql
SELECT META(o).id AS orderId,
       o.status,
       i.sku AS itemSku
FROM `commerce`.`sales`.`orders` AS o
LEFT UNNEST o.items AS i
WHERE o.tenantId = "TENANT-A";
```

When an Order has `items: []` or lacks `items`, a left outer unnest retains the parent with item fields absent or `MISSING` depending on expression semantics. When mapping results to DTOs, handle absent items instead of assuming every row has `i.sku`.

Just like outer joins, adding `WHERE i.sku = "SKU-42"` can eliminate itemless Orders, defeating the left unnest. If you need empty Orders preserved while filtering items to SKU-42 when present, redesign the predicate or projection rather than dropping a filter in mechanically.

### 6.4. Two Levels of `UNNEST` Multiply Intermediate Rows

Suppose an Order stores:

```json
{
  "packages": [
    {
      "packageId": "P1",
      "lines": [
        { "sku": "SKU-42", "quantity": 2 },
        { "sku": "SKU-18", "quantity": 1 }
      ]
    },
    {
      "packageId": "P2",
      "lines": [
        { "sku": "SKU-99", "quantity": 1 }
      ]
    }
  ]
}
```

Expanding two levels:

```sql
SELECT META(o).id AS orderId,
       p.packageId,
       l.sku,
       l.quantity
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.packages AS p
UNNEST p.lines AS l
WHERE o.tenantId = "TENANT-A";
```

This example produces three line rows for one Order, not two packages or one Order. With large arrays, intermediate row counts and sort/aggregate costs rise rapidly. Inspect `EXPLAIN` and Query Profile on realistic data.

### 6.5. Re-Aggregating After `UNNEST`

For example, counting item lines per Order:

```sql
SELECT META(o).id AS orderId,
       COUNT(1) AS lineCount
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.items AS i
WHERE o.tenantId = "TENANT-A"
GROUP BY META(o).id;
```

Note: with an inner unnest, Orders with an empty array **do not appear** in the grouped output; if the domain requires `lineCount = 0` for all Orders, use a query/expression operating on the parent document (such as conditional array length). Never assume `COUNT(1)` over unnested rows creates groups for parents that produced zero rows.

## 7. Four Scenarios Where Cardinality Is Easily Misunderstood

### 7.1. `JOIN` on a Non-Unique Attribute

An Order points to Customer via `customerCode`, while the Customers collection accidentally contains two documents with the same code. One Order can produce **two rows** after an ANSI JOIN. The query cannot guess which Customer is authoritative.

To prevent semantic bugs, prefer stable document IDs or validation/ID conventions that enforce business uniqueness, audit legacy data, and handle duplicates explicitly.

### 7.2. `NEST` Groups Query Output Without Modifying Source Data

A Wishlist `NEST`ing two Products returns a row containing an array of Products. It does not persist Product JSON inside the Wishlist in Couchbase. When a Product changes `currentPrice`, a subsequent NEST run can reflect the current price according to the consistency/freshness settings used; the wishlist itself still stores only IDs.

### 7.3. `UNNEST` with `LIMIT`

Query:

```sql
SELECT META(o).id AS orderId, i.sku
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.items AS i
WHERE o.tenantId = "TENANT-A"
LIMIT 20;
```

caps **20 Item rows after flattening the array**, not 20 Orders. One Order with 20 items can consume the entire page. If the UI needs "the 20 newest Orders with their Items," select/paginate **20 Orders** first and then load/expand their arrays.

### 7.4. `LEFT JOIN` Followed by Filtering the Right Side in `WHERE`

`LEFT JOIN` preserves Orders without a Customer. Adding `WHERE c.status = "ACTIVE"` typically discards Orders lacking a Customer. That is a semantic bug, not an indexing bug. When Orders must be retained in all cases, align predicates, fallbacks, and projections with missing right-side records.

## 8. Indexing for `JOIN`: Distinguishing the Scan Side from the Lookup Side

### 8.1. `ON KEYS` Lookup Has Keys for the Right Side

Order→Customer by ID example:

```sql
SELECT META(o).id AS orderId, c.displayName
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Candidate index on the **Orders side**:

```sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `status`,
    `createdAt` DESC
);
```

Because Customers are addressed by `customerId` matching document IDs, no GSI on `META(c).id` is needed just for that lookup. However, another query searching Customers by email or code may still need a GSI on `customers` for that query pattern.

### 8.2. ANSI JOIN Needs Attribute Indexes Checked

When joining on `o.customerCode = c.customerCode` with tenant filtering, candidate Customer index:

```sql
CREATE INDEX ix_customers_tenant_code
ON `commerce`.`crm`.`customers`(
    `tenantId`, `customerCode`
);
```

On Orders, another index may serve `WHERE tenantId = ? AND status = ?`. The plan may use different join/scan strategies depending on optimizer, statistics, and version; do not assume every ANSI JOIN maps to one fixed algorithm.

### 8.3. Left-Side Row Count Drives Right-Side Lookups

Even though each Customer key lookup is relatively cheap, starting from 500,000 Orders and joining a Customer for each still consumes substantial resources. Apply selective predicates early, check index spans and projections, and never assume "`ON KEYS` is KV so the query is always cheap."

When a page needs only 20 Orders, inspect how the plan pushes down `LIMIT`/`ORDER BY`. Never equate your mental execution order with optimizer guarantees: check real `EXPLAIN` and Query Profile output.

## 9. Indexing for `UNNEST` and Array Queries

### 9.1. `ANY` and Array Indexes

For finding **Orders with at least one SKU**:

```sql
SELECT META(o).id AS orderId
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND ANY i IN o.items
      SATISFIES i.sku = "SKU-42"
      END;
```

Candidate index:

```sql
CREATE INDEX ix_orders_tenant_item_sku
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    DISTINCT ARRAY i.sku FOR i IN items END
);
```

`DISTINCT ARRAY` serves existence-style predicates in many cases. Index eligibility depends on matching **the array index expression** and **the query expression**; verify with `EXPLAIN`.

### 9.2. `UNNEST` and `ALL ARRAY`

If you need every **Item row** matching a SKU:

```sql
SELECT META(o).id AS orderId, i.lineId, i.sku
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.items AS i
WHERE o.tenantId = "TENANT-A"
  AND i.sku = "SKU-42";
```

A candidate index to test:

```sql
CREATE INDEX ix_orders_tenant_all_item_sku
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    ALL ARRAY i.sku FOR i IN items END
);
```

`ALL ARRAY` can better fit queries that must preserve multiple occurrences of elements, especially with `UNNEST`; do not assume every `DISTINCT ARRAY` index supports every unnest pattern. Pushdown and scan behavior vary by expression and Couchbase version; run `EXPLAIN` and benchmarks.

An array index stores entries for elements extracted from each document, increasing index size and maintenance cost when `items` changes. Never add an array index for a rarely used endpoint without measuring write impact.

### 9.3. `NEST` by Document IDs Needs No Product Array Index Just for ID Lookups

`NEST products p ON KEYS w.productIds` relies on **Product document IDs**. In this lookup nest form, Products are fetched by key. If using an **ANSI NEST** by attribute rather than document ID in a supported version, evaluate right-side indexes and execution plans just as with field-based joins.

The Wishlist side still needs ID access or attribute filtering. For this query:

```sql
SELECT META(w).id AS wishlistId, p AS products
FROM `commerce`.`catalog`.`wishlists` AS w
LEFT NEST `commerce`.`catalog`.`products` AS p
  ON KEYS w.productIds
WHERE w.tenantId = "TENANT-A"
  AND w.ownerUserId = "user::U-9";
```

an index `(tenantId, ownerUserId)` **on the wishlists collection** can help:

```sql
CREATE INDEX ix_wishlists_tenant_owner
ON `commerce`.`catalog`.`wishlists`(
    `tenantId`, `ownerUserId`
);
```

An index on `wishlists` does not apply to `products`, even when both collections share the same scope.

## 10. Reading `EXPLAIN`: Verifying Operation Types and Work Performed

`EXPLAIN` describes the Query Service's intended plan; Query Profile/metrics reveal actual entries scanned and runtime duration. For queries with `JOIN`, `NEST`, or `UNNEST`, inspect:

| Plan Indicator | What to Verify |
| --- | --- |
| `IndexScan`/`IndexScan3` | Which collection and index are scanned, and do keys align? |
| `spans` | Do predicates on tenant/status/orderId narrow scan ranges? |
| `Fetch` | Must full source documents or large objects be fetched? |
| Join/Lookup Join operator | Are sources combined by key or field, and what is the fan-out? |
| Nest operator | Where is the right side grouped into an array, and how big can arrays grow? |
| `Unnest` | How many element rows does each document generate? |
| `Filter` | Which predicates were not applied before expanding rows? |
| `Order` and `Limit` | Do sort/limit happen on parent documents or after row expansion? |
| `Group`/`Distinct` | Is grouping/deduplication needed to restore parent document grain? |

Operator names and JSON layout vary across Couchbase versions. Never assume writing `JOIN` always produces one fixed operator name.

### 10.1. `EXPLAIN` for a Key Join

```sql
EXPLAIN
SELECT META(o).id AS orderId, c.displayName
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
LIMIT 20;
```

Ask: is Order filtered narrowly enough? Does Customer use key lookup by ID? Are any Orders dropped due to missing Customers? Does the plan fetch full entities just for a small projection?

### 10.2. `EXPLAIN` for Nest

```sql
EXPLAIN
SELECT META(w).id AS wishlistId, p AS products
FROM `commerce`.`catalog`.`wishlists` AS w
LEFT NEST `commerce`.`catalog`.`products` AS p
  ON KEYS w.productIds
WHERE w.tenantId = "TENANT-A";
```

Ask: how many Wishlists are on the left? How many Products does each reference? Which Products are missing? If full Product objects are returned, could response size or memory become too large?

### 10.3. `EXPLAIN` for Unnest

```sql
EXPLAIN
SELECT META(o).id AS orderId, i.sku, i.quantity
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.items AS i
WHERE o.tenantId = "TENANT-A"
  AND i.sku = "SKU-42";
```

Ask: does the optimizer use a suitable array index? How much larger is the post-unnest row count than the initial Order count? Must the query `Fetch` whole documents to expand the array?

### 10.4. A Fast Plan Does Not Guarantee Correct Results

A great index cannot fix:

- `JOIN` duplicating Orders due to a non-unique right-side attribute.
- `LEFT JOIN` neutralized by a `WHERE` predicate.
- `UNNEST` turning a "20 orders" page into "20 items."
- `NEST` returning current Product arrays when the business needs **purchase-time price snapshots**.

Verify **semantic correctness first**, optimize second; test missing data, empty arrays, duplicate IDs, other tenants, and skewed cardinalities.

## 11. Spring Data Couchbase Is Not an ORM That Auto-Loads Every Relationship

### 11.1. Order Entity with Embedded and Reference Fields

```java
import java.time.Instant;
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@TypeAlias("salesOrder")
@Scope("sales")
@Collection("orders")
public class SalesOrder {
    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String customerId;
    private String status;
    private Instant createdAt;
    private List<OrderItem> items;

    // Constructors, getters, and setters omitted.
}
```

`OrderItem` is a JSON value object inside `items`:

```java
public class OrderItem {
    private String lineId;
    private String productId;
    private String sku;
    private int quantity;
    private long unitPriceAtPurchase;

    // Constructors, getters, and setters omitted.
}
```

In this model:

- `@Id` is the Order document key; having `@Id` in Java does not create a SQL++ primary index.
- `customerId` is purely a **reference string**; it creates no foreign-key constraint and does not auto-load Customer.
- `items` maps to a **JSON array**, so turning each item into a row in SQL++ requires `UNNEST`.
- `@Version` supports optimistic locking/CAS in corresponding Spring Data Couchbase versions; it does not replace business conflict resolution.

The `commerce` bucket must be configured via the runtime Couchbase/operations configuration. `@Scope("sales")` and `@Collection("orders")` alone do not guarantee the repository targets the right bucket.

### 11.2. Derived Repository Queries Work Only on the Entity Shape

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    List<SalesOrder> findByTenantIdAndStatus(
        String tenantId, String status
    );
}
```

Spring Data can translate this method into attribute-based SQL++. It **does not auto-JOIN Customer** to fetch `displayName`, nor does it flatten `items` into separate rows. If an endpoint needs a multi-source DTO, execute an explicit SQL++ query via the SDK/`CouchbaseTemplate` or a custom query and map the result.

### 11.3. Single-Entity `@Query` vs. Combined SQL++ Queries

An entity-returning method:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND tenantId = $1 AND status = $2")
    List<SalesOrder> findOrders(String tenantId, String status);
}
```

`#{#n1ql.selectEntity}` and `#{#n1ql.filter}` help select documents and apply entity-type filters. They do not define JOIN/NEST operations and do not guarantee an arbitrary DTO projection maps onto `SalesOrder`.

If a `@Query` performs a multi-source SQL++ query, design `SELECT` aliases and return types carefully and verify mapping support in your Spring Data version. Never assume a row combining `order + customer + nested products` automatically turns into a JPA-like Java object graph.

### 11.4. Example Combined Query Using the Java SDK

When full control over SQL++ and DTOs is needed, you can use Java SDK 3.x:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

import java.util.List;

public final class OrderCustomerQuery {
    private final Cluster cluster;

    public OrderCustomerQuery(Cluster cluster) {
        this.cluster = cluster;
    }

    public List<OrderCustomerRow> findByTenant(String tenantId) {
        String statement = """
            SELECT META(o).id AS orderId,
                   o.status AS status,
                   c.displayName AS customerName
            FROM `commerce`.`sales`.`orders` AS o
            LEFT JOIN `commerce`.`crm`.`customers` AS c
              ON KEYS o.customerId
            WHERE o.tenantId = $tenantId
            LIMIT 20
            """;

        QueryResult result = cluster.query(
            statement,
            queryOptions().parameters(
                JsonObject.create().put("tenantId", tenantId)
            )
        );

        return result.rowsAsObject().stream()
            .map(row -> new OrderCustomerRow(
                row.getString("orderId"),
                row.getString("status"),
                row.getString("customerName")
            ))
            .toList();
    }

    public record OrderCustomerRow(
        String orderId,
        String status,
        String customerName
    ) {}
}
```

This is an illustrative read service using Java text blocks/records and the corresponding Java SDK; in a real project, manage `Cluster` bean lifecycle, timeouts, query errors, scan consistency, authorization, and validated keyspace names. Because `LEFT JOIN` can leave `customerName` absent, the DTO/mapping must allow `null` or an explicit fallback.

Use **named parameters** rather than concatenating user values into SQL++. If querying via `CouchbaseTemplate`, pick the API suited to your projection type and version; the underlying behavior of SQL++ JOIN/NEST/UNNEST stays the same.

## 12. Choosing Operators Based on the API Contract

| API Contract | Starting Choice | Reason |
| --- | --- | --- |
| Detail view of one Order by ID, returning all `items` | KV `findById` | One document holds all data; no SQL++ needed |
| Page of 20 Orders with current Customer names | Lookup `JOIN ... ON KEYS` or KV batch | Each Order has Customer ID and needs a combined projection |
| One Wishlist with all referenced Products | `NEST ... ON KEYS` | Returns an array of Products attached to the Wishlist |
| Line-item report across Orders | `UNNEST` | Needs one row per embedded item |
| Find Orders containing at least one SKU | `ANY ... SATISFIES` | Only selects Orders; no need to expand into item rows |
| Relationship with millions of members, paginated | Separate edge/child collection + indexes | Avoid NESTing or embedding unbounded arrays |
| Match Customer by `customerCode`/email | ANSI `JOIN ... ON` or separate GSI query | No right-side document ID available |

Base the final choice on **actual byte and row counts**, call frequency, write load, and consistency requirements. Do not use `NEST` merely because the UI wants an array if the reference set is huge; do not use `JOIN` for objects already embedded in the JSON; do not use `UNNEST` when an existence check suffices.

## 13. Pagination, Sorting, and Duplicate Results

### 13.1. Paginate Orders Before Expanding Items

Requirement: "The 20 newest Orders of a tenant, with all items."

A simple approach queries the Order page using a `tenantId/createdAt` index, gets document IDs, and fetches details via KV. Since `items` are embedded, the Order DTO already contains the item list; `UNNEST` is unnecessary if the client accepts nested JSON.

If flattening items into rows is strictly required, select the 20 Orders in a prior step, then `UNNEST` that set; a bare `LIMIT` after `UNNEST` is insufficient. Subqueries/CTEs (where supported by your version) or two service-layer steps can be used, trading off consistency and query round trips.

### 13.2. Attribute-Based `JOIN` Can Introduce Duplicates

If one Order matches two Customers due to a duplicate business key, a `LIMIT 20` page may yield only 10 unique Orders. Applying `DISTINCT` does not fix duplicate source data and can add overhead; the root fix is proper key design and validation.

### 13.3. `NEST` Returns an Array, but Internal Order Needs Explicit Definition

Do not assume the Product array returned by `NEST` preserves the order of `productIds` stored in the Wishlist. If the UI requires a manual order (wishlist rank), consider a link collection with `position` or explicit sorting after retrieval.

### 13.4. Tie-Breakers with `ORDER BY` and Cursors

If multiple Orders share the exact same `createdAt`, sorting solely by timestamp can be unstable. Cursor pagination needs an additional unique tie-breaker key and a matching index. With `JOIN`/`UNNEST`, the tie-breaker must reflect the **pagination unit**: Order ID for Order pages, Line ID/position for item pages.

## 14. Correctness, Consistency, and Related-Data Lifecycle

### 14.1. No Automatic Foreign Keys

A `customerId` field or `productIds` array does not cause Couchbase to validate that target documents exist. Consequently:

- `INNER JOIN`/`NEST` can omit left-side rows when no match exists.
- `LEFT JOIN`/`LEFT NEST` keeps the left side while right-side data is absent/empty.
- The application needs policies for deleted, tenant-switched, or expired Customers/Products.

For paid Orders, purchase-time product prices and names should be stored as snapshots if historical preservation is required; never read `Product.currentPrice` to render old invoices.

### 14.2. TTL Does Not Automatically Clean References

Product expiration or deletion does not remove elements from `wishlist.productIds`. Deleting a Customer does not clear `order.customerId`. When collections have different retention windows, define cleanup, tombstones, fallbacks, and access rules for embedded/copied data.

### 14.3. CAS Protects Individual Document Mutations

Two concurrent requests modifying `items` or `productIds` can overwrite each other without concurrency control. `@Version`/CAS detects stale writes, yet **does not auto-merge two edits**. Implement bounded retries and re-apply business rules against fresh state.

`NEST` and `UNNEST` are read/query operations; they do not replace safe array write strategies.

### 14.4. Transactions and GSI Freshness Are Separate Concerns

When multiple documents must be updated atomically, Couchbase supports transactions within the scope of your SDK/version; a `JOIN` query does not turn source documents into a transactional aggregate.

GSIs update asynchronously relative to KV mutations. A SQL++ query relying on an index may briefly miss recent writes under non-waiting scan consistency:

| Scan Consistency | Consequence |
| --- | --- |
| `NOT_BOUNDED` | May observe a temporarily stale index; generally does not wait to catch up |
| `REQUEST_PLUS` | Waits for indexes to catch up with relevant mutations before querying; may increase latency |

With `ON KEYS` lookups, distinguish the **index scan portion** on the left from the **key lookup portion** on the right; combined results can reflect different points in time without appropriate snapshot/transactional guarantees. Never promise that an ordinary JOIN always represents a strictly consistent multi-document snapshot.

### 14.5. Multi-Tenancy and Access Control

A referenced document ID does not prove the target document belongs to the active tenant. For JOIN/NEST:

1. Scope the root set by tenant from the authenticated context.
2. Verify tenant/permissions on related resources before returning sensitive fields.
3. Configure RBAC per bucket/scope/collection; never treat a `tenantId` index as authorization.
4. Do not return entire Product/Customer JSON objects if the UI needs only a couple of fields.
5. Define behavior when a reference ID is invalid, missing, or unauthorized.

Adding `WHERE c.tenantId = o.tenantId` to a `LEFT JOIN` can drop left-side rows; enforce security without breaking outer-join semantics through deliberate design.

## 15. Reactive, Fan-Out, and the N+1 Problem

### 15.1. Reactive Does Not Change SQL++ Semantics

`ReactiveCouchbaseRepository` and reactive Spring Data or SDK APIs enable asynchronous I/O. Yet `JOIN` still produces row pairs, `NEST` still builds arrays, and `UNNEST` still multiplies rows per element. Java-side backpressure does not spare the Query Service from scan/Fetch/join work.

### 15.2. `flatMap(findById)` Can Be an N+1 Lookup

A service using:

```java
ordersFlux.flatMap(
    order -> customerRepository.findById(order.getCustomerId())
        .map(customer -> new OrderWithCustomer(order, customer)),
    8
);
```

can still emit one KV lookup per Order. The `8` parameter merely illustrates concurrency bounding, not an optimal setting for every cluster. Consider:

- Deduplicating Customer IDs per page.
- Bounded batch or concurrent KV lookups.
- SQL++ lookup JOIN when returning a page of many Orders and Customers.
- A denormalized read model if the endpoint is extremely hot and sync lag is acceptable.

Never assume NEST or JOIN automatically beats batched KV; compare latency, lookup counts, returned rows/bytes, and KV/Query Service load.

### 15.3. Controlling NEST/UNNEST Fan-Out

For a Wishlist containing 100,000 `productIds`, `NEST`ing everything can produce an enormous result object. For an Order containing 100,000 items, `UNNEST` can generate 100,000 intermediate rows. Such cases call for revisiting the data model: a link collection, pagination, and read-aligned indexes are more sustainable.

## 16. Running in Production: From DDL to Testing

Before shipping JOIN/NEST/UNNEST on a hot API:

1. **Define output shape:** one row per Order, Product array per Wishlist, or one row per Item?
2. **Choose exact keyspaces:** which bucket/scope/collection does each `FROM`, `JOIN`, and `NEST` read?
3. **Index the scan paths:** left-side `WHERE`, `ORDER BY`, `LIMIT`, and field-join indexes where needed.
4. **Test missing records:** empty arrays, non-existent IDs, deleted Customers, inactive Products, and cross-tenant data.
5. **Run `EXPLAIN`:** inspect IndexScan, spans, Fetch, join/nest/unnest, sorts, and intermediate steps.
6. **Measure Query Profile:** entries scanned, post-join/unnest row counts, latency, memory, and timeouts on representative data.
7. **Control rollout:** create/build indexes before enabling dependent code, wait for `online`, and keep query/feature rollback options.
8. **Measure under realistic load:** p95/p99, response payload size, Index Service CPU/IO, writes/TTL, and scan consistency waits.

Inspect indexes:

```sql
SELECT name, state, index_key, condition,
       bucket_id, scope_id, keyspace_id
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "sales"
  AND keyspace_id = "orders";
```

An index on `commerce.sales.orders` does not cover `commerce.crm.customers` or `commerce.catalog.products`. Multi-collection `JOIN`/`NEST` does not mean a single index exists "across the relationship."

With multiple Spring Boot replicas, avoid letting every instance run uncontrolled auto-index creation as a production DDL pipeline. Even if your Spring Data Couchbase version supports `@QueryIndexed`, `@CompositeQueryIndex`, and `autoIndexCreation()`, auto-creation is convenient for local labs—not a substitute for tested migrations, build completion checks, and separated DDL permissions.

## 17. Common Errors and Fixes

| Symptom | Likely Cause | How to Verify / Fix |
| --- | --- | --- |
| `JOIN` omits Orders when Customer is deleted | Using an inner join | Try `LEFT JOIN`, check fallbacks and tenant rules |
| `LEFT JOIN` still drops Orders missing a Customer | Filtering `c` fields in `WHERE` | Review outer join semantics and predicate placement |
| An Order repeats across multiple rows after join | Joining on a non-unique field | Inspect right-side data, keys, and `ON` conditions |
| `NEST` omits an empty Wishlist | Using inner nest or zero matches | Try `LEFT NEST` and test `[]`/`MISSING` |
| Products in `NEST` do not match `productIds` order | No array order guarantee in join | Define/sort explicitly by business order |
| `UNNEST` returns more rows than Orders | Each item emits one row | Use `ANY` if only parent is needed, or group deliberately |
| Page of 20 Orders after unnest yields only a few Orders | `LIMIT` applied to item rows | Paginate at the parent level first |
| `UNNEST` drops Orders with empty arrays | Using inner unnest | Try `LEFT UNNEST` and handle missing items |
| Join by customer code is slow | ANSI join lacks selective index | `EXPLAIN` Orders/Customers, check stats and indexes |
| NEST Products bloats response payload | Wishlist references too many IDs | Switch to a link collection and paginate |
| `@Query` fails to map into entity | Multi-source projection mismatches entity mapping | Use explicit DTO/SDK/query mapping |
| Newly written relation missing from SQL++ immediately | GSI has not caught up with mutation | Check scan consistency; use KV by ID if appropriate |
| Cross-tenant data leaks through a reference | Treating document ID as permission check | Enforce validation/RBAC/authorization on both sides |
| Product ID array has duplicates or dead IDs | No automatic FK/cascade | Write rules, cleanup, and reconciliation |

## 18. Hands-On Exercise: One Dataset, Three Result Shapes

The goal is to write and compare `JOIN`, `NEST`, and `UNNEST` on the same practice dataset. Perform DDL only in an authorized lab environment; never drop/create production indexes outside approved workflows.

### Step 1 — Load Sample Data

Prepare:

| Collection | ID | Required Values |
| --- | --- | --- |
| `sales.orders` | `order::1001` | `customerId=customer::C-42`, two `items` |
| `sales.orders` | `order::1002` | non-existent `customerId`, `items=[]` |
| `crm.customers` | `customer::C-42` | `displayName=Nguyen An` |
| `catalog.wishlists` | `wishlist::W-9` | `productIds` containing two valid IDs |
| `catalog.wishlists` | `wishlist::W-10` | `productIds=[]` |
| `catalog.products` | `product::SKU-42`, `product::SKU-18` | Two independent Products |

Set `tenantId` consistently to `TENANT-A`. For Order 1002, intentionally omit the Customer to observe outer join behavior; this data is for lab use only.

### Step 2 — Compare Inner `JOIN` and `LEFT JOIN`

```sql
-- Inner: Orders missing a Customer may be excluded.
SELECT META(o).id AS orderId, c.displayName
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A";

-- Left: keeps the Order on the left side.
SELECT META(o).id AS orderId, c.displayName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A";
```

Compare row counts, presence of `order::1002`, and `displayName` when unmatched. Try adding a filter on `c` inside `WHERE` to observe how outer join semantics shift.

### Step 3 — Compare `JOIN` and `NEST` from Wishlist to Products

```sql
SELECT META(w).id AS wishlistId,
       META(p).id AS productId,
       p.name
FROM `commerce`.`catalog`.`wishlists` AS w
JOIN `commerce`.`catalog`.`products` AS p
  ON KEYS w.productIds
WHERE META(w).id = "wishlist::W-9";

SELECT META(w).id AS wishlistId,
       p AS products
FROM `commerce`.`catalog`.`wishlists` AS w
NEST `commerce`.`catalog`.`products` AS p
  ON KEYS w.productIds
WHERE META(w).id = "wishlist::W-9";
```

Record the result row count and JSON shape for both queries. Then switch `NEST` to `LEFT NEST` and test Wishlist W-10 to observe empty-array handling.

### Step 4 — Compare `ANY` and `UNNEST` on Order Items

```sql
SELECT META(o).id AS orderId
FROM `commerce`.`sales`.`orders` AS o
WHERE ANY i IN o.items
      SATISFIES i.sku = "SKU-42"
      END;

SELECT META(o).id AS orderId, i.lineId, i.sku
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.items AS i
WHERE i.sku = "SKU-42";
```

Add a third item with `SKU-42` to Order 1001. Compare selected Orders vs. Item rows. Test `LEFT UNNEST` to observe Order 1002 with its empty array.

### Step 5 — Inspect Plans and Resource Usage

Run `EXPLAIN` on three representative queries. Check exact keyspaces and operator types, and verify IndexScan on Orders/Wishlists or array indexes where appropriate. Use Query Profile if available in your environment to measure post-join/unnest row counts and latency.

Increase the number of items in an Order or `productIds` in a Wishlist. Once size exceeds expected business bounds, outline a plan to split into a **child/edge collection** instead of returning huge arrays.

### Step 6 — Design DTOs and Missing-Reference Handling

Define the API contract:

```json
{
  "orderId": "order::1002",
  "status": "OPEN",
  "customerName": null,
  "items": []
}
```

Specify whether a missing customer yields `null`, a snapshot fallback, an error, or a warning. Next, design DTOs for Wishlist with `products: []` and for multi-row Item reports. Never let the same endpoint inconsistently return a single object sometimes and an array other times just from changing an operator.

### Self-Check Questions

1. How do `JOIN`, `NEST`, and `UNNEST` primarily differ in data sources and result shape?
2. Why does `JOIN ... ON KEYS o.customerId` differ from `JOIN ... ON o.customerCode = c.customerCode`?
3. What happens to an Order missing a Customer under inner `JOIN` vs. `LEFT JOIN`?
4. Why can placing a predicate on the right-side alias in `WHERE` drop rows from a `LEFT JOIN`?
5. Does `NEST` returning a Product array for a Wishlist modify the stored Wishlist JSON?
6. For a Wishlist holding 100,000 IDs, why is `NEST` not ideal for an API paginating 20 Products?
7. When an Order has two items with the same SKU, how do `ANY` and `UNNEST` differ in returned row counts?
8. When is `LEFT UNNEST` used, and what happens with a `WHERE i.sku = ?` filter?
9. Why does `LIMIT 20` after `UNNEST` not mean selecting 20 Orders?
10. When optimizing `JOIN`, which side needs indexes for an `ON KEYS` lookup vs. a field-based ANSI join?
11. What information does Query Profile provide that `EXPLAIN` alone does not?
12. Why does a Spring Data repository not auto-load every reference ID like an ORM with lazy associations?
13. Why do scan consistency and transactions/CAS solve different problems?
14. When a Product/Customer is deleted, does SQL++ automatically cascade-delete references?
15. Choose KV, JOIN, NEST, or UNNEST for an Order detail screen, an Order list page, a Wishlist, and a per-Item report.

## 19. Conclusion

In Couchbase SQL++, **`JOIN` combines rows**, **`NEST` gathers right-side documents into an array per left-side row**, and **`UNNEST` flattens an in-document array into element rows**. `ON KEYS` fits referenced document IDs; attribute-based `JOIN ... ON` requires verifying uniqueness, indexes, and execution plans.

When using **Spring Data Couchbase**, do not start from "we must JOIN because there are two Java classes." Start from **the API contract**, document boundaries, related element counts, and data freshness. Use KV when you have IDs and need a single aggregate; use JOIN when combined rows are needed; use NEST when the output genuinely requires an array of referenced documents at bounded cardinality; use UNNEST when processing embedded JSON elements. Then inspect `EXPLAIN`, real row counts, tenant authorization, TTL, CAS, transactions, and scan consistency to ensure queries are **semantically right, fast enough, and maintainable long-term**.
