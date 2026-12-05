# Bucket, Scope, and Collection in Couchbase Data Organization

> **Chapter:** Couchbase Foundations  
> **Context:** Spring Data Couchbase — building the data access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++; laying the foundation for index design, TTL, CAS, transactions, performance, and reactive APIs.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **bucket**, **scope**, **collection**, and **document** in terms of scope, responsibilities, configuration, and access permissions.
- Choose an appropriate data structure for systems with multiple business domains, multiple tenants, or multiple data lifecycles.
- Create and access collections using the Couchbase Java SDK, SQL++, and Spring Data Couchbase.
- Know which settings typically belong at the bucket, scope, or collection level; understand the relationship between collections and indexes, TTL, CAS, and transactions.
- Recognize common pitfalls when changing data paths, designing multiple collections, and deploying applications.

## 2. The Hierarchical Model

Couchbase stores data as **documents**, typically JSON. On a cluster, documents are organized in the following hierarchy:

~~~text
Cluster
└── Bucket: commerce
    ├── Scope: sales
    │   ├── Collection: orders
    │   │   ├── Document ID: order::1001
    │   │   └── Document ID: order::1002
    │   └── Collection: payments
    └── Scope: catalog
        ├── Collection: products
        └── Collection: categories
~~~

The organizational tiers have distinct roles:

| Tier | Answers the Question | Example | Typical Responsibilities |
|---|---|---|---|
| **Bucket** | Which storage/resource pool does the data belong to? | `commerce` | Storage configuration, capacity, data replicas, and bucket-level policies |
| **Scope** | Which logical domain do these datasets belong to? | `sales` | Groups collections in the same business domain; convenient boundary for permissions and queries |
| **Collection** | Which type of data is managed together here? | `orders` | Holds documents; target for KV, SQL++, and indexes |
| **Document** | Which specific record? | `order::1001` | JSON or other supported value, document ID, CAS, expiry, and metadata |

The full path to a collection is:

~~~text
bucket.scope.collection
commerce.sales.orders
~~~

This path is called the collection's **keyspace** when using SQL++. A document is located by **bucket + scope + collection + document ID**. Consequently, two different collections can both contain document ID `1001` without key collision; conversely, within *one* collection, document IDs must be unique.

**Do not confuse data organization tiers with topology:** a bucket is not a single server, and a collection is not pinned to a single node. The Data Service distributes a bucket's data across the cluster's Data nodes.

~~~mermaid
flowchart TD
    C["Couchbase Cluster"]
    B["Bucket: commerce"]
    S1["Scope: sales"]
    S2["Scope: catalog"]
    O["Collection: orders"]
    P["Collection: payments"]
    PR["Collection: products"]
    CA["Collection: categories"]
    C --> B
    B --> S1
    B --> S2
    S1 --> O
    S1 --> P
    S2 --> PR
    S2 --> CA
~~~

## 3. Bucket: Data and Resource Container

A **Bucket** is the top-level storage boundary for organizing documents in a cluster. When designing a bucket, consider:

- **Bucket type and storage engine:** depends on version, deployment features, and usage requirements. For example, a Couchbase-type bucket provides persistent storage; some deployments also offer Ephemeral buckets for in-memory data. Do not assume all bucket types have the same persistence, recovery, or transaction capabilities.
- **Resource limits:** buckets have memory quota and storage usage settings; creating too many buckets increases administrative overhead and fragments resources.
- **Data replicas:** distributes partition replicas across Data nodes to improve recovery when a node fails; replicas do not replace backups.
- **Durability and data policies:** applications can request durability requirements on writes; exact effective behavior depends on version, bucket type, and write mechanism.
- **Expiry/TTL:** some lifetime settings apply at the bucket level and can interact with collection or per-document settings.
- **Management and security:** the bucket is a primary unit for access control, monitoring, and operations.

Documents within a bucket are distributed via **vBuckets** (logical partitions) across Data nodes. vBucket replicas provide data availability. This partitioning does not change the application's logical path `commerce.sales.orders`.

### When to Create a Separate Bucket?

Consider separating buckets when you need **independent resource, storage, or operational policies**. For example, a system might have critical business data alongside a temporary dataset with completely different storage/recovery rules. Base the decision on real isolation requirements.

