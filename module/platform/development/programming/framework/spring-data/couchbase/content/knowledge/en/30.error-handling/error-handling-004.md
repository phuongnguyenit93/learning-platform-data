# Bucket, Scope, Collection, or Index Not Found in Spring Data Couchbase

> **Goal:** Distinguish missing **buckets**, **scopes**, **collections**, and **SQL++ indexes** from missing documents; recognize Couchbase Java SDK exceptions, differences between KV and the Query Service, Spring Data Repository/`CouchbaseTemplate` configuration, index states, and RBAC permissions; diagnose errors during deployment, migration, multi-tenancy, and reactive APIs; and build readiness checks, observability, and integration tests instead of creating resources on the fly during requests.

In the **SPRING_DATA_COUCHBASE** module, documents are mapped to Java entities and accessed via Repositories, `CouchbaseTemplate`, the Java SDK, or SQL++ (formerly N1QL). The system uses **buckets/scopes/collections** to organize documents; **secondary indexes** to search by JSON fields; CAS metadata to control concurrent writes; TTL to manage lifetimes; transactions when multi-document consistency is required; and reactive APIs for asynchronous streams.

**Scenario:** An application runs fine in development, yet after deployment hits `CollectionNotFoundException` on `findById` while another page reports "no index available for keyspace". Both involve Couchbase resources, yet they **do not share the same cause, do not share the same fix, and do not necessarily occur in the same service**.

Points to keep in mind upfront:

- **Bucket** is the top-level container of data and resources in the illustrative namespace.
- **Scope** groups multiple collections inside a bucket.
- **Collection** stores key/value documents; keys are unique only **within a collection**, not cluster-wide.
- **Index** is a structure supporting SQL++/Query Service queries; **it is not required for KV `get(id)`**, and in newer Couchbase Server versions the Query Service may use *sequential scans* if supported/permitted.
- Not finding a **document** in an existing collection is different from **the collection not existing**.

## 1. Resource Hierarchy and Naming Diagram

```text
Cluster
└── Bucket: catalog
    ├── Scope: commerce
    │   ├── Collection: products
    │   │   ├── Document: product::KB-101
    │   │   └── Document: product::MS-202
    │   └── Collection: orders
    │       └── Document: order::O-101
    ├── Scope: archive
    │   └── Collection: products
    │       └── Document: product::KB-101
    └── Scope: _default
        └── Collection: _default
```

In our lab setup, the application expects to store `Product` at:

| Component | Value | Where used |
| --- | --- | --- |
| Bucket | `catalog` | Spring Data connection config and `cluster.bucket(...)` |
| Scope | `commerce` | `@Scope("commerce")` and SDK `scope(...)` |
| Collection | `products` | `@Collection("products")` and SDK `collection(...)` |
| Document ID | `product::KB-101` | `@Id` / KV `get(id)` |
| Type alias | `catalog-product` | `@TypeAlias` and discriminator on mapping |
| Example index | `idx_product_tenant_type_category` | SQL++ Query/Index Service |

**The same document ID in two different collections represents two distinct documents.** If a Product has ID `product::KB-101` in `catalog.commerce.products`, reading `catalog.archive.products` with that ID does not prove the commerce object was deleted or changed CAS.

### Illustrative JSON document

Document key (metadata): `product::KB-101`.

```json
{
  "_class": "catalog-product",
  "sku": "KB-101",
  "name": "TKL Mechanical Keyboard",
  "category": "keyboard",
  "price": 1450000,
  "active": true,
  "tenantId": "shop-a"
}
```

The `_class` field here is an **illustrative mapping assumption**; Spring Data may store a different type key/alias depending on configuration. Document ID, CAS, and expiry/TTL are metadata managed by Couchbase and do not necessarily have corresponding JSON fields.

### SQL++ query using a three-part keyspace

```sql
SELECT META(p).id AS documentId,
       p.sku AS sku,
       p.price AS price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.tenantId = "shop-a"
  AND p.category = "keyboard";
```

The path `catalog`.`commerce`.`products` specifies **bucket.scope.collection**. Backticks quote identifiers; `"shop-a"`/`"keyboard"` in the example are literals. In application Java code, **bind parameter values** instead of concatenating HTTP input into queries.

**Never accept a client-supplied collection name** such as `GET /products?collection=private_docs` to construct `FROM`. Query parameters substitute **values**, not identifiers; keyspace selection must come from whitelisted mappings/configuration with access control.

## 2. Is the Symptom About a Bucket, Scope, Collection, or Index?

| Symptom | Component to check first | What NOT to conclude prematurely |
| --- | --- | --- |
| `BucketNotFoundException` on bucket access | Bucket name, provisioning, cluster, bucket status | "The document was deleted" |
| KV `CollectionNotFoundException` | Scope + collection in the **right bucket** | "Document key missing" |
| Management API `ScopeNotFoundException` | Scope name in administrative operations | "Every KV missing-scope error throws this class" |
| Query reports keyspace does not exist | SQL++ `FROM`, query context, bucket/scope/collection, permissions | "No index exists" |
| `IndexNotFoundException` | Index name, target collection, state, and query/index operation | "The bucket is gone" |
| "No index available" / planner error | Matching index, Server version, sequential scan/RBAC | "The collection definitely does not exist" |
| Query slow without throwing errors | Large scan, suboptimal index, `LIKE`, data volume | "The query picked the right index" |
| `findById` returns `Optional.empty()` | Document key, right collection, TTL | "The collection was definitely dropped" |
| Query `SELECT` returns 0 rows | `WHERE`, discriminator, index freshness, query context | "Query Service has no index" |
| SDK cannot connect / times out | Cluster, credentials, network, service readiness | "Collection missing" |

### Different APIs handle the same missing resource differently

The Couchbase Java SDK defines native exceptions under `com.couchbase.client.core.error`, including `BucketNotFoundException`, `CollectionNotFoundException`, `ScopeNotFoundException`, and `IndexNotFoundException`. Per SDK error classification, **`ScopeNotFoundException` is specifically tied to scope management APIs**, whereas KV accesses targeting a missing scope usually surface as **`CollectionNotFoundException`** (missing scope and collection share this KV path).

When going through **Spring Data Couchbase Repository/Template**, exceptions may be translated into the `org.springframework.dao.DataAccessException` family or wrapped depending on the operation and version. **Do not assume every SDK subclass always maps to one fixed Spring subclass.**

## 3. Why Doesn't the Error Appear Immediately When Creating the SDK Handle?

The Java SDK lets you obtain resource handles:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Scope;
import com.couchbase.client.java.Collection;

Bucket bucket = cluster.bucket("catalog");
Scope scope = bucket.scope("commerce");
Collection collection = scope.collection("products");
```

**Holding a `Bucket/Scope/Collection` Java object does not prove the underlying resource exists or is ready.** Several steps merely construct/acquire handles inside the SDK; errors appear **when an actual KV/Query/management operation is dispatched**. Failure timing also depends on SDK bootstrap, caching, and cluster state.

Contrast:

```java
// This is an actual KV operation on the target keyspace.
var result = collection.get("product::KB-101");
```

If the scope/collection is misconfigured, you may get `CollectionNotFoundException`. If the scope/collection exists yet key `product::KB-101` is absent, you get `DocumentNotFoundException`. Those are **two completely different layers of absence**.

### Misplaced expectations with `exists(id)`

```java
boolean exists = collection.exists("product::UNKNOWN").exists();
```

A `false` result pertains only to the **document ID** within an accessible keyspace. Never use `exists(id)` as a general check that a bucket/scope/collection is "provisioned" or "authorized". When the keyspace is wrong, the SDK throws an exception instead of returning false.

**Proper workflow:** verify resource metadata/provisioning during deployment or readiness checks under appropriate permissions; check document IDs where business logic genuinely needs document existence.

## 4. Bucket Does Not Exist or Is Not Ready

An application intends to access bucket `catalog` but is configured for `catalog-dev`, or deploys against a cluster where `catalog` has not been provisioned yet. When the SDK runs operations against a missing bucket, it may throw `BucketNotFoundException`. However, during bootstrap, readiness waits, or connection establishment, the application can also receive **timeouts, cancellations, or infrastructure errors** before getting a clean "bucket not found" answer.

### Primary causes

| Cause | Manifestation | How to verify |
| --- | --- | --- |
| Typo/casing in bucket name | Works in dev, fails in staging/prod | Compare config with actual bucket |
| Wrong cluster | Bucket lives on cluster A, app connects to cluster B | Check endpoint/TLS, environment, deployment |
| Resource not yet provisioned | App deployed ahead of IaC migration | Check rollout/provisioning status |
| Bucket dropped/renamed | Running app suddenly fails across operations | Audit admin actions and cluster events |
| Bucket initializing/rebalancing | Transient readiness/timeout errors | Check bucket health, nodes, bootstrap timing |
| Insufficient credentials/RBAC | Auth/permission failure | Check app account and scoped roles |
| Wrong network/DNS/TLS config | Connect/bootstrap timeouts | Check network path/endpoints; never auto-create bucket |

### Configuring the bucket in Spring Boot

Illustrative `application.yml`:

```yaml
spring:
  couchbase:
    connection-string: ${COUCHBASE_CONNECTION_STRING}
    username: ${COUCHBASE_USERNAME}
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: catalog
```

This is standard Spring Boot style across modern versions; verify exact property names and behavior against your **project's Spring Boot/Spring Data Couchbase version**. Never hardcode passwords in repositories or logs. Even when an IDE lists multiple profiles, check the **actively running** profile/environment variables, not just defaults.

If a configuration class extends `AbstractCouchbaseConfiguration`, it may override the bucket name method directly. Never assume `application.yml` automatically overrides custom Java configuration; inspect the runtime mappings and beans created.

### Checking a bucket with the Java SDK

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Bucket;
import java.time.Duration;

Bucket catalog = cluster.bucket("catalog");
catalog.waitUntilReady(Duration.ofSeconds(10));
```

