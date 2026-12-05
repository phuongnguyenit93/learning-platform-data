# Dynamic Connection Configuration and Cluster Readiness in Spring Data Couchbase Tests

## Learning Objectives

After this lesson, you will be able to:

1. Explain why test Couchbase endpoints, ports, usernames, passwords, and buckets should be supplied **dynamically**, never hardcoded.
2. Connect Spring Data Couchbase to `CouchbaseContainer` via `@DynamicPropertySource` or `@ServiceConnection`.
3. Distinguish between **Docker container started**, **Couchbase cluster ready**, **bucket/KV sockets ready**, **collection usable**, and **secondary index ONLINE**.
4. Use `Cluster.waitUntilReady`, `Bucket.waitUntilReady`, `WaitUntilReadyOptions`, and `watchIndexes` with bounded timeouts.
5. Write practical integration tests with repositories, `CouchbaseTemplate`, the SDK, JSON bodies, SQL++, and CAS.
6. Distinguish readiness failures from **query scan consistency**, especially for queries right after writing via secondary indexes.
7. Manage Spring context caching, container lifecycles, permissions, test isolation, and CI to avoid false-green or flaky tests.

This lesson belongs to the **Testing** chapter of the **SPRING_DATA_COUCHBASE** module, which builds the Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++, while addressing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs. Dynamic connection wiring is the foundational prerequisite for these data-semantics tests to actually hit the right resources.

> **Two separate responsibilities:** `@DynamicPropertySource` supplies **current connection details** to Spring. `waitUntilReady` waits for **SDK/service bootstrap**. Neither mechanism automatically provisions named collections, creates indexes, or guarantees SQL++ read-your-own-write.

## 1. The Problem: Containers Run on Non-Fixed Ports

Testcontainers launches a real Couchbase Server inside Docker. Docker can map different host ports on every test run:

~~~text
Run 1: Couchbase container -> host/mapped ports group A
Run 2: Couchbase container -> host/mapped ports group B
CI:    Docker-in-Docker or remote engine -> different host
~~~

If tests use fixed configuration:

~~~yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: Administrator
    password: password
  data:
    couchbase:
      bucket-name: shop
~~~

they might connect to a Couchbase installation on a developer's laptop instead of the container, or fail due to mismatched host/ports. Worse, a test that deletes data could accidentally target non-test resources.

**Rule:** endpoints and credentials must come from the **exact `CouchbaseContainer` instance** started by JUnit; the bucket must have a dedicated test name; and scopes/collections/indexes must be provisioned explicitly.

~~~mermaid
flowchart LR
    T["JUnit 5 / Testcontainers"] --> C["CouchbaseContainer"]
    C --> V["Connection string, username, password"]
    V --> D["@DynamicPropertySource"]
    D --> E["Spring Environment"]
    E --> S["Spring Data Couchbase / SDK"]
    S --> K["Bucket / Scope / Collection"]
    K --> R["Repository, Template, Query"]
~~~

### 1.1. Obtain Connections from the Container Instead of Guessing Ports

~~~java
String connectionString = couchbase.getConnectionString();
String username = couchbase.getUsername();
String password = couchbase.getPassword();
~~~

`getConnectionString` exposes the endpoint Testcontainers provides for the SDK, including required port mappings. Never build `localhost:8091` manually: port 8091 is typically the management API/UI port and does not replace the Testcontainers-provided SDK connection string.

Do not log passwords or credentials unnecessarily in CI logs. For debugging, log server type, test bucket name, and connection errors only after redacting sensitive fields.

## 2. Five Readiness Levels to Check

~~~mermaid
flowchart TB
    A["Docker process running"] --> B["Couchbase cluster initialized"]
    B --> C["SDK Cluster bootstrap ready"]
    C --> D["Bucket / KV sockets ready"]
    D --> E["Scope + Collection usable"]
    E --> F["Query Service ready"]
    F --> G["Index ONLINE"]
    G --> H["SQL++ visibility per chosen consistency"]
~~~

This diagram shows **checkable milestones**, not a strictly sequential internal chain. Query Service may initialize in parallel with KV, and indexes may be built after the SDK connects.

| Milestone | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| `container.isRunning()` | Docker process is running | Couchbase Server is serving KV/Query |
| `CouchbaseContainer.start()` completes | Testcontainers module startup/wait strategy succeeded | Custom indexes are ONLINE |
| `Cluster.connect(...)` returns | SDK Cluster object constructed | All sockets finished bootstrapping |
| `cluster.waitUntilReady` succeeds | Selected services reached desired state | Business collections/indexes exist |
| `bucket.waitUntilReady` succeeds | Bucket and KV sockets are ready | SQL++ has secondary indexes |
| `collection.exists(probeKey)` succeeds | Collection reachable via KV | Indexes caught up with recent writes |
| `watchIndexes` succeeds | Target indexes are ONLINE | Default queries immediately see recent writes |
| `REQUEST_PLUS` query returns | Query waited for index per requested scan consistency | All app queries default to that same consistency |

A passing KV `findById` test does not prove Query/Index Services are ready. Conversely, passing `cluster.waitUntilReady` does not guarantee the repository targets the right bucket/scope/collection.