**You do not need a separate bucket for every document type.** For most business domains sharing resources, you can use scopes and collections within a single bucket to avoid configuration fragmentation.

### How Does a Bucket Differ from a Relational Database?

A bucket is sometimes compared to a database, a scope to a schema, and a collection to a table. This analogy helps visualize the **path**, but their semantics are not identical:

- A collection holds JSON documents that can vary in structure; it does not enforce a fixed-column schema on every record.
- Relationships between documents do not automatically have foreign keys, cascades, or relational RDBMS constraints.
- SQL++ queries can join collections and flexible JSON structures, but index design and consistency require separate understanding.

## 4. Scope: Grouping Collections by Logical Domain

A **Scope** is a unit for grouping collections within a bucket. Organizing by scope keeps functional domains clear, for example:

- `sales`: `orders`, `payments`, `refunds`.
- `catalog`: `products`, `categories`.
- `identity`: `users`, `sessions`.

Scopes provide a convenient naming and authorization boundary. Depending on Couchbase's RBAC model, access permissions can be scoped to a bucket, scope, or collection. For instance, a catalog read-only service does not need write access to the orders collection.

Scopes are also handy when querying: you can set a **query context** to a scope to write shorter collection names. However, in technical documentation and SQL++ shared across environments, writing the full `bucket.scope.collection` path is usually clearer and less error-prone.

**A scope is not** a sub-bucket with completely isolated memory quotas or replica settings. Bucket-level policies still affect the scopes inside it. If you need physical resource isolation or separate storage policies, evaluate separate buckets/clusters and appropriate deployment configurations.

## 5. Collection: A Set of Documents by Data Type

A **Collection** is the unit directly targeted by the KV API and many SQL++ queries. Instead of mixing everything into one collection and relying on a `type` field to distinguish records, you can organize:

~~~text
commerce.sales.orders
commerce.sales.payments
commerce.catalog.products
~~~

A document in `orders`:

~~~json
{
  "type": "order",
  "tenantId": "tenant-42",
  "customerId": "customer::87",
  "status": "PAID",
  "createdAt": "2026-11-25T02:15:00Z",
  "total": 1490000,
  "currency": "VND",
  "items": [
    {"productId": "sku::A1", "quantity": 2, "unitPrice": 745000}
  ]
}
~~~

The document's location is `commerce.sales.orders` + ID `order::1001`. The ID is document metadata and **does not automatically appear** as an `id` field inside the JSON. SQL++ queries retrieve the ID via `META(o).id`.

**A collection does not automatically enforce a uniform schema.** The same collection can still contain documents of different shapes, so the application must have a strategy for data validation, schema versioning, and migration. The `type` field in the JSON example above is a business choice, not a Couchbase requirement.

### Why Choose Separate Collections?

- Isolates datasets at the naming, access control, and index levels.
- Enables designing GSIs tailored to each document type's queries; the Query Service knows the exact keyspace to read.
- Manages data lifecycles and certain expiry policies at the collection level where supported by the environment.
- Reduces the need for every query to add `WHERE type = ...` over an overly broad collection.

The trade-off is more collections/indexes, more policies to manage, and more complex migrations. Do not create unbounded collections per user, order, or small entity.

## 6. Designing the Data Organization Model by Problem

Suppose we are building an e-commerce system with Spring Data Couchbase.

### Baseline Layout

~~~text
Bucket: commerce
├── Scope: catalog
│   ├── Collection: products
│   └── Collection: categories
├── Scope: sales
│   ├── Collection: orders
│   └── Collection: payments
└── Scope: customers
    └── Collection: profiles
~~~

This design separates **business domains** at the scope level and **document types** at the collection level. It fits when domains share a bucket and resource policies.

| Option | When It Fits | Considerations |
|---|---|---|
| One bucket, multiple scopes by domain | Multiple functional groups sharing resources | Clear structure, domain-level permissions |
| One scope, multiple collections by type | Small application, few business domains | Simple, but may need reorganization as scale grows |
| Separate bucket for special domain | Needs independent quota, storage, replicas, or operations | Higher administrative and resource overhead |
| Scope/collection per tenant | Few tenants with clear logical/permission isolation needs | Number of keyspaces, indexes, and operational tasks scales with tenants |
| Shared collection across tenants, distinguished by `tenantId` | Many tenants with application-layer isolation | Must prevent cross-tenant access via strict API/permission design and query predicates |

