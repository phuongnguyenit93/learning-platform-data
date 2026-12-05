# Initializing CouchbaseContainer with Testcontainers in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of `CouchbaseContainer`, `BucketDefinition`, `CouchbaseService`, and the JUnit 5 extension in **Testcontainers for Java**.
2. Pick the exact dependencies and imports for **Testcontainers 1.x/2.x** and **Spring Boot 3.x/4.x**, avoiding mixing APIs across versions.
3. Start a test Couchbase Server, create a bucket, select **KV / Query / Index Services**, and connect via the Couchbase Java SDK.
4. Integrate the container with Spring Data Couchbase using `@ServiceConnection` or `@DynamicPropertySource`, while configuring the bucket for `@DataCouchbaseTest`.
5. Provision dedicated **scopes/collections/indexes** and wait for resource readiness without using fixed `sleep` calls to mask issues.
6. Write real tests for `@Id`, `@Field`, repositories, `CouchbaseTemplate`, JSON bodies, SQL++, CAS, and TTL.
7. Organize container lifecycle, isolation, cleanup, and CI so tests never hit production or reuse a Spring context tied to a stopped container.

This lesson is part of the **Testing** chapter in the **SPRING_DATA_COUCHBASE** module, which builds the Couchbase access layer using Spring Data document mapping, repositories, `CouchbaseTemplate`, and SQL++, handling buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs. The focus here is **deterministically provisioning and managing Couchbase test resources** before diving deeper into specific assertions in other testing lessons.

## 1. Why Use CouchbaseContainer Instead of a Mock Repository?

A mock repository can verify that a service called `findById` and `save`, but it does not start Couchbase Server, serialize JSON, execute SQL++, or check CAS.

Testcontainers' `CouchbaseContainer` provides a **real Couchbase Server running inside a container**, provisioned and torn down within the test lifecycle. This lets tests verify:

- `@Id` maps to the **document key** and `@Field` writes the right JSON fields.
- Repositories target the right **bucket/scope/collection**.
- Key-Value operations such as `insert`, `get`, and `replace` fail as expected under error conditions.
- SQL++ queries run with Query/Index Services and appropriate secondary indexes.
- `@Version` uses CAS and detects updates from stale snapshots.
- TTL/expiry is enforced by Couchbase Server's clock.
- Reactive repositories genuinely execute I/O when subscribed.

~~~mermaid
flowchart LR
    J["JUnit 5"] --> T["CouchbaseContainer"]
    T --> S["Test Couchbase Server"]
    S --> K["KV"]
    S --> Q["Query"]
    S --> I["Index"]
    B["Spring @DataCouchbaseTest"] --> C["Repository / CouchbaseTemplate"]
    C --> D["Couchbase Java SDK"]
    D --> S
    B -.->|"@ServiceConnection / properties"| T
~~~

**Limitation:** a single-node Couchbase container does not automatically simulate a multi-node production cluster, replica failover, network partitions, or all quorum durability levels. It is great for integration tests of KV/SQL++/mapping/CAS basics, not complete proof of resilience.

## 2. Select Your Version Matrix Before Copying Examples

At the time of writing, official Testcontainers documentation shows artifact `org.testcontainers:testcontainers-couchbase:2.0.5`; Spring Boot 4.x has a dedicated test-slice module `spring-boot-data-couchbase-test`. There is no single import block that compiles across every generation of libraries.

| Case | Testcontainers Couchbase Dependency | `CouchbaseContainer` Import |
| --- | --- | --- |
| Testcontainers **1.x** | `org.testcontainers:couchbase` | `org.testcontainers.couchbase.CouchbaseContainer` |
| Testcontainers **2.x** | `org.testcontainers:testcontainers-couchbase` | `org.testcontainers.couchbase.CouchbaseContainer` |

| Spring Boot | Test Slice | `@DataCouchbaseTest` Import |
| --- | --- | --- |
| **3.x** | Bundled in boot test auto-config | `org.springframework.boot.test.autoconfigure.data.couchbase.DataCouchbaseTest` |
| **4.x** | `spring-boot-data-couchbase-test` (or matching test starter) | `org.springframework.boot.data.couchbase.test.autoconfigure.DataCouchbaseTest` |

**Keep two things separate:** the Testcontainers version determines the dependency coordinates for `CouchbaseContainer`; the Spring Boot version determines the test module/package for `@DataCouchbaseTest`. Meanwhile, the Couchbase Java SDK version determines which bucket/collection/index management APIs you call.

### 2.1. Gradle Dependencies for Spring Boot 4.x + Testcontainers 2.x

Assuming the project uses a Spring Boot plugin/BOM compatible with the dependencies below:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'

    testImplementation 'org.springframework.boot:spring-boot-starter-data-couchbase-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'

    // Testcontainers 2.x versions should be aligned via a BOM.
    testImplementation 'org.testcontainers:testcontainers-couchbase'
    testImplementation 'org.testcontainers:testcontainers-junit-jupiter'

    // Needed when testing Reactor publishers.
    testImplementation 'io.projectreactor:reactor-test'
}
~~~

If your current BOM does not manage Testcontainers as expected, import `org.testcontainers:testcontainers-bom` or pin **the exact same verified version** across both Testcontainers modules. Never mix two arbitrary minor versions.

### 2.2. Alternative Dependencies for Spring Boot 3.x + Testcontainers 1.x

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'

    testImplementation 'org.testcontainers:couchbase'
    testImplementation 'org.testcontainers:junit-jupiter'
}
~~~