## 3. Pick Compatible Library Versions

Primary examples use **Java 17+, Spring Boot 3.5.x, and Testcontainers 1.x**; for Spring Boot 4.x/Testcontainers 2.x, see the conversion table.

| Component | Boot 3.x / Testcontainers 1.x | Boot 4.x / Testcontainers 2.x |
| --- | --- | --- |
| Data starter | `spring-boot-starter-data-couchbase` | Same starter group |
| Boot test dependency | `spring-boot-starter-test` | `spring-boot-starter-data-couchbase-test` or matching module |
| Boot Testcontainers | `spring-boot-testcontainers` | `spring-boot-testcontainers` |
| Testcontainers Couchbase | `org.testcontainers:couchbase` | `org.testcontainers:testcontainers-couchbase` |
| Testcontainers JUnit | `org.testcontainers:junit-jupiter` | `org.testcontainers:testcontainers-junit-jupiter` |
| `@DataCouchbaseTest` import | `org.springframework.boot.test.autoconfigure.data.couchbase.DataCouchbaseTest` | `org.springframework.boot.data.couchbase.test.autoconfigure.DataCouchbaseTest` |
| `@DynamicPropertySource` | `org.springframework.test.context.DynamicPropertySource` | Same |

### 3.1. Sample Gradle Dependencies for Boot 3.5 / Testcontainers 1.x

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

For Testcontainers 2.x, swap the two artifacts per the table. Use an appropriate BOM and **align Testcontainers module versions**, never mixing 1.x and 2.x. Pin a project-compatible Couchbase Server image:

~~~java
DockerImageName image =
    DockerImageName.parse("couchbase/server:community-7.2.5");
~~~

`community-7.2.5` is simply a **pinned illustrative tag**, not a recommendation that every system use that version. Upgrade tests must pick tags within the real SDK/Server compatibility matrix.

## 4. Initializing CouchbaseContainer with the Right Bucket and Services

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

`BucketDefinition("shop_it")` creates the test bucket. It **does not create scope `sales`, collection `orders`, or index `ix_orders_customer`**.

| Test Needed | KV | QUERY | INDEX |
| --- | :---: | :---: | :---: |
| Key-based `get/insert/upsert` | Yes | Not required | Not required |
| Repository `save/findById` | Yes | Not required | Not required |
| SQL++ filtering by attributes | Yes | Yes | Yes |
| `CREATE INDEX` / `EXPLAIN` | Depends on op | Yes | Yes |
| CAS write conflict | Yes | Not required | Not required |
| TTL/expiry | Yes | Not required | Not required |

Enable only the services your tests use, but avoid omitting Query or Index when tests exercise repository derived queries. Couchbase needs adequate CPU/RAM and startup time for enabled services; startup timeouts are not always Spring Data bugs.

### 4.1. JUnit 5 Container Lifecycle Management

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class CouchbaseSmokeIT {
    @Container
    static final CouchbaseContainer COUCHBASE =
        new CouchbaseContainer(
            DockerImageName.parse("couchbase/server:community-7.2.5"))
            .withBucket(new BucketDefinition("shop_it"));

    @Test
    void example() {
        org.junit.jupiter.api.Assertions.assertTrue(COUCHBASE.isRunning());
    }
}
~~~

A `static @Container` is normally started once per class and stopped when the class finishes by the JUnit Jupiter Testcontainers extension. An instance `@Container` scopes lifecycle per test method, incurring much higher Couchbase bootstrap cost.

`assertTrue(isRunning())` is only a Docker-layer smoke check; **it is not a persistence integration test**. Add KV/query assertions to prove Spring Data/Couchbase actually work.

## 5. Which Properties Does DynamicPropertySource Supply?

Spring Boot 3.x uses these properties:

| Property | Supplier |
| --- | --- |
| `spring.couchbase.connection-string` | `COUCHBASE::getConnectionString` |
| `spring.couchbase.username` | `COUCHBASE::getUsername` |
| `spring.couchbase.password` | `COUCHBASE::getPassword` |
| `spring.data.couchbase.bucket-name` | `() -> "shop_it"` |

These are **Spring Boot property keys**, not Docker environment variables. Apps with custom `AbstractCouchbaseConfiguration` or multiple `Cluster` beans require separate verification because they may not consume this standard auto-configuration.

### 5.1. Static Method and Lazy Suppliers