### Multi-Tenancy Has No Single Answer

With thousands of small tenants, a one-collection-per-tenant model can create an unmanageable number of collections/indexes and hit version limits. A shared collection with `tenantId` in keys/indexes is usually better operationally, but requires every read/write path to enforce tenant boundaries strictly.

Conversely, tenants requiring independent policies, dedicated permissions, or separate lifecycle management may justify separate scopes, collections, or buckets. **Separating collection names does not automatically guarantee security isolation** if the application account still has permissions across the whole bucket.

### Choosing Document IDs

Within a collection, generate stable, manageable IDs by convention:

~~~text
orders / order::1001
products / sku::A1
profiles / customer::87
~~~

If multiple tenants share a collection, consider incorporating the tenant into the key convention:

~~~text
tenant::42::order::1001
tenant::99::order::1001
~~~

When reading by ID, the application must still verify the caller's tenant; key naming does not replace authorization checks. When tenant-scoped routing or range queries are needed, consider key distribution characteristics, indexes, and actual access patterns.

## 7. Creating Buckets, Scopes, Collections, and Permissions

Buckets, scopes, and collections can be created via the Couchbase UI, CLI tools, or management APIs suited to your environment. Typical workflow:

1. Create bucket `commerce` with the required storage type, quota, replicas, and policies.
2. Inside the bucket, create scopes `sales` and `catalog`.
3. Inside `sales`, create collections `orders` and `payments`; inside `catalog`, create `products`.
4. Grant least-privilege permissions per application; application accounts should not have bucket or index creation/deletion permissions if they only read/write documents.
5. Configure indexes for field-based queries and test reads/writes from the SDK.

**By default, `_default` scope and `_default` collection exist** in buckets created under the collection model. Older applications may still be using `_default._default` without explicitly declaring it, so verify before changing configurations.

Never delete collections or buckets casually: deleting a container makes its contained data inaccessible via the previous path and can cause data loss. Recovery depends on backups/snapshots and environment capabilities.

## 8. Accessing a Collection with the Couchbase Java SDK

The Java SDK explicitly reflects the three-level path. The following brief example focuses on handles and KV operations:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Scope;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import java.time.Duration;

public class OrderKvExample {
    public static void main(String[] args) {
        // Use secure environment-specific configuration instead of sample values.
        Cluster cluster = Cluster.connect(
                "couchbase://localhost", "app-user", "example-password");

        try {
            Bucket bucket = cluster.bucket("commerce");
            bucket.waitUntilReady(Duration.ofSeconds(10));

            Scope scope = bucket.scope("sales");
            Collection orders = scope.collection("orders");

            JsonObject order = JsonObject.create()
                    .put("type", "order")
                    .put("tenantId", "tenant-42")
                    .put("status", "PAID")
                    .put("total", 1490000);

            orders.upsert("order::1001", order);
            JsonObject loaded = orders.get("order::1001").contentAsObject();
            System.out.println(loaded.getString("status"));
        } finally {
            cluster.disconnect();
        }
    }
}
~~~

In production, use proper TLS/Capella endpoints, store credentials in a secrets manager or protected configuration variables, and reuse cluster/SDK objects appropriately instead of creating a new connection per HTTP request.

**Key point:** `orders.get("order::1001")` searches only in `commerce.sales.orders`. It does not search in `commerce.sales.payments` even if that collection has an identical document ID. KV operations route to the Data Service by keyspace and ID without needing a GSI.

## 9. SQL++ Queries and Per-Collection Indexes

SQL++ uses the collection path to identify the data source:

~~~sql
SELECT
    META(o).id AS documentId,
    o.tenantId,
    o.status,
    o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "tenant-42"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

This query needs an appropriate index to perform well at scale. For example:

~~~sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    tenantId, status, createdAt DESC
);
~~~

To check whether Couchbase uses this index:

~~~sql
EXPLAIN
SELECT META(o).id AS documentId, o.tenantId, o.status, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "tenant-42"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

