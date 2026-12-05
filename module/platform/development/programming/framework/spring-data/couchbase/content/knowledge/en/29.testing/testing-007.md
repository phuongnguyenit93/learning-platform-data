# Testing CRUD, Derived Queries, and @Query Against Real Data in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Build **integration tests against a real Couchbase Server** for `save`, `findById`, `existsById`, `deleteById`, and entity updates via Spring Data Couchbase.
2. Clearly distinguish **Key-Value (KV) operations by document key** from **SQL++ queries on JSON fields**; provision matching secondary indexes for each query.
3. Verify derived query methods such as `findByCustomerIdAndStatusOrderByCreatedAtAsc` against a **controlled dataset**.
4. Write and test `@Query` using `#{#n1ql.selectEntity}`, `#{#n1ql.filter}`, positional `$1`/`$2` parameters, or named `@Param` safely.
5. Prove `@Id`, `@Field`, `@Scope`, `@Collection`, and `@Version` mappings by cross-checking against the JSON body and CAS from the Couchbase Java SDK.
6. Control query consistency with `@ScanConsistency` or SDK `QueryOptions` to eliminate flaky tests immediately after seeding.
7. Write negative, boundary, sorting, pagination, missing/null data, optimistic locking, reactive, and safe cleanup tests.
8. Organize the suite in CI so results never depend on Docker host ports, leftover data, JUnit execution order, or unready indexes.

This topic belongs to the **Testing** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++, alongside buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs. The goal is not testing a mock repository returning scripted data, but **verifying the contract between Java code and a running Couchbase Server**.

> **Testing axis:** ID-based CRUD mainly uses KV; field queries/`@Query` use SQL++ and indexes; entity write–read tests must include raw JSON checks to catch symmetric mapping bugs on both sides.

## 1. Four Questions a Data Test Suite Must Answer

When an Order is created, updated, searched, and deleted, the test suite must answer four independent questions:

| Question | Code Path Exercised | Bugs Mocks Usually Miss |
| --- | --- | --- |
| Is the document saved under the right key? | Repository → Converter → SDK KV → Server | Wrong keyspace, wrong ID, data not saved |
| Does JSON decode back into the entity properly? | SDK KV → Converter → Repository | Wrong `@Field` name, type hint, constructor |
| Do customer/status queries run properly? | Spring Data query creator → SQL++ → Index → Converter | Invalid query syntax/index, type filter, projection |
| Are updates/deletes protected under concurrency? | Spring Data CAS/Version → SDK KV → Server | Lost updates, stale CAS overwritten |

~~~mermaid
flowchart TD
    A["JUnit 5 integration test"] --> B["Spring Data repository"]
    B --> C{"Operation type?"}
    C -->|"save/findById/deleteById"| D["KV by document key"]
    C -->|"findBy... / @Query"| E["SQL++ Query Service"]
    E --> F["Secondary index"]
    D --> G["Couchbase Server"]
    F --> G
    H["Raw SDK JSON + CAS assertion"] --> G
~~~

**Never call a test that only stubs `when(repository.findById(...)).thenReturn(...)` a Couchbase CRUD test.** That is useful for the service layer, but never touches the server, JSON, or indexes.

### 1.1. Scope Matrix

| Test | Unit/Mock | Real Couchbase |
| --- | --- | --- |
| Business rule rejects negative amounts | Good | Not required |
| Service maps not-found to HTTP 404 | Good | Not required |
| `save` writes field `amount_vnd` | No | Yes |
| `findById` targets `sales.orders` | No | Yes |
| `findByCustomerId` sees newly written data | No | Yes + scan consistency |
| `@Query` resolves SpEL/params accurately | No | Yes + Query Service/index |
| `@Version` detects CAS conflicts | Only stubs handler branch | Yes |
| TTL / multi-document transactions | Policy tests only | Yes + dedicated setup |

## 2. Test Environment: Pin Versions and Create Isolated Resources

Examples in this lesson use **Java 17+, Spring Boot 3.5.x, Testcontainers 1.x, and Couchbase Java SDK 3.x**. For Spring Boot 4.x/Testcontainers 2.x, update artifacts/packages per the table without mixing major versions.

| Component | Boot 3.x / Testcontainers 1.x | Boot 4.x / Testcontainers 2.x |
| --- | --- | --- |
| Data starter | `spring-boot-starter-data-couchbase` | Corresponding starter |
| Test slice | `org.springframework.boot.test.autoconfigure.data.couchbase.DataCouchbaseTest` | `org.springframework.boot.data.couchbase.test.autoconfigure.DataCouchbaseTest` |
| Boot test dependencies | `spring-boot-starter-test` | `spring-boot-starter-data-couchbase-test` or matching test module |
| Testcontainers Couchbase | `org.testcontainers:couchbase` | `org.testcontainers:testcontainers-couchbase` |
| Testcontainers JUnit | `org.testcontainers:junit-jupiter` | `org.testcontainers:testcontainers-junit-jupiter` |
| Boot Testcontainers support | `spring-boot-testcontainers` | `spring-boot-testcontainers` |

Gradle example:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:couchbase'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'io.projectreactor:reactor-test'
}
~~~

Pin the Couchbase image **per project**, for example:

~~~java
DockerImageName image =
    DockerImageName.parse("couchbase/server:community-7.2.5");
~~~

This tag is illustrative and should be replaced with a Server version within your SDK/production compatibility matrix. Never use `latest` in integration regression suites.

### 2.1. Resources Used in This Lesson

~~~text
Bucket:       shop_it
Scope:        sales
Collection:   orders
Index:        ix_orders_customer_status_created
Document keys: it::<runId>::order::draft-a
              it::<runId>::order::draft-b
              it::<runId>::order::confirmed-c
              it::<runId>::order::other-d
~~~

These resources are **never in a production database**. Each test generates a `runId` or isolated namespace to prevent key collisions during parallel execution.

~~~mermaid
flowchart TB
    A["CouchbaseContainer(shop_it)"] --> B["Create sales.orders"]
    B --> C["CREATE INDEX + watch ONLINE"]
    C --> D["Seed Order fixtures"]
    D --> E["CRUD/KV tests"]
    D --> F["Derived queries"]
    D --> G["@Query tests"]
    E --> H["Clean up owned keys"]
    F --> H
    G --> H
~~~

## 3. Sample Entity: OrderDocument with Key, Mapping, and CAS

We store customer Orders. Physical JSON fields use `snake_case`, while Java properties use `camelCase`.

~~~java
package com.example.shop.sales;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    @Version
    private Long cas;

    @Field("customer_id")
    private String customerId;

    @Field
    private String status;

    @Field("amount_vnd")
    private long amountVnd;

    @Field("created_at")
    private String createdAt;

    protected OrderDocument() {}

    public OrderDocument(String id, String customerId, String status,
                         long amountVnd, String createdAt) {
        if (id == null || id.isBlank()
                || customerId == null || customerId.isBlank()
                || status == null || status.isBlank()
                || amountVnd < 0
                || createdAt == null || createdAt.isBlank()) {
            throw new IllegalArgumentException("Invalid Order");
        }
        this.id = id;
        this.customerId = customerId;
        this.status = status;
        this.amountVnd = amountVnd;
        this.createdAt = createdAt;
    }

    public String getId() { return id; }
    public Long getCas() { return cas; }
    public String getCustomerId() { return customerId; }
    public String getStatus() { return status; }
    public long getAmountVnd() { return amountVnd; }
    public String getCreatedAt() { return createdAt; }

    public void confirm() {
        if (!"DRAFT".equals(status)) {
            throw new IllegalStateException("Can only confirm DRAFT orders");
        }
        status = "CONFIRMED";
    }

    public void changeAmount(long newAmount) {
        if (!"DRAFT".equals(status) || newAmount < 0) {
            throw new IllegalStateException("Cannot change amount");
        }
        amountVnd = newAmount;
    }
}
~~~

