# Missing, Expired, or Deleted Linked Data in Spring Data Couchbase

When an order contains `customerId`, that merely means the order **holds a reference value**. It does not guarantee the corresponding Customer still exists, is active, belongs to the same tenant, or is authorized for the caller to read. The Customer may never have been created, may have been deleted via KV, may have expired via TTL, may be soft-deleted, may have moved to another collection, or may temporarily be absent from a SQL++ query due to index lag. Treating all of those cases uniformly as "no relationship" and returning default data can hide both business bugs and security flaws.

The issue becomes sharper when using **Spring Data Couchbase**: repository `findById`, `@N1qlJoin`, `CouchbaseTemplate`, and SQL++ `JOIN`/`NEST` can hit the exact same invalid link yet **exhibit different symptoms**. `INNER JOIN` can drop the root order entirely; `LEFT JOIN` keeps the order while omitting Customer fields; `LAZY` may surface failures only when a serializer touches a getter; and a cache may serve stale Customer copies long after the source document was deleted.

This lesson belongs to the **Relationships and JOINs** chapter in the **SPRING_DATA_COUCHBASE** module. Its scope directly ties into building a Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, SQL++ queries, bucket/scope/collection design, TTL, CAS, transactions, indexes, and reactive API choices for correctness, performance, and operability. The goal is not merely avoiding exceptions, but designing **explicit contracts whenever linked data becomes unusable**.

Examples are grounded in SQL++ and modern Spring Data Couchbase patterns. Exact class/annotation names, unmatched association behavior, expiry APIs, and consistency options depend on your Spring Data, Java SDK, and Couchbase Server versions; always test against your target version stack.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **missing reference**, **non-existent document**, **expired TTL**, **hard delete**, **soft delete**, and **forbidden read**.
2. Explain why a query returning zero matches is **insufficient** to conclude whether data expired or was deleted.
3. Choose `INNER JOIN`, `LEFT JOIN`, `LEFT NEST`, KV lookups, or DTOs per API contract, properly handling `MISSING` and `NULL`.
4. Avoid dropping root documents accidentally by placing right-side filters in the `WHERE` clause of an outer join.
5. Design references with tenant boundaries, lifecycles, and fallbacks; separate historical snapshots from current-state copies.
6. Understand how TTL, mutations, soft deletes, CAS, and transactions affect independent documents.
7. Organize checkpointed, rate-limited, race-safe, and idempotent batch reconciliation for dangling references.
8. Test scenarios involving missing, freshly deleted, expired, unauthorized, and concurrently updated links, and monitor link error rates in production.

## 2. Scenario: Order Referencing Independent Customer and Shipments

Assume the `commerce` bucket has these keyspaces:

```text
commerce
├── crm
│   └── customers
└── sales
    ├── orders
    ├── shipments
    └── shipment_events
```

Order in `commerce.sales.orders`, document ID `order::TENANT-A::1001`:

```json
{
  "_class": "salesOrder",
  "tenantId": "TENANT-A",
  "orderNumber": "ORD-1001",
  "customerId": "customer::TENANT-A::42",
  "customerCode": "C-42",
  "customerNameAtPurchase": "Nguyen An",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "items": [
    {
      "sku": "SKU-42",
      "quantity": 2,
      "unitPriceAtPurchase": 350000
    }
  ]
}
```

Customer in `commerce.crm.customers`, document ID `customer::TENANT-A::42`:

```json
{
  "_class": "customer",
  "tenantId": "TENANT-A",
  "customerCode": "C-42",
  "displayName": "Nguyen An",
  "accountStatus": "ACTIVE",
  "deleted": false
}
```

Shipment in `commerce.sales.shipments`:

```json
{
  "_class": "shipment",
  "tenantId": "TENANT-A",
  "orderId": "order::TENANT-A::1001",
  "trackingNumber": "TRACK-7001",
  "state": "IN_TRANSIT"
}
```

A Shipment can point to an Order by document ID; an Order can hold a Customer ID. Both are links between **independent documents**; Couchbase enforces neither foreign-key constraints, `ON DELETE CASCADE`, nor automatic referential validation like a traditional RDBMS.

Meanwhile, `items` is an embedded array inside Order: it is read with the Order document. Even if an Item no longer has a live catalog Product, the `unitPriceAtPurchase` snapshot remains the authoritative invoice record. This marks a major divide between **values stored inside the aggregate** and **re-reading a mutable external entity**.

### 2.1. Four Business States to Distinguish

| State | Observable Signal | Correct Interpretation |
| --- | --- | --- |
| **Missing reference** | `customerId` is absent, `null`, or blank | Root side carries no usable reference key |
| **Dangling reference** | `customerId` exists yet lookup finds no Customer | Unresolvable link; cause may be uncreated, deleted, TTL, or bad ID |
| **Soft-deleted / inactive** | Customer exists yet `deleted=true` or status disallows use | Data exists physically yet is **no longer valid in business terms** |
| **Not visible / forbidden** | Query rejected or policy blocks returning Customer | Access control issue, not proof the document was deleted |

**Consequence:** Never collapse every repository/SDK exception into `Optional.empty()` or `Mono.empty()`. "Not found" must stay distinct from "timeout," "unauthorized," "query failure," and "cluster unavailable."

## 3. Why Does an Absent Result Not Explain the Cause?

A KV GET by ID can fail to find a document because:

1. The ID was never created.
2. The ID was written wrongly, followed an old format, or targets the wrong collection.
3. The document was hard-deleted.
4. The document reached its TTL expiration.
5. A concurrent write/delete ran out of order before the link was updated.

From an **ordinary lookup's** perspective, cases 1–4 all look like no readable document exists. Knowing historical cause requires **audit logs, retained events/tombstones, or explicit domain metadata**. Never infer "it expired" merely because data is missing and TTL was configured.

Additionally, index-backed SQL++ queries may miss recent writes while GSIs update asynchronously. That is a **freshness difference** vs. KV reads by ID, not proof the document was actually deleted.

### 3.1. Classifying States in the Application Layer

A useful internal model:

```text
ReferenceResolution
  ├─ RESOLVED          (valid document, right tenant, authorized)
  ├─ NOT_REFERENCED    (parent lacks an ID)
  ├─ NOT_FOUND         (lookup completed, document not found)
  ├─ INACTIVE          (document exists but invalid in domain)
  ├─ FORBIDDEN         (policy forbids reading)
  └─ UNAVAILABLE       (timeout/network/query/cluster error)
```

You do not have to expose every internal state over REST. The purpose is **not conflating distinct internal conditions**. Without audit evidence, `NOT_FOUND` must never be relabeled `EXPIRED` or `DELETED`.

## 4. Couchbase TTL: Expiration Time and Disappearance on Read

### 4.1. TTL Is a Document-Lifecycle Property

Couchbase supports document expiration through bucket/collection policies and per-write expiry options in supported versions. Upon expiration, a document stops being readable through normal APIs, even if physical compaction or internal metadata cleanup happens later.

