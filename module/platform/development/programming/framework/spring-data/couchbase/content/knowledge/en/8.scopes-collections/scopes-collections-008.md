# Organizing Multiple Data Types in a Single Bucket with Spring Data Couchbase

A real-world application rarely stores only one document type. An e-commerce system has **customers, products, orders, login sessions, and audit events**; each type has different query patterns, permissions, and lifecycles. Couchbase allows placing all of them inside **a single bucket**, using **scopes** and **collections** to organize by domain without creating a separate bucket for every data type.

This lesson belongs to the **Scopes and Collections** chapter of the `SPRING_DATA_COUCHBASE` module. We will design a multi-type structure inside a single bucket, map it with Spring Data Couchbase, create SQL++ queries and indexes, and evaluate the impact on TTL, CAS, transactions, reactive APIs, and operations.

After this lesson, you will be able to:

- Clearly distinguish the responsibilities of buckets, scopes, and collections when storing multiple document types.
- Choose between **one collection per type** and **multiple types in a shared collection**.
- Design keys, entity mappings, repositories, and queries tailored to each dataset.
- Decide where to place indexes, permissions, TTL policies, and isolation boundaries within the same bucket.
- Plan data structure changes without causing the application to read from the wrong collection.

## 1. Three Levels of Data Organization

In Couchbase Server, the standard path to a set of documents has the form:

```text
<bucket>.<scope>.<collection>
```

For example, `shop.commerce.orders` means the `orders` collection inside the `commerce` scope belonging to the `shop` bucket.

| Level | Role | Characteristics to Understand |
| --- | --- | --- |
| **Bucket** | Top-level storage space | Holds resource allocations and many bucket-level policies; collections within the same bucket share those resources. |
| **Scope** | Groups collections along logical boundaries | Convenient for managing business domains, organizing permissions, and setting query contexts. |
| **Collection** | A set of documents read/written by applications | Has its own key namespace and can hold appropriate indexes, permissions, and expiration configurations. |
| **Document** | A JSON record or value stored by ID | Not forced into a rigid schema merely by sharing a collection. |

A newly created bucket contains a `_default` scope and a `_default` collection inside it. Application-created collections can live in the `_default` scope or in custom scopes. A custom scope **does not have** a special collection named `_default`.

For example, `shop._default._default` is the default location; `shop.commerce.orders` is the explicit location for orders. Both collections can contain the key `order::1001` without representing a single shared document.

## 2. Sample Design: One Bucket for an E-Commerce System

Consider an application with four functional areas: commerce, product catalog, identity, and operations. One structural option:

```text
bucket: shop
├── scope: commerce
│   ├── collection: customers
│   ├── collection: orders
│   └── collection: carts
├── scope: catalog
│   ├── collection: products
│   └── collection: categories
├── scope: identity
│   └── collection: sessions
└── scope: operations
    ├── collection: audit_events
    └── collection: jobs
```

Each level serves a specific design decision:

- `shop` is the shared bucket, avoiding creating a new bucket for every entity.
- `commerce` and `catalog` are two business domains with different queries and owning teams.
- `identity` holds short-lived sessions requiring narrow access permissions.
- `operations` stores events and job states for monitoring and incident troubleshooting.
- Individual collections (`orders`, `products`, `sessions`) allow separating indexes and certain policies per data type.

Initial decision table:

| Document Type | Proposed Keyspace | Common Access Patterns | Lifecycle |
| --- | --- | --- | --- |
| Customer | `shop.commerce.customers` | Lookup by ID, email | Long-term; mind personal data handling. |
| Order | `shop.commerce.orders` | ID, `customerId`, `createdAt`, `status` | Long-term; often requires historical archiving. |
| Shopping cart | `shop.commerce.carts` | By `customerId` or `cartId` | Can expire after inactivity. |
| Product | `shop.catalog.products` | SKU, `categoryId`, active status | Updated frequently, many filter queries. |
| Login session | `shop.identity.sessions` | Read/write by session ID | Short-lived, uses expiry. |
| Audit event | `shop.operations.audit_events` | By `subjectId`, timestamp, action | Follows retention and audit policies. |