For Boot 3.x, adjust the `@DataCouchbaseTest` import per the table above. **Do not mix `couchbase` from Testcontainers 1.x with `testcontainers-junit-jupiter` from 2.x** and then mistake missing classes for a Couchbase Server bug.

### 2.3. Choose a Versioned Docker Image

~~~java
DockerImageName image = DockerImageName.parse(
    "couchbase/server:community-7.2.5");
~~~

This image is a **pinned illustrative version**, not a mandate that every project in 2026 must run Couchbase 7.2.5. Pick a Server tag within your **Java SDK/Spring Data compatibility matrix** and close to the production version your application supports. For upgrade testing, run the suite across multiple chosen tags.

Never use `couchbase/server:latest` as a baseline for critical regression tests: today and tomorrow may pull different server versions.

## 3. Minimal Startup: Understand the Lifecycle Without Spring

The smallest starting point is creating a `BucketDefinition`, attaching it to `CouchbaseContainer`, calling `start()`, and connecting with the Java SDK.

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;

import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.couchbase.CouchbaseService;
import org.testcontainers.utility.DockerImageName;

public class CouchbaseContainerSmokeExample {

    public static void main(String[] args) {
        CouchbaseContainer container = new CouchbaseContainer(
            DockerImageName.parse("couchbase/server:community-7.2.5"))
            .withEnabledServices(
                CouchbaseService.KV,
                CouchbaseService.QUERY,
                CouchbaseService.INDEX)
            .withBucket(new BucketDefinition("shop_it"));

        container.start();

        try (Cluster cluster = Cluster.connect(
                container.getConnectionString(),
                container.getUsername(),
                container.getPassword())) {
            var collection = cluster.bucket("shop_it").defaultCollection();
            String key = "smoke::product::1";

            collection.upsert(key,
                JsonObject.create().put("name", "Test Coffee"));

            String value = collection.get(key)
                .contentAsObject().getString("name");

            if (!"Test Coffee".equals(value)) {
                throw new AssertionError("Smoke test failed");
            }
        } finally {
            container.stop();
        }
    }
}
~~~

This is a **manual lifecycle illustration**. In JUnit tests, let the JUnit extension or a shared test fixture manage `start/stop`; do not copy `main()` into tests and spin up a fresh cluster per assertion.

### 3.1. What container.start() Manages

`CouchbaseContainer` uses the Docker runtime to:

1. Create a container from the specified image with the required ports/services.
2. Initialize a test Couchbase cluster per module configuration.
3. Enable the requested services.
4. Configure test authentication credentials.
5. Create the bucket declared via `withBucket(...)`.
6. Expose the endpoint/credentials for the Java SDK to connect.

Do not assume `start()` also creates scope `sales`, collection `orders`, an index on `customer_id`, or fixture data. **`withBucket` only declares the bucket**; all remaining resources must be provisioned per test requirements.

### 3.2. Why Use getConnectionString Instead of Guessing IP/Port?

~~~java
String url = container.getConnectionString();
String username = container.getUsername();
String password = container.getPassword();
~~~

The Couchbase SDK connects across service/ports for KV, Query, and Index and relies on cluster topology discovery. Testcontainers maps container ports onto the host. **Never replace `getConnectionString()` with `localhost:8091` or `container.getHost() + ":8091"`**, because the UI/management port is not the full SDK connection configuration.

Do not print usernames, passwords, or connection strings unnecessarily to CI logs. When debugging, log server types/ports only after redacting sensitive values.

## 4. Pick the Right Services: KV Does Not Imply Query and Index

`CouchbaseService` provides values such as `KV`, `QUERY`, `INDEX`, `SEARCH`, `ANALYTICS`, and `EVENTING`. There is no need to enable all of them for a small suite.

| Test Scope | Minimum Services to Consider | Why |
| --- | --- | --- |
| SDK `get/insert/upsert/replace` | `KV` | Document-key reads/writes |
| Spring Data `findById` / `save` | `KV` (plus mapping) | Repository operates by key |
| Derived query `findByCustomerId` | `KV` + `QUERY` + `INDEX` | SQL++ requires Query and Index |
| SQL++ `CREATE INDEX`, `EXPLAIN` | `QUERY` + `INDEX` | DDL/queries and Index Service |
| Full-Text Search | `SEARCH` and related services | Not standard SQL++ indexes |
| Analytics/Eventing | `ANALYTICS` / `EVENTING` when tested | Extra resource cost and dedicated setup |

~~~java
CouchbaseContainer couchbase = new CouchbaseContainer(image)
    .withEnabledServices(
        CouchbaseService.KV,
        CouchbaseService.QUERY,
        CouchbaseService.INDEX)
    .withBucket(new BucketDefinition("shop_it"));
~~~

**Query Service and Index Service are separate services.** Enabling Query without Index prevents indexed SQL++ queries from running; enabling both services without creating a secondary index is also insufficient.

### 4.1. Memory Quotas and Docker Resources

Testcontainers' `CouchbaseContainer` exposes `withServiceQuota(CouchbaseService, int)` to tune service quotas. However, avoid setting every quota tiny just to make CI run: Couchbase enforces **minimums and total memory requirements** depending on Server version.

Example quota customization (values must be verified for your image):

~~~java
CouchbaseContainer couchbase = new CouchbaseContainer(image)
    .withEnabledServices(
        CouchbaseService.KV,
        CouchbaseService.QUERY,
        CouchbaseService.INDEX)
    .withServiceQuota(CouchbaseService.KV, 256)
    .withServiceQuota(CouchbaseService.INDEX, 256)
    .withBucket(new BucketDefinition("shop_it"));
~~~