Consider a Customer with a short TTL alongside an Order retained for years:

```text
09:00  Customer written with 30-minute TTL
09:05  Order references customerId
09:30  Customer expires
09:31  Order still exists; Customer lookup no longer matches
```

No default rule clears `order.customerId` when the Customer expires. The application must choose between "keep dead reference," "use snapshot," "clear reference," or "keep policy-governed tombstone."

### 4.2. Logical Expiration vs. Physical Cleanup

Never assume "the document still shows up in a storage metric, so it must be readable." Compaction cycles and index updates operate asynchronously; physical/index remnants never substitute for a valid lookup.

When debugging, compare:

- Exact ID and keyspace being queried.
- Expiry metadata, if API/version/permissions permit inspection.
- KV GET at observation time.
- SQL++ query and scan consistency when reading via indexes.
- Mutation/delete audit logs if maintained.

Once expired, never rely on "not yet physically purged" to serve data.

### 4.3. SDK Example Writing a Temporary Customer

Java SDK 3.x example, for lab use only:

```java
import java.time.Duration;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

Collection customers = cluster.bucket("commerce")
    .scope("crm")
    .collection("customers");

JsonObject body = JsonObject.create()
    .put("_class", "customer")
    .put("tenantId", "TENANT-A")
    .put("customerCode", "C-TEMP")
    .put("displayName", "Temporary customer");

customers.insert(
    "customer::TENANT-A::TEMP",
    body,
    insertOptions().expiry(Duration.ofMinutes(5))
);
```

`cluster` is assumed to be an initialized SDK bean with write permissions. Effective expiration honors bucket/collection max TTL, expiry settings, and SDK/Server versions; this snippet is **not appropriate for historical Customers**.

### 4.4. Mutations Can Affect Expiry

When a document undergoes `replace`, `upsert`, or other updates, **never assume TTL is preserved automatically**. The Java SDK provides preserve-expiry options in supporting versions, yet behavior depends on operation and configuration. When business rules demand exact retention:

1. Define a single authority setting expiry: application, collection, or policy.
2. Test insert, replace, update, retries, and migrations.
3. Prevent accidental lifetime extension or resetting expiry to default.
4. Never give short TTLs to entities that Orders must resolve for years without snapshot/tombstone alternatives.
5. Measure lag between expiration and updates to the query/index paths your app relies on.

## 5. Hard Delete, Soft Delete, and Tombstones

### 5.1. Hard Delete: Document No Longer Exists to Join

After a successful KV remove/delete via supported APIs, Customer is no longer readable. Order still holds `customerId`.

```text
Order.customerId = "customer::TENANT-A::42"
                     |
                     v
           KV GET Customer -> NOT_FOUND
```

Under personal-data erasure mandates, hard deletes may need coordination across caches, snapshots, read models, logs, and backup/retention policies. Never retain PII under the guise of "fallback" when unauthorized.

### 5.2. Soft Delete: Document Can Still Be Returned

A Customer marked:

```json
{
  "tenantId": "TENANT-A",
  "customerCode": "C-42",
  "displayName": "Nguyen An",
  "deleted": true,
  "deletedAt": "2026-11-24T12:00:00Z"
}
```

is still retrievable by ID or field because the JSON remains in the collection. If the API must hide soft-deleted profiles, **queries and services must enforce the filter**. Checking "KV GET succeeded" alone does not prove the Customer is still valid.

### 5.3. Business Tombstones Differ from Engine-Deleted Documents

Applications may write a dedicated **deletion status record**, e.g.:

```json
{
  "_class": "customerDeletionRecord",
  "customerId": "customer::TENANT-A::42",
  "tenantId": "TENANT-A",
  "deletedAt": "2026-11-24T12:00:00Z",
  "reasonCode": "RETENTION_POLICY"
}
```

This record supports compliance audits and reconciliation; it is **not** a storage-engine tombstone and need not store original PII. If proving "deleted" is required, specify which record is authoritative, how long it is retained, and who may view it.

### 5.4. Strategy Selection Table

| Strategy | When Appropriate | Trade-Offs |
| --- | --- | --- |
| Hard delete | Real data removal per policy, no source profile kept | Dangling references, cache/snapshot cleanup |
| Soft delete | Need technical history or controlled recovery | Must filter every read path, govern PII |
| Minimal business tombstone | Need lifecycle reconciliation without full Customer | Extra records and retention rules |
| Anonymization | Keep stats/history while stripping identifiers | Not automatically sufficient for every law; test re-identification risk |

Never use soft delete to evade data-erasure mandates. Conversely, do not blindly hard-delete an entity depended upon by live transactions if the business needs audit trails or history.

## 6. `INNER JOIN` When the Linked Side Does Not Exist

Fetching Orders with Customer by document ID:

```sql
SELECT META(o).id AS orderId,
       o.orderNumber,
       c.displayName AS customerName
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A";
```

Here `JOIN` is an inner lookup join: when no Customer matches `o.customerId`, the Order **drops out of the result**.

This may fit a report asking for "only Orders with existing Customers," yet is usually **wrong** for a list of all paid transactions. A valid Order should not vanish from revenue reports simply because its Customer expired via TTL.

### 6.1. Failure Pattern: A "20 Orders" Page Suddenly Loses Transactions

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

If some Customers expired, this page no longer guarantees **the 20 newest Orders**. Beyond missing Customers, trailing `LIMIT` operates on join output—not an automatic "page of 20 base Orders before enrichment."

When the requirement is "20 newest Orders, Customer optional," paginate at the **parent level** with an outer join or an explicit two-step query.

### 6.2. Establish Semantic Correctness Before Optimizing

Never add indexes to "reduce missing Orders" when the real cause is an **inner join dropping unmatched rows**. Indexes speed up data access; they do not resurrect deleted Customers or rewrite data policies.

## 7. `LEFT JOIN`: Preserving Orders While Properly Handling Missing Data

### 7.1. Lookup Left Join by Document ID

```sql
SELECT META(o).id AS orderId,
       o.orderNumber,
       o.customerId,
       o.customerNameAtPurchase,
       c.displayName AS currentCustomerName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

`LEFT JOIN` preserves the Order even without a Customer match. When `c` is missing, projecting `c.displayName` evaluates to `MISSING` and **is omitted from the result JSON object**, unlike an explicit `null` field. Java DTOs must handle both.

### 7.2. Falling Back to Snapshots

If policy permits using the name captured at purchase time:

```sql
SELECT META(o).id AS orderId,
       IFMISSINGORNULL(
           c.displayName,
           o.customerNameAtPurchase,
           "Customer profile unavailable"
       ) AS customerName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A";