In the output, inspect `IndexScan`, `Fetch`, `Order`, and the selected index. The query above may still need a `Fetch` to retrieve `total` and any fields not in the index. A **covering index** is an optimization when avoiding `Fetch` justifies the index storage and update cost; measure in practice before adding extra fields.

Distinguish three cases:

- `GET` by document ID: KV, **no** primary/secondary index needed.
- SQL++ filtering by fields: typically uses an appropriate **secondary index** on the queried collection.
- SQL++ without a suitable index: may fail with a "no index" error or pick an inefficient plan, depending on existing indexes and query predicates.

**An index on `commerce.sales.orders` does not apply to `commerce.sales.payments`** even if they share the same field names. Collections define index boundaries; the Query Service processes queries and the Index Service maintains GSIs per keyspace.

### Querying Across Multiple Collections

SQL++ supports combining data from multiple collections when queries and permissions allow. For example:

~~~sql
SELECT
    META(o).id AS orderId,
    o.total,
    p.paymentStatus
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`sales`.`payments` AS p
  ON p.orderId = META(o).id
WHERE o.tenantId = "tenant-42";
~~~

This is a logical example: the `orderId` join key is application-managed. Actual JOIN performance and syntax support depend on Couchbase version, supported syntax, GSIs, and the query plan; evaluate `EXPLAIN` on both sides. No automatic foreign key constraint is created just because two documents share a related ID.

## 10. Mapping Bucket/Scope/Collection in Spring Data Couchbase

Spring Data Couchbase maps Java objects to documents, providing repositories for CRUD, `CouchbaseTemplate` for finer-grained control, and SQL++ for field-based queries. Understand the three configuration layers:

| Aspect | Example | Meaning |
|---|---|---|
| Application bucket | `commerce` | The bucket Spring Data/SDK connects to |
| Entity scope | `@Scope("sales")` | The entity's collection scope |
| Entity collection | `@Collection("orders")` | Where the entity is stored |
| Entity ID | `@Id` | Document key used in KV |
| Document field | `@Field` or equivalent mapping | JSON field name in the document |

### Entity Example

~~~java
import org.springframework.data.annotation.Id;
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

    @Field
    private String tenantId;

    @Field
    private String status;

    @Field
    private Long total;

    public OrderDocument() {}

    public OrderDocument(String id, String tenantId,
                         String status, Long total) {
        this.id = id;
        this.tenantId = tenantId;
        this.status = status;
        this.total = total;
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public Long getTotal() { return total; }
}
~~~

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

Usage example:

~~~java
OrderDocument order = new OrderDocument(
        "order::1001", "tenant-42", "PAID", 1490000L);

// ID-based operations typically use the KV path to the mapped collection.
orderRepository.save(order);
OrderDocument loaded = orderRepository.findById("order::1001")
        .orElseThrow();

// Derived field queries typically require SQL++ and an appropriate GSI.
List<OrderDocument> paidOrders =
        orderRepository.findByTenantIdAndStatus("tenant-42", "PAID");
~~~

**Note on version compatibility:** annotations, configuration syntax, and scope/collection support levels must match your Spring Boot + Spring Data Couchbase version. The example above illustrates a Spring Data Couchbase version that supports `@Scope` and `@Collection`.

### What to Check for Auto-Generated Repository Queries?

Spring Data Couchbase may include an entity type discriminator, commonly the `_class` field, when generating SQL++ from repository methods. Thus, the Java query:

~~~java
findByTenantIdAndStatus("tenant-42", "PAID")
~~~

is not necessarily identical to a handwritten SQL++ statement filtering only on `tenantId` and `status`. You should:

1. Verify that the generated query targets `commerce.sales.orders`.
2. Check any auto-added mapping predicates, such as the entity type discriminator field.
3. Design an index matching the executed query and verify with `EXPLAIN`.
4. Ensure the application account has permissions on the required collections/indexes.

If an entity has the wrong scope/collection configuration, you may get a collection-not-found error or empty results even though the ID exists **in another collection**.

### CouchbaseTemplate and Collections

`CouchbaseTemplate` provides entity-based operations and lower-level APIs depending on the version. When an application accesses multiple collections, organize entity mappings or specify scope/collection using the APIs supported by your version. Do not assume a default template can automatically infer the right collection from an ID alone.

