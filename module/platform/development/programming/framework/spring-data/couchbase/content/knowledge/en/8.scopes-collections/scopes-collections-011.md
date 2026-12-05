# Testing Correct Collection Access and Detecting Wrong-Namespace Bugs in Spring Data Couchbase

In a **Spring Data Couchbase** application, a successful `findById("order::1001")` call is **not sufficient proof** that the application read the right data. The same ID can exist across multiple collections; a repository may have an overriding `@Scope` or `@Collection`; a SQL++ statement may contain a hardcoded `FROM`; or a Template may be injected from a different bucket. In multi-tenant deployments, this mistake can even cause cross-tenant data access.

This lesson belongs to the **Scopes and Collections** chapter of the `SPRING_DATA_COUCHBASE` module. Its goal is to build **a test suite capable of detecting wrong bucket, scope, or collection errors** across KV operations, repositories, `CouchbaseTemplate`, SQL++, and reactive APIs. We will also avoid false conclusions caused by lagging SQL++ indexes, leftover test data, overly broad permissions, or differing environment configurations.

## 1. Identifying Exactly What Needs Verification

Couchbase organizes data along the path:

```text
bucket.scope.collection
```

For example, bucket `shop` contains:

```text
shop
├── commerce
│   ├── orders
│   └── customers
├── archive
│   └── orders_history
└── tenant_b
    └── orders
```

The same ID `order::1001` can hold different values:

| Keyspace | ID | Status Intentionally Seeded in Fixture |
| --- | --- | --- |
| `shop.commerce.orders` | `order::1001` | `CURRENT` |
| `shop.archive.orders_history` | `order::1001` | `ARCHIVED` |
| `shop.tenant_b.orders` | `order::1001` | `TENANT_B` |

These three documents are **three independent records**. If an assertion checks only "result is not `null`," accessing the wrong collection can still let the test pass.

Five groups of *invariants* must be verified:

1. **Right address:** actual bucket, scope, and collection must match the business target.
2. **Right content:** the same ID across two collections must be distinguishable by payload.
3. **No cross-access:** a document existing only in collection B must not appear via an API targeting A by default.
4. **Right query path:** KV and SQL++ must target the same expected keyspace when testing the same business operation.
5. **Right permissions and context:** callers must not access collections/tenants outside their authorized scope, even if they know the ID or keyspace name.

**Strongest strategy:** use a fixture containing **the same ID in at least two collections with contrasting payloads**, plus a document that **exists only in the wrong collection**. This dataset distinguishes routing bugs from missing-data errors.

## 2. At Which Layers Can "Wrong Namespace" Occur?

In Couchbase SQL++, the term namespace sometimes also refers to the `default:` prefix. However, when testing Spring Data, a "wrong namespace" bug typically means **wrong keyspace**: bucket, scope, collection, or query context.

| Layer | Target-Selection Mechanism | Common Error Pattern |
| --- | --- | --- |
| Application configuration | `CouchbaseClientFactory` bucket; default scope | Test connects to the right cluster but wrong bucket or baseline scope. |
| Entity | `@Scope`, `@Collection` | Entity annotation overrides configured scope. |
| Repository | Annotations on interface or method | One finder queries archive while `findById` reads current. |
| Dynamic repository | `DynamicProxyable.withScope/withCollection` | Wrong tenant proxy used, or scope switched while forgetting collection. |
| Template | `inScope/inCollection` on fluent operation | Write operation writes to a different collection than read operation. |
| SQL++ | `FROM` and `query_context` | Context selects scope A while query hardcodes keyspace B. |
| Multi-bucket | Template/client factory | Scope changes, yet bucket remains the old one. |
| Reactive | Pipeline and context | Wrong route passed, or mutable state leaks between two concurrent requests. |

From a testing standpoint, verify **the final target**, rather than merely reading source code or comparing configuration values before operations run.

## 3. Designing a "Decoy" Fixture to Catch Routing Errors

A small yet highly discriminating test dataset:

```text
Test ID A: it::run42::same
  shop.commerce.orders        -> status=CURRENT
  shop.archive.orders_history -> status=ARCHIVED

Test ID B: it::run42::archive-only
  shop.commerce.orders        -> does not exist
  shop.archive.orders_history -> status=ARCHIVE_ONLY

Test ID C: it::run42::current-only
  shop.commerce.orders        -> status=CURRENT_ONLY
  shop.archive.orders_history -> does not exist
```

Assertions should be explicit:

| Case | Expectation |
| --- | --- |
| Current repository reads Test ID A | Returns `CURRENT`. |
| Archive repository reads Test ID A | Returns `ARCHIVED`. |
| Current repository reads Test ID B | Returns empty. |
| Archive repository reads Test ID C | Returns empty. |
| Delete Test ID A from archive | The current document with the same ID still exists. |
| SQL++ filter on current | Does not include archive data. |