```

`IFMISSINGORNULL` illustrates fallback when fields are missing or `NULL`. **Never use snapshots containing PII** if retention or consent forbids it; when identifiers must be erased, use anonymization or neutral policy messages.

### 7.3. Fallbacks Do Not Identify the Cause of Absence

Returning `customerName = "Customer profile unavailable"` is strictly a **display policy**. Never deduce from it whether the Customer was "deleted" or "expired." Distinguishing causes requires reliable audit or lifecycle events.

### 7.4. `LEFT JOIN` Does Not Automatically Enforce Tenant Isolation

In an `ON KEYS` lookup, if `o.customerId` points to a Tenant B document, the Query Service can still resolve that ID if its credentials permit. Only project names after checking tenant match and authorization.

An extra defensive projection:

```sql
SELECT META(o).id AS orderId,
       CASE
         WHEN c.tenantId = o.tenantId
              AND c.deleted = FALSE
         THEN c.displayName
         ELSE NULL
       END AS allowedCustomerName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = $tenantId;
```

This is **data-level projection filtering**, not a replacement for RBAC or policy services; `deleted` must also be normalized in the schema. If the caller lacks Couchbase read permissions on the Customer collection, the query may **fail on authorization** rather than returning rows with `NULL`.

## 8. ANSI `LEFT JOIN` and the `ON`/`WHERE` Trap with Soft Deletes

Suppose Order only holds `customerCode`, and Customers can be soft-deleted.

**Keep Order; match only active Customers:**

```sql
SELECT META(o).id AS orderId,
       o.customerCode,
       c.displayName AS activeCustomerName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON o.tenantId = c.tenantId
 AND o.customerCode = c.customerCode
 AND c.deleted = FALSE
WHERE o.tenantId = "TENANT-A";
```

Placing `c.deleted = FALSE` in `ON` defines valid matches. Orders without a Customer, or whose Customer is soft-deleted, still survive on the left side.

**Query with different semantics:**

```sql
SELECT META(o).id AS orderId,
       c.displayName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON o.tenantId = c.tenantId
 AND o.customerCode = c.customerCode
WHERE o.tenantId = "TENANT-A"
  AND c.deleted = FALSE;
```

When `c` does not exist, `c.deleted = FALSE` in `WHERE` fails and **filters out the Order**. Simply writing `LEFT JOIN` is not enough to preserve parents if right-side predicates sit in the wrong clause.

### 8.1. Missing `deleted` Field in Legacy Data

`c.deleted = FALSE` **does not necessarily match** Customers that never had a `deleted` field set. If the convention is "missing `deleted` means active," normalize the data or use SQL++-compatible fallback predicates and check index compatibility.

Never blindly treat every `MISSING` as active if legacy records may be untrustworthy. Decisions must align with domain and security rules.

### 8.2. Partial Indexes for Non-Deleted Customers

Candidate:

```sql
CREATE INDEX ix_customers_active_tenant_code
ON `commerce`.`crm`.`customers`(
    `tenantId`,
    `customerCode`
)
WHERE `deleted` = FALSE;
```

This index includes only Customers where `deleted = FALSE`. It helps queries targeting active Customers when predicates match, yet **is incomplete for queries also needing soft-deleted Customers**. Whether the optimizer uses a partial index inside an outer join depends on query structure and server version; check `EXPLAIN`.

Never treat an index as a unique constraint; two active Customers sharing tenant/code will still produce duplicate matches.

## 9. `NEST`, `UNNEST`, and Empty Arrays: Not Proof of Deleted Documents

### 9.1. `NEST` Gathers Related Documents into an Array

Suppose a Wishlist holds `productIds`:

```json
{
  "tenantId": "TENANT-A",
  "productIds": [
    "product::SKU-42",
    "product::SKU-18"
  ]
}
```

Query across the catalog collections:

```sql
SELECT META(w).id AS wishlistId,
       p AS products
FROM `commerce`.`catalog`.`wishlists` AS w
LEFT NEST `commerce`.`catalog`.`products` AS p
  ON KEYS w.productIds
WHERE w.tenantId = "TENANT-A";
```

`LEFT NEST` preserves the Wishlist even with zero matching Products and outputs matched Products as an array. If a referenced Product ID no longer exists, the output array does not synthesize a placeholder object for it.

Consequences:

- You cannot rely on `products.length` to tell how many `productIds` are **still valid** if duplicates or dead references exist.
- Never assume `products` order matches `productIds` order.
- To display every wishlist slot including deleted items, retain the source ID list and explicitly mark missing items "unavailable."

### 9.2. `UNNEST` Expands Embedded Data Without Looking Up Products

When Order embeds `items`:

```sql
SELECT META(o).id AS orderId, i.sku, i.quantity
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.items AS i
WHERE o.tenantId = "TENANT-A";
```

`UNNEST` expands items stored inside **the Order itself**. It does not query the catalog's Products collection; deleting a Product **does not** cause item snapshots to vanish.

Conversely, if `items` is `[]` or missing, inner `UNNEST` drops the Order due to array cardinality. To preserve Orders with no items:

```sql
SELECT META(o).id AS orderId, i.sku
FROM `commerce`.`sales`.`orders` AS o
LEFT UNNEST o.items AS i
WHERE o.tenantId = "TENANT-A";
```

**An empty array inside an existing document** is completely different from **a referenced document having been deleted**. Test both cases separately.

## 10. Designing Reference Contracts: Required, Optional, Historical

Not every reference must live forever. Explicitly classify **the role** of each link:

| Relationship | Meaning | When Target Is Gone |
| --- | --- | --- |
| Order → Live Customer | Enrich current CRM name/status | Return `null`/snapshot fallback, keep Order |
| Order → Product snapshot | Price/name **at purchase time** | Keep snapshot independent of live catalog |
| Shipment → Order | Link to source transaction | Usually a domain invariant needing reconciliation if lost |
| Session → User | Short-lived permission link | Must usually deny access if User is invalid |
| Wishlist → Product | Optional item of interest | Show unavailable or prune reference per policy |
| Audit event → Aggregate ID | Historical evidence | Retain anonymized ID per retention rules |

### 10.1. Required Does Not Imply an Automatic Foreign Key

Marking `orderId` required in Java bean validation checks only **that the field has a value**, not that the target Order document exists.

If domain rules forbid creating a Shipment unless the Order exists, the service must verify the Order and handle delete/write races via transactions or state controls. Pre-insert checks alone still suffer races if the Order is deleted right after validation.

### 10.2. Optional References Need an Explicit DTO Contract

Example:

```json
{
  "orderId": "order::TENANT-A::1001",
  "orderNumber": "ORD-1001",
  "customer": null,
  "customerDisplayName": "Customer profile unavailable",
  "customerResolution": "NOT_FOUND"
}
```

`customerResolution` illustrates an internal or policy-approved API contract field. Never leak sensitive Customer status details to unauthorized callers.

### 10.3. Historical Snapshots Must Define Clear Invariants

`customerNameAtPurchase` and `unitPriceAtPurchase` are locked-in facts. They may need to survive Customer/Product deletion as long as retention rules permit.

Never JOIN `Product.currentPrice` to reconstruct old invoices. If historical details must be erased or anonymized, apply dedicated archive/retention rules rather than assuming "snapshots live forever."

## 11. Spring Data Entity Mapping: Reference IDs Are Not Self-Validating

Example entity:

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
    private String customerNameAtPurchase;
    private String orderNumber;
    private String status;
    private Instant createdAt;
    private List<OrderItem> items;

    // Constructors, getters, and setters omitted.
}
```