**Mapping notes:**

- `@Id` uses the **document key** in `shop_it.sales.orders`, and does not automatically write a JSON `id` field.
- `@Version Long cas` binds to **CAS metadata** issued by Couchbase Server; it is not a JSON `version` field.
- `@Field("customer_id")` maps the Java property `customerId` to JSON key `customer_id`.
- `@Scope` and `@Collection` point to the fixture-created resources; an `order::...` key prefix never selects a collection automatically.
- `createdAt` is stored as an ISO-8601 UTC string solely so fixture sorting stays deterministic; in production prefer `Instant`/converters and test them separately.

Expected JSON body after saving:

~~~json
{
  "_class": "com.example.shop.sales.OrderDocument",
  "customer_id": "customer::u100",
  "status": "DRAFT",
  "amount_vnd": 150000,
  "created_at": "2026-01-15T08:00:00Z"
}
~~~

`_class` may differ if `@TypeAlias` or a custom type mapper is used. Do not hardcode this class name into every test if changing the alias is an intentional configuration choice.

## 4. Repository: CRUD, Derived Queries, and @Query

A Spring Data repository includes key-based CRUD methods; we add name-derived queries and custom SQL++.

~~~java
package com.example.shop.sales;

import java.util.List;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.couchbase.repository.ScanConsistency;
import org.springframework.data.repository.query.Param;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    // Derived query: uses Java property names; mapper translates to JSON field names.
    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    List<OrderDocument>
    findByCustomerIdAndStatusOrderByCreatedAtAsc(
        String customerId, String status);

    // Inline SQL++: JSON field names are customer_id, amount_vnd.
    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND customer_id = $1 AND status = $2 " +
           "AND amount_vnd >= $3 ORDER BY created_at ASC")
    List<OrderDocument> findAtLeastAmount(
        String customerId, String status, long minimumAmount);

    // Named parameters are an ALTERNATIVE to positional parameters.
    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND customer_id = $customer AND status = $state " +
           "ORDER BY created_at ASC")
    List<OrderDocument> findByNamedParameters(
        @Param("customer") String customerId,
        @Param("state") String status);
}
~~~

**Three distinct method groups:**

| Method | Primarily Executed via Spring Data As | Required Resources |
| --- | --- | --- |
| `save`, `findById`, `existsById`, `deleteById` | Key-based KV | KV service, collection |
| `findByCustomerIdAndStatusOrderByCreatedAtAsc` | Spring Data-generated SQL++ | Query/Index Services and index |
| `findAtLeastAmount`, `findByNamedParameters` | SQL++ from `@Query` | Query/Index Services, proper projection/type filter |

### 4.1. Why Does @Query Use Two SpEL Macros?

`#{#n1ql.selectEntity}` builds the SELECT/FROM clause so Spring Data can **reconstruct the full entity**, including required metadata like document ID and CAS. `#{#n1ql.filter}` appends the entity type filter based on type metadata.

Pattern:

~~~java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
       "AND customer_id = $1")
List<OrderDocument> findOneCustomer(String customerId);
~~~

Spring Data Couchbase documentation recommends these two SpEL macros for inline queries returning **full entities**. Writing raw `SELECT customer_id, amount_vnd FROM ...` while returning `OrderDocument` can omit ID/CAS/`_class` and cause materialization failures or broken subsequent updates.

Modern Spring Data Couchbase also offers `#{#n1ql.bucket}`, `#{#n1ql.scope}`, and `#{#n1ql.collection}` for dynamic metadata-driven queries; avoid hardcoding production keyspaces inside annotations that then fail against test buckets.

### 4.2. Positional vs Named Parameters

**Positional**:

~~~java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
       "AND customer_id = $1 AND status = $2")
List<OrderDocument> findPositional(String customerId, String status);
~~~

**Named**:

~~~java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
       "AND customer_id = $customer AND status = $state")
List<OrderDocument> findNamed(
    @Param("customer") String customerId,
    @Param("state") String status);
~~~

**Never mix `$1` and `$state` in the same inline query.** Both forms are supported by Spring Data, but mixing them can throw `IllegalArgumentException`. Values are bound as parameters; never concatenate user input directly into SQL++ strings.

### 4.3. How @ScanConsistency Solves Read-After-Write

Repository SQL++ typically defaults to `NOT_BOUNDED`: indexes may not yet reflect newly written mutations. `@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)` instructs Query Service to wait until indexes catch up to the request, at the cost of higher latency.

Why does the test use this annotation? Because the test asserts that **immediately after seeding**, SQL++ can read the data. Not every production query should use `REQUEST_PLUS`: choose based on your workload's consistency/latency requirements, and test production consistency modes when relevant.

## 5. Setting Up the Container, Named Collection, and Index

Example Spring Boot 3.x slice test:

~~~java
import org.junit.jupiter.api.TestInstance;
import org.junit.jupiter.api.BeforeAll;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.couchbase.DataCouchbaseTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;

import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.couchbase.CouchbaseService;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@DataCouchbaseTest(properties =
    "spring.data.couchbase.bucket-name=shop_it")
@Testcontainers
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class OrderRepositoryIT {

    @Container
    @ServiceConnection
    static final CouchbaseContainer COUCHBASE =
        new CouchbaseContainer(DockerImageName.parse(
            "couchbase/server:community-7.2.5"))
            .withEnabledServices(
                CouchbaseService.KV,
                CouchbaseService.QUERY,
                CouchbaseService.INDEX)
            .withBucket(new BucketDefinition("shop_it"));

    @Autowired com.couchbase.client.java.Cluster cluster;
    @Autowired OrderRepository orders;

    @BeforeAll
    void provisionKeyspace() {
        // Implement ensureScope/ensureCollection/createIndex/wait as in Section 6.
    }
}
~~~

`@ServiceConnection` supplies endpoints/credentials, but **does not create scopes, collections, or indexes**. If using `@DynamicPropertySource` instead, register `spring.couchbase.connection-string`, `username`, `password`, and `spring.data.couchbase.bucket-name` from the same container.

`@DataCouchbaseTest` also **does not launch Couchbase Server itself** or scan all services/controllers. For service + repository + HTTP tests, consider `@SpringBootTest`; for repository mapping/queries, the slice is usually ideal.

### 5.1. Resource Setup Sequence

~~~mermaid
flowchart TD
    A["JUnit starts CouchbaseContainer"] --> B["Spring connection details"]
    B --> C["Cluster/Bucket.waitUntilReady"]
    C --> D["ensureScope sales"]
    D --> E["ensureCollection orders"]
    E --> F["Create secondary index"]
    F --> G["watchIndexes ONLINE"]
    G --> H["Seed isolated Order documents"]
    H --> I["CRUD / derived / @Query assertions"]
    I --> J["Clean up owned keys"]
~~~


## 6. Provisioning Scope, Collection, and Secondary Index

Use the Couchbase Java SDK to create test resources in the **right bucket**.

~~~java
import java.time.Duration;
import java.util.List;

import com.couchbase.client.core.error.ScopeExistsException;
import com.couchbase.client.core.error.CollectionExistsException;
import com.couchbase.client.java.manager.collection.CollectionSpec;
import static com.couchbase.client.java.manager.query.CreateQueryIndexOptions.createQueryIndexOptions;
import static com.couchbase.client.java.manager.query.WatchQueryIndexesOptions.watchQueryIndexesOptions;

cluster.waitUntilReady(Duration.ofSeconds(60));
cluster.bucket("shop_it").waitUntilReady(Duration.ofSeconds(60));

var manager = cluster.bucket("shop_it").collections();

try {
    manager.createScope("sales");
} catch (ScopeExistsException alreadyExists) {
    // Idempotent setup: scope already exists.
}

try {
    manager.createCollection(CollectionSpec.create("orders", "sales"));
} catch (CollectionExistsException alreadyExists) {
    // Collection already exists.
}