`waitUntilReady(...)` waits for the resource to reach readiness within a **bounded timeout**. Waiting does not create the bucket; on failure, the exception may be a timeout/SDK error depending on state, not always `BucketNotFoundException`. Nor does one successful bucket readiness call prove all SQL++ indexes are `online`.

### Checking existence via `BucketManager`

The SDK exposes `cluster.buckets()` for bucket administration. Example for an **ops/test script**:

```java
import com.couchbase.client.java.manager.bucket.BucketManager;

BucketManager manager = cluster.buckets();
var settings = manager.getBucket("catalog");
System.out.println(settings.name());
```

The executing account needs appropriate admin/metadata permissions. If admin permissions are lacking, do not conclude "bucket does not exist" simply because metadata lookup fails. Request-serving accounts typically only need read/write access on the target collection, not bucket-management rights.

### Remediation plan

1. Verify the **target cluster/environment** and runtime bucket name.
2. Verify the bucket was provisioned by IaC/migration scripts per deployment.
3. Verify the bucket is ready and the application account holds required permissions.
4. Inspect startup logs, SDK `ErrorContext`, trace IDs, timeouts/retry reasons.
5. If the bucket genuinely does not exist, have the **authorized provisioning pipeline** create it; application requests must never auto-create buckets with default settings.

**Never call `createBucket(...)` inside a `BucketNotFoundException` catch block in GET/POST endpoints.** A bucket requires architectural quota, replication, durability, eviction, TTL, and RBAC settings; auto-creating one wrongly masks configuration drift and writes data into the wrong place.

## 5. Scope Does Not Exist: Management API vs. KV

Scope `commerce` sits between bucket `catalog` and collection `products`. When a scope is missing, Couchbase APIs report errors differently:

| Access path | Scenario | Possible error |
| --- | --- | --- |
| Scope management API | Operation targeting a missing scope | `ScopeNotFoundException` |
| KV `bucket.scope("commerce").collection("products").get(id)` | Scope `commerce` or collection `products` absent | Usually `CollectionNotFoundException` |
| SQL++ `FROM catalog.commerce.products` | Missing scope/keyspace | Keyspace/namespace query failure; `ScopeNotFoundException` not guaranteed |
| Spring Data Repository with `@Scope("commerce")` | Mapping points to missing scope | Access error propagated/translated by SDK/Spring Data depending on call path |

**Key reason:** never catch only `ScopeNotFoundException` around KV `collection.get` assuming it covers all missing-scope errors. Java SDK error docs tie `ScopeNotFoundException` to **management APIs**, while `CollectionNotFoundException` covers both missing scope and missing collection on KV paths.

### Deployment scope mismatch example

Expected by application:

```java
var products = cluster.bucket("catalog")
    .scope("commerce")
    .collection("products");
```

Suppose one environment uses scope `sales` and collection `products`. Fixing only `@Collection("products")` without `@Scope` still leaves the Repository pointing at the wrong resource. Align **mapping configs and provisioning manifests**.

### Inspecting via collection management tools

The SDK exposes `CollectionManager` via `Bucket.collections()`:

```java
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.manager.collection.CollectionManager;

Bucket bucket = cluster.bucket("catalog");
CollectionManager collectionManager = bucket.collections();

var scopes = collectionManager.getAllScopes();
// Inspect scope and collection names using your SDK version's metadata API.
```

Use this in **authorized scripts/diagnostics**. If metadata retrieval fails due to RBAC, timeouts, or bootstrap issues, never treat an empty list or exception as proof the scope does not exist. Verified IaC state and admin dashboards are also primary sources of truth.

### When a scope is dropped or renamed

Dropping a scope affects **every collection inside it**. That is a major operational incident, not a "Product 404" domain error. You should:

- pause/throttle write workloads that could route data into another keyspace;
- verify backups, audit logs, and migration/provisioning history;
- avoid blindly recreating an empty scope and pretending old data was restored;
- coordinate with infrastructure owners for proper data recovery.

**A newly created scope with the same name does not restore old data.** Recreating empty scopes/collections turns a data-loss incident into a harder-to-spot silent bug.

## 6. Collection Does Not Exist: Common KV Error

Suppose `catalog` and `commerce` exist, yet collection `products` has not been created. SDK code:

```java
import com.couchbase.client.core.error.CollectionNotFoundException;

var products = cluster.bucket("catalog")
    .scope("commerce")
    .collection("products");

try {
    var product = products.get("product::KB-101");
} catch (CollectionNotFoundException ex) {
    // Keyspace error: scope/collection not found.
    throw new ProductStorageConfigurationException(
        "Expected collection unavailable", ex
    );
}
```

`ProductStorageConfigurationException` is an **application-defined exception**, not part of the SDK. When the collection name/ID is wrong, the SDK throws `CollectionNotFoundException`. Conversely, when the collection exists and the document ID is absent, KV throws `DocumentNotFoundException`; these two errors **do not mean the same thing**.

### Causes of missing-collection errors

1. **Wrong collection name**, casing mismatch, or unexpected special characters.
2. **Wrong scope**: collection with that name lives under another scope.
3. **Wrong bucket**: collection exists in a bucket on another environment.
4. **Migration/provisioning not yet run**: app deployed referencing a new collection before it was created.
5. **Drop/recreate**: admin operation removed the collection while metadata had not yet propagated.
6. **SDK using stale collection map** during metadata changes; refresh/propagation can be asynchronous.
7. **Wrong credentials/roles**, or Query access differing from KV access across call paths.

### Contrast three scenarios clearly

```text
products is an existing collection:
  GET product::KB-101      -> returns document
  GET product::UNKNOWN     -> DocumentNotFoundException

products is a non-existent collection:
  GET product::KB-101      -> CollectionNotFoundException (even for a valid ID)

bucket catalog does not exist:
  request using bucket     -> BucketNotFoundException or bootstrap/resource error
```

**Never put a blanket `CouchbaseException` catch returning HTTP 404** for all three. A `GET /products/{id}` endpoint should return domain 404 only when *the resource keyspace is accessible* and the document ID is confirmed absent under authorization policy.

### Default collection differs from named collections

Couchbase has `_default` scope/collection. Legacy code may call:

```java
var defaultCollection =
    cluster.bucket("catalog").defaultCollection();
```

This points to `catalog._default._default`, **not** `catalog.commerce.products`. If Products live in the named `products` collection, `defaultCollection().get(id)` reports document not found even though `products` contains the data.

A frequent bug when migrating from bucket-level storage to scopes/collections is **Repositories accessing the named collection while raw SDK code still reads the default collection**. Align all adapters.

### Collection management belongs to deployment

The SDK provides an API to create collections:

```java
// Run in an authorized migration/provisioner after the scope exists.
collectionManager.createCollection("commerce", "products");
```

If the collection already exists, the management call can throw `CollectionExistsException`; if the scope is missing, it can throw `ScopeNotFoundException`. Using `createCollection(String scopeName, String collectionName)` in newer Java SDKs also avoids `CollectionSpec` overloads marked deprecated. Always verify against your exact SDK version.

**Never copy `createCollection` into the catch block of `repository.findById`.** Migrations must handle idempotency, permissions, TTL/max-expiry, backups/rollbacks, and metadata propagation before opening application traffic. If a collection was dropped, recreating an empty collection **does not recover lost documents**.

## 7. Spring Data Mapping: Where Is the Repository Reading From?

Spring Data Couchbase routes entities to a bucket/scope/collection via **default settings** and **mapping metadata**. For `Product`, for example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@TypeAlias("catalog-product")
@Scope("commerce")
@Collection("products")
public class Product {
    @Id
    private String id;

    @Version
    private long version;

    private String sku;
    private String category;
    private Long price;
    private String tenantId;

    public Product() {}
    // Valid getters/setters or constructors for mapping.
}
```

`@Document` marks a Couchbase entity, `@TypeAlias` sets the mapping type alias, and `@Scope` and `@Collection` specify the keyspace. Bucket `catalog` comes from Spring Data configuration. Metadata `@Id` and `@Version` bind to document key/CAS rather than necessarily living inside the JSON body.

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {
}
```

### Four things easily broken during refactoring

| Change | Risk | What to verify |
| --- | --- | --- |
| Changing `spring.data.couchbase.bucket-name` | Repository targets another bucket | Runtime config, IaC state |
| Changing `@Scope("commerce")` to `"sales"` | New scope missing or reads different data | Scope manifest, migration |
| Changing `@Collection("products")` | New collection unprovisioned | Namespace and KV permissions |
| Removing both annotations | May fall back to default scope/collection per config | Where do new/legacy documents reside? |