The `256` MB value is an **API illustration**, not a guarantee for every Couchbase build. CI runners must have adequate CPU/RAM and disk; a container failing to bootstrap due to invalid quotas is not a repository defect.

### 4.2. BucketDefinition Is Not a Schema Migration

~~~java
BucketDefinition bucket = new BucketDefinition("shop_it");

CouchbaseContainer container = new CouchbaseContainer(image)
    .withBucket(bucket);
~~~

A bucket is the top-level document container; scopes and collections live inside it. `BucketDefinition` supports bucket options depending on the Testcontainers version, yet it never replaces SQL++/SDK migrations for creating collections and indexes.

**The existence of a real bucket does not prove Spring Data entities are using that bucket.** When integrating with Spring Boot, `spring.data.couchbase.bucket-name` must match it.

## 5. JUnit 5: @Testcontainers and @Container Lifecycle Management

In JUnit Jupiter, `@Testcontainers` activates the extension; `@Container` marks container fields managed by the extension.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class CouchbaseKvIT {

    @Container
    static final CouchbaseContainer COUCHBASE =
        new CouchbaseContainer(
            DockerImageName.parse("couchbase/server:community-7.2.5"))
            .withBucket(new BucketDefinition("shop_it"));

    @Test
    void containerHasAnAccessibleBucket() {
        Cluster cluster = Cluster.connect(
            COUCHBASE.getConnectionString(),
            COUCHBASE.getUsername(),
            COUCHBASE.getPassword());

        try {
            var collection = cluster.bucket("shop_it").defaultCollection();
            var result = collection.upsert(
                "it::smoke::" + java.util.UUID.randomUUID(),
                JsonObject.create().put("ok", true));
            // Real KV operation: Couchbase assigns a CAS token.
            org.junit.jupiter.api.Assertions.assertNotEquals(0L, result.cas());
        } finally {
            cluster.disconnect();
        }
    }
}
~~~

`Cluster` and `JsonObject` imports follow the SDK example in Section 3.

### 5.1. Static vs Instance Containers

| Field Type | Typical Lifecycle | Trade-off |
| --- | --- | --- |
| `static @Container` | One container per **test class** | Fewer bootstraps; test methods need isolation |
| Instance `@Container` | Fresh container per **test method** | Stronger isolation, but Couchbase startup is expensive |
| Single manual container across classes | Intentional sharing | Must manage Spring context cache, setup, and cleanup |
| `withReuse(true)` (experimental) | May keep container across runs where configured | Risk of stale data/resources; unsuitable as CI default |

**Do not enable parallel execution against a single static container without a keyspace/fixture isolation strategy.** Testcontainers' JUnit extension has constraints around parallel execution; if JUnit parallelism is enabled, verify lifecycles and prevent data collisions.

### 5.2. When Do You Need Manual start/stop?

When code does not use the JUnit extension, you can manage it directly:

~~~java
CouchbaseContainer couchbase = new CouchbaseContainer(image)
    .withBucket(new BucketDefinition("shop_it"));

try {
    couchbase.start();
    // Create Cluster, run tests...
} finally {
    couchbase.stop();
}
~~~

Never call `start()` again inside `@BeforeEach` when the container is already managed by `@Testcontainers`/`@Container`. When Spring caches an `ApplicationContext` across test classes, if the container stops after the first class while the cached context retains old connection details, the next class will connect to a closed port.

## 6. Integrating Spring Boot 4.x via @ServiceConnection

This is the convenient setup when your application uses Spring Boot **Service Connections**.

### 6.1. Example Entity: Inventory

~~~java
package com.example.shop.inventory;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class Inventory {

    @Id
    private String id;

    @Version
    private Long cas;

    @Field("available_units")
    private int availableUnits;

    protected Inventory() {}

    public Inventory(String id, int availableUnits) {
        if (id == null || id.isBlank() || availableUnits < 0) {
            throw new IllegalArgumentException("Invalid Inventory");
        }
        this.id = id;
        this.availableUnits = availableUnits;
    }

    public String getId() { return id; }
    public Long getCas() { return cas; }
    public int getAvailableUnits() { return availableUnits; }

    public void reserve(int count) {
        if (count <= 0 || count > availableUnits) {
            throw new IllegalArgumentException("Insufficient inventory");
        }
        availableUnits -= count;
    }
}
~~~

Repository:

~~~java
package com.example.shop.inventory;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface InventoryRepository
        extends CouchbaseRepository<Inventory, String> {
}
~~~

### 6.2. Complete Slice Test for KV + Raw JSON

The following example uses **Spring Boot 4.x + Testcontainers 2.x**. Imports match that pair; if using Boot 3.x, update `@DataCouchbaseTest` per Section 2.

~~~java
package com.example.shop.inventory;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;

import com.couchbase.client.java.Cluster;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.data.couchbase.test.autoconfigure.DataCouchbaseTest;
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
class InventoryRepositoryIT {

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

    @Autowired InventoryRepository repository;
    @Autowired Cluster cluster;

    @Test
    void savesAndReadsRealDocument() {
        String key = "it::inventory::" + UUID.randomUUID();

        try {
            repository.save(new Inventory(key, 15));
            Inventory loaded = repository.findById(key).orElseThrow();

            assertEquals(15, loaded.getAvailableUnits());

            var result = cluster.bucket("shop_it")
                .defaultCollection().get(key);

            assertEquals(15,
                result.contentAsObject().getInt("available_units"));
            assertFalse(result.contentAsObject().containsKey("id"));
            assertNotEquals(0L, result.cas());
        } finally {
            repository.deleteById(key);
        }
    }
}
~~~

