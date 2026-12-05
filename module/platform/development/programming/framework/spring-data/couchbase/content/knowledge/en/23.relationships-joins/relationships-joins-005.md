# `@N1qlJoin` and Declaring Entity Link Conditions in Spring Data Couchbase

In a Spring Data Couchbase application, two Java classes may express a business relationship, yet **giving both entities the same `customerCode` field does not create a foreign key or an automatic JOIN**. When related entities must be fetched via **JSON data fields**, Spring Data Couchbase provides the `@N1qlJoin` annotation to declare the join condition directly on **an entity's reference field**. The framework can then use that condition when loading related entities via Couchbase SQL++ ANSI JOINs.

The critical point is understanding the limits of this convenience. `@N1qlJoin` does not turn Couchbase into a relational ORM with foreign keys, cascades, or automatic multi-document atomicity. Nor does it guarantee every relationship load is cheap: an eagerly loaded field across hundreds of entities can generate heavy read overhead, while lazy loading can trigger queries whenever the UI or a JSON serializer touches the field.

This lesson belongs to the **Relationships and JOINs** chapter of the **SPRING_DATA_COUCHBASE** module—building a Couchbase data access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++, combining bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs to maintain performance, consistency, and operability.

In modern Spring Data Couchbase documentation, the annotation resides in package `org.springframework.data.couchbase.core.query`, is placed on fields, requires the `on` attribute, and supports aliases `lks` and `rks`. Exact APIs and behavior should be checked against **the Spring Data Couchbase and Couchbase Server versions you deploy**, especially when joining across scopes/collections or using advanced fetch/hint features.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how `@N1qlJoin` declares a **query-driven relationship** between entities, distinct from embedded JSON objects and document-ID reference fields.
2. Write `on = "lks... = rks..."` for 1:1 and 1:N relationships, combining multiple conditions with `AND` and including tenant isolation in composite keys.
3. Distinguish `on` (join criteria) from `where` (additional filter predicates) and evaluate the impact when right-side data is missing.
4. Use `fetchType = FetchType.IMMEDIATE` and `FetchType.LAZY` intentionally; recognize fan-out/N+1 issues and how calling getters can trigger I/O.
5. Understand the role and limits of `index`, `rightIndex`, `hashside`, and `keys`; prefer `EXPLAIN` before hardcoding hints into production.
6. Design composite indexes for both collections, inspect the actual generated SQL++, and measure Query Profile.
7. Handle non-unique business keys, `NULL`/`MISSING`, orphans, soft deletes, tenant authorization, TTL, CAS, transactions, and scan consistency.
8. Decide when to use `@N1qlJoin`, `@Query`, or direct KV/Java SDK calls based on the API contract.

## 2. Scenario: An Order Related to a Customer and Multiple Shipments

Suppose the `commerce` bucket contains three collections:

```text
commerce
├── sales
│   ├── orders
│   └── shipments
└── crm
    └── customers
```

Order document with ID `order::TENANT-A::1001` in `commerce.sales.orders`:

```json
{
  "_class": "salesOrder",
  "tenantId": "TENANT-A",
  "orderNumber": "ORD-1001",
  "customerCode": "C-42",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "total": 1500000,
  "deleted": false
}
```

Customer document with ID `customer::TENANT-A::42` in `commerce.crm.customers`:

```json
{
  "_class": "customer",
  "tenantId": "TENANT-A",
  "customerCode": "C-42",
  "displayName": "Nguyen An",
  "accountStatus": "ACTIVE"
}
```

Two Shipment documents in `commerce.sales.shipments`:

```json
{
  "_class": "shipment",
  "tenantId": "TENANT-A",
  "orderNumber": "ORD-1001",
  "trackingNumber": "TRACK-7001",
  "state": "IN_TRANSIT",
  "shippedAt": "2026-11-21T08:00:00Z"
}
```

```json
{
  "_class": "shipment",
  "tenantId": "TENANT-A",
  "orderNumber": "ORD-1001",
  "trackingNumber": "TRACK-7002",
  "state": "PREPARING",
  "shippedAt": null
}
```

In this model:

- **Order → Customer** is a 0..1 or 1:1 business relationship based on `(tenantId, customerCode)`.
- **Order → Shipment** is a 1:N relationship based on `(tenantId, orderNumber)`.
- `customerCode` and `orderNumber` are JSON fields, **not document IDs of the referenced entities**.
- Independent documents can be updated or deleted without automatically updating or deleting related documents.

To display an Order alongside its Customer and Shipment list, you can use explicit SQL++, multiple KV/Query calls, a read model, or `@N1qlJoin` on the association fields. This lesson focuses on the last option.

## 3. What Is the `@N1qlJoin` Annotation?

### 3.1. Placement and Meaning

`@N1qlJoin` is a Spring Data Couchbase annotation:

```java
import org.springframework.data.couchbase.core.query.N1qlJoin;
```

It is placed on a **field of the left-hand entity** and expresses the join condition to the **target entity**. The field may be a single referenced entity or a collection of related entities supported by Spring Data's mapping model.

Conceptual example:

```java
@N1qlJoin(on = "lks.customerCode = rks.customerCode")
private Customer customer;

@N1qlJoin(on = "lks.orderNumber = rks.orderNumber")
private List<Shipment> shipments;
```

These fields are **declared as relationships to be loaded**, not JSON objects expected to be embedded in the Order document. Exactly how the annotation materializes, which queries it emits, proxy lifecycles, and missing-entity behavior must be verified on your running framework version.

### 3.2. `lks` and `rks`

The two aliases inside the annotation expression mean:

| Alias | Meaning | In the Order Example |
| --- | --- | --- |
| `lks` | *Left key space*: the current entity declaring `@N1qlJoin` | `SalesOrder`, collection `orders` |
| `rks` | *Right key space*: the related entity declared on the field | `Customer` or `Shipment` |