var indexes = cluster.queryIndexes();
indexes.createIndex(
    "shop_it",
    "ix_orders_customer_status_created",
    List.of("customer_id", "status", "created_at"),
    createQueryIndexOptions()
        .scopeName("sales")
        .collectionName("orders")
        .ignoreIfExists(true)
);

indexes.watchIndexes(
    "shop_it",
    List.of("ix_orders_customer_status_created"),
    Duration.ofSeconds(90),
    watchQueryIndexesOptions()
        .scopeName("sales")
        .collectionName("orders")
);
~~~

This illustrates the cluster-level `QueryIndexManager` API in Couchbase Java SDK 3.x. Newer SDK versions may prefer `collection.queryIndexes()`; align with your project's dependency. `ignoreIfExists(true)` only allows re-running setup when an index with the **same name** already exists; it **does not verify the existing index has the same fields/condition**. For index schema/migration tests, verify metadata via `getAllIndexes`/`system:indexes` or `EXPLAIN`.

### 6.1. Which Query Does the Index Serve?

SQL++ equivalent of the derived method:

~~~sql
SELECT META(o).id AS documentKey,
       o.customer_id, o.status, o.amount_vnd, o.created_at
FROM `shop_it`.`sales`.`orders` AS o
WHERE o.customer_id = $customer
  AND o.status = $state
ORDER BY o.created_at ASC;
~~~

Candidate index:

~~~sql
CREATE INDEX ix_orders_customer_status_created
ON `shop_it`.`sales`.`orders`(
  customer_id,
  status,
  created_at
);
~~~

The first two fields match equality filters; `created_at` helps sort by timestamp. The custom `@Query` adds `amount_vnd >= $3`, so the optimizer may still fetch/filter after the index scan. **Correct results do not imply an optimal index**; when performance matters, use `EXPLAIN`, representative datasets, and query plan analysis.

Never create a blanket primary index just to make SQL++ tests “pass”. That hides missing secondary indexes that production migrations genuinely need.

### 6.2. Collection Readiness Differs from Index Readiness

`Cluster.waitUntilReady`/`Bucket.waitUntilReady` do not create scopes or indexes. Newly created collections can still experience manifest propagation delay. If SDK requests hit `CollectionNotFoundException` right after creation, retry **that specific transient error** using a deadline-bounded KV probe:

~~~java
import java.time.Duration;
import java.time.Instant;
import com.couchbase.client.core.error.CollectionNotFoundException;

var collection = cluster.bucket("shop_it")
    .scope("sales").collection("orders");

Instant deadline = Instant.now().plusSeconds(30);

while (true) {
    try {
        collection.exists("it::readiness::probe");
        break;
    } catch (CollectionNotFoundException notReady) {
        if (Instant.now().isAfter(deadline)) {
            throw new IllegalStateException(
                "sales.orders not usable in time", notReady);
        }
        try {
            Thread.sleep(200);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while waiting", ex);
        }
    }
}
~~~

`Thread.sleep(200)` here only spaces out **conditional probe attempts**, not a fixed sleep treating the system as ready. On permission failures, auth errors, wrong buckets, or disabled Query Service, **fail fast**.

### 6.3. Lifecycle and Isolation

- A `static @Container` is normally managed once per class by the JUnit extension.
- Indexes/scopes/collections can be shared within a class, but test methods need separate keys.
- Never call `deleteAll()` on a shared collection during parallel tests.
- Spring TestContext cache can retain a Spring `Cluster` pointing to a stopped container if multiple test classes misalign lifecycles; keep context/container lifecycles consistent.
- Use `@DirtiesContext` intentionally rather than applying it everywhere and slowing down every test.

## 7. Reproducible Fixtures: Stable Logical IDs, Unique Physical Keys

A small, crisp dataset is far more valuable than hundreds of uncontrolled documents.

| Logical ID | Customer | Status | amount_vnd | created_at |
| --- | --- | --- | ---: | --- |
| `draft-a` | u100 | DRAFT | 150000 | 2026-01-15T08:00:00Z |
| `draft-b` | u100 | DRAFT | 250000 | 2026-01-15T09:00:00Z |
| `confirmed-c` | u100 | CONFIRMED | 400000 | 2026-01-15T10:00:00Z |
| `other-d` | u200 | DRAFT | 100000 | 2026-01-15T11:00:00Z |

So customer queries do not bleed into one another, **fixture customer IDs should also carry a unique `runId`**, not just document keys.

~~~java
import java.util.List;
import java.util.UUID;

String runId = UUID.randomUUID().toString();
String prefix = "it::" + runId + "::order::";
String customerA = "customer::it::" + runId + "::u100";
String customerB = "customer::it::" + runId + "::u200";

List<OrderDocument> sample = List.of(
    new OrderDocument(prefix + "draft-a", customerA, "DRAFT",
        150000, "2026-01-15T08:00:00Z"),
    new OrderDocument(prefix + "draft-b", customerA, "DRAFT",
        250000, "2026-01-15T09:00:00Z"),
    new OrderDocument(prefix + "confirmed-c", customerA, "CONFIRMED",
        400000, "2026-01-15T10:00:00Z"),
    new OrderDocument(prefix + "other-d", customerB, "DRAFT",
        100000, "2026-01-15T11:00:00Z")
);
~~~

**Reproducible means expected values stay deterministic**, while namespaces vary to guarantee isolation. Tests using `Instant.now()`, random statuses, or random amounts without recording a seed easily turn flaky.

### 7.1. Seed via Repository or SDK?

| Testing Goal | Suitable Seeding |
| --- | --- |
| Derived queries over app-written data | Repository `save`, ensuring proper type metadata |
| JSON body mapping contract | Spring Data `save` then SDK reads raw JSON |
| Legacy data reader compatibility | SDK `insert` raw JSON then Spring Data `findById` |
| Duplicate key semantics | SDK `insert` and assert `DocumentExistsException` |
| CAS conflict | Save then load two snapshots from real repository |
| TTL | SDK mutation with expiry or entity TTL |
| Pure SQL++ independent of entity type | SDK raw JSON and parameterized query |

**Do not assume every raw SDK document lacking `_class` will appear in Spring Data derived queries.** The framework may append a type predicate to distinguish entities, whereas raw SQL++ filters only on JSON fields.

### 7.2. Fixtures Must Own the Keys They Create

In real tests, register keys **before saving** so cleanup runs even when the server succeeds and the client times out before receiving the response:

~~~java
List<String> ownedKeys = new ArrayList<>();

try {
    for (OrderDocument order : sample) {
        ownedKeys.add(order.getId());
        orders.save(order);
    }

    // ... assertions ...
} finally {
    for (String key : ownedKeys) {
        if (orders.existsById(key)) {
            orders.deleteById(key);
        }
    }
}
~~~

This snippet is a simple pattern; where network errors can happen during cleanup, preserve the primary test failure and report cleanup errors separately instead of masking results. In reactive tests, subscribe to the cleanup publisher. Never wipe the entire collection just to clean up a few keys.

## 8. Testing CREATE: Save Then Verify KV and Raw JSON

~~~java
@Test
void createsOrderWithCorrectKeyAndJson() {
    String key = "it::" + UUID.randomUUID() + "::order::create";

    try {
        OrderDocument created = orders.save(
            new OrderDocument(
                key, "customer::u100", "DRAFT",
                150000L, "2026-01-15T08:00:00Z"));

        assertEquals(key, created.getId());
        assertTrue(orders.existsById(key));

        OrderDocument loaded = orders.findById(key).orElseThrow();
        assertEquals("customer::u100", loaded.getCustomerId());
        assertEquals(150000L, loaded.getAmountVnd());

        var raw = cluster.bucket("shop_it")
            .scope("sales")
            .collection("orders")
            .get(key);

        assertEquals("customer::u100",
            raw.contentAsObject().getString("customer_id"));
        assertEquals(150000L,
            raw.contentAsObject().getLong("amount_vnd"));
        assertFalse(raw.contentAsObject().containsKey("id"));
        assertNotEquals(0L, raw.cas());
    } finally {
        if (orders.existsById(key)) orders.deleteById(key);
    }
}
~~~