**Why inspect the body via the SDK?** If the annotation had a typo like `@Field("availble_units")`, `repository.save` and `repository.findById` could **both** use the misspelled field and the round-trip would still PASS. The SDK assertion directly validates the JSON contract expected by other services.

### 6.3. What Does @ServiceConnection Provide?

Spring Boot detects `CouchbaseContainer` and supplies `CouchbaseConnectionDetails` to Couchbase auto-configuration, including the appropriate endpoints and credentials.

It **does not automatically**:

- Set `spring.data.couchbase.bucket-name` if the app has not declared a bucket.
- Create business scopes, collections, or indexes.
- Seed data or run migrations.
- Enable business services outside `@DataCouchbaseTest`.
- Guarantee readiness of newly created indexes.

If you combine `@ServiceConnection` with properties pointing at another cluster, understand **Spring Boot connection-details precedence**; never let tests pass against an unintended resource. When you want to pass properties manually, see Section 7.

## 7. Alternative: @DynamicPropertySource

For Spring Boot versions or setups not using `@ServiceConnection`, register container properties using `@DynamicPropertySource`.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class InventoryExplicitConnectionIT {

    @Container
    static final CouchbaseContainer COUCHBASE =
        new CouchbaseContainer(
            DockerImageName.parse("couchbase/server:community-7.2.5"))
            .withBucket(new BucketDefinition("shop_it"));

    @DynamicPropertySource
    static void couchbaseProperties(DynamicPropertyRegistry properties) {
        properties.add("spring.couchbase.connection-string",
            COUCHBASE::getConnectionString);
        properties.add("spring.couchbase.username",
            COUCHBASE::getUsername);
        properties.add("spring.couchbase.password",
            COUCHBASE::getPassword);
        properties.add("spring.data.couchbase.bucket-name",
            () -> "shop_it");
    }

    @Test
    void contextUsesExplicitCouchbaseDetails() {
        // Add real KV/Repository assertions as in Section 6.
    }
}
~~~

**Note:** `@SpringBootTest` is used here to illustrate registration independently of the test slice. If you only need the data layer, switch to `@DataCouchbaseTest` with the appropriate Boot-version import while keeping `@DynamicPropertySource`. Both approaches **do not need to be used together** in the same test class.

The property names above apply to Spring Boot 3.x/4.x accordingly; if the app uses custom configuration or multiple `Cluster` beans, verify which properties each bean consumes.

### 7.1. @ServiceConnection or @DynamicPropertySource?

| Criterion | `@ServiceConnection` | `@DynamicPropertySource` |
| --- | --- | --- |
| Connection wiring | Spring Boot infers from container type | Test registers each property |
| Conciseness | Less boilerplate | More verbose |
| Needs Boot Testcontainers support | Yes | Optional |
| Multi-cluster custom config | May require extra beans/config | More explicit |
| Bucket/schema resources | Still must be declared/provisioned | Still must be declared/provisioned |
| Debugging | Inspect Boot-created connection details | Inspect registry/property names |
| Common pitfall | Assuming the annotation creates buckets/indexes | Missing a property or using wrong profile |

**One clear source of connection details is better than two conflicting ones.** If a test has both the annotation and a property registry, verify which wins rather than assuming it works because the container started.

## 8. Named Scopes/Collections: Must Be Created Before Calling Repositories

In production, Inventory might live in:

~~~text
Bucket:     shop
Scope:      warehouse
Collection: inventories
Key:        inventory::coffee250
~~~

Tests can choose a dedicated bucket name:

~~~text
Bucket:     shop_it
Scope:      warehouse
Collection: inventories
Key:        it::inventory::<UUID>
~~~

Entity:

~~~java
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("warehouse")
@Collection("inventories")
public class Inventory {
    // Properties from Section 6 example.
}
~~~

**Only when the real scope and collection exist does the annotation have a target resource to use.** `withBucket(new BucketDefinition("shop_it"))` does not create `warehouse.inventories`.

### 8.1. Provisioning via the Couchbase Java SDK

A fixture setup holding administrative privileges:

~~~java
import com.couchbase.client.core.error.ScopeExistsException;
import com.couchbase.client.core.error.CollectionExistsException;
import com.couchbase.client.java.Bucket;

Bucket bucket = cluster.bucket("shop_it");
var manager = bucket.collections();

try {
    manager.createScope("warehouse");
} catch (ScopeExistsException alreadyExists) {
    // Allows fixture setup to be called multiple times.
}

try {
    manager.createCollection("warehouse", "inventories");
} catch (CollectionExistsException alreadyExists) {
    // Collection already exists: do not recreate.
}
~~~

In older SDKs, some versions use `CollectionSpec.create(...)`; modern 3.x SDKs provide the `createCollection(String scopeName, String collectionName)` overload. Choose the **API belonging to your project's SDK**.

On Couchbase Server, creating a collection can take time for the manifest to propagate to connected clients. **A successful create call does not mean every SDK operation immediately sees the collection on all nodes.**

### 8.2. Ensure Tests Do Not Accidentally Use the Default Collection

The SDK path must match the entity:

~~~java
var inventoryCollection = cluster.bucket("shop_it")
    .scope("warehouse")
    .collection("inventories");

var body = inventoryCollection.get(key).contentAsObject();
~~~

If the test still uses `bucket.defaultCollection().get(key)`, it is inspecting **a different keyspace**. The same key string can exist in both collections without conflict.

### 8.3. When Should Resources Be Provisioned?

