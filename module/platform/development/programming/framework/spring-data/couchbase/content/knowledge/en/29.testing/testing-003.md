# @DataCouchbaseTest and Test Resource Configuration for Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Explain accurately **which beans `@DataCouchbaseTest` loads, which it does not**, and why this annotation does not provide Couchbase Server itself.
2. Configure **Couchbase test resources** using Testcontainers or an isolated test cluster, separating connection details from bucket names and business resources.
3. Choose `@ServiceConnection` or `@DynamicPropertySource` based on your Spring Boot version and required level of control.
4. Provision buckets, scopes, collections, and secondary indexes, and verify readiness before running repositories/queries.
5. Write tests for **Spring Data entity mapping, repositories, `CouchbaseTemplate`, and SDK JSON** against real data rather than relying solely on mocks.
6. Test **KV, SQL++/index consistency, CAS/`@Version`, TTL, transactions, and reactive flows** independently.
7. Design isolation, cleanup, and CI so tests stay stable, never delete each other's fixtures, and never accidentally connect to production.

This lesson is part of the **Testing** chapter in the **SPRING_DATA_COUCHBASE** module. The module builds the Couchbase access layer using Spring Data document mapping, repositories, `CouchbaseTemplate`, and SQL++; bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs must be **verified against real infrastructure** whenever storage semantics are the focus.

> **Key principle:** `@DataCouchbaseTest` is a **Spring Boot test slice**, not “embedded Couchbase”. It configures the data layer inside the Spring context; Couchbase Server must still be supplied separately.

## 1. What Problem Does @DataCouchbaseTest Solve?

A `@SpringBootTest` typically starts many application components: web layer, services, message adapters, schedulers, external integrations, and persistence. If you only need to verify entity–JSON mapping and repositories, the full context is often unnecessary overhead, making tests slower and coupled to unrelated services.

`@DataCouchbaseTest` narrows the scope to focus on **Spring Data Couchbase**:

- Configures Couchbase-related components such as `CouchbaseTemplate` or `ReactiveCouchbaseTemplate` when the corresponding dependencies are present.
- Scans `@Document` entities and Spring Data Couchbase repositories within the configured scan scope.
- Activates the data-layer mapping context/converters and auto-configuration.
- Does not scan all application `@Service`, `@Component`, or `@ConfigurationProperties` beans by default.

This behavior is documented in the official Spring Boot reference; exact auto-configuration details vary by version.

~~~mermaid
flowchart TB
    T["@DataCouchbaseTest"] --> A["Lean Spring test context"]
    A --> B["Repository / Template / Converter"]
    B --> C["Couchbase Java SDK"]
    C --> D["Test Couchbase Server"]
    X["Testcontainers / dedicated cluster"] --> D
    Y["Bucket / scope / collection / index"] --> D
    Z["Application Service / Web / Scheduler"] -.->|"Not automatically loaded in full"| A
~~~

This is a **data-layer integration test** when it actually connects to Couchbase. It does not turn repositories into fakes, nor does it launch an in-memory server.

### 1.1. What the Slice Verifies and What It Does Not

| Need | Is `@DataCouchbaseTest` Suitable? | Additional Setup Needed |
| --- | --- | --- |
| Write and read entities via `CouchbaseRepository` | Yes | Server, bucket, fixtures, cleanup |
| Read JSON body via SDK to verify `@Field` | Yes | Server + SDK `Cluster` |
| Test `CouchbaseTemplate` | Yes | Real template and right keyspace |
| Test derived queries using SQL++ | Yes | Query/Index Services, indexes, consistency |
| Test reactive repositories | Yes, with matching reactive dependencies and config | Reactor test + subscription |
| Test pure service logic | Not necessarily | JUnit unit tests are faster |
| Inject arbitrary `@Service` beans | Not by default | `@Import`/filters or `@SpringBootTest` |
| Test HTTP/security/filter end-to-end | Insufficient | `@SpringBootTest` and HTTP tests |
| Test real multi-document transactions | Can be part of it | Proper transaction config, server, multiple documents |
| Test multi-node failover/durability | Insufficient with a single container | Production-like multi-node topology |

**Do not treat a successful Spring context startup as proof that buckets, collections, or indexes exist.** Those failures may only surface on the first KV or SQL++ operation.

## 2. Preparation Before Writing Tests

A reproducible test suite should explicitly specify:

1. **Spring Boot and Spring Data Couchbase versions** pinned or managed via BOM.
2. Compatible **Testcontainers version and Couchbase Server image**.
3. Dedicated test **bucket name**; if scopes/collections are used, provision them explicitly.
4. Required Couchbase Services: **KV** for key-based reads, **Query** and **Index** for SQL++.
5. Permissions to create buckets/scopes/indexes and read/write permissions for the test principal.
6. Available CPU/RAM and container runtime in CI.
7. Cleanup policies, timeouts, index readiness checks, and execution ordering.

### 2.1. A Very Important Version Matrix

| Platform | `@DataCouchbaseTest` Import | Notes |
| --- | --- | --- |
| Spring Boot **3.x** | `org.springframework.boot.test.autoconfigure.data.couchbase.DataCouchbaseTest` | Commonly paired with `spring-boot-starter-test` |
| Spring Boot **4.x** | `org.springframework.boot.data.couchbase.test.autoconfigure.DataCouchbaseTest` | From `spring-boot-data-couchbase-test`; check Boot 4 test starters |
| Testcontainers **1.x** | Modules e.g. `org.testcontainers:couchbase`, `org.testcontainers:junit-jupiter` | Use a matching 1.x BOM |
| Testcontainers **2.x** | Modules e.g. `org.testcontainers:testcontainers-couchbase`, `org.testcontainers:testcontainers-junit-jupiter` | Artifact names changed; do not copy 1.x coordinates verbatim |