**Verify actual runtime mapping behavior.** `CouchbaseTemplate` or Repositories can use per-operation scope/collection overrides; applications may also have custom mappings and multiple buckets/clusters. Never deduce the namespace from a single annotation if the project uses custom configuration.

### The same bug can surface differently by access path

```java
// Spring Data:
var fromRepository = productRepository.findById("product::KB-101");

// Direct SDK:
var fromSdk = cluster.bucket("catalog")
    .scope("commerce")
    .collection("products")
    .get("product::KB-101");
```

If an adapter defaults to `_default._default`, these two calls **are no longer equivalent**. When using SQL++ `@Query`, the `FROM` clause generated by Spring Data can rely on SpEL:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

// Method declared inside ProductRepository.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND tenantId = $tenantId "
     + "AND category = $category")
List<Product> findVisibleProducts(
    @Param("tenantId") String trustedTenantId,
    @Param("category") String category
);
```

`#{#n1ql.selectEntity}` generates the entity/keyspace projection; `#{#n1ql.filter}` filters by type discriminator; `$tenantId` and `$category` are value placeholders. **SpEL does not make a collection magically exist.** If the target keyspace does not exist, the query errors instead of creating the collection.

### Mapping errors are not missing keyspaces

Even when bucket/scope/collection all exist, `@Query` can return 0 rows due to a mismatched `_class` discriminator or tenant filter. Likewise, JSON with a field incompatible with the Java entity can fail conversion **after the Query Service returns rows**. Do not "fix" those cases by creating new collections or indexes.

## 8. Query Service: Keyspace Not Found

SQL++ runs on the Query Service, distinct from KV key lookups. With a full path:

```sql
SELECT META(p).id AS documentId, p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

If the bucket/scope/collection in `FROM` is wrong, the Query Service returns an error indicating **the keyspace/namespace does not exist**. Depending on error code and version, the SDK exception may belong to Query failure/`ParsingFailureException`, `CouchbaseException`, or another subclass. **Do not assert that `CollectionNotFoundException` is always thrown for SQL++ missing-keyspace errors**; SDK docs specifically tie `CollectionNotFoundException` to KV request paths.

### Query context and shortened paths

In Query Workbench or the SDK, a query context enables shortened queries:

```sql
SELECT p.sku
FROM `products` AS p;
```

However, `FROM products` works only when the query context points to the intended scope, such as `catalog.commerce`. If the context points to `catalog.archive`, the statement may:

- return data from `archive.products` instead of `commerce.products`;
- report keyspace not found if `products` does not exist in that scope;
- return 0 rows because documents/conditions live in the other keyspace.

For diagnostics, **prefer three-part `bucket.scope.collection` paths** in test queries. Afterward, compare query contexts configured in SDK/Workbench/`Scope.query(...)` and the actual SQL++ generated by Spring Data.

### Wrong keyspace vs. Query returning 0 rows

```sql
-- Correct collection, but no products in category "scanner":
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "scanner";
```

Zero rows is a **valid data result**. Query with a wrong collection:

```sql
-- Illustrative error only: hypothetical non-existent collection.
SELECT p.sku
FROM `catalog`.`commerce`.`products_typo` AS p;
```

A keyspace error occurs when the Query Service cannot resolve `products_typo`; never catch it and return `List.of()` as if the category simply had no products. If the collection genuinely exists yet Query lacks permissions, the error may be RBAC/access rather than missing; verify using appropriate privileges.

### Resolve the keyspace before running `EXPLAIN`

```sql
EXPLAIN
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

`EXPLAIN` reveals the query plan and index/scan operators once the keyspace resolves. If `FROM` is wrong, index tuning is premature. **Diagnostic order: cluster → bucket → scope → collection → permissions → plan/index → filter/result mapping.**

## 9. SQL++ Index Not Found: Three Distinct Cases

An **Index** helps the Query Service locate documents by JSON fields. It is not a collection storing documents, and it is unnecessary for KV operations:

```java
// By document key; requires no secondary query index.
var product = products.get("product::KB-101");
```

Querying by attributes:

```sql
SELECT p.sku, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.tenantId = "shop-a"
  AND p.category = "keyboard";
```

typically needs a **suitable index** to execute efficiently.

| Case | Symptom | Investigation |
| --- | --- | --- |
| Explicitly referenced index does not exist | `IndexNotFoundException` or corresponding Query error | Index name, target keyspace, `USE INDEX`, migrations |
| No **suitable** index for Query planner | "No index available", planner error, or scan fallback | `EXPLAIN`, index keys, Server version/RBAC |
| Index definition exists but is **not online** | `deferred`, `building`, `pending`, `offline`... | `system:indexes`, Index Service, build jobs |

**Lack of an index does not always raise an error.** Starting in **Couchbase Server 7.6**, the Query Service can execute certain queries without primary/secondary indexes using **sequential scan** (via KV range scans), subject to feature support, bucket type, and the `Query Use Sequential Scans` permission. Sequential scans **do not support ephemeral buckets**, are generally more expensive than index scans on large datasets, and should not be treated as a default performance strategy.

This explains why the same `SELECT` can behave differently across two clusters: one fails for missing index while the other succeeds slowly. **Always check Couchbase Server version, bucket type, and permissions before jumping to conclusions.**

### An index alone does not mean data exists

Some indexes cover only documents matching a condition or specific fields. For example, a **partial index** with a type/tenant predicate differing from the query may not be selected by the planner. The planner skipping an index does not mean documents are absent from the collection.

Conversely, a primary index enables broad queries at the cost of full scans. **Never create a primary index over all production data just to silence a temporary error** when actual queries need selective secondary indexes.

### SQL++ `USE INDEX` may reference a renamed index

```sql
-- Anti-pattern example if idx_products_old was dropped.
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
USE INDEX (idx_products_old)
WHERE p.category = "keyboard";
```

If a query forces an index that was dropped or renamed, update the **migration/query definition** or remove the hint if another suitable index exists. Never issue `CREATE INDEX` dynamically using request-serving credentials.

## 10. Verifying Indexes with `system:indexes` and `EXPLAIN`

Couchbase SQL++ exposes the `system:indexes` catalog containing metadata such as `name`, `state`, `index_key`, `condition`, `bucket_id`, `scope_id`, `keyspace_id`, and `is_primary`.

### Listing indexes on a named collection

```sql
SELECT i.name,
       i.state,
       i.index_key,
       i.condition,
       i.is_primary,
       i.bucket_id,
       i.scope_id,
       i.keyspace_id
FROM system:indexes AS i
WHERE i.bucket_id = "catalog"
  AND i.scope_id = "commerce"
  AND i.keyspace_id = "products"
ORDER BY i.name;
```

**Note:** `bucket_id`/`scope_id` fields appear depending on keyspace type and server version. For the **default collection**, `keyspace_id` may simply be the bucket name without the same fields as named collections. Here `commerce.products` is a named collection, so filtering all three fields fits. If the result is empty, check **system catalog permissions**, keyspace names, query context, and whether any index has been created; never treat an empty list as proof the collection does not exist.

### Reading index states

| `state` | Operational meaning |
| --- | --- |
| `online` | Index is ready to serve queries per system metadata |
| `deferred` | Definition created, build has not started |
| `building` | Currently building; not yet usable as online |
| `pending` | Waiting for next lifecycle step |
| `offline` | Not serving normal queries |
| Other states | Depend on version, lifecycle/replicas; consult official docs |

At inspection time, **having a definition with `state != online` does not mean the Query planner can use the index**. Deployments may also involve index replicas, rebalances, and state transitions; verify the exact collection index and all required replicas.

### Explaining the query plan

```sql
EXPLAIN
SELECT p.sku, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.tenantId = "shop-a"
  AND p.category = "keyboard"
  AND p.active = true
ORDER BY p.price ASC;
```

In the plan, look for the scan operator and selected index name. An `online` index missing from `EXPLAIN` is not automatically a bug: the optimizer may pick another index with lower cost, or the index may not match predicates, sort order, or partial-index conditions.

If `EXPLAIN` displays `#sequentialscan` or `using: "sequentialscan"`, the Query Service is using sequential scan fallback on a supported version—**not a real index named `#sequentialscan`**. This can incur high latency on large collections.

### Comparing metadata, queries, and index readiness

A useful checklist:

1. Does `SELECT ... FROM catalog.commerce.products` resolve the right keyspace?
2. Does `system:indexes` show an index for the right `bucket_id/scope_id/keyspace_id`?
3. Does the index have `state = "online"`?
4. Do the `WHERE` predicates/type discriminator align with `index_key`/`condition`?
5. Does `EXPLAIN` pick that index or fall back to sequential scan?
6. Do the **application user's** permissions allow Query/Index Scan/Sequential Scan as needed?
7. Do latency and scanned document counts meet SLA?

## 11. Creating and Building Indexes on the Right Collection

Suppose an API searches active Products for a tenant by category sorted by price. Candidate index:

```sql
CREATE INDEX idx_products_tenant_type_category_price
ON `catalog`.`commerce`.`products`(
  tenantId,
  _class,
  category,
  active,
  price
);
```