Because a mapping bug can send **both writes and reads to the same wrong place**, do not seed all fixtures **exclusively through the API under test**. For example, if `OrderRepository.save` uses the wrong scope and `OrderRepository.findById` also uses the wrong scope, a "save then find" test would still pass. Instead, **seed data using the Couchbase Java SDK on explicit keyspaces**, then read via the repository; likewise, use the SDK to verify where Spring Data actually wrote.

### Test Data Isolation Rules

- Use IDs prefixed with `it::` and a UUID per test or run.
- Do not share a single document key across parallel tests unless intentionally testing the same ID across multiple collections **within one test**.
- Never use production buckets/collections for write or delete testing.
- Use Testcontainers or a dedicated test cluster; clean up after tests if a cluster is shared.
- Include the fixture's bucket/scope/collection in test code and failure messages to simplify diagnosis.

## 4. Setting Up an Integration Test Environment with Testcontainers

**Unit tests** fit route-selection logic, enums, tenant policies, and service wiring. However, a mocked repository does not prove Couchbase receives queries on the right collection. To verify actual mapping, you need **integration tests** against Couchbase Server.

A typical setup:

- JUnit 5 and Spring Boot Test.
- Testcontainers Couchbase module.
- Couchbase Server supporting scopes/collections (7.0+).
- **KV**, **QUERY**, and **INDEX** services if testing SQL++ as well.
- A Spring Data Couchbase version compatible with your project's Spring Boot version.

Example Gradle dependencies, with versions managed by the project BOM:

```groovy
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:testcontainers-couchbase")
    testImplementation("org.testcontainers:testcontainers-junit-jupiter")
    testImplementation("io.projectreactor:reactor-test")
}
```

The Testcontainers artifact names above correspond to **Testcontainers 2.x**. For 1.x, Couchbase/JUnit Jupiter modules have different artifact coordinates; use a dependency set of **matching versions** managed by your BOM. Do not mix 1.x and 2.x just to copy snippets.

### 4.1. Running a Dedicated Container for a Test Class

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.couchbase.CouchbaseService;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class CollectionRoutingIT {

    @Container
    static final CouchbaseContainer CB =
        new CouchbaseContainer("couchbase/server:7.6.2")
            .withEnabledServices(
                CouchbaseService.KV,
                CouchbaseService.QUERY,
                CouchbaseService.INDEX
            )
            .withBucket(new BucketDefinition("shop"));

    @DynamicPropertySource
    static void couchbaseProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.couchbase.connection-string",
            CB::getConnectionString
        );
        registry.add("spring.couchbase.username", CB::getUsername);
        registry.add("spring.couchbase.password", CB::getPassword);
        registry.add("spring.data.couchbase.bucket-name", () -> "shop");
    }

    // Tests are implemented in later sections.
}
```

Because the container is `static`, it is shared across test methods in the same class; tests must **isolate their own data** and never assume the container restarts before each method. Docker must be available in your CI runner. Choose the Docker image and quotas based on real resources/versions; `7.6.2` is illustrative, not a hard requirement.

**Note:** the example above assumes the Spring Boot project already scans repositories and defines `OrderRepository`. For applications using a custom `AbstractCouchbaseConfiguration`, `@DynamicPropertySource` takes effect only if that configuration actually reads those properties.

### 4.2. Explicitly Creating Test Scopes and Collections

Testcontainers creates buckets per `BucketDefinition`. It **does not automatically create the domain scopes/collections** in the example. Provision them in the test fixture or via migrations before using repositories.

Java SDK example for a fresh container:

```java
import java.time.Duration;

import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.manager.collection.CollectionManager;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;

private static Cluster sdk;

@BeforeAll
static void createCollections() {
    sdk = Cluster.connect(
        CB.getConnectionString(),
        CB.getUsername(),
        CB.getPassword()
    );

    Bucket bucket = sdk.bucket("shop");
    bucket.waitUntilReady(Duration.ofSeconds(60));

    CollectionManager manager = bucket.collections();
    manager.createScope("commerce");
    manager.createScope("archive");

    manager.createCollection("commerce", "orders");
    manager.createCollection("archive", "orders_history");
}

@AfterAll
static void closeSdk() {
    if (sdk != null) {
        sdk.disconnect();
    }
}
```

This snippet is an **addition inside** `CollectionRoutingIT`, not a standalone Java file; `import` statements belong at the top of the actual file. In SDK 3.12+, `createCollection(scopeName, collectionName)` overloads exist; in older SDK versions, use `CollectionSpec.create(collectionName, scopeName)` and call `createCollection(spec)`.

Management operations can take time to propagate state. In shared environments or test retries, handle `ScopeExistsException` / `CollectionExistsException` specifically and wait for resources to become ready, rather than treating every post-creation "not found" error as an application bug. Never swallow all exceptions and keep running.

### 4.3. Remember Index State

ID-based KV tests **do not require SQL++ secondary indexes**. However, property-based finder tests require the Query Service and appropriate indexes; provision them separately:

```sql
CREATE INDEX ix_it_current_status
ON `shop`.`commerce`.`orders`(status);