Therefore:

```java
@N1qlJoin(on = "lks.orderNumber = rks.orderNumber")
private List<Shipment> shipments;
```

does not compare two fields of the same document. It expresses the **matching condition between two sets of documents**. Use `lks.` for fields on Order and `rks.` for fields on Shipment.

Do not substitute aliases like `o` or `s` from hand-written SQL++ inside `on` when the annotation expects `lks`/`rks`. Those aliases are **defined by the annotation API convention**.

### 3.3. `on` Is Required

The `on` element is a boolean expression specifying the join criteria. It may be a single equality or multiple combined conditions:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.customerCode = rks.customerCode"
)
private Customer customer;
```

Do not omit `tenantId` in a multi-tenant application simply because `customerCode` looks unique in test data. Two tenants can reuse code `C-42`, producing wrong join results or cross-tenant leaks.

`on` can express more complex conditions, yet **greater complexity makes optimization and verification harder**. For example, `OR` or field-transforming functions can prevent effective index usage. Include only expressions genuinely required by the domain.

## 4. Example 1:1 Relationship Declaration: Order → Customer

### 4.1. Customer Entity

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@TypeAlias("customer")
@Scope("crm")
@Collection("customers")
public class Customer {
    @Id
    private String id;
    private String tenantId;
    private String customerCode;
    private String displayName;
    private String accountStatus;

    // Constructors, getters, and setters omitted.
}
```

### 4.2. Order Entity Declaring the Association Field

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.query.N1qlJoin;

@Document
@TypeAlias("salesOrder")
@Scope("sales")
@Collection("orders")
public class SalesOrder {
    @Id
    private String id;

    private String tenantId;
    private String orderNumber;
    private String customerCode;
    private String status;
    private Instant createdAt;

    @N1qlJoin(
        on = "lks.tenantId = rks.tenantId " +
             "AND lks.customerCode = rks.customerCode"
    )
    private Customer customer;

    // Constructors, getters, and setters omitted.
}
```

**Explanation:**

1. `SalesOrder` is the left entity; `customer` is the field linked to the right entity.
2. The `on` condition uses **two shared JSON fields** across the two collections, not Customer's document ID.
3. `@Scope` and `@Collection` identify each entity's collection under supported Spring Data mapping. The `commerce` bucket must still come from runtime configuration.
4. A valid Customer must match both `tenantId` and `customerCode`. When no record matches, the application must define behavior for the missing association.
5. Because the field type is `Customer`, the domain expects **at most one Customer**. If the right side contains duplicate documents for the same key pair, handle it as a **data/uniqueness error** rather than silently picking an arbitrary Customer.

`@N1qlJoin` creates neither a foreign key nor a unique constraint on `(tenantId, customerCode)`. Those are separate design responsibilities.

### 4.3. Conceptual SQL++ Equivalent

To understand the condition described by the annotation, start with a SQL++ query **illustrating the business intent**, without claiming it is the exact SQL++ generated by the framework:

```sql
SELECT META(o).id AS orderId,
       o.customerCode,
       c.displayName AS customerName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON o.tenantId = c.tenantId
 AND o.customerCode = c.customerCode
WHERE o.tenantId = "TENANT-A";
```

The important part is the corresponding **set of join conditions**. Spring Data may add projections, entity-type discriminators, aliases, `where` clauses, or secondary queries depending on `fetchType` and access method. Never draw conclusions about actual runtime cost from hand-written SQL++ without observing runtime queries.

## 5. Example 1:N Relationship Declaration: Order → Shipments

### 5.1. Independent Shipment Entity

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@TypeAlias("shipment")
@Scope("sales")
@Collection("shipments")
public class Shipment {
    @Id
    private String id;
    private String tenantId;
    private String orderNumber;
    private String trackingNumber;
    private String state;
    private Instant shippedAt;

    // Constructors, getters, and setters omitted.
}
```

### 5.2. Collection Field with `@N1qlJoin`

In `SalesOrder`, add:

```java
import java.util.List;
import org.springframework.data.couchbase.core.query.FetchType;
import org.springframework.data.couchbase.core.query.N1qlJoin;

@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber",
    fetchType = FetchType.LAZY
)
private List<Shipment> shipments;
```

With type `List<Shipment>`, the relationship describes **one Order having many Shipments**. If Order `ORD-1001` has two Shipments, the associated query returns a list of two right-side entities when the field is loaded.

However, **never assume the list is sorted by `shippedAt DESC`** merely because documents contain a timestamp field. The annotation's `on` clause only specifies which documents match; if the API requires deterministic ordering, design explicit sorting and test it.

### 5.3. Declaring a Relationship Does Not Imply Cascade Save/Delete

Having `List<Shipment>` annotated with `@N1qlJoin` on `SalesOrder` does **not** mean:

- `orderRepository.save(order)` automatically inserts or replaces every Shipment.
- Deleting an Order automatically deletes related Shipments.
- Creating an Order and its Shipments executes inside one transaction.
- Mutating the Java `List<Shipment>` automatically persists changes to the target collection.

`@N1qlJoin` is designed to **load associated entities via queries**. Persistence of child collections must be managed explicitly through repositories/operations, transactions, or business workflows. Do not mistake it for JPA's `@OneToMany(cascade = ALL)`.

### 5.4. When the Related Collection Is Very Large

An Order with at most a few Shipments can usually be loaded as a list. But for a 1:N relationship with tens of thousands of Events, do not attach `@N1qlJoin` to load an entire `List<OrderEvent>` whenever displaying an Order.

Instead:

```sql
SELECT META(e).id AS eventId,
       e.eventTime,
       e.eventType
FROM `commerce`.`sales`.`order_events` AS e
WHERE e.tenantId = "TENANT-A"
  AND e.orderNumber = "ORD-1001"
ORDER BY e.eventTime DESC
LIMIT 50;
```

paired with a dedicated repository or Query Service API for **paginating child entities**. Even with `LAZY`, once a getter runs and loads all events, total cost remains high.

## 6. `FetchType.IMMEDIATE` vs. `FetchType.LAZY`

### 6.1. Default Is IMMEDIATE

In Spring Data Couchbase's `@N1qlJoin` API, `fetchType` defaults to:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber",
    fetchType = FetchType.IMMEDIATE
)
private List<Shipment> shipments;
```

`IMMEDIATE` means the framework can load associated entities while loading the root entity along supported paths. This is convenient for screens that genuinely always need the relationship, but risks **reading more than needed**, especially when a list view only displays `orderNumber` and `status`.

Not every `findById` or query emits the same SQL++ or round-trip count; capture query logs and test against your framework version.

### 6.2. LAZY Defers Loading Until Field Access

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber",
    fetchType = FetchType.LAZY
)
private List<Shipment> shipments;
```

Spring Data documentation describes lazy fetching as **loading associated entities upon first access to the field**, rather than eagerly upfront. In the `FetchType` enum, lazy loading is documented as executing **once per association** under the API's semantics.

This does not guarantee one query for an entire request: a page of N Orders, each with its own lazy association, can still trigger **N association fetches** if code accesses all N fields.

### 6.3. Lazy Loading and N+1

Imagine an endpoint:

```java
List<SalesOrder> orders = repository
    .findByTenantIdAndStatus("TENANT-A", "PAID");

for (SalesOrder order : orders) {
    // Each association access may trigger loading.
    int shipmentCount = order.getShipments().size();
    // Build one list row.
}
```

If the query fetches 100 Orders, even when the base query is fast, calling `getShipments()` can multiply total query count and data transfer. Even if lazy loads once per object, **100 objects represent 100 separate associations**.

Measure total queries/round trips, p95 latency, and Query/Index Service load—not just `repository.findBy...` timing before the loop.

### 6.4. Unintended Access via Serialization or Logging

JSON serializers, DTO mappers, debuggers, or `toString()` methods can call getters and silently trigger lazy fetches. Returning entities with `getShipments()` directly from a REST controller can turn a lightweight order list into a heavy payload pulling dozens of Shipments.

Practical safeguards:

1. Use **explicit DTOs** for list APIs; do not expose full entity object graphs.
2. Never touch lazy associations inside `toString()`, `equals()`, or entity logging.
3. When detail data is needed, explicitly invoke a service/query fetching Shipments by `orderNumber` with limits.
4. Test actual serialization, including cases where the association has no matches.

### 6.5. With Reactive APIs, Do Not Assume LAZY Is Non-Blocking

`ReactiveCouchbaseRepository` and reactive templates have their own asynchronous execution paths, whereas lazy association loading is a separate mechanism. Never assume calling `getShipments()` inside a Reactor chain **is guaranteed non-blocking**, or automatically behaves like a backpressured `Flux<Shipment>`.

If a reactive pipeline needs strict non-blocking I/O control, use a reactive repository for Shipment or an explicit SQL++ query returning `Flux`/`Mono` as supported by your version. Test and measure the real path rather than simply swapping `IMMEDIATE` for `LAZY`.

## 7. Distinguishing `on` from `where` in the Annotation

### 7.1. `on` Defines Matching Criteria

The Order–Shipment relationship must match:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber"
)
private List<Shipment> shipments;
```

This states **which Shipments belong to which Order**. Omitting `tenantId` lets two tenants sharing `ORD-1001` join across tenant boundaries.

### 7.2. `where` Adds Filtering Conditions to the Result Set

For example, considering only Shipments that are not soft-deleted:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber",
    where = "rks.deleted = FALSE"
)
private List<Shipment> activeShipments;
```

This snippet **assumes Shipment documents contain a `deleted` field** in the actual schema; if the field can be absent or `NULL`/`MISSING`, adjust the predicate accordingly. It illustrates the supported `where` parameter using the `rks` alias.

**Do not treat `where` and `on` as unconditionally interchangeable.** In SQL++ `LEFT JOIN`, placing a right-side condition in `WHERE` can drop unmatched left-side rows, whereas placing it in `ON` restricts which right-side rows qualify as matches. **Inspect the SQL++ actually generated by the framework and test Orders with zero Shipments**, especially when unmatched Orders must be preserved.

### 7.3. Composite Conditions and Domain Semantics

For instance, an order system stores `channel` on both Orders and Shipments:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber " +
         "AND lks.channel = rks.channel"
)
private List<Shipment> channelShipments;
```

Add the third condition only if the business truly considers a Shipment with a different `channel` **not part of the association**. Never throw every shared field name into `on` "just to be safe," as overly tight conditions can silently drop valid relationships.

### 7.4. Avoid Inconsistent Transformations on Join Keys

```java
@N1qlJoin(
    on = "LOWER(lks.customerCode) = LOWER(rks.customerCode)"
)
private Customer customer;
```

This illustrates a SQL++-supported function expression; however, it **does not solve** per-tenant code uniqueness and can prevent the optimizer from using standard field indexes.

Prefer normalizing data on write, or maintaining a stable `customerCodeNormalized` field with a matching index. Only use functions in `on` after verifying outputs, index compatibility, and runtime cost.

## 8. Summary of `@N1qlJoin` API Elements

Depending on your Spring Data Couchbase version, the annotation provides:

| Element | Requirement | Operational Meaning |
| --- | --- | --- |
| `on` | **Required** | Matching expression across both entities using `lks`/`rks` |
| `fetchType` | Optional; default `IMMEDIATE` | Load association eagerly or defer until field access |
| `where` | Optional; default empty string | Additional filter condition for association loading |
| `index` | Optional | Index hint for the `lks` side in supported indexed nested-loop joins |
| `rightIndex` | Optional | Index hint for the `rks` side in supported indexed nested-loop joins |
| `hashside` | Optional; default `NONE` | Hash join build/probe side hint; check edition support |
| `keys` | Optional; default empty array | Key hint restricting the keyspace to specific document keys |

**Note:** This table describes the API, not a recommendation to turn on every option at once. For most entities, start with semantically sound `on` and deliberate `fetchType`, then measure. Use optimizer hints only with empirical evidence.

### 8.1. `index` and `rightIndex`

Example:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.customerCode = rks.customerCode",
    index = "ix_orders_tenant_status_created",
    rightIndex = "ix_customers_tenant_code"
)
private Customer customer;
```