~~~java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@DynamicPropertySource
static void couchbaseProperties(DynamicPropertyRegistry registry) {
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

Spring TestContext requires a `static` method accepting **one `DynamicPropertyRegistry` parameter**. `registry.add` accepts a `Supplier`, evaluated when the property is resolved. That avoids guessing container addresses before Docker allocates mapped ports.

`@DynamicPropertySource` only registers properties. It **does not start the container itself**. You still need `@Testcontainers`/`@Container` or a fixture calling `start()` before Spring resolves those properties.

### 5.2. Why Not Just Use @TestPropertySource?

`@TestPropertySource` works well for static values like feature flags or profile names, but cannot know dynamically mapped Docker ports. `@DynamicPropertySource` has **higher precedence than standard property sources**, including `@TestPropertySource`, environment variables, and Java system properties.

Consequently, a dynamic property with a **misspelled key** can leave Spring falling back to a default endpoint, whereas a **correct key** overrides static config. Always verify tests connect to the actual container rather than assuming so just because the Spring context started.

## 6. Sample Entity to Verify Real Connectivity

The retail app stores Order in test bucket `shop_it`, defaulting to `_default._default` in the first example.

~~~java
package com.example.shop.sales;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class Order {
    @Id private String id;
    @Version private Long cas;

    @Field("customer_id")
    private String customerId;

    @Field("total_amount_vnd")
    private long totalAmountVnd;

    @Field
    private String status;

    protected Order() {}

    public Order(String id, String customerId, long amount) {
        if (id == null || id.isBlank()
                || customerId == null || customerId.isBlank()
                || amount < 0) {
            throw new IllegalArgumentException("Invalid Order");
        }
        this.id = id;
        this.customerId = customerId;
        this.totalAmountVnd = amount;
        this.status = "DRAFT";
    }

    public String getId() { return id; }
    public Long getCas() { return cas; }
    public String getCustomerId() { return customerId; }
    public long getTotalAmountVnd() { return totalAmountVnd; }

    public void addAmount(long amount) {
        if (!"DRAFT".equals(status) || amount <= 0) {
            throw new IllegalStateException("Cannot edit Order");
        }
        totalAmountVnd = Math.addExact(totalAmountVnd, amount);
    }
}
~~~

~~~java
package com.example.shop.sales;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<Order, String> {

    // This derived query uses SQL++ on the customer_id field.
    List<Order> findByCustomerId(String customerId);
}
~~~

`@Id` is the document key, `@Version` is CAS metadata, and `@Field` defines JSON field names. Never assume the JSON body must contain `"id"` or `"cas"`.

## 7. Complete Integration Test: Dynamic Endpoint → Ready Bucket → JSON

The code below applies to **Spring Boot 3.5.x / Testcontainers 1.x**. For Boot 4.x, update test-slice imports and dependencies per the table.

~~~java
package com.example.shop.sales;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.UUID;

import com.couchbase.client.java.Cluster;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.couchbase.DataCouchbaseTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.couchbase.CouchbaseService;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@DataCouchbaseTest
@Testcontainers
class OrderConnectionIT {

    @Container
    static final CouchbaseContainer COUCHBASE =
        new CouchbaseContainer(DockerImageName.parse(
            "couchbase/server:community-7.2.5"))
            .withEnabledServices(
                CouchbaseService.KV,
                CouchbaseService.QUERY,
                CouchbaseService.INDEX)
            .withBucket(new BucketDefinition("shop_it"));

    @DynamicPropertySource
    static void register(DynamicPropertyRegistry registry) {
        registry.add("spring.couchbase.connection-string",
            COUCHBASE::getConnectionString);
        registry.add("spring.couchbase.username",
            COUCHBASE::getUsername);
        registry.add("spring.couchbase.password",
            COUCHBASE::getPassword);
        registry.add("spring.data.couchbase.bucket-name",
            () -> "shop_it");
    }

    @Autowired private Cluster cluster;
    @Autowired private OrderRepository orders;

    @Test
    void waitsThenReadsActualJson() {
        cluster.waitUntilReady(Duration.ofSeconds(60));
        cluster.bucket("shop_it")
            .waitUntilReady(Duration.ofSeconds(60));

        String key = "it::order::" + UUID.randomUUID();

        try {
            orders.save(new Order(key, "customer::u100", 350000));

            Order mapped = orders.findById(key).orElseThrow();
            assertEquals("customer::u100", mapped.getCustomerId());
            assertEquals(350000L, mapped.getTotalAmountVnd());

            var result = cluster.bucket("shop_it")
                .defaultCollection().get(key);
            var body = result.contentAsObject();

            assertEquals("customer::u100",
                body.getString("customer_id"));
            assertEquals(350000L,
                body.getLong("total_amount_vnd"));
            assertFalse(body.containsKey("id"));
            assertNotEquals(0L, result.cas());
        } finally {
            orders.deleteById(key);
        }
    }
}
~~~

This test proves **a real KV path**: Spring received the connection details, the entity was saved/loaded, and the SDK observed the right raw JSON and CAS. It is not a unit test or mock.

It **does not yet prove** named collection `sales.orders`, secondary indexes, transactions, or TTL; those require additional tests.

### 7.1. Why Use Spring's Cluster Bean?

`@Autowired Cluster cluster` injects the bean configured by Spring Boot from the dynamic properties. If you call `Cluster.connect` yourself with another URL, the test might silently talk to **two different clusters** without noticing.

Never call `disconnect()` on a Spring-managed `Cluster`; the Spring context manages its lifecycle. Only disconnect `Cluster` instances created and owned by a fixture itself.

## 8. @ServiceConnection: A Cleaner Alternative

If the project uses `spring-boot-testcontainers` and Spring Boot provides `CouchbaseConnectionDetails`, you can omit the `@DynamicPropertySource` method for endpoint/credentials:

~~~java
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;

@DataCouchbaseTest(properties =
    "spring.data.couchbase.bucket-name=shop_it")
@Testcontainers
class OrderServiceConnectionIT {

    @Container
    @ServiceConnection
    static final CouchbaseContainer COUCHBASE =
        new CouchbaseContainer(DockerImageName.parse(
            "couchbase/server:community-7.2.5"))
            .withBucket(new BucketDefinition("shop_it"));

    // @Autowired Cluster / OrderRepository / real @Test methods.
}
~~~

Spring Boot detects the container type and creates **connection details** for Couchbase auto-configuration, taking precedence over standard connection properties.

| Comparison Point | `@DynamicPropertySource` | `@ServiceConnection` |
| --- | --- | --- |
| Mechanism | TestContext receives `Supplier`s | Boot creates `ConnectionDetails` |
| Endpoint and credentials | Register each property | Detected from `CouchbaseContainer` |
| Bucket name | Configured separately | Still configured separately |
| Named scope/collection | Must provision | Must provision |
| Secondary indexes | Must create/wait | Must create/wait |
| Multiple custom Cluster beans | More explicit | May require custom bean |
| Best suited for | Explicit control over property values | Standard Boot auto-configuration |

**Never enable both** for the same connection string/credentials. Having two sources makes it hard to tell why auto-configuration chose one address over another.

### 8.1. Spring Boot 4.x

For Boot 4.x, the test slice import changes:

~~~java
import org.springframework.boot.data.couchbase.test.autoconfigure.DataCouchbaseTest;
~~~

Testcontainers 2.x uses `testcontainers-couchbase` and `testcontainers-junit-jupiter`. `@ServiceConnection` still means supplying endpoint/credentials—**it does not include provisioning business schemas**.

## 9. Cluster.waitUntilReady and Bucket.waitUntilReady

The Couchbase Java SDK bootstraps **lazily**. `Cluster.connect` constructs the object while connections open in the background. Readiness APIs let you wait proactively before the first operation.

~~~java
import java.time.Duration;

cluster.waitUntilReady(Duration.ofSeconds(60));

var bucket = cluster.bucket("shop_it");
bucket.waitUntilReady(Duration.ofSeconds(60));
~~~

Per the Couchbase Java SDK documentation, **Bucket-level wait additionally waits for KV data sockets**, beyond the Cluster-level readiness checks. Both take bounded timeouts.

### 9.1. When Do You Need WaitUntilReadyOptions?

~~~java
import java.time.Duration;
import com.couchbase.client.core.service.ServiceType;
import static com.couchbase.client.java.diagnostics.WaitUntilReadyOptions.waitUntilReadyOptions;

cluster.waitUntilReady(
    Duration.ofSeconds(60),
    waitUntilReadyOptions().serviceTypes(ServiceType.QUERY)
);
~~~

`serviceTypes(...)` lets you specify which services to wait for. If a suite only uses KV, `bucket.waitUntilReady` is the main check; if it needs SQL++, ensure Query Service is enabled and able to serve requests.

**Do not wait for `ServiceType.QUERY` when the container only enables KV and then blame Spring Data.** Provision the required services first.

When `serviceTypes` is omitted, the SDK applies its own defaults over available services; check your SDK version's details. Specify explicitly whenever a given service's readiness is a test requirement.

### 9.2. waitUntilReady Does Not Replace ping or KV Tests

~~~java
var ping = cluster.ping();
System.out.println(ping);
~~~

`ping` actively probes service reachability at the application layer; `diagnostics` primarily reports current SDK state. `waitUntilReady` handles bootstrap with a timeout. **Do not use a single `ping` result to conclude JSON mapping, collections, or indexes are right.**

| API | Purpose |
| --- | --- |
| `Cluster.connect` | Create SDK object and begin bootstrap |
| `cluster.waitUntilReady` | Wait for cluster services to reach desired state |
| `bucket.waitUntilReady` | Wait for bucket/KV readiness |
| `cluster.ping` | Actively check service reachability |
| `cluster.diagnostics` | Observe internal SDK state |
| `collection.get/exists` | Verify KV path to keyspace |
| `queryIndexes().watchIndexes` | Wait for secondary indexes ONLINE |

Do not treat `ClusterState`/CAS/tokens as simple numbers you can deduce from Java objects.

## 10. Named Scope/Collection: Business Resources Need Dedicated Provisioning

Suppose production Orders live in `shop.sales.orders`, while tests use `shop_it.sales.orders`.

The entity must declare:

~~~java
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("sales")
@Collection("orders")
public class Order {
    // Properties as in Section 6.
}
~~~

`withBucket(new BucketDefinition("shop_it"))` does not create `sales` and `orders`. Create them via SDK management:

~~~java
import com.couchbase.client.java.manager.collection.CollectionSpec;
import com.couchbase.client.core.error.ScopeExistsException;
import com.couchbase.client.core.error.CollectionExistsException;

var manager = cluster.bucket("shop_it").collections();

try {
    manager.createScope("sales");
} catch (ScopeExistsException alreadyExists) {
    // Allows re-running setup without losing data.
}

try {
    manager.createCollection(
        CollectionSpec.create("orders", "sales"));
} catch (CollectionExistsException alreadyExists) {
    // Collection already exists.
}
~~~

Collection management overloads vary across Java SDK versions; `CollectionSpec` matches SDK documentation. **Do not swallow every exception**, especially permission failures, wrong buckets, or network errors.

### 10.1. Waiting Until the Collection Accepts KV Operations

Even after `createCollection` succeeds, manifest propagation across system components can take time. **Poll a safe operation** until it succeeds or times out:

~~~java
import java.time.Duration;
import java.time.Instant;

var coll = cluster.bucket("shop_it")
    .scope("sales").collection("orders");

Instant deadline = Instant.now().plus(Duration.ofSeconds(30));

while (true) {
    try {
        coll.exists("it::readiness::probe"); // Key does not need to exist.
        break; // Request to collection succeeded.
    } catch (com.couchbase.client.core.error.CollectionNotFoundException ex) {
        if (Instant.now().isAfter(deadline)) {
            throw new IllegalStateException(
                "Collection not ready in time", ex);
        }

        try {
            Thread.sleep(200); // Delay between probe attempts.
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Interrupted while waiting for collection", interrupted);
        }
    }
}
~~~

The key difference is **checking the real condition on every attempt with a deadline**. It is nothing like `Thread.sleep(5000)` and assuming the resource is ready.

In production test helpers, you can use Awaitility or a retry utility, retrying only confirmed transient errors. On Authentication Failure or missing permissions to create collections, **fail fast**.

### 10.2. Provisioning Timing vs Spring Context Initialization

`@DataCouchbaseTest` normally loads the Spring context before test methods run. If a bean accesses a collection at startup, provisioning inside `@BeforeAll` **may run too late**.

Options:

- Provision resources in a fixture before any bean needs them.
- Use `@BeforeAll` when beans only touch collections after startup.
- Intentionally separate container/schema bootstrap from application context startup.
- Use a lifecycle-aware test initializer/configuration when projects are complex.

**Do not assume `@BeforeAll` always runs before Spring bean initialization.** Check your project's actual startup order.

## 11. Index ONLINE Is a Different Milestone from Query Service Ready

A derived query:

~~~java
List<Order> findByCustomerId(String customerId);
~~~

usually executes SQL++ against `customer_id`. It needs a suitable index:

~~~sql
CREATE INDEX ix_orders_customer
ON `shop_it`.`sales`.`orders`(customer_id);
~~~

Passing `cluster.waitUntilReady` does not imply `ix_orders_customer` exists or is ONLINE. Wait using `QueryIndexManager`:

~~~java
import java.time.Duration;
import java.util.List;
import static com.couchbase.client.java.manager.query.WatchQueryIndexesOptions.watchQueryIndexesOptions;

cluster.queryIndexes().watchIndexes(
    "shop_it",
    List.of("ix_orders_customer"),
    Duration.ofSeconds(90),
    watchQueryIndexesOptions()
        .scopeName("sales")
        .collectionName("orders")
);
~~~

`watchIndexes` **only watches already-created indexes**; it does not run `CREATE INDEX`. If index building fails, a timeout should FAIL setup/test with the underlying cause.

A temporary primary index just “to make queries run” can hide the lack of a secondary index that production genuinely needs. Use `EXPLAIN` to confirm the optimizer can leverage the candidate index for Spring Data's generated query (including any type predicate).

### 11.1. Do Not Confuse Query Readiness with Index Consistency

Couchbase KV can read a new document immediately after save, whereas SQL++ queries using secondary indexes may miss that mutation under default scan consistency.

SDK example verifying read-after-write:

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryScanConsistency;

var rows = cluster.query(
    """
    SELECT META(o).id AS docKey
    FROM `shop_it`.`sales`.`orders` AS o
    WHERE o.customer_id = $customerId
    """,
    queryOptions()
        .parameters(JsonObject.create()
            .put("customerId", "customer::u100"))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
).rowsAsObject();
~~~

`REQUEST_PLUS` waits for indexes to catch up to the query, at the trade-off of higher latency. It **does not create indexes** and cannot turn a disabled Query Service into a ready one.

If a test aims to verify a repository derived method works, invoke **that exact method** with the right configuration/consistency rather than only running a raw SDK query and assuming other paths work.

## 12. Spring TestContext Cache and Container Lifecycle

Spring TestContext caches `ApplicationContext` instances across tests with matching configuration. Meanwhile, JUnit's Testcontainers extension may stop a `static @Container` after each test class.

Risky scenario:

~~~text
Class A:
  Container A -> port A
  Spring context C -> connection details port A
  A PASSES, JUnit stops container A

Class B:
  Container B -> port B
  Spring may reuse context C if cache key matches
  C still holds SDK beans pointing to port A -> B FAILS
~~~

Whether this occurs depends on actual context configuration; not every suite triggers it. When multiple test classes inherit `@DynamicPropertySource` from a **base class** while dynamic values vary per subclass, Spring TestContext docs recommend considering `@DirtiesContext` to avoid unsafe reuse.

### 12.1. Proper Lifecycle Strategies

1. Share a container **with the same context lifecycle** across test classes under a clear owner.
2. If each class uses its own container, preserve matching context isolation.
3. Use `@DirtiesContext` selectively when a fresh context is required; never scatter it indiscriminately and slow down the suite.
4. Never manually stop a container managed by the Jupiter extension.
5. Do not enable Testcontainers reuse by default on CI without handling stale data/state.
6. Use unique UUIDs/prefixes for fixtures instead of `deleteAll` on shared collections.

### 12.2. Changing a Property Supplier Does Not Auto-Reconfigure Beans

~~~java
static String currentBucket;

@DynamicPropertySource
static void properties(DynamicPropertyRegistry registry) {
    registry.add("spring.data.couchbase.bucket-name",
        () -> currentBucket);
}
~~~

Mutating `currentBucket` between tests does not cause an already-created `CouchbaseTemplate` or repository bean to switch buckets automatically. Dynamic values are read when configuring beans; this is not a full Spring context hot-reload mechanism.

To test multiple buckets/contexts, use dedicated test configurations or explicit override APIs rather than mutating static fields.

## 13. Common Errors and How to Classify Them

| Symptom | Likely Failing Layer | Resolution |
| --- | --- | --- |
| Docker not found | Testcontainers runtime | Provide Docker/container runtime, check permissions |
| Container start timeout | Couchbase bootstrap | Docker RAM/CPU/disk, image, enabled services |
| `Cluster.connect` returns, KV times out | SDK bootstrap | `Cluster/Bucket.waitUntilReady`, mapped ports |
| Bucket not found | Resource provisioning | Match `BucketDefinition` with Spring bucket property |
| Scope/collection not found | Collection manifest/setup | Provision exact names and poll KV readiness |
| `No index available` | SQL++/index | Create matching index, inspect `EXPLAIN` |
| `watchIndexes` timeout | Index build | Index Service, index state, and memory quota |
| KV sees document, SQL++ misses it | Scan consistency | `REQUEST_PLUS` or appropriate consistency mechanism |
| Unauthorized/Authentication failure | Credentials/RBAC | Check principal and permissions; fail fast |
| A PASSES, B FAILS after container stop | Spring context cache | Align context–container lifecycles |
| Passes locally, FAILS in CI | Infrastructure/versions | Pin image, RAM/CPU, Docker runtime |
| Same test flips PASS/FAIL | Fixed sleep / race | Deadline-bounded readiness checks and isolation |
| Reactive query never executes | Unsubscribed publisher | `StepVerifier`/subscribe |
| Context loads, query fails | Missing index or bean config | Test real I/O and inspect specific logs |

**Do not fix every failure by increasing sleeps.** Determine whether Docker, SDK, bucket, collection, index, or consistency is the failing layer.

### 13.1. Keep Readiness Timeouts Separate

| Phase | Sample Timeout | Stop Condition |
| --- | --- | --- |
| Container bootstrap | Depends on image/resources | Startup strategy completes |
| Cluster wait | 60 seconds | Services reach desired state |
| Bucket wait | 60 seconds | Bucket/KV sockets ready |
| Collection probe | 30 seconds | KV probe avoids collection error |
| Index watch | 90 seconds | Indexes ONLINE |
| SQL++ query | Per test SLO | Query with matching consistency returns |

Numbers in this table are **not Couchbase defaults or SLOs**. They are illustrative examples so tests report distinct root causes per layer with finite timeouts.

## 14. CAS, TTL, Transactions, and Reactive After Readiness PASSES

Readiness only means services can accept operations. It **does not prove** correctness of the following features.

### 14.1. CAS @Version

~~~java
String key = "it::cas::" + UUID.randomUUID();

try {
    orders.save(new Order(key, "customer::u100", 100000));

    Order first = orders.findById(key).orElseThrow();
    Order stale = orders.findById(key).orElseThrow();

    first.addAmount(10000);
    orders.save(first);

    stale.addAmount(20000);
    assertThrows(
        org.springframework.dao.OptimisticLockingFailureException.class,
        () -> orders.save(stale));

    assertEquals(110000L,
        orders.findById(key).orElseThrow().getTotalAmountVnd());
} finally {
    orders.deleteById(key);
}
~~~

Load the two snapshots **separately**; CAS is an opaque token, so never assert “incremented by 1”. Retries must re-read and recompute business decisions rather than blindly re-saving stale objects.

### 14.2. TTL

~~~java
var collection = cluster.bucket("shop_it").defaultCollection();
String key = "it::ttl::" + UUID.randomUUID();

collection.insert(
    key,
    com.couchbase.client.java.json.JsonObject.create()
        .put("kind", "temporary"),
    com.couchbase.client.java.kv.InsertOptions.insertOptions()
        .expiry(Duration.ofSeconds(4))
);
~~~

Then poll with Awaitility/polling until `collection.exists(key).exists()` becomes false within a justified timeout. `Clock.fixed` or Reactor virtual time does not speed up the server clock. TTL can also be affected by `maxTTL` or touch/replace options.

### 14.3. Transactions

If business logic must update Order and Inventory atomically, test the **real configured Couchbase Transactions API or Spring transaction mechanism**, rather than inferring it from `waitUntilReady`. Create two documents, inject a deterministic workflow fault, and check commit/abort plus retry/idempotency. A single-node container does not fully simulate failover/quorum.

### 14.4. Reactive waitUntilReady Must Subscribe

~~~java
import reactor.test.StepVerifier;

StepVerifier.create(
    cluster.reactive()
        .waitUntilReady(Duration.ofSeconds(60))
).verifyComplete();

StepVerifier.create(
    cluster.bucket("shop_it")
        .reactive().waitUntilReady(Duration.ofSeconds(60))
).verifyComplete();
~~~

Merely constructing a `Mono<Void>` without subscribing does not mean readiness was awaited. Reactive repository `save()` and cleanup `deleteById()` also require subscription/verification. Reactor virtual time affects only pipeline schedulers, not Couchbase bootstrap/expiry clocks.

## 15. CI and Security: Dynamic Tests Still Need Guardrails

Before running the integration test suite:

- Provide Docker/container runtime and sufficient CPU/RAM/disk for Couchbase.
- Pin Server image, Java SDK, Spring Boot, and Testcontainers per your compatibility matrix.
- Use a dedicated bucket name like `shop_it`, never production credentials.
- Never fall back to a production URL when the container is unavailable.
- Assign a namespace or UUID to every test document.
- Clean up by key in `finally`/tearDown; avoid `deleteAll` on shared resources.
- Separate environment errors from data assertions.
- Report `SKIPPED` clearly when Docker is absent; required CI gates must never count skips as integration PASS.
- Never print passwords or raw PII JSON in logs.
- For parallel suites, ensure idempotent collection/index setup and aligned context/container lifecycles.

### 15.1. @DataCouchbaseTest Does Not Replace Resource Readiness

`@DataCouchbaseTest` configures the Spring Data slice and repositories—**it does not start Couchbase Server**. `@ServiceConnection` or `@DynamicPropertySource` supplies endpoints, not indexes or collections. `CouchbaseContainer` creates the server/bucket as configured, without knowing which business indexes are required.

A complete suite requires all steps:

~~~text
Container + connection details
  -> SDK Cluster/Bucket ready
  -> Scope/collection/index provisioned
  -> Index ONLINE
  -> Repository/Template/SDK assertions
  -> Cleanup and CI reporting
~~~

## 16. Practice Exercise: Testing shop_it.sales.orders in a Dynamic Environment

**Context:** an app stores Orders in `shop_it.sales.orders`, queries by `customer_id`, and uses `@Version`. Tests pass on a laptop, yet CI intermittently reports index not found or connection timeouts.

### 16.1. Tasks

1. Configure `CouchbaseContainer` with KV/QUERY/INDEX and bucket `shop_it`.
2. Use either `@DynamicPropertySource` or `@ServiceConnection` to provide endpoints and credentials.
3. Call `Cluster.waitUntilReady` and `Bucket.waitUntilReady`.
4. Provision scope `sales` / collection `orders` before any repository operation runs.
5. Poll the collection until a KV request succeeds.
6. Create `ix_orders_customer` and wait for the index to be ONLINE.
7. Save an Order with a UUID key; verify the JSON body via the SDK.
8. Run SQL++ with `REQUEST_PLUS` to read the newly written mutation.
9. Use two snapshots to test CAS conflict and verify final state.
10. Clean up by key and explain how to handle Spring context caching if multiple test classes use different containers.

### 16.2. Suggested Execution Flow

~~~mermaid
flowchart TB
    A["CouchbaseContainer"] --> B["DynamicPropertySource/ServiceConnection"]
    B --> C["Spring Cluster bean"]
    C --> D["Cluster.waitUntilReady"]
    D --> E["Bucket.waitUntilReady"]
    E --> F["createScope/createCollection"]
    F --> G["Collection KV probe"]
    G --> H["CREATE INDEX"]
    H --> I["watchIndexes ONLINE"]
    I --> J["Insert/Save Order"]
    J --> K["SDK raw JSON + Query REQUEST_PLUS"]
    K --> L["CAS assertions + cleanup"]
~~~

### 16.3. Test Skeleton Adding Named Collection

~~~java
// Annotate the Order entity with @Scope("sales") and @Collection("orders").
// Ensure the fixture provisions resources before the repository runs.

@DataCouchbaseTest
@Testcontainers
class SalesOrderIT {

    @Container
    static final CouchbaseContainer COUCHBASE =
        new CouchbaseContainer(DockerImageName.parse(
            "couchbase/server:community-7.2.5"))
            .withEnabledServices(
                CouchbaseService.KV,
                CouchbaseService.QUERY,
                CouchbaseService.INDEX)
            .withBucket(new BucketDefinition("shop_it"));

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry registry) {
        registry.add("spring.couchbase.connection-string",
            COUCHBASE::getConnectionString);
        registry.add("spring.couchbase.username",
            COUCHBASE::getUsername);
        registry.add("spring.couchbase.password",
            COUCHBASE::getPassword);
        registry.add("spring.data.couchbase.bucket-name",
            () -> "shop_it");
    }

    @Autowired Cluster cluster;
    @Autowired OrderRepository orders;

    // Provision sales.orders and ix_orders_customer
    // at the proper project lifecycle stage.
    // Each test uses a unique key + raw SDK read + cleanup.
}
~~~