This is **one design option**, not a Couchbase rule requiring every entity to have its own collection. Good design is driven by access patterns, security, indexing, and lifecycle needs.

## 3. Two Strategies for Organizing Multiple Document Types

### 3.1. One Collection per Document Group

With this approach, `OrderDocument` is stored in `commerce.orders`, `CustomerDocument` in `commerce.customers`, and `ProductDocument` in `catalog.products`.

**Advantages:**

- SQL++ queries explicitly show the data source by business domain.
- Indexes target each type's fields, avoiding unnecessary indexing of other document types.
- Permissions can be granted per scope/collection according to roles.
- Easier TTL management for data groups with distinct lifecycles.
- Identical keys across collections do not collide.

**Limitations:**

- More scopes/collections/indexes to create, manage, and deploy.
- Queries needing data from multiple collections must explicitly reference each keyspace and use appropriate query or KV flows.
- Creating a separate collection for every tiny entity can unnecessarily increase resource count and administrative overhead.

### 3.2. Multiple Document Types in the Same Collection

Couchbase does not enforce a fixed schema on a collection. Orders and invoices can share a collection named `commerce.records`:

```json
{
  "type": "order",
  "customerId": "customer::42",
  "status": "CONFIRMED",
  "total": 1250000
}
```

```json
{
  "type": "invoice",
  "orderId": "order::1001",
  "invoiceNumber": "INV-2026-001",
  "paid": true
}
```

When querying, you must filter by type:

```sql
SELECT META(r).id AS documentId, r.status, r.customerId
FROM `shop`.`commerce`.`records` AS r
WHERE r.type = "order" AND r.customerId = "customer::42";
```

**Advantages:** fewer administrative resources to manage; well suited when document types have similar access requirements and lifecycles or are processed together.

**Drawbacks:** document types must be strictly discriminated; collection-level indexes, permissions, or TTLs are harder to separate if the stored types have different needs. Queries and mappings can grow complex when one collection holds many schemas.

Besides a domain `type` field, Spring Data Couchbase may store metadata identifying the Java entity (typically `_class`) and use it in repository-generated queries. **Do not assume an application-defined `type` field automatically replaces Spring Data's mapping metadata.** When reading/writing via the raw SDK or migrating documents, preserve the fields expected by Spring Data's data access layer.

### 3.3. Which Strategy Should You Choose?

| Criterion | Multiple Collections | Shared Collection |
| --- | --- | --- |
| Frequent queries per distinct type | Easy to restrict keyspace and indexes by type | Requires appropriate type filter conditions. |
| Different access roles | Collection-level authorization is convenient | Collection permissions do not separate document types. |
| Significantly different TTLs | Configurable per collection | Primarily controlled via per-document expiry. |
| Few types, small data scale | May increase number of resources to manage | Simpler if schemas and permissions align. |
| Operations spanning multiple types | May require JOINs or multiple KV calls | Same dataset, though relationships still need handling. |
| Separating operational teams and ownership | Clear boundaries by domain/team | Shared dependencies easily emerge. |

A practical rule of thumb: **split collections when differences in access patterns, indexing, permissions, or lifecycles are significant**. Do not split simply because each Java class has a different name.

## 4. Key Design: Independent Keyspaces Still Need Conventions

Within a single collection, document IDs must be unique. Two different collections may share identical IDs. Even so, key conventions aid debugging and data correlation.

Examples:

```text
commerce.customers
  customer::42
  customer::43

commerce.orders
  order::1001
  order::1002

catalog.products
  product::SKU-123

identity.sessions
  session::opaque-identifier
```

Prefixes like `order::` are not mandatory Couchbase syntax. They help when an application needs to distinguish ID types in logs, import/export pipelines, or when multiple document types share a single collection.

**Separate two concepts:**

1. `keyspace` identifies where it is stored: `shop.commerce.orders`.
2. `document ID` identifies the document inside that location: `order::1001`.

Never use a document key alone to assume an entity exists anywhere across the entire bucket. To read a document, you must know the exact **collection + ID**.

### Relationships Between Documents

An order can store a customer ID instead of embedding all customer details:

```json
{
  "customerId": "customer::42",
  "status": "CONFIRMED",
  "items": [
    { "productId": "product::SKU-123", "quantity": 2 }
  ]
}
```

This keeps order documents compact and avoids duplicating frequently changing customer data. However, it **does not create foreign keys** like in a relational database. The application must define how to validate references, keep updates consistent, and handle cases where a referenced document no longer exists.

For data read together that rarely changes independently, **embedding** may be better than storing references. Choose based on access patterns rather than applying a single universal rule.

## 5. Mapping Each Data Type with Spring Data Couchbase

Spring Data Couchbase supports `@Scope` and `@Collection` to specify the storage target per entity. The exact imports are:

```java
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;
```

The entity examples below assume the configured bucket is `shop`.

### 5.1. Order Entity

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    private String customerId;
    private String status;
    private Instant createdAt;

    public OrderDocument() {}

    // Constructors, getters, and setters for fields omitted.
}
```

### 5.2. Customer Entity

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@Scope("commerce")
@Collection("customers")
public class CustomerDocument {

    @Id
    private String id;

    private String displayName;
    private String email;

    public CustomerDocument() {}

    // Getters and setters omitted.
}
```

### 5.3. Product Entity

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@Scope("catalog")
@Collection("products")
public class ProductDocument {

    @Id
    private String id;

    private String categoryId;
    private String displayName;
    private boolean active;

    public ProductDocument() {}

    // Getters and setters omitted.
}
```

With this mapping, the three document types reside at:

| Entity | Bucket | Scope | Collection |
| --- | --- | --- | --- |
| `OrderDocument` | `shop` | `commerce` | `orders` |
| `CustomerDocument` | `shop` | `commerce` | `customers` |
| `ProductDocument` | `shop` | `catalog` | `products` |

Note that annotations **do not create scopes or collections on the server**. Before running the application, provision the resources and appropriate access permissions.

### 5.4. Independent Repositories per Type

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByCustomerId(String customerId);

    List<OrderDocument> findByStatus(String status);
}

public interface CustomerRepository
        extends CouchbaseRepository<CustomerDocument, String> {
}

public interface ProductRepository
        extends CouchbaseRepository<ProductDocument, String> {

    List<ProductDocument> findByCategoryId(String categoryId);
}
```

The repositories above use entity metadata to route to different collections when no higher-precedence override exists. Having three repositories **does not require three buckets**.

`findById` methods typically use Key/Value (KV) access when the ID is known. Finders such as `findByCustomerId` generally generate SQL++ queries and require suitable indexes on the target collection.

## 6. Shared Bucket Configuration and Scope Selection

A minimal Spring Boot configuration for a shared bucket:

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
  data:
    couchbase:
      bucket-name: shop
```

Username and password credentials should be supplied via secure configuration or runtime environment variables; the example above shows only the parts related to data structure.

If most entities belong to the `commerce` scope, you can set a default scope:

```yaml
spring:
  data:
    couchbase:
      bucket-name: shop
      scope-name: commerce
```

Then, entities **without `@Scope`** can take their scope from baseline configuration. An entity with `@Scope("catalog")` still uses the `catalog` scope because annotations take higher precedence than global configuration.

This lets an application use **one bucket** with multiple scopes without changing bucket names for each data type.

### Precedence Order When Selected in Multiple Places

Spring Data Couchbase routes scopes/collections with precedence from highest to lowest:

1. `inScope()/inCollection()` on a fluent Template operation.
2. `withScope()/withCollection()` on a supported Template/repository instance.
3. Annotation on a repository method.
4. Annotation on a repository interface.
5. Annotation on an entity.
6. Default configuration.

Therefore, you cannot inspect `application.yml` alone and conclude that every document is stored in the same scope.

## 7. CouchbaseTemplate When Accessing Multiple Collections in One Service

In many cases, repositories suffice for CRUD; when fine-grained per-operation control is needed, `CouchbaseTemplate` can select scope/collection via its fluent API.

Example reading an order:

```java
OrderDocument order = couchbaseTemplate
    .findById(OrderDocument.class)
    .inScope("commerce")
    .inCollection("orders")
    .one("order::1001");
