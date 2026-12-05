# Creating Reproducible Scopes, Collections, Indexes, and Test Data in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between a **reproducible test environment**, **reproducible resource schema**, and **reproducible test data**.
2. Start an isolated Couchbase Server with Testcontainers, then provision the right bucket, scope, collection, and secondary indexes.
3. Use `Bucket.collections()`, `CollectionSpec`, and `QueryIndexManager` from the Couchbase Java SDK to provision resources.
4. Design **idempotent setup** without masking permission errors, connection errors, or incorrect index definitions.
5. Seed data using fixed logical IDs and namespaced physical document keys; pick `insert`, `upsert`, or repository `save` appropriately.
6. Wait until the cluster, collections, and indexes are genuinely ready, while handling SQL++ scan consistency for read-after-write tests.
7. Test JSON mapping, CAS, TTL, legacy data, cleanup, and parallel execution in CI.

This lesson belongs to the **Testing** chapter of the **SPRING_DATA_COUCHBASE** module, which covers building a Couchbase data access layer with Spring Data document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries, alongside bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs. In such a system, **merely starting a container is not enough to prove the data layer is properly prepared**.

> **Principle:** A reproducible test suite does not depend on leftover data, does not depend on JUnit execution order, never accesses a production cluster, and never assumes an index is ready merely because a `CREATE INDEX` command completed.

## 1. Three Reproducibility Levels to Manage Independently

A test can pass on a personal laptop yet fail in CI because:

- The personal laptop still has a scope/collection/index from a previous run.
- CI uses a fresh bucket, and the script never created the named collection.
- Docker maps different ports, while the test hardcoded `localhost`.
- A secondary index is still building, so SQL++ misses newly written documents.
- Another test modified a shared fixture document key.
- Seed data uses `Instant.now()`, causing ranges, pagination, or ordering to shift.

Three categories of inputs must be explicitly defined:

| Layer | What Must Be Reproducible? | Example |
| --- | --- | --- |
| **Runtime** | Couchbase Server version, KV/Query/Index Services, connection details, CI resources | `CouchbaseContainer` with pinned image |
| **Schema** | Bucket, scope, collection, index keys, index condition, TTL settings if any | `shop_it.sales.orders` and `ix_orders_customer_status` |
| **Dataset** | Document keys, JSON bodies, timestamps, status, expected results, cleanup | `draft-a`, `draft-b`, `confirmed-c` |

~~~mermaid
flowchart TB
    A["CouchbaseContainer + bucket"] --> B["SDK bootstrap"]
    B --> C["Create scope and collection"]
    C --> D["Create secondary index"]
    D --> E["Wait for collection/index ready"]
    E --> F["Seed data from fixture"]
    F --> G["Repository / Template / SQL++ / CAS tests"]
    G --> H["Owned-key cleanup"]
~~~

The ordering here represents **preconditions before assertions run**. SDK bootstrap, Query Service, and Index Service can start asynchronously; therefore wait for *actual readiness conditions*, not arbitrary fixed sleeps.

### 1.1. Reproducibility Is Different from Reusing the Same Physical ID

If two CI jobs run concurrently and both seed document key `order::1` into a shared collection, they can overwrite each other. Therefore:

- Keep **logical fixture IDs** like `draft-a` stable so test cases stay easy to understand.
- Prefix **physical document keys** with a unique `runId`, e.g., `it::<runId>::order::draft-a`.
- Keep expected status/amounts/timestamps fixed.
- Clean up only keys owned by that test/run.

Using a UUID **as a namespace** does not make business outcomes random. By contrast, randomizing status/price/dates without recording a seed makes test failures hard to reproduce.

## 2. Resource Model Used Throughout the Lesson

We use an order testing environment:

~~~text
Bucket:        shop_it
Scope:         sales
Collection:    orders
Index:         ix_orders_customer_status
Index fields:  customer_id, status, created_at
Document keys: it::<runId>::order::draft-a
               it::<runId>::order::draft-b
               it::<runId>::order::confirmed-c
               it::<runId>::order::other-d
~~~

Example Order body:

~~~json
{
  "customer_id": "customer::u100",
  "status": "DRAFT",
  "amount_vnd": 150000,
  "created_at": "2026-01-15T08:00:00Z"
}
~~~

A Spring Data document may also store a `_class` type hint. **Couchbase document keys and CAS live in metadata**, not automatically as body fields `id` or `version`.

### 2.1. Fixed Business Fixture Set

| Logical ID | customer_id | status | amount_vnd | created_at |
| --- | --- | --- | ---: | --- |
| `draft-a` | `customer::u100` | DRAFT | 150000 | 2026-01-15T08:00:00Z |
| `draft-b` | `customer::u100` | DRAFT | 250000 | 2026-01-15T09:00:00Z |
| `confirmed-c` | `customer::u100` | CONFIRMED | 400000 | 2026-01-15T10:00:00Z |
| `other-d` | `customer::u200` | DRAFT | 100000 | 2026-01-15T11:00:00Z |

Thus, when **scoped strictly to the current test's dataset**:

- customer u100 / status DRAFT has exactly two Orders.
- customer u100 / status CONFIRMED has one Order.
- customer u200 / status DRAFT has one Order.
- `created_at` increases from `draft-a` to `other-d`.

Do not assert `COUNT(*) = 4` across the entire collection if multiple suites share the resource. Filter by namespace, use a dedicated collection, or verify the exact seeded key set.

## 3. Dependency Versions and Testcontainers

Java examples below primarily target **Java 17+, Spring Boot 3.5.x, Testcontainers 1.x, and Couchbase Java SDK 3.x**. For newer versions, check the matching dependency coordinates and APIs.