| Setup Level | Pros | Risks |
| --- | --- | --- |
| Once in test class `@BeforeAll` | Easy to follow, low bootstrap count | Must ensure index/resource readiness |
| Shared fixture across a test suite | Reusable, lowers runtime | Must manage parallel test/data isolation |
| Dedicated CI migration script | Closer to production workflow | More complex CI setup |
| Per-test scope/collection creation | Strong isolation | Slow, quota-heavy, prone to leaked resources |

Separate **admin provisioning** from the **runtime principal** when testing RBAC. Always running tests with the container admin account does not prove the production app works under least privilege.

## 9. Indexes and Readiness: Container “Running” Is Not Enough

A test using key-based `findById` can PASS even before Query Service or Index Service is ready. However, a derived query:

~~~java
java.util.List<Inventory> findByAvailableUnits(int availableUnits);
~~~

usually requires SQL++ and a matching index.

### 9.1. Illustrative Index

~~~sql
CREATE INDEX ix_inventory_available
ON `shop_it`.`warehouse`.`inventories`(available_units);
~~~

Do not run queries filtering on `available_units` before provisioning the index. With Spring Data generated SQL++, type predicates can cause the planner to select a different index; verify the actual query with `EXPLAIN`.

### 9.2. Waiting for Cluster/Bucket and Collection

~~~java
import java.time.Duration;

cluster.waitUntilReady(Duration.ofSeconds(90));

var bucket = cluster.bucket("shop_it");
bucket.waitUntilReady(Duration.ofSeconds(90));
~~~

Waiting for cluster/bucket only checks SDK-level readiness; it does not mean **newly created secondary indexes are ONLINE**. For newly created collections, you can poll a safe KV operation (such as `exists` on a non-existent probe key) until the resource is usable, with a timeout and distinguishing “scope/collection not found” from permission errors.

Do not substitute `Thread.sleep(2000)`: index build and propagation times vary across laptops and CI runners depending on CPU/RAM and image.

### 9.3. Waiting for Index ONLINE

The Couchbase Java SDK provides `QueryIndexManager.watchIndexes`:

~~~java
import java.time.Duration;
import java.util.List;

import static com.couchbase.client.java.manager.query.WatchQueryIndexesOptions.watchQueryIndexesOptions;

cluster.queryIndexes().watchIndexes(
    "shop_it",
    List.of("ix_inventory_available"),
    Duration.ofSeconds(120),
    watchQueryIndexesOptions()
        .scopeName("warehouse")
        .collectionName("inventories")
);
~~~

If your SDK version changes overloads/options, consult its Javadoc. **When `watchIndexes` times out, fail the test/setup** rather than silently ignoring it and letting queries run unpredictably.

### 9.4. SQL++ Misses Mutations Immediately After Save: Index Consistency

KV can see new mutations before secondary indexes update. The SDK provides `QueryScanConsistency.REQUEST_PLUS`:

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryScanConsistency;

var result = cluster.query(
    """
    SELECT META(i).id AS docKey,
           i.available_units AS availableUnits
    FROM `shop_it`.`warehouse`.`inventories` AS i
    WHERE i.available_units = $available
    """,
    queryOptions()
        .parameters(JsonObject.create().put("available", 15))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
);
~~~

`REQUEST_PLUS` tells the query to wait for the index to catch up at query time, at the cost of higher latency. **Not every production query needs `REQUEST_PLUS`.** Tests must pick consistency matching the contract being verified; if eventual index consistency is part of the behavior under test, test the default mode too.

## 10. Integration Test for CRUD + Raw JSON + CAS

Once the container, Spring context, and keyspace are ready, tests should verify **real data**, not merely that a repository returns an object:

~~~java
@Test
void roundTripAndCas() {
    String key = "it::inventory::" + UUID.randomUUID();

    try {
        repository.save(new Inventory(key, 15));

        Inventory a = repository.findById(key).orElseThrow();
        Inventory b = repository.findById(key).orElseThrow();

        assertNotNull(a.getCas());
        assertEquals(a.getCas(), b.getCas());

        a.reserve(3);
        repository.save(a);

        b.reserve(2);

        assertThrows(
            org.springframework.dao.OptimisticLockingFailureException.class,
            () -> repository.save(b)
        );

        Inventory stored = repository.findById(key).orElseThrow();
        assertEquals(12, stored.getAvailableUnits());
    } finally {
        repository.deleteById(key);
    }
}
~~~

Correctness here relies on `@Version` and **two independent snapshots**. Reusing the same Java reference twice will not produce a stale CAS. Never assert CAS increments by 1: CAS is an opaque token issued by Couchbase.

### 10.1. Testing Reads of SDK-Written JSON

To verify **Spring Data's read path**:

~~~java
var collection = cluster.bucket("shop_it")
    .scope("warehouse")
    .collection("inventories");

String key = "it::import::" + UUID.randomUUID();

try {
    collection.insert(key,
        com.couchbase.client.java.json.JsonObject.create()
            .put("available_units", 17));

    Inventory loaded = repository.findById(key).orElseThrow();
    assertEquals(17, loaded.getAvailableUnits());
} finally {
    repository.deleteById(key);
}
~~~

This example requires an entity configured **with `@Scope/@Collection`** and an appropriately provisioned environment. If the mapper relies on `_class` type hints or subclasses, the SDK JSON must supply matching type metadata or the test must assert the expected contract error.

### 10.2. CouchbaseTemplate: Test the Actual Production Code Path

When production uses `CouchbaseTemplate`, repository tests cannot substitute for it:

~~~java
@Autowired
CouchbaseTemplate template;

// With entity and keyspace already configured:
Inventory loaded = template.findById(Inventory.class).one(key);
assertEquals(15, loaded.getAvailableUnits());
~~~