`@Id` identifies the Order document. `@Version` enables optimistic locking as supported by your Spring Data Couchbase version. `customerId` is an ordinary JSON string with no automatic foreign-key validation or cascades on `repository.save(order)`.

Customer entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@TypeAlias("customer")
@Scope("crm")
@Collection("customers")
public class Customer {
    @Id private String id;
    private String tenantId;
    private String customerCode;
    private String displayName;
    private boolean deleted;

    // Constructors, getters, and setters omitted.
}
```

The `commerce` bucket must be configured in runtime operations. `@Scope("crm")` and `@Collection("customers")` do not automatically guarantee matching permissions or TTL alignment with Orders.

### 11.1. Repository `findById` and `Optional.empty()`

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {
}
```

`customerRepository.findById(id)` returns `Optional.empty()` when the entity is absent per supported semantics. However, on timeouts, auth errors, mapping errors, or KV Service outages, never swallow every exception and turn it into `Optional.empty()`.

**Principle:** A lookup with no matching record is a handleable data state; an infrastructure failure must flow through error, retry, and observability paths.

## 12. KV Lookups and Handling `NOT_FOUND` at the Right Layer

Java SDK 3.x example catching only the missing-document exception:

```java
import java.util.Optional;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public final class CustomerLookup {
    private final Collection customers;

    public CustomerLookup(Collection customers) {
        this.customers = customers;
    }

    public Optional<JsonObject> findVisibleCustomer(
        String customerId, String expectedTenant
    ) {
        if (customerId == null || customerId.isBlank()) {
            return Optional.empty();
        }

        try {
            JsonObject body =
                customers.get(customerId).contentAsObject();

            if (!expectedTenant.equals(
                    body.getString("tenantId"))) {
                // Permission/data-boundary violation.
                throw new SecurityException(
                    "Customer not available for tenant"
                );
            }

            if (Boolean.TRUE.equals(
                    body.getBoolean("deleted"))) {
                return Optional.empty();
            }

            return Optional.of(body);
        } catch (DocumentNotFoundException notFound) {
            return Optional.empty();
        }
    }
}
```

This assumes `customers` is a Collection pointing to the right bucket/scope and `expectedTenant` comes from a trusted context. Notice:

- **Only** `DocumentNotFoundException` maps to not found.
- `SecurityException` stays distinct from missing data so policy/service layers handle it properly.
- Timeouts, SDK auth errors, network errors, and other exceptions are **not** swallowed.
- Never infer from `Optional.empty()` that the Customer expired or was hard-deleted.
- Production code may return a resolution enum instead of `Optional` to distinguish `NOT_REFERENCED` from `INACTIVE`.

If Customer holds PII, never return the raw `JsonObject` from an API; project into a DTO containing only authorized fields.

### 12.1. Permission Errors Are Not "Missing Customer"

Couchbase RBAC rejects a query/GET when the app identity lacks collection permissions—that is not proof the Customer does not exist. Meanwhile, app-level authorization may block viewing a Customer even when the service account can read the collection. Keep both layers separate.

### 12.2. Avoid Infinite Retries on Truly Missing Data

For confirmed `NOT_FOUND`, blind retries will not materialize a Customer. Bounded retries may help when the domain expects brief propagation lag or valid creation races within SLAs; for hard deletes or TTL, use fallbacks or reconciliation.

Never retry permission errors. For timeouts or transient failures, apply backoff, deadlines, and concurrency caps to avoid amplifying load.

## 13. `@N1qlJoin` and Missing Links in Java Mapping

In supporting Spring Data Couchbase versions, the annotation:

```java
import org.springframework.data.couchbase.core.query.FetchType;
import org.springframework.data.couchbase.core.query.N1qlJoin;

@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.customerCode = rks.customerCode",
    fetchType = FetchType.LAZY
)
private Customer customer;
```

declares an association using `lks` and `rks`. However:

1. `@N1qlJoin` guarantees neither Customer existence nor foreign keys.
2. A single `Customer customer` field does not prove only one document matches; duplicate business keys must be handled.
3. With `IMMEDIATE`, related entities may load alongside the parent; with `LAZY`, failures may surface only when getters are accessed.
4. Behavior on zero matches (`null`, empty collections, mapping/proxies) **must be tested on your version and access path**; never assume every mapping returns identical shapes.
5. `where` on the annotation cannot be treated as blindly equivalent to `on` in an outer join; inspect generated SQL++.

### 13.1. Lazy Loading Can Mask Broken References

```java
SalesOrder order = repository.findById(orderId).orElseThrow();

// Customer may not be loaded yet if the association is LAZY.
String status = order.getStatus();

// This may be when the association is actually accessed.
Customer customer = order.getCustomer();
```

Never conclude "reading the Order succeeded = all links are valid." A DTO mapper, serializer, or logger calling getters can trigger deferred resolution.

### 13.2. Never Let "Not Found" Hide Behind an Empty List

For `List<Shipment> shipments`, an empty list has two possible meanings:

- Valid Order with **zero Shipments created yet**.
- Previously linked Shipments were deleted, expired via TTL, or filtered out by the query.

If the domain must distinguish "never shipped" from "shipping records purged," track explicit events, audits, or Order states rather than relying on association list length.

## 14. Reactive Repositories: Empty Signals vs. Failure Signals

Reactive APIs represent absence via `Mono.empty()`/`Flux.empty()`, yet exceptions must never all collapse into empty:

```java
import java.util.Optional;
import reactor.core.publisher.Mono;

public Mono<Optional<Customer>> lookupCustomer(
    ReactiveCustomerRepository repository,
    String customerId
) {
    return repository.findById(customerId)
        .map(customer -> Optional.of(customer))
        .defaultIfEmpty(Optional.<Customer>empty());
}
```

`ReactiveCustomerRepository` is the app's reactive repository. Here **empty completion** maps to an empty `Optional`, while **error signals** still propagate.

By contrast, this pattern:

```java
// Never swallow all infrastructure errors as "Customer does not exist".
return repository.findById(customerId)
    .onErrorResume(error -> Mono.empty());
```

disguises timeouts, RBAC denials, and mapping bugs as missing data. If reactive fallbacks are required, catch only classified exceptions and record telemetry without erasing error signals.

### 14.1. Missing Relations and N+1

Reading 50 Orders and calling `findById` for each Customer emits 50 KV GETs, including GETs for dead IDs. Reactive `flatMap` schedules concurrency without removing N+1 or negative caching needs.

To cut redundant calls:

- Deduplicate Customer IDs per **page/request scope**.
- Skip GETs for blank IDs.
- Use batch/lookup JOINs or read models where fitting.
- Bound concurrency to avoid overwhelming the KV Service.
- Never cache `NOT_FOUND` forever: Customers may be created later or permissions may change.

## 15. API Contracts: 404, 410, 403, 409, or 200?

HTTP responses depend on **the primary requested resource** and business policy:

| Scenario | Usually Appropriate | Avoid |
| --- | --- | --- |
| `GET /orders/{id}` when Order is missing | `404 Not Found`, or existence masking per policy | Returning fake `200` just because Customer exists |
| Order exists, optional Customer missing | `200` with Customer `null`/fallback | Turning valid Order into `404` by default |
| Customer has trusted tombstone and API defines "deleted" | Potentially `410 Gone` | Returning `410` solely from KV `NOT_FOUND` |
| Caller lacks permission to view Customer | `403` or `404` per anti-enumeration policy | Returning sensitive names/IDs just because JOIN matched |
| Shipment requires Order yet reference is broken | `409 Conflict` / internal data error / reconciliation | Fabricating fake Orders to pass validation |
| KV/Query Service timeout or outage | Appropriate infrastructure error with bounded retries | Returning `null` with `200 OK` as if normal |

These are **API design guidelines**, not universal mandates. Keep contracts consistent across endpoints and avoid leaking existence of unauthorized resources.

### 15.1. Distinguish "Not Requested" from "Not Found"

In GraphQL or projection-based DTOs, Customer fields may be absent because the client **never requested them**. Never interpret `customer = null` in a partial projection as "Customer was deleted"; distinguish **not fetched** from **fetched and unmatched** when it matters.

### 15.2. Display States Must Not Mislead Users

"Customer deleted" is a historical assertion. When only a lookup miss occurred, "Customer details unavailable" is far more accurate. Backends with audit logs can show finer status to authorized staff.

## 16. Consistency: KV, GSI, and Multiple Read Timestamps

### 16.1. KV GET by ID vs. Index-Backed SQL++

`customerRepository.findById(customerId)` uses KV. Query:

```sql
SELECT META(c).id AS customerId
FROM `commerce`.`crm`.`customers` AS c
WHERE c.tenantId = "TENANT-A"
  AND c.customerCode = "C-42";
```

typically needs a Global Secondary Index on `(tenantId, customerCode)`. GSIs update asynchronously from KV mutations, so attribute-based SQL++ has different freshness characteristics than KV.

### 16.2. `NOT_BOUNDED` vs. `REQUEST_PLUS`

| Scan Consistency | Meaning | Trade-Off |
| --- | --- | --- |
| `NOT_BOUNDED` | Does not wait for GSIs to catch up at query time | May temporarily miss recent mutations |
| `REQUEST_PLUS` | Waits for indexes to catch up before querying | Can raise latency; creates no business transaction |

If a Customer was just created and immediately queried by `customerCode`, zero results under `NOT_BOUNDED` **do not prove the Customer is missing**. Separate index lag from truly missing data.

### 16.3. Reads at Different Timestamps Are Not Atomic Snapshots

```text
t0: Query fetches Order and customerId
t1: Customer is deleted
t2: KV GET by customerId -> NOT_FOUND
```

These two reads **do not guarantee** a shared business snapshot. When financial reconciliation requires point-in-time snapshots, store historical records or use transactions/state models; `REQUEST_PLUS` does not turn two separate reads into a transaction.

### 16.4. Consistency Does Not Fix Authorization Errors

An RBAC-denied query is not "fixed" by raising scan consistency. A cross-tenant Customer does not become valid under `REQUEST_PLUS`.

## 17. CAS and Transactions: References Can Break Between Check and Write

### 17.1. Race: Validate Then Create Shipment

```text
T1: Service A reads Order, sees it exists
T2: Service B deletes Order
T3: Service A writes Shipment pointing to the deleted Order
```

Validating existence before inserting **does not guarantee** the link remains valid at T3—a classic *time-of-check to time-of-use* race.

### 17.2. `@Version`/CAS Does Not Create Foreign Keys

CAS detects whether a document changed since it was read. Yet:

- CAS on Shipment does not protect Order.
- CAS on Order does not prove Customer still exists.
- A CAS-checked update does not validate reference IDs embedded in JSON.

When multiple documents must mutate atomically, use supported Couchbase/SDK transactions or idempotent sagas/state machines with compensation.

### 17.3. Write Ordering Reduces Risk Without Replacing Transactions

An Order and Shipment creation flow:

1. Create Order with deterministic ID / idempotency key.
2. Create Shipment only when Order is in an eligible state.
3. If the business requires atomic co-existence, use supported transactions or unified write mechanisms.
4. If eventual consistency is acceptable, record `PENDING` state with a reconciliation job.
5. Publish Order as "ready to ship" only once required steps complete.

Stop blaming Couchbase for every dangling reference: most trace back to **multi-document lifecycle design** and partial-failure handling.

### 17.4. Concurrent Deletion Requires Policy

When deleting a Customer while Orders may be in flight, policies include:

- Reject deletion while required links remain (*restrict*).
- Keep child while clearing/marking references (*detach*).
- Checkpointed saga deletion/marking (*controlled cascade*).
- Keep anonymized history/snapshots (*archive*).

None of these happen automatically from `@N1qlJoin` or a `customerId` field.

## 18. Choosing a Link Lifecycle: RESTRICT, DETACH, CASCADE, ARCHIVE

| Policy | Idea | Caution |
| --- | --- | --- |
| **RESTRICT** | Block parent delete if required children exist | Pre-delete checks race; need transactions/state locks |
| **DETACH** | Keep child, clear reference or mark unavailable | Preserve audit/history value |
| **CASCADE** | Controlled delete/mark of children with parent | Avoid deleting records with independent retention |
| **ARCHIVE / SNAPSHOT** | Retain necessary history, drop live link | PII, TTL, permissions, retention rules |

### 18.1. Example: Deleting a Customer After an Order Is Paid

If invoices must survive while CRM profiles are purged:

- Do not hard-delete the Order just because Customer is gone.
- Keep `customerId` if policy allows anonymous link audits, or clear/anonymize it when required.
- Use protected historical snapshots or a neutral display label.
- Purge PII copies in caches, read models, and retention-scoped stores.
- Avoid joining live Customer at invoice-render time as the sole source of historical data.

### 18.2. Multi-Hop References

If Shipment points to Order and Order points to Customer, deleting Customer does not imply deleting Shipment. Identify **which entity is the aggregate root** and which records stay intact for independent compliance obligations.

Design **around lifecycles**, not around wishing for a convenient default cascade chain.

## 19. Detecting Dangling References with SQL++

### 19.1. Query Finding Orders with `customerId` Whose Customer Is Missing

```sql
SELECT META(o).id AS orderId,
       o.tenantId,
       o.customerId,
       o.createdAt
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = $tenantId
  AND o.customerId IS NOT MISSING
  AND o.customerId IS NOT NULL
  AND META(c).id IS MISSING
ORDER BY o.createdAt DESC
LIMIT 100;
```

