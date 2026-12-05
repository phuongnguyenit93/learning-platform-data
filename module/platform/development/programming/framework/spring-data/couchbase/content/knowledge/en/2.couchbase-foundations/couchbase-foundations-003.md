# Document Keys, JSON Content, and Metadata in Couchbase

> **Chapter:** Couchbase Foundations  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase data access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++; laying the groundwork for collection design, indexes, TTL, CAS, transactions, reactive APIs, and operations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the **document ID (document key)**, its uniqueness scope, and the difference between the key and an `id` field inside JSON.
2. Design stable keys for key-value (KV) operations, idempotency, and multi-tenant data; avoid keys prone to collisions or leaking sensitive data.
3. Model JSON data with objects, arrays, primitive types, optional fields, and schema versions; distinguish `MISSING` from `NULL`.
4. Read and use **metadata** managed by Couchbase such as ID, CAS, and expiry; distinguish them from business and audit fields stored inside JSON.
5. Practice using the Java SDK, SQL++, and Spring Data Couchbase to read/write by key, query JSON fields, control concurrent updates, and manage TTL.
6. Recognize how keys, JSON, and metadata affect indexes, consistency, transactions, and reactive API choices.

## 2. What Does a Document Contain?

Couchbase organizes data as **bucket → scope → collection → document**. Each document has a **document ID**, a content body, and system metadata. For JSON documents, the content body is a JSON value, most commonly a JSON object.

Example document in the `commerce.sales.orders` collection:

**Document ID:** `tenant::42::order::1001`

**JSON content:**

~~~json
{
  "type": "order",
  "schemaVersion": 2,
  "tenantId": "42",
  "customerId": "customer::87",
  "status": "PAID",
  "total": 1490000,
  "currency": "VND",
  "createdAt": "2026-11-25T02:15:00Z",
  "items": [
    {
      "productId": "sku::A1",
      "quantity": 2,
      "unitPrice": 745000
    }
  ]
}
~~~

**Illustrative metadata:** document ID `tenant::42::order::1001`, CAS, and expiry (if set). Metadata is managed by Couchbase **outside** the JSON object above. CAS/expiry do not automatically become `cas`/`expiry` fields inside the document content.

~~~mermaid
flowchart TD
    K["Keyspace: commerce.sales.orders"]
    ID["Document ID: tenant::42::order::1001"]
    J["JSON content: status, total, items..."]
    M["System metadata: CAS, expiry..."]
    K --> ID
    ID --> J
    ID --> M
~~~

Key takeaway: the **full identifier** of a document is its *collection* together with its *document ID*. The same ID can exist in two different collections without colliding.

## 3. Document Key: Scope and Role

### 3.1. The Key Is the Unique Identifier of a Document Within a Collection

The document ID (also called the *key*) is the string used for KV reads and writes. Within a single collection, two existing documents cannot share the same ID. Different KV operations have distinct semantics:

| KV Operation | Semantics with a Document ID | If ID Does Not Exist / Already Exists |
|---|---|---|
| `insert(id, value)` | Creates a new document | Fails if the document already exists |
| `get(id)` | Reads a document | Fails if the document does not exist |
| `upsert(id, value)` | Creates a new document or replaces entire content | Can create if the ID does not exist |
| `replace(id, value)` | Replaces content of an existing document | Fails if the ID does not exist |
| `remove(id)` | Deletes a document | Fails if the ID does not exist |

`upsert` is convenient but carries the risk of **unintentional overwrites**. If business rules require "create only once," `insert` detects duplicate keys. If they require "update only if matching the previously read version," use **CAS** with `replace`.

KV operations on a known ID typically go directly to the **Data Service**; they do not need the Query/Index Service or a GSI. If you need to search multiple documents by `status` or `tenantId`, use SQL++ and an appropriate index.

### 3.2. The Key Is Not an `id` Field in JSON

Document ID:

~~~text
tenant::42::order::1001
~~~

The JSON body may omit `id`:

~~~json
{
  "tenantId": "42",
  "status": "PAID",
  "total": 1490000
}
~~~

A JSON field such as `orderId` or `id` stored by the application is **ordinary application data**, not automatically synchronized with the key. If you choose to duplicate the ID inside JSON for convenience when exchanging data with external systems, enforce synchronization rules to avoid drift.