`@ServiceConnection` is a Spring Boot annotation, not part of the Couchbase SDK. Testcontainers provides `CouchbaseContainer` and `BucketDefinition`; exact packages/imports/signatures must match the major version in use.

**Primary code examples in this lesson assume Java 17+, Spring Boot 3.5.x, and Testcontainers 1.x**, unless noted otherwise. On Boot 4.x/Testcontainers 2.x, update imports/artifacts to match your BOM rather than upgrading a single library and expecting old snippets to compile unchanged.

### 2.2. Sample Test Dependencies (Gradle, Using Spring Boot BOM)

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:couchbase'
    testImplementation 'org.testcontainers:junit-jupiter'

    // Needed only when testing reactive code with StepVerifier.
    testImplementation 'io.projectreactor:reactor-test'
}
~~~

This example targets Testcontainers **1.x**. For 2.x, use the new artifact names from the Testcontainers BOM. If you are only testing domain logic unrelated to Couchbase, there is no need to add Testcontainers to every test class.

**Never hardcode production credentials** in test files or public properties; containers can supply their own credentials, while external test clusters should receive secrets from CI environment variables.

## 3. Four Resource Layers to Keep Separate

In a Couchbase test, “connected” can mean very different things.

~~~mermaid
flowchart TB
    A["Container/cluster running"] --> B["Couchbase Services ready"]
    B --> C["Bucket + scope + collection exist"]
    C --> D["Indexes ONLINE and authorized"]
    D --> E["Real Repository/SQL++ tests"]
~~~

| Resource | Where Is It Created/Configured? | What Errors Occur When Missing? |
| --- | --- | --- |
| Server/cluster | Testcontainers or CI cluster | Connection refused, bootstrap timeout |
| Connection string + credentials | `@ServiceConnection` or config properties | Authentication/TLS failure |
| Bucket | `BucketDefinition`/management setup | Bucket not found, template cannot bind bucket |
| Scope/collection | SDK management/DDL/setup | Scope/collection not found |
| Query/Index Services | Container setup/topology | Query service unavailable, index operation error |
| Secondary index | DDL or `QueryIndexManager` | No index available, slow/failing query |
| Index readiness | Status polling or `watchIndexes` | Queries right after `CREATE INDEX` become flaky |
| Test documents | `@BeforeEach`/fixtures | Reading stale data, missing test preconditions |
| TTL, CAS, durability | Configuration and server operations | Semantics diverge from mocks or assumptions |

**Keep two responsibilities distinct:** `@ServiceConnection` supplies **server connection details**, whereas `spring.data.couchbase.bucket-name` selects the bucket for Spring Data. This annotation **does not automatically select the right bucket if the application has not configured it**.

## 4. Sample Entity and Repository Used Throughout the Lesson

Example managing Orders by document key. First using the default scope/collection in bucket `shop_it`, then extending to `sales.orders`.

### 4.1. Order.java

~~~java
package com.example.shop.sales;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class Order {
    @Id
    private String id;

    @Version
    private Long cas;

    @Field("customer_id")
    private String customerId;

    @Field("total_amount_vnd")
    private long totalAmountVnd;

    @Field
    private String status;

    protected Order() {}

    public Order(String id, String customerId, long totalAmountVnd) {
        if (id == null || id.isBlank()
                || customerId == null || customerId.isBlank()
                || totalAmountVnd < 0) {
            throw new IllegalArgumentException("Invalid Order");
        }
        this.id = id;
        this.customerId = customerId;
        this.totalAmountVnd = totalAmountVnd;
        this.status = "DRAFT";
    }

    public String getId() { return id; }
    public Long getCas() { return cas; }
    public String getCustomerId() { return customerId; }
    public long getTotalAmountVnd() { return totalAmountVnd; }
    public String getStatus() { return status; }

    public void addAmount(long amountVnd) {
        if (!"DRAFT".equals(status) || amountVnd <= 0) {
            throw new IllegalStateException("Cannot update Order");
        }
        totalAmountVnd = Math.addExact(totalAmountVnd, amountVnd);
    }
}
~~~

Here:

- `@Id` uses the **document key**, without creating a JSON `id` field automatically.
- `@Version` reflects **CAS metadata** for optimistic locking.
- `@Field("customer_id")` and `@Field("total_amount_vnd")` specify physical JSON field names.
- `status` and monetary values are **body data**.
- The constructor used by Spring Data should not regenerate IDs or timestamps during reads.

### 4.2. OrderRepository.java

~~~java
package com.example.shop.sales;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<Order, String> {

    List<Order> findByCustomerId(String customerId);
}
~~~

`findById` typically uses KV by key; `findByCustomerId` queries a body field, typically implemented via SQL++ and a secondary index. They must be tested differently.

## 5. Option A: @DataCouchbaseTest + Testcontainers + @ServiceConnection

This is an example **ready to learn from and adapt** for Spring Boot 3.5.x and Testcontainers 1.x. The container creates bucket `shop_it`; the entity in the previous section uses the default collection.

~~~java
package com.example.shop.sales;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;

import com.couchbase.client.java.Cluster;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.couchbase.DataCouchbaseTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;

import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@DataCouchbaseTest(properties =
    "spring.data.couchbase.bucket-name=shop_it")
@Testcontainers
class OrderRepositorySliceIT {

    @Container
    @ServiceConnection
    static final CouchbaseContainer couchbase =
        new CouchbaseContainer(DockerImageName.parse(
            "couchbase/server:community-7.2.5"))
            .withBucket(new BucketDefinition("shop_it"));

    @Autowired
    OrderRepository orders;

    @Autowired
    Cluster cluster;

