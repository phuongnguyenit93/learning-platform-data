# Testing TTL, Durability, and Index Update Lag in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **document TTL/expiry**, **mutation durability**, and **secondary index synchronization lag**: three independent properties that cannot be verified by a single assertion.
2. Write TTL integration tests using the Couchbase Java SDK with `InsertOptions.expiry(Duration)`, inspect expiry metadata, and **poll until the document is genuinely no longer accessible via KV**.
3. Test TTL policies across `replace`, `touch`, `getAndTouch`, `preserveExpiry`, and bucket/collection `maxTTL`; avoid confusing “reading a document” with “extending its lifetime”.
4. Apply `@Document(expiry = ...)` or `expiryExpression` in Spring Data Couchbase and separate mapping tests from server TTL tests.
5. Contrast regular writes with synchronous durable writes (`MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, `PERSIST_TO_MAJORITY`), tying requirements to replica topology and bucket type.
6. Design tests proving a **durable write was acknowledged by the server**, without mistaking a single-node container for multi-replica failover or data protection.
7. Measure **KV-to-index visibility lag** and test SQL++ with `NOT_BOUNDED`, `REQUEST_PLUS`, and `consistentWith(MutationState)` when mutation tokens are available.
8. Design accurate assertions for updates, deletes, expiry, index ONLINE status, query scan consistency, and timeout/ambiguous outcomes.
9. Manage Testcontainers, scopes/collections/indexes, isolated per-test data, cleanup, CI metrics, SLOs, and a hands-on exercise.

This lesson belongs to the **Testing** chapter of the **SPRING_DATA_COUCHBASE** module, focusing on building the Couchbase data access layer with Spring Data document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries, alongside buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs for performance, consistency, and operability.

> **Core contract:** `KV get` seeing a mutation right after write **does not prove** secondary indexes updated; `REQUEST_PLUS` waiting for indexes **does not turn a regular write into a durable write**; and a successful durable write **does not make a document immune to TTL**.

## 1. Three Axes That Must Never Be Conflated

Suppose a retail app stores cart documents in Couchbase:

~~~json
{
  "cart_id": "cart::u100",
  "customer_id": "u100",
  "state": "ACTIVE",
  "amount_vnd": 250000
}
~~~

The document carries a TTL, mutations request durability, and a secondary index on `customer_id`, `state` finds active carts.

| Mechanism | Question It Answers | What It **Does Not** Guarantee |
| --- | --- | --- |
| **TTL/expiry** | How long is the document valid on the Server clock? | Data replicated or query indexes synchronized |
| **Durability** | What replication/persistence level must the Server acknowledge before reporting success? | Document lives forever or query indexes caught up |
| **Index freshness** | Which KV mutations has SQL++/Index Service reflected? | Write durability, TTL deadline, or multi-doc transactions |
| **CAS** | Was the mutation written against the right document version? | Replica durability or query scan consistency |
| **Transactions** | Did multiple mutations commit/abort per protocol? | HTTP/Kafka side effects or infinite TTL |

A cart write can be durably acknowledged and still **expire right on TTL**; `findById` may see an update while `findByState` (SQL++) under default consistency still reads stale index state.

~~~mermaid
flowchart LR
    A["Application / Spring Data"] --> B["KV write with expiry + durability"]
    B --> C["Couchbase active/replica copies"]
    C --> D["KV get / exists"]
    C --> E["Index Service ingestion"]
    E --> F["SQL++ query"]
    C --> G["Server expiry / logical removal"]
    G --> E
~~~

**Couchbase physical cleanup can be asynchronous**: an expired document can become unreadable via KV before physical cleanup/index sync finishes. Never base tests on when compaction reclaims bytes from disk.

## 2. Building a Reproducible Integration Environment

Primary Java examples use **Java 17+, Spring Boot 3.5.x, Testcontainers 1.x, and Couchbase Java SDK 3.x**. When upgrading to Spring Boot 4.x/Testcontainers 2.x, select matching release artifacts/imports and align via a single BOM.

| Component | Spring Boot 3.x / Testcontainers 1.x | Boot 4.x / Testcontainers 2.x |
| --- | --- | --- |
| Data starter | `spring-boot-starter-data-couchbase` | Corresponding Couchbase data starter |
| Boot test | `spring-boot-starter-test` | `spring-boot-starter-data-couchbase-test` or matching test module |
| Boot Testcontainers | `spring-boot-testcontainers` | `spring-boot-testcontainers` |
| Testcontainers Couchbase | `org.testcontainers:couchbase` | `org.testcontainers:testcontainers-couchbase` |
| Testcontainers JUnit | `org.testcontainers:junit-jupiter` | `org.testcontainers:testcontainers-junit-jupiter` |
| `@DataCouchbaseTest` import | `org.springframework.boot.test.autoconfigure.data.couchbase.DataCouchbaseTest` | `org.springframework.boot.data.couchbase.test.autoconfigure.DataCouchbaseTest` |

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:couchbase'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.awaitility:awaitility'
    testImplementation 'io.projectreactor:reactor-test'
}
~~~

Pin the Server image per your project's compatibility matrix. Example:

~~~java
DockerImageName image =
    DockerImageName.parse("couchbase/server:community-7.2.5");
~~~

This tag is only a **pinned illustrative version**, not mandatory or the latest release. Never use `latest` for reproducible regression suites.

### 2.1. Example Resource Model

~~~text
Bucket:       shop_it
Scope:        commerce
Collection:   carts
Index:        ix_carts_run_state
Index fields: test_run_id, state, customer_id
Document keys: it::<runId>::cart::active-a
              it::<runId>::cart::active-b
              it::<runId>::cart::expired-c
              it::<runId>::cart::durable-d
~~~

Use a dedicated bucket `shop_it`; keys and `test_run_id` carry each test case's `runId`, preventing queries from counting data from concurrent tests.

### 2.2. Container with KV, Query, and Index Services

~~~java
import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.couchbase.CouchbaseService;
import org.testcontainers.utility.DockerImageName;

static final CouchbaseContainer COUCHBASE =
    new CouchbaseContainer(
        DockerImageName.parse("couchbase/server:community-7.2.5"))
        .withEnabledServices(
            CouchbaseService.KV,
            CouchbaseService.QUERY,
            CouchbaseService.INDEX)
        .withBucket(new BucketDefinition("shop_it"));
~~~

| Test | KV | QUERY | INDEX |
| --- | :---: | :---: | :---: |
| TTL via `get/exists` | Yes | Not required | Not required |
| Durability on `insert/replace` | Yes | Not required | Not required |
| SQL++ on JSON fields | Yes | Yes | Yes |
| Index build/wait | May be needed | Yes | Yes |
| Derived repository query | Yes | Yes | Yes |

`withBucket` does not create `commerce.carts` or secondary indexes. Do not enable Query/Index if a suite only needs KV, and do not omit them when testing query latency.

### 2.3. Spring Boot Test Slice Providing Connection Details

~~~java
import org.springframework.boot.test.autoconfigure.data.couchbase.DataCouchbaseTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@DataCouchbaseTest(properties =
    "spring.data.couchbase.bucket-name=shop_it")
@Testcontainers
class CartLifetimeIT {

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

    // @Autowired CartRepository / CouchbaseTemplate...
    // Resource fixture must create commerce.carts before test I/O.
}
~~~

`@ServiceConnection` configures endpoints and credentials from the container; **the bucket name must still be declared**. With `@DynamicPropertySource` instead, register `spring.couchbase.connection-string`, `username`, `password`, and `spring.data.couchbase.bucket-name` via suppliers from **this exact container**; never duplicate both mechanisms.

`@DataCouchbaseTest` does not start a Server or provision indexes. If the app has a startup bean accessing a collection during context load, `@BeforeAll` runs too late; use a fixture/initializer executing before that bean performs I/O.

## 3. Provisioning Scope, Collection, and Index in the Right Keyspace

Example using Couchbase Java SDK 3.x:

~~~java
import com.couchbase.client.core.error.ScopeExistsException;
import com.couchbase.client.core.error.CollectionExistsException;
import com.couchbase.client.java.manager.collection.CollectionSpec;

cluster.waitUntilReady(Duration.ofSeconds(60));
var bucket = cluster.bucket("shop_it");
bucket.waitUntilReady(Duration.ofSeconds(60));

var collections = bucket.collections();

try {
    collections.createScope("commerce");
} catch (ScopeExistsException alreadyExists) {
    // Idempotent setup.
}

try {
    collections.createCollection(
        CollectionSpec.create("carts", "commerce"));
} catch (CollectionExistsException alreadyExists) {
    // Collection already exists.
}
~~~

After `createCollection`, the SDK may not immediately see the new collection manifest. Use a deadline-bounded KV probe (e.g., `collection.exists("it::readiness::probe")`) until the collection is usable. **Never swallow all `RuntimeException`s**; permission/quota/wrong-bucket errors must fail fast, retrying only transient propagation errors.

### 3.1. Create Indexes Only When Needed by SQL++ Tests

Expected SQL++ query:

~~~sql
SELECT META(c).id AS documentKey,
       c.test_run_id, c.state, c.customer_id
FROM `shop_it`.`commerce`.`carts` AS c
WHERE c.test_run_id = $runId
  AND c.state = $state;
~~~

Candidate index:

~~~sql
CREATE INDEX ix_carts_run_state
ON `shop_it`.`commerce`.`carts`(
    test_run_id, state, customer_id
);
~~~

Java SDK:

~~~java
import java.util.List;
import static com.couchbase.client.java.manager.query.CreateQueryIndexOptions.createQueryIndexOptions;
import static com.couchbase.client.java.manager.query.WatchQueryIndexesOptions.watchQueryIndexesOptions;

var indexes = cluster.queryIndexes();

indexes.createIndex(
    "shop_it",
    "ix_carts_run_state",
    List.of("test_run_id", "state", "customer_id"),
    createQueryIndexOptions()
        .scopeName("commerce")
        .collectionName("carts")
        .ignoreIfExists(true)
);

indexes.watchIndexes(
    "shop_it",
    List.of("ix_carts_run_state"),
    Duration.ofSeconds(90),
    watchQueryIndexesOptions()
        .scopeName("commerce")
        .collectionName("carts")
);
~~~

`watchIndexes` only waits for an already-created index to reach ONLINE; it does not create indexes. `ignoreIfExists(true)` only ignores name collisions, **without verifying the existing index has matching fields and order**. In shared environments, verify metadata via `getAllIndexes` / `system:indexes` and `EXPLAIN` when needed. Avoid creating a primary index to mask missing secondary indexes.

### 3.2. Do Not Confuse Index ONLINE with Index Freshness

~~~text
T0: CREATE INDEX completes
T1: watchIndexes ONLINE
T2: KV insert document
T3: NOT_BOUNDED query right after insert

At T3:
  Index may be ONLINE yet not yet reflect mutation T2.
~~~

Index readiness is an **infrastructure** condition. Index freshness is a **per-request data-consistency** condition. Test both separately.

## 4. TTL Is Document Expiry Metadata

TTL (time to live) defines when a document expires. Couchbase supports setting expiry:

- Per `insert`, `upsert`, `replace`, or mutation supporting expiry options.
- Per bucket/collection `maxTTL`, if configured on the resource.
- Via Spring Data Couchbase `@Document(expiry=...)` or `expiryExpression`.
- Via expiry-updating operations such as `touch` and `getAndTouch`.

TTL applies to the **entire document**, never automatically giving individual array elements independent expirations.

### 4.1. Expiration Timing and Precision

When the SDK receives `Duration.ofSeconds(6)`, it passes that expiry policy to the Server. **Never** assume the document disappears at exactly 6,000 ms on the test runner's clock:

- Account for network/clock skew and when the Server received the mutation.
- Couchbase may round according to expiry resolution units.
- Upon expiry, KV reads can return not-found while physical cleanup/secondary index removal occurs asynchronously afterward.
- Batch cleanup and compaction are not conditions tests should synchronize on.
- Java/Reactor fake clocks **do not fast-forward the Couchbase Server clock**.

Use `System.nanoTime()` to measure elapsed time from SDK acknowledgment (monotonic clock) and poll with a deadline; never use `LocalDateTime.now()` to assert millisecond precision.

### 4.2. TTL Differs from CAS and Durability

A document with a 6-second TTL and `MAJORITY` durable write can:

1. Be acknowledged durably per quorum settings.
2. Be read back via KV immediately afterward.
3. Expire properly when TTL elapses.
4. Disappear from SQL++ results once Index Service processes the expiration.


## 5. Testing Real TTL with the Couchbase Java SDK

The Couchbase Java SDK accepts expiry on `insert`/`upsert` and expiry-capable mutations.

### 5.1. Creating a Document with TTL and Reading Expiry Metadata

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;
import static com.couchbase.client.java.kv.GetOptions.getOptions;
import static org.junit.jupiter.api.Assertions.*;

import com.couchbase.client.java.json.JsonObject;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;

var collection = cluster.bucket("shop_it")
    .scope("commerce").collection("carts");

String key = "it::" + UUID.randomUUID() + "::cart::ttl";

collection.insert(
    key,
    JsonObject.create()
        .put("state", "ACTIVE")
        .put("amount_vnd", 250000L),
    insertOptions().expiry(Duration.ofSeconds(8))
);

var result = collection.get(key, getOptions().withExpiry(true));

assertEquals("ACTIVE",
    result.contentAsObject().getString("state"));
assertTrue(result.expiryTime().isPresent());

Instant serverExpiry = result.expiryTime().orElseThrow();

// Assert a reasonable range rather than expecting exact
// test-machine current time + 8 seconds.
assertTrue(serverExpiry.isAfter(Instant.now().minusSeconds(2)));
~~~

Only `GetOptions.withExpiry(true)` requests expiry metadata; regular GETs omit it. `GetResult.expiryTime()` returns `Optional<Instant>`. An application JSON field like `expires_at` **is not** server-enforced expiry metadata.

### 5.2. Wait for Expiration via Real Condition Polling, Not Fixed Sleeps

~~~java
import static org.awaitility.Awaitility.await;

await()
    .atMost(Duration.ofSeconds(30))
    .pollInterval(Duration.ofMillis(200))
    .until(() -> !collection.exists(key).exists());

assertFalse(collection.exists(key).exists());
~~~

A sound test picks a TTL long enough for the document to exist immediately after creation, paired with an observation deadline generously longer than the TTL. `Thread.sleep(8000)` followed by a single assert flakes under slow CI; `Clock.fixed`/Reactor virtual time does not accelerate the server clock.

### 5.3. Complete Test with Cleanup

~~~java
@Test
void expiresDocumentAccordingToServerTtl() {
    String key = "it::" + UUID.randomUUID() + "::cart::ttl";

    try {
        collection.insert(key,
            JsonObject.create().put("state", "ACTIVE"),
            insertOptions().expiry(Duration.ofSeconds(8)));

        assertTrue(collection.exists(key).exists());

        var current = collection.get(
            key, getOptions().withExpiry(true));
        assertTrue(current.expiryTime().isPresent());

        await().atMost(Duration.ofSeconds(30))
            .pollInterval(Duration.ofMillis(200))
            .until(() -> !collection.exists(key).exists());

        assertFalse(collection.exists(key).exists());
    } finally {
        if (collection.exists(key).exists()) {
            collection.remove(key);
        }
    }
}
~~~

If the document expires between `exists` and `remove`, `DocumentNotFoundException` can occur. Cleanup fixtures should tolerate expected not-found while still surfacing real errors (authorization/network). Never call `deleteAll()` on collections shared across tests.

### 5.4. Do Not Wait for Physical Compaction

Once KV `exists(key)` returns `false` after expiry, the test has verified the document is **no longer accessible under the KV contract**. There is no need to inspect disk files or immediate tombstone cleanup. Verifying SQL++ no longer returns an expired document is a **separate index visibility test**.

## 6. Testing TTL on Document Updates or Extensions

A common bug happens when an app calls `replace` to update session state and accidentally alters the expiry deadline—or when a handler calls `getAndTouch` where business rules require a fixed deadline.

### 6.1. Preserving Original Expiry with preserveExpiry

~~~java
import static com.couchbase.client.java.kv.GetOptions.getOptions;
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

String key = "it::" + UUID.randomUUID() + "::cart::preserve";
var collection = cluster.bucket("shop_it")
    .scope("commerce").collection("carts");

try {
    collection.insert(key,
        JsonObject.create().put("state", "ACTIVE"),
        insertOptions().expiry(Duration.ofSeconds(20)));

    Instant before = collection.get(
        key, getOptions().withExpiry(true))
        .expiryTime().orElseThrow();

    collection.replace(key,
        JsonObject.create().put("state", "CHECKED"),
        replaceOptions().preserveExpiry(true));

    Instant after = collection.get(
        key, getOptions().withExpiry(true))
        .expiryTime().orElseThrow();

    assertTrue(Math.abs(
        Duration.between(before, after).toMillis()) <= 2000);
} finally {
    if (collection.exists(key).exists()) {
        collection.remove(key);
    }
}
~~~

`preserveExpiry(true)` instructs the Server to **keep the current expiry** rather than resetting or extending the deadline. Compare timestamps before and after within a reasonable tolerance, and never assume SDK `get` automatically extends lifetime.

### 6.2. Sliding Expiration Requires getAndTouch or touch

~~~java
var touched = collection.getAndTouch(
    key, Duration.ofSeconds(30));
~~~

`getAndTouch` reads the body and updates the expiration time in one operation. For **sliding expiration** sessions, that may be the intended behavior. For OTPs or invitation links requiring a **fixed deadline**, it would be a security/domain bug because every check extends validity.

### 6.3. TTL Mutation Matrix

| Operation | Purpose | What the Test Must Verify |
| --- | --- | --- |
| Insert with `expiry` | Set initial deadline | Metadata holds expiry; KV eventually returns not-found |
| Plain GET | Read only | Does not extend deadline automatically |
| Replace + `preserveExpiry(true)` | Update body, keep deadline | Before/after expiry remains equivalent |
| Replace without preserve | Per policy/options, may reset expiry | Test the exact production code path |
| `getAndTouch` / `touch` | Extend TTL | New deadline is later |
| Remove | Explicit delete | Key is gone |
| Resource `maxTTL` | Caps effective TTL | Deadline obeys resource policy |

**A TTL test checking only expiration after insert will not catch an update bug that resets TTL.** Write dedicated tests for every critical write path.

## 7. Bucket/Collection maxTTL and Relative vs Absolute Expiry

Buckets and collections can configure **`maxTTL`**. When enforced by the Server, the SDK-supplied expiry **cannot automatically be assumed to be the effective TTL**. For instance, if the app requests 30 minutes while the collection caps `maxTTL` at 10 minutes, tests must verify **actual metadata** against the resource policy.

### 7.1. Verify Actual Policy Instead of Guessing

1. Provision bucket/collection with expected TTL settings.
2. Inspect resource configuration if the test depends on `maxTTL`.
3. Insert a document with expiry.
4. Read expiry metadata via `withExpiry(true)`.
5. Assert the effective deadline matches the resource policy.
6. Poll KV until the document disappears.

Avoid reusing shared staging/production clusters with differing `maxTTL` settings as a “standard fixture”. A test passing on machine A can fail in CI if resource settings diverge.

### 7.2. Duration and Instant

~~~java
// Relative expiry:
insertOptions().expiry(Duration.ofMinutes(10));

// Absolute expiry:
insertOptions().expiry(Instant.now().plusSeconds(600));
~~~

Modern SDKs support `Duration` within documented bounds (typically under 50 years) and `Instant` for an absolute timestamp. Never manually apply the legacy “over 30 days equals Unix timestamp” integer rule when the SDK accepts `Duration` and `Instant`.

### 7.3. Server Clock and Precision

`Duration.ofSeconds(8)` specifies a Server-managed duration. Observed timing shifts due to network, scheduler, expiry granularity, and test call duration. `System.nanoTime()` fits JVM elapsed measurements; never use `LocalDateTime.now()` as a millisecond-exact benchmark for Server TTL.


## 8. TTL with Spring Data Couchbase Entities

Spring Data Couchbase supports expiry through `@Document` mapping metadata. This is an **application mapping layer**, distinct from directly passing `InsertOptions.expiry` in the Java SDK.

### 8.1. @Document(expiry = N)

~~~java
package com.example.shop.commerce;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Field;

@Document(expiry = 10)
@Scope("commerce")
@Collection("carts")
public class TemporaryCart {
    @Id
    private String id;

    @Version
    private Long cas;

    @Field("customer_id")
    private String customerId;

    @Field
    private String state;

    protected TemporaryCart() {}

    public TemporaryCart(String id, String customerId) {
        this.id = id;
        this.customerId = customerId;
        this.state = "ACTIVE";
    }

    public String getId() { return id; }
    public Long getCas() { return cas; }
    public String getCustomerId() { return customerId; }
    public String getState() { return state; }
}
~~~

`@Document(expiry = 10)` configures a 10-second lifetime in Spring Data mapping. `@Version Long` maps CAS metadata; never equate CAS with TTL or `schema_version`.

### 8.2. Repository Test: Write via Spring Data, Inspect Expiry via SDK

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

interface TemporaryCartRepository
        extends CouchbaseRepository<TemporaryCart, String> {}

@Test
void springDataDocumentExpiryReachesTheServer() {
    String key = "it::" + UUID.randomUUID() + "::cart::spring-ttl";

    var collection = cluster.bucket("shop_it")
        .scope("commerce").collection("carts");

    try {
        temporaryCarts.save(
            new TemporaryCart(key, "customer::u100"));

        var result = collection.get(
            key, getOptions().withExpiry(true));

        assertEquals("ACTIVE",
            result.contentAsObject().getString("state"));
        assertEquals("customer::u100",
            result.contentAsObject().getString("customer_id"));
        assertTrue(result.expiryTime().isPresent());

        await().atMost(Duration.ofSeconds(30))
            .pollInterval(Duration.ofMillis(250))
            .until(() -> temporaryCarts.findById(key).isEmpty());
    } finally {
        if (temporaryCarts.existsById(key)) {
            temporaryCarts.deleteById(key);
        }
    }
}
~~~

This is an integration test of **Spring Data mapping → Couchbase Server**. It does not prove SQL++ `Repository.findByCustomerId` already removed the index entry upon expiry; test query index removal separately.

### 8.3. expiryExpression from Spring Properties

~~~java
@Document(expiryExpression = "${shop.cart.expiry-seconds}")
@Scope("commerce")
@Collection("carts")
public class ConfiguredCart {
    @Id String id;
    // ...
}
~~~

Example test property configuration:

~~~properties
shop.cart.expiry-seconds=10
~~~

`expiryExpression` resolves property-source placeholders; check behavior on your project's Spring Data version. When changing values between contexts, never assume a cached `ApplicationContext` hot-reloads all mapping metadata. Use a separate context or explicit runtime TTL injection.

### 8.4. Expiry on Save/Update Must Follow the Real Path

If the repository re-saves a `TemporaryCart` entity, Spring Data may re-apply the expiry mapping on the new mutation. For a **fixed original deadline**, verify the application does not reset TTL when updating carts. Testing `@Document(expiry=10)` and SDK `replaceOptions().preserveExpiry(true)` covers two distinct contracts; neither substitutes for the other.

### 8.5. @Document durabilityLevel Is a Separate Setting

In supporting Spring Data Couchbase releases, `@Document` also offers `durabilityLevel`/`durabilityExpression`. Example:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

@Document(
    expiry = 10,
    durabilityLevel = DurabilityLevel.MAJORITY)
@Scope("commerce")
@Collection("carts")
public class DurableTemporaryCart {
    @Id private String id;
    // ...
}
~~~

However, testing this annotation must check **effective durability and topology**, not merely reading JSON back via the repository. TTL still expires the document on deadline even when the write requested a strong durability level.

## 9. Durable Writes: What Must Be Acknowledged Before Reporting Success?

A regular KV write is normally acknowledged once the active node accepts the mutation in memory; from there, Couchbase replicates and persists asynchronously. A synchronous durable write requires the Server to satisfy a specific **durability level** before acknowledging.

| Level | Primary Condition | Trade-off |
| --- | --- | --- |
| Regular / no durability requested | Active node received mutation in memory | Low latency, no quorum guarantee |
| `MAJORITY` | Majority of copies per bucket replica topology received it in memory | Typically higher latency than regular |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | Majority in memory + active node flushed to disk | Active disk flush latency |
| `PERSIST_TO_MAJORITY` | Majority persisted/synced to disk | Strongest guarantee of the three |
 
`MAJORITY_AND_PERSIST_TO_ACTIVE` and `PERSIST_TO_MAJORITY` require disk-backed buckets (unavailable on Ephemeral buckets lacking disk persistence). When bucket-level minimum durability and SDK options differ, the Server enforces the **stronger requirement**, not automatically the caller-supplied one.

### 9.1. Replica Count Determines Majority

| Bucket Replicas | Number of Copies | Majority Requires |
| --- | ---: | ---: |
| 0 | 1 active | 1 Data node |
| 1 | 1 active + 1 replica | 2 Data nodes |
| 2 | 1 active + 2 replicas | 2 Data nodes |
| 3+ | Synchronous durability unsupported in this config | — |

With a **single-Data-node** Testcontainers setup, a bucket must have `numReplicas=0` for `MAJORITY` to succeed on that single node. With 1 replica and no second node, durable writes fail with `DurabilityImpossibleException`.

**Important:** `MAJORITY` on one node with zero replicas **does not prove** mutations replicate across nodes. It only proves the Server acknowledged under the conditions permitted by a single-node topology.

### 9.2. Read Bucket Settings Before Running Tests

~~~java
int replicas = cluster.buckets()
    .getBucket("shop_it").numReplicas();

assertEquals(0, replicas,
    "Single-node test bucket must have 0 replicas " +
    "so durable writes are feasible");
~~~

This is a **single-node fixture guard**, not a production rule. Production runs 1–2 replicas with enough Data nodes for quorum; testing real multi-node failover/persistence requires a multi-node cluster.

### 9.3. Durability Does Not Replace CAS or Multi-Document Transactions

A mutation with `DurabilityLevel.MAJORITY` does not check expected CAS automatically. If two writers read the same document and both `upsert` stale data, durability only confirms **each write** met its replication requirement—it does not stop lost updates.

Similarly, two sequential durable writes on two keys **do not become an atomic transaction**. For workflows committing/aborting multiple documents together, use Couchbase Transactions or an appropriate consistency pattern and test it separately.

## 10. Durable Writes with the SDK and Verifying Outcomes

The Java SDK supports durability on mutation options:

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutationResult;

MutationResult inserted = collection.insert(
    "it::durable::example",
    JsonObject.create().put("state", "CONFIRMED"),
    insertOptions().durability(DurabilityLevel.MAJORITY)
);

assertNotEquals(0L, inserted.cas());
~~~

In real tests, use `UUID` keys with cleanup rather than hardcoding keys on shared collections. `MutationResult.cas()` is the CAS token of the new version, **not proof of how many copies were written**. Server acknowledgment under the configured mutation/bucket durability requirement is the proof a durable write completed.

### 10.1. Standalone Integration Test for Majority

~~~java
@Test
void acknowledgesMajorityDurableWrite() {
    String key = "it::" + UUID.randomUUID() + "::cart::durable";

    var collection = cluster.bucket("shop_it")
        .scope("commerce").collection("carts");

    try {
        int replicas = cluster.buckets()
            .getBucket("shop_it").numReplicas();
        assertEquals(0, replicas);

        MutationResult result = collection.insert(
            key,
            JsonObject.create()
                .put("state", "CONFIRMED")
                .put("amount_vnd", 500000L),
            insertOptions()
                .durability(DurabilityLevel.MAJORITY)
        );

        assertNotEquals(0L, result.cas());

        // KV read verifies the actual written body/mutation.
        var stored = collection.get(key).contentAsObject();
        assertEquals("CONFIRMED", stored.getString("state"));
        assertEquals(500000L, stored.getLong("amount_vnd"));
    } finally {
        if (collection.exists(key).exists()) {
            collection.remove(key);
        }
    }
}
~~~

This proves a **durable insert with `MAJORITY` was accepted by the fixture Server** and the body was persisted properly. It **does not** prove survival if this single node dies with unrecoverable disk loss.

### 10.2. Exercising Each Durability Level by Bucket Type

~~~java
var regular = collection.upsert(
    keyA, JsonObject.create().put("level", "regular"));

var majority = collection.upsert(
    keyB, JsonObject.create().put("level", "majority"),
    upsertOptions().durability(DurabilityLevel.MAJORITY));

var persistedActive = collection.upsert(
    keyC, JsonObject.create().put("level", "active-disk"),
    upsertOptions().durability(
        DurabilityLevel.MAJORITY_AND_PERSIST_TO_ACTIVE));

var persistedMajority = collection.upsert(
    keyD, JsonObject.create().put("level", "majority-disk"),
    upsertOptions().durability(
        DurabilityLevel.PERSIST_TO_MAJORITY));
~~~

This is an **illustration**: tests must allocate 4 namespaced keys, ensure a Couchbase (non-Ephemeral) bucket and eligible topology, and clean up afterward. If the bucket is Ephemeral, do not run disk-persistence durability levels.

### 10.3. Do Not Assert Every Durable Write Is Slower Than Every Regular Write

Durable writes generally add replication/persistence latency, yet an individual sample can be skewed by network jitter, disk caching, or OS scheduling. Never write:

~~~java
assertTrue(durableLatencyNanos > regularLatencyNanos);
~~~

on single mutation pairs. Measuring throughput or p95/p99 requires warmup, many iterations, isolated data, and representative workloads and cluster topology; see the measurement section near the end of this lesson.

## 11. Failures and Ambiguous Outcomes of Durable Mutations

Durable writes can encounter:

- **Durability impossible**: replica/topology config cannot reach quorum.
- **Sync write in progress**: document currently has a pending synchronous write; competing mutations must follow SDK retry/error policies.
- **Timeout / ambiguous outcome**: client lacks sufficient proof whether the write committed.
- **Authentication/RBAC or bucket error**: configuration issue, not contention.
- **CAS mismatch**: when the mutation carries a CAS condition; this is distinct from durability errors.

### 11.1. Why Blind Retry on Ambiguous Outcome Is Dangerous

~~~text
Client sends INSERT/UPSERT with Majority.
Server may have committed the mutation.
Response is lost or times out at the client.
Client does not know whether the mutation committed.
~~~

If the request carries business effects like decrementing inventory, re-issuing it blindly risks duplicate side effects. Use an **idempotency key**, read/reconcile state, and classify outcomes by SDK exception. With `insert` using a deterministic document key tied to an operation ID, a duplicate key error can signal the write may already exist; still inspect **payload and state** rather than mistaking an unrelated key collision for success.

### 11.2. Negative Durability Tests Need a Separate Environment

If you intentionally provision a single-node bucket with 1 replica to test `DurabilityImpossible`, keep it in a **negative topology test** separate from tests expecting durable writes to succeed. Run it in its own fixture, assert the exact exception class/cause, and check state per SDK guarantees.

**Never forcibly stop the container mid-mutation and assert “data definitely rolled back”**: on network drop, outcomes can be ambiguous; without a fault-injection harness, operation markers, and reconciliation, the test cannot assert a deterministic post-state.

### 11.3. Never Treat Read-Back as Independent Proof of Durability


## 12. Why Can Secondary Indexes Lag Behind KV?

Couchbase KV acknowledges mutations in Data Service, while secondary indexes for SQL++ update asynchronously via Index Service ingestion pipelines. Once KV succeeds, the index **might not yet contain the new version**.

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant KV as KV Service
    participant IX as Index Service
    participant Q as Query Service
    T->>KV: INSERT state=ACTIVE
    KV-->>T: success + CAS + mutation token (if enabled)
    Note over KV,IX: Asynchronous index ingestion
    T->>Q: Query NOT_BOUNDED
    Q->>IX: Scan current index
    IX-->>Q: May not see mutation yet
    T->>Q: Query REQUEST_PLUS / consistentWith
    Q->>IX: Wait for index to catch up per request
    Q-->>T: Results per chosen consistency
~~~

Index lag has no fixed constant; it varies with load, vBucket/partition counts, document sizes, disk/network I/O, Index Service CPU, index builds, and concurrent queries.

### 12.1. Three Index Scan Consistency Modes

| Mode | Semantics | When to Test |
| --- | --- | --- |
| `NOT_BOUNDED` (default) | Uses current index state without waiting for new mutations | Eventual visibility, lag measurement |
| `REQUEST_PLUS` | Waits for index to catch up to the request's scan consistency | Read-after-write on SQL++ |
| `consistentWith(MutationState)` | Waits for specific mutation tokens | Read-your-own-writes for recent writes |

`REQUEST_PLUS` and `consistentWith` can increase query latency, and **neither** makes mutations more durable or extends TTL.

### 12.2. Index ONLINE Differs from Index Freshness

`watchIndexes` confirms an index is built and ONLINE. Afterward, each new KV mutation still takes non-zero time to ingest. Tests must verify **both conditions**: index readiness before running tests, and scan consistency catching up to required mutations.

### 12.3. Parameterized Sample Query

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryScanConsistency;

String selectByRunAndState = """
    SELECT META(c).id AS documentKey
    FROM `shop_it`.`commerce`.`carts` AS c
    WHERE c.test_run_id = $runId
      AND c.state = $state
    ORDER BY META(c).id
    """;

var result = cluster.query(
    selectByRunAndState,
    queryOptions()
        .parameters(JsonObject.create()
            .put("runId", runId)
            .put("state", "ACTIVE"))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
);
~~~

`test_run_id` isolates documents to this specific test case; never scan the entire collection and pick up leftovers from other runs. Queries reference physical JSON field names rather than Java camelCase in raw SQL++.

## 13. Testing REQUEST_PLUS to Read Newly Inserted Mutations

~~~java
@Test
void requestPlusReturnsJustInsertedKey() {
    String runId = UUID.randomUUID().toString();
    String key = "it::" + runId + "::cart::active";

    var collection = cluster.bucket("shop_it")
        .scope("commerce").collection("carts");

    try {
        collection.insert(key,
            JsonObject.create()
                .put("test_run_id", runId)
                .put("state", "ACTIVE")
                .put("customer_id", "customer::u100"));

        var rows = cluster.query(
            selectByRunAndState,
            queryOptions()
                .parameters(JsonObject.create()
                    .put("runId", runId)
                    .put("state", "ACTIVE"))
                .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
        ).rowsAsObject();

        assertEquals(1, rows.size());
        assertEquals(key, rows.get(0).getString("documentKey"));
    } finally {
        if (collection.exists(key).exists()) {
            collection.remove(key);
        }
    }
}
~~~

This tests **SQL++ consistency**. Prerequisites: Query/Index Services enabled, matching index created and ONLINE. If the query fails with `No index available`, fix index provisioning rather than extending sleeps.

When querying through a derived Spring Data repository method, annotate it with `@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)`. Note that entity queries may inject a `_class` type filter, so raw SDK seeds lacking type metadata might not match repository queries. Seed via the repository when testing derived methods, and use raw SDK queries when measuring index ingestion directly.

## 14. AT_PLUS: Waiting Only for Known Mutations

For read-your-own-writes tied to a specific mutation, the SDK supports `QueryOptions.consistentWith(MutationState)`.

~~~java
import com.couchbase.client.java.query.MutationState;
import com.couchbase.client.java.kv.MutationResult;

MutationResult write = collection.upsert(
    key, JsonObject.create()
        .put("test_run_id", runId)
        .put("state", "ACTIVE")
        .put("customer_id", "customer::u100"));

var token = write.mutationToken().orElseThrow(
    () -> new IllegalStateException(
        "Mutation token unavailable in this fixture"));

MutationState state = MutationState.from(token);

var rows = cluster.query(
    selectByRunAndState,
    queryOptions()
        .parameters(JsonObject.create()
            .put("runId", runId)
            .put("state", "ACTIVE"))
        .consistentWith(state)
).rowsAsObject();

assertEquals(1, rows.size());
assertEquals(key, rows.get(0).getString("documentKey"));
~~~

Mutation tokens are metadata returned by the SDK/Server when enabled. Never silently fall back to `NOT_BOUNDED` if a token is missing when the test requires explicit consistency. Across multiple mutations on different vBuckets, aggregate **all relevant tokens** using your version's `MutationState` API.

**Never pass conflicting `scanConsistency(REQUEST_PLUS)` and `consistentWith(state)` on the same query.** Pick one strategy per test case, as they wait on different scopes.

## 15. Measuring Index Visibility Lag Without Forcing the First Query to Miss

To measure how long until a `NOT_BOUNDED` query sees a mutation:

~~~text
tWriteAck = nanoTime immediately after KV INSERT succeeds
tVisible  = nanoTime on first NOT_BOUNDED query containing the key
Observed lag = tVisible - tWriteAck
~~~

Observed time includes query/network overhead and polling intervals, not solely internal Index Service processing.

### 15.1. Poll Until NOT_BOUNDED Sees the Key

~~~java
@Test
void eventuallyIndexesWriteWithoutRequestPlus() {
    String runId = UUID.randomUUID().toString();
    String key = "it::" + runId + "::cart::index-lag";

    var collection = cluster.bucket("shop_it")
        .scope("commerce").collection("carts");

    try {
        collection.insert(key,
            JsonObject.create()
                .put("test_run_id", runId)
                .put("state", "ACTIVE")
                .put("customer_id", "customer::u100"));

        long writeAckNanos = System.nanoTime();

        await()
            .atMost(Duration.ofSeconds(30))
            .pollInterval(Duration.ofMillis(200))
            .until(() -> cluster.query(
                selectByRunAndState,
                queryOptions()
                    .parameters(JsonObject.create()
                        .put("runId", runId)
                        .put("state", "ACTIVE"))
                    .scanConsistency(
                        QueryScanConsistency.NOT_BOUNDED)
            ).rowsAsObject().stream().anyMatch(row ->
                key.equals(row.getString("documentKey"))));

        long observedLagMs = Duration.ofNanos(
            System.nanoTime() - writeAckNanos).toMillis();

        System.out.println(
            "Observed index visibility lag (ms): " + observedLagMs);
    } finally {
        if (collection.exists(key).exists()) {
            collection.remove(key);
        }
    }
}
~~~

**Never assert that the first `NOT_BOUNDED` query must return empty.** Under light server load, Index Service can catch up before the first query fires. Both “seen immediately” and “seen later” satisfy eventual consistency. Use a finite deadline, record measurements, and investigate when exceeding SLOs.

### 15.2. Why Measurements Are Only Approximations

Polling every 200 ms gives coarse granularity; query latency, JVM scheduling, and network RTT add to the measurement. To measure percentiles properly:

- Warm up the SDK/query path and exclude index creation from lag measurements.
- Seed hundreds of mutations with isolated keys/`runId`s.
- Measure KV ack → first query visibility per sample using a monotonic clock.
- Report N, min/p50/p95/p99/max, polling interval, and concurrency.
- Prevent other suites from writing to the same keyspace during benchmarks.
- Monitor CPU/RAM/disk/index backlog and DCP ingestion.
- Keep `request_plus_query_latency` separate from `not_bounded_first_visibility`.
- Never enforce a rigid millisecond threshold on shared/unstable laptops or CI runners.

`REQUEST_PLUS` can respond slowly because the query waits for index catch-up plus plan execution. The latency of a `REQUEST_PLUS` query does not equal pure index lag.

## 16. Testing UPDATE and DELETE Must Check Both Old and New Entries

### 16.1. UPDATE ACTIVE → CHECKED_OUT

~~~java
@Test
void requestPlusReflectsIndexedFieldChange() {
    String runId = UUID.randomUUID().toString();
    String key = "it::" + runId + "::cart::updated";
    var collection = cluster.bucket("shop_it")
        .scope("commerce").collection("carts");

    try {
        collection.insert(key, JsonObject.create()
            .put("test_run_id", runId)
            .put("state", "ACTIVE")
            .put("customer_id", "customer::u100"));

        collection.upsert(key, JsonObject.create()
            .put("test_run_id", runId)
            .put("state", "CHECKED_OUT")
            .put("customer_id", "customer::u100"));

        var active = cluster.query(selectByRunAndState,
            queryOptions()
                .parameters(JsonObject.create()
                    .put("runId", runId)
                    .put("state", "ACTIVE"))
                .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
        ).rowsAsObject();

        var checkedOut = cluster.query(selectByRunAndState,
            queryOptions()
                .parameters(JsonObject.create()
                    .put("runId", runId)
                    .put("state", "CHECKED_OUT"))
                .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
        ).rowsAsObject();

        assertTrue(active.isEmpty());
        assertEquals(1, checkedOut.size());
        assertEquals(key,
            checkedOut.get(0).getString("documentKey"));
    } finally {
        if (collection.exists(key).exists()) collection.remove(key);
    }
}
~~~

**Verify both that the old status disappears and the new status appears.** Never conclude index-update correctness just because `findById` by key returns the updated body.

### 16.2. DELETE and Index Removal

~~~java
collection.remove(key);
assertFalse(collection.exists(key).exists());

await()
    .atMost(Duration.ofSeconds(30))
    .pollInterval(Duration.ofMillis(250))
    .until(() -> cluster.query(
        selectByRunAndState,
        queryOptions()
            .parameters(JsonObject.create()
                .put("runId", runId)
                .put("state", "ACTIVE"))
            .scanConsistency(QueryScanConsistency.NOT_BOUNDED)
    ).rowsAsObject().isEmpty());
~~~

This tests **secondary index removal latency** after KV delete; the query still requires an isolated `runId`. Do not mistake an empty result before the key was ever indexed for proof that deletion worked; verify baseline index visibility **before removing**.

### 16.3. TTL Expiry and Index Removal Have Two Separate Milestones

~~~text
T0: Insert with 8-second TTL
T1: KV exists(key) == true
T2: TTL expires, KV exists(key) == false
T3: Index Service processes expiry/removal
T4: NOT_BOUNDED query stops returning the key
~~~


## 17. Combined Test Matrix for All Three Mechanisms

TTL, durability, and index consistency should each have **dedicated tests** before combining them into end-to-end scenarios.

| Case | KV Write | TTL | SQL++ | What to Assert |
| --- | --- | --- | --- | --- |
| A. Basic TTL | Regular insert | 8s | Not needed | `exists` true right after write, then false within deadline |
| B. Preserve expiry | Replace + `preserveExpiry` | 20s initial | Not needed | Expiry deadline not reset |
| C. Sliding TTL | `getAndTouch` | Extended | Not needed | Newer expiry after operation |
| D. Majority | Durable insert | 0 or per policy | Not needed | Durable write acknowledged; body accurate |
| E. Eventual index | Regular insert | None | `NOT_BOUNDED` | Eventually returns key within deadline |
| F. Read-after-write | Regular insert | None | `REQUEST_PLUS` | Returns key immediately in consistent query |
| G. AT_PLUS | Insert returning mutation token | None | `consistentWith` | Query includes specific mutation |
| H. Field update | Upsert | None | `REQUEST_PLUS` | Old filter empty, new filter matches |
| I. Delete | KV remove | None | `NOT_BOUNDED` polling | Key eventually absent from results |
| J. TTL + SQL++ | Insert with TTL | 8s | Query | KV expires and query eventually omits key |
| K. TTL + durable | Durable insert | 8s | Not needed | Acknowledged durable write still expires |

**Keep cases A–I as separate independent tests** for clear root-cause diagnosis. Cases J and K serve as combined integration scenarios without replacing A–I: if J fails, you want to know whether the fault lies in clock/TTL, indexing, or durability.

### 17.1. End-to-End Scenario Combining TTL and Durability

~~~java
@Test
void durableCartStillExpiresAndIsQueryableBeforeExpiry() {
    String runId = UUID.randomUUID().toString();
    String key = "it::" + runId + "::cart::combined";

    var collection = cluster.bucket("shop_it")
        .scope("commerce").collection("carts");

    try {
        MutationResult mutation = collection.insert(
            key,
            JsonObject.create()
                .put("test_run_id", runId)
                .put("state", "ACTIVE")
                .put("customer_id", "customer::u100"),
            insertOptions()
                .durability(DurabilityLevel.MAJORITY)
                .expiry(Duration.ofSeconds(15))
        );

        assertNotEquals(0L, mutation.cas());

        var visible = cluster.query(
            selectByRunAndState,
            queryOptions()
                .parameters(JsonObject.create()
                    .put("runId", runId)
                    .put("state", "ACTIVE"))
                .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
        ).rowsAsObject();

        assertEquals(1, visible.size());
        assertEquals(key,
            visible.get(0).getString("documentKey"));

        await().atMost(Duration.ofSeconds(40))
            .pollInterval(Duration.ofMillis(250))
            .until(() -> !collection.exists(key).exists());

        assertFalse(collection.exists(key).exists());
    } finally {
        if (collection.exists(key).exists()) {
            collection.remove(key);
        }
    }
}
~~~

**What this test proves:**

- The SDK requested `MAJORITY` durability; the fixture topology must support it.
- The Server acknowledged the mutation and stored the document with TTL.
- SQL++ `REQUEST_PLUS` returns the document prior to expiry (assuming the query finishes in time).
- The document expires and becomes inaccessible via KV.

**What this test does not prove:** replica failover; disk persistence across two nodes; p99 ingestion lag; physical deletion of index entries; or outbox/transaction consistency. On very slow CI runners, a 15-second TTL might expire before the query runs, so combined tests need generous expiry windows or separate per-axis assertions to avoid false failures.

### 17.2. Distinguish the Contract “Document Absent from Query”

A query omitting an expired document **does not prove the index entry was physically purged**: Query Service may fetch/filter and suppress expired documents even while index cleanup is still pending. Use Index Service metrics/diagnostics to measure **internal index tombstone processing latency**.

Therefore:

- API contract test: “KV expired and SQL++ eventually omits the document” is a useful guarantee.
- Measuring true `index ingestion/removal latency`: use proper Index Service tools/telemetry rather than merely observing empty rows.
- Never infer from `REQUEST_PLUS` that expiration lifecycle or physical cleanup completed at a millisecond-exact instant.

## 18. Common Errors and How to Classify Them

| Symptom | Likely Error Class | How to Investigate |
| --- | --- | --- |
| Document expires right after insert | TTL too short, `maxTTL`, or wrong absolute time | `withExpiry(true)` and resource policy |
| Document never expires | TTL not set, update reset expiry, wrong `maxTTL`/config | SDK metadata and mutation paths |
| TTL test flips PASS/FAIL | Fixed sleep or tight deadline | Conditional polling with generous margin |
| GET succeeds, SQL++ misses document | Index lag, type filter, wrong keyspace | `REQUEST_PLUS`, `EXPLAIN` |
| SQL++ always errors “no index” | Index missing / Index Service off | Provisioning / `watchIndexes` |
| `NOT_BOUNDED` query always sees write immediately | Index Service catches up quickly | Valid outcome; never force a miss |
| Index name exists, wrong query scan | Index definition drift | Metadata + `EXPLAIN` |
| Durable write on one node fails | Bucket replica count 1, quorum impossible | Check `numReplicas` |
| `MAJORITY` succeeds with zero replicas | Single-node, zero replicas | Do not treat as HA proof |
| `PERSIST_TO_MAJORITY` fails on Ephemeral | No disk persistence | Use a Couchbase bucket |
| Durable operation times out | Quorum, disk, network, ambiguous outcome | Classify SDK exception and reconcile |
| New KV write readable, query returns old state | Index consistency | `REQUEST_PLUS` or `AT_PLUS` |
| Update index query sees both old and new states | Index lag, wrong scan consistency | Test `REQUEST_PLUS`, inspect query |
| SQL++ count larger than expected | Data from another test run | Filter by `test_run_id` |
| Next test class connects to stopped port | Spring context cache / container lifecycle | Synchronize lifecycles |
| Reactive test writes no document | Unsubscribed `Mono`/`Flux` | `StepVerifier` |
| Fetch on expired doc returns NotFound | TTL took effect | Distinguish from network errors |

### 18.1. Do Not Lump Everything into “Retryable Error”

- `DocumentNotFoundException` from TTL: can be valid expected business behavior.
- `CasMismatchException`: handle optimistic conflict, reload state.
- `DurabilityImpossibleException`: fix topology/quorum; never blindly retry.
- `AmbiguousTimeoutException` / ambiguous durability: unknown whether committed; reconcile/idempotency.
- `No index available`: broken index setup or query plan; never fix with sleeps.
- `AuthorizationFailureException`: wrong permissions; fail fast.
- Query `TimeoutException`: could be Index Service backlog, scan wait, or SLO breach; diagnose.

When testing an error branch, **assert the exact exception/cause and relevant server state**; never use `assertThrows(Exception.class)` and let a Docker failure pass the test.

### 18.2. Keep Clocks and Timeouts Separate

| Step | Sample Timeout | Completion Condition |
| --- | --- | --- |
| Docker/container startup | Per resources/image | Server initialization |
| SDK cluster/bucket ready | 60 seconds | Services/data sockets usable |
| Scope/collection propagation | 30 seconds | KV probe succeeds |
| Index build/watch | 90 seconds | Index ONLINE |
| 8s TTL | 30 seconds | KV `exists` false |
| Eventual index visibility | 30 seconds | `NOT_BOUNDED` query finds key |
| Durable mutation | Per SDK/service SLO | Write ack or classified exception |
| `REQUEST_PLUS` query | Per request SLO/`scanWait` | Results matching consistency |

These values are **not Couchbase default SLAs**. They are practical guidelines so tests never hang forever and clearly report which phase failed.

## 19. Reactive API: Expiry and Durability Still Require Subscribing

When using reactive Spring Data or the reactive SDK, `Mono`/`Flux` publishers must be subscribed before I/O can be verified.

### 19.1. Reactive SDK Insert with Durability and Expiry

~~~java
import reactor.test.StepVerifier;

String key = "it::" + UUID.randomUUID() + "::cart::reactive";

StepVerifier.create(
    collection.reactive().insert(
        key,
        JsonObject.create().put("state", "ACTIVE"),
        insertOptions()
            .expiry(Duration.ofSeconds(10))
            .durability(DurabilityLevel.MAJORITY))
)
    .assertNext(result -> assertNotEquals(0L, result.cas()))
    .verifyComplete();
~~~

Afterward use `StepVerifier` on `get` or blocking SDK KV in teardown to inspect body and expiry. Reactive cleanup must also subscribe:

~~~java
StepVerifier.create(collection.reactive().remove(key))
    .assertNext(result -> assertNotEquals(0L, result.cas()))
    .verifyComplete();
~~~

This cleanup applies only while the key **has not expired yet**. If TTL already elapsed, reactive remove may emit not-found; tests should handle that cleanly without masking other failures.

### 19.2. Reactive Queries Need the Same Consistency Policy

The reactive SDK query API exposes matching scan consistency options. In Spring Data reactive repositories, derived queries honor `@ScanConsistency`/template options depending on version. Test sequence:

1. Subscribe to the mutation publisher and wait for terminal success.
2. Subscribe to the query publisher with the target consistency.
3. Assert exact rows, keys, and terminal signals.
4. Subscribe to cleanup and verify completion.

**Never use `StepVerifier.withVirtualTime` to fast-forward Couchbase TTL or index ingestion.** Virtual time only drives Reactor schedulers controlled by the test, not the Server clock.

## 20. Operational Observability and SLOs

Track three metric groups separately:

| Group | Suggested Metric | Meaning |
| --- | --- | --- |
| TTL | `couchbase_document_expiry_observed_ms` | Variance in observed expiry timing |
| TTL | `couchbase_ttl_update_reset_total` | Unintended TTL resets on update |
| Durability | `couchbase_durable_write_latency_ms` | Latency per durability level |
| Durability | `couchbase_durability_impossible_total` | Quorum configuration failures |
| Durability | `couchbase_ambiguous_write_total` | Ambiguous mutation outcomes |
| Index | `couchbase_index_first_visibility_ms` | Time from KV ack to first `NOT_BOUNDED` match |
| Index | `couchbase_request_plus_latency_ms` | Query latency while waiting for consistency |
| Index | `couchbase_index_watch_timeout_total` | Index builds failing to go ONLINE in time |
| Index | `couchbase_query_no_index_total` | Queries lacking a usable index |
| Cross-cutting | `couchbase_test_resource_setup_failures_total` | Fixture setup failures |

These are **suggested metric names**, not metrics guaranteed to be exported automatically by Couchbase or Spring Data. Use OpenTelemetry/Micrometer/SDK diagnostics for context, and never place document keys or customer PII in metric labels due to cardinality and data-leak risks.

### 20.1. Measuring Latency with a Monotonic Clock and Representative Workloads

- Use `System.nanoTime()` for elapsed durations, never wall-clock time for nanosecond diffs.
- Separate setup/index builds from measurement runs.
- Account for event-loop/network, CI host load, and Server quotas.
- Report median/p95/p99 over a sufficiently large N, not a single run.
- Record replica count, durability level, bucket type, index definition, and scan consistency.
- Never compare two variants when one has a different Query Service or index setup.
- Never assume regular writes beat durable writes on **every** individual sample.
- Set SLOs based on use cases and representative hardware/resource environments.

### 20.2. Separate Fast Regression Tests from Performance Tests

A CI regression suite can use 8–15s TTLs, 30–40s deadlines, a handful of mutations, and focused queries. Benchmarking index lag and durability under load requires large datasets, warmup, load generators, and dedicated hosts. Never turn every pull-request test into a noisy heavy benchmark.

## 21. Practice Exercise: Reservation Cart with TTL and Indexes

**Context:** an ordering app wants to hold a cart reservation for 20 seconds, write reservations with `MAJORITY` durability, and query `ACTIVE` reservations using SQL++.

~~~json
{
  "test_run_id": "run-123",
  "cart_id": "cart::u100",
  "state": "ACTIVE",
  "reserved_units": 2,
  "created_at": "2026-01-15T08:00:00Z"
}
~~~

Resources:

~~~text
shop_it.commerce.reservations
index ix_reservations_run_state(test_run_id, state, created_at)
key it::<runId>::reservation::<logicalId>
TTL 20s (example)
Durability MAJORITY (if topology permits)
~~~

### 21.1. Test Requirements

1. Start `CouchbaseContainer` with KV/QUERY/INDEX and a test bucket isolated from production.
2. Check replica topology so `MAJORITY` can succeed in that environment.
3. Provision `commerce.reservations` and secondary index, waiting until ONLINE.
4. Seed a reservation with a dedicated key and `test_run_id`.
5. Verify `InsertOptions.expiry(Duration.ofSeconds(20))` is stored by the Server in expiry metadata.
6. Verify `DurabilityLevel.MAJORITY` write is acknowledged and the JSON body is accurate.
7. Query the reservation with `REQUEST_PLUS` right after insert, verifying the key matches.
8. Poll with `NOT_BOUNDED` to measure index visibility timing.
9. Use `replaceOptions().preserveExpiry(true)` to update state while keeping the fixed deadline.
10. Use `getAndTouch` on a separate document to test sliding expiry without mixing it with fixed deadlines.
11. Wait for KV expiration, then poll the query until the key is no longer returned.
12. Clean up created keys; never call `deleteAll` on shared collections.

### 21.2. Test Flow Diagram

~~~mermaid
flowchart TD
    A["CouchbaseContainer + resource fixture"] --> B["Index ONLINE + proper replicas"]
    B --> C["Insert reservation TTL + MAJORITY"]
    C --> D["KV get + expiry metadata"]
    D --> E["SQL++ REQUEST_PLUS read"]
    E --> F["Optional: measure NOT_BOUNDED visibility"]
    F --> G["Replace + preserveExpiry"]
    G --> H["KV TTL expires"]
    H --> I["SQL++ eventual absence"]
    I --> J["Cleanup + report"]
~~~

### 21.3. Self-Check Questions

1. **Is TTL a JSON field?** No; Couchbase document expiry is Server metadata.
2. **Does Java `Clock.fixed` make Server documents expire sooner?** No.
3. **Is `GetResult.expiryTime()` populated by default?** It requires `getOptions().withExpiry(true)` and an expiry on the document.
4. **What does `preserveExpiry(true)` do?** Preserves the existing expiry deadline during `replace`.
5. **How does `getAndTouch` differ from plain GET?** It extends/updates the expiry.
6. **Does `MAJORITY` durability with `replicas=0` protect another replica?** No, majority is just that single node.
7. **Can `PERSIST_TO_MAJORITY` be used on an Ephemeral bucket?** No, because it requires disk persistence.
8. **Are CAS and durability the same thing?** No; one checks version conflicts, the other requires replication/persistence acknowledgment.
9. **Does an ONLINE index guarantee immediate visibility of new mutations?** No.
10. **Must the first `NOT_BOUNDED` query miss a newly written document?** No, it may catch up immediately.
11. **Does `REQUEST_PLUS` create missing indexes?** No.
12. **What does `consistentWith(MutationState)` do?** Waits for the supplied mutation tokens.
13. **What if a mutation token is missing when an `AT_PLUS` test requires it?** Fail explicitly rather than falling back silently.
14. **Does a durable write ack mean the document can never expire?** No.
15. **Does a query omitting an expired key prove the index entry was physically purged?** Not necessarily.
16. **Does KV read-back prove disk/replica durability?** No.
17. **Why include `runId` in documents and queries?** To isolate data across tests.
18. **Should an index-lag benchmark report p99 from a single mutation?** No.
19. **Should you retry immediately on a durable write timeout?** No if the outcome is ambiguous; reconcile first.
20. **Can CI without Docker report an integration PASS?** No.

## 22. Implementation Checklist

- [ ] Pin compatible Server/SDK/Spring Boot/Testcontainers versions.
- [ ] Use an isolated test cluster/bucket; never use production credentials.
- [ ] Enable KV, Query, and Index Services per test type.
- [ ] Align scopes/collections/indexes with the keyspace and wait until ONLINE before querying.
- [ ] Generate isolated fixture keys/`runId`s and clean up only owned keys.
- [ ] Test TTL with Server expiry, never fake Java clocks.
- [ ] Use `withExpiry(true)` to inspect metadata rather than inferring from body fields.
- [ ] Use deadline-bounded TTL polling with comfortable headroom.
- [ ] Test preserving expiry across updates with `preserveExpiry`.
- [ ] Test sliding TTL separately with `getAndTouch`.
- [ ] Verify bucket/collection `maxTTL` and effective expiry policies.
- [ ] Test Spring Data `@Document(expiry)` via raw SDK metadata.
- [ ] Distinguish regular, `MAJORITY`, and persistence durability levels in tests.
- [ ] Check bucket replica count/topology and bucket type before running durability tests.
- [ ] Never infer multi-node failover from a passing single-node `MAJORITY` write.
- [ ] Handle durability/ambiguous timeouts differently from CAS conflicts.
- [ ] Never treat a successful `get(key)` as proof of replica persistence.
- [ ] Verify SQL++ `REQUEST_PLUS` reads newly written keys.
- [ ] Preserve exact mutation tokens in `AT_PLUS`/`consistentWith` tests.
- [ ] Never force the first `NOT_BOUNDED` eventual query to miss.
- [ ] Measure index lag with a monotonic clock and report the sampling method.
- [ ] Verify update-index tests show the old value absent and the new value present.
- [ ] Understand the difference between end-to-end query absence and physical index cleanup in delete/expiry tests.
- [ ] Ensure reactive publishers are subscribed and cleanup actually executes.
- [ ] Configure clear per-layer timeouts in CI; never skip silently.
- [ ] Track separate SLOs/metrics for TTL, durable writes, index visibility, and consistency latency.

## Official References

- [Couchbase Java SDK — KV Operations, Durability and Expiration](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `expiry(Duration/Instant)`, `withExpiry`, `preserveExpiry`, `getAndTouch`, `durability`.
- [Couchbase Server — Durability](https://docs.couchbase.com/server/current/learn/data/durability.html): quorum, levels, replica topology, and ambiguous outcomes.
- [Couchbase Java SDK — Data Durability and Consistency](https://docs.couchbase.com/java-sdk/current/concept-docs/data-durability-acid-transactions.html): regular vs durable mutations and trade-offs.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): `NOT_BOUNDED`, `REQUEST_PLUS`, `consistentWith`.
- [Couchbase Java SDK — MutationState API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/query/MutationState.html): mutation tokens and `AT_PLUS`.
- [Couchbase Java SDK — Provisioning Cluster Resources](https://docs.couchbase.com/java-sdk/current/howtos/provisioning-cluster-resources.html): creating scopes/collections/indexes and `watchIndexes`.
- [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): composite/secondary indexes.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document(expiry)`, `@Version`, and mapping.
- [Spring Data Couchbase — Document API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/mapping/Document.html): `expiry`, `expiryExpression`, and `durabilityLevel`.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): CRUD, derived SQL++ queries, and scan consistency.
- [Spring Boot — Testcontainers Support](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection` and auto-configuration.
- [Testcontainers Java — Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/): `CouchbaseContainer` and `BucketDefinition`.
- [Testcontainers Java — JUnit Jupiter](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Testcontainers`/`@Container` lifecycle.
- [Project Reactor — StepVerifier](https://projectreactor.io/docs/test/release/reference/): reactive test publisher assertions.