| Component | Boot 3.x / Testcontainers 1.x | Boot 4.x / Testcontainers 2.x |
| --- | --- | --- |
| Data starter | `spring-boot-starter-data-couchbase` | Corresponding starter |
| Boot test | `spring-boot-starter-test` | `spring-boot-starter-data-couchbase-test` or matching test module |
| Boot Testcontainers | `spring-boot-testcontainers` | `spring-boot-testcontainers` |
| Couchbase container | `org.testcontainers:couchbase` | `org.testcontainers:testcontainers-couchbase` |
| JUnit integration | `org.testcontainers:junit-jupiter` | `org.testcontainers:testcontainers-junit-jupiter` |
| `@DataCouchbaseTest` import | `org.springframework.boot.test.autoconfigure.data.couchbase.DataCouchbaseTest` | `org.springframework.boot.data.couchbase.test.autoconfigure.DataCouchbaseTest` |

~~~groovy
// Gradle for Boot 3.x / Testcontainers 1.x.
// Use a BOM and versions verified by your project.
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:couchbase'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'io.projectreactor:reactor-test'
}
~~~

**Do not mix Testcontainers 1.x and 2.x modules.** Never use the `latest` image tag for critical regression suites: the underlying image can change between runs.

### 3.1. Configuring a CouchbaseContainer with KV/Query/Index

~~~java
import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.couchbase.CouchbaseService;
import org.testcontainers.utility.DockerImageName;

CouchbaseContainer couchbase = new CouchbaseContainer(
    DockerImageName.parse("couchbase/server:community-7.2.5"))
    .withEnabledServices(
        CouchbaseService.KV,
        CouchbaseService.QUERY,
        CouchbaseService.INDEX)
    .withBucket(new BucketDefinition("shop_it"));
~~~

The Server tag `community-7.2.5` is simply a **pinned illustrative version**; real projects should pick an image within the SDK/Server support matrix.

| Service | Responsibility |
| --- | --- |
| **KV** | `get`, `insert`, `replace`, repository `findById` / `save` |
| **QUERY** | SQL++ and derived queries |
| **INDEX** | Secondary indexes for attribute queries |

`withBucket` creates bucket `shop_it`. It **does not** create scope `sales`, collection `orders`, indexes, or test data. A single-node container suffices for many KV/CAS/index checks, but is not proof of multi-node failover or quorum durability.

## 4. Separating Infrastructure, Schema, and Data Lifecycles

Suggested logical layering:

~~~text
CouchbaseContainerFixture
   |  container lifecycle + endpoint + bucket
   v
CouchbaseResourceFixture
   |  ensureScope / ensureCollection / ensureIndex
   v
OrderDataFixture
   |  per-test logical IDs, seed, owned keys
   v
OrderRepositoryIT / OrderQueryIT / OrderCasIT
~~~

| Task | Appropriate Timing | Owner |
| --- | --- | --- |
| Start container | Once per class or suite | Testcontainers/JUnit |
| Create bucket | Once per container | `BucketDefinition` |
| Create scope/collection | Once per keyspace | Resource fixture |
| Create index / wait ONLINE | Once per index definition | Resource fixture |
| Seed documents | Per test or isolated suite | Data fixture |
| Clean up documents | After owning test finishes | Data fixture |
| Drop scope/index | At the end, only for exclusive resources | Resource fixture |

Avoid running `CREATE INDEX` in every `@BeforeEach` if the index definition does not change. Conversely, never seed a shared Order and let multiple tests mutate its state concurrently.

### 4.1. Spring Boot Connection Details Do Not Create Schemas

~~~java
import org.springframework.boot.test.autoconfigure.data.couchbase.DataCouchbaseTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@DataCouchbaseTest(properties =
    "spring.data.couchbase.bucket-name=shop_it")
@Testcontainers
class OrderRepositoryIT {

    @Container
    @ServiceConnection
    static final CouchbaseContainer COUCHBASE =
        new CouchbaseContainer(
            DockerImageName.parse("couchbase/server:community-7.2.5"))
            .withEnabledServices(
                CouchbaseService.KV,
                CouchbaseService.QUERY,
                CouchbaseService.INDEX)
            .withBucket(new BucketDefinition("shop_it"));

    // @Autowired Cluster, OrderRepository, CouchbaseTemplate...
}
~~~

`@DataCouchbaseTest` is a test slice; **it does not start Couchbase Server itself**. `@ServiceConnection` passes container endpoints/credentials to auto-configuration without creating schemas or indexes. The bucket name must be set explicitly.

If the application uses self-managed properties, replace `@ServiceConnection` with `@DynamicPropertySource`:

~~~java
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.DynamicPropertyRegistry;

@DynamicPropertySource
static void connection(DynamicPropertyRegistry registry) {
    registry.add("spring.couchbase.connection-string",
        COUCHBASE::getConnectionString);
    registry.add("spring.couchbase.username",
        COUCHBASE::getUsername);
    registry.add("spring.couchbase.password",
        COUCHBASE::getPassword);
    registry.add("spring.data.couchbase.bucket-name",
        () -> "shop_it");
}
~~~

These are **two alternatives**, so never declare both redundantly for the same connection string. Never hardcode `localhost:8091` because Testcontainers assigns dynamic mapped ports and 8091 is not an SDK connection string equivalent to `getConnectionString()`.

## 5. Creating Scopes and Collections with the Couchbase Java SDK

Obtain the manager from the target bucket:

~~~java
import com.couchbase.client.core.error.ScopeExistsException;
import com.couchbase.client.core.error.CollectionExistsException;
import com.couchbase.client.java.manager.collection.CollectionSpec;

var bucket = cluster.bucket("shop_it");
var manager = bucket.collections();

try {
    manager.createScope("sales");
} catch (ScopeExistsException alreadyExists) {
    // Setup can safely be called again.
}

CollectionSpec spec = CollectionSpec.create("orders", "sales");

try {
    manager.createCollection(spec);
} catch (CollectionExistsException alreadyExists) {
    // Collection already exists.
}
~~~

`CollectionSpec.create(collectionName, scopeName)` is documented in the Java SDK 3.x guide; newer SDK versions may also support overloads taking names directly. Use the API provided by your actual dependency.

### 5.1. Why Catch Only AlreadyExists Exceptions?

This is an anti-pattern:

~~~java
try {
    manager.createScope("sales");
    manager.createCollection(spec);
} catch (RuntimeException ignored) {
    // WRONG: swallows credential, network, quota, and wrong-bucket errors.
}
~~~