In SQL++:

~~~sql
SELECT
    META(o).id AS documentId,
    o.status,
    o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.status = "PAID";
~~~

`META(o).id` retrieves the **system key**; `o.id` (if present) retrieves the **JSON field** named `id`. The two expressions are not equivalent.

### 3.3. A Key Is Not a Relational Primary Key

A document ID locates a document via KV. However:

- It does not automatically create a **foreign key** to a document in another collection.
- It does not enforce that all documents share the same schema or field types.
- It does not force documents with the same key prefix to live on the same Data node.
- It does not grant read authorization; the application must enforce authentication and access control.

Treat the document ID as a stable identifier, without generalizing it to the full **PRIMARY KEY + FOREIGN KEY + table constraints** semantics of an RDBMS.

## 4. Designing a Document ID That Fits the Problem

A good key typically has these properties:

1. **Unique within the collection:** prevents collisions between two entities.
2. **Stable:** does not change when mutable business attributes change, such as order status or customer name.
3. **Clear convention:** easy to construct and parse during debugging, migration, or import.
4. **No sensitive data leaked:** do not place secret tokens, passwords, or unnecessary PII into IDs.
5. **Reusable for idempotency:** repeated create-order requests can look up a deterministic key instead of creating duplicate orders.

### 4.1. Keys Derived from Business IDs

~~~text
order::1001
customer::87
product::sku-A1
~~~

The advantage is straightforward lookup when the system already has a unique, stable business code. The risk is that data may come from multiple sources sharing the same code `1001`. Add a **namespace**/source or tenant segment if collisions are possible.

### 4.2. Randomly Generated Keys

~~~text
order::d2490e1c-5a09-491e-9e0f-8f693cd80853
~~~

UUIDs fit when there is no natural unique business code. To support idempotency when clients retry creation requests, maintain an **idempotency key** and corresponding lookup/check logic; generating a fresh UUID on every retry can create duplicate documents.

### 4.3. Multi-Tenant Keys

~~~text
tenant::42::order::1001
tenant::99::order::1001
~~~

This reduces key collisions when multiple tenants share a collection. However, **including the tenant in the key does not replace access control**: an endpoint accepting an arbitrary ID must still verify the caller is authorized for that tenant/document. For attribute-based queries, also store `tenantId` in the JSON and design matching indexes.

### 4.4. Do You Need a Prefix?

A prefix like `order::` or `product::` helps operations and naming, especially in collections holding mixed document types. If `orders` and `products` are already separated into their own collections, prefixes are optional by convention.

Couchbase distributes documents by hashing their IDs; documents sharing a prefix are **not automatically stored next to each other**. To query by time, tenant, or status, you generally need JSON fields and secondary indexes; do not expect key prefixes to support efficient lexicographical range scans.

**Watch out for key length and character limits:** exact limits depend on server/SDK version. Use short, stable, normalized IDs and validate encoding rules at application boundaries. Avoid embedding large JSON blobs or secrets in IDs.

## 5. JSON Content: Flexible Schema Still Needs a Data Contract

JSON supports these core types:

| JSON Type | Example | Use Case |
|---|---|---|
| Object | `{"shipping":{"city":"Hanoi"}}` | Nested structured fields |
| Array | `[{"sku":"A1","qty":2}]` | Lists of items or values |
| String | `"PAID"` | Statuses, codes, ISO-8601 timestamps |
| Number | `1490000` or `0.15` | Quantities, monetary values/rates with an appropriate precision policy |
| Boolean | `true` | Business flags |
| Null | `null` | Explicitly declared empty value |

JSON has no native date/time type. A common convention is storing `createdAt`/`updatedAt` as **UTC ISO-8601 strings**; when comparing or sorting, enforce a consistent format or use another suitable time representation.

### 5.1. Separating Dependent Business Data

An order can embed its line items because they are typically read together with the order:

~~~json
{
  "status": "PAID",
  "items": [
    {"sku": "A1", "quantity": 2, "unitPrice": 745000},
    {"sku": "B2", "quantity": 1, "unitPrice": 99000}
  ]
}
~~~