```

Reading a product:

```java
ProductDocument product = couchbaseTemplate
    .findById(ProductDocument.class)
    .inScope("catalog")
    .inCollection("products")
    .one("product::SKU-123");
```

Both calls use the **same Template** and the same `shop` bucket, yet read from two different keyspaces. This API fits well when one service orchestrates multiple data groups or selects collections at runtime.

A repository extending `DynamicProxyable<RepositoryType>` can also switch targets dynamically via `withScope()/withCollection()`. However, if an entity always belongs to a fixed collection, annotations on the entity or repository are usually easier to follow.

## 8. SQL++ and Per-Collection Indexes

When separating multiple document types into distinct collections, each SQL++ query must point to the right keyspace.

### 8.1. Querying Orders by Customer

```sql
SELECT META(o).id AS documentId,
       o.customerId,
       o.status,
       o.createdAt
FROM `shop`.`commerce`.`orders` AS o
WHERE o.customerId = "customer::42"
ORDER BY o.createdAt DESC
LIMIT 20;
```

A starting index could be:

```sql
CREATE INDEX ix_orders_customer_created
ON `shop`.`commerce`.`orders`(customerId, createdAt DESC);
```

Actual indexes should be tuned based on the final query, the `EXPLAIN` execution plan, and any entity-type filter conditions Spring Data may add.

### 8.2. Querying Products by Category

```sql
SELECT META(p).id AS productId,
       p.displayName,
       p.categoryId
FROM `shop`.`catalog`.`products` AS p
WHERE p.categoryId = "category::electronics"
  AND p.active = TRUE;
```

An index serving this type of query:

```sql
CREATE INDEX ix_products_category_active
ON `shop`.`catalog`.`products`(categoryId, active);
```

There is no reason to include an order's `customerId` field in an index on `catalog.products`; each collection has its own index set serving its own actual queries.

### 8.3. Querying Across Multiple Collections

When a report requires data from both orders and customers, you can evaluate a SQL++ JOIN, two KV calls in application code, or a dedicated aggregated read model.

Conceptual example of a JOIN by customer key:

```sql
SELECT META(o).id AS orderId,
       o.status,
       c.displayName AS customerName
FROM `shop`.`commerce`.`orders` AS o
JOIN `shop`.`commerce`.`customers` AS c
  ON KEYS o.customerId
WHERE o.status = "CONFIRMED";
```

This statement uses the customer key in `o.customerId` to fetch documents from the `customers` collection. When implementing, verify syntax, read permissions, and the query plan on your Couchbase version. Never assume cross-collection JOINs are always fast or always the best choice.

**Rule:** create indexes on the collection being queried. An index on `shop.commerce.orders` does not automatically serve `shop.catalog.products` or `shop.commerce.customers`.

## 9. TTL: Data Types with Different Lifetimes

Multiple data types in the same bucket often have different expiration requirements:

| Collection | TTL Need | Recommendation |
| --- | --- | --- |
| `commerce.orders` | Retained long-term for business operations | Do not apply arbitrary short expiries. |
| `commerce.carts` | Inactive carts can expire | Use a business-appropriate expiry; consider collection `maxTTL`. |
| `identity.sessions` | Login sessions are usually short-lived | Set expiry on write or use an appropriate collection policy. |
| `operations.audit_events` | Governed by retention policy | Confirm retention requirements before applying TTL. |

Couchbase allows setting `maxTTL` on **buckets** and **collections**; scopes **do not have** a `maxTTL` attribute. In certain configurations, a collection `maxTTL = 0` means inherit the bucket policy, while `-1` may prevent inheriting the bucket value depending on version capabilities. A non-zero `maxTTL` can enforce an upper bound on document expiry. Therefore, verify the actual active policy rather than assuming "0 means documents never expire."

Java SDK example setting expiry when writing a session to an existing collection:

```java
import java.time.Duration;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

Collection sessions = cluster
    .bucket("shop")
    .scope("identity")
    .collection("sessions");