CREATE INDEX ix_it_history_status
ON `shop`.`archive`.`orders_history`(status);
```

Wait for indexes to become **ONLINE** before asserting SQL++ results. In modern Couchbase Server versions, some queries can run via **sequential scan** even without a secondary index; therefore, do not write tests assuming "missing index must throw an error." Instead, inspect the **`EXPLAIN` plan** when the goal is verifying the right index and performance.

## 5. Entity and Repository for Real Testing

Keep the entity small with clear mapping. The snippets below can live in their respective application/test files; package declarations are omitted for brevity.

### 5.1. Entity

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class OrderDocument {

    @Id
    private String id;

    private String status;

    public OrderDocument() {
    }

    public OrderDocument(String id, String status) {
        this.id = id;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

### 5.2. Active Repository with Dynamic Selection

```java
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.DynamicProxyable;
import org.springframework.data.couchbase.repository.Scope;

@Scope("commerce")
@Collection("orders")
public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String>,
                DynamicProxyable<OrderRepository> {
}
```

Both `@Scope` / `@Collection` annotations belong to **`org.springframework.data.couchbase.repository`**, not `core.mapping`. `DynamicProxyable<OrderRepository>` returns a proxy of the same interface type when calling `withScope()` and `withCollection()`.

With the repository above:

- `orderRepository.findById(id)` must target `shop.commerce.orders`.
- `orderRepository.withScope("archive").withCollection("orders_history").findById(id)` must target `shop.archive.orders_history`.

If the entity also has scope/collection annotations, repository annotations take higher precedence. If using a Template with fluent `inScope/inCollection`, the Template's direct selection takes higher precedence than entity annotations.

## 6. The Most Important Integration Test: Same ID, Different Status

A strong test should **seed data with the SDK** across two collections, then **read via the Spring Data repository**.

The following snippet goes inside `CollectionRoutingIT` from section 4, with `CB` and `sdk` fields already declared:

```java
import java.util.UUID;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Autowired
private OrderRepository orderRepository;

@Test
void sameId_mustReadFromTheSelectedCollection() {
    String id = "it::" + UUID.randomUUID();

    Collection current = sdk.bucket("shop")
        .scope("commerce")
        .collection("orders");

    Collection history = sdk.bucket("shop")
        .scope("archive")
        .collection("orders_history");

    // Use SDK as an oracle independent of the Spring Data repository.
    current.upsert(id, JsonObject.create()
        .put("status", "CURRENT")
        .put("_class", OrderDocument.class.getName()));

    history.upsert(id, JsonObject.create()
        .put("status", "ARCHIVED")
        .put("_class", OrderDocument.class.getName()));

    OrderDocument fromCurrent = orderRepository
        .findById(id)
        .orElseThrow();

    OrderDocument fromHistory = orderRepository
        .withScope("archive")
        .withCollection("orders_history")
        .findById(id)
        .orElseThrow();

    assertEquals("CURRENT", fromCurrent.getStatus());
    assertEquals("ARCHIVED", fromHistory.getStatus());

    // Cross-check physical location via Java SDK.
    assertEquals("CURRENT",
        current.get(id).contentAsObject().getString("status"));
    assertEquals("ARCHIVED",
        history.get(id).contentAsObject().getString("status"));
}
```

Purpose of each check:

- The test keeps the **ID** identical and changes only the **keyspace**.
- Differing `status` values cause the test to fail if routing is wrong.
- Documents created via SDK include the `_class` field so Spring Data metadata-aware queries can filter the entity type properly.
- Direct SDK reads on each collection verify where the data physically sits, avoiding tests where "Spring Data writes and reads its own mistake."
- Fresh UUIDs prevent collisions with previous runs.

If both assertions return `CURRENT`, check whether `withScope/withCollection` was actually applied, or whether a wrapper/service reused the original repository instead of the returned proxy.

## 7. Negative Test: A Document Only in the Wrong Collection

An even stronger check creates a document **existing only in archive** and verifies the default repository does **not** return it.

```java
@Test
void currentRepository_mustNotSeeArchiveOnlyDocument() {
    String id = "it::archive-only::" + UUID.randomUUID();

    sdk.bucket("shop")
        .scope("archive")
        .collection("orders_history")
        .insert(id, JsonObject.create()
            .put("status", "ARCHIVE_ONLY")
            .put("_class", OrderDocument.class.getName()));

    assertTrue(orderRepository.findById(id).isEmpty());

    assertEquals("ARCHIVE_ONLY",
        orderRepository
            .withScope("archive")
            .withCollection("orders_history")
            .findById(id)
            .orElseThrow()
            .getStatus());
}
```

A bug routing to archive causes `isEmpty()` to fail. Without creating the "decoy" document in archive, a test checking an ID absent from both places would **pass even if the repository pointed to the wrong collection**.

Implement the symmetric test as well: a document existing only in current must not appear via the archive repository.

### Why Test the Reverse Direction Too?

Suppose code selects the wrong scope, and by coincidence that wrong scope lacks a document for that ID; a "not found" assertion still passes on outcome, yet is wrong on destination. To prove there is no cross-access, design fixtures so any misrouting **leaves an unmistakable signal**.

## 8. Test the Write Path Too: Do Not Test Only findById

Another risk is reading correctly while `save()` or `upsert` writes to another collection because a service uses a different Template/repository.

### 8.1. Write with Spring Data, Verify with SDK

```java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