By contrast, customer profiles and product catalogs are typically larger entities evolving on independent lifecycles. You can store references such as `customerId` and `productId`, then fetch them separately or use a SQL++ JOIN when needed.

Guidelines:

- **Embed** when data shares the same lifecycle, stays bounded in size, and is usually read/written together.
- **Reference** when an entity is shared across many documents or has its own lifecycle/permissions.
- Avoid unbounded arrays inside a single document: reading/writing large documents increases network overhead, CAS conflicts, and operational cost.

### 5.2. Missing Field vs. Null Value

Consider two documents:

~~~json
{"status": "PAID"}
~~~

~~~json
{"status": "PAID", "shippedAt": null}
~~~

They differ in that the first document is **missing the field** `shippedAt` (MISSING), while the second **has the field with value NULL**. In SQL++:

~~~sql
SELECT META(o).id AS id
FROM `commerce`.`sales`.`orders` AS o
WHERE o.shippedAt IS MISSING;
~~~

~~~sql
SELECT META(o).id AS id
FROM `commerce`.`sales`.`orders` AS o
WHERE o.shippedAt IS NULL;
~~~

Handling MISSING vs. NULL affects filter predicates, expressions, aggregations, and index eligibility. Standardize a convention—for example, "not yet shipped" uses `status = "PAID"` without `shippedAt`, instead of mixing `""`, `null`, and missing fields arbitrarily.

### 5.3. Numeric and Monetary Fields

JSON Numbers do not carry fixed `long`, `double`, or `BigDecimal` type definitions. How an SDK/serializer interprets numbers and precision depends on the API and language.

For VND amounts, storing **integer units** (for example `1490000` VND) is usually easier to control than floating-point numbers. For currencies with fractional units, standardize integer minor units or decimal/string representations with tested conversion logic. Do not rely on binary floating-point arithmetic for financial calculations without safeguards.

### 5.4. Schema Versioning for System Evolution

Flexible JSON does not mean applications can ignore compatibility:

~~~json
{
  "schemaVersion": 2,
  "status": "PAID",
  "total": 1490000
}
~~~

When migrating from `totalAmount` to `total`:

- Readers can temporarily support both old and new versions during migration.
- New writers emit the published schema version.
- Indexes and SQL++ queries must be updated before removing the old field.
- Tests must cover old documents, new documents, NULL, and MISSING.

JSON documents also have size limits depending on Couchbase/version. Do not dump unbounded event histories or logs into a single document just to "save collections."

## 6. Metadata Managed by Couchbase

**System metadata** is data Couchbase uses to manage a document or returns alongside KV results. Common attributes include:

| Metadata | Purpose | Notes |
|---|---|---|
| **Document ID** | Identifies the document within a collection | Read via KV API and `META(alias).id` in SQL++ |
| **CAS** | Version token for optimistic concurrency | Server-assigned; do not use as a timestamp or business counter |
| **Expiry/TTL** | Expiration time/policy for the document | Does not automatically create an `expiresAt` JSON field |
| **Internal flags/type info** | Content representation metadata used by APIs/server | Do not confuse with an application-defined `type` JSON field |
| **Mutation token** (when returned by API) | Describes a mutation to support certain consistency strategies | Not a document key or business version |

Not every API returns all metadata. Some metadata is only returned when explicitly requested via options; fields inside `META()` results should also be verified against your Couchbase version and document type.

### 6.1. Metadata vs. Audit Fields

The following fields are **application data**:

~~~json
{
  "createdAt": "2026-11-25T02:15:00Z",
  "updatedAt": "2026-11-25T03:00:00Z",
  "createdBy": "service-order",
  "schemaVersion": 2
}
~~~

They help with auditing, analytics, and migration, but they are not Couchbase's CAS or expiry. A document can be modified without changing `updatedAt` if the application forgets to update it; CAS changes automatically on every server mutation.

Do not try to deduce exact "who modified it and when" from CAS alone. For reliable auditing, build explicit audit fields and consider transaction/event logs.

### 6.2. Extended Attributes (XATTR)

Couchbase supports **extended attributes**, commonly called XATTRs: auxiliary metadata attached to a document outside its regular JSON body. XATTRs can serve application metadata or system features, with dedicated APIs and access controls.