Only expected `ScopeExistsException` and `CollectionExistsException` should be treated as “idempotent”. If the bucket is wrong, `Manage Scopes` permission is missing, or a timeout occurs, setup must fail **at the right layer** rather than letting downstream query tests fail vaguely with `No index available`.

### 5.2. Idempotency Does Not Prove Configuration Matches

An existing scope with the same name may contain a collection with a different retention or `maxTTL` than expected. If tests rely on expiry, inspect **collection settings**, not just existence.

Similarly, an index named `ix_orders_customer_status` whose key fields have changed is **schema drift**. Do not let `ignoreIfExists(true)` mask an outdated definition.

### 5.3. Resources Not Worth Recreating Per Test

| Resource | Shareable Across Methods? | Condition |
| --- | --- | --- |
| Bucket/scope/collection | Yes | Never drop while another test is running |
| Secondary indexes | Yes | Definition verified and unchanged during tests |
| Immutable seed dataset | Conditionally | No test modifies or deletes it |
| Mutable Orders, TTL documents | No | Dedicated key per test |
| Cluster context | Yes | Container lifecycle aligns with Spring context cache |

Avoid creating a brand-new scope per test method when only a few documents are needed: DDL and index builds are expensive relative to the isolation gained.

## 6. Provisioning Timing vs @BeforeAll

Spring Data beans may initialize when the test context loads. JUnit's `@BeforeAll` **does not always execute before all Spring bean initialization**.

If the context only creates repositories/templates without running queries during startup, you can typically write:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class OrderRepositoryIT {

    @Autowired Cluster cluster;

    @BeforeAll
    void provision() {
        cluster.waitUntilReady(Duration.ofSeconds(60));
        cluster.bucket("shop_it")
            .waitUntilReady(Duration.ofSeconds(60));

        // ensureScope, ensureCollection, ensureIndex...
    }
}
~~~

However, if the app has `@PostConstruct` hooks, startup validators, or config beans touching collections during initialization, `@BeforeAll` runs **too late**. In that case, run provisioning in a fixture/initializer **before I/O-performing beans start**, or bootstrap the container and schema before creating the application context under your test architecture.

Never fix startup timing by adding `Thread.sleep(10000)` to `@BeforeAll` while still failing to provision resources properly.

## 7. Waiting Until a Collection Is Usable via Deadline-Bounded KV Probe

`cluster.waitUntilReady` and `bucket.waitUntilReady` check SDK-level bootstrap, **not that a newly created named collection is visible everywhere**. After `createCollection`, probe a real KV operation:

~~~java
import java.time.Duration;
import java.time.Instant;
import com.couchbase.client.core.error.CollectionNotFoundException;

var collection = cluster.bucket("shop_it")
    .scope("sales")
    .collection("orders");

Instant deadline = Instant.now().plus(Duration.ofSeconds(30));

while (true) {
    try {
        // Probe key does not need to exist: the request to the collection must succeed.
        collection.exists("it::readiness::never-created");
        break;
    } catch (CollectionNotFoundException notReady) {
        if (Instant.now().isAfter(deadline)) {
            throw new IllegalStateException(
                "Collection sales.orders is not usable yet", notReady);
        }
        try {
            Thread.sleep(200);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Interrupted while waiting for collection", interrupted);
        }
    }
}
~~~

`Thread.sleep(200)` here is merely the **backoff interval between conditional probes**, not a blind sleep assuming readiness. On authentication failures, missing permissions, non-existent buckets, or network misconfigurations, do not retry like transient manifest propagation.

### 7.1. Give Each Readiness Step Its Own Timeout

| Step | Sample Timeout | Stop Condition |
| --- | --- | --- |
| Container start | Per image/CI | Module startup completes |
| Cluster wait | 60 seconds | SDK service readiness |
| Bucket wait | 60 seconds | Bucket/KV sockets ready |
| Collection probe | 30 seconds | KV request to named collection succeeds |
| Index watch | 90 seconds | Secondary index ONLINE |
| Query operation | Per test SLO | SQL++ returns under requested consistency |

These durations are **illustrative values**, not default Couchbase SLAs. Log which step timed out and the underlying cause instead of reporting a generic `Couchbase unavailable`.

## 8. Creating Secondary Indexes Matching the Tested Queries

Example query filtering on `customer_id` and `status`:

~~~sql
SELECT META(o).id AS orderKey,
       o.customer_id,
       o.status,
       o.created_at
FROM `shop_it`.`sales`.`orders` AS o
WHERE o.customer_id = $customerId
  AND o.status = $status
ORDER BY o.created_at, META(o).id;
~~~

Candidate index:

~~~sql
CREATE INDEX ix_orders_customer_status
ON `shop_it`.`sales`.`orders`(
    customer_id,
    status,
    created_at
);
~~~

This composite index aligns with the filter and can assist time ordering. **Run `EXPLAIN`** to verify Query Service picks the right index, especially if Spring Data queries add a `_class` predicate or sort by `META(o).id`.

### 8.1. Creating Secondary Indexes with the Java SDK

~~~java
import java.util.List;
import static com.couchbase.client.java.manager.query.CreateQueryIndexOptions.createQueryIndexOptions;

var indexes = cluster.queryIndexes();

indexes.createIndex(
    "shop_it",
    "ix_orders_customer_status",
    List.of("customer_id", "status", "created_at"),
    createQueryIndexOptions()
        .scopeName("sales")
        .collectionName("orders")
        .ignoreIfExists(true)
);
~~~

Java SDK 3.x documentation shows this API; in newer SDKs, `scopeName` and `collectionName` on cluster-level `QueryIndexManager` may be deprecated in favor of `collection.queryIndexes()`. Prefer the collection-level API when supported by your dependency, without mixing incompatible generations.

**`ignoreIfExists(true)` only handles name collisions.** If an index has the same name but different keys, the call can silently skip while queries/optimizer behave wrongly. In fixtures against shared clusters, inspect metadata definitions and fail on index drift.