This test verifies **two independent read paths**: the repository reading back into a Java object and the SDK reading the raw JSON body. If `@Field("amount_vnd")` were mistyped as `@Field("amount_vd")`, a repository round-trip could still PASS; the raw JSON assertion catches it.

### 8.1. @Id Is Not body.id

Couchbase identifies a document by its **key in the collection**, for example:

~~~text
shop_it.sales.orders / it::<runId>::order::create
~~~

Do not add `"id":key` to fixture JSON automatically just because the Java entity has `@Id`. If a custom converter intentionally writes `id` into the body, adjust tests to match that contract; never assume `@Id` defaults to a JSON property.

### 8.2. @Version Uses CAS Metadata

`@Version` in Spring Data Couchbase represents the CAS token. Verify:

- After saving/loading, the entity has CAS populated when configured appropriately.
- SDK `GetResult.cas()` is non-zero.
- When a mutation occurs, the new CAS differs from the old CAS.
- **Never assert CAS increments by 1**: CAS is an opaque token, not a sequential counter.

## 9. Testing READ: Existing and Missing Keys

~~~java
@Test
void readsExistingAndMissingKeys() {
    String id = "it::" + UUID.randomUUID() + "::order::read";
    String missing = "it::" + UUID.randomUUID() + "::order::absent";

    try {
        orders.save(new OrderDocument(id, "customer::u100", "DRAFT",
            50000L, "2026-01-15T08:00:00Z"));

        assertTrue(orders.findById(id).isPresent());
        assertTrue(orders.findById(missing).isEmpty());

        assertTrue(orders.existsById(id));
        assertFalse(orders.existsById(missing));
    } finally {
        if (orders.existsById(id)) orders.deleteById(id);
    }
}
~~~

**Never pass `null` to `findById` expecting `Optional.empty()`.** Spring Data repositories may reject null IDs via argument validation; that is a different contract. Test missing keys with a **valid non-existent ID string**.

### 9.1. Same Key in Different Collections Must Not Bleed Across

If the same `id` exists in `_default._default` and `sales.orders`, a repository annotated with `@Scope("sales")`/`@Collection("orders")` must read only `sales.orders`.

Verify by inserting different JSON into both collections via the SDK and reading via the repository. This catches keyspace mapping bugs that mocked `findById` calls miss.

## 10. Testing UPDATE and Optimistic Locking

When an entity has `@Version`:

~~~java
@Test
void updatesOneDocumentAndKeepsCasInvariant() {
    String key = "it::" + UUID.randomUUID() + "::order::update";

    try {
        orders.save(new OrderDocument(key, "customer::u100", "DRAFT",
            100000L, "2026-01-15T08:00:00Z"));

        OrderDocument first = orders.findById(key).orElseThrow();
        Long previousCas = first.getCas();

        first.changeAmount(130000L);
        orders.save(first);

        OrderDocument after = orders.findById(key).orElseThrow();
        assertEquals(130000L, after.getAmountVnd());
        assertNotEquals(previousCas, after.getCas());
    } finally {
        if (orders.existsById(key)) orders.deleteById(key);
    }
}
~~~

This proves the update took effect on the server and metadata changed. Never rely on the stale in-memory Java object to conclude state was persisted.

### 10.1. Two Writers Must Start from Two Snapshots

~~~java
@Test
void rejectsStaleWriterInsteadOfLosingUpdate() {
    String id = "it::" + UUID.randomUUID() + "::order::cas";

    try {
        orders.save(new OrderDocument(id, "customer::u100", "DRAFT",
            100000L, "2026-01-15T08:00:00Z"));

        OrderDocument writerA = orders.findById(id).orElseThrow();
        OrderDocument writerB = orders.findById(id).orElseThrow();

        writerA.changeAmount(120000L);
        orders.save(writerA);

        writerB.confirm();

        assertThrows(
            org.springframework.dao.OptimisticLockingFailureException.class,
            () -> orders.save(writerB));

        OrderDocument stored = orders.findById(id).orElseThrow();
        assertEquals(120000L, stored.getAmountVnd());
        assertEquals("DRAFT", stored.getStatus());
    } finally {
        if (orders.existsById(id)) orders.deleteById(id);
    }
}
~~~

Because both writers initially share the same CAS, writer B cannot overwrite writer A's change. A test that merely mocks `save` to throw `OptimisticLockingFailureException` proves **service exception handling**, not that real CAS conflict detection works.

### 10.2. Proper Retry on Conflict

Wrong:

~~~java
for (int retry = 0; retry < 3; retry++) {
    repository.save(staleOrder); // Still carries stale CAS!
}
~~~

Right in principle:

1. Catch the retryable CAS/optimistic locking error.
2. Re-read the latest Order.
3. Re-validate domain state/invariants.
4. Recompute the update on the fresh snapshot—never reuse the stale object.
5. Re-save with an appropriate retry budget, backoff, and idempotency.

This is a business policy suitable for unit testing with mocks, while **CAS detection** needs at least one integration test on real Couchbase.

## 11. Testing DELETE: Delete the Target Key and Verify Absence

~~~java
@Test
void deletesByIdAndDoesNotTouchOtherOrders() {
    String idA = "it::" + UUID.randomUUID() + "::order::delete-a";
    String idB = "it::" + UUID.randomUUID() + "::order::keep-b";

    try {
        orders.save(new OrderDocument(idA, "customer::u100", "DRAFT",
            100000L, "2026-01-15T08:00:00Z"));
        orders.save(new OrderDocument(idB, "customer::u100", "DRAFT",
            200000L, "2026-01-15T09:00:00Z"));

        orders.deleteById(idA);

        assertFalse(orders.existsById(idA));
        assertTrue(orders.findById(idA).isEmpty());

        assertTrue(orders.existsById(idB));
        assertEquals(200000L,
            orders.findById(idB).orElseThrow().getAmountVnd());
    } finally {
        if (orders.existsById(idA)) orders.deleteById(idA);
        if (orders.existsById(idB)) orders.deleteById(idB);
    }
}
~~~

**Never call `deleteAll()` for cleanup in a shared collection.** Depending on implementation, `deleteAll` can run SQL++/scans and wipe other tests' documents, causing non-reproducible failures. Restrict cleanup strictly to test-owned keys.

### 11.1. Conditional Delete with CAS and Concurrent Deletes

When the application needs conditional deletes that never lose recent updates, verify the specific repository/SDK method uses CAS:

- Key-based `deleteById` and entity-based `delete(entity)` can differ in concurrency semantics; verify for your Spring Data version.
- SDK `remove` with `RemoveOptions.cas(expectedCas)` lets you test conditional deletion directly.

## 12. Testing Derived Queries Against Real Datasets

Spring Data Couchbase can derive SQL++ from a method name:

~~~java
@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
List<OrderDocument> findByCustomerIdAndStatusOrderByCreatedAtAsc(
    String customerId, String status);
~~~

Java property names are `customerId` and `createdAt`, while the JSON body stores `customer_id` and `created_at`. Tests must verify **Spring Data Query Creator honors `@Field` mappings**.

### 12.1. Full Test: Right Filter, Right Order, No Customer Bleed