@Autowired
private CouchbaseTemplate template;

@Test
void templateWrite_mustLandInCommerceOrdersOnly() {
    String id = "it::write::" + UUID.randomUUID();

    OrderDocument order = new OrderDocument(id, "JUST_WRITTEN");

    template.upsertById(OrderDocument.class)
        .inScope("commerce")
        .inCollection("orders")
        .one(order);

    var current = sdk.bucket("shop")
        .scope("commerce")
        .collection("orders");

    var history = sdk.bucket("shop")
        .scope("archive")
        .collection("orders_history");

    assertTrue(current.exists(id).exists());
    assertEquals("JUST_WRITTEN",
        current.get(id).contentAsObject().getString("status"));
    assertTrue(!history.exists(id).exists());
}
```

Here, the oracle is the Java SDK using **explicit physical paths**. The test fails if the Template actually writes into `archive.orders_history` or another collection.

Calling `inScope()` / `inCollection()` selects a target only within **the bucket of the injected Template**. If the application uses multiple buckets, add a test verifying the exact `CouchbaseClientFactory`/Template; identical scope and collection names in a different bucket still represent a different storage location.

### 8.2. Deletions Must Be Collection-Local

With the same ID in both current and archive, delete via the archive repository:

```java
orderRepository
    .withScope("archive")
    .withCollection("orders_history")
    .deleteById(id);
```

Assertions should be:

```java
assertTrue(current.exists(id).exists());
assertTrue(!history.exists(id).exists());
```

Before this step, the fixture must create the ID in **both collections**; `current` and `history` are SDK `Collection` instances retrieved from their respective scopes. This tests **side effects**, not just return values.

## 9. Clearly Distinguishing "Document Not Found" from "Wrong Namespace"

A common mistake is lumping all read failures into "not found." In reality, separate them:

| Outcome | Likely Cause |
| --- | --- |
| `findById(id)` returns `Optional.empty()` | Document does not exist in the **selected keyspace**; possibly due to wrong mapping. |
| Scope/collection not found error | Resource not provisioned, misspelled name, or switched scope without updating collection. |
| Permission error | Account lacks required KV/Query permissions on the keyspace. |
| SQL++ returns 0 rows immediately after write | Possibly wrong keyspace, wrong filter/mapping, or secondary index not yet updated. |
| SQL++ fails due to index/query plan | Missing or non-ready index, or Query Service issue. |
| Data belongs to another tenant | Routing or tenant authorization/predicate check failed. |

In production code, never catch all SDK errors and turn them into `Optional.empty()`. That behavior disguises permission or keyspace configuration bugs as "order not found," hiding root causes and making tests harder to catch issues.

### Testing Misconfigured Resources

You can add a dedicated test whose configuration intentionally points to a nonexistent collection (e.g., `orders_typo`). The assertion need not bind to **one specific exception subclass** across all SDK versions, but it must distinguish two cases:

- Path has an existing collection, ID does not exist → missing-document case.
- Path has a nonexistent collection → **configuration/resource error**, never silently falling back to `_default`.

Verify that exceptions/logs contain sufficient keyspace and error-type details rather than relying on an exact English message string that may change across server versions.

## 10. SQL++: Verifying Query Keyspaces and Scan Consistency

### 10.1. Full Keyspaces as an Independent Oracle

With SQL++, full paths eliminate dependence on query context:

```sql
SELECT META(o).id AS documentId, o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE o.status = "CURRENT";

SELECT META(h).id AS documentId, h.status
FROM `shop`.`archive`.`orders_history` AS h
WHERE h.status = "ARCHIVED";
```

When tests verify SQL++ across two keyspaces, use the same test verification IDs and distinguishing conditions as the KV fixture.

### 10.2. Using REQUEST_PLUS to Avoid Flaky Tests from Index Lag

SQL++ usually reads through indexes. With default consistency, a document newly upserted via KV may not yet be visible to the Query Service. Never add `Thread.sleep(1000)` and hope CI is always fast enough.

SDK example:

```java
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