### 8.2. Waiting for Index ONLINE

~~~java
import java.time.Duration;
import java.util.List;
import static com.couchbase.client.java.manager.query.WatchQueryIndexesOptions.watchQueryIndexesOptions;

indexes.watchIndexes(
    "shop_it",
    List.of("ix_orders_customer_status"),
    Duration.ofSeconds(90),
    watchQueryIndexesOptions()
        .scopeName("sales")
        .collectionName("orders")
);
~~~

`watchIndexes` **does not create indexes**; it waits until already-created indexes are ONLINE or times out. If setup uses `deferred(true)`, invoke `buildDeferredIndexes` on that keyspace before waiting.

### 8.3. Detecting Schema Drift

| Condition | Checked by `ignoreIfExists`? | Explicit Check Needed |
| --- | --- | --- |
| Index has right name | Potentially | Name and keyspace |
| Right index keys | No | `getAllIndexes` or `system:indexes` |
| Right key order | No | Compare normalized expressions |
| Right filter/condition | No | Partial index condition |
| Right scope/collection | Partially | Bucket/scope/keyspace metadata |
| Index ONLINE | No | `watchIndexes` |
| Query uses the index | No | `EXPLAIN` and real SQL++ tests |

Illustrative inventory SQL++ query:

~~~sql
SELECT name, bucket_id, scope_id, keyspace_id,
       index_key, condition, state
FROM system:indexes
WHERE bucket_id = "shop_it"
  AND scope_id = "sales"
  AND keyspace_id = "orders";
~~~

`system:indexes` metadata fields can vary across Server versions. When comparing `index_key`, normalize expressions because the Server may add parentheses or backticks without changing semantics.

Never create a `#primary` index just to make tests pass: doing so hides missing production secondary indexes and risks full scans.

## 9. Data Fixtures: Stable Logical IDs, Isolated Physical Keys

Expected dataset:

| Logical ID | Customer | Status | Amount | created_at |
| --- | --- | --- | ---: | --- |
| `draft-a` | u100 | DRAFT | 150000 | 2026-01-15T08:00:00Z |
| `draft-b` | u100 | DRAFT | 250000 | 2026-01-15T09:00:00Z |
| `confirmed-c` | u100 | CONFIRMED | 400000 | 2026-01-15T10:00:00Z |
| `other-d` | u200 | DRAFT | 100000 | 2026-01-15T11:00:00Z |

These values are **fixed**. Only the namespace ID uses a UUID to avoid collisions:

~~~java
String runId = java.util.UUID.randomUUID().toString();
String prefix = "it::" + runId + "::order::";
String key = prefix + "draft-a";
~~~

You can store fixed `created_at` values as ISO-8601 UTC strings so sorting tests do not depend on OS timezones. When production uses `Instant`, test the time converter separately.

**Never use `Instant.now()` in fixtures when assertions assume fixed time boundaries.** Fake clocks help business-time unit tests, not speeding up Couchbase Server TTL.

## 10. Sample Entity: Spring Data Mapping and Named Collection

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
}
~~~

`@Id` binds to the Couchbase document key; `@Version` uses CAS metadata; `@Field` specifies JSON field names. **Never confuse CAS with schema version**, and never assume the body must contain `id` or `cas`.

Repository:

~~~java
package com.example.shop.sales;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByCustomerIdAndStatus(
        String customerId, String status);
}
~~~

`findById` normally uses KV without a secondary index. `findByCustomerIdAndStatus` typically emits SQL++ using mapping metadata and needs an index.

## 11. Seeding via Spring Data Repository

A factory generating the dataset under the **current test's** namespace:

~~~java
import java.util.List;

public static List<OrderDocument> sampleOrders(String prefix) {
    return List.of(
        new OrderDocument(prefix + "draft-a",
            "customer::u100", "DRAFT", 150000L,
            "2026-01-15T08:00:00Z"),

        new OrderDocument(prefix + "draft-b",
            "customer::u100", "DRAFT", 250000L,
            "2026-01-15T09:00:00Z"),

        new OrderDocument(prefix + "confirmed-c",
            "customer::u100", "CONFIRMED", 400000L,
            "2026-01-15T10:00:00Z"),

        new OrderDocument(prefix + "other-d",
            "customer::u200", "DRAFT", 100000L,
            "2026-01-15T11:00:00Z")
    );
}
~~~

Controlled seeding:

~~~java
String prefix = "it::" + UUID.randomUUID() + "::order::";

List<OrderDocument> fixtures = sampleOrders(prefix);

fixtures.forEach(repository::save);
~~~

Seeding through the repository has an advantage: Spring Data supplies type hints and converters **matching the production write path**, so repository derived queries can materialize documents. However, it is **not independent proof** that JSON field names are accurate. If both writer and reader mis-map `amount_vnd` to `amount_vd`, round-trips still PASS; inspect raw JSON with the SDK.

### 11.1. Type Hints When Seeding via SDK

Spring Data Couchbase may write `_class` or a type alias. Generated repository queries may append a type-metadata predicate.

If the SDK seeds raw JSON without `_class`:

~~~json
{"customer_id":"customer::u100","status":"DRAFT","amount_vnd":150000}
~~~

then a **raw body SQL++ query** may return the document while a Spring Data derived query might not, depending on mapping/type filters. Match your fixture to the **exact code path under verification**:

- Repository queries → seed via repository or raw JSON carrying valid type metadata.
- Legacy readers → seed raw JSON under the old schema and test mapping compatibility separately.
- Body-level SQL++ → raw JSON without type hints is fine if that matches the contract under test.

### 11.2. Insert-Only vs Upsert

| Operation | Semantics | When to Use in Fixtures |
| --- | --- | --- |
| SDK `insert` | Create only; errors if key already exists | Testing duplicates, seeding per-test keys |
| SDK `upsert` | Create or replace entire body | Resetting state in an exclusively owned collection |
| SDK `replace` | Replace an existing document; supports CAS | Testing updates/conflicts |
| Repository `save` | Follows Spring Data entity/version semantics | Testing mapping/repository workflows |
| SDK `remove` | Delete by key; supports CAS | Cleaning up tracked keys |