~~~java
@Test
void derivedQueryFiltersCustomerStatusAndOrdersByTime() {
    String runId = UUID.randomUUID().toString();
    String prefix = "it::" + runId + "::order::";
    String customerA = "customer::it::" + runId + "::u100";
    String customerB = "customer::it::" + runId + "::u200";

    List<OrderDocument> docs = List.of(
        new OrderDocument(prefix + "draft-a", customerA, "DRAFT",
            150000, "2026-01-15T08:00:00Z"),
        new OrderDocument(prefix + "draft-b", customerA, "DRAFT",
            250000, "2026-01-15T09:00:00Z"),
        new OrderDocument(prefix + "confirmed-c", customerA, "CONFIRMED",
            400000, "2026-01-15T10:00:00Z"),
        new OrderDocument(prefix + "other-d", customerB, "DRAFT",
            100000, "2026-01-15T11:00:00Z")
    );

    try {
        docs.forEach(orders::save);

        List<OrderDocument> found =
            orders.findByCustomerIdAndStatusOrderByCreatedAtAsc(
                customerA, "DRAFT");

        assertEquals(
            List.of(prefix + "draft-a", prefix + "draft-b"),
            found.stream().map(OrderDocument::getId).toList());

        assertTrue(
            orders.findByCustomerIdAndStatusOrderByCreatedAtAsc(
                customerB, "CONFIRMED").isEmpty()
        );
    } finally {
        for (OrderDocument doc : docs) {
            if (orders.existsById(doc.getId())) {
                orders.deleteById(doc.getId());
            }
        }
    }
}
~~~

**Evidence provided by this test:**

- Query Service executes the method-derived query.
- Mapping `customerId` → `customer_id` works.
- Mapping `createdAt` → `created_at` works for sorting.
- The `status` filter excludes CONFIRMED Orders.
- No documents belonging to `customerB` leak in.
- `@ScanConsistency(REQUEST_PLUS)` keeps queries stable immediately after seeding.

**Optimal index usage cannot be concluded merely from correct results.** Check `EXPLAIN`, index metadata, and representative datasets to evaluate query execution plans.

### 12.2. Boundary Cases to Cover

| Scenario | Fixture | Expectation |
| --- | --- | --- |
| Customer with no Orders | Valid unseeded ID | Returns empty list |
| Unknown status | `"ARCHIVED_UNKNOWN"` | Returns no unintended records |
| Two Orders sharing timestamp | Duplicate `created_at` | Do not assume deterministic relative order without a tie-breaker |
| Zero amount field | `amount_vnd:0` | Not excluded as falsy |
| Missing JSON field | Raw document lacking `customer_id` | Does not match equality predicate |
| JSON null | `customer_id:null` | Distinct from MISSING if business rules differentiate them |
| Wrong type | `amount_vnd:"150000"` | Converter/query verified per wrong-type policy |
| Different type hint | Raw JSON with another `_class` | Repository query filters by entity type |
| Key in another collection | Same ID in default collection | Named-collection repository does not read it |

Not everything needs to live in one huge method; use `@Nested` classes and fixture factories, keeping each assertion tied to a clear contract.

## 13. Testing @Query Positional Parameters Against a Real Server

Custom query:

~~~java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
       "AND customer_id = $1 AND status = $2 " +
       "AND amount_vnd >= $3 ORDER BY created_at ASC")
List<OrderDocument> findAtLeastAmount(
    String customerId, String status, long minimumAmount);
~~~

Parameters `$1`, `$2`, `$3` bind **by method parameter order**. SQL++ must reference **JSON field names**, not `customerId`/`amountVnd` when the body lacks those names.

~~~java
@Test
void inlineQueryBindsAllPositionalParameters() {
    String runId = UUID.randomUUID().toString();
    String prefix = "it::" + runId + "::order::";
    String customerA = "customer::it::" + runId + "::a";

    List<OrderDocument> docs = List.of(
        new OrderDocument(prefix + "low", customerA, "DRAFT",
            150000, "2026-01-15T08:00:00Z"),
        new OrderDocument(prefix + "high", customerA, "DRAFT",
            250000, "2026-01-15T09:00:00Z"),
        new OrderDocument(prefix + "confirmed", customerA, "CONFIRMED",
            300000, "2026-01-15T10:00:00Z")
    );

    try {
        docs.forEach(orders::save);

        var matches = orders.findAtLeastAmount(
            customerA, "DRAFT", 200000L);

        assertEquals(1, matches.size());
        assertEquals(prefix + "high", matches.get(0).getId());
        assertEquals(250000L, matches.get(0).getAmountVnd());
    } finally {
        for (var doc : docs) {
            if (orders.existsById(doc.getId())) {
                orders.deleteById(doc.getId());
            }
        }
    }
}
~~~

This verifies:

- Customer, status, and amount parameters bind in the right positions.
- The query uses `>=` without dropping boundary matches.
- SpEL `selectEntity/filter` returns full entities with document keys.
- The query returns a single match in the test's isolated dataset.

### 13.1. Boundary-Equality Threshold Test

Add another test using `minimumAmount=150000` with an Order having exact amount `150000` to verify **greater than or equal** rather than strictly greater:

~~~java
var matches = orders.findAtLeastAmount(customerA, "DRAFT", 150000L);
assertEquals(2, matches.size());
~~~

Do not test only thresholds higher than every amount expecting an empty list; a query referencing a misspelled field can also return empty, hiding the bug.

### 13.2. SQL Injection and Query Parameters

Never concatenate user input into SQL++ strings:

~~~java
// Do not do this: user input can break syntax or inject SQL++.
String sql = "SELECT ... WHERE customer_id = '" + userInput + "'";
~~~

Use positional/named binding in `@Query` or SDK `QueryOptions.parameters`. When testing a customer ID containing `'`, `"`, or spaces, parameterized queries **must still execute safely** without altering query syntax. Query builders should only interpolate **identifiers from a fixed whitelist** when dynamic keyspaces or fields are unavoidable.

## 14. Testing @Query Named Parameters and @Param

Second custom method:

~~~java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
       "AND customer_id = $customer AND status = $state " +
       "ORDER BY created_at ASC")
List<OrderDocument> findByNamedParameters(
    @Param("customer") String customerId,
    @Param("state") String status);
~~~

Use `@Param` so queries do not depend on compiler flags preserving Java parameter names. Verify parity:

~~~java
var fromPositional =
    orders.findAtLeastAmount(customerA, "DRAFT", 0L);

var fromNamed =
    orders.findByNamedParameters(customerA, "DRAFT");

assertEquals(
    fromPositional.stream().map(OrderDocument::getId).toList(),
    fromNamed.stream().map(OrderDocument::getId).toList()
);
~~~

This expectation holds only when fixture data contains no negative amounts (already rejected by the entity) and both queries sort by `created_at`. With tied timestamps, include a tie-breaker or compare a `Set` of keys instead of list ordering.

**Never mix named `$customer` with positional `$2` in one inline query.** Spring Data Couchbase documents them as separate styles and does not support mixing both in the same query.

## 15. Queries Returning Full Entities vs Projections

A common mistake:

~~~java
// Missing ID/CAS/type metadata needed to construct a full entity.
@Query("SELECT customer_id, amount_vnd " +
       "FROM `shop_it`.`sales`.`orders` WHERE status = $1")
List<OrderDocument> findBrokenProjection(String status);
~~~

This selects a few JSON fields without supplying the metadata Spring Data needs to materialize the entity. Results can behave unexpectedly or fail when materializing or saving back.

### 15.1. Proper Approach When Returning OrderDocument

~~~java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
       "AND status = $1")
List<OrderDocument> findByStatusCustom(String status);
~~~

`selectEntity`/`filter` macros are provided by Spring Data to preserve metadata and entity types. When an app uses named scopes/collections, avoid hardcoding a production bucket inside `@Query`, otherwise tests on `shop_it` and production on `shop` target different keyspaces.

### 15.2. When to Use Dedicated Projections?

If an API needs only a few fields, use an **interface/DTO projection** matching the mapping features of your Spring Data version, or execute an SDK query and map rows into an explicit DTO. Never return `OrderDocument` from SQL++ selecting only `amount_vnd` and expect Spring to guess ID/CAS.