This index name is an **illustrative choice**. Optimal design depends on cardinality, predicate order, sorting, projections, and workload. When Spring Data `@Query` uses `#{#n1ql.filter}`, the index must account for the **actual discriminator** persisted by the converter; this example assumes type key `_class`.

### Do not create the index on the default collection by mistake

SQL++ statement:

```sql
CREATE INDEX idx_category
ON `catalog`(category);
```

is not equivalent to:

```sql
CREATE INDEX idx_category
ON `catalog`.`commerce`.`products`(category);
```

In legacy bucket/default-scope contexts, the first statement can create an index on the **default collection**, which will not serve queries on named collection `commerce.products`. Always specify the full three-part path for named collections.

### Creating deferred indexes

When creating multiple indexes together, a DBA can defer builds:

```sql
CREATE INDEX idx_products_tenant_category
ON `catalog`.`commerce`.`products`(tenantId, category)
WITH {"defer_build": true};
```

Then build:

```sql
BUILD INDEX ON `catalog`.`commerce`.`products`(
  idx_products_tenant_category
) USING GSI;
```

After `BUILD INDEX`, poll `system:indexes.state` until `online`. **Never use `Thread.sleep(1000)` as proof an index is ready**; build duration depends on dataset size, Index Service load, and cluster health.

### SDK-managed indexes

Modern Java SDKs expose `Collection.queryIndexes()` to manage indexes **directly on the selected collection**:

```java
import com.couchbase.client.java.manager.query.CollectionQueryIndexManager;
import java.util.List;

CollectionQueryIndexManager manager = cluster.bucket("catalog")
    .scope("commerce")
    .collection("products")
    .queryIndexes();

manager.createIndex(
    "idx_products_tenant_category",
    List.of("tenantId", "category")
);
```

The Java SDK also has `cluster.queryIndexes()` / `QueryIndexManager` for bucket-level management. With bucket-level APIs, **named collections require both `scopeName` and `collectionName` in options**; omitting them can target the default collection in some overloads. Those setters are marked deprecated in newer Java SDKs in favor of `collection.queryIndexes()`.

This is an **administrative API pattern** meant only for authorized migrations/provisioners, never request handlers. Verify exact methods/options against your SDK version's JavaDoc. Index management typically requires the `Query Manage Index` role, which should not be granted to standard query-serving application accounts.

### When an index is dropped during live traffic

Do not recreate it blindly without controls, as doing so can:

- mask operational incidents or deployment drift;
- add heavy index-build load onto an already degraded cluster;
- fail to restore query SLAs in time;
- create the index on the wrong bucket/scope/collection;
- conflict with an in-progress migration.

Instead, roll back/restore the index per your **deployment plan**, verify `online`, update readiness, monitor the Query Service, and then restore traffic.

## 12. "No Index" Does Not Mean "Stale Index"

**Missing indexes** affect query planning/data access; **index freshness** affects whether the Query Service sees the latest mutations.

Suppose a service runs:

```java
productRepository.save(product); // KV mutation.
var latest = productRepository.findById(product.getId());
// findById by ID normally uses KV.
```

and then runs a `@Query` by category. Under `NOT_BOUNDED` scan consistency, the query may not yet see recent mutations because the Index Service updates asynchronously, **even when the index is `online`**. `REQUEST_PLUS` waits for the index to catch up to changes before the query starts, trading off extra latency.

| Issue | Mechanism to inspect | Wrong "solution" |
| --- | --- | --- |
| Collection does not exist | Provisioning/keyspace metadata | `REQUEST_PLUS` |
| Index not created yet | Migration/index DDL | Infinite `SELECT` retries |
| Index `deferred`/`building` | Build lifecycle/readiness | Raising `LIMIT` |
| Index exists, recent write not visible yet | Scan consistency, index propagation | Drop/recreate collection |
| Stale CAS with concurrent writers | `@Version` / KV CAS | Adding secondary indexes |
| Document vanished due to TTL | Expiry settings, lifecycle | Raising query timeout |

**Distinguish absent data** from **data not yet indexed** and **queries hitting the wrong keyspace**. All three can yield empty lists in the UI if the application mistakenly swallows errors into `[]`.

## 13. RBAC: Missing Permissions Are Not Missing Resources

Couchbase enforces **Role-Based Access Control** across services and keyspaces. A request-serving account normally lacks permissions to manage buckets, scopes, collections, or indexes—and that is usually **good security design**.

| Task | Permissions to evaluate | Notes |
| --- | --- | --- |
| KV read by ID | Data Reader on keyspace | No Query index needed just for `get(id)` |
| KV write | Appropriate Data Writer permissions | Additional rights/constraints may apply by operation |
| Run SQL++ SELECT | Query Select and plan/resource permissions | Different from KV read |
| Use sequential scan | Query Use Sequential Scans | Required for indexless fallback |
| Create/drop index | Query Manage Index | For provisioners/DBAs, never regular endpoints |
| Create/drop collection/scope | Collection management rights | Never grant to request users for "self-healing" |
| Create/drop bucket | Bucket management rights | Affects quotas, data, and availability |

Exact roles depend on Couchbase Server/Capella edition and deployment policies. SDK/Server docs specify exact roles; never infer permissions from Java class names alone.

### Why does SQL++ succeed or fail differently from KV?

An application may hold `Data Reader` for KV while **lacking Query Select** on collection `products`. Then:

```java
products.get("product::KB-101");
```

succeeds, whereas:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

hits a Query authorization error. That is not necessarily a missing collection or index.

### Why can an admin script see indexes while the app cannot query?

An admin script can inspect `system:indexes` and run DDL, while the application account lacks Query Select or sequential scan permissions. Always test with the **least-privilege application principal**, not only an Administrator account.

### Never treat `AuthenticationFailureException` as a caller HTTP 401

If the Java SDK reports an authentication failure between the **service account** and Couchbase, that is a **backend** credential/config/RBAC failure. Never return `401 Unauthorized` to the HTTP user as if they mistyped their password; inspect secret managers, scoped roles, credential rotation, and endpoints.

### Tenant authorization is a separate concern

Even when the service holds read access to the shared collection, **per-tenant access to each Product** must be enforced by application design. A `tenantId = $trustedTenantId` predicate in SQL++ or post-`get(id)` check must pair with caller authentication/authorization.

**Indexes and type discriminators are not security boundaries.** Dropping `#n1ql.filter` to "make the query run" risks reading other entity types; dropping the tenant filter to fix "zero results" leaks another tenant's data.

## 14. Classifying Exceptions in the Java SDK and Spring Data

Native SDK exceptions can be classified inside an adapter. Spring Data Repository/Template may translate certain errors into `DataAccessException`, so **inspect the actual class surfaced at the boundary you use**.

| Exception or error group | Typical meaning | Action to AVOID |
| --- | --- | --- |
| `BucketNotFoundException` | Target bucket absent at request time | Auto-creating the bucket in a controller |
| `CollectionNotFoundException` | KV could not resolve scope/collection | Returning HTTP 404 like a missing Product key |
| `ScopeNotFoundException` | Management API targeted a missing scope | Relying on this as the sole catch for KV |
| `IndexNotFoundException` | Query/Index API could not find referenced index | Unconditionally creating a primary index |
| Query planner failure | No suitable plan/index available | Assuming the bucket disappeared |
| `DocumentNotFoundException` | KV key missing inside an accessible collection | Reconfiguring indexes when only an ID is missing |
| `AuthenticationFailureException` | Credentials/RBAC/service authorization | Mapping to end-user HTTP 401 |
| `UnambiguousTimeoutException` | SDK confirmed request did not complete successfully | Infinite retries on a broken deployment |
| `AmbiguousTimeoutException` | Mutation may already have executed | Assuming "not written" and retrying |
| Spring `DataAccessException` | Translated data access error family | Assuming every SDK subclass translates identically |

**Catch order:** place specific subclasses before `CouchbaseException`. Across management APIs, SDK exceptions may be wrapped differently by call path; retain internal `cause` in logs for investigation.

### Example adapter classifying KV errors

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.core.error.BucketNotFoundException;
import com.couchbase.client.core.error.CollectionNotFoundException;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.core.error.CouchbaseException;
import com.couchbase.client.java.json.JsonObject;

public class ProductKvGateway {
    private final Collection products;

    public ProductKvGateway(Collection products) {
        this.products = products;
    }

    public JsonObject getRequired(String documentId) {
        try {
            return products.get(documentId).contentAsObject();
        } catch (DocumentNotFoundException ex) {
            throw new ProductNotFoundException(ex);
        } catch (CollectionNotFoundException | BucketNotFoundException ex) {
            throw new ProductResourceUnavailableException(ex);
        } catch (CouchbaseException ex) {
            throw new ProductStorageException(ex);
        }
    }
}
```

`ProductNotFoundException`, `ProductResourceUnavailableException`, and `ProductStorageException` are **application-defined domain exceptions** (for instance accepting `Throwable` and setting a public message). This illustrates classification; in production, return fixed response messages, retain `cause`/logs/tracing, and enforce tenant authorization before returning objects.

### Domain exceptions used in examples

```java
// Each public class below belongs in its own Java file.
public class ProductNotFoundException extends RuntimeException {
    public ProductNotFoundException() {
        super("Product not found");
    }
    public ProductNotFoundException(Throwable cause) {
        super("Product not found", cause);
    }
}