Using `upsert` on a shared key across tests can **mask leftover data**, altering CAS and TTL. With isolated namespaces, `insert` surfaces key collisions clearly. If a test truly requires re-seeding the **same physical key**, document the reset rule and ensure exclusive dataset ownership.

## 12. Seeding Raw JSON via SDK to Test Legacy Readers

~~~java
import com.couchbase.client.java.json.JsonObject;

var collection = cluster.bucket("shop_it")
    .scope("sales")
    .collection("orders");

String key = "it::" + UUID.randomUUID()
    + "::order::legacy-v1";

collection.insert(key,
    JsonObject.create()
        .put("customer_id", "customer::u100")
        .put("status", "DRAFT")
        .put("amount_vnd", 50000L)
        .put("created_at", "2026-01-15T07:00:00Z"));
~~~

Then:

~~~java
OrderDocument loaded = repository.findById(key).orElseThrow();

assertEquals("customer::u100", loaded.getCustomerId());
assertEquals(50000L, loaded.getAmountVnd());
~~~

This example applies only when the active mapping config accepts raw JSON without a type hint. For polymorphic entities or resolvers depending on `_class`, supply contract-compliant fixtures (or assert the intentional error).

### 12.1. Testing MISSING, NULL, and Zero

These three JSON bodies are not equivalent in SQL++:

~~~json
{}
~~~

~~~json
{"discount": null}
~~~

~~~json
{"discount": 0}
~~~

| SQL++ Predicate | MISSING | NULL | 0 |
| --- | :---: | :---: | :---: |
| `discount IS MISSING` | TRUE | FALSE | FALSE |
| `discount IS NULL` | FALSE | TRUE | FALSE |
| `discount IS VALUED` | FALSE | FALSE | TRUE |

If the domain distinguishes “absent” from “present and null”, seed both forms and verify via raw SDK JSON or a mapper/converter preserving field presence. A nullable Java `Long discount` generally **cannot preserve** the distinction between those two states.

## 13. Verifying Spring Data Writes Against SDK Raw JSON

After the repository saves an entity:

~~~java
OrderDocument saved = repository.save(
    new OrderDocument(key, "customer::u100", "DRAFT",
        150000L, "2026-01-15T08:00:00Z")
);

var result = cluster.bucket("shop_it")
    .scope("sales").collection("orders")
    .get(saved.getId());

var body = result.contentAsObject();

assertEquals("customer::u100", body.getString("customer_id"));
assertEquals("DRAFT", body.getString("status"));
assertEquals(150000L, body.getLong("amount_vnd"));
assertEquals("2026-01-15T08:00:00Z",
    body.getString("created_at"));

assertFalse(body.containsKey("id"));
assertNotEquals(0L, result.cas());
~~~

This catches `@Field` bugs even when both writer and reader in Spring Data share the same wrong name. `id` and CAS come from metadata, **not the JSON body**. If your project uses a custom converter that intentionally writes `id` into the body, update `containsKey("id")` to match that contract.

### 13.1. Test CouchbaseTemplate Along the Production Path

If production code uses `CouchbaseTemplate`, repository tests cannot substitute for it:

~~~java
@Autowired CouchbaseTemplate template;

OrderDocument loaded =
    template.findById(OrderDocument.class).one(key);

assertEquals("customer::u100", loaded.getCustomerId());
~~~

Fluent API details may vary across Spring Data versions. If production overrides `scope/collection` on the template, test that exact override rather than using the default collection and claiming `sales.orders` was verified.

## 14. Query Tests Must Verify the Right Dataset and Consistency

SQL++ queries by fields normally rely on secondary indexes, which may not immediately reflect newly written mutations under default scan consistency. **An ONLINE index is different from an index that has caught up with the current request's writes.**

Java SDK example using `REQUEST_PLUS`:

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryScanConsistency;

var result = cluster.query(
    """
    SELECT META(o).id AS orderKey,
           o.customer_id, o.status, o.created_at
    FROM `shop_it`.`sales`.`orders` AS o
    WHERE o.customer_id = $customerId
      AND o.status = $status
    ORDER BY o.created_at, META(o).id
    """,
    queryOptions()
        .parameters(JsonObject.create()
            .put("customerId", "customer::u100")
            .put("status", "DRAFT"))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
);

var rows = result.rowsAsObject();
~~~

`REQUEST_PLUS` makes the query wait for the index per the requested consistency level and can increase latency. It **does not create missing indexes**, fix misspelled JSON fields, or replace Query/Index Service provisioning.

### 14.1. Never Assert COUNT on a Shared Dataset

The following assertion holds only when the collection contains exclusively this test's dataset:

~~~java
assertEquals(2, rows.size());
~~~

If Test A and Test B both seed `customer::u100` in a shared collection, the query can return documents from both even when every document is valid.

Three safer options:

1. **Suite-dedicated collection** with clear ownership and no other tests sharing the keyspace.
2. **Per-test customer ID**, e.g. `customer::it::<runId>::u100`, querying on that customer ID.
3. **Test-run field** such as `test_run_id` in JSON if the data contract allows it, filtering with a matching index.

Meanwhile, checking only that `rows` contains expected keys does not prove **no extra documents leaked in**. To assert exact counts, the input dataset must be isolated.

### 14.2. Fixture Example Using Per-runId Customer IDs

~~~java
String runId = UUID.randomUUID().toString();
String prefix = "it::" + runId + "::order::";
String customerU100 = "customer::it::" + runId + "::u100";
String customerU200 = "customer::it::" + runId + "::u200";

List<OrderDocument> fixtures = List.of(
    new OrderDocument(prefix + "draft-a",
        customerU100, "DRAFT", 150000,
        "2026-01-15T08:00:00Z"),
    new OrderDocument(prefix + "draft-b",
        customerU100, "DRAFT", 250000,
        "2026-01-15T09:00:00Z"),
    new OrderDocument(prefix + "confirmed-c",
        customerU100, "CONFIRMED", 400000,
        "2026-01-15T10:00:00Z"),
    new OrderDocument(prefix + "other-d",
        customerU200, "DRAFT", 100000,
        "2026-01-15T11:00:00Z")
);