    @Test
    void saveReadsRealJsonAndMetadata() {
        String key = "it::order::" + UUID.randomUUID();

        try {
            Order saved = orders.save(
                new Order(key, "customer::u100", 350000));

            Order read = orders.findById(key).orElseThrow();
            assertEquals("customer::u100", read.getCustomerId());
            assertEquals(350000L, read.getTotalAmountVnd());

            var result = cluster.bucket("shop_it")
                .defaultCollection().get(key);

            assertEquals("customer::u100",
                result.contentAsObject().getString("customer_id"));
            assertEquals(350000L,
                result.contentAsObject()
                    .getLong("total_amount_vnd"));
            assertNotEquals(0L, result.cas());
        } finally {
            orders.deleteById(key);
        }
    }
}
~~~

**What this test actually verifies:** the slice configures the repository/template, the container starts Couchbase, the repository saves/reads, the JSON body has the right field names, and the SDK reads the same document key and retrieves a CAS.

**What this test does not yet verify:** whether the repository targets `sales.orders`, whether indexes are effective, whether Query/Index Services are ready, multi-document transactions, TTL, or production user permissions. Those require dedicated fixtures and tests.

### 5.1. Why Not @DataCouchbaseTest Alone?

If you omit Testcontainers and have no test cluster:

~~~java
@DataCouchbaseTest
class OrderRepositorySliceIT {
    @Autowired OrderRepository orders;
}
~~~

Spring Data looks up the connection/bucket from existing configuration. If no server is available, real operations fail. If the developer machine happens to have Couchbase running at the default URL, the test can hit the **wrong cluster**, creating non-reproducible results and risking real data.

**Never treat `@DataCouchbaseTest` like H2/an embedded database.** Couchbase is not auto-spawned as an in-memory datastore just because the annotation is present.

### 5.2. What Does @ServiceConnection Do?

In Spring Boot tests that support service connections:

- Detects `CouchbaseContainer`.
- Supplies `CouchbaseConnectionDetails` with connection string/credentials to auto-configuration.
- Those connection details can take precedence over standard connection properties.

It **does not automatically create collections, create indexes, seed data, or select the bucket name**. That is why the class annotation still sets `spring.data.couchbase.bucket-name=shop_it` explicitly.

**Do not mix multiple connection sources without knowing which takes precedence.** If a `@DynamicPropertySource` also sets connection strings or credentials, determine which config is active and remove the redundant source.

## 6. Option B: @DynamicPropertySource When Managing Connection Details Manually

If you do not use `@ServiceConnection` (e.g., older Spring Boot, custom auto-configuration, or needing explicit property registration), use `@DynamicPropertySource`.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.autoconfigure.data.couchbase.DataCouchbaseTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@DataCouchbaseTest
@Testcontainers
class ExplicitConnectionSliceIT {

    @Container
    static final CouchbaseContainer container =
        new CouchbaseContainer(DockerImageName.parse(
            "couchbase/server:community-7.2.5"))
            .withBucket(new BucketDefinition("shop_it"));

    @DynamicPropertySource
    static void couchbaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.couchbase.connection-string",
            container::getConnectionString);
        registry.add("spring.couchbase.username",
            container::getUsername);
        registry.add("spring.couchbase.password",
            container::getPassword);
        registry.add("spring.data.couchbase.bucket-name",
            () -> "shop_it");
    }

    @Test
    void contextLoadsWithConfiguredBucket() {
        // Add real repository and round-trip assertions.
    }
}
~~~

**This is an alternative to Option A**, not a required step after Option A. Key differences:

| Criterion | `@ServiceConnection` | `@DynamicPropertySource` |
| --- | --- | --- |
| Who supplies connection details? | Spring Boot from container type | Test registers properties explicitly |
| Bucket name `shop_it` | Still must be configured separately | Set inside the registry |
| Auto-provision scope/collection? | No | No |
| When convenient? | Standard Boot service connection support | Custom config / explicit control needed |
| Risk | Assuming all properties are already supplied | Property typos, forgetting credentials/bucket |

Sample property keys match Spring Boot 3.x: `spring.couchbase.connection-string`, `spring.couchbase.username`, `spring.couchbase.password`, `spring.data.couchbase.bucket-name`. When upgrading major versions, check the property metadata for your Spring Boot version.

## 7. Provisioning Resources in the Right Place: Bucket, Scope, Collection

In a real application, Order may be stored in:

~~~text
Bucket:       shop
Scope:        sales
Collection:   orders
Document key: order::125
~~~

When running Testcontainers, a test setup might use:

~~~text
Bucket:       shop_it
Scope:        sales
Collection:   orders
Document key: it::order::<UUID>
~~~

The same document key string in `_default._default` and `sales.orders` represents **two distinct documents**.

### 7.1. Declaring a Named-Collection Entity

~~~java
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
@Scope("sales")
@Collection("orders")
public class Order {
    // @Id, @Version, @Field properties as in the previous example.
}
~~~

If you switch the entity to a named collection, **the raw JSON read in Section 5 must also change** to:

~~~java
var result = cluster.bucket("shop_it")
    .scope("sales")
    .collection("orders")
    .get(key);
~~~

You cannot use a default-collection test to conclude that named-collection annotation configuration is correct.

### 7.2. Creating Scope and Collection via SDK Management

Example with the modern Java SDK:

~~~java
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.core.error.ScopeExistsException;
import com.couchbase.client.core.error.CollectionExistsException;

// Run inside fixture setup holding administrative privileges.
Bucket bucket = cluster.bucket("shop_it");
var manager = bucket.collections();

try {
    manager.createScope("sales");
} catch (ScopeExistsException alreadyExists) {
    // Idempotent setup: scope already exists.
}

try {
    manager.createCollection("sales", "orders");
} catch (CollectionExistsException alreadyExists) {
    // Idempotent setup: collection already exists.
}
~~~