sessions.upsert(
    "session::opaque-id",
    JsonObject.create()
        .put("userId", "customer::42")
        .put("state", "ACTIVE"),
    upsertOptions().expiry(Duration.ofMinutes(30))
);
```

This snippet uses the Java SDK to illustrate write-time expiry. If the system uses Spring Data repositories or Templates, design expiry setting via those APIs and collection policies; do not assume merely separating collections sets a lifetime automatically.

**Note:** document expiration is a lifecycle management mechanism; for audit or business-critical data, weigh legal retention and recovery requirements before allowing automatic deletion.

## 10. Permissions and Isolation Levels Within a Single Bucket

Couchbase supports granting permissions at appropriate granularities, including scope and collection, based on the application account's roles. When sharing one bucket, you can design:

| Service | Collections to Access | Permission Scope to Consider |
| --- | --- | --- |
| Order Service | `commerce.orders`, possibly read access to `commerce.customers` | Only the required operations and collections. |
| Catalog Service | `catalog.products`, `catalog.categories` | Read/write permissions scoped to catalog operations. |
| Identity Service | `identity.sessions` | KV/Query permissions needed for sessions. |
| Audit Reader | `operations.audit_events` | Typically read/query-only for reporting roles. |

**Collections establish logical permission boundaries**, though they do not automatically provide physical resource isolation. If an overly broad bucket-level role is granted, the account can still read collections beyond the service's needs.

In multi-tenant systems, you can consider a scope per tenant when tenant counts and operations allow. If there are too many tenants or frequent tenant creation/deletion, creating a separate collection for every tenant can sharply increase management overhead and hit version limits. In that case, evaluate sharing a collection with a `tenantId` field, proper indexes, and strict application-level authorization checks.

**Never accept arbitrary scope/collection names directly from requests without authorization checks.** Runtime keyspace selection must come from system-controlled mappings.

## 11. CAS, Transactions, and Consistency Across Data Types

### 11.1. CAS Lives on Each Document

Couchbase uses CAS (*Compare-And-Swap*) to help detect conflicts when updating documents. In Spring Data, `@Version` is a key mechanism to learn for managing optimistic locking.

Conceptual example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Version
    private long version;

    private String status;

    // Constructors, getters, and setters omitted.
}
```

Each document is managed within its own collection. Two documents sharing the same key in two collections do not share CAS or version state.

### 11.2. Splitting Collections Does Not Create Transactions

Sometimes placing an order involves multiple documents: a new order, shopping cart, and inventory count. Sequential writes across multiple collections using independent `save` calls **do not automatically form a transaction**.

If business logic requires operations to be atomic, choose the appropriate Couchbase transaction API and check Spring Data/SDK support conditions, retry behavior, and performance limits. Organizing multiple collections does not replace transaction design.

### 11.3. SQL++ Queries May Lag Behind Recent Writes

KV `findById` usually reads directly by key, whereas property-based finders use SQL++ and indexes. After a successful write, an index may take time to update; a subsequent SQL++ query might not yet see the new document under default scan consistency.

Distinguish three different causes:

1. **Wrong collection:** the query targets a different keyspace from where the document was written.
2. **Missing index/permissions:** the Query Service cannot execute or picks an unsuitable plan.
3. **Index lag:** the document is already in KV, but not yet visible under the query's consistency setting.

Separating collections makes verifying the keyspace even more essential.

## 12. Using Reactive Repositories with Multiple Data Types in One Bucket

Spring Data Couchbase supports `ReactiveCouchbaseRepository` so applications can work with Reactor.

Example session repository:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;
import reactor.core.publisher.Flux;

@Scope("identity")
@Collection("sessions")
public interface SessionRepository
        extends ReactiveCouchbaseRepository<SessionDocument, String> {

    Flux<SessionDocument> findByUserId(String userId);
}
```

With the corresponding entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class SessionDocument {

    @Id
    private String id;

    private String userId;
    private String state;

    public SessionDocument() {}

    // Getters and setters omitted.
}
```

Reactive repositories still require valid scopes/collections and appropriate indexes for query finders. Returning `Mono` or `Flux` does not cause Couchbase to create collections or modify TTLs automatically.

An application can combine **synchronous repositories** for traditional workflows and **reactive APIs** for asynchronous pipelines, provided clear boundaries are maintained; never call `block()` on the event loop of a reactive application.