public class ProductResourceUnavailableException
        extends RuntimeException {
    public ProductResourceUnavailableException(Throwable cause) {
        super("Product keyspace unavailable", cause);
    }
}

public class ProductStorageConfigurationException
        extends RuntimeException {
    public ProductStorageConfigurationException(
            String message, Throwable cause) {
        super(message, cause);
    }
}

public class ProductStorageException extends RuntimeException {
    public ProductStorageException(Throwable cause) {
        super("Product storage request failed", cause);
    }
}
```

These classes are **application designs**, not built-in Spring Data exceptions. In practice, you may consolidate them around structured error codes, keeping missing documents distinct from missing infrastructure and preserving `cause` internally.

### Suggested domain mapping

| Underlying failure | Application error code | Target HTTP/response |
| --- | --- | --- |
| Document key missing, caller authorized | `PRODUCT_NOT_FOUND` | `404` |
| Required bucket/scope/collection unavailable | `PRODUCT_STORAGE_MISCONFIGURED` | `503` or `500` depending on nature and API policy |
| Critical index not yet online | `PRODUCT_SEARCH_UNAVAILABLE` | `503`, readiness not met |
| Invalid application credentials | `BACKEND_AUTH_CONFIGURATION` | Internal `5xx`, never user `401` |
| Missing Query permissions | `BACKEND_QUERY_PERMISSION` | Internal `5xx` when misconfigured |
| Invalid client `category` input | `INVALID_PRODUCT_FILTER` | `400` |
| Caller unauthorized for tenant | `PRODUCT_ACCESS_DENIED` | `403`, or `404` under non-disclosure policy |

These statuses are **design suggestions**, not an immutable `exception class → HTTP status` rule. Unrecoverable code/schema defects fit `500` better than `503`. **Never return raw keyspace names, stack traces, or SDK `ErrorContext` to callers.**

## 15. Post-Deployment Readiness: Provisioning Order Matters

A common failure occurs when a new application starts **before its scopes, collections, and indexes are created**. During rollouts, multiple pods may run different versions; running dynamic DDL in every pod creates contention and hides deployment drift.

Recommended sequence:

```mermaid
flowchart TD
    A["IaC: cluster, network, credentials"] --> B["Provision bucket catalog"]
    B --> C["Provision scope commerce"]
    C --> D["Provision collection products"]
    D --> E["Create secondary indexes"]
    E --> F["Build / wait for index online"]
    F --> G["Smoke test KV + SQL++ with right permissions"]
    G --> H["Application readiness achieved"]
    H --> I["Open request traffic"]
```

### Minimum checks by use case

| Application feature | Readiness to verify |
| --- | --- |
| KV read by document ID only | Cluster/bucket/collection ready, KV permissions |
| Repository search by category via `@Query` | Above conditions **plus** Query Service, index/scan path |
| Batch/import writes | Writer permissions, collection exists, TTL/durability policy |
| Multi-document transaction endpoints | Keyspace readiness and transaction preconditions |
| Reactive search | Same data/index requirements; only publisher model differs |

**Note:** Health checks should perform **reads only** on appropriate resources; never run a test `insert` into production every few seconds without cleanup/idempotency. On empty keyspaces, check metadata/permissions rather than assuming "findById on some ID must succeed".

### Readiness is not liveness

- **Liveness:** is the JVM process still healthy or does it need a restart?
- **Readiness:** should this instance receive traffic for Couchbase-dependent features right now?
- **Startup/migration check:** have provisioning and migrations completed?

If an index for Product Search is temporarily not online, fail **search readiness** rather than killing every pod serving healthy KV traffic. Exact behavior depends on architecture and feature criticality.

### Never wait forever

A readiness probe waiting for an index to go online needs:

1. An explicit maximum timeout.
2. Sensible polling intervals/backoff so it does not spam the Query Service.
3. Concise logging of keyspace and index state with trace/correlation IDs.
4. Alerting when deadlines are exceeded.
5. Roll-forward/rollback deployment procedures if resources fail provisioning.

A fixed `Thread.sleep(5000)` after `CREATE INDEX` may appear sufficient in a lab, yet proves nothing about index online readiness in production.

## 16. Reactive Repositories and SDK: Errors Travel as Error Signals

In Spring WebFlux applications, `ReactiveCouchbaseRepository` or `ReactiveCouchbaseTemplate` return `Mono`/`Flux`, and the SDK offers `ReactiveCollection`. A missing document ID and a **missing collection** remain distinct failures; reactive APIs only change how results and errors propagate.

### Repository missing ID

```java
import reactor.core.publisher.Mono;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveProductRepository
        extends ReactiveCouchbaseRepository<Product, String> {
}

// Inside a service class with a reactiveProductRepository field.
public Mono<Product> requireProduct(String id) {
    return reactiveProductRepository.findById(id)
        .switchIfEmpty(Mono.error(
            new ProductNotFoundException()
        ));
}
```

`findById` for a non-existent ID normally produces `Mono.empty()`. If the keyspace does not exist or the cluster is unreachable, the publisher must **emit an error signal**—never turn it blindly into empty.

### Anti-pattern: masking all errors

```java
// Do NOT do this: turns collection/index/timeout errors into "no Product".
return reactiveProductRepository.findById(id)
    .onErrorResume(ex -> Mono.empty());
```

This strips monitoring of incident signals and causes the API to return fake 404s. Use `switchIfEmpty` solely for legitimate absence, `onErrorMap` for identified exception types, and `doOnError` for controlled logging.

### Reactive SDK preserves SDK collection errors

```java
import com.couchbase.client.java.ReactiveCollection;
import com.couchbase.client.core.error.CollectionNotFoundException;
import reactor.core.publisher.Mono;

public Mono<String> findSku(
        ReactiveCollection products, String id) {
    return products.get(id)
        .map(result -> result.contentAsObject().getString("sku"))
        .onErrorMap(
            CollectionNotFoundException.class,
            ex -> new ProductResourceUnavailableException(ex)
        );
}
```

`ReactiveCollection` is an SDK API and does not automatically run through Spring Data's exception translator. If the document key is missing, the SDK emits `DocumentNotFoundException`; this snippet maps only **missing collection**, keeping both errors separate.

### Bounded reactive retries

```java
import java.time.Duration;
import reactor.util.retry.Retry;

// Suitable for read paths after classifying transient errors.
return products.get(id)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(ex -> isTransientReadFailure(ex))
    );
```

`isTransientReadFailure` is an application-defined predicate—for instance checking verified SDK error classes/`RetryReason`s—**never treat a misconfigured `CollectionNotFoundException` as transient**. If a collection is missing because deployment has not finished, wait via readiness/migration rather than retrying every user request indefinitely.

For mutations encountering `AmbiguousTimeoutException`, never attach unconditional `retry()`: the write may have executed while the response was lost. Use idempotency/reconciliation. Never call `block()` casually on a WebFlux event loop.

## 17. `ErrorContext`, Logs, and Metrics

SDK `CouchbaseException` instances may carry an `ErrorContext`; the context may be `null`, and fields vary by request type and SDK version. When a bucket/scope/collection/index is unavailable, context helps pinpoint resource names, endpoints, retry reasons, and target services.

### Safe minimum logging

```java
import com.couchbase.client.core.error.CouchbaseException;
import com.couchbase.client.core.error.context.ErrorContext;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class CouchbaseResourceDiagnostics {
    private static final Logger log =
        LoggerFactory.getLogger(CouchbaseResourceDiagnostics.class);

    public static void record(
            String operation, CouchbaseException ex) {
        ErrorContext context = ex.context();
        String contextType = context == null
            ? "none" : context.getClass().getSimpleName();

        log.warn("couchbase_resource_failure operation={} type={} contextType={}",
            operation, ex.getClass().getSimpleName(), contextType);
    }
}
```

Never log `context.toString()` or raw `ex.getMessage()` on every request if they may expose document IDs, internal endpoints, SQL++ statements, auth details, or sensitive data. For deep debugging, apply log access control, masking, retention limits, and trace IDs.

### Suggested metrics

| Metric | Meaning |
| --- | --- |
| `couchbase_bucket_missing_total` | Wrong bucket or deployment provisioning gap |
| `couchbase_collection_missing_total` | KV failed to resolve scope/collection |
| `couchbase_query_keyspace_error_total` | SQL++ keyspace/query context error |
| `couchbase_index_missing_total` | Referenced index does not exist |
| `couchbase_index_not_online_count` | Indexes not ready to serve queries |
| `couchbase_sequential_scan_total` | Queries falling back to sequential scan |
| `couchbase_auth_failure_total` | Application credential/RBAC failures |
| `couchbase_kv_latency_ms` | KV latency, p95/p99 |
| `couchbase_sqlpp_latency_ms` | Query Service latency, p95/p99 |
| `couchbase_retry_total` | Total retries by classified reason |
| `couchbase_readiness_fail_total` | Failed readiness check count |

These are **suggested metric names**, not defaults built into the SDK. Never use raw document IDs, query literals, tenant IDs, or exception messages as labels due to high cardinality and data-leak risks.

### Attach trace context by operation, not user data

Example:

```text
operation       = product.searchByCategory
resource        = catalog/commerce/products
service         = Query
errorCategory   = INDEX_UNAVAILABLE
indexState      = deferred
traceId         = <correlation id>
deployment      = release-2026-11-25
requestOutcome  = failed_before_data_read
```

This is a **sample log format**, not a mandatory `ErrorContext` schema. Bucket/scope/collection names are backend configuration; expose them only to authorized personnel. Logs must never contain full product payloads or SQL++ strings with sensitive literals.

## 18. Transient Errors Shortly After Migration

Some provisioning steps complete on admin nodes before SDK clients or the Query Service observe the updated metadata consistently. Collection and index creation also follow distinct execution phases:

```mermaid
sequenceDiagram
    participant M as Migration
    participant CB as Couchbase
    participant I as Index Service
    participant A as Application
    M->>CB: CREATE scope/collection
    CB-->>M: Management operation returns
    M->>I: CREATE INDEX deferred / build
    I-->>M: Index definition created
    A->>CB: GET product::KB-101
    Note over A,CB: Collection map may not be refreshed yet
    A->>I: SELECT by category
    Note over A,I: Index may not be online yet
    I-->>A: No suitable plan / not ready
    M->>I: Verify index state = online
    M-->>A: Readiness signal