Some older Java SDK versions use `CollectionSpec.create("orders", "sales")`; newer APIs provide overloads accepting scope/collection names directly. Pick the API matching your SDK BOM rather than mixing old and new overloads arbitrarily.

**After a `createCollection` call succeeds, there can still be manifest propagation and resource readiness delay.** Tests should wait until the collection is genuinely accessible, with a bounded timeout, rather than calling `Thread.sleep(1000)`.

### 7.3. Resource Setup Order

1. Start the container and required services.
2. Create the bucket (e.g., `BucketDefinition`) and confirm connectivity.
3. Wait for cluster/bucket readiness.
4. Create scope, then collection.
5. Wait until the manifest/collection is usable via the SDK.
6. Create secondary indexes required by SQL++.
7. Wait for indexes to be online.
8. Seed fixtures with unique keys.
9. Run tests.
10. Clean up created documents.

With production permissions, creating scopes/collections/indexes is normally handled by migrations/infrastructure rather than the runtime read/write app. **A test setup running as admin does not prove the production runtime principal has valid permissions.** Maintain a separate permissions/SSL suite when RBAC/TLS is a deployment requirement.

## 8. Readiness: KV Ready Differs from Query/Index Ready

A common mistake when writing tests:

~~~text
Container started
  -> immediately CREATE INDEX
  -> immediately run repository.findByCustomerId(...)
  -> test sometimes fails
~~~

`Container started` only means Testcontainers observed the container's startup check passing. It **does not guarantee** all services, collection manifests, and indexes are immediately ready for every operation.

### 8.1. Waiting for Cluster/Bucket

The Java SDK provides `waitUntilReady`:

~~~java
import java.time.Duration;

cluster.waitUntilReady(Duration.ofSeconds(60));

cluster.bucket("shop_it")
    .waitUntilReady(Duration.ofSeconds(60));
~~~

Waiting for cluster/bucket reduces early bootstrap failures. However, it **does not replace** checking index status; a newly created index may still be building.

### 8.2. Provisioning Secondary Indexes for Real Queries

Suppose `findByCustomerId` needs to query the JSON field `customer_id` in `shop_it.sales.orders`:

~~~sql
CREATE INDEX ix_orders_customer
ON `shop_it`.`sales`.`orders`(customer_id);
~~~

**Indexes serve field queries**, and are not needed for `findById(key)` which usually uses KV. You can verify index suitability with `EXPLAIN`:

~~~sql
EXPLAIN
SELECT META(o).id AS documentKey, o.customer_id
FROM `shop_it`.`sales`.`orders` AS o
WHERE o.customer_id = "customer::u100";
~~~

An index is suitable only if the actual query's filters/sorts can use it. Spring Data repository queries may add a type predicate, so **do not design indexes solely from handwritten SDK queries while ignoring repository-generated queries**.

### 8.3. Waiting for Index ONLINE with QueryIndexManager

SDK example for a named scope/collection:

~~~java
import java.time.Duration;
import java.util.List;

import static com.couchbase.client.java.manager.query.WatchQueryIndexesOptions.watchQueryIndexesOptions;

// After creating ix_orders_customer via DDL/setup:
cluster.queryIndexes().watchIndexes(
    "shop_it",
    List.of("ix_orders_customer"),
    Duration.ofSeconds(90),
    watchQueryIndexesOptions()
        .scopeName("sales")
        .collectionName("orders")
);
~~~

If using a different API/query index manager version, verify the exact overload and scope/collection parameters. The key is to **poll ONLINE status with a timeout and clear failure**, rather than using a fixed sleep or ignoring index build errors.

### 8.4. Query Visibility After Write

Couchbase KV can read a newly written document before the secondary index serving SQL++ reflects the mutation. SDK queries can choose scan consistency:

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryScanConsistency;

var result = cluster.query(
    """
    SELECT META(o).id AS documentKey
    FROM `shop_it`.`sales`.`orders` AS o
    WHERE o.customer_id = $customer
    """,
    queryOptions()
        .parameters(JsonObject.create()
            .put("customer", "customer::u100"))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
);
~~~

`REQUEST_PLUS` instructs the query to wait for the index to catch up to the requested consistency level. It makes read-after-write tests reliable, but **incurs latency cost**, and does not create a missing index.

Never use `Thread.sleep(3000)` to “fix” a flaky query test caused by index consistency. Identify what you are actually testing: `NOT_BOUNDED` vs `REQUEST_PLUS`, index readiness, Query Service, or mapping errors.

## 9. Organizing Test Classes for Proper Resource Sharing

Testcontainers can start a container per class or share one container across multiple classes under a defined strategy. Sharing reduces bootstrap overhead, but increases the risk of **cross-test interference**.

### 9.1. Static @Container in One Class

~~~java
@Testcontainers
@DataCouchbaseTest(properties =
    "spring.data.couchbase.bucket-name=shop_it")
class SmallRepositorySliceIT {

    @Container
    @ServiceConnection
    static final CouchbaseContainer couchbase =
        new CouchbaseContainer(DockerImageName.parse(
            "couchbase/server:community-7.2.5"))
            .withBucket(new BucketDefinition("shop_it"));

    // @Test methods share the same container within the class.
}
~~~

A static container typically runs once per class. If you want multiple classes to share one instance, manage its lifecycle and Spring context caching **explicitly**; never leave a stopped container while the Spring context cache still holds connection details to the old container.

### 9.2. Avoid Shared Datasets Without Namespaces

These tests can collide:

~~~java
repository.save(new Order("order::125", "customer::u100", 100000));
repository.save(new Order("order::125", "customer::u200", 200000));
~~~

When run in parallel, one test can overwrite another test's data or hit a CAS conflict. Instead, use:

~~~java
String key = "it::order::" + UUID.randomUUID();
~~~