## 13. A Collection Is Not a Mini-Bucket

Creating multiple collections in the same bucket helps logical organization, but you must understand the isolation boundaries.

**Aspects that can differ across collections** include keyspace names, document sets, indexes, collection-level access permissions, and certain expiry/replication policies depending on version and configuration capabilities.

**Aspects that remain at the bucket or cluster level** include shared storage resources and bucket-level operational policies. A collection does not have an independent memory quota, replica configuration, resource priority, or backup schedule equivalent to a separate bucket.

Therefore, if a workload requires:

- Clearly isolated storage allocations or compute/memory resources;
- Protection against heavy load impact from another application;
- Bucket-level administrative/security policies and independent operational lifecycles;

then evaluate creating a **separate bucket** rather than just adding another scope or collection. Conversely, multiple entities with similar infrastructure requirements can usually share one bucket and separate by collection.

### Resource Limit Considerations

Couchbase has limits on the number of scopes/collections and related resources; exact limits can depend on version/edition and deployment environment. Never design under the assumption that unlimited collections can be created. For multi-tenant systems, check the official limits of your running version before choosing a "one collection per tenant" model.

## 14. Deployment Preparation and Operational Observability

### 14.1. Provision Resources Before Running the Application

`@Scope` and `@Collection` mappings **do not create resources automatically**. Operators can create scopes/collections via the Console, management SDK, CLI, REST, or SQL++.

Illustrative DDL example:

```sql
CREATE SCOPE `shop`.`commerce`;
CREATE COLLECTION `shop`.`commerce`.`orders`;
CREATE COLLECTION `shop`.`commerce`.`customers`;

CREATE SCOPE `shop`.`catalog`;
CREATE COLLECTION `shop`.`catalog`.`products`;
```

These statements assume bucket `shop` already exists and the executing account has administrative privileges. In a deployment pipeline, check existing resources, handle already-created cases, and avoid running DDL automatically on every application startup.

### 14.2. Recommended Rollout Workflow

1. **Finalize the model:** document buckets, scopes, collections, owners, document types, key patterns, and retention.
2. **Provision resources:** create scopes/collections per administrative and environment procedures.
3. **Grant permissions:** ensure service accounts hold only the necessary privileges on the exact keyspaces.
4. **Create indexes:** base them on the actual SQL++ queries for each collection.
5. **Update code:** configure entities, repositories, Templates, and queries for their respective keyspaces.
6. **Test:** key-based KV, SQL++ finders, expiry, permissions, CAS, and multi-document flows.
7. **Monitor:** track data size, indexes, query latency, authorization errors, and wrong-collection accesses.

Avoid naming collections after temporary Java class names if the business model is likely to outlive the current code structure. Use stable, convention-based names.

## 15. When You Need to Split Data Out of an Existing Collection

Suppose version 1 stored customers, orders, and products together in `shop._default._default`, distinguished by a `type` field. Later, you want to split them into three domain collections.

**Key steps:**

1. **Inventory existing data:** identify documents by type, keys, Spring Data metadata, expiry, and all readers/writers.
2. **Create target keyspaces:** `commerce.orders`, `commerce.customers`, `catalog.products`.
3. **Prepare indexes, permissions, and TTL** on each new collection.
4. **Choose a migration method:** ETL tool, SDK, SQL++, or custom pipeline; preserve keys, payloads, and attributes that must be retained.
5. **Control concurrent writes:** if the application continues writing, establish dual-write, synchronization, phased cutover, or a business-approved write freeze window.
6. **Update mappings:** update `@Scope/@Collection`, repositories, Templates, and any SQL++ statements with hardcoded keyspaces.
7. **Reconcile:** verify counts, sample payloads, key sets, indexes, queries, permissions, and expiry behavior.
8. **Clean up old data safely:** proceed only with a rollback plan in place and after confirming no application flows depend on the old collection.

**Changing annotations is not a migration.** If the same key exists in both the old and new collections, they remain two independent documents.

## 16. Common Design Mistakes