This is an **intentional skeleton**; it does not yet create the index/collection or execute full assertions. When implementing, use proper fixture/setup to guarantee resources are provisioned before repository calls execute.

### 16.4. Self-Check Questions

1. **Does `Cluster.connect` wait for the entire SDK bootstrap to finish?** No; bootstrap can be lazy.
2. **Does `@DynamicPropertySource` start the Docker container automatically?** No.
3. **What is the bucket property key for Spring Data Couchbase?** `spring.data.couchbase.bucket-name`.
4. **Why avoid hardcoding `localhost:8091`?** Docker ports are dynamic, and 8091 is not a suitable SDK connection string.
5. **Does `@ServiceConnection` create indexes automatically?** No.
6. **What does `Bucket.waitUntilReady` add over cluster wait?** It waits for bucket/KV data sockets.
7. **Does `watchIndexes` run `CREATE INDEX` automatically?** No, it waits for already-created indexes to become ONLINE.
8. **Does an ONLINE index guarantee default queries immediately see newly saved documents?** No, scan consistency also applies.
9. **What is the trade-off of `REQUEST_PLUS`?** It can increase latency while waiting for indexes to catch up.
10. **What else may be needed after `createCollection`?** Waiting with a timeout until the collection manifest/KV path is usable.
11. **Why might a subsequent test class connect to a stopped port?** The Spring context cache does not align with container lifecycles.
12. **How many snapshots does a CAS test need?** Two independent snapshots loaded from the same version.
13. **Does a readiness `Mono` run automatically without subscribing?** Never assume so; use `StepVerifier`/subscribe.
14. **Should authentication failures be retried while waiting for a collection?** No; fail fast.
15. **Can CI report PASS when integration tests were skipped due to missing Docker?** No.