Meaning: finds Orders carrying a reference ID that **has no matching Customer via key lookup at query time**. This query **cannot tell** whether the Customer was never created, hard-deleted, or expired. Missing results must also be checked against tenant/permission rules and data freshness.

### 19.2. Distinguish "No ID" from "Dead ID"

```sql
-- Orders with missing or null customerId.
SELECT META(o).id AS orderId
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND (
       o.customerId IS MISSING
       OR o.customerId IS NULL
  );
```

Do not lump **missing fields** into **dangling reference** counts. They need different remediation: backfilling required fields vs. reconciling target lifecycles.

### 19.3. Query Detecting Soft Deletes

```sql
SELECT META(o).id AS orderId,
       o.customerId,
       c.deleted,
       c.deletedAt
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = $tenantId
  AND c.deleted = TRUE
LIMIT 100;
```

Unlike an anti-join, this locates Customers that **still exist** while marked soft-deleted. Never expose these fields on public APIs unless policy allows.

### 19.4. Finding Cross-Tenant References

```sql
SELECT META(o).id AS orderId,
       o.tenantId AS orderTenant,
       o.customerId,
       c.tenantId AS customerTenant
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = $tenantId
  AND (
       c.tenantId IS MISSING
       OR c.tenantId IS NULL
       OR c.tenantId != o.tenantId
  )
LIMIT 100;
```

This audit query may inspect multi-tenant records and must run inside an **authorized job in a controlled environment with PII-scrubbed logs**, never as a general user endpoint.

### 19.5. Never Run Unbounded Anti-Joins Across All of Production

Scanning millions of Orders requires targeted indexes/ranges, stable pagination or checkpointed cursors, rate limits, and Query/Index Service monitoring. `LIMIT 100` **does not mean** the engine scans few index entries: inspect `EXPLAIN` to verify scan paths and `ORDER BY`/filter pushdown.

## 20. Indexes for Detecting and Handling Absent Linked Data

### 20.1. Index for Scanned Orders

Candidate if the job iterates by tenant and timestamp:

```sql
CREATE INDEX ix_orders_tenant_created
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `createdAt` DESC
);
```

This bounds Order scans appropriately. It does not always need `customerId`; the Query Service can `Fetch` Order documents depending on projection and plan.

### 20.2. Document-ID Lookup on Customers

With `LEFT JOIN customers c ON KEYS o.customerId`, Customers are resolved by document ID. Never create a `(tenantId, customerCode)` GSI just to support **lookups by Customer ID**.

If an audit job instead looks up Customers by `customerCode`, it may need an index on `commerce.crm.customers` over `tenantId/customerCode`. **Different read patterns require different indexes**.

### 20.3. Soft Deletes and Partial Indexes

An index containing only Customers with `deleted = FALSE` helps active-only queries. It does not help an audit job searching for **`deleted = TRUE` Customers**. Never force a partial index that hides records an audit needs to see.

### 20.4. `EXPLAIN` and `system:indexes`

```sql
EXPLAIN
SELECT META(o).id AS orderId, o.customerId
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = $tenantId
  AND o.customerId IS NOT MISSING
  AND META(c).id IS MISSING
LIMIT 100;
```

Check the catalog:

```sql
SELECT name, state, index_key, condition,
       bucket_id, scope_id, keyspace_id
FROM system:indexes
WHERE bucket_id = "commerce"
  AND (
       (scope_id = "sales" AND keyspace_id = "orders")
    OR (scope_id = "crm" AND keyspace_id = "customers")
  );
```

Confirm exact keyspaces, `online` state, `spans`, and `Fetch` counts in Query Profile. A solid index reduces audit query cost, yet never eliminates the need to **double-check and repair safely** before mutating data.

## 21. Reconciliation: Fixing Broken Links Without Creating New Bugs

A cleanup job for dangling references can cause worse damage than the original bug if it blindly deletes every Order "missing its Customer." Design a controlled workflow:

```mermaid
flowchart TD
    A["Scan by tenant + checkpoint"] --> B["Detect suspect reference"]
    B --> C["KV recheck target ID / policy / permissions"]
    C --> D{"Actually invalid?"}
    D -->|"No / transient error"| E["Keep as-is, bounded retry"]
    D -->|"Yes"| F{"Business policy"}
    F -->|"Keep history"| G["Mark unavailable / valid snapshot"]
    F -->|"Detach allowed"| H["CAS update parent / clear reference"]
    F -->|"Needs investigation"| I["Write to manual reconciliation queue"]
    G --> J["Audit + metrics"]
    H --> J
    I --> J
```

### 21.1. Step-by-Step Workflow

1. **Detect** per tenant/collection/window using bounded queries and checkpoints.
2. **Classify:** missing ID, dead ID, soft-deleted, wrong tenant, or query/permission failure.
3. **Recheck** via KV or authoritative sources; never treat a stale SQL++ result as proof to wipe a link.
4. **Apply policy:** detach, preserve snapshot, block action, or enqueue for review.
5. **Write safely** with CAS/transactions where needed; on conflict, re-read and re-evaluate policy.
6. **Persist idempotency/checkpoints** so reruns do not introduce bad mutations.
7. **Monitor** case counts, success rates, retries, errors, and backlog depth.

### 21.2. Avoiding the "Customer Just Recreated" Race

Suppose a scan sees no Customer, yet another job restores that Customer moments later. If the reconciler clears `customerId` after the Customer already exists, it breaks a valid link.

Therefore:

- Recheck right before mutating.
- Use CAS/`@Version` conditions on Order.
- Enforce clear ID-recreation policies; never reuse historical IDs arbitrarily if doing so alters link meaning.
- Resolve conflicts by re-reading, never blind overwrites.
- For strict multi-document invariants, use transactions or state machines instead of disconnected rechecks.

### 21.3. Never Over-Privilege an Automated Cleanup Job

A reconciliation job may read Orders/Customers across tenants without needing permission to mass-delete records or rewrite PII. Separate read, write, and deployment privileges; scope by tenant, support dry-runs, enforce quotas, and log audit trails.

## 22. Production Monitoring: Missing Rate Is a Signal, Not a Diagnosis

Useful metrics:

| Suggested Metric | Interpretation |
| --- | --- |
| `reference.resolve.attempts` | Total link resolution attempts |
| `reference.resolve.not_found` | Target document absent on chosen lookup path |
| `reference.resolve.inactive` | Document exists yet soft-deleted/inactive |
| `reference.resolve.forbidden` | Access denied |
| `reference.resolve.unavailable` | Infrastructure error/timeout; **never** fold into not found |
| `reference.orphan_candidates` | Suspect cases flagged by scan jobs |
| `reference.repair.success` | Cases resolved cleanly |
| `reference.repair.conflict` | CAS/transaction conflicts triggering re-reads |
| `query.index_lag` | GSI freshness signal where tooling supports it |
| `api.fallback.rate` | Share of responses using snapshots/messages instead of live Customer |