This shows how index hints can be declared. They are **only justified when**:

- The indexes actually exist and are online on the exact target collections.
- Your server version's join planner supports those hints.
- `EXPLAIN` proves the hints yield a better plan on representative data.
- A process exists to update hints when index names or schemas evolve.

Index hints cannot repair a broken `on` condition, duplicate Customers, or missing tenant filters.

### 8.2. `hashside` and Edition Requirements

The API provides the `HashSide` enum with values such as `BUILD`, `PROBE`, and `NONE`. Per the Javadoc, the corresponding hash join options require **Couchbase Enterprise Edition** in applicable versions.

Hash join is not always faster than indexed nested-loop join; cost depends on row counts on both sides, memory, statistics, and predicates. Never hardcode `hashside = HashSide.BUILD` merely to avoid creating an index. Check the execution plan and edition requirements first.

### 8.3. `keys` Is Not an Automatic Foreign Key

The `keys` element lets you supply an annotation **key hint**, but it does not convert `customerCode` into `META(Customer).id` or establish foreign keys/cascades. If your model already stores document IDs, prefer evaluating KV lookups or direct SQL++ `JOIN ... ON KEYS`.

## 9. `@N1qlJoin` vs. `@Query`, `JOIN ... ON KEYS`, and Embedded Arrays

### 9.1. Annotation Is an Entity-Level Declaration

`@N1qlJoin` declares that `SalesOrder.shipments` is populated using a join condition. Service callers interact with entities and associated entities via Spring Data's fetch mechanism.

By contrast, a repository `@Query` is an **explicit query for a specific method**; the Java SDK/`CouchbaseTemplate` gives direct control over the query and result shape:

```sql
SELECT META(o).id AS orderId,
       o.orderNumber,
       s.trackingNumber
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`sales`.`shipments` AS s
  ON o.tenantId = s.tenantId
 AND o.orderNumber = s.orderNumber
WHERE o.tenantId = "TENANT-A";
```

When an API needs a reporting DTO with specific fields, an explicit query is often clearer than loading an entire object graph.

### 9.2. When Document IDs Are Known, `ON KEYS` or KV Can Be Simpler

If `SalesOrder` stores `customerId = "customer::TENANT-A::42"` instead of a business key, you can query:

```sql
SELECT META(o).id AS orderId,
       c.displayName
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A";
```

A key-based join differs from ANSI `JOIN ... ON o.customerCode = c.customerCode`: it fetches a specific document by ID. When reading **one Order** and **one Customer with a known ID**, two service-coordinated KV lookups may be even better.

### 9.3. Embedded Arrays Do Not Need `@N1qlJoin`

If Order embeds `items` directly in JSON:

```json
{
  "orderNumber": "ORD-1001",
  "items": [
    { "lineId": "L1", "sku": "SKU-42", "quantity": 2 }
  ]
}
```

then `List<OrderItem> items` is a **nested value list** inside the same document. Spring Data maps it as a JSON field; `@N1qlJoin` is unnecessary. Use `UNNEST` when each item must become a SQL++ row, or `ANY ... SATISFIES` when checking item existence.

| Requirement | Appropriate Representation / Read Approach |
| --- | --- |
| Small address tied to an Order | Embedded object; no `@N1qlJoin` |
| Multiple Shipments in a separate collection, matched by field | `@N1qlJoin` or SQL++ ANSI JOIN |
| One Customer with a known document ID | KV / `JOIN ... ON KEYS` |
| Order set needing a custom reporting DTO | `@Query`, `CouchbaseTemplate`, or SDK |
| Hundreds of thousands of Events needing pagination | Separate query on Event collection with index/limit |

## 10. Designing Indexes for Field-Based Joins

### 10.1. Index on the Left Collection

If an endpoint filters Orders by tenant/status and sorts by time:

```sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `status`,
    `createdAt` DESC
);
```

This index helps locate the **input Orders** for association loading under a specific query pattern. It does not help the Query Service look up Customers by `customerCode` or Shipments by `orderNumber`.

### 10.2. Index on the Right Collection for Customer

```sql
CREATE INDEX ix_customers_tenant_code
ON `commerce`.`crm`.`customers`(
    `tenantId`,
    `customerCode`
);
```

With `on = "lks.tenantId = rks.tenantId AND lks.customerCode = rks.customerCode"`, this index is a candidate for the **Customer side** when the optimizer picks an index-based join strategy.

Remember: a regular index is **not a unique constraint**. If two Customers share `(tenantId, customerCode)`, multiple matches will still happen even with the index working properly.

### 10.3. Index on the Right Collection for Shipment

```sql
CREATE INDEX ix_shipments_tenant_order
ON `commerce`.`sales`.`shipments`(
    `tenantId`,
    `orderNumber`
);
```

This is a candidate for the `List<Shipment>` association by tenant/orderNumber. If the service also paginates Shipments by `shippedAt`, another or extended index may fit the workload:

```sql
CREATE INDEX ix_shipments_tenant_order_time
ON `commerce`.`sales`.`shipments`(
    `tenantId`,
    `orderNumber`,
    `shippedAt` DESC
);
```

Do not keep **both** indexes blindly if one covers the workload at reasonable cost. Each index consumes storage and adds write-maintenance overhead.

### 10.4. Scope/Collection Boundaries Apply to Indexes

`commerce.crm.customers` and `commerce.sales.shipments` are distinct keyspaces. There is no single "index across all linked entities." DDL must target **the exact collection**, and the Query Service account needs matching permissions.

Verify:

```sql
SELECT name, state, index_key, condition,
       bucket_id, scope_id, keyspace_id
FROM system:indexes
WHERE bucket_id = "commerce"
  AND (
      (scope_id = "crm" AND keyspace_id = "customers")
      OR
      (scope_id = "sales" AND keyspace_id = "shipments")
      OR
      (scope_id = "sales" AND keyspace_id = "orders")
  );
```

Wait until indexes are available (typically `online` in the catalog) before enabling a dependent endpoint. An accepted `CREATE INDEX` does not mean building is finished or that the optimizer will choose it.

## 11. `EXPLAIN`: Verifying Actual SQL++ and Join Plans

### 11.1. Use a Condition-Equivalent Query

Example:

```sql
EXPLAIN
SELECT META(o).id AS orderId,
       o.orderNumber,
       c.displayName
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON o.tenantId = c.tenantId
 AND o.customerCode = c.customerCode
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
LIMIT 20;
```

Inspect the plan for:

| Plan Signal | Question |
| --- | --- |
| `IndexScan`/`IndexScan3` on Orders | Are tenant/status filtered properly before joining? |
| `spans` | Are both equalities pushed into index scan ranges or filtered late? |
| Customers access path | Is there a suitable index on tenant/customerCode? |
| Join operator | Input/output row counts; hash or nested-loop? |
| `Fetch` | Are full Customers/Orders fetched due to projections or predicates? |
| `Filter` | Which predicates execute after scan/join? |
| `Order`/`Limit` | Is limit applied to Order rows or after fan-out? |

Operator names and plan JSON structure vary by Couchbase version. **`EXPLAIN` shows the intended plan**, not execution timing across real runs.

### 11.2. Hand-Written SQL++ Alone Cannot Validate an Annotation

Specifically with `@N1qlJoin`:

1. Load entities via the **real access path**: KV `findById`, derived repository query, or `@Query`.
2. Observe the SQL++ statements and number of queries fired as associations load.
3. Capture bind values, keyspaces, projections, `_class` discriminators, `where` clauses, and hints.
4. Run `EXPLAIN` on the actual runtime statements or semantic equivalents.
5. Use Query Profile to inspect entries scanned, documents fetched, join duration, and result row counts.

Do not declare `LAZY` "fast" just because the initial Order query reads fast; measure total time once code accesses the field. Conversely, do not declare `IMMEDIATE` "always bad" if a small detail view consistently needs all associations.

### 11.3. `_class` and Partial Index Pitfalls

Spring Data Couchbase may add document-type predicates depending on the access path and mapping. If a partial index specifies:

```sql
WHERE `_class` = "customer"
```

verify the actual stored `_class` values and the predicate in framework-generated SQL++. `@TypeAlias("customer")` sets an alias, yet legacy documents might store a fully qualified class name or another type. Never assume an index applies simply because Java annotations match on paper.

## 12. Correctness: Cardinality, Missing Data, and Changing Link Keys

### 12.1. One Customer Field Matching Multiple Records

An entity declaring:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.customerCode = rks.customerCode"
)
private Customer customer;
```

expresses an expectation of **one Customer**, yet if the Customers collection contains two documents with the same tenant/code, the data violates that expectation. The framework does not enforce business-key uniqueness. Materialization behavior under multiple matches must be tested for your version; never count on the system picking the right record.

Better designs include deterministic document IDs derived from normalized business keys with **KV insert-if-absent**, or a shared uniqueness mechanism enforced across all writers.

### 12.2. An Order with 2 Shipments Yields 2 Associated Entities

`List<Shipment>` suits 1:N relationships; however, if a list screen only needs `shipmentCount`, loading every Shipment just to count them is wasteful. Consider:

- An aggregate `COUNT(...)` query on Shipments by tenant/orderNumber.
- Storing `shipmentCount` as a small read model with a sync policy.
- Never fetching thousands of Shipments just to display a number.

Keeping a separate child collection also enables pagination that an unbounded association list cannot provide.

### 12.3. Non-Existent Customer

After deleting a Customer, Orders still keep `customerCode`. `@N1qlJoin` neither clears `customerCode` nor synthesizes a placeholder Customer.

For historical views:

```json
{
  "orderNumber": "ORD-1001",
  "customerNameAtPurchase": "Nguyen An"
}
```

a snapshot inside Order preserves the name at transaction time. A snapshot differs from a current-name cache: it does not sync backward when Customer renames, unless business rules call for controlled adjustments.

### 12.4. Changing Business Keys Breaks Links

If Customer changes `customerCode` from `C-42` to `C-99` while Orders still hold `C-42`, the `on` condition stops matching. There is no automatic cascade update simply because a Java annotation exists.

Establish a policy:

- Immutable business keys once issued, or
- Storing stable document IDs instead of mutable codes, or
- Migrating referencing documents via transactions/events/reconciliation.

Account for multiple application versions running simultaneously; never edit `on` and assume legacy data magically conforms.

## 13. `NULL`, `MISSING`, Soft Deletes, and Outer Joins

### 13.1. Watch Out for Missing Fields and Type Mismatches

Two records:

```json
{ "customerCode": "00042" }
```

```json
{ "customerCode": 42 }
```

do not match as the same business key under typed equality. `NULL`/`MISSING` values also prevent predicates from matching, leaving associations unloaded.

Before shipping, test:

- Both sides containing the join fields.
- String/number mismatches, casing, whitespace, and empty strings.
- Soft-deleted documents.
- Tenant values sourced from a trusted context.
- 0, 1, and multiple matching right-side records.

### 13.2. The `where` Pitfall When Preserving Parent Entities

In explicit SQL++:

```sql
SELECT META(o).id AS orderId,
       s.trackingNumber
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`sales`.`shipments` AS s
  ON o.tenantId = s.tenantId
 AND o.orderNumber = s.orderNumber
 AND s.deleted = FALSE