Do not assume XATTRs and system metadata are identical. Application-created XATTRs still require careful design, authorization, and size limits; never use them to store unprotected secrets or sensitive data.

## 7. Reading/Writing JSON and Metadata with the Java SDK

Assume bucket `commerce`, scope `sales`, and collection `orders` exist, and the account has appropriate KV permissions. The following Java SDK snippet illustrates the **ID-based access path**:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Scope;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;
import java.time.Duration;

// In a real application, use a secrets manager and environment-appropriate TLS.
Cluster cluster = Cluster.connect(
        "couchbase://localhost", "app-user", "example-password");
try {
    Bucket bucket = cluster.bucket("commerce");
    bucket.waitUntilReady(Duration.ofSeconds(10));
    Scope scope = bucket.scope("sales");
    Collection orders = scope.collection("orders");

    String id = "tenant::42::order::1001";
    JsonObject body = JsonObject.create()
            .put("tenantId", "42")
            .put("status", "NEW")
            .put("total", 1490000);

    MutationResult inserted = orders.insert(id, body);
    System.out.println("CAS after insert: " + inserted.cas());

    GetResult result = orders.get(id);
    System.out.println("JSON: " + result.contentAsObject());
    System.out.println("CAS after get: " + result.cas());
} finally {
    cluster.disconnect();
}
~~~

This is an instructional example declared inline for clarity. In a Spring Boot application, SDK connections are managed through configuration and lifecycle beans; do not create and disconnect a `Cluster` per HTTP request. Never put real passwords in source code.

**Remember:** `orders.get(id)` returns both the body and result metadata; the `JsonObject` body does not itself contain CAS. Calling `orders.get(id)` again after an update may return a different CAS value.

### When to Use `insert`, `upsert`, or `replace`?

| Business Requirement | Appropriate Method | Risks to Handle |
|---|---|---|
| Create an order exactly once | `insert` | Duplicate key → handle conflict/idempotency |
| Sync a cache/snapshot, creating if absent | `upsert` | May overwrite existing content |
| Modify only an existing order | `replace` | Document already deleted → handle not found |
| Modify only if unchanged since read | `replace` + CAS | CAS mismatch → handle concurrent update |
| Delete an order by ID | `remove` | Check business rules, permissions, idempotency, and transactions if needed |

A single KV command typically operates on **one document**. When multiple documents must be updated atomically together, consider transactions within the scope and requirements supported by your Couchbase version.

## 8. CAS: Metadata That Prevents Lost Updates Under Concurrency

Consider two concurrent requests updating an order's status:

~~~text
T0: Request A reads status=NEW, CAS=V1
T1: Request B reads status=NEW, CAS=V1
T2: Request A writes status=PAID with CAS=V1      -> succeeds, CAS=V2
T3: Request B writes status=CANCELLED with CAS=V1 -> rejected
~~~

Without CAS checks, Request B would overwrite A's change (**lost update**).

Example using the Java SDK:

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.json.JsonObject;

// orders is a Collection initialized from bucket.scope.collection.
String id = "tenant::42::order::1001";

GetResult current = orders.get(id);
JsonObject changed = current.contentAsObject()
        .put("status", "PAID");

orders.replace(
        id,
        changed,
        replaceOptions().cas(current.cas())
);
~~~

If a concurrent change occurred, the operation throws a CAS mismatch error. Proper handling depends on business rules:

- Re-read the latest document.
- Verify whether the state transition is still valid.
- Merge changes if safe, or reject the request and ask the caller to resolve the conflict.

**Never retry indefinitely and never fetch the latest CAS just to force an overwrite** when the operation has business preconditions. CAS is an opaque system token: do not increment it by 1, do not treat it as a timestamp, and do not store an old CAS value in JSON expecting the server to sync it.

## 9. TTL/Expiry: Lifetime Stored as Metadata

**TTL** determines when a document is considered expired. For example, a `sessions` collection holds short-lived login sessions, while `orders` are retained according to business policy.

Using the SDK to set expiry during a write operation:

~~~java
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;
import java.time.Duration;
import com.couchbase.client.java.json.JsonObject;

JsonObject session = JsonObject.create()
        .put("userId", "customer::87")
        .put("device", "mobile");