Never put raw `customerId` or `orderId` into metric labels; cardinality explodes and PII may leak. Group by relationship type, endpoint, anonymized/bucketed tenant, and error class per observability policy.

### 22.1. A Spike in Missing Links Has Many Possible Causes

Suppose `reference.resolve.not_found` spikes after a deploy:

- A new writer writes malformed document IDs.
- Customer TTL policy changed.
- A collection migration ran without backfilling Orders.
- Queries hit an old scope or lagging indexes.
- A hard-delete job ran with overly broad filters.

Never jump to "Couchbase lost data" before checking KV vs. SQL++ paths, scopes/collections, TTLs, permissions, and writer logs.

### 22.2. Rate- and Threshold-Based Alerts

Track missing rates per relationship type against baselines. A "deleted wishlist item" rate is far more normal than a "shipment missing its Order"; tune thresholds by **business risk**, not one global number.

Beyond percentages, alert on critical invariants—such as `PAID` Orders disappearing from reports due to inner joins, or cross-tenant data surfacing—at higher priority than an expired product thumbnail.

## 23. Lifecycle Testing: Essential Test Cases

### 23.1. Data Matrix

| Case | Parent | Related | Expected Behavior |
| --- | --- | --- | --- |
| A | Order exists, valid customerId | ACTIVE Customer, same tenant | Enrichment succeeds |
| B | Order exists, missing customerId | No ID to look up | Explicit `NOT_REFERENCED`/fallback |
| C | Order exists, customerId uncreated | KV not found | Keep Order per policy |
| D | Order exists | Customer hard-deleted | Never leak old PII outside policy |
| E | Order exists | Customer TTL expired | KV sees no valid document |
| F | Order exists | Customer `deleted=true` | Never show as active Customer |
| G | Tenant A Order | Customer ID in Tenant B | Never return cross-tenant Customer |
| H | Order exists | KV/Query timeout | Surface infra error, not missing |
| I | Order exists | RBAC/policy deny | Mask existence/PII |
| J | Order concurrently updated | Reconciler fixing link | CAS conflict handled safely |
| K | Order has `items=[]` | Zero embedded items | Do not confuse with deleted Customer |
| L | Order has two Shipments | One Shipment deleted | Remaining subset reflects policy |

### 23.2. Bounded TTL Tests

In the lab, insert a short-TTL Customer via SDK and verify:

1. Before expiry, KV GET succeeds.
2. After expiry, KV GET finds no valid document.
3. `LEFT JOIN` retains the Order in queries.
4. `INNER JOIN` drops the Order.
5. Audit jobs do not report "hard deleted" purely from not-found evidence.

Avoid long `Thread.sleep` calls or unbounded wait loops in tests. Use bounded polling with timeouts, guard against clock skew, and remember compaction/index cleanup lag independently.

### 23.3. Concurrency Tests

Simulate:

- Service A checks Customer existence.
- Service B deletes/soft-deletes Customer.
- Service A creates/reads Order.
- Reconciler detects and fixes the link.

Tests must verify zero blind overwrites, proper CAS conflict handling, zero cross-tenant leaks, and no Query Service errors disguised as not found.

### 23.4. Serializer and Lazy Relation Tests

When entities declare `@N1qlJoin(fetchType=LAZY)`, exercise full entity-to-DTO/JSON serialization to test when getters fire and how missing targets behave. Unit tests mocking repositories alone miss mapping/proxy I/O.

## 24. Hands-On Exercise: Handling Missing, Expired, and Deleted Linked Data

**Scope:** A lab with Couchbase Server supporting buckets/scopes/collections and Spring Data Couchbase or the Java SDK. Never perform hard deletes or TTL changes in production without authorization and rollback plans.

### Step 1 — Prepare the Dataset

Create:

- Order `order::TENANT-A::1001` referencing `customer::TENANT-A::42`, with `customerNameAtPurchase`.
- Order `order::TENANT-A::1002` referencing a non-existent Customer ID.
- Order `order::TENANT-A::1003` with no `customerId`.
- Active Customer `customer::TENANT-A::42`.
- Soft-deleted Customer `customer::TENANT-A::43` (`deleted=true`), referenced by another Order.
- Temporary Customer `customer::TENANT-A::TEMP` with a short TTL, referenced by a lab Order.
- Tenant B Customer with a different ID yet matching business code `C-42`.

Document IDs and tenant rules before running; never put real emails or PII in lab data.

### Step 2 — Compare INNER and LEFT JOIN

```sql
-- Inner lookup: Orders missing a Customer may not appear.
SELECT META(o).id AS orderId, c.displayName
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A";

-- Left lookup: preserves the root Order.
SELECT META(o).id AS orderId,
       o.customerId,
       o.customerNameAtPurchase,
       c.displayName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A";
```

Record which Orders disappear in inner join and how `displayName` behaves when missing in left join. Never equate a missing JSON field with an explicit `null` value.

### Step 3 — Test TTL and Distinguish Conclusions

Insert a temporary Customer via SDK with a few minutes' expiry, reading before and after expiration. For the same Order:

- Compare Customer KV GET.
- Compare `LEFT JOIN` and `INNER JOIN` queries.
- Check index/scan consistency when querying by fields.
- Note that an absent result **is insufficient to tell external observers** the document expired via TTL without metadata or audit records.

### Step 4 — Compare Soft Delete vs. Hard Delete

Using lab Customers:

1. Set `deleted=true` while keeping the document.
2. Run `LEFT JOIN` with `c.deleted=FALSE` in `ON`.
3. Move the predicate into `WHERE` and observe whether the Order drops.
4. Hard-delete another lab Customer and compare lookup outcomes.
5. Check whether snapshot fallbacks comply with retention/policy.

### Step 5 — Test Anti-Join and Reconciliation Job

Run:

```sql
SELECT META(o).id AS orderId, o.customerId
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A"
  AND o.customerId IS NOT MISSING
  AND o.customerId IS NOT NULL
  AND META(c).id IS MISSING
LIMIT 100;
```

Compare results against the Order lacking `customerId` and the Order pointing to `deleted=true`. Those two cases do not appear identically in the anti-join; explain why.

Design a job record:

```json
{
  "orderId": "order::TENANT-A::1002",
  "customerId": "customer::TENANT-A::UNKNOWN",
  "resolution": "NOT_FOUND",
  "action": "REVIEW",
  "checkedAt": "2026-11-25T10:00:00Z"
}
```

Never log PII. Run the job twice to verify idempotency; update the Order via CAS if policy permits detaching.

### Step 6 — Test Infrastructure and Permission Errors

In a test environment:

- Use an identity lacking read permission on `crm.customers` and observe the RBAC error.
- Inject a controlled timeout via test doubles or a sandbox.
- Verify the service never turns these errors into `NOT_FOUND`.
- Point a Tenant A Order at a Tenant B Customer and verify zero Tenant B PII leaks in the response.