WHERE o.tenantId = "TENANT-A";
```

Orders without Shipments are preserved by `LEFT JOIN`. However:

```sql
SELECT META(o).id AS orderId,
       s.trackingNumber
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`sales`.`shipments` AS s
  ON o.tenantId = s.tenantId
 AND o.orderNumber = s.orderNumber
WHERE o.tenantId = "TENANT-A"
  AND s.deleted = FALSE;
```

can drop Orders without Shipments because `s.deleted` sits in `WHERE`. Therefore, when using `@N1qlJoin`'s `where` parameter, **test the semantics of the generated query**; do not assume it behaves identically to placing every filter inside `on`.

### 13.3. Tenant Filtering Without Compromising Security

When keeping an Order whose Customer is invalid or unauthorized, a semantically safe approach is **omitting Customer fields** and falling back to snapshots. Never drop the right-side tenant filter just to "get more JOIN matches." If a user lacks permission to view Customers, the service must not expose sensitive association data simply because a code matched.

## 14. TTL, CAS, Transactions, and Scan Consistency

### 14.1. TTL Does Not Cascade

If a Customer or Shipment expires or is deleted via TTL, the Order remains while `@N1qlJoin` stops finding the related entity. Handle this in the API contract: return an absent association, use a snapshot, flag a data warning, or trigger reconciliation.

For data with different retention requirements, **do not assign identical TTLs** to every document just because they are linked.

### 14.2. CAS Controls Concurrent Writes per Document

`CAS` and `@Version` in Spring Data Couchbase provide optimistic locking per supported model. However, CAS on Order does not protect Customer or Shipment updates, nor does it make multi-document updates atomic.

If two flows concurrently update a Customer code and an Order, use transactions, versioned key changes, or immutable document IDs. `@N1qlJoin` only declares fetch criteria; it does not resolve write conflicts.

### 14.3. Transactions Are Not a Side Effect of the Annotation

If business rules require creating an Order and its initial Shipment atomically, use supported Couchbase transaction APIs or a state machine with retries and idempotency. Declaring:

```java
@N1qlJoin(on = "lks.orderNumber = rks.orderNumber")
private List<Shipment> shipments;
```

does not make `orderRepository.save(order)` save all Shipments inside a transaction.

### 14.4. GSI Freshness Differs from Atomicity

GSIs update asynchronously from KV mutations. A newly created relationship may not immediately appear in index-backed SQL++ queries under non-waiting scan consistency.

| Scan Consistency | Characteristics |
| --- | --- |
| `NOT_BOUNDED` | Does not wait for indexes to catch up before querying; may observe temporarily stale data |
| `REQUEST_PLUS` | Waits for indexes to catch up with relevant mutations at query time; may increase latency |

`REQUEST_PLUS` does not replace transactions or foreign-key constraints. For screens that create a Shipment and immediately read it back, pick an appropriate read path/consistency instead of expecting the annotation to guarantee read-after-write automatically in every scenario.

## 15. `@N1qlJoin` and Multi-Tenancy: Join Criteria Are One Layer, Not Complete Security

Multi-tenant applications routinely reuse codes like `C-42` or `ORD-1001` across tenants. If `on` contains only:

```java
@N1qlJoin(on = "lks.customerCode = rks.customerCode")
private Customer customer;
```

a Tenant A Order can match a Tenant B Customer. That is both a **correctness bug** and a security vulnerability.

A better rule:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.customerCode = rks.customerCode"
)
private Customer customer;
```

Still, you must also:

1. Obtain tenant/identity from the authenticated context.
2. Restrict Order queries to tenants the user is authorized to access.
3. Enforce read permissions for Customer and Shipment in the API/service layer.
4. Project only needed fields rather than exposing entire documents containing sensitive fields.
5. Configure Couchbase RBAC on the relevant buckets/scopes/collections.
6. Test missing references, wrong tenants, and legacy documents lacking `tenantId`.

An index containing `tenantId` makes queries selective, **not authorized**.

## 16. Comparing Association-Loading Strategies per Endpoint

| Endpoint | Starting Solution | Why |
| --- | --- | --- |
| Order detail always showing one Customer | `@N1qlJoin` with `IMMEDIATE` or explicit KV lookup | Small association, always needed |
| List of 100 Orders needing only ID, date, status | Do not load associations; `LAZY` or DTO | Avoids loading unnecessary Customers/Shipments |
| Order list with current Customer name | JOIN/DTO query or batched lookup | Controls row counts, projections, and N+1 |
| Detail view needing a few Shipments of one Order | `List<Shipment>` may fit if cardinality is small | Simple, though order and count bounds must be verified |
| Timeline of 100,000 Events for one Order | Separate Event query, index, and pagination | Never use a list association that loads everything |
| Shipment status summary report | SQL++ aggregate or read model | Avoids materializing entities just to run `COUNT` |
| Reactive pipeline requiring strict non-blocking I/O | Explicit reactive repository/template/SDK query | Avoids assuming lazy getters are reactive streams |