This illustrates the fluent API style of modern Spring Data Couchbase; exact methods depend on version. If production services override scopes/collections via the template, test that exact override path against a real server.

## 11. TTL/Expiry and the Couchbase Server Clock

Testcontainers does not turn Couchbase TTL into a mock Java clock. If the app uses `@Document(expiry = ...)` or SDK `InsertOptions.expiry(...)`, test against the real server.

~~~java
import java.time.Duration;
import java.util.UUID;

import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

var collection = cluster.bucket("shop_it").defaultCollection();
String key = "it::ttl::" + UUID.randomUUID();

collection.insert(
    key,
    com.couchbase.client.java.json.JsonObject.create()
        .put("purpose", "ttl-test"),
    insertOptions().expiry(Duration.ofSeconds(4))
);

assertTrue(collection.exists(key).exists());
~~~

Then poll with a timeout, e.g., using Awaitility:

~~~java
await()
    .atMost(Duration.ofSeconds(40))
    .pollInterval(Duration.ofMillis(300))
    .until(() -> !collection.exists(key).exists());
~~~

Never assert that the document disappears at the exact 4-second millisecond mark. Tests should verify:

- The document exists right after insert.
- It expires within an acceptable window.
- Whether bucket/collection `maxTTL` affects it.
- Whether `touchOnRead` or another mutation refreshes/preserves expiry.
- Update scenarios with `preserveExpiry` are verified separately.

### 11.1. Do Not Use a Long Production TTL in Short Tests

Suppose a real Cart has a 1-hour TTL. Policy unit tests can verify the intended configuration/constructor, while server expiry tests create a **test document or entity** with a few seconds' TTL rather than waiting a full hour. Never alter production TTL config across all tests just to run faster if doing so weakens policy checks or risks side effects outside test environments.

## 12. ReactiveCouchbaseRepository with the Same Container

The container is still **Couchbase Server**; reactive only changes how the Java client schedules I/O.

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveInventoryRepository
        extends ReactiveCouchbaseRepository<Inventory, String> {
}
~~~

Test with Reactor:

~~~java
import reactor.test.StepVerifier;

String key = "it::rx::" + UUID.randomUUID();

StepVerifier.create(
    reactiveRepository
        .save(new Inventory(key, 10))
        .flatMap(saved -> reactiveRepository.findById(saved.getId()))
)
    .assertNext(item -> assertEquals(10, item.getAvailableUnits()))
    .verifyComplete();

StepVerifier.create(reactiveRepository.deleteById(key))
    .verifyComplete();
~~~

Key reminders:

- A `Mono` typically **executes no I/O until subscribed**. Creating a publisher and ending the test verifies nothing.
- Reactive cleanup must also be subscribed/verified.
- `StepVerifier.withVirtualTime` does not fast-forward Couchbase TTL or index builds.
- Reactive starter/test dependencies and reactive repository/template beans must match your version; never assume every `@DataCouchbaseTest` auto-configures both blocking and reactive APIs.

When testing reactive CAS, use two independent publishers/reads and verify the exact error signal rather than swallowing exceptions with `onErrorResume`.

## 13. Container Lifecycle in Spring Contexts: Subtle Failures

A classic pitfall:

1. Class A creates static `CouchbaseContainer` and Spring context C.
2. JUnit finishes Class A; the extension stops the container.
3. Spring caches context C.
4. Class B with a similar configuration reuses C, whose connection details still point to the stopped port.

Remedies include:

- Keeping shared containers alive for the full lifetime of any shared context.
- Using one consistent context/lifecycle per test class when isolation is paramount.
- Avoiding Spring context caching configurations that conflict with container lifecycles.
- Using `@DirtiesContext` deliberately only when context closure is truly required—never scatter it everywhere and slow down the entire suite.
- If sharing a container across the whole suite, centralizing setup/teardown under a single fixture owner instead of letting individual classes stop it.

**Do not enable `withReuse(true)` just to trim CI startup time.** Reusable containers have specific constraints/support caveats and can retain stale state. Prioritize reproducibility and isolation first.

### 13.1. Container Start Timeouts and Diagnostics

Couchbase bootstrap consumes more resources than tiny services; when startup is slow, check first:

- Whether the Docker daemon is running and accessible.
- Whether the image matches the host CPU architecture.
- Whether Docker VM RAM/CPU/disk suffices for the enabled services/indexes.
- Whether bucket quotas and service quotas are valid.
- Whether container logs show bootstrap failures or resource-limit kills.
- Whether port mapping/networking and DNS work on the host.
- Whether CI is launching too many Couchbase containers concurrently.

Increase timeouts **only after** confirming legitimate slow bootstrap. Credential errors, invalid bucket definitions, or insufficient quotas should never be “fixed” by waiting longer.

## 14. CI: Resource Configuration and Fail-Fast Guards

A Couchbase test suite consumes more resources than plain JUnit unit tests.

| CI Resource | What to Ensure |
| --- | --- |
| Docker/container runtime | Daemon or approved Testcontainers-compatible runtime available |
| CPU/RAM | Enough for Couchbase KV/Query/Index plus the test JVM |
| Disk | Enough for image layers, data files, and index builds |
| Network | Able to pull images and reach host-mapped ports |
| Image/version | Pinned tag using company-approved registry/mirror |
| Test profile | Dedicated test bucket, zero production credentials |
| Timeouts | Finite and distinct for startup, index builds, and queries |
| Parallel jobs | Never share keys/buckets without isolation |
| Logs | Preserve setup error logs without leaking secrets/PII JSON |
| Gates | Integration tests skipped due to missing Docker **must not report as PASSED** |