Additional projection tests to include:

- Projection populates exact field names and types.
- Missing/null fields are handled properly.
- Projections carry no assumption of holding “the entity's CAS” when metadata was not selected.
- Incomplete entity projections are never used to overwrite entire documents.

## 16. Comparing Repository Queries Against Independent SDK SQL++

When isolating whether a bug lies in SQL++ or Spring Data mapping, run an independent SDK query **on the exact same keyspace and dataset**:

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryScanConsistency;

var result = cluster.query(
    """
    SELECT META(o).id AS docKey,
           o.customer_id AS customerId,
           o.status AS status,
           o.amount_vnd AS amountVnd
    FROM `shop_it`.`sales`.`orders` AS o
    WHERE o.customer_id = $customer
      AND o.status = $state
    ORDER BY o.created_at ASC, META(o).id ASC
    """,
    queryOptions()
        .parameters(JsonObject.create()
            .put("customer", customerA)
            .put("state", "DRAFT"))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
);

List<JsonObject> sdkRows = result.rowsAsObject();
~~~

If the SDK query sees documents that the repository derived query misses, inspect:

1. `_class`/type aliases and `#{#n1ql.filter}`.
2. `@Field` mappings and derived method property names.
3. Repository `@Scope`/`@Collection` vs the SDK path.
4. Whether both queries use the same scan consistency.
5. Whether projection/ID/CAS metadata is complete.
6. Whether indexes/syntax/Query Service are ready.

**Do not rush to blame the repository** when data was seeded by the raw SDK without type hints; Spring Data queries can intentionally filter out documents lacking the right entity type.

### 16.1. EXPLAIN Verifies the Access Path, Not Just Output

~~~sql
EXPLAIN
SELECT META(o).id, o.status
FROM `shop_it`.`sales`.`orders` AS o
WHERE o.customer_id = "customer::u100"
  AND o.status = "DRAFT";
~~~

Inspect the plan to confirm the query can leverage `ix_orders_customer_status_created` or the intended index. If the optimizer chooses another index due to statistics or tiny datasets, tests should validate **index availability and reasonable SLOs** rather than hardcoding the entire plan JSON of a single Couchbase Server version.

## 17. Consistency and Common Sources of Flakiness

### 17.1. A Successful KV Write Does Not Mean the Secondary Index Reflects It Yet

Flow:

~~~text
T0: repository.save(order)  -> KV write succeeds
T1: repository.findById(id) -> KV sees document
T2: repository.findByCustomerId(...) -> SQL++ index may lag behind
~~~

`QueryScanConsistency.NOT_BOUNDED` can return the latest available index state, whereas `REQUEST_PLUS` waits for the index to catch up to the request timestamp. Spring Data repositories offer `@ScanConsistency`; the SDK offers:

~~~java
queryOptions()
    .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
~~~

**Never use `Thread.sleep(2000)` as a readiness criterion.** When testing read-after-write, declare consistency explicitly. When testing production tolerance for eventual consistency, write assertions around that contract instead of forcing instant query visibility everywhere.

### 17.2. Missing Indexes vs Unready Indexes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `findById` PASSES, `findByCustomerId` FAILS | Missing Query/Index or secondary index | Enable services / create index |
| `No index available` | No usable index exists | Create index matching WHERE and type filters |
| DDL finished, query still errors | Index is still building | `watchIndexes` ONLINE with timeout |
| Query misses newly saved documents | Scan consistency | `@ScanConsistency(REQUEST_PLUS)` where needed |
| Query returns too many documents | Fixture lacks customer/status isolation | Use `runId` in keys and customer IDs |
| Fails only in CI | Docker resources, Index Service startup | Log service states, allocate RAM/CPU |
| Query reads wrong fields | Wrong `@Field` or SQL++ field name | Inspect SDK raw JSON and `EXPLAIN` |
| Query misses ID/CAS | Broken full-entity projection | Use `#{#n1ql.selectEntity}` |

### 17.3. MISSING, NULL, Zero, and Type Mismatches

Couchbase distinguishes:

~~~json
{}
~~~

~~~json
{"amount_vnd": null}
~~~

~~~json
{"amount_vnd": 0}
~~~

`amount_vnd IS MISSING`, `IS NULL`, and `IS VALUED` evaluate differently. A Java primitive `long` can drop the distinction between NULL and MISSING during domain materialization or throw an exception depending on converter rules.

For repository query tests, seed **both valid-typed and wrong-typed** fixtures and assert the intended behavior. When testing SQL++ semantics directly, run parameterized SDK queries over raw JSON and keep data errors separate from mapping errors. Never treat `IS NOT NULL` as always excluding `MISSING`; consider `IS VALUED` when both absent and null values must be excluded.

## 18. Pagination, Sorting, and Total Counts Need Dedicated Tests

For large datasets, a repository can support:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

Page<OrderDocument> findByCustomerId(
    String customerId, Pageable pageable);
~~~

Tests can run:

~~~java
PageRequest page0 = PageRequest.of(
    0, 2, Sort.by("createdAt").ascending());

Page<OrderDocument> firstPage =
    orders.findByCustomerId(customerA, page0);
~~~

Import `PageRequest` and `Sort` from Spring Data Commons. For `Page<T>`, the framework may run an extra **count query**—which must also be tested against a real Server with a suitable index.

### 18.1. Pagination Tests Must Check More Than Size

Verify:

- Page 0 and page 1 share no duplicate keys.
- Results filter strictly to the target customer.
- Sorting on `createdAt` maps to `created_at`.
- Total elements and total pages reflect the isolated dataset.
- No documents shift between pages due to concurrent test mutations.
- With duplicate timestamps, sorting includes a **stable tie-breaker** (e.g., document key via custom SQL++/SDK query) when using offset pagination.

**Never add `ORDER BY`/`LIMIT`/`OFFSET` manually to an inline `@Query` alongside Spring Data `Pageable` if your framework version also appends those clauses.** That can produce malformed SQL++; designate one mechanism to own paging/sorting and test it explicitly.

### 18.2. Seed Duplicate Timestamps to Catch Unstable Pagination

If two Orders share the same `created_at`, `ORDER BY created_at` alone leaves their relative order indeterminate. Real pagination tests should include tied timestamps and verify a tie-breaker like `META(o).id` when stable ordering is required.


## 19. Testing Errors, Boundary Data, and Compatibility

Do not test only the “happy path” with valid Orders. The persistence layer must be tested when data violates contracts.

### 19.1. Negative Test Matrix

| Case | Setup | Behavior to Verify |
| --- | --- | --- |
| Missing key | `findById` with valid non-existent ID | `Optional.empty`, no unexpected exception |
| Duplicate key | Two SDK `insert` calls with same key | `DocumentExistsException` |
| Null ID | `findById(null)` | Validation per active Spring Data contract |
| Negative amount | Constructor/Service creates negative Order | Domain validation, persistence never called |
| Wrong JSON field name | Spring Data writer uses wrong `@Field` | Caught by SDK raw JSON test |
| Wrong JSON type | SDK inserts `amount_vnd:"150000"` | Mapper fails/converts per project policy |
| Missing field | SDK inserts body lacking `amount_vnd` | Does not corrupt business logic on legacy reads |
| JSON null | SDK inserts `amount_vnd:null` | Distinct from missing where domain requires |
| New enum/status | `status:"REFUNDED_V9"` | Reader handles or fails intentionally |
| Different entity type | Mismatched `_class` | Query filter excludes wrong subtypes |
| SQL++ without index | Drop/omit index in isolated environment | Fails clearly on missing index, not mistaken for business error |
| Stale CAS | Two snapshots sharing version | Optimistic locking rejects stale write, latest state preserved |
| Query missing metadata | Raw SELECT of a few fields mapped to entity | Test catches incompatible projection |
| Timeout/connection loss | Fault injection in dedicated suite | Classifies retryable vs ambiguous mutation results |