When choosing, ask: **does the request need associated entities right away**, how many parents exist, how many children per parent, are pagination or narrow projections required, and how fresh must the data be?

## 17. Practical Rollout and Production Workflow

### 17.1. Audit Schema Before Adding the Annotation

Verify:

- Which bucket/scope/collection holds `SalesOrder`, `Customer`, and `Shipment`.
- Whether actual JSON field names match `tenantId`, `customerCode`, and `orderNumber`.
- Whether Spring Data converters or `@Field` rename any JSON properties.
- What `_class`/`@TypeAlias` values are stored and what predicates generated queries add.
- Whether each key is expected to match 0, 1, or many documents.
- Whether duplicate keys, missing keys, type mismatches, or cross-tenant issues exist.

If a Java entity has field `customerCode` while JSON stores `customer_code`, **the `on` expression must match the actual JSON key and your version's mapping behavior**. Never assume Java field names automatically match SQL++ field names.

### 17.2. Create Indexes and Wait for Readiness

Apply DDL via approved migrations/ops pipelines rather than letting each runtime instance race to create indexes at startup. Check `system:indexes` for each collection, wait for `online`, and then benchmark.

Never enable code paths relying on a new index solely because `CREATE INDEX` was accepted. On large collections, index builds consume Index Service resources and can affect write/query latency.

### 17.3. Verify Runtime SQL++ and Lazy Behavior

In staging:

1. Call `findById` or derived repository queries to load Orders.
2. Count SQL++ queries issued before accessing `customer`/`shipments`.
3. Access the getters and record new queries and latency.
4. Compare `IMMEDIATE` vs. `LAZY` under the same workload.
5. On a 50-Order page, run actual JSON serialization to catch unintended lazy fetches.
6. Run `EXPLAIN` and Query Profile on each emitted SQL++ query.
7. Test unmatched Customers, 0/1/many Shipments, other tenants, duplicates, and soft deletes.

### 17.4. Canary and Rollback

Adding `@N1qlJoin` to an entity returned by multiple endpoints can alter **data-loading behavior** across the entire API, not just one method. In production:

- Enable for a small cohort or a new read path first.
- Monitor Query/Index Service metrics, p95/p99, payload sizes, and queries per request.
- Keep the old DTO/lookup path ready for quick rollback.
- Retire old indexes only after auditing all related queries and batch jobs.

Never treat successful application startup as proof that join annotations behave properly on production data.

## 18. Common Troubleshooting Table

| Symptom | Likely Cause | Investigation Steps |
| --- | --- | --- |
| Association is always empty | Wrong JSON field in `on`, wrong `lks/rks` alias, data mismatch | Inspect raw JSON documents, actual SQL++, `NULL`/`MISSING` |
| Tenant B Customer appears on Tenant A Order | Omitted `tenantId` from join criteria | Add tenant condition, test authorization |
| Single Customer field matches multiple records | Non-unique business key | Enforce ID/uniqueness rules, reconcile data |
| Query is slow immediately when loading Order list | `IMMEDIATE` loads unnecessary associations | Switch to DTO or `LAZY`, count queries and profile |
| Slow during JSON serialization | Getters trigger N lazy fetches | Use DTOs, avoid exposing entities, control loading |
| `LAZY` still times out | N+1 or one association holds too many children | Paginate/batch queries, bound fan-out |
| `where` drops associations or parents unexpectedly | Different semantics from `on`, missing fields | Inspect generated SQL++, test outer joins |
| Spring Data omits fields or fails mapping | Mismatched projection, `_class`, aliases, or association types | Check mapping and framework version |
| Index exists yet plan ignores it | Wrong keyspace, index not online, non-selective join | Check `system:indexes`, `EXPLAIN`, Query Profile |
| Index hint breaks query after deployment | Index renamed or incompatible edition/strategy | Remove or update hints alongside migrations |
| Customer changes code, Order stops joining | Business key mutated on one side | Use stable IDs, migrations, or sync |
| Deleting Customer leaves code on Order | No automatic FK/cascade | Snapshot fallback, cleanup/retention |
| Newly added Shipment missing from list | GSI lagging behind mutation | Evaluate `REQUEST_PLUS` or KV by ID |
| `@Version` on Order does not prevent duplicate Customers | CAS only guards the document being written | Manage uniqueness and transactions separately |
| Reactive chain blocks unexpectedly | Calling lazy getters synchronously | Use explicit reactive queries, measure threads/I/O |

## 19. Hands-On Exercise: Declaring and Measuring Entity Joins

**Environment:** A Spring Data Couchbase version supporting `@N1qlJoin` and a Couchbase Server supporting ANSI JOIN, with authorized bucket/scope/collection access. Run DDL only in a lab or permitted environment.

### Exercise A — Linking Order to Customer

1. Create two Customer documents in two tenants both having `customerCode = "C-42"`, and one Order in Tenant A.
2. In `SalesOrder`, declare:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.customerCode = rks.customerCode"
)
private Customer customer;
```

3. Load the Order, read `customer`, and verify the Customer belongs to Tenant A.
4. Temporarily remove the tenant condition in the lab to demonstrate cross-tenant matching risk.
5. Delete the Tenant A Customer in the lab, inspect unmatched association behavior, and decide a fallback.

### Exercise B — Linking Order to Multiple Shipments

1. Create Order `ORD-1001` and two Shipments sharing the same tenant and `orderNumber`.
2. Declare:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber",
    fetchType = FetchType.LAZY
)
private List<Shipment> shipments;
```

3. Load the Order without calling the `shipments` getter; record the query count.
4. Call `getShipments()` a first time and a second time; record and compare query counts.
5. Create 50 Orders with 1–5 Shipments each, then access the list on every Order. Count actual queries/fetches and look for N+1 signs.
6. Scale to 1,000 Shipments on one Order and propose a paginated query API instead of loading the entire list.