fixtures.forEach(repository::save);
~~~

Querying `customerU100` and `status = "DRAFT"` returns exactly two results in this isolated dataset; querying `customerU200` returns one. Logical fixture names and timestamp ordering remain invariant; only the **test-environment identity** varies.

When testing indexes/queries, call the **actual repository method** to prove derived queries work rather than running only SDK SQL++. Spring Data may add `_class` or projection metadata, so raw SDK queries and repository queries are not identical.

### 14.3. Pagination and ORDER BY

Do not rely on Couchbase's default result ordering:

~~~sql
ORDER BY o.created_at, META(o).id
~~~

`META(o).id` acts as a tie-breaker when two documents share the same `created_at`. Include at least one tied timestamp pair when verifying deterministic pagination.

### 14.4. Inspecting EXPLAIN for Access Paths

When performance matters:

~~~sql
EXPLAIN
SELECT META(o).id
FROM `shop_it`.`sales`.`orders` AS o
WHERE o.customer_id = "customer::u100"
  AND o.status = "DRAFT";
~~~

The goal is verifying the intended index fits the actual predicates. **Never** infer from an index's name alone that the optimizer will pick it; `EXPLAIN`, statistics/index definitions, and Server version decide.

## 15. Idempotent Resource Setup Does Not Mean Arbitrary Data Upserts

Suppose fixture setup runs twice against the same container.

| Component | First Run | Second Run | On Config Drift |
| --- | --- | --- | --- |
| Bucket | `withBucket` creates | Keeps resource | Fail if bucket mismatches expectation |
| Scope `sales` | Create | Catch `ScopeExists` | Never drop existing data |
| Collection `orders` | Create | Catch `CollectionExists` | Check retention/TTL if tests depend on it |
| Secondary index | Create + wait | Verify definition + wait | Fail rather than ignore |
| Per-test seed | Create keys with unique `runId` | Use a new `runId` | Never overwrite old fixtures |
| Shared immutable seed | Create once | Verify state matches contract | Never silently overwrite |
| Cleanup | Delete owned keys | Handle not-found intentionally | Never delete another suite's resources |

Idempotent resource setup means **re-running does not corrupt state**, not “swallowing every `RuntimeException`”. For indexes, `ignoreIfExists(true)` only avoids name collisions; metadata/`EXPLAIN` is needed to catch drift.

### 15.1. Verifying Seed Coverage

After seeding, check **before running business assertions**:

- All expected keys exist via KV.
- JSON bodies contain required fields with expected types and values.
- Keys reside in the right scope/collection.
- `_class`/alias type hints match if Spring Data queries need them.
- CAS/expiry metadata has the expected state.
- No duplicate keys or stale documents left over from prior runs exist.

A naive seed check (`repository.count() > 0`) can PASS off leftover data from another suite. On shared collections, verify counts by owned/physical seeded keys.

### 15.2. When Seeding Fails Mid-Way

If three out of four Orders are seeded and the fourth fails, **do not leave three orphaned documents behind**:

~~~java
List<String> createdKeys = new ArrayList<>();

try {
    for (OrderDocument order : fixtures) {
        repository.save(order);
        createdKeys.add(order.getId());
    }
    // Run tests/assertions...
} finally {
    for (String key : createdKeys) {
        repository.deleteById(key);
    }
}
~~~

This illustrates ownership tracking, though a gap remains if a mutation **succeeded on the server** and the client timed out **before adding the key to `createdKeys`**. For fixtures, you can **register planned keys before calling insert/save** and have cleanup handle not-found cleanly. Distinguish `DocumentNotFound` from permission/connection errors so cleanup never masks real bugs.

### 15.3. Never Wipe a Shared Collection with deleteAll

`repository.deleteAll()` in `@AfterEach` can wipe fixtures of parallel tests. Likewise, `dropScope("sales")` or `dropCollection("orders")` is only safe when the fixture **exclusively owns** the resource and no other suite is running against it.

When each test owns its keys, key-scoped cleanup is safer; on shared CI clusters, resources need proper namespaces and cleanup SLAs.

## 16. Testing CAS, TTL, and Negative Data on the Same Fixtures

### 16.1. CAS Needs Two Independent Snapshots

~~~java
String key = "it::" + UUID.randomUUID() + "::order::cas";

try {
    repository.save(new OrderDocument(
        key, "customer::u100", "DRAFT", 100000,
        "2026-01-15T08:00:00Z"));

    OrderDocument first = repository.findById(key).orElseThrow();
    OrderDocument stale = repository.findById(key).orElseThrow();

    first.confirm();
    repository.save(first);

    stale.confirm();
    assertThrows(
        org.springframework.dao.OptimisticLockingFailureException.class,
        () -> repository.save(stale));

    assertEquals("CONFIRMED",
        repository.findById(key).orElseThrow().getStatus());
} finally {
    repository.deleteById(key);
}
~~~

`@Version` tracks the CAS of **that specific document**, not a JSON body field or schema version. CAS is an opaque token: never assert it increments by 1. To verify no lost updates occurred, re-read the final state.

### 16.2. TTL Belongs to the Server, Not a Fake Clock

~~~java
import java.time.Duration;
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

String key = "it::" + UUID.randomUUID() + "::cart::ttl";

collection.insert(key,
    JsonObject.create().put("purpose", "ttl-test"),
    insertOptions().expiry(Duration.ofSeconds(4)));
~~~

Use Awaitility or deadline-bounded polling to wait until `collection.exists(key).exists()` becomes false. Never expect exact 4,000 ms expiration with a fixed sleep; bucket/collection `maxTTL`, server clock, and touch/update options all affect expiry.

**Never use `Clock.fixed` or Reactor virtual time to fast-forward Couchbase TTL.** Fake clocks are only useful for application-controlled business time and reactive schedulers.

### 16.3. Negative Data Must Be Independent