Isolate keyspaces further if multiple test suites run concurrently with large datasets or different indexes. Avoid `deleteAll()` on a shared collection because it can wipe fixtures belonging to other tests.

### 9.3. Key-Scoped Cleanup at the End of Tests

~~~java
String key = "it::order::" + UUID.randomUUID();

try {
    // setup, execute, assertions...
} finally {
    repository.deleteById(key);
}
~~~

If a test can fail **before inserting**, cleanup should handle a non-existent key per the API in use—checking `existsById` or using a delete that tolerates not-found. Never mask a real test failure behind a cleanup exception.

Some projects create a **dedicated bucket/collection per test suite** and drop it afterwards; that costs more and requires admin privileges, but maximizes isolation. Choose a strategy feasible within your CI resources.

## 10. Verifying Mapping with the SDK Independently of Spring Data

A repository round-trip alone can miss bugs if both writer and reader apply the same wrong mapping.

Suppose a developer makes a typo:

~~~java
@Field("total_amout_vnd") // Typo.
private long totalAmountVnd;
~~~

`repository.save` followed by `repository.findById` may still return `350000`, because both directions use the wrong JSON name. A mock certainly won't catch this.

To test the JSON contract, read the body via the SDK after saving:

~~~java
String key = "it::order::" + UUID.randomUUID();

try {
    orders.save(new Order(key, "customer::u100", 350000));

    var json = cluster.bucket("shop_it")
        .scope("sales").collection("orders")
        .get(key).contentAsObject();

    assertEquals(350000L, json.getLong("total_amount_vnd"));
    assertFalse(json.containsKey("total_amout_vnd"));
    assertFalse(json.containsKey("id"));
} finally {
    orders.deleteById(key);
}
~~~

The example above **assumes a named collection is already configured** and ID-in-body storage is not enabled. If a custom converter intentionally stores `id`, adjust expectations to match the real contract; by default `@Id` is the Couchbase key, not a JSON `id` field.

### 10.1. Testing the Reverse Direction: SDK Inserts JSON, Repository Reads

~~~java
var collection = cluster.bucket("shop_it")
    .scope("sales").collection("orders");

String key = "it::legacy::" + UUID.randomUUID();

try {
    collection.insert(key, JsonObject.create()
        .put("customer_id", "customer::u100")
        .put("total_amount_vnd", 0L)
        .put("status", "DRAFT"));

    Order reloaded = orders.findById(key).orElseThrow();
    assertEquals("customer::u100", reloaded.getCustomerId());
    assertEquals(0L, reloaded.getTotalAmountVnd());
} finally {
    orders.deleteById(key);
}
~~~

This checks data created by the SDK, imports, or legacy apps. If mapping depends on `_class`, nested polymorphism, or custom converters, the fixture must supply the needed info or the test must assert the **intentional error** when missing.

## 11. Cases Where Mocks Cannot Replace Server Tests

| Semantics | What Mocks Can Check | Evidence Required from Testcontainers/Cluster |
| --- | --- | --- |
| **KV insert** | How the service handles a “duplicate” exception | Real `insert` rejects an already-existing key |
| **KV replace/upsert** | How the service picks operations and handles errors | Writes the right document, CAS/overwrite semantics |
| **`@Id`** | Code passes the right key | Key lives in metadata, not taken from body.`id` |
| **`@Field`** | Reflection-only annotation inspection | Real JSON has the exact field names |
| **Repository query** | How the service processes the result list | Valid SQL++, index exists, mapper materializes results |
| **CAS `@Version`** | Service retries / HTTP 409 when conflict stubbed | Two concurrent writes from stale snapshots genuinely conflict |
| **TTL** | Service passes expiry policy | Real document expires on server time |
| **Transactions** | Error handling branch when dependency fails | Multiple documents commit/abort with real atomicity |
| **Sub-document** | Constructing right API arguments | Document-level atomicity, JSON path/array behaviors |
| **Durability** | Policy selecting durability level | Server topology/quorum accepts and executes request |
| **Reactive** | Handling a stubbed publisher | Publisher connects, queries, emits errors, cancels for real |

`@DataCouchbaseTest` **only supports the integration layer** and does not replace writing specialized tests for each semantic guarantee. A `findById` round-trip test is not a transaction or index test.

## 12. Testing CAS: Same Key, Two Independent Snapshots

If an entity has `@Version Long cas`, Spring Data Couchbase normally uses CAS for optimistic locking.

~~~java
@Test
void rejectsSecondWriterWithStaleCas() {
    String key = "it::cas::" + UUID.randomUUID();

    try {
        orders.save(new Order(key, "customer::u100", 100000));

        Order first = orders.findById(key).orElseThrow();
        Order second = orders.findById(key).orElseThrow();

        first.addAmount(50000);
        orders.save(first);

        second.addAmount(20000);

        assertThrows(
            org.springframework.dao.OptimisticLockingFailureException.class,
            () -> orders.save(second)
        );

        Order stored = orders.findById(key).orElseThrow();
        assertEquals(150000L, stored.getTotalAmountVnd());
    } finally {
        orders.deleteById(key);
    }
}
~~~

This test requires two entities materialized **independently** before the first write. Reusing one Java reference or stubbing `save()` will fail to produce a stale snapshot.

Never assert “CAS increments by exactly 1”; CAS is an opaque metadata token issued by Couchbase.

### 12.1. Why One Container Suffices for CAS but Not for Failover

Per-document CAS and basic KV/SQL++ operations can be tested with a single-node Couchbase Server. However, to verify:

- Replica counts and failover;
- Quorum durability levels;
- Rebalance and node loss;
- Network zone topology/latency;

you need a **multi-node environment configured accordingly**. A single-node Testcontainers setup does not fully replicate a production cluster with replicas.

## 13. Testing TTL: Server Time Is Not a Unit-Test Clock