```

### Should missing collections be retried?

**Conditionally.** If there is evidence a **migration just created the collection** and metadata is propagating, the SDK has built-in refresh/retry behavior, and startup can use **bounded readiness polling**. However, if a name is permanently misconfigured, retrying 1,000 times wastes resources and hides a deployment bug.

**Never call scope/collection creation APIs inside a catch-retry loop** without explicit authorization and a migration workflow. If a collection was accidentally dropped, prioritize incident response and backup checks before allowing further application writes.

### Should missing indexes be retried?

If an index is **`building`** after an approved migration, readiness checks can wait for `online` up to a deadline. If an index **does not exist** because a migration was skipped, retrying `SELECT` will never create the index. If the Query Service falls back to sequential scan, the API may "work" with degraded latency; always inspect plans and alert.

### Why not just increase the SDK timeout?

Timeouts only extend waiting. They never fix:

- wrong `bucket-name` or `@Scope`;
- missing Query Select/Index permissions;
- a `deferred` index missing `BUILD INDEX`;
- a query hinting a dropped index;
- a dropped collection with lost data;
- a mapper targeting the default collection instead of a named collection.

Adjust timeouts only after measuring latency and confirming operations can finish within the new budget; otherwise larger timeouts worsen queuing.

## 19. Troubleshooting by Symptom

| Production symptom | Common causes | Priority verification steps |
| --- | --- | --- |
| Every repository fails after deploy | Bucket/config/credentials or scope changed | Runtime config, cluster ID, release diff |
| `BucketNotFoundException` | Wrong/missing bucket name | `BucketManager`/Web Console with permissions |
| `CollectionNotFoundException` | Wrong scope/collection or fresh metadata change | `getAllScopes`, mapping, SDK retries |
| SDK KV get missing ID | `DocumentNotFoundException` | Check TTL/key; do not create indexes |
| `ScopeNotFoundException` creating collection | Scope not yet created | Provisioning order, scope name |
| `@Query` reports keyspace missing | Wrong `FROM`/query context | Use three-part keyspace path |
| `@Query` returns empty while KV sees doc | Type filter, tenant, index freshness | `#n1ql.filter`, `REQUEST_PLUS` when appropriate |
| `IndexNotFoundException` | Missing hint/index name | `system:indexes`, DDL migrations |
| Query "no index available" | No suitable index/fallback unavailable | Server version, scan RBAC, `EXPLAIN` |
| Query runs with spiking latency | Sequential scan or poorly selective index | `EXPLAIN`, p95/p99, index keys |
| Index state `deferred` | Missing `BUILD INDEX` | DDL and migration status |
| Index stuck `building` | Large collection or overloaded Index Service | Index health, resources, wait budget |
| Index `online` yet query skips it | Predicate/partial index/optimizer choice | `EXPLAIN` on actual query |
| Java SDK works while Spring Data fails | Differing scope/collection mappings | `@Scope`, `@Collection`, bucket config |
| Admin sees resources, app hits auth error | Missing RBAC | Test using application account |
| Retries and timeouts spike | Bootstrap/rebalance/saturation | `ErrorContext`, `retryReasons`, cluster health |
| Reactive API returns 404 instead of 5xx | Overly broad `onErrorResume(...Mono.empty())` | Preserve error signals |
| After "fixing error", all documents are gone | Recreated empty collection after drop | Incident recovery, backups/audits |

### Effective debugging order

1. **Right cluster?** Endpoint/TLS/credentials/profile and target environment.
2. **Right bucket?** Name, status, permissions, provisioning.
3. **Right scope/collection?** Metadata, annotations, default collection, and SDK handles.
4. **Right permissions?** KV reader/writer, Query Select, index management, sequential scans.
5. **Right Query context?** Three-part `FROM`, SpEL, type discriminator.
6. **Right index?** `system:indexes`, `state`, `EXPLAIN`, and Server version.
7. **Right data?** Document ID/TTL, predicates, index consistency, mapping.
8. **Right fix?** Configuration, migration, readiness, recovery, or bugfix—backed by logs and tests.

Never invert this order by creating primary indexes, raising timeouts, or stripping CAS before verifying resources and permissions.

## 20. Integration Test Plan for Keyspaces and Indexes

Unit tests only verify exception conversion or service logic; they **do not prove** real resources exist, mappings match, or indexes are online. For this topic, integration tests on an **isolated cluster/collection with test admin privileges** are needed.

### Testing missing document vs. missing collection

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import com.couchbase.client.java.Collection;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.core.error.CollectionNotFoundException;

class KeyspaceErrorIntegrationTest {
    private final Collection realProducts = /* test collection fixture */;
    private final Collection missingCollection = /* wrong collection fixture */;

    @Test
    void missingDocumentIsNotMissingCollection() {
        assertThrows(
            DocumentNotFoundException.class,
            () -> realProducts.get("test::never-created")
        );
    }

    @Test
    void nonexistentCollectionHasDifferentError() {
        assertThrows(
            CollectionNotFoundException.class,
            () -> missingCollection.get("test::some-id")
        );
    }
}
```

This is a **test skeleton**, not a drop-in runnable class: the two placeholder fields must be initialized with the Java SDK against your test bucket/scope/collection. **Never create/drop collections in parallel tests targeting production.** Where metadata propagation/caching or wrappers differ, inspect actual exceptions and root causes rather than rigidly asserting one class under every timing condition.

### Testing Spring Data mapping after provisioning

1. Provision a test bucket/scope/collection via authorized migrations.
2. Save a sample Product via Spring Data Repository using `@Scope("commerce")`/`@Collection("products")`.
3. Verify SDK KV reads the same ID from `catalog.commerce.products` with the expected JSON.
4. Verify `catalog._default._default` **did not accidentally receive the Product**.
5. Test `@Query` with `#{#n1ql.selectEntity}`/`#{#n1ql.filter}` alongside query context.
6. Verify the application user holds intended KV and Query permissions; do not test solely as admin.

### Testing the index lifecycle

On a small fixture:

1. Create an index `WITH {"defer_build": true}`; observe `state = "deferred"` per version.
2. Run `BUILD INDEX` and wait for `online` within a bounded deadline.
3. Run `EXPLAIN` on a query with matching predicates and verify the scan operator and index.
4. Verify the index resides on the **right bucket/scope/collection**; an index with the same name on the default collection does not serve named collections.
5. Test a `USE INDEX` hint targeting a non-existent name; confirm errors are not swallowed as empty results.
6. On Couchbase Server 7.6+ with appropriate permissions, test sequential scan **on a small lab** and inspect `#sequentialscan` plans and latency.
7. Test an application user lacking `Query Use Sequential Scans` to verify RBAC behavior; no need to scan huge datasets.
8. After fixing indexes, measure latency; do not merely verify `SELECT` stopped throwing.

### Negative-case integration tests in isolated environments

| Scenario | Expected outcome |
| --- | --- |
| Bucket exists on cluster, wrong collection | Collection/resource error, not Product 404 |
| Scope missing in management operation | Scope metadata error |
| Collection exists, document ID absent | Document not found / Repository empty |
| SQL++ query has wrong `FROM` | Keyspace query failure |
| Query targets `deferred` index | Index not yet treated as online |
| Query uses sequential scan fallback | Fallback plan observed; cost evaluated |
| App credentials lack Query Select | Authorization failure |
| App credentials have KV read without Query | KV succeeds while SQL++ errors |
| Product type discriminator mismatches | Query returns empty even with valid resource/index |
| Readiness runs before migration | Reports not ready without auto-creating resources |
| Collection dropped during test | App never recreates it to write blank state |
| Reactive SDK hits missing collection | Error signal preserved |

Isolate and clean up these tests carefully without deleting shared resources. Dropping scopes or buckets is destructive; use dedicated ephemeral test resources with strict naming and permission guards.

## 21. Hands-On Exercises with Answers