QueryResult result = sdk.query(
    "SELECT META(o).id AS documentId, o.status " +
    "FROM `shop`.`commerce`.`orders` AS o " +
    "WHERE o.status = $status",
    queryOptions()
        .parameters(
            JsonObject.create().put("status", "CURRENT")
        )
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
);
```

`REQUEST_PLUS` forces the query to wait until the index catches up to the time of the request. It can increase latency, so use it only in tests or business flows that truly require that guarantee. Never use `REQUEST_PLUS` as a workaround for a wrong `FROM` clause or incorrect `_class` filter.

### 10.3. Comparing Query Context and Full Keyspaces

When using `scope.query(...)`, shorthand collection names resolve within that scope:

```java
var archiveScope = sdk.bucket("shop").scope("archive");

QueryResult archived = archiveScope.query(
    "SELECT META(h).id AS documentId, h.status " +
    "FROM `orders_history` AS h WHERE h.status = $status",
    queryOptions()
        .parameters(
            JsonObject.create().put("status", "ARCHIVED")
        )
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
);
```

However, `cluster.query("FROM `shop`.`commerce`.`orders` ...")` with a full keyspace points to current even if query context is set to archive. In tests, state **both the query text and query context** explicitly so readers do not draw wrong conclusions.

**Note:** SQL++ can read data outside the Spring Data repository's scope if you hardcode `FROM`. Therefore, tests for custom SQL++ must verify the keyspace from **the final executed query itself**, not just from annotations.

## 11. Testing Property-Based Repository Finders and @Query

Repositories follow scope/collection routing precedence from highest to lowest:

1. `inScope()/inCollection()` on a fluent Template operation.
2. `withScope()/withCollection()` on a Template/repository instance.
3. `@Scope/@Collection` on a repository method.
4. `@Scope/@Collection` on a repository interface.
5. `@Scope/@Collection` on an entity.
6. Baseline scope configuration.

If tests only call `findById`, you have only tested the KV path. Finders such as `findByStatus` typically generate SQL++ and may use different method-level annotations.

Example:

```java
import java.util.List;

import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Scope;

@Scope("commerce")
@Collection("orders")
public interface OrderQueryRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByStatus(String status);

    @Scope("archive")
    @Collection("orders_history")
    List<OrderDocument> findByStatusAndIdNot(
        String status, String excludedId
    );
}
```

**Scenarios that must be tested:**

- `findByStatus("CURRENT")` targets current (interface annotation).
- The method-annotated finder targets archive.
- A finder targeting the right collection without an index may perform poorly or fail depending on version/configuration.
- Generated SQL++ may include an entity-type filter predicate (often involving `_class`); fixtures created via SDK must retain matching metadata.

With custom `@Query`:

```java
import org.springframework.data.couchbase.repository.Query;

@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
       "AND status = $1")
List<OrderDocument> findWithStatus(String status);
```

SpEL expressions provided by Spring Data build the SELECT/FROM and mapping conditions. When testing repository scope/collection overrides, verify whether `@Query` truly uses dynamic mapping or is pinned by a hardcoded `FROM`.

### How to Test Finders Effectively

1. Prepare matching status data across two collections with **distinct identifying values**.
2. Create required indexes and wait for them to go online.
3. Use the finder's actual predicate, not just `findAll()` if business code does not use `findAll()`.
4. Assert **the exact set of IDs**, not merely `size() > 0`.
5. Cross-check against an SDK query using a full keyspace path and appropriate consistency.
6. Name tests to reflect scope: `findArchivedOrders_mustNotReturnCurrentOrders`.

## 12. Testing Tenant Routing: From Authorization to Storage

When each tenant has its own scope or collection, a wrong-keyspace bug becomes a security vulnerability. A service normally flows through:

```mermaid
flowchart TD
    A["Request tenantId + operation"] --> B["Authenticate principal"]
    B --> C["Check membership / permissions"]
    C --> D{"Authorized?"}
    D -->|No| E["Reject, do not call repository"]
    D -->|Yes| F["Look up registry: tenant -> keyspace"]
    F --> G{"Tenant ACTIVE and valid route?"}
    G -->|No| E
    G -->|Yes| H["withScope + withCollection / Template"]
    H --> I["Couchbase KV / SQL++"]