**Never use `assertThrows(Exception.class, ...)` indiscriminately.** A negative test can PASS because the cluster never started rather than because validation worked. Assert the exact exception type, message/cause where appropriate, and **final state**.

### 19.2. Duplicates via SDK and the insert/upsert Boundary

~~~java
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.json.JsonObject;

var collection = cluster.bucket("shop_it")
    .scope("sales").collection("orders");

String key = "it::" + UUID.randomUUID() + "::order::duplicate";

try {
    collection.insert(key,
        JsonObject.create().put("status", "DRAFT"));

    assertThrows(DocumentExistsException.class,
        () -> collection.insert(key,
            JsonObject.create().put("status", "CONFIRMED")));

    assertEquals("DRAFT",
        collection.get(key).contentAsObject().getString("status"));
} finally {
    if (collection.exists(key).exists()) {
        collection.remove(key);
    }
}
~~~

`insert` differs from `upsert`: `insert` creates only, whereas `upsert` overwrites existing documents. **Do not assume repository `save` behaves like insert-only**, especially with populated IDs/CAS. This test proves real Couchbase Server collision handling.

### 19.3. Legacy Raw JSON Must Be Tested in Both Directions

Two independent directions:

1. Spring Data `save` → SDK `get(contentAsObject)`: verifies JSON field names, keys, and CAS.
2. SDK `insert` legacy JSON → Spring Data `findById`: verifies the reader handles data written outside the framework.

If you only test direction 1 and read back with Spring Data, writer and reader can share the same broken `@Field` and hide the bug. If you only test direction 2, you never verify Spring Data's writer produces JSON compatible with external consumers.

When subtypes/`@TypeAlias` are involved, legacy fixtures may require valid `_class`/aliases or explicit assertions for missing type metadata. Schema migration tests should document expected handling of MISSING, NULL, zero, and defaults.

## 20. Reactive Repositories: Publishers Must Be Subscribed

When the app uses reactive Spring Data Couchbase:

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {

    Flux<OrderDocument> findByCustomerIdAndStatus(
        String customerId, String status);
}
~~~

`Mono`/`Flux` typically perform no I/O until subscribed. Use Reactor `StepVerifier`:

~~~java
import reactor.test.StepVerifier;

String key = "it::" + UUID.randomUUID() + "::order::rx";

StepVerifier.create(
    reactiveOrders.save(new OrderDocument(
        key, "customer::u100", "DRAFT",
        200000L, "2026-01-15T08:00:00Z"))
        .flatMap(saved ->
            reactiveOrders.findById(saved.getId()))
)
    .assertNext(actual -> {
        assertEquals(key, actual.getId());
        assertEquals(200000L, actual.getAmountVnd());
    })
    .verifyComplete();

StepVerifier.create(reactiveOrders.deleteById(key))
    .verifyComplete();
~~~

**Additional checks:**

- `StepVerifier` verifies item counts, values, terminal signals, and expected errors.
- When testing reactive derived queries, ensure Query/Index Services and consistency are configured; never assume a query `Flux` sees fresh mutations immediately.
- Reactive cleanup must be subscribed; discarding the delete publisher risks leaking fixtures.
- `StepVerifier.withVirtualTime` does not fast-forward server TTL or index build progress.
- For reactive CAS conflicts, load two independent snapshots and assert `onError` from the real operation; never swallow errors via `onErrorResume`.

### 20.1. Never Call block() Inside Production Reactive Pipelines

Tests may use `StepVerifier` or a bounded blocking step for setup/cleanup, but never put `block()` inside application code running on event loops. Tests should reflect the real reactive path rather than converting everything to blocking and assuming backpressure/cancellation work.

## 21. Transactions, TTL, and Sub-Documents Cannot Be Inferred from CRUD

A passing CRUD test suite does not automatically guarantee other module features work.

| Capability | Why Dedicated Tests Are Required |
| --- | --- |
| **TTL** | Expiry is server metadata, not just a JSON field |
| **Sub-document** | `mutateIn` involves JSON paths and document-level atomicity |
| **Durability** | Depends on topology/replicas/quorum, not inferable from single-node |
| **Transactions** | Multi-document commit/abort differs from sequential saves |
| **Reactive** | Publishers/cancellation/error signals have distinct semantics |
| **Optimistic locking** | Needs real CAS, not sequential `save` calls |
| **SQL++ indexes** | Read-after-write and execution plans differ from KV |

SDK TTL test example:

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;
import java.time.Duration;

String key = "it::" + UUID.randomUUID() + "::temporary";

collection.insert(key,
    JsonObject.create().put("kind", "ttl-test"),
    insertOptions().expiry(Duration.ofSeconds(4))
);
~~~

Then poll with a deadline (or Awaitility) until `collection.exists(key).exists()` becomes false. **Never use `Clock.fixed` in place of server time**, and never expect millisecond-exact expiration.

Multi-document transactions require **real transaction API/configuration** and deterministic fault injection; never assume `@Transactional` on a test auto-rolls back Couchbase mutations like JPA.

## 22. Organizing Test Classes and CI for Fast Feedback

Suggested test classes:

| Suite | Resources | What It Proves |
| --- | --- | --- |
| `OrderPolicyTest` | Plain JUnit | Validation, state machine |
| `OrderCrudIT` | KV + converter | Create/read/update/delete work |
| `OrderMappingIT` | KV + SDK raw JSON | `@Field`, `@Id`, CAS metadata, legacy |
| `OrderDerivedQueryIT` | KV/Query/Index | Filters/sorts/empty results |
| `OrderAnnotatedQueryIT` | KV/Query/Index | `@Query` SpEL + positional/named bindings |
| `OrderCasIT` | KV | Stale writer rejected |
| `OrderPaginationIT` | Query/Index + isolated dataset | Pages, counts, deterministic order |
| `OrderReactiveIT` | Reactive repository | Subscriptions, terminal signals, cleanup |
| `OrderTtlIT` | KV + expiry | Server TTL with polling |
| `OrderPerformanceIT` | Representative environment | Index plans, p95/p99, hot keys |

### 22.1. CI Principles

- The container runtime must work; without Docker, integration tests **did not run** and must not report PASS.
- Pin images/versions across SDK/Spring Boot/Testcontainers for stable regression results.
- Enable Query/Index Services whenever derived/`@Query` methods are tested.
- Provision resources via fixtures with appropriate permissions, waiting for indexes ONLINE via `watchIndexes`.
- Never use production buckets or credentials.
- Namespace seeded keys and customer IDs by `runId` so parallel runs never collide.
- Clean up by owned keys; never call `deleteAll()` on shared collections.
- Enforce finite timeouts for container startup, cluster/bucket readiness, index builds, and individual queries.
- Log keyspace names, index states, and exception types; **never log secrets or raw customer PII**.
- When upgrading SDK/Server, re-run contract tests against legacy JSON and generated queries.
- Never use a single-node Couchbase container as proof of multi-node failover/quorum durability.

### 22.2. Diagnosing Flaky Tests Before Increasing Timeouts

| Symptom | What to Check |
| --- | --- |
| `@DataCouchbaseTest` loads, repository query fails | Are indexes and Query Service ready? |
| `findById` PASSES, `findBy...` FAILS | SQL++ index / type mapping / consistency |
| Query misses newly saved data | `@ScanConsistency`/`REQUEST_PLUS` |
| Passes alone, FAILS in suite | ID/customer collision or missing cleanup |
| Second test class fails after first | Spring context cache vs stopped container |
| CAS test does not fail | Two independent snapshots? `@Version` configured? |
| Wrong count | Query counting documents outside namespace |
| Sorting varies | Missing `ORDER BY` or tie-breaker |
| `@Query` returns entity without ID/CAS | Missing `selectEntity` or metadata projection |
| Named-param query errors | Mismatched `@Param`/placeholder or mixed styles |
| `@Query` differs from derived query | Field name, type filter, keyspace, scan consistency |
| Raw SDK sees document, repository misses it | `_class`/type alias or `@Scope/@Collection` |