## 17. Implementation Checklist

- [ ] Pin compatible Spring Boot/Data Couchbase/SDK/Testcontainers/Server versions.
- [ ] Supply endpoints and credentials directly from `CouchbaseContainer`.
- [ ] Use either `@DynamicPropertySource` or `@ServiceConnection`, avoiding conflicting sources.
- [ ] Configure a dedicated test bucket matching `BucketDefinition`.
- [ ] Distinguish Docker process running from Couchbase SDK readiness.
- [ ] Call `Cluster.waitUntilReady` with a timeout; specify service types when needed.
- [ ] Call `Bucket.waitUntilReady` for bucket/KV bootstrap.
- [ ] Provision named scopes/collections and wait until the manifest is usable.
- [ ] Create query secondary indexes; call `watchIndexes` until ONLINE.
- [ ] Specify SQL++ scan consistency, using `REQUEST_PLUS` when read-after-write is required.
- [ ] Inspect raw JSON with the SDK to catch `@Field`, key, and CAS errors.
- [ ] Retry only recoverable readiness errors; avoid fixed sleeps instead of assertions.
- [ ] Align Spring context caching with container lifecycles across test classes.
- [ ] Use UUID/namespace keys and key-scoped cleanup; avoid `deleteAll`.
- [ ] Subscribe to both I/O and cleanup in reactive tests.
- [ ] Ensure CI has adequate resources, Docker runtime, and clear skip/fail reporting.
- [ ] Never connect to production clusters or use production credentials in tests.