| Symptom | Common Cause | Solution |
| --- | --- | --- |
| Most documents land in `_default._default` despite multiple entities. | Mapping lacks collection or uses default configuration. | Define expected keyspaces and add explicit mappings where needed. |
| `findById` cannot find an ID visible in the Console. | Reading from the wrong scope/collection. | Compare full `bucket.scope.collection` and key. |
| Order query finders work, while Product fails with an index error. | Missing index on `catalog.products`. | Inspect the actual SQL++ and create the index on the right collection. |
| Sessions do not expire as expected. | Missing expiry or misunderstanding `maxTTL` inheritance. | Check document expiry, collection, and bucket settings. |
| A service can read another domain's data. | Overly broad role granted, despite separate collections. | Review RBAC and application permissions. |
| Multiple collections still impact each other's performance. | Collections share bucket/cluster resources. | Evaluate infrastructure, workloads, indexes, or a separate bucket if needed. |
| Old data disappears from results after changing annotations. | Mapping changed without migrating documents. | Plan data migration and reconciliation. |
| One collection holding multiple schemas causes incorrect query results. | Missing type-discrimination conditions or inconsistent metadata. | Use verified type discriminators, mappings, and indexes. |
| Using one collection for all tenants without checking `tenantId`. | No tenant-level authorization boundary. | Enforce tenant checks in the application and appropriate permissions. |

## 17. Scenario Exercise

**Scenario:** You need to design storage for an ordering application with 100,000 orders, 10,000 products, short-lived login sessions, and audit data. The project uses a single bucket `shop`.

**Question 1:** Is it mandatory to create four separate buckets for these four data types?

**Answer:** No. All data types can reside in the same bucket and be separated using scopes/collections, provided bucket-level resource and governance needs align.

**Question 2:** Why should sessions and orders be considered for two separate collections?

**Answer:** Their lifecycles and access permissions differ; sessions typically need short expiries, while orders must be retained longer and have distinct domain indexes.

**Question 3:** Both `shop.commerce.orders` and `shop.catalog.products` contain key `item::1`. Does this cause a conflict?

**Answer:** No. Keys only need to be unique within each collection. Nevertheless, clear ID conventions are recommended to avoid operational confusion.

**Question 4:** If `OrderRepository.findByCustomerId(...)` fails after splitting collections, what should you check?

**Answer:** Scope/collection mapping, the SQL++ generated by the repository, permissions, and indexes on `shop.commerce.orders`.

**Question 5:** Is setting `maxTTL` on the `identity` scope the right way to ensure all sessions expire?

**Answer:** No. Scopes do not support `maxTTL`. You must set expiry on documents or configure a `maxTTL` policy on the appropriate collection/bucket.

**Question 6:** Does changing `@Collection("orders")` on an entity automatically move old documents from `_default._default` to `commerce.orders`?

**Answer:** No. You must migrate the data and verify it independently.

## Conclusion

**Organizing multiple data types in a single bucket** is a design problem driven by business requirements: the bucket provides shared storage space, scopes group collections, and collections establish boundaries for document sets, indexes, and access permissions. In Spring Data Couchbase, `@Scope`, `@Collection`, repositories, and `CouchbaseTemplate` must stay aligned with provisioned keyspaces.

Keeping multiple document types in a single collection can be reasonable if they share similar access patterns and lifecycles. Splitting collections helps when distinct policies, indexes, permissions, or clarity are required. Whichever approach you choose, never mistake a collection's logical boundary for bucket-level resource isolation; carefully verify TTL, CAS, transactions, reactive flows, and data migration as the system evolves.

## References

- [Couchbase — Scopes and Collections](https://docs.couchbase.com/server/current/learn/data/scopes-and-collections.html): bucket/scope/collection hierarchy, naming rules, RBAC, and operational limits.
- [Couchbase — Expiration](https://docs.couchbase.com/server/current/learn/data/expiration.html): document expiry, `maxTTL` inheritance on buckets/collections, and scope limitations.
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): scope/collection mapping via annotations and Template APIs.
- [Spring Data Couchbase — Couchbase Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): ID-based KV operations, SQL++ finders, and index requirements.
- [Couchbase — SQL++ Language Reference](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/index.html): query syntax, keyspaces, and querying data.