Seed negative JSON fixtures directly via the SDK:

~~~json
{"customer_id":"customer::u100","status":null,"amount_vnd":100000}
~~~

~~~json
{"customer_id":"customer::u100","status":"DRAFT","amount_vnd":"100000"}
~~~

~~~json
{"customer_id":"customer::u100","amount_vnd":100000}
~~~

Tests should detect NULL, wrong string types, and MISSING per **reader policy**. Never catch a broad `RuntimeException` and treat it as PASS: an exception from a missing index could produce a false-green negative test.

### 16.4. Reactive Fixtures Must Be Subscribed

~~~java
import reactor.test.StepVerifier;

StepVerifier.create(reactiveRepository.save(order))
    .assertNext(saved -> assertNotNull(saved.getId()))
    .verifyComplete();

StepVerifier.create(reactiveRepository.deleteById(order.getId()))
    .verifyComplete();
~~~

Creating a `Mono` or `Flux` alone does not guarantee I/O ran. Reactive cleanup must also subscribe, and multi-document transaction tests must verify atomic commit/rollback on real Couchbase—never infer it merely from server/container readiness.

## 17. Reliable Cleanup and Resource Ownership

Key-scoped SDK cleanup can tolerate documents that already expired:

~~~java
import com.couchbase.client.core.error.DocumentNotFoundException;

for (String key : ownedKeys) {
    try {
        collection.remove(key);
    } catch (DocumentNotFoundException alreadyGone) {
        // TTL or earlier cleanup already deleted this key.
    }
}
~~~

**Do not swallow all exceptions** during cleanup: permission failures, timeouts, and wrong buckets must surface. If using repository `deleteById`, verify how your Spring Data version handles non-existent keys.

| Environment Model | Appropriate Cleanup |
| --- | --- |
| Dedicated container per test class | Delete owned keys; container teardown cleans everything later |
| Shared bucket across test classes | Delete only keys owned by each test |
| Named collection exclusive to one suite | Can drop collection once no test remains active |
| Shared CI cluster | Per-pipeline namespace, owned cleanup, scoped permissions |
| TTL test | Let expiry work, clean up leftovers, accept not-found |
| Migration test | Retain fixtures until reconciliation/rollback assertions complete |

When tests use synthetic personal info, never log full raw JSON in CI; log only synthetic keys, schema/version, and sanitized errors.

## 18. Parallel Execution and Spring Context Cache

JUnit can execute test methods/classes in parallel. Avoid:

~~~text
Test A seeds order::1 = DRAFT
Test B updates order::1 = CONFIRMED
Test C still expects order::1 = DRAFT
~~~

Instead use:

~~~text
Test A: it::runA::order::draft-a
Test B: it::runB::order::draft-a
Test C: it::runC::order::draft-a
~~~

**Logical ID `draft-a` stays identical** while physical keys differ. If queries filter/count by customer ID, isolate customer IDs or collections as shown in Section 14.

Another risk: Spring TestContext caches `ApplicationContext` instances, while JUnit's Testcontainers extension may stop `static @Container` after each class. If a cached context is reused with connection details for a stopped container, the next test class hits **stale ports/credentials**.

Align context and container lifecycles, or keep contexts separate when containers are per-class. Use `@DirtiesContext` deliberately when needed; never enable reusable containers by default on CI and allow stale data to linger.

## 19. CI and Provisioning Error Classification

A reliable pipeline:

~~~mermaid
flowchart LR
    A["Unit tests"] --> B["Start CouchbaseContainer"]
    B --> C["Provision scope/collection/index"]
    C --> D["Wait readiness/index ONLINE"]
    D --> E["Seed per-test data"]
    E --> F["KV/SQL++/CAS assertions"]
    F --> G["Cleanup + report"]
~~~

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Docker unavailable | Container runtime/permissions | Fail integration job explicitly |
| Cluster timeout | Service bootstrap, RAM/CPU | Check logs/image/resource quotas |
| Bucket not found | `BucketDefinition` vs Spring property mismatch | Align bucket names |
| Scope/collection not found | Not provisioned or manifest not usable | Create and deadline-bound KV probe |
| `No index available` | Missing index or mismatched keys | Create right index, run `EXPLAIN` |
| `watchIndexes` timeout | Index build / Index Service failure | Inspect state/quotas; avoid blind sleeps |
| KV sees document, SQL++ misses it | Index lag / scan consistency | `REQUEST_PLUS` or matching policy |
| COUNT differs in full suite run | Shared fixture without query isolation | Namespace customer/keyspace |
| CAS conflict does not trigger | Non-independent snapshots or missing `@Version` | Load twice and check final state |
| TTL test flaky | Fixed sleep or touched expiry | Poll until desired state |
| Fails only in second test class | Context cache holds old container | Synchronize lifecycles |
| Cleanup deletes another test's data | `deleteAll` / key collision | Track owned keys |

Never treat an integration job **skipped due to missing Docker** as PASS. CI must distinguish setup failures, test failures, and skipped/missing evidence.

## 20. Practice Exercise: Product and Review Across Two Collections

**Context:** an app uses bucket `shop_it`, scope `catalog`, collections `products` and `reviews`. Product stores catalog metadata; Review stores `product_key` referencing the Product's document key.

~~~json
{
  "display_name": "Coffee Beans 250 g",
  "category": "COFFEE",
  "price_vnd": 150000,
  "active": true
}
~~~

~~~json
{
  "product_key": "it::run::product::coffee250",
  "rating": 5,
  "status": "PUBLISHED",
  "created_at": "2026-01-15T09:00:00Z"
}
~~~

### 20.1. Requirements

1. Create `catalog.products` and `catalog.reviews` idempotently.
2. Create `ix_reviews_product_status_time` on `(product_key, status, created_at)` and wait until ONLINE.
3. Seed two Products and four Reviews with fixed logical IDs and `runId`-namespaced physical keys.
4. Inspect field names written by the Spring Data repository via SDK raw JSON.
5. Query Reviews by Product and `PUBLISHED` status with appropriate consistency and explicit `ORDER BY`.
6. Test a Review missing `status` as a legacy fixture, rather than treating it as normal data.
7. Test CAS on a Product and TTL on a draft Review in separate cases.
8. Clean up created keys; never call `deleteAll()`/`dropCollection` on shared resources.