### Exercise 1 — Which case is a missing resource?

**Prompt:** On the same cluster, `collection.get("product::UNKNOWN")` throws `DocumentNotFoundException`, whereas `collection("wrong_name").get("product::KB-101")` throws `CollectionNotFoundException`.

**Answer:** In the first case the collection is accessible and the ID is absent; in the second the scope/collection cannot be resolved. Never return `404 Product` for the second error, because the system **could not read the right data source** to conclude the Product is absent.

### Exercise 2 — Why didn't `cluster.bucket("bad")` throw immediately?

**Prompt:** Java code acquires a `Bucket` with a wrong name yet throws no immediate exception.

**Answer:** The API may simply return a handle using lazy/async bootstrap. Errors typically surface when waiting for readiness or issuing an actual request; depending on state, the SDK may throw `BucketNotFoundException` or a timeout/bootstrap error. **Holding a Java object does not prove the bucket exists.**

### Exercise 3 — Which exception should KV catch for a missing scope?

**Prompt:** A developer catches only `ScopeNotFoundException` around `products.get(id)`.

**Answer:** Insufficient. SDK error docs map `ScopeNotFoundException` to **management APIs**. On KV, either a missing scope or missing collection typically throws `CollectionNotFoundException`. Catch that class in the adapter, classify as a configuration error, and log internally.

### Exercise 4 — Two scopes sharing the same collection name

**Prompt:** `catalog.commerce.products` and `catalog.archive.products` both hold document key `product::KB-101`.

**Answer:** They are **two independent documents**. To read the active catalog Product, target `commerce.products`; identical IDs imply neither identical bodies nor identical CAS. A bug pointing at `archive` can return stale data without throwing any exception.

### Exercise 5 — Default SDK collection makes Products "disappear"

**Prompt:** The Repository finds Products in `commerce.products`, yet SDK `cluster.bucket("catalog").defaultCollection().get(id)` reports not found.

**Answer:** `defaultCollection()` points to `_default._default`, not `commerce.products`. Update the SDK code to use `bucket.scope("commerce").collection("products")` and test end-to-end.

### Exercise 6 — Which scope does a shortened SQL++ query target?

**Prompt:** `SELECT p.sku FROM `products` AS p` succeeds in Workbench yet fails in the SDK.

**Answer:** Workbench's query context likely targets `catalog.commerce`, whereas the SDK lacked that context. Use three-part `catalog`.`commerce`.`products` in `FROM` for diagnosis, then configure `QueryOptions`/`Scope.query` per your SDK version's contract.

### Exercise 7 — `@Query` returns empty; should we create an index?

**Prompt:** `findByCategory("keyboard")` returns `[]` even though KV reads `KB-101`.

**Answer:** Do not immediately create an index. Check `#n1ql.filter` type discriminator, tenant filter, JSON field names, keyspace, data freshness, and query plan. A query returning 0 rows **does not mean an index is missing**.

### Exercise 8 — Same index name in a different keyspace

**Prompt:** `idx_category` exists on `catalog._default._default`, while queries hit `catalog.commerce.products`.

**Answer:** An index on the default collection does not serve named collections. Inspect `system:indexes.bucket_id/scope_id/keyspace_id` and provision the index on the **target collection** via migration.

### Exercise 9 — Index definition exists yet queries cannot use it

**Prompt:** `system:indexes` shows `idx_products_tenant_category` in state `deferred`.

**Answer:** Run `BUILD INDEX` on the target keyspace via your admin workflow, wait for `state = "online"`, and inspect `EXPLAIN`. Never treat a successful `CREATE INDEX` return as proof the index is ready to serve queries.

### Exercise 10 — `SELECT` succeeds with no indexes

**Prompt:** A newer Couchbase Server cluster has no primary or secondary indexes, yet `SELECT` still returns rows.

**Answer:** Starting in Server 7.6, under supported conditions and with `Query Use Sequential Scans` permissions, the Query Service can fall back to sequential scan; `EXPLAIN` shows `#sequentialscan`. This is not a real index, carries high cost on large collections, and does not support ephemeral buckets.

### Exercise 11 — KV succeeds while Query fails on permissions

**Prompt:** The application user holds Data Reader; `get(id)` succeeds yet SQL++ `SELECT` is denied.

**Answer:** Check **Query Select**/scan roles; KV reads and SQL++ queries require distinct privileges. Never change collection names or blindly create indexes when the root cause is RBAC.

### Exercise 12 — Application auto-creates collections on error

**Prompt:**

```java
try {
    return products.get(id).contentAsObject();
} catch (CollectionNotFoundException ex) {
    collectionManager.createCollection("commerce", "products");
    return JsonObject.create();
}
```

**Answer:** Seriously flawed. The app can recreate an **empty** collection after a real collection was dropped, hiding data loss and returning fabricated empty objects. Keep provisioning/migrations out of requests, fail readiness, check logs/backups, and never return fake data.

### Exercise 13 — Is bucket readiness enough for SQL++?

**Prompt:** `bucket.waitUntilReady(...)` succeeded. Can we conclude `idx_products_tenant_category` is online?

**Answer:** No. Bucket readiness differs from Index Service readiness. Check `system:indexes` state, `EXPLAIN`, and run an application-principal SQL++ smoke test.

### Exercise 14 — Should timeouts from a typo be retried indefinitely?

**Prompt:** Queries keep failing due to `@Scope("commerce_typo")`, and the service retries 200 times before timing out.

**Answer:** This is a **non-self-healing configuration bug**. Fix the mapping or migration; only perform bounded startup retries when metadata propagation is legitimately in flight, never infinite per-request retries.

### Exercise 15 — Keyspace error or TTL expiration?

**Prompt:** `findById("product::TEMP")` returned a document yesterday, returns empty today, and all other documents in the collection still read fine.

**Answer:** The document likely expired via TTL or was deleted—not a missing bucket/collection. Inspect expiry/audit records with proper access; do not create a new collection.

### Exercise 16 — Does reactive `Mono.empty()` hide collection errors?

**Prompt:**

```java
return reactiveProductRepository.findById(id)
    .onErrorResume(ex -> Mono.empty());
```

**Answer:** Yes. It swallows all error signals into empty, making missing collections or timeouts look like document not found. Use `switchIfEmpty` for genuinely missing IDs and `onErrorMap` for classified exceptions; never catch every `RuntimeException` into empty.

### Exercise 17 — Choosing HTTP statuses

**Prompt:** One request hits a missing Product ID, another hits a wrong collection, and another hits an offline index.

**Answer:** Missing ID in the right keyspace returns `404`. Wrong collection is an app/infrastructure error returning an appropriate `5xx`, not `404 Product`. An offline index renders search unready and may return `503`/degraded per contract—never silently return `[]`.

### Exercise 18 — Index dropped and renamed simultaneously

**Prompt:** A migration drops `idx_category_old` and creates `idx_category_v2`, while a Repository still has SQL++ hint `USE INDEX(idx_category_old)`.

**Answer:** Update the query/hint or drop the hint if the optimizer has a valid index; verify the new index is `online` before shifting traffic. Never recreate the old index inside request paths as a "workaround".

## 22. Self-Check Questions

1. **Are document keys unique across the entire cluster?** No; keys are scoped to a single collection.
2. **Does `cluster.bucket("catalog")` returning an object prove the bucket exists?** Not necessarily; the SDK uses handles with bootstrap/lazy execution.
3. **What is the SDK exception for a missing bucket?** `BucketNotFoundException` when the SDK detects the bucket is absent.
4. **Does KV with a missing scope usually throw `ScopeNotFoundException` or `CollectionNotFoundException`?** Usually `CollectionNotFoundException`; `ScopeNotFoundException` applies to management APIs.
5. **Should scopes be auto-created inside KV read catch blocks?** No; use authorized provisioning/migrations.
6. **What does KV `get` for a missing ID usually throw?** `DocumentNotFoundException`.
7. **What does Spring Data `findById` for a missing ID usually return?** `Optional.empty()`, or an empty publisher in reactive flows.
8. **Does `defaultCollection()` read the named collection `commerce.products`?** No.
9. **What do `@Scope` and `@Collection` control?** Entity keyspace mapping.
10. **Does `@Query` returning `[]` prove the collection does not exist?** No.
11. **How does SQL++ `FROM products` resolve its scope?** Depends on the configured query context; use a three-part path for diagnosis.
12. **Does `IndexNotFoundException` prove the bucket is missing?** No.
13. **Does an index on the default collection serve a named collection in the same bucket?** Not as a shared collection index; indexes are bound to specific keyspaces.
14. **Can a query immediately use an index as soon as its definition exists?** No; check `state`, build status, and query plan.
15. **What does `deferred` mean?** Definition created, not yet built.
16. **Which state indicates readiness to serve queries?** `online`.
17. **What is `EXPLAIN` used for?** Inspecting the optimizer's chosen plan and index/scan operators.
18. **Can Couchbase Server 7.6+ run `SELECT` without indexes?** Yes, using sequential scans when eligible, though not as a default performance strategy.
19. **Do sequential scans work on ephemeral buckets?** No, per Couchbase Server documentation.
20. **Which permission is needed for sequential scan fallback?** `Query Use Sequential Scans` on the keyspace.
21. **Is `#sequentialscan` a physical created index?** No; it is the plan label for scan fallback.
22. **Why can KV `get` succeed while SQL++ `SELECT` fails?** Missing Query Select rights, missing index/scan support, or wrong query context.
23. **Do `@TypeAlias` and `#{#n1ql.filter}` replace tenant authorization?** No.
24. **Does `REQUEST_PLUS` create missing indexes?** No; it only controls index freshness for existing indexes used by the query.
25. **Does bucket readiness prove indexes are online?** No.
26. **Is `onErrorResume(... Mono.empty())` safe for all errors?** No; it disguises resource failures as missing data.
27. **Should HTTP `404` be returned for a missing collection?** Not as "Product not found"; it is typically an infrastructure/config error.
28. **Does increasing timeouts fix a misspelled scope name?** No.
29. **Does recreating a dropped collection restore lost data?** No.
30. **What should be monitored after an index migration?** `system:indexes.state`, `EXPLAIN`, permissions, latency, and readiness.