```

A mandatory test suite includes:

| Scenario | Key Assertion |
| --- | --- |
| User A reads Tenant A's order | Exact document A, exact keyspace. |
| User A requests Tenant B | Rejected **before** touching the DB. |
| User A knows Tenant B's order ID | Cannot read/modify/delete in Tenant B. |
| Tenant is `SUSPENDED` | Registry returns no active route; no fallback to default. |
| Calling only `withScope` without collection | Test catches wrong or missing keyspace pair. |
| Requests A and B run concurrently | No proxy/context leakage between the two tenants. |
| Broad-privilege Couchbase account | Application authorization still blocks unauthorized access. |

With a **shared collection**, there is no per-tenant namespace at the Couchbase layer. In that case, verify the `tenantId` predicate in every query and document ownership on ID-based lookups:

```sql
SELECT META(o).id AS documentId, o.status
FROM `shop`.`shared`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status;
```

Tests must seed Tenant A and Tenant B data with the same status, then confirm Query A returns only A's IDs. Never use an admin account to claim that RBAC protects real end-user scopes.

## 13. Testing RBAC Must Use Restricted Credentials

A test running as a cluster-admin Couchbase user can prove **routing works**, but **cannot prove access is restricted**.

To test RBAC, create dedicated test accounts, for example:

- `reader_current` with read/query permissions on `shop.commerce.orders`.
- No permissions on `shop.archive.orders_history`.
- Two fixtures sharing the same ID in current and archive.

Expectations:

1. Accessing current with the authorized user → succeeds.
2. Accessing archive with the same user → **rejected**, never returning archive data.
3. The application does not fall back to current or `_default` upon hitting an archive permission error.
4. Permission errors are surfaced as the right error category rather than converted into "document not found."

Roles and permission scopes depend on KV vs. SQL++ access patterns (for instance, KV read and Query SELECT require different privileges). Test accounts should mirror **the service's real role**, not just Testcontainers admin credentials.

## 14. Testing Reactive APIs with StepVerifier

`ReactiveCouchbaseTemplate` and `ReactiveCouchbaseRepository` have the exact same routing requirements. The difference is that operations return `Mono` or `Flux` and execute only upon subscription.

Example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;

import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Autowired
private ReactiveCouchbaseTemplate reactiveTemplate;

@Test
void reactiveRead_mustUseArchiveCollection() {
    String id = "it::reactive::" + UUID.randomUUID();

    sdk.bucket("shop")
        .scope("archive")
        .collection("orders_history")
        .insert(id, JsonObject.create()
            .put("status", "REACTIVE_ARCHIVE")
            .put("_class", OrderDocument.class.getName()));

    var publisher = reactiveTemplate
        .findById(OrderDocument.class)
        .inScope("archive")
        .inCollection("orders_history")
        .one(id);

    StepVerifier.create(publisher)
        .assertNext(doc ->
            assertEquals("REACTIVE_ARCHIVE", doc.getStatus())
        )
        .verifyComplete();
}
```

This snippet belongs in a test class that already has `sdk` and imports `UUID`/`JsonObject` from earlier examples. If no document exists in the target collection, the pipeline may complete empty without emitting a value; `assertNext` catches that immediately.

Add a reactive negative test too: a document existing only in current must not appear through a Template/repository targeting archive. If the application uses `DynamicProxyable<ReactiveOrderRepository>`, test the same ID across both locations just like in imperative tests.

**Avoid reactive pitfalls:**

- Do not simply create a publisher and assert on the variable: the DB may never have been called.
- Use `StepVerifier` or an appropriate test subscriber to execute the pipeline.
- Never store per-request tenant/collection state in a mutable singleton field or uncontrolled `ThreadLocal`.
- When handling concurrency, run tests with two tenants and multiple publishers, verifying each publisher retains its own route.

## 15. Testing Multi-Bucket Configurations

An application may use two Templates:

```text
liveTemplate    -> bucket shop-live
auditTemplate   -> bucket shop-audit
```

Even if both buckets contain `commerce.orders`, `inScope("commerce").inCollection("orders")` **does not change the Template's bucket**.

A fixture can seed the same key:

```text
shop-live.commerce.orders  : status=LIVE
shop-audit.commerce.orders : status=AUDIT_COPY
```

Required tests:

- Current repository or `liveTemplate` reads `LIVE`.
- Audit repository or `auditTemplate` reads `AUDIT_COPY`.
- `RepositoryOperationsMapping.map(...)` binds the right repository to the right bucket.
- `mapEntity(...)` applies only to repositories without a specific mapping.
- `setDefault(...)` handles unmapped repositories.
- When using `@EnableCouchbaseRepositories(couchbaseTemplateRef = ...)` per package, each package is scanned exactly once.

**Do not merely mock the two Template beans:** mocking will not catch cases where both beans accidentally share the same `CouchbaseClientFactory` and bucket.

## 16. Testing TTL, CAS, and Transactions in the Exact Collection

### 16.1. TTL