### 20.2. Suggested Dataset

| Fixture | Type | Belongs to Product | status | rating | Time |
| --- | --- | --- | --- | ---: | --- |
| `coffee250` | Product | — | — | — | — |
| `tea100` | Product | — | — | — | — |
| `r1` | Review | coffee250 | PUBLISHED | 5 | 08:00 |
| `r2` | Review | coffee250 | PUBLISHED | 4 | 09:00 |
| `r3` | Review | coffee250 | HIDDEN | 2 | 10:00 |
| `r4` | Review | tea100 | PUBLISHED | 5 | 11:00 |

Querying `coffee250 + PUBLISHED` returns exactly **two Reviews** within the test's namespace: `r1`, then `r2`. Never assert total Review count across the whole collection if other suites share it.

~~~mermaid
flowchart TB
    A["CouchbaseContainer / shop_it"] --> B["Scope catalog"]
    B --> C["Collections products + reviews"]
    C --> D["Index reviews(product_key,status,created_at)"]
    D --> E["watchIndexes ONLINE"]
    E --> F["Seed Product + Review by runId"]
    F --> G["SDK raw JSON + SQL++ REQUEST_PLUS"]
    G --> H["CAS / legacy / TTL cases"]
    H --> I["Clean up owned keys"]
~~~

Couchbase does not enforce foreign-key constraints between Review and Product. If a Product is deleted, the application must define a policy for orphaned Reviews and test that policy explicitly.

### 20.3. Self-Check Questions

1. **Does `withBucket` create named scopes/collections automatically?** No.
2. **When a scope already exists, which exception can be handled?** `ScopeExistsException`.
3. **Should you catch every `RuntimeException` in resource setup?** No.
4. **Does `ignoreIfExists` verify index keys match?** No.
5. **Does `watchIndexes` create indexes?** No, it waits for already-created indexes.
6. **Why keep logical IDs fixed while prefixing physical keys with `runId`?** To keep expected outcomes stable while avoiding collisions.
7. **Why is repository seeding useful?** It exercises real mapping/type metadata.
8. **Why are SDK raw JSON assertions still needed?** Both Spring Data write and read paths could share the same wrong field name.
9. **Why might a raw SDK document without `_class` be missed by derived queries?** Spring Data may apply a type predicate.
10. **Can `upsert` mask stale data?** Yes, if overwriting non-isolated physical keys.
11. **Does `findById` need a secondary index?** Usually no; it uses KV.
12. **If a query right after save returns no data, did save fail?** Not necessarily; it can be index consistency lag.
13. **Why must `ORDER BY` include a tie-breaker?** SQL++ guarantees no default ordering.
14. **Can TTL be fast-forwarded using `Clock.fixed`?** No.
15. **Should you drop a scope while another suite is still running?** No.
16. **Does a single-node container prove multi-node durability?** No.

## 21. Implementation Checklist

- [ ] Isolate test bucket/cluster from production and pin the Server image.
- [ ] Enable `KV`/`QUERY`/`INDEX` in Testcontainers matching workload needs.
- [ ] Pull connection details from the container and declare bucket name explicitly.
- [ ] Provision exact scopes and collections in the resource fixture.
- [ ] Handle only expected `AlreadyExists` exceptions; never swallow permission/network errors.
- [ ] When resources already exist, verify critical settings and index definitions.
- [ ] Wait for cluster/bucket, collection manifest, and index ONLINE with deadlines.
- [ ] Avoid primary indexes masking missing secondary indexes.
- [ ] Maintain datasets with fixed logical IDs and expected outputs.
- [ ] Namespace keys and customer identities when query isolation is needed.
- [ ] Keep timestamps, statuses, and amounts deterministic; seed/record any randomized business inputs.
- [ ] Pick `insert`, `upsert`, or `save` according to the semantics under test.
- [ ] Test both Spring Data writes → SDK raw JSON and SDK writes → Spring Data reads.
- [ ] Include fixtures for MISSING, NULL, wrong types, and legacy/type aliases when needed.
- [ ] Use explicit consistency and deterministic `ORDER BY` in SQL++ queries.
- [ ] Assert `COUNT` strictly over the test's own dataset.
- [ ] Test CAS with two independent snapshots and inspect final state.
- [ ] Test TTL via server expiry and polling, not fixed sleeps.
- [ ] Clean up tracked keys even if seeding fails mid-way.
- [ ] Never delete shared collections or buckets.
- [ ] Ensure parallel tests and Spring context cache never hit stale containers.
- [ ] Report provisioning/index/timeout failures and skipped tests clearly in CI.
- [ ] Never log secrets or real customer data.

## Official References

- [Couchbase Java SDK — Provisioning Cluster Resources](https://docs.couchbase.com/java-sdk/current/howtos/provisioning-cluster-resources.html): `CollectionManager`, `CollectionSpec`, and `QueryIndexManager`.
- [Couchbase Java SDK — QueryIndexManager API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/manager/query/QueryIndexManager.html): creating, listing, and watching indexes.
- [Couchbase Java SDK — CreateQueryIndexOptions API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/manager/query/CreateQueryIndexOptions.html): scope/collection, `ignoreIfExists`, `deferred`.
- [Couchbase Server — SQL++ CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): secondary indexes and key expressions.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `insert`/`upsert`/`replace`/`remove` and CAS.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): query parameters and scan consistency.
- [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html): `Cluster`/`Bucket.waitUntilReady`.
- [Testcontainers Java — Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/): `CouchbaseContainer`, `BucketDefinition`.
- [Testcontainers Java — JUnit 5](https://java.testcontainers.org/test_framework_integration/junit_5/): container lifecycle.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `ServiceConnection` and connection details.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `DataCouchbaseTest` slice.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `Id`, `Field`, `Version`, and type metadata.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): CRUD and derived query methods.