If a developer laptop temporarily lacks Docker, you can clearly mark integration suites skipped in a local profile; **merge gates** or release gates must still execute all required tests for real.

### 14.1. Gradle Test Separation

Use naming conventions such as:

~~~text
*Test.java       -> domain/service unit tests
*IT.java         -> integration tests requiring Couchbase
*PerformanceIT  -> load/latency tests in dedicated environments
~~~

Configure Gradle test tasks/suites to run each tier at the appropriate cadence. Never use class-name filters to **accidentally exclude all `*IT` tests from CI** and then claim persistence was verified.

### 14.2. Never Connect to Production

A container test needs no production secrets. When using `@DynamicPropertySource`, pull endpoints from the container rather than falling back to `couchbases://production...` in `application-test.yml`.

Prefer adding a fail-fast guard checking bucket prefixes like `_it` or an explicit confirmation name, backed by CI network policies blocking production access. Tests running `deleteById`/`deleteAll` must be doubly certain they target an isolated cluster.

## 15. Common Errors When Initializing CouchbaseContainer

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `ClassNotFound: CouchbaseContainer` | Wrong Testcontainers 1.x/2.x module or missing dependency | Use matching artifacts and imports per BOM |
| `ClassNotFound: DataCouchbaseTest` | Boot 3.x import used on Boot 4.x (or vice versa) | Switch to matching test starter/package |
| `Could not find a valid Docker environment` | Container runtime missing or unauthorized | Provision runtime on laptop/CI; do not mark PASS |
| Container runs, SDK fails to connect | Wrong host/port or missing credentials | Use `getConnectionString/getUsername/getPassword` |
| Spring connects to unintended cluster | Multiple property sources overriding container details | Keep one source; verify active bucket/endpoint |
| Bucket not found | Forgot `withBucket` or mismatched bucket property | Align bucket name across container and Spring config |
| Scope/collection not found | Only bucket was created | Provision named resources and wait for manifest |
| Query service unavailable | Only KV enabled | Enable `QUERY`/`INDEX` per workload |
| `No index available` | Index missing or unsuitable | Provision index, check `EXPLAIN` and readiness |
| New index exists, query intermittently fails | Index not ONLINE yet | Use `watchIndexes`/bounded poll |
| KV sees document after save, SQL++ misses it | Index consistency lag | Use `REQUEST_PLUS` when test needs read-after-write |
| `@Service` not injected in slice | `@DataCouchbaseTest` narrows bean scanning | `@Import` required beans or use `@SpringBootTest` |
| Wrong JSON field despite PASS round-trip | Writer and reader share the same wrong mapping | Inspect raw JSON independently via SDK |
| CAS test throws no error | Not using two snapshots or missing `@Version` | Inspect metadata and actual write path |
| TTL test flaky | Fixed sleeps or ignoring server clock and `maxTTL` | Bounded polling and check expiry policy |
| Second test class fails after first class | Cached Spring context points to stopped container | Align lifecycle and context caching |
| Integration CI green despite container not running | Silent skip | Gate must flag missing execution evidence |
| Parallel tests delete each other's data | Key collisions or `deleteAll` | Use UUIDs, key-scoped cleanup, separate keyspaces |

## 16. Practice Exercise: Build ProductRepositoryIT with Proper Resources

**Context:** a Spring Data Couchbase project has:

~~~text
Bucket:      shop_it
Scope:       catalog
Collection:  products
Index:       ix_products_category on category
Document key: it::product::<UUID>
~~~

The `Product` entity has:

- `@Document`, `@Scope("catalog")`, `@Collection("products")`.
- `@Id String id`, `@Version Long cas`.
- `@Field("display_name") String displayName`.
- `@Field String category` and `@Field("price_vnd") long priceVnd`.

The repository exposes `findById` and `findByCategory`.

### 16.1. Requirements

1. Select the exact Gradle dependencies/imports for Boot 4 + Testcontainers 2.
2. Start a container with bucket `shop_it` and KV/QUERY/INDEX.
3. Combine `@ServiceConnection` with `@DataCouchbaseTest`.
4. Provision `catalog.products` and secondary index `ix_products_category`.
5. Wait until the index is ONLINE before running derived queries.
6. Test `save`/`findById` and verify `display_name` via SDK raw JSON.
7. Test querying by category with an appropriate consistency level.
8. Test two writers using stale CAS and clean up by key.
9. Explain why a single-node container is insufficient for testing failover.

### 16.2. Reference Solution: Initialization Sequence

~~~mermaid
flowchart TB
    A["JUnit @Testcontainers"] --> B["CouchbaseContainer(image)"]
    B --> C["withEnabledServices KV/QUERY/INDEX"]
    C --> D["withBucket shop_it"]
    D --> E["@ServiceConnection to Spring Boot"]
    E --> F["createScope catalog"]
    F --> G["createCollection products"]
    G --> H["CREATE INDEX ix_products_category"]
    H --> I["watchIndexes ONLINE"]
    I --> J["Seed Product with UUID key"]
    J --> K["KV / JSON / SQL++ / CAS assertions"]
    K --> L["Clean up exact key"]
~~~

### 16.3. Test Class Skeleton

~~~java
// Imports from the earlier examples targeting Boot 4 + Testcontainers 2.

@DataCouchbaseTest(properties =
    "spring.data.couchbase.bucket-name=shop_it")
@Testcontainers
class ProductRepositoryIT {