If a business flow writes a document with a 30-minute expiration, tests should not assert only that it was saved. Inspect expiry via API or test over a controlled short duration, while verifying the **selected collection** has a compatible `maxTTL` policy.

Never run `Thread.sleep(30 minutes)` in CI. Use test configuration with a controlled short TTL, combine with expiry metadata inspection APIs where appropriate, and test expiration behavior separately. When moving documents between collections, expiry is not automatically preserved unless the copy process explicitly carries it over.

### 16.2. CAS / Optimistic Locking

Attempt concurrent updates to the same document from two stale reads to verify `@Version`/CAS if your application uses it. Remember, however, that **CAS applies only to one document in one exact collection**. A conflict test on `shop.commerce.orders` proves nothing about a document sharing the same ID in `shop.archive.orders_history`.

### 16.3. Transactions

If a business operation writes across multiple collections, write transaction tests using the corresponding API along with failure/retry scenarios. Two independent `repository.save()` calls are not atomic. A test that "writes one document, then writes another" does not prove full rollback.

**Recommended testing order:** verify the keyspace of every operation first, and only then test expiry, CAS, or transactions; if the keyspace is wrong, concurrency/consistency assertions may be verifying the wrong document.

## 17. Recommended Test Matrix

Your test suite should cover **APIs**, **keyspaces**, and **failure modes**:

| ID | API / Flow | Fixture | Assertion |
| --- | --- | --- | --- |
| T01 | Repository `findById` | Same ID in current/archive, different status | Reads only the current status. |
| T02 | Dynamic repository `withScope/withCollection` | Same ID | Reads only the archive status. |
| T03 | Negative KV | ID exists only in archive | Current repository sees nothing. |
| T04 | Template `upsertById` | New ID | SDK confirms data exists only in the target collection. |
| T05 | Delete via archive repo | Same ID in both locations | Current still exists; archive is deleted. |
| T06 | SQL++ finder | Documents with distinct statuses across two collections | Result list has exact IDs from exact keyspace. |
| T07 | Custom `@Query` | Hardcoded `FROM` differing from annotation | Test detects the query hitting the wrong location. |
| T08 | SQL++ query context | Shorthand/full collection names | Results match context and full keyspace rules. |
| T09 | Repository method annotation | Method selects archive, interface selects current | Each method hits its exact target. |
| T10 | Reactive Template/repository | Same ID | `StepVerifier` confirms exact routing. |
| T11 | Tenant A/B | Documents with same ID in two scopes | No cross-access even when ID is known. |
| T12 | RBAC | Credential restricted to current | Archive read rejected, no fallback. |
| T13 | Multi-bucket | Same keyspace suffix in two buckets | Each Template reads the right bucket. |
| T14 | Invalid resource | Nonexistent collection | Clear configuration error, never treated as empty result. |
| T15 | Write then immediate query | Newly written KV, SQL++ query | Consistency explicitly chosen; never tested with fixed sleep. |
| T16 | CAS/TTL/transaction | Documents per business policy | Properties verified inside the **exact keyspace**. |

Not every project must place all T01–T16 in a single test class. Splitting them into groups by speed and reliability keeps CI maintainable.

## 18. Tips for Keeping Tests Stable and Easy to Diagnose

### 18.1. Do Not Depend on Test Execution Order

If test B only passes after test A creates a document, the fixture is not independent. Seed data inside the test that uses it, or in `@BeforeEach` with unique IDs.

### 18.2. Wait for Resource State, Not Blind Timeouts

After creating scopes/collections/indexes, wait for them to become ready. Prefer bounded polling, SDK readiness checks, or index state checks over inserting a fixed `Thread.sleep(...)`.

### 18.3. Distinguish Result Count from Correctness

Weak assertion:

```java
assertTrue(results.size() > 0);
```

Better assertion:

```java
assertEquals(
    java.util.Set.of(expectedId),
    results.stream()
        .map(OrderDocument::getId)
        .collect(java.util.stream.Collectors.toSet())
);
```

Also assert list size when duplicates or unexpected extra results must be prevented. For ordered results, verify exact ordering against the specified `ORDER BY`.

### 18.4. Include Full Keyspace Information in Test Failures

Failure messages should display:

```text
Expected: shop.commerce.orders / id=it::... / status=CURRENT
Actual:   shop.archive.orders_history / id=it::... / status=ARCHIVED
Operation: OrderRepository.findById
```

Do not log credentials or payloads containing real personal data in CI logs. Use synthetic fixtures and test identifiers.

### 18.5. Testcontainers Does Not Replace Real Environment Testing

Testcontainers catches routing bugs at the Spring Data and SDK layers, but does not automatically validate operational traits like real production roles, production index topologies, multi-node setups, cross-cluster buckets, or network policies. Those require dedicated smoke/staging tests.

## 19. Checklist Before Merging Scope/Collection Changes