Distinguish clearly: **repository name** is a Java interface name; **collection name** is a Couchbase keyspace name. The two names do not have to match.

## 11. TTL, CAS, Transactions, and Collection Boundaries

### 11.1. TTL/Expiry

TTL specifies that a document expires after a duration or at a specific timestamp. Couchbase supports per-document expiry, and depending on version/configuration, bucket-level or collection-level settings may also be available.

Application use cases:

- `sessions`: login session documents with a limited lifetime.
- `carts`: inactive shopping carts cleaned up after some period.
- `orders`: orders are usually retained much longer and should not have a short TTL.

**Do not apply the same TTL policy to every collection.** Separating `sessions` and `orders` into distinct collections makes data lifecycle expectations explicit. A TTL on one collection **does not automatically alter** the TTL of another collection.

Verify precedence rules among write-level expiry, bucket/collection settings, document updates, and features like preserve-expiry for your exact SDK/server version. Do not treat TTL as a compliance retention tool in place of verified backup, archiving, and deletion policies.

### 11.2. CAS (Compare-And-Swap)

CAS is a **per-document** version token. After reading a document, an application can use CAS for conditional writes: if another writer modified the document in the meantime, the operation is rejected instead of silently overwriting.

CAS belongs to document metadata; it is not a bucket/scope/collection-wide property and does not group multiple documents into a transaction.

SDK example illustrating conditional update:

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;
import com.couchbase.client.java.kv.GetResult;

GetResult current = orders.get("order::1001");
JsonObject updated = current.contentAsObject()
        .put("status", "SHIPPED");

orders.replace(
        "order::1001",
        updated,
        replaceOptions().cas(current.cas())
);
~~~

If CAS no longer matches, handle the conflict according to business logic (re-read, merge, or return an error); do not retry infinitely with stale data.

### 11.3. Transactions

When a business workflow must update multiple documents—such as creating an order and recording payment status—consider transactions if atomicity is required. Having documents in different collections **does not inherently prevent** transactions: support depends on the transaction API, bucket type, service setup, and Couchbase version.

Transactions carry execution overhead and usage constraints. They do not replace proper ID design, business invariants, or idempotency safeguards when operations are retried.

### 11.4. Query Consistency Across Collections

After writing a document via KV, a SQL++ query using a GSI may not see the change immediately because index updates are asynchronous. This is a **scan consistency** issue, not a wrong-collection issue if mapping is already correct.

For workflows requiring read-your-own-writes, consider KV reads by ID or configuring appropriate Query/SDK consistency such as `request_plus` or mutation-state-based consistency where supported. Enable stronger wait levels only on query paths that genuinely need them, as they can increase latency.

## 12. Security and Data-Path Authorization

Good organization enables least-privilege access control:

| Component | Requirement | Permission Guideline |
|---|---|---|
| Product management API | Read/write `commerce.catalog.products` | Grant only required permissions on the catalog collection |
| Order API | Read/write `commerce.sales.orders` | Should not automatically have write access to `catalog.products` |
| Reporting service | Query multiple collections | Grant read/query permissions as needed; restrict writes |
| Migration/index tooling | Modify keyspaces/indexes | Use a separate operational account; avoid giving admin rights to apps |

RBAC must align with KV operations, SQL++ queries, and index management. If a query JOINs another collection without read permission on that collection, the query can fail even if the primary collection is accessible.

Couchbase authorization is **one control layer**. When multiple tenants share one application account, application code must still enforce `tenantId` predicates, validate user-supplied IDs, and prevent cross-tenant data leaks.

## 13. Migrating and Changing Keyspace Structure

When moving from `_default._default` to `sales.orders`, do not simply change Java annotations and assume data will move automatically. This is a **storage path** change.

A careful migration plan may include:

1. Identifying the source collection, target collection, and every endpoint/repository/query using the old keyspace.
2. Creating the target scope/collection and permissions; creating necessary indexes before switching the application to the new queries.
3. Copying or moving documents to the target collection via appropriate tooling/batch jobs; preserving IDs, payloads, expiry, and required metadata per business needs.
4. Validating counts, sample records, document IDs, permissions, and query plans; planning how to handle writes arriving during migration.
5. Cutting over the application in a controlled manner; monitoring for collection-not-found, document-not-found, and missing-index errors.
6. Cleaning up the old collection only after full verification, backups, and agreement on decommissioning the old path.