## Official References

- [Spring Framework — @DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dynamicpropertysource.html): static methods, registry, lazy `Supplier`, and property precedence.
- [Spring Framework — Context Configuration with Dynamic Property Sources](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html): context caching and `@DirtiesContext` when dynamic sources vary.
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): cache keys and `ApplicationContext` lifecycle.
- [Spring Boot — Testcontainers Service Connections](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`, `CouchbaseConnectionDetails`, and connection-detail precedence.
- [Spring Boot 3.5 — Auto-configured Data Couchbase Tests](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html): `@DataCouchbaseTest` in Boot 3.x.
- [Spring Boot 4.x — Auto-configured Data Couchbase Tests](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): module/import in Boot 4.x.
- [Testcontainers for Java — Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/): `CouchbaseContainer`, `BucketDefinition`, and connection details.
- [Testcontainers for Java — JUnit Jupiter](https://java.testcontainers.org/test_framework_integration/junit_5/): container lifecycle.
- [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html): Cluster/Bucket bootstrap and `waitUntilReady`.
- [Couchbase Java SDK — WaitUntilReadyOptions](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/diagnostics/WaitUntilReadyOptions.html): service types and desired state.
- [Couchbase Java SDK — Provisioning Cluster Resources](https://docs.couchbase.com/java-sdk/current/howtos/provisioning-cluster-resources.html): scope/collection/index management and `watchIndexes`.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): `QueryOptions` and scan consistency.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Id`, `@Field`, `@Version`.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): KV and query methods.