sessions.upsert(
        "session::abc123",
        session,
        upsertOptions().expiry(Duration.ofMinutes(30))
);
~~~

Here `sessions` is a `Collection` pointing to the session collection. This snippet only sets TTL; it does not illustrate authentication rules or the full session lifecycle.

Distinguish these values:

| Value | Where Does It Live? | Purpose |
|---|---|---|
| `createdAt` | Application-written JSON field | Business creation timestamp |
| `expiresAt` | JSON field if designed by the app | Useful for display/querying, but **does not trigger TTL automatically** |
| **Expiry metadata** | Managed by Couchbase | Determines when the document expires |
| **Bucket/collection maxTTL** (where supported) | Administrative setting | Default/maximum document lifetime policy |

Once expired, a document is no longer served as an existing document. Physical cleanup and index updates may occur asynchronously afterward; therefore, do not rely on index state as an exact clock for physical deletion time.

**Check expiry behavior on updates:** `replace`/`upsert` operations may modify or reset expiry depending on API, options, and configuration. If business logic requires preserving the original expiration time, use the preserve-expiry option or explicitly re-apply the expiry supported by your SDK/server version, and test actual behavior.

TTL does not replace backups, compliance retention, transactions, or business events like "cancel order."

## 10. Querying JSON and Metadata with SQL++

### 10.1. Fetching a Document by ID

Ideally, when you already know the ID and collection, use KV `get`. If you need an equivalent expression in SQL++, you can use `USE KEYS`:

~~~sql
SELECT
    META(o).id AS id,
    o.status,
    o.total
FROM `commerce`.`sales`.`orders` AS o
USE KEYS "tenant::42::order::1001";
~~~

`USE KEYS` targets the specified key directly, unlike scanning/filtering an entire collection by a JSON field. In the Java SDK, `collection.get(id)` remains more direct and concise.

### 10.2. Searching by JSON Fields

~~~sql
SELECT
    META(o).id AS id,
    o.tenantId,
    o.status,
    o.total,
    o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

This is an attribute-based query, so design a GSI aligned with the query pattern:

~~~sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    tenantId, status, createdAt DESC
);
~~~

Then inspect the execution plan:

~~~sql
EXPLAIN
SELECT META(o).id AS id, o.status, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "42"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Examine index scan, fetch, sort, and dataset size. Because `total` is not in the example index, the query may still need a **Fetch** to read the document body. Do not automatically create a primary index just to make every query run.

### 10.3. Metadata in SQL++

`META(o).id` is commonly used to return the document ID. SQL++ can also expose other metadata attributes (such as CAS/expiry) via `META(o)` depending on version and context. Rely only on attributes supported by your project's server/API version; do not assume all metadata fields behave like ordinary JSON fields for filtering/indexing.

If you need to find documents "about to expire," define the exact requirement and supported APIs clearly. For critical business flows, storing `expiresAt` in JSON **is only queryable application data**, while actual expiration must still be configured on the document metadata.

## 11. Spring Data Couchbase: Mapping ID, JSON, and CAS

Spring Data Couchbase maps Java objects to documents and provides `CouchbaseRepository` and `CouchbaseTemplate`. Example entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Version
    private Long version;

    @Field
    private String tenantId;

    @Field
    private String status;

    @Field
    private Long total;

    // Constructors and getters/setters omitted to focus on mapping.
}
~~~

| Annotation | Meaning | Notes |
|---|---|---|
| `@Document` | Marks the entity for document persistence | Applies Spring Data mapping rules |
| `@Scope("sales")` | Selects the scope for the entity | Requires a Spring Data version with scope support |
| `@Collection("orders")` | Selects the collection for the entity | Ensure the target keyspace actually exists |
| `@Id` | Maps the Java property to the document ID | Does not add a JSON `id` field by default |
| `@Field` | Maps the property to a document field | Field name can be customized via annotation attributes |
| `@Version` | Binds to CAS for optimistic locking | Do not treat as a business version/counter stored in the body |

Repository:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByTenantIdAndStatus(
            String tenantId, String status);
}
~~~

Using the repository:

~~~java
// Requires an entity with an assigned id or configured ID generation strategy.
OrderDocument order = new OrderDocument();
// order.setId("tenant::42::order::1001");
// order.setTenantId("42");
// order.setStatus("NEW");
// order.setTotal(1490000L);

OrderDocument result = orderRepository
        .findById("tenant::42::order::1001")
        .orElseThrow();
~~~

The snippet above illustrates `findById`; production code requires appropriate constructors/setters or builders. `findById` typically uses KV by ID on the mapped collection, while `findByTenantIdAndStatus` is a field-based query requiring a suitable index.

**Note on `_class`:** Spring Data Couchbase may store a type discriminator field (such as `_class`) in JSON or add a type predicate when generating SQL++. Consequently, SQL++ generated by a repository can differ from handwritten SQL++. When tuning indexes, inspect the actual executed query rather than guessing from the repository method name alone.

### 11.1. Optimistic Locking with `@Version`

For entities with `@Version`, Spring Data uses Couchbase's version/CAS mechanism to detect concurrent updates according to the framework version's behavior. A read → modify → save flow can throw an optimistic locking exception if the document changed after being read.

Error handling design should state a clear strategy:

- Reject the change and return a conflict response (such as HTTP 409) when the data has changed.
- Re-read and re-validate business rules before retrying an update.
- Use transactions when a business operation must update multiple documents atomically.

**`@Version` and `schemaVersion` are two different concepts:** one handles concurrency control via CAS; the other describes the JSON format for schema migrations.

### 11.2. When to Use `CouchbaseTemplate`?

`CouchbaseTemplate` fits when you want entity-level operations with finer control than derived repository methods provide—such as query construction, specific read/write options, or error handling per your framework version's API. Whether using repositories or templates, keep track of:

- The `bucket.scope.collection` path and document ID.
- Whether the API uses KV or SQL++, and which indexes are needed.
- Whether metadata/expiry/CAS is read, passed back, and preserved as intended.
- How the framework maps JSON fields, `_class`, and schema versions.

Spring Data Couchbase's reactive APIs change asynchronous execution and pipeline composition, **not** the underlying concepts of document ID, CAS, or TTL. Reactive programming does not automatically solve lost updates or index consistency.

## 12. Data and Metadata Across an Order Lifecycle

Consider the order creation and payment flow:

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant KV as Data Service (KV)
    participant IDX as Index Service
    participant Q as Query Service
    API->>KV: insert(orderId, JSON status=NEW)
    KV-->>API: success + CAS V1
    API->>KV: get(orderId)
    KV-->>API: JSON + CAS V1
    API->>KV: replace(orderId, status=PAID, CAS V1)
    KV-->>API: success + CAS V2
    KV-->>IDX: Propagate mutation to update GSI
    API->>Q: SQL++ WHERE status=PAID
    Q->>IDX: Index scan
    IDX-->>Q: Results may lag behind recent writes
    Q-->>API: Result rows per scan consistency
~~~

From the diagram:

- **The key** identifies the exact document during create/read/update.
- **JSON** holds business state, monetary totals, and items.
- **CAS** detects concurrent modifications.
- **GSI** enables field searches, though updates can lag behind KV writes.
- **TTL** (if applied) is metadata governing expiration, independent of the JSON `createdAt` field.

For read-after-write flows, if you have the ID, `get(id)` is the ideal path. If SQL++ is unavoidable, pick the right scan consistency: `not_bounded` optimizes response time but may miss recent writes; `request_plus` waits for index catch-up and can add latency. APIs supporting mutation states enable more targeted consistency strategies.

## 13. Common Pitfalls When Working with IDs, JSON, and Metadata

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `DocumentNotFound` even though ID is visible in console | Wrong bucket/scope/collection; different characters or encoding in ID | Log the normalized keyspace and ID, verify target collection |
| `DocumentExists` when creating an order | Key already exists or duplicate retry | Define idempotency rules; use `insert` with conflict handling |
| Write overwrites another request's changes | `upsert`/`replace` without concurrency control | Use CAS and business rules; handle conflicts explicitly |
| SQL++ returns IDs, but entity mapping fails | Java fields differ from JSON, missing fields, numeric type mismatch | Inspect actual JSON, mapping annotations, and schema version |
| `o.id` is empty while `META(o).id` has a value | ID is not stored as a JSON field | Use the metadata API or `@Id` mapping |
| Query sees stale version right after write | Index has not caught up or default consistency is used | Use KV by ID or configure required scan consistency |
| Document unexpectedly disappears | TTL set on write or at bucket/collection level | Check expiry, preserve-expiry, and environment config |
| `@Version` reports conflict on save | CAS changed since the read | Re-read, validate state, and retry conditionally |
| Monetary comparison/queries produce wrong results | Inconsistent numeric representation across serializers | Standardize integer minor units or decimal handling |
| Document lookup fails after migration | Documents not migrated or ID/keyspace changed | Build a data migration mapping and verify before cutover |