## 23. Comprehensive Case Study: API Returns "No Products" After a Release

### Background

The previous release stored Products in `catalog._default._default`. The new release separated data into `catalog.commerce.products`, added `@Scope("commerce")`/`@Collection("products")`, and switched the search API from KV by ID to SQL++ by category.

However, the deployment pipeline ran in the wrong order:

```text
T0: Deploy new service
T1: Pods begin receiving traffic
T2: Migration creates scope/collection
T3: Migration creates deferred index
T4: Index build starts
T5: Index goes online
```

Between T0 and T2, Repository KV calls hit collection errors. Between T3 and T5, SQL++ search hit index/planner errors or fell back to sequential scan if supported; meanwhile, old Product data still sat in `_default._default`.

Worse, a wrapper in the service had:

```java
// ANTI-PATTERN: masks all configuration errors as "no data".
public List<Product> searchByCategory(String category) {
    try {
        return repository.findByCategory(category);
    } catch (RuntimeException ex) {
        return List.of();
    }
}
```

Users saw "0 products" instead of an infrastructure incident. Another sync job even auto-created the collection on missing errors, producing an empty collection and making diagnosis even harder.

### Causes by layer

| Layer | Mistake | Consequence |
| --- | --- | --- |
| Deployment | App opened traffic before provisioning | Bucket/scope/collection/index unavailable |
| Data migration | Failed to move Products from default to named collection | Collection existed, yet data remained in old location |
| Mapping | New Repository targeted named collection | Read path diverged from legacy SDK |
| Query/Index | Deferred index not yet built | Queries failed/slowed or hit scan fallback |
| Error handling | Caught all `RuntimeException` and returned `[]` | Masked errors; search metrics looked like empty data |
| Operations | Auto-created collection on request path | Never recovered old data and introduced drift |

### Controlled recovery plan

1. Temporarily throttle or halt traffic to the affected Product Search feature; stop writers from persisting into the wrong keyspace.
2. Inspect actual resources with operator privileges: bucket, scope, collection, migration version, and index state.
3. Verify where Products actually reside (default vs. named collection)—**never assume "creating the collection moves data automatically"**.
4. Run a data migration preserving IDs/tenants/type discriminators/TTL/CAS with backups and idempotency; if data was lost, restore from backups/audits.
5. Build indexes on the right named collection, wait for `online`, check `EXPLAIN`, and smoke test with the application user.
6. Replace broad catches with explicit error classification: document not found ≠ keyspace not found ≠ index unavailable.
7. Add startup/readiness gates so future releases open search traffic only once migrations and required indexes are ready.
8. Monitor KV/SQL++ error rates, sequential scans, latency, and returned counts before fully reopening traffic.

### Things NOT to do

- Never create a bucket-wide primary index just to silence query errors.
- Never set huge timeouts to hide a `deferred` index.
- Never `upsert` partial bodies into the new collection as a substitute for migration.
- Never treat 0 search results as proof data was deleted.
- Never return raw SDK `ErrorContext` over HTTP.
- Never open write traffic into a freshly created empty collection before recovering prior state.

**Lesson:** A resource error can appear as an obvious infrastructure failure—or turn into a **corrupted-data incident** if code swallows exceptions, query contexts point elsewhere, or scan fallbacks crawl. Proper remediation starts by verifying resources, permissions, and data placement, not randomly mutating data or indexes.

## 24. Project Adoption Checklist

- [ ] Verify the **cluster/environment** and runtime bucket name actually used.
- [ ] Provision buckets with architectural quota/replica/TTL settings; never create them inside requests.
- [ ] Provision scopes/collections in the **right order**, with exact names and casing.
- [ ] Align Spring Data `@Scope`/`@Collection` with SDK adapters and bucket configuration.
- [ ] Never confuse `defaultCollection()` with a named collection.
- [ ] Distinguish `DocumentNotFoundException` from `CollectionNotFoundException` and `BucketNotFoundException`.
- [ ] Remember `ScopeNotFoundException` belongs mainly to management APIs; missing KV scopes surface as collection missing.
- [ ] Use three-part keyspaces in SQL++ or explicitly controlled query contexts.
- [ ] Never drop `@Query`/SpEL type filters arbitrarily to "fix empty results".
- [ ] Enforce tenant authorization on every KV and Query path.
- [ ] Grant application users exact KV/Query rights without unnecessary DDL permissions.
- [ ] Create index DDL on the **exact scope/collection**, never the default collection by mistake.
- [ ] Build indexes and verify `online` before opening search traffic.
- [ ] Use `EXPLAIN` to confirm query plans/indexes and avoid broad scans.
- [ ] Account for Couchbase Server version, sequential scan support, and RBAC when indexes are absent.
- [ ] Never mistake `#sequentialscan` for a real secondary index.
- [ ] Never treat `REQUEST_PLUS` as a fix for missing keyspaces or indexes.
- [ ] Configure readiness checks with deadlines/backoff, separate from liveness.
- [ ] Retry only transient errors within budgets; never retry misspelled names infinitely.
- [ ] Preserve error signals for resource failures in reactive streams instead of returning empty.
- [ ] Never return HTTP 404 for backend resource errors or 401 for SDK credential failures.
- [ ] Classify missing resources, index states, auth, and timeouts in logs/metrics without leaking sensitive data.
- [ ] Write integration tests for keyspaces, indexes, permissions, and migrations in isolated environments.
- [ ] Maintain backup/restore and verification plans in case a scope/collection is dropped.

## Official References

- [Couchbase Java SDK — Error Messages](https://docs.couchbase.com/java-sdk/current/ref/error-codes.html): `BucketNotFound`, `CollectionNotFound`, `ScopeNotFound`, `IndexNotFound`, and SDK exception classification.
- [Couchbase Java SDK — Handling Errors](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): `ErrorContext`, timeouts, retry reasons, and readiness-related SDK behavior.
- [Couchbase Java SDK — Provisioning Cluster Resources](https://docs.couchbase.com/java-sdk/current/howtos/provisioning-cluster-resources.html): managing buckets, scopes, collections, and indexes.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, document keys, and KV operations.
- [Couchbase Java SDK — SQL++ Query](https://docs.couchbase.com/java-sdk/current/concept-docs/n1ql-query.html): Query Service, indexes, scan consistency, and SDK queries.
- [Couchbase Java SDK — QueryIndexManager API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/manager/query/QueryIndexManager.html): index APIs with scope/collection options.
- [Couchbase Java SDK — CollectionQueryIndexManager API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/manager/query/CollectionQueryIndexManager.html): managing indexes directly on named collections.
- [Couchbase Java SDK — CollectionManager API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/manager/collection/CollectionManager.html): managing scopes/collections and metadata.
- [Couchbase Server — Query without Indexes](https://docs.couchbase.com/server/current/indexes/query-without-index.html): sequential scans, `#sequentialscan`, RBAC, and limitations.
- [Couchbase Server — System Information](https://docs.couchbase.com/server/current/n1ql/n1ql-intro/sysinfo.html): `system:indexes` and query/index metadata.
- [Couchbase Server — Index Lifecycle](https://docs.couchbase.com/server/current/indexes/index-lifecycle.html): index creation, building, and online states.
- [Couchbase Server — Defer Indexes](https://docs.couchbase.com/server/current/guides/defer-index.html): creating and building deferred indexes.
- [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): SQL++ index DDL syntax.
- [Couchbase Server — BUILD INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/build-index.html): building and tracking indexes.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `@Query`, mapping, and Spring Data exception boundaries.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Scope`, `@Collection`, `@Id`, `@Version`, and entity metadata.
- [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `switchIfEmpty`/`onErrorMap`/`onErrorResume`.

**Key takeaway:** **Missing documents, collections, scopes, buckets, and indexes are distinct failures.** KV `get(id)` requires no secondary index, whereas SQL++ must resolve the right keyspace/permissions and use an index plan or sequential scan where supported. The SDK typically throws `CollectionNotFoundException` for KV missing scope/collection, while `ScopeNotFoundException` belongs to management APIs. Check **bucket → scope → collection → permissions → Query context → index state/`EXPLAIN` → data**, never swallow errors into 404/`[]`, never create resources inside request handlers, and open traffic only after provisioning, migrations, and readiness checks succeed.