Whenever a pull request modifies `@Scope`, `@Collection`, `getScopeName()`, `withScope`, or `inCollection`, verify:

1. **Keyspace diagram exists** showing `bucket.scope.collection` before and after the change.
2. **Discriminating fixture exists:** same ID in old and new collections with differing payloads.
3. **Positive tests exist** reading/writing the exact new collection.
4. **Negative tests exist** confirming documents residing only in other collections are not visible.
5. **Independent oracle exists** using the SDK or explicit full-keyspace queries, not just save-then-find via the same API.
6. **SQL++ finder tests exist** if the application uses property-based queries.
7. **Indexes and Query Service** are provisioned and ready in tests.
8. **Custom `@Query` checks exist** for hardcoded `FROM` clauses and query contexts.
9. **Permission tests exist** if keyspaces correspond to different tenants or roles.
10. **Reactive and concurrency tests exist** if the application uses Reactor pipelines.
11. **Multi-bucket checks exist** if `ClientFactory`/Template mappings changed.
12. **Legacy data plan exists:** changing mappings does not migrate existing documents.
13. **Permission/resource errors are never turned into empty results**.
14. **Tests are repeatable** on CI without relying on leftover state.
15. **Performance checked:** inspect `EXPLAIN` and indexes on the right keyspace, not just whether queries return data.

## 20. Applied Exercises

**Exercise 1 — Same ID, Different Collections.** A document `order::700` has status `NEW` in `commerce.orders` and `ARCHIVED` in `archive.orders_history`. The current repository returns `ARCHIVED`. What should you check?

**Answer:** check the repository's bucket, `@Scope/@Collection` on entity/interface/method, any `withScope/withCollection` proxy used, and inspect each collection directly via the SDK. This is a clear sign of misrouting or an overridden mapping.

**Exercise 2 — Save Then Find Both Pass.** A test calls `repository.save(order)` and then `repository.findById(id)`, getting the expected object back. Does the test prove it was saved to `commerce.orders`?

**Answer:** not yet. If both operations hit the same wrong scope, the test still passes. Verify the physical storage location with an explicit SDK call or query.

**Exercise 3 — Present in KV, Missing in SQL++ Query.** Immediately after `upsert`, `findById` finds the document while `findByStatus` does not. Can you conclude the repository query uses the wrong collection?

**Answer:** no. Verify keyspace, index readiness, mapping metadata, and scan consistency. You can re-test with `REQUEST_PLUS` where appropriate.

**Exercise 4 — Tenant B Read by User A.** If the service account has permissions on both scopes, does calling `withScope("tenant_b")` from User A's request get blocked automatically by Couchbase?

**Answer:** not necessarily. DB RBAC applies to the service credential. The application must authorize membership and action before selecting the keyspace; tests must confirm User A is rejected before any DB call.

**Exercise 5 — Reactive Returns Mono Without Running the Query.** A test constructs `Mono<OrderDocument> result` without subscribing. Can you verify routing from that?

**Answer:** no. Use `StepVerifier` or a test subscriber to execute the pipeline and assert the exact payload from the expected collection.

**Exercise 6 — SQL++ Missing an Index.** On Server 7.6+, a query still runs without a secondary index. Can you skip index testing?

**Answer:** no. The query may fall back to a sequential scan and still return results; when performance matters, check `EXPLAIN`, index readiness, and actual query plans.

## Key Takeaways

**Testing the right collection means testing *data routing and isolation*, not just CRUD.** Seed the same ID with differing payloads in two collections, add a decoy document existing only in the "wrong" collection, and use the **SDK as an independent oracle**. Test reads, writes, deletes, repository finders, SQL++, Templates, reactive flows, and tenant permissions. When SQL++ misses newly written data, distinguish keyspace errors from index lag; when encountering permission or resource errors, never disguise them as "not found." This catches subtle deployment mismatches early.

## References

- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): annotations, Template, `DynamicProxyable`, and scope/collection precedence order.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): differences between ID-based KV operations and SQL++ property queries.
- [Testcontainers for Java — Couchbase module](https://java.testcontainers.org/modules/databases/couchbase/): starting `CouchbaseContainer` and defining test buckets.
- [Testcontainers — JUnit 5](https://java.testcontainers.org/test_framework_integration/junit_5/): static/instance container lifecycles and parallel test constraints.
- [Couchbase Java SDK — Provisioning Cluster Resources](https://docs.couchbase.com/java-sdk/current/howtos/provisioning-cluster-resources.html): creating scopes/collections with the SDK.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): queries, parameters, and `REQUEST_PLUS`.
- [Couchbase Java SDK — Query Context and Indexes](https://docs.couchbase.com/java-sdk/current/concept-docs/n1ql-query.html): full keyspaces, query context, indexes, and sequential scans.