### Step 7 — Compile Results Report

| Case | KV Result | INNER JOIN | LEFT JOIN | Service Classification | Valid Action |
| --- | --- | --- | --- | --- | --- |
| Active Customer | Not measured | Not measured | Not measured | Unconfirmed | |
| Blank reference | Not measured | Not measured | Not measured | Unconfirmed | |
| Non-existent ID | Not measured | Not measured | Not measured | Unconfirmed | |
| Expired | Not measured | Not measured | Not measured | Unconfirmed | |
| Hard deleted | Not measured | Not measured | Not measured | Unconfirmed | |
| Soft deleted | Not measured | Not measured | Not measured | Unconfirmed | |
| Wrong tenant | Not measured | Not measured | Not measured | Unconfirmed | |
| Unauthorized/timeout | Not measured | Not measured | Not measured | Unconfirmed | |

"Not measured" cells are placeholders for learners to fill in from a real environment. This lesson does not claim a cluster was provisioned or benchmarked.

## 25. Common Pitfalls and Fixes

| Symptom | Possible Cause | Inspection / Fix |
| --- | --- | --- |
| Order page loses transactions after Customer delete | Inner join drops unmatched parents | Use left join/DTO aligned with contract |
| `LEFT JOIN` still drops Orders | Filtering `c.deleted` or `c.status` in `WHERE` | Move match filters into `ON` when preserving parents |
| `customerName` absent in JSON response | SQL++ field is `MISSING` | Handle missing/null in DTO mapping, apply policy fallbacks |
| API claims "expired" from not-found alone | Guessing cause from lookup miss | Use neutral statuses; rely on audits when needed |
| Newly inserted Customer invisible in SQL++ | GSI lag | Check scan consistency, verify via KV by ID |
| KV GET succeeds yet Customer still withheld | Customer deleted/inactive or caller unauthorized | Check status/policy and tenant |
| Timeouts disguised as missing Customer | Catch-all exception or reactive `onErrorResume` | Catch not-found specifically; surface infra errors separately |
| Soft-deleted Customers still appear | Query omits `deleted` filter | Audit all read paths, indexes, and DTOs |
| Order points to cross-tenant Customer | Bad ID/reference written, missing auth | Dual-side validation; never return sensitive fields |
| One Order yields multiple Customers in ANSI join | Duplicate Customer business keys | Never treat GSIs as unique constraints |
| Cleanup job deletes valid references | Stale scan, recreate race, no recheck | KV double-check, CAS/transactions, idempotency |
| Collection migration breaks many references | IDs/keyspaces not backfilled | Phased migration, controlled dual-read, reconciliation |
| Deleted Customer PII lingers in cache | Weak cache invalidation/TTL | Purge caches and read models per policy |
| Long-lived Order outlives Customer retention | Misaligned TTL lifecycles | Appropriate snapshots and reference rules |
| Lazy getter fails after controller returns entity | Association resolved during serialization | Use DTOs, test serialization, trace |
| Audit query runs very slowly | Full collection scan / missing index | Paginate, scope by tenant, `EXPLAIN` |
| REST endpoint returns `410` for all not-found | No tombstone proving deletion | Return 410 only with evidence and policy |
| CAS conflicts swallowed during cleanup | Contention on parent updates | Re-read, re-evaluate, bounded retries |

## 26. Self-Check Questions

1. Why does a non-empty `customerId` not prove the Customer still exists?
2. When KV GET returns "not found," can you conclude the Customer **expired via TTL**? Why or why not?
3. How do hard delete, soft delete, and business tombstones differ?
4. Why does an Order remain when its Customer expires?
5. How do `INNER JOIN` and `LEFT JOIN` behave differently when Customer does not match?
6. Why can placing `c.deleted = FALSE` in `WHERE` drop Orders in a left join?
7. How does `MISSING` differ from `NULL` in SQL++ projections?
8. Why does falling back to `customerNameAtPurchase` require reviewing personal-data retention rules?
9. How should a Tenant A Order pointing to a Tenant B Customer be handled?
10. Does `@N1qlJoin(fetchType=LAZY)` guarantee linked records still exist?
11. Why should reactive code avoid `onErrorResume(error -> Mono.empty())` for all errors?
12. When is HTTP `410` appropriate, and when are `404`/`403`/`200` better?
13. In what scenario can GSI `NOT_BOUNDED` make a brand-new association appear missing?
14. Is `REQUEST_PLUS` a transaction across Order and Customer?
15. What does CAS protect during writes, and what foreign-key problems does it leave unsolved?
16. Why can validating an Order before creating a Shipment still race?
17. Does an anti-join finding dead references reveal whether deletion or expiration occurred?
18. What must a reconciler do before modifying `customerId` on an Order?
19. Why do cleanup jobs require checkpoints, idempotency, and rate limits?
20. If an Order has `items=[]`, does that prove the Product catalog was deleted?
21. Why is a partial index of active Customers insufficient for audit queries seeking deleted Customers?
22. Which KPI separates missing data from infrastructure unavailability?
23. Name three mandatory tests before switching from inner join to left join in production.
24. When a Product's live price changes, which price source should old invoices use?

## 27. Version-Specific Reference Documentation

Consult official docs matching **the exact versions** you deploy:

- [Spring Data Couchbase — Repository](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): ID reads, attribute queries, and entity mapping.
- [Spring Data Couchbase — ANSI Joins](https://docs.spring.io/spring-data/couchbase/reference/couchbase/ansijoins.html): `@N1qlJoin`, `on` criteria, eager/lazy fetching, and supported options.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, `insert`, `remove`, CAS, and expiry options.
- [Couchbase SQL++ — JOIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/join.html): inner/left joins, key lookups, and join conditions.
- [Couchbase SQL++ — EXPLAIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/explain.html): verifying query and index plans.

These links serve for API/concept verification. Expiry behavior, association materialization, default TTL mechanics, transaction support, and operator names can vary across versions and editions. **Never extrapolate production policies from a lab example alone.**

## 28. Conclusion

In Couchbase, **a reference is just data**—whether the target document exists, remains valid, belongs to the right tenant, and is authorized to read must be verified by your application and queries. Missing Customers can stem from uncreated IDs, deletes, TTL expiration, schema changes, access control, or lagging indexes. **An empty lookup never reveals its own cause.**

With **Spring Data Couchbase**, use `LEFT JOIN`/`LEFT NEST` or controlled KV reads to retain root entities when policy dictates; handle `MISSING`/`NULL`, keep right-side filters out of outer-join `WHERE` clauses, never disguise timeouts/RBAC denials as "missing data," and use historical snapshots only within retention rules. Design TTL, CAS, transactions, soft deletes, tombstones, reconciliation, and telemetry as **integral parts of the relationship lifecycle contract**, not post-incident patches. That way, your system **preserves authoritative root data, surfaces unavailable links cleanly, and operates safely as documents change or disappear**.