### Exercise C — `on` vs. `where`

Add a `deleted` field to Shipment in the lab and use:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber",
    where = "rks.deleted = FALSE"
)
private List<Shipment> activeShipments;
```

Test an Order with three Shipments: one `deleted = FALSE`, one `TRUE`, and one missing the `deleted` field. Compare results, runtime SQL++, and `MISSING` handling. Compare with explicit SQL++ `LEFT JOIN` putting `rks.deleted = FALSE` in `ON` vs. `WHERE` to see the difference.

### Exercise D — Creating Indexes and Inspecting `EXPLAIN`

```sql
CREATE INDEX ix_lab_customers_tenant_code
ON `commerce`.`crm`.`customers`(
    `tenantId`, `customerCode`
);

CREATE INDEX ix_lab_shipments_tenant_order
ON `commerce`.`sales`.`shipments`(
    `tenantId`, `orderNumber`
);
```

Wait until indexes are ready, then check:

```sql
SELECT name, state, index_key, condition,
       bucket_id, scope_id, keyspace_id
FROM system:indexes
WHERE bucket_id = "commerce"
  AND (
      (scope_id = "crm" AND keyspace_id = "customers")
      OR
      (scope_id = "sales" AND keyspace_id = "shipments")
  );
```

Capture actual SQL++ issued when loading the relation and run `EXPLAIN`. Record indexes on each side, `spans`, `Fetch`, join operators, elapsed time, and row counts. Never assume the optimizer uses a new index merely because it is `online`.

### Exercise E — Comparing Three Loading Strategies

Implement three approaches for the same Order screen:

- **Approach 1:** `@N1qlJoin` with `IMMEDIATE`.
- **Approach 2:** `@N1qlJoin` with `LAZY`, loading only when the user opens details.
- **Approach 3:** Lightweight Order DTO using explicit queries/lookups when Customer or Shipment is needed.

Keep dataset, concurrency, and returned fields constant, and measure:

| Approach | Queries / Round Trips per Request | p95 Latency | Documents Fetched | Response Bytes | Notes |
| --- | --- | --- | --- | --- | --- |
| IMMEDIATE | Not measured | Not measured | Not measured | Not measured | Is association always needed? |
| LAZY, getter untouched | Not measured | Not measured | Not measured | Not measured | Lightweight list |
| LAZY, accessed across N Orders | Not measured | Not measured | Not measured | Not measured | N+1? |
| DTO + explicit query | Not measured | Not measured | Not measured | Not measured | Explicit projection/limit |

"Not measured" cells are placeholders for learners to fill after running experiments, **not measurements from an existing cluster**.

### Self-Check Questions

1. Which package does `@N1qlJoin` belong to, and on what Java element is it placed?
2. Why must `lks` and `rks` not be arbitrarily replaced with aliases from hand-written SQL++?
3. Why can `lks.customerCode = rks.customerCode` fail in a multi-tenant system?
4. How do `Customer customer` and `List<Shipment> shipments` represent two different cardinalities?
5. Does `@N1qlJoin` create foreign keys, unique constraints, or cascade deletes?
6. How does `fetchType = IMMEDIATE` differ from `LAZY`? Why can LAZY still trigger N+1?
7. Why can serializing an entire entity slow down an endpoint even when the base repository query is fast?
8. How can `on` and `where` behave differently when the parent must be preserved without a match?
9. Why does a Customer index on `(tenantId,customerCode)` not enforce uniqueness?
10. Which side do `index` and `rightIndex` target? When should you avoid forcing hints?
11. What edition and cost caveats apply to `hashside`?
12. Why should an Order with 50,000 Shipments not eagerly load `List<Shipment>` by default?
13. When a Customer changes its business code, what happens to relationships joined by `on` over that code?
14. What different problems do `@Version`/CAS, transactions, and scan consistency solve?
15. In reactive pipelines, why should a LAZY getter not be treated as a non-blocking `Flux`?
16. Name three things you must verify via runtime SQL++ and `EXPLAIN` before shipping a join annotation to production.

## 20. References and Version Verification

Core APIs are documented in the official Spring project documentation:

- [Spring Data Couchbase — ANSI Joins](https://docs.spring.io/spring-data/couchbase/reference/couchbase/ansijoins.html): `@N1qlJoin` configuration, `lks`/`rks` aliases, eager/lazy fetching, and index/hash/key hints.
- [Javadoc `N1qlJoin`](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/N1qlJoin.html): `on`, `where`, `fetchType`, `index`, `rightIndex`, `hashside`, `keys` elements and defaults.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): distinguishing KV operations by ID from SQL++ attribute queries and index requirements.

In real projects, consult the exact documentation version matching the Spring Data Couchbase version declared in your dependency management. Never copy examples from a newer version into an older codebase without verifying packages, annotation elements, scope/collection mapping, and generated query behavior.

## 21. Conclusion

`@N1qlJoin` lets you express **entity link conditions via ANSI JOIN** directly on fields in Spring Data Couchbase. `on` with `lks`/`rks` specifies which documents match; `where` adds filtering criteria; `fetchType` controls when the association loads; and index/hash/key hints assist tuning and diagnostics in supported configurations.

To apply it safely, ensure **business keys are accurate and tenant-scoped**, determine 1:1 vs. 1:N cardinality, handle missing and duplicate documents, avoid expecting automatic cascades or transactions, and measure real costs when loading multiple entities. For large related sets, explicit DTOs or paginated SQL++ queries are typically easier to control than loading full object graphs. Combining `EXPLAIN`, Query Profile, properly scoped collection indexes, CAS, TTL, and scan consistency keeps relationship declarations **semantically correct, performant, and sustainable in production**.