    @Container
    @ServiceConnection
    static final CouchbaseContainer couchbase =
        new CouchbaseContainer(
            DockerImageName.parse("couchbase/server:community-7.2.5"))
            .withEnabledServices(
                CouchbaseService.KV,
                CouchbaseService.QUERY,
                CouchbaseService.INDEX)
            .withBucket(new BucketDefinition("shop_it"));

    @Autowired ProductRepository repository;
    @Autowired Cluster cluster;

    @Test
    void persistsMappingInNamedCollection() {
        // 1. @BeforeAll or fixture created catalog.products.
        // 2. Save Product using a unique key.
        // 3. SDK reads shop_it.catalog.products raw body.
        // 4. Verify display_name, price_vnd, document key, and CAS.
        // 5. Clean up key in finally.
    }

    @Test
    void findsProductByCategoryWithReadyIndex() {
        // 1. Ensure ix_products_category is ONLINE.
        // 2. Insert Products across different categories.
        // 3. Run real query/repository with explicit consistency.
        // 4. Assert expected results and clean up.
    }
}
~~~

This is a **skeleton outlining the required steps**, not a complete runnable integration test. In a real project, implement fixture provisioning in `@BeforeAll`/dedicated test configuration with clear ownership and verified SDK API versions.

### 16.4. Self-Check Questions

1. **Is `CouchbaseContainer` a mock server?** No; it runs a real Couchbase Server inside a container.
2. **Does `withBucket` also create `catalog.products`?** No; it only provisions the bucket.
3. **Does `findById` require a secondary index?** No; it normally uses KV by key.
4. **Which additional services does `findByCategory` typically need?** Query/Index Services and a matching index.
5. **Does `@ServiceConnection` automatically pick `shop_it` as the bucket?** No; the bucket name must still be configured for Spring Data.
6. **Why is `getConnectionString()` required?** So the SDK uses the container's mapped endpoints/ports.
7. **When is a static `@Container` started/stopped?** Typically once per test class via the JUnit extension.
8. **Does `@DataCouchbaseTest` require a reachable Couchbase Server?** Yes, if tests execute real I/O.
9. **Should `Thread.sleep` replace `watchIndexes`?** No; real readiness checks with bounded timeouts are required.
10. **Why do two documents with the same key in different collections not collide?** Keys are scoped within each keyspace.
11. **Why is a Spring Data round-trip alone insufficient?** Both writer and reader could share the same wrong JSON field name.
12. **What does a CAS test require?** Two independent snapshots, version metadata, and final-state assertions.
13. **Does reactive cleanup execute if you discard an unsubscribed publisher?** Do not assume so; subscribe/verify it.
14. **Can a single-node container simulate production failover?** No.
15. **Why do tests need UUIDs/namespaces?** To prevent data collisions during parallel runs or retries.

## 17. Checklist Before Adding CouchbaseContainer to CI

- [ ] Align Boot/Data Couchbase/SDK/Testcontainers/Server versions via a compatibility matrix.
- [ ] Use the exact Testcontainers 1.x or 2.x artifacts and imports.
- [ ] Pin a Server image tag instead of `latest`.
- [ ] Ensure Docker runtime and image-pull permissions work in CI.
- [ ] Initialize `CouchbaseContainer` with explicit image, services, and `BucketDefinition`.
- [ ] Never rely on port 8091 for SDK connections; use container connection details.
- [ ] Pick either `@ServiceConnection` or `@DynamicPropertySource`; avoid conflicting settings.
- [ ] Set `spring.data.couchbase.bucket-name` to match the test bucket.
- [ ] Provision named scopes/collections/indexes beyond `withBucket`.
- [ ] Wait for cluster/bucket, collection manifest, and index readiness with timeouts.
- [ ] Inspect raw JSON, document keys, and CAS via the SDK to verify Spring Data mapping.
- [ ] Test KV and SQL++ separately, specifying query scan consistency.
- [ ] Use two real snapshots to verify optimistic locking.
- [ ] For TTL, use short expirations and server-clock polling.
- [ ] Ensure reactive tests subscribe to both I/O and cleanup.
- [ ] Use UUID keys and key-scoped cleanup instead of `deleteAll()` on shared resources.
- [ ] Keep container lifecycles consistent with Spring context caching and parallel execution.
- [ ] Never treat a single-node container as proof of multi-node failover/durability.
- [ ] Have CI explicitly report FAIL or SKIPPED when containers fail to start—never mark it PASS.

## Official References

- [Testcontainers for Java — Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/): `CouchbaseContainer`, `BucketDefinition`, SDK connections, and artifact coordinates.
- [Testcontainers 2.0.5 — CouchbaseContainer API](https://javadoc.io/static/org.testcontainers/testcontainers-couchbase/2.0.5/org/testcontainers/couchbase/CouchbaseContainer.html): `withEnabledServices`, `withServiceQuota`, `withBucket`, credentials.
- [Testcontainers — JUnit 5 Extension](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Testcontainers` and `@Container` lifecycle.
- [Spring Boot 4 — Data Couchbase Test Slice](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@DataCouchbaseTest` and data-layer beans.
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html): test slices and Boot 3.x packages.
- [Spring Boot — Testcontainers Support](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection` and `CouchbaseConnectionDetails`.
- [Couchbase Java SDK — Provisioning Cluster Resources](https://docs.couchbase.com/java-sdk/current/howtos/provisioning-cluster-resources.html): buckets/scopes/collections/indexes and resource management.
- [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html): connections and cluster/bucket readiness.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): `QueryOptions` and scan consistency.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Id`, `@Field`, `@Version`, and converters.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): KV access and attribute queries.
- [Project Reactor — StepVerifier](https://projectreactor.io/docs/test/release/reference/): testing reactive publishers.