## 23. Comprehensive Practice Exercise: ProductRepository in Catalog

**Context:** a project stores Products in `shop_it.catalog.products`.

~~~json
{
  "display_name": "Coffee Beans 250 g",
  "category": "COFFEE",
  "price_vnd": 150000,
  "active": true,
  "created_at": "2026-01-15T08:00:00Z"
}
~~~

Entity:

- `@Document`, `@Scope("catalog")`, `@Collection("products")`.
- `@Id String id`, `@Version Long cas`.
- `@Field("display_name") String displayName`.
- `@Field String category`, `@Field("price_vnd") long priceVnd`, `@Field boolean active`.
- Timestamps stored/mapped per application policy.

### 23.1. Requirements

1. Start `CouchbaseContainer` with `shop_it` and KV/Query/Index Services.
2. Create `catalog.products` and a secondary index covering `category, active, price_vnd`.
3. Write CRUD integration tests, verifying `display_name` with SDK raw JSON.
4. Define derived query `findByCategoryAndActiveOrderByPriceVndAsc`, seed an isolated dataset, and assert ordering.
5. Write a `@Query` using `selectEntity/filter` and parameter binding to filter `price_vnd >= $1`.
6. Choose `@ScanConsistency(REQUEST_PLUS)` or an equivalent strategy for read-after-write.
7. Test non-existent Product, duplicate key, zero price, and JSON `price_vnd:null`.
8. Test two writers updating the same Product from a stale CAS.
9. Test pagination with two Products sharing the same price and design a tie-breaker.
10. Clean up only test-owned keys; never call `deleteAll`.

### 23.2. Reference Dataset

| Logical ID | category | active | price_vnd | created_at |
| --- | --- | :---: | ---: | --- |
| `coffee-a` | COFFEE | true | 150000 | 08:00 |
| `coffee-b` | COFFEE | true | 200000 | 09:00 |
| `coffee-c` | COFFEE | false | 250000 | 10:00 |
| `tea-d` | TEA | true | 100000 | 11:00 |

Expected results:

- Derived query `COFFEE + true`: `coffee-a` then `coffee-b`.
- Custom query `COFFEE + true + price>=180000`: only `coffee-b`.
- `TEA + true`: one Product; `COFFEE + false`: `coffee-c`.
- When updating Product `coffee-a` from two stale snapshots, the second writer must conflict without overwriting the first writer.

### 23.3. Suggested Repository Skeleton

~~~java
public interface ProductRepository
        extends CouchbaseRepository<Product, String> {

    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    List<Product> findByCategoryAndActiveOrderByPriceVndAsc(
        String category, boolean active);

    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND category = $1 AND active = $2 " +
           "AND price_vnd >= $3 ORDER BY price_vnd ASC")
    List<Product> findAvailableAbovePrice(
        String category, boolean active, long minimumPrice);
}
~~~

Note when comparing `findAvailableAbovePrice` with the derived query: both share the **same category/active params**, and tests must seed matching type hints and field names. If a query has syntax errors, never weaken assertions to “returns empty list” to pass.

### 23.4. Self-Check Questions

1. **Why can key-based CRUD pass while derived queries fail?** Because KV does not need secondary indexes like SQL++.
2. **Do Mockito repository tests prove `@Query` executes properly?** No.
3. **What else besides round-trip should verify `@Field("display_name")`?** SDK raw JSON.
4. **Which metadata does `@Version` bind to?** CAS, not a JSON schema version.
5. **What does `#{#n1ql.selectEntity}` provide?** Selects all fields/metadata needed to materialize the entity.
6. **What is the purpose of `#{#n1ql.filter}`?** Restricts results by mapped entity type.
7. **Can `$1` and `$name` be mixed in one `@Query`?** No.
8. **How does `@Param` help in named queries?** Binds parameter names explicitly.
9. **Does `@ScanConsistency(REQUEST_PLUS)` replace index creation?** No.
10. **Do queries without `ORDER BY` guarantee ordering?** No.
11. **What does pagination with tied timestamps/prices require?** A stable tie-breaker.
12. **Why namespace customer IDs too when queries filter/count by customer?** To prevent cross-test data bleed.
13. **Is `deleteAll` appropriate for cleaning up shared collections?** No.
14. **Does an unsubscribed reactive publisher write data?** Never assume so.
15. **Can TTL be fast-forwarded with `Clock.fixed`?** No.
16. **Do correct query results prove the index is optimal?** No; `EXPLAIN` and performance tests are needed.

## 24. Checklist Before Marking “CRUD and @Query Tested”

- [ ] Run against a real test Couchbase Server (Testcontainers or isolated test cluster).
- [ ] Configure the exact bucket, scope, and collection declared on the entity.
- [ ] Enable Query/Index Services and ensure secondary indexes exist and are ONLINE.
- [ ] Run CRUD `save/findById/existsById/deleteById` through the real repository.
- [ ] Cross-check JSON bodies on creation via the SDK rather than relying only on repository round-trips.
- [ ] Verify `@Id`, `@Field`, and `@Version`/CAS on real documents.
- [ ] Re-read after save in update tests, and use two independent snapshots for CAS conflict tests.
- [ ] Prove delete tests remove only the target key and leave other documents intact.
- [ ] Verify filters, sorting, empty results, and `snake_case` mapping in derived queries.
- [ ] Use `selectEntity` and `filter` in `@Query` when returning full entities.
- [ ] Test positional `$1/$2` and named `@Param` separately without mixing styles.
- [ ] Never concatenate untrusted input into SQL++; use parameter binding.
- [ ] Use appropriate consistency for SQL++ read-after-write rather than fixing flakiness with fixed sleeps.
- [ ] Verify index definitions/`EXPLAIN` when access paths are a requirement.
- [ ] Keep data fixtures explicit with logical IDs and namespaced physical keys/customer IDs.
- [ ] Ensure SQL++ queries never count records outside their namespace.
- [ ] Test MISSING, NULL, 0, wrong types, and legacy payloads per reader policy.
- [ ] Verify deterministic sorting/tie-breakers in pagination and isolated count queries.
- [ ] Subscribe to both reactive tests and cleanup using `StepVerifier`.
- [ ] Clean up only owned keys, even when assertions fail.
- [ ] Ensure CI provides Docker/resources/timeouts and clearly flags skipped integration tests.
- [ ] Never treat mocks, single-node “failover”, or context-loads tests as full persistence proof.

## Official References

- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): CRUD, derived queries, `@Query`, SpEL macros, `@ScanConsistency`, pagination, and projections.
- [Spring Data Couchbase — @Query API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/Query.html): inline SQL++ and supported SpEL variables.
- [Spring Data Couchbase — @ScanConsistency API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/ScanConsistency.html): `QueryScanConsistency` for repository methods.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Id`, `@Field`, `@Version`, and converters.
- [Spring Boot — Data Couchbase Tests](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@DataCouchbaseTest` and test slice scope.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection` and connection details.
- [Testcontainers Java — Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/): `CouchbaseContainer`, `BucketDefinition`, services.
- [Testcontainers Java — JUnit 5](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Testcontainers` and `@Container` lifecycle.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `insert`/`upsert`/`replace`/`get`/`remove`/CAS.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): parameters, query consistency, `REQUEST_PLUS`.
- [Couchbase Java SDK — Provisioning Cluster Resources](https://docs.couchbase.com/java-sdk/current/howtos/provisioning-cluster-resources.html): scope/collection/index provisioning and `watchIndexes`.
- [Couchbase Server — SQL++ CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): composite indexes and query planner.
- [Project Reactor — StepVerifier](https://projectreactor.io/docs/test/release/reference/): testing reactive publishers.