**There is no universal "rename collection = move documents" rule** across all versions. If a rename/move operation is offered, verify its exact capabilities, scope, and side effects.

## 14. Common Errors and How to Diagnose Them

| Symptom | Causes to Check | Resolution |
|---|---|---|
| `DocumentNotFound` even though ID is visible in console | ID is in a different bucket/scope/collection | Log the active keyspace and compare with where the data actually lives |
| `CollectionNotFound` | Collection not created yet, misconfigured, or stale SDK metadata | Verify exact names, schema deployment, and connectivity |
| SQL++ returns empty but KV finds the document | Querying wrong keyspace, mismatched filter predicates, or GSI lag | Check `FROM`, entity mapping, and scan consistency |
| Query missing index | No GSI created on the queried collection | Create a query-driven index and inspect `EXPLAIN` |
| App can access wrong tenant | Overly broad app permissions or missing tenant filter | Tighten RBAC and enforce authorization on every access path |
| Rapidly growing number of indexes/collections | Over-granular collection splitting, especially per-user/per-tenant | Consider a shared model with `tenantId` and appropriate indexes |
| Slower writes after creating many collections/indexes | Index maintenance overhead and fragmented resources | Identify actively used indexes and drop redundant ones via change management |
| Documents disappearing over time | TTL/expiry enabled on document, collection, or bucket | Check expiry settings and write/update operations |

**Pragmatic diagnostic order:** verify bucket → scope → collection → document ID → permissions → KV vs. SQL++ method → indexes → consistency/TTL → cluster resources. This avoids debugging the Query/Index Service when the real mistake is simply a wrong data path.

## 15. Practice Exercises

### Exercise 1: Designing an Ordering System

You need to store `products`, `orders`, `payments`, and `sessions` in the same application. Propose a bucket/scope/collection layout, explain why `sessions` may need a shorter lifecycle than `orders`, and state whether a separate bucket is needed.

**Hint:** use one `commerce` bucket if resource/policy needs align; separate scopes by business domain and collections by type; consider expiry on the session collection. Split buckets only when true resource or operational policy isolation is needed.

### Exercise 2: Two Documents with the Same ID

`commerce.sales.orders` contains `1001`; `commerce.sales.payments` also contains `1001`. Is this valid? Which document does `orders.get("1001")` read?

**Answer:** valid, because document IDs only need to be unique within a collection; the call reads document `1001` from `orders` and does not search `payments`.

### Exercise 3: Repository Moving Collections

You move the `OrderDocument` entity from `_default._default` to `sales.orders`, and the `findById` API starts reporting missing documents. List the verification steps.

**Hint:** verify bucket annotation/config, confirm the target collection exists, check the ID, verify data migration, check account permissions, and review related queries/indexes; do not immediately blame Spring Data.

### Exercise 4: Optimizing a Query

An application needs to find a tenant's orders by status, sorted by newest first. Write a SQL++ query on `commerce.sales.orders`, create an initial secondary index on `tenantId`, `status`, and `createdAt`, and use `EXPLAIN` to inspect scan/fetch/sort behavior.

### Exercise 5: Tenant Isolation

A system starts with 20 large tenants and expects to grow to tens of thousands of small tenants. Would you choose a collection-per-tenant strategy or a shared collection with `tenantId`? List the factors regarding keyspace limits, indexes, permissions, operational cost, and isolation goals before deciding.

## 16. Summary

**Bucket** defines the storage area and resource policies; **scope** groups collections by logical domain; **collection** is the boundary for managing documents, KV paths, SQL++ queries, and indexes. For Spring Data Couchbase, getting the keyspace layout right from the start ensures consistent document mapping and repositories, accurate `CouchbaseTemplate` access, well-scoped indexes, and proper application of TTL, CAS, and transactions.

When designing, start with the question **"Which domain does this data belong to, how is it read/written, and what policies does it require?"** before deciding to split buckets, scopes, or collections.