A useful diagnostic sequence: **keyspace → document ID → KV/SQL++ operation → JSON mapping → CAS/TTL → index/consistency → permissions and resources**.

## 14. Practice Exercises

### Exercise A — Distinguishing Keys and Body

Given document ID `tenant::42::order::1001` in `commerce.sales.orders` with JSON:

~~~json
{"status":"PAID","total":1490000}
~~~

1. Does the document have an `id` JSON field?
2. Which SQL++ query retrieves the document ID?
3. If `commerce.sales.payments` also has an identical document ID, is there a conflict?

**Hint:** the document has no `id` in its body; retrieve `META(o).id`; keys only need to be unique within a collection.

### Exercise B — Multi-Tenant ID Design

An application receives `orderNumber=1001` from each tenant. Choose a key convention so tenant `42` and tenant `99` do not collide; explain why tenant authorization checks are still required on `GET /orders/{id}`.

**Hint:** you can use `tenant::<tenantId>::order::<orderNumber>`; an ID is not an authorization mechanism.

### Exercise C — NULL and MISSING

Create two documents: one without `shippedAt`, and one with `"shippedAt": null`. Write SQL++ queries filtering each case separately. Explain the impact on schema versioning and display logic.

### Exercise D — Preventing Lost Updates

Two requests both read initial CAS V1. Request A updates `status = "PAID"` successfully. Request B attempts `status = "CANCELLED"` with CAS V1. Predict the outcome and propose business handling when cancelling an already-paid order.

### Exercise E — TTL and Auditing

A session document has `createdAt` in JSON but no expiry set. Will the document automatically expire after 30 minutes? Conversely, when expiry metadata is set to 30 minutes, why is an `expiresAt` field in JSON not mandatory?

### Exercise F — Spring Data and Query Plans

A repository has `@Id`, `@Version`, and a `findByTenantIdAndStatus` method. Explain which service handles ID lookups, when a GSI must be created, and why you must inspect the SQL++ generated by Spring Data before designing the index.

## 15. Implementation Checklist

- [ ] Specify the exact **bucket.scope.collection** for entities and repositories.
- [ ] Define a unique, stable ID format with collision/idempotency handling.
- [ ] Never confuse document ID or CAS/TTL with JSON fields.
- [ ] Standardize field names, timestamps, monetary types, null/missing conventions, and `schemaVersion`.
- [ ] Choose `insert`, `upsert`, or `replace` matching business semantics.
- [ ] Use CAS/optimistic locking for concurrent updates.
- [ ] Define TTL based on data lifecycle; verify behavior on updates and migrations.
- [ ] Create GSIs from actual queries; verify `EXPLAIN` and scan consistency.
- [ ] Enforce tenant/document authorization on both KV and SQL++ paths.
- [ ] Verify mapping code and API behavior against your exact Spring Data Couchbase/Couchbase SDK version.

## 16. Conclusion

A Couchbase document has three layers to view together: the **document ID** used to locate the record, the **JSON content** describing business data, and **metadata** powering system mechanisms like CAS and TTL. Distinguishing these three layers helps you use KV, SQL++, repositories, and `CouchbaseTemplate` accurately while avoiding common mistakes such as data overwrites, reading the wrong collection, schema mismatches, or confusing TTL with JSON date fields.

In Spring Data Couchbase, this structure remains the same whether the application uses synchronous repositories, templates, or reactive APIs. Scalability and consistency begin with clear document ID choices and JSON contracts, and are completed with appropriate indexes, CAS, TTL, transactions, and operational configuration.