Example Cart with short expiry:

~~~java
@Document(expiry = 5)
public class EphemeralCart {
    @Id
    private String id;
    // Fields and constructors matching mapping.
}
~~~

In real testing:

1. Create a document with expiry via annotation or SDK options.
2. Verify an immediate read finds the document.
3. Poll until KV no longer finds the document within a reasonable timeout.
4. Test **touch on read** and expiry-preserving/clearing mutations separately if the app relies on them.
5. Check whether bucket/collection `maxTTL` affects the policy.

Example using SDK + Awaitility (separate test dependency):

~~~java
import java.time.Duration;

String key = "it::ttl::" + UUID.randomUUID();

collection.insert(
    key,
    JsonObject.create().put("type", "temporary"),
    com.couchbase.client.java.kv.InsertOptions.insertOptions()
        .expiry(Duration.ofSeconds(3))
);

assertTrue(collection.exists(key).exists());

await().atMost(Duration.ofSeconds(30))
    .pollInterval(Duration.ofMillis(250))
    .until(() -> !collection.exists(key).exists());
~~~

`Clock.fixed` can test business date logic, but **does not fast-forward Couchbase Server's clock**. Never expect millisecond-exact expiry.

**Do not use `@Transactional` expecting Spring to auto-rollback all documents after a test like some JPA tests.** For Couchbase, cleanup and transactions must be verified against the actual API/configuration.

## 14. Testing Reactive Repositories and ReactiveCouchbaseTemplate

With appropriate reactive starter/dependencies, `@DataCouchbaseTest` can configure reactive templates/repositories. Verify the beans are actually created on your version; never assume every app has both blocking and reactive APIs enabled.

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<Order, String> {
}
~~~

Test with Reactor `StepVerifier`:

~~~java
String key = "it::rx::" + UUID.randomUUID();

StepVerifier.create(
    reactiveOrders.save(
        new Order(key, "customer::u100", 100000))
        .flatMap(saved -> reactiveOrders.findById(saved.getId()))
)
    .assertNext(order ->
        assertEquals(100000L, order.getTotalAmountVnd()))
    .verifyComplete();

StepVerifier.create(reactiveOrders.deleteById(key))
    .verifyComplete();
~~~

**Key point:** creating a `Mono` does not mean I/O ran; you must subscribe or verify. Reactive cleanup must also be subscribed, otherwise fixtures remain behind.

Beyond the happy path, test store exceptions, cancellation, retry budgets, and CAS conflicts when the application actually uses reactive flows. `StepVerifier.withVirtualTime` does not speed up Couchbase TTL or index builds.

## 15. Configuring Test Slices with Custom Converters and Domain Services

Some applications configure:

- `CouchbaseCustomConversions` and custom reading/writing converters;
- Field naming strategies;
- Type aliases;
- Custom repository base classes;
- `@ConfigurationProperties` beans for keyspaces;
- `@Service` or mapper adapters managing storage logic.

Because `@DataCouchbaseTest` **does not scan all application beans**, a test could accidentally run with the default mapper instead of production's configuration.

### 15.1. Import Minimal Yet Sufficient Configuration

~~~java
@DataCouchbaseTest(properties =
    "spring.data.couchbase.bucket-name=shop_it")
@Import(CouchbaseMappingConfiguration.class)
class CustomMappingSliceIT {
    @Autowired OrderRepository orders;
}
~~~

`CouchbaseMappingConfiguration` here is a **project-defined configuration class**, not a built-in Spring class. If custom converters are critical, import them explicitly into the test slice and verify with independent JSON fixtures.

Avoid blindly importing the entire application configuration via `@Import`. Beans depending on SMTP/brokers/external APIs can turn a data slice into a near-full-context test, increasing slowness and flakiness.

### 15.2. When to Switch to @SpringBootTest?

| What to Verify | Recommendation |
| --- | --- |
| `@Document`, converters, repositories, templates | `@DataCouchbaseTest` |
| Pure domain functions | Plain JUnit, no Spring |
| Isolated service depending on a repo | Unit test with mock/port |
| Service + Couchbase + custom transaction configuration | `@SpringBootTest` can be appropriate |
| Controllers, security, HTTP serialization, events | `@SpringBootTest`/web integration |
| Full workflows across messaging + database | Appropriate integration suite per dependency |

The goal is not “every test must be a slice”. The goal is **each test has the smallest scope that still executes the semantics it claims to prove**.

## 16. Test Resources When Using a Shared Cluster Instead of Testcontainers

Not every CI environment allows Docker. You can use a dedicated test Couchbase cluster, provided you:

- Isolate it from production at the network, credential, and data levels.
- Create dedicated buckets/scopes/collections per test environment or pipeline.
- Apply indexes and migrations matching the schema version under test.
- Enforce resource quotas, timeouts, cleanup schedules, and support for concurrent jobs.
- Manage secrets via a CI secret store; never commit passwords.
- Include readiness checks equivalent to Testcontainers.
- Never create/destroy another pipeline's bucket.
- Pin the Server version or test an intentional compatibility matrix.

### 16.1. Separating Connection and Bucket Names by Profile

Sample `application-test.yml` illustrating **parameterization** only, without real credentials:

~~~yaml
spring:
  couchbase:
    connection-string: ${TEST_COUCHBASE_CONNECTION_STRING}
    username: ${TEST_COUCHBASE_USERNAME}
    password: ${TEST_COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: ${TEST_COUCHBASE_BUCKET}
~~~

When using `@ServiceConnection`, container connection details may override the connection properties above; you still need to know which bucket is selected. Avoid a test file defaulting to a production cluster when environment variables are absent; **fail fast** or run the integration profile only when test resources are fully provisioned.

### 16.2. Privilege Differences Between Setup and Runtime

Test fixture provisioning may require administrative privileges to create scopes/indexes. The production runtime app should only have scoped read–write privileges. If testing RBAC, run a test using a **least-privilege runtime principal** after admin provisioning completes, rather than using Testcontainers' admin account to conclude security is correct.

## 17. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Diagnosis / Fix |
| --- | --- | --- |
| `@DataCouchbaseTest` loads context, queries fail | Missing index or Query Service | Check services, DDL, and ONLINE indexes |
| Repository not injected | Package scan misses repository | Place test near application package or configure scanning |
| `@Service` not injected | Slice does not scan regular services | `@Import` target bean or use `@SpringBootTest` |
| `CouchbaseTemplate` uses wrong bucket | Missing `spring.data.couchbase.bucket-name` | Check property and actual bucket in test |
| Authentication fails | Container credentials not wired into context | Check `@ServiceConnection` or `@DynamicPropertySource` |
| Test app connects to unintended cluster | Default/local profile config leaked | Fail fast and isolate test properties |
| KV has document, repository misses it | Wrong scope/collection or entity mapping | Compare raw SDK with `@Scope`/`@Collection` annotations |
| Default tests pass, production named collection fails | Fixture didn't create right keyspace | Create named resources and update SDK read paths |
| Index DDL finished, query still errors | Index build not ONLINE yet | Use `watchIndexes` or bounded readiness check |
| Query immediately after save returns empty | Index lag / scan consistency | Test `REQUEST_PLUS` when read-after-write is needed |
| CAS test does not conflict | Snapshots not independent, missing `@Version` | Load twice, inspect CAS metadata |
| TTL test flaky | Overly exact timing assertions, maxTTL/touch | Bounded polling and verify expiry policy |
| Reactive test appears not to run | Publisher never subscribed | Use `StepVerifier` for I/O and cleanup |
| Cached context points to stopped container | Container lifecycle and Spring cache mismatch | Manage container/context scope explicitly |
| Integration tests too slow | Every test starts a new server/index | Controlled sharing per class/suite, lean seeds |
| Parallel tests interfere | Key collisions, `deleteAll`, overlapping DDL | Prefixes/UUIDs, separate namespaces/collections, idempotent setup |
| CI green even though Docker missing | Integration tests skipped | Enforce required gates and report unrun environments |

Never fix every error by increasing timeouts. **Index Not Found** or **wrong bucket** errors do not become “right” by waiting longer.

## 18. Designing Reusable Fixtures and Appropriate Test Levels

A good fixture provides:

1. Clear **container lifecycle** ownership.
2. **A single place creating buckets/scopes/collections/indexes** with idempotent logic.
3. **A generator for isolated document keys** per test.
4. **Data factories** producing V1/V2 JSON, null/missing, nested objects, and TTL documents.
5. **Key-scoped cleanup**; never wipe shared collections.
6. **Readiness checks** and bounded retries.
7. **Metrics/logs** for startup/index readiness without printing secrets or PII payloads.

Tests can be grouped into suites:

| Suite | Resources Needed | Contents |
| --- | --- | --- |
| `DomainUnitTest` | No Couchbase | Validation, totals, state machine |
| `OrderMappingIT` | KV + converter | `@Field`, `@Id`, `@Version`, raw JSON |
| `OrderRepositoryIT` | KV + Query/Index | `findById`, queries by customer |
| `OrderCasIT` | KV | Two snapshots, conflicts, data preservation |
| `OrderTtlIT` | KV + expiry policy | Setting TTL and polling expiration |
| `OrderReactiveIT` | Reactive repo + KV | Subscription, results/errors, cleanup |
| `OrderTransactionIT` | Properly configured Transactions | Multi-document atomic commit/abort |
| `OrderPerformanceIT` | Production-like environment | p95/p99, indexes, hot keys, resource limits |

There is no need to enable Query/Index Services if a suite **only** tests KV, though derived repository methods/queries require them. Tailoring services per suite can reduce CI cost if suites are large; avoid premature infrastructure optimization before measuring startup times and suite counts.

## 19. Practice Exercise: Build the Right Slice Test for Shopping Carts

**Prompt:** an e-commerce app has a `Cart` entity:

~~~text
Bucket:     shop_it
Scope:      sales
Collection: carts
Key:        cart::u100
Fields:     customer_id, lines[], status
TTL:        3600 seconds
CAS:        @Version
~~~

Repository:

~~~java
public interface CartRepository
        extends CouchbaseRepository<Cart, String> {

    List<Cart> findByCustomerId(String customerId);
}
~~~

Requirements:

1. Choose how to supply Couchbase Server and connection details to the slice.
2. Provision scope `sales`, collection `carts`, and index on `customer_id`.
3. Write a KV + raw JSON mapping test.
4. Write a SQL++ post-write visibility test.
5. Write a two-snapshot CAS test and a TTL test.
6. Design cleanup and parallel execution strategy.

### 19.1. Reference Solution by Resource Order

~~~mermaid
flowchart TB
    A["CouchbaseContainer + Bucket shop_it"] --> B["@ServiceConnection"]
    B --> C["@DataCouchbaseTest + bucket property"]
    C --> D["createScope sales / createCollection carts"]
    D --> E["CREATE INDEX ix_carts_customer"]
    E --> F["watchIndexes ONLINE"]
    F --> G["Seed test Cart with UUID key"]
    G --> H["KV/SDK/Query/CAS/TTL tests"]
    H --> I["Key-scoped cleanup"]
~~~

**Mapping:** create Cart with a unique key, save via repository, read back with `findById`, query raw JSON at `shop_it.sales.carts` via the SDK to inspect `customer_id` and `lines`. Compare the SDK-returned CAS with `@Version` after loading.

**SQL++:** create index on `customer_id` and wait until ONLINE; query after save with `REQUEST_PLUS` when the test expects read-after-write, rather than a fixed sleep.

**CAS:** load two Cart snapshots sharing the same CAS, writer A updates quantities and saves, writer B saving from the stale snapshot is rejected; verify final state.

**TTL:** use a short-expiry fixture (do not make tests wait 3600 seconds), and observe document disappearance via polling. Never alter production TTL across all tests with risky global config; use dedicated entities/resources for expiry tests.

**Isolation:** each test creates `it::cart::<UUID>` and cleans up by key; collections/indexes are created in shared admin setup and never dropped while other tests are running.

### 19.2. Extension Exercise — Detecting Misconfigured Collections

The same key `it::cart::a1` is written to both:

~~~text
shop_it.sales.carts
shop_it._default._default
~~~

Verify:

- `CartRepository` annotated with `@Scope("sales")`, `@Collection("carts")` reads only the document in `sales.carts`.
- Reading the default collection via the SDK yields different contents.
- No test “PASSES” simply because a mocked `findById` returns Cart regardless of collection.

### 19.3. Self-Check Questions

1. **Does `@DataCouchbaseTest` start Couchbase Server automatically?** No.
2. **Does `@ServiceConnection` create buckets/scopes/collections/indexes automatically?** No; it primarily supplies connection details.
3. **Which bucket property does Spring Data Couchbase need in Boot 3.x?** `spring.data.couchbase.bucket-name`.
4. **Why does the `@DataCouchbaseTest` import differ between Boot 3.x and 4.x?** Boot 4 changed its module/package structure.
5. **Does `@DataCouchbaseTest` scan all `@Service` beans automatically?** No.
6. **Does `findById` need a secondary index?** No, it typically uses KV by document key.
7. **What else does querying by `customer_id` require?** Query/Index Services and a matching index.
8. **After `CREATE INDEX`, does sleeping 1 second guarantee ONLINE status?** No; use bounded readiness polling.
9. **Why might a query right after save return no data?** The secondary index may lag; choose appropriate scan consistency.
10. **Is a save-then-findById mapping test always enough?** Not necessarily; both directions might share the same wrong JSON field name. Read raw bodies via the SDK.
11. **How many snapshots does a CAS test need?** At least two independent snapshots loaded before mutation.
12. **Does `Clock.fixed` fast-forward Couchbase TTL?** No.
13. **Why avoid `deleteAll()` on a shared collection?** It can delete another test's fixtures.
14. **When should you use `@SpringBootTest`?** When testing broader application slices beyond data such as controllers/services/transaction configuration.
15. **Does reactive cleanup run if you create a `Mono<Void>` without subscribing?** Never assume so; subscribe/verify it.
16. **Does a single-node container prove multi-replica durability failover?** No.

## 20. Implementation Checklist

- [ ] Identify test goals: unit, mapping, repository, SQL++, CAS, TTL, transaction, or API.
- [ ] Use `@DataCouchbaseTest` for the data layer without expecting web/service beans automatically.
- [ ] Pin Spring Boot/Testcontainers/SDK/Server versions; use matching major-version packages/artifacts.
- [ ] Supply an isolated test Couchbase Server via Testcontainers or a dedicated cluster.
- [ ] Pick one connection-details mechanism: `@ServiceConnection` **or** `@DynamicPropertySource`.
- [ ] Set `spring.data.couchbase.bucket-name` explicitly to avoid targeting production accidentally.
- [ ] Provision exact buckets, scopes, collections, and runtime permissions.
- [ ] Wait for cluster, bucket, collection, and index readiness with bounded timeouts; avoid arbitrary sleeps.
- [ ] Create secondary indexes only for needed workloads/queries; check `EXPLAIN` where critical.
- [ ] Compare Spring Data save → SDK raw JSON and SDK insert → repository read.
- [ ] Verify `@Id` is the key, `@Version` is CAS, and `@Field` produces accurate JSON names.
- [ ] Use `REQUEST_PLUS` or suitable consistency for read-after-write SQL++.
- [ ] Test CAS with two snapshots and verify final state, not just exceptions.
- [ ] Test TTL via server-time polling; account for maxTTL/touch/preserve expiry.
- [ ] Register custom converters/beans affecting mapping when the slice does not auto-scan them.
- [ ] Ensure reactive tests subscribe to both I/O and cleanup.
- [ ] Use unique UUIDs/namespaces, key-scoped cleanup, and avoid `deleteAll()` on shared datasets.
- [ ] Use `@SpringBootTest` only when the test scope needs broader beans/integrations.
- [ ] Ensure CI provides container runtime, resources, timeouts, and clearly reports skipped tests.
- [ ] Never treat a single-node container as proof of multi-node resilience/failover.

## Official References

- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html): `@DataCouchbaseTest` test slice in Boot 3.x and auto-configured bean scope.
- [Spring Boot 4 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `spring-boot-data-couchbase-test` module and new annotation package.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection` and `CouchbaseConnectionDetails`.
- [Spring Boot — Couchbase Configuration](https://docs.spring.io/spring-boot/3.5/reference/data/nosql.html): `spring.couchbase.*` and `spring.data.couchbase.bucket-name`.
- [Testcontainers for Java — Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/): `CouchbaseContainer`, `BucketDefinition`, modules, and versions.
- [Couchbase Java SDK — Provisioning Cluster Resources](https://docs.couchbase.com/java-sdk/current/howtos/provisioning-cluster-resources.html): managing scopes/collections/query indexes and `watchIndexes`.
- [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html): `waitUntilReady` for clusters/buckets.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Field`, `@Id`, `@Version`, constructors/converters.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): CRUD, queries, and repository mapping.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): `QueryOptions`, parameters, and scan consistency.
- [Project Reactor — StepVerifier](https://projectreactor.io/docs/test/release/reference/): verifying reactive publishers.
