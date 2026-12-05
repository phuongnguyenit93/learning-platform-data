# Testing CAS with Two Concurrent Updates in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Describe Couchbase **Compare-And-Swap (CAS)** accurately: the CAS value lives in metadata and acts as a conditional write token, not a business sequence number.
2. Understand the role of `@Version` in Spring Data Couchbase and distinguish `OptimisticLockingFailureException` from domain or connection errors.
3. Write a **sequential test that reliably reproduces a stale snapshot** by reading two copies of the same document before writing.
4. Write a **true concurrent two-thread write test**, using `ExecutorService` and `CountDownLatch` to ensure both read the **same version before either starts saving**.
5. Verify the invariant **exactly one write succeeds, one write is rejected**, and final data suffers no lost updates.
6. Verify CAS behavior independently using Couchbase Java SDK `GetResult.cas()` and `ReplaceOptions.cas(...)`.
7. Design **bounded retries**: re-read state, recompute business operations, handle out-of-stock, and enforce idempotency—never retrying a stale entity indefinitely.
8. Distinguish CAS from multi-document transactions, durability, TTL, sub-document mutations, and reactive I/O.
9. Organize Testcontainers, fixtures, cleanup, and CI so concurrency tests are reliable and independent of scheduler order or machine speed.

This lesson belongs to the **Testing** chapter of the **SPRING_DATA_COUCHBASE** module: building the Couchbase access layer using Spring Data document mapping, repositories, `CouchbaseTemplate`, and SQL++, alongside buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs. Here, the central verification target is **CAS conditional writes on a real Couchbase Server**, not a mock scripted to throw an error.

> **Contract to prove:** When two writers read the same version V0 of a document and both try to update it, **both cannot succeed based on CAS V0**. One write wins and one write is rejected due to stale CAS, unless the code retries by **re-reading** and attempting again on the new version.

## 1. The Lost Update Problem When Two Requests Modify One Document

Suppose inventory holds:

~~~json
{
  "sku": "coffee-250g",
  "available_units": 10,
  "last_writer": "seed"
}
~~~

Two order requests A and B both read 10 remaining units and both try to subtract 1:

~~~text
T0: Document available_units = 10, CAS = C0

Writer A: read -> 10, CAS C0
Writer B: read -> 10, CAS C0

Writer A: computes 10 - 1 = 9
Writer B: computes 10 - 1 = 9

Writer A: replaces whole document -> 9
Writer B: replaces whole document -> 9

Wrong result: 9, even though two orders were accepted.
Correct result if both orders are accepted: 8.
~~~

If using `upsert` or unconditional `replace` **without a CAS condition**, request B can overwrite request A's work. This is a **lost update**.

### 1.1. What Does CAS Change?

Couchbase attaches a CAS token to every document version. The client reads both body and CAS; on `replace`, the client can pass `expectedCas`:

~~~mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant CB as Couchbase Server
    A->>CB: GET sku (body 10, CAS C0)
    B->>CB: GET sku (body 10, CAS C0)
    A->>CB: REPLACE body 9 IF CAS == C0
    CB-->>A: Success, new CAS C1
    B->>CB: REPLACE body 9 IF CAS == C0
    CB-->>B: CAS mismatch (current C1)
~~~

This illustrates the case where A wins. If B arrives first, B wins and A is rejected. **A proper test never assumes writer A always wins**, because thread scheduling and network timing are non-deterministic.

### 1.2. Scope of the Invariant

CAS protects **a single mutation on a single document** from overwriting based on a stale read. By itself, it does not:

- Turn two sequential updates into a multi-document transaction.
- Guarantee business operation B succeeded when B receives a CAS conflict.
- Automatically handle retries, idempotency, or refunds.
- Guarantee the document is not deleted/expired between read and write.
- Make an entire workflow across Kafka, HTTP, or other services atomic.
- Guarantee replica/quorum durability merely because CAS matched.

**Testing CAS** differs from **testing transactions** or **testing a system that accepts two concurrent orders**.

## 2. CAS Is Metadata, Not a @Field in the Body

Spring Data Couchbase can map CAS via `@Version`:

~~~java
import org.springframework.data.annotation.Version;

@Version
private Long cas;
~~~

| Component | Role | Where Does It Live? |
| --- | --- | --- |
| Document key `@Id` | Identifies document in collection | KV key metadata |
| CAS `@Version` | Version token used for conditional writes | Server-issued metadata |
| `available_units` | Business inventory quantity | JSON body |
| `last_writer` | Data to observe winning writer | JSON body |
| Schema version `schema_version` | JSON format/migration | JSON body if declared by app |
| TTL/expiry | Expiration policy | Expiry metadata |

**Never equate CAS with a sequentially incrementing integer version.** Although the SDK may represent CAS as a `long`, it is an opaque token. Assert “differs from old CAS” or pass the token as a write condition; never assert `newCas == oldCas + 1` or fabricate CAS values.

### 2.1. Effect of @Version

In Spring Data Couchbase, `@Version` enables optimistic locking when saving an entity carrying the CAS read earlier. When one writer holds an old CAS and another writer has modified the document, saving from the stale version fails. At the Spring layer, the exception can surface as:

~~~java
org.springframework.dao.OptimisticLockingFailureException
~~~

Verify on your actual Spring Data version because some exceptions use subclasses or translation across repository/template APIs. Tests should catch a **sufficiently specific type** and inspect the final server state; never treat arbitrary `RuntimeException` as proof of CAS.

### 2.2. @Version Is Not a Manually Incremented Integer

Never write:

~~~java
@Version
private Long cas;

// Wrong: mutating CAS manually like an application counter.
this.cas = this.cas + 1;
~~~

CAS is generated by Couchbase Server upon successful mutation. The entity holds the mapper-materialized token; application code must never turn it into a mutable business field or force arbitrary values.

### 2.3. Null CAS, New Entities, and Inserts

In Spring Data, whether an entity is considered new or existing affects `save` behavior (insert vs replace). When testing CAS:

1. Create a new entity with a unique ID and `cas == null`.
2. Persist the entity for the first time in Couchbase.
3. **Reload the entity from the repository** to obtain the active CAS.
4. Create two competing snapshots starting from there.

Never hardcode a non-null CAS on fixtures; doing so easily turns the test into an unrepresentative path. Any differences in newness detection between `@Version` and custom `Persistable` configurations must be tested separately when used.

## 3. Test Environment Suitable for CAS

To reproduce CAS on **one key in one collection**, in principle only the Couchbase KV Service and a real document are required. There is no need to create secondary indexes solely for `findById` or `replace`.

| Need | Minimum Resources |
| --- | --- |
| Two `get`s on same key + `replace` with CAS | KV service |
| Spring Data `findById/save` on entity | KV service, converter, repository, named collection if used |
| Queries on `sku` or `last_writer` | Query + Index Services, secondary index |
| Reactive `findById/save` | Reactive repository/client + real server |
| Two-document transactions | Properly configured Couchbase Transactions, plus other services as needed |
| Multi-replica durability/failover | Multi-node topology with replicas/quorum, not a single container |

### 3.1. Versions Used in Examples

Primary Java snippets illustrate **Java 17+, Spring Boot 3.5.x, Testcontainers 1.x, and Couchbase Java SDK 3.x**. For Boot 4.x/Testcontainers 2.x, verify compatibility and update imports/artifacts.

| Component | Spring Boot 3.x / Testcontainers 1.x | Spring Boot 4.x / Testcontainers 2.x |
| --- | --- | --- |
| Boot data starter | `spring-boot-starter-data-couchbase` | Corresponding starter |
| Boot test slice | `spring-boot-starter-test` | `spring-boot-starter-data-couchbase-test` or matching module |
| `@DataCouchbaseTest` | `org.springframework.boot.test.autoconfigure.data.couchbase.DataCouchbaseTest` | `org.springframework.boot.data.couchbase.test.autoconfigure.DataCouchbaseTest` |
| Boot Testcontainers | `spring-boot-testcontainers` | `spring-boot-testcontainers` |
| Couchbase Testcontainers | `org.testcontainers:couchbase` | `org.testcontainers:testcontainers-couchbase` |
| JUnit Testcontainers | `org.testcontainers:junit-jupiter` | `org.testcontainers:testcontainers-junit-jupiter` |

~~~groovy
// Gradle, Spring Boot 3.x / Testcontainers 1.x:
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:couchbase'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'io.projectreactor:reactor-test'
}
~~~

Use your project's BOM and never mix Testcontainers 1.x and 2.x modules. Sample image:

~~~java
DockerImageName image =
    DockerImageName.parse("couchbase/server:community-7.2.5");
~~~

This is an **illustrative pinned tag**, not a mandatory recommendation. Projects should pin an image verified within their Couchbase Server / Java SDK / Spring Data compatibility matrix.

## 4. StockDocument Entity with @Version and Business Boundaries

Example managing a SKU in bucket `shop_it`, scope `warehouse`, collection `stocks`.

~~~text
Bucket:       shop_it
Scope:        warehouse
Collection:   stocks
Document key: it::<UUID>::stock::coffee-250g
Body:         sku, available_units, last_writer
Metadata:     CAS token
~~~

### 4.1. Java Entity

~~~java
package com.example.shop.inventory;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("warehouse")
@Collection("stocks")
public class StockDocument {

    @Id
    private String id;

    @Version
    private Long cas;

    @Field
    private String sku;

    @Field("available_units")
    private int availableUnits;

    @Field("last_writer")
    private String lastWriter;

    protected StockDocument() {}

    public StockDocument(String id, String sku, int availableUnits) {
        if (id == null || id.isBlank()
                || sku == null || sku.isBlank()
                || availableUnits < 0) {
            throw new IllegalArgumentException("Invalid Stock");
        }
        this.id = id;
        this.sku = sku;
        this.availableUnits = availableUnits;
        this.lastWriter = "seed";
    }

    public String getId() { return id; }
    public Long getCas() { return cas; }
    public String getSku() { return sku; }
    public int getAvailableUnits() { return availableUnits; }
    public String getLastWriter() { return lastWriter; }

    public void reserveOne(String writer) {
        if (writer == null || writer.isBlank()) {
            throw new IllegalArgumentException("Missing writer ID");
        }
        if (availableUnits <= 0) {
            throw new IllegalStateException("Out of stock");
        }
        availableUnits--;
        lastWriter = writer;
    }
}
~~~

Expected document shape:

~~~json
{
  "_class": "com.example.shop.inventory.StockDocument",
  "sku": "coffee-250g",
  "available_units": 10,
  "last_writer": "seed"
}
~~~

`_class` may differ if the project uses type aliases, and a JSON `cas` field **does not need to exist in the body**. To verify, read raw JSON via the SDK rather than relying only on repository save–read, because symmetric mapping bugs can hide on both sides.

### 4.2. Repository

~~~java
package com.example.shop.inventory;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface StockRepository
        extends CouchbaseRepository<StockDocument, String> {
}
~~~

CAS tests require `save`, `findById`, and `deleteById`, which are primarily **KV operations**. A query method by `sku` would require Query Service/indexes if added, but is **not needed for basic CAS testing**.

## 5. Testcontainers and @DataCouchbaseTest for Inventory

~~~java
package com.example.shop.inventory;

import java.time.Duration;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.core.error.ScopeExistsException;
import com.couchbase.client.core.error.CollectionExistsException;
import com.couchbase.client.java.manager.collection.CollectionSpec;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.TestInstance;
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
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class StockCasIT {

    @Container
    @ServiceConnection
    static final CouchbaseContainer COUCHBASE =
        new CouchbaseContainer(
            DockerImageName.parse("couchbase/server:community-7.2.5"))
            .withBucket(new BucketDefinition("shop_it"));

    @Autowired StockRepository stocks;
    @Autowired Cluster cluster;

    @BeforeAll
    void prepareKeyspace() {
        cluster.waitUntilReady(Duration.ofSeconds(60));
        var bucket = cluster.bucket("shop_it");
        bucket.waitUntilReady(Duration.ofSeconds(60));
        var manager = bucket.collections();

        try {
            manager.createScope("warehouse");
        } catch (ScopeExistsException alreadyExists) {
            // Idempotent fixture.
        }

        try {
            manager.createCollection(
                CollectionSpec.create("stocks", "warehouse"));
        } catch (CollectionExistsException alreadyExists) {
            // Do not delete existing collection.
        }

        // Wait until warehouse.stocks KV path is usable as shown in Section 5.1.
    }

    // @Test methods in Sections 6-9.
}
~~~

`@ServiceConnection` supplies connection details from `CouchbaseContainer`, **not scopes/collections**. `spring.data.couchbase.bucket-name=shop_it` must match the declared bucket name. `@DataCouchbaseTest` does not start a server automatically or scan all `@Service` beans in the application.

If using `@DynamicPropertySource` instead of `@ServiceConnection`:

~~~java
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

This requires importing `DynamicPropertySource` and `DynamicPropertyRegistry` from Spring Test; never enable **both endpoint-wiring mechanisms** without understanding precedence. Never hardcode `localhost:8091` since Docker port mappings change.

### 5.1. Wait for the Named Collection Before Running Tests

Cluster and bucket readiness do not mean a newly created collection is recognized across all request paths yet. Use a **KV probe** with a deadline:

~~~java
import java.time.Duration;
import java.time.Instant;
import com.couchbase.client.core.error.CollectionNotFoundException;

var collection = cluster.bucket("shop_it")
    .scope("warehouse").collection("stocks");

Instant deadline = Instant.now().plus(Duration.ofSeconds(30));

while (true) {
    try {
        collection.exists("it::readiness::never-created");
        break; // Request accepted by the collection.
    } catch (CollectionNotFoundException transientFailure) {
        if (Instant.now().isAfter(deadline)) {
            throw new IllegalStateException(
                "Collection stocks not usable in time", transientFailure);
        }
        try {
            Thread.sleep(200);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted", interrupted);
        }
    }
}
~~~

This is **conditional polling with a timeout**, not sleeping 5 seconds and hoping the resource is ready. On authentication failure, wrong bucket, or missing permissions, fail fast instead of retrying endlessly.

### 5.2. Test Lifecycle and Isolation

- Create a dedicated `it::<UUID>::stock::coffee-250g` key **per test**.
- Delete only keys created by the test; never call `deleteAll()` on shared collections.
- Never put `@Transactional` on tests expecting automatic JPA-style rollback of all Couchbase mutations.
- Across multiple test classes, keep Spring context caching aligned with container lifecycles; avoid cached contexts pointing to stopped container ports.

## 6. Foundational Test: Two Snapshots, Sequential Saves

Before testing real thread concurrency, run a deterministic **intentional stale** test. It provides direct proof without depending on OS scheduling.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;

@Test
void staleSnapshotMustNotOverwriteNewerVersion() {
    String key = "it::" + UUID.randomUUID()
        + "::stock::coffee-250g";

    try {
        // 1. Seed real data.
        stocks.save(new StockDocument(key, "coffee-250g", 10));

        // 2. Load into TWO independent Java objects with the same CAS.
        StockDocument writerA =
            stocks.findById(key).orElseThrow();
        StockDocument writerB =
            stocks.findById(key).orElseThrow();

        assertNotSame(writerA, writerB);
        assertNotNull(writerA.getCas());
        assertEquals(writerA.getCas(), writerB.getCas());

        // 3. Writer A succeeds; server issues a new CAS.
        writerA.reserveOne("A");
        stocks.save(writerA);

        // 4. Writer B still holds the stale CAS.
        writerB.reserveOne("B");

        assertThrows(
            OptimisticLockingFailureException.class,
            () -> stocks.save(writerB));

        // 5. Verify the exact STATE preserved on the server.
        StockDocument stored =
            stocks.findById(key).orElseThrow();

        assertEquals(9, stored.getAvailableUnits());
        assertEquals("A", stored.getLastWriter());
        assertNotEquals(writerB.getCas(), stored.getCas());
    } finally {
        if (stocks.existsById(key)) {
            stocks.deleteById(key);
        }
    }
}
~~~

This tests **version-competing updates**, even though the writes execute sequentially in the test body. Because both writers read before writer A saves, writer B is guaranteed to be a stale snapshot. This pattern is especially valuable for fast, deterministic regression suites.

### 6.1. What Does This Test Prove?

- There are genuinely **two independent objects**, not two variables referencing the same entity.
- Both initially share the **same CAS token**.
- After writer A saves, the Server persists the new body and assigns a different CAS.
- Writer B using the stale CAS is rejected.
- Writer A's data is preserved and not overwritten by writer B.
- The test never assumes CAS is an auto-incrementing integer.

This test **does not prove** two threads can hit the server simultaneously; for that, see Section 8.

### 6.2. Why Asserting an Exception Alone Is Insufficient

If the test writes:

~~~java
assertThrows(Exception.class, () -> stocks.save(writerB));
~~~

then exceptions from a wrong bucket, SDK timeout, unstarted database, or validation error will also produce a false PASS. Assert the specific exception type and **verify the final state**. If your Spring Data version translates to a subclass of `OptimisticLockingFailureException`, `assertThrows` on the superclass still matches it.

A strong test should also check:

~~~java
assertEquals(9, stored.getAvailableUnits());
assertEquals("A", stored.getLastWriter());
~~~

If the final state is 8 or 9 with `last_writer="B"`, a lost update occurred even if some code path appeared to throw a conflict.

### 6.3. Wrong Test Pattern: Loading Snapshot B After A Already Saved

~~~java
StockDocument a = stocks.findById(key).orElseThrow();
a.reserveOne("A");
stocks.save(a);

StockDocument b = stocks.findById(key).orElseThrow();
b.reserveOne("B");
stocks.save(b); // Can legitimately SUCCEED!
~~~

`b` already carries the **new** CAS, so this is not a stale update. Tests must **load both A and B before either writer saves**, or use a barrier in concurrent tests.

## 7. Independent CAS Verification with the Couchbase Java SDK

Spring Data handles entity mapping and exception translation. To verify **Couchbase Server actually enforces CAS**, test directly with the SDK against the same key in the same collection.

### 7.1. Reading CAS from Metadata

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.kv.GetResult;

var collection = cluster.bucket("shop_it")
    .scope("warehouse")
    .collection("stocks");

GetResult fromSdk = collection.get(key);

long serverCas = fromSdk.cas();
int units = fromSdk.contentAsObject().getInt("available_units");

assertEquals(10, units);
assertNotEquals(0L, serverCas);
assertFalse(fromSdk.contentAsObject().containsKey("cas"));
~~~

Never compare CAS by adding 1, and never read a JSON body field named `cas` instead of `GetResult.cas()`. Even if a custom converter intentionally stores a `cas` field for another purpose, it **does not replace** server CAS metadata.

### 7.2. Two SDK gets Returning Two Snapshots with the Same Version

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

import com.couchbase.client.core.error.CasMismatchException;

var collection = cluster.bucket("shop_it")
    .scope("warehouse").collection("stocks");

var snapshotA = collection.get(key);
var snapshotB = collection.get(key);

assertEquals(snapshotA.cas(), snapshotB.cas());

var newBodyA = snapshotA.contentAsObject()
    .put("available_units", 9)
    .put("last_writer", "sdk-A");

collection.replace(
    key,
    newBodyA,
    replaceOptions().cas(snapshotA.cas())
);

var newBodyB = snapshotB.contentAsObject()
    .put("available_units", 9)
    .put("last_writer", "sdk-B");

assertThrows(
    CasMismatchException.class,
    () -> collection.replace(
        key, newBodyB,
        replaceOptions().cas(snapshotB.cas()))
);

var latest = collection.get(key);
assertEquals(9, latest.contentAsObject().getInt("available_units"));
assertEquals("sdk-A",
    latest.contentAsObject().getString("last_writer"));
~~~

This snippet **assumes the key was seeded with 10 units** and must be cleaned up afterward. When running standalone:

~~~java
String key = "it::" + UUID.randomUUID()
    + "::stock::sdk-cas";
collection.insert(key, JsonObject.create()
    .put("sku", "coffee-250g")
    .put("available_units", 10)
    .put("last_writer", "seed"));

try {
    // Two gets + replace with cas as in the example above.
} finally {
    if (collection.exists(key).exists()) {
        collection.remove(key);
    }
}
~~~

The SDK throws `CasMismatchException` when expected CAS no longer matches. Spring Data repositories can translate this into `OptimisticLockingFailureException`. **Do not expect both layers to throw the exact same exception class name.**

### 7.3. SDK replace Without CAS Proves the Opposite

~~~java
// Never use this for read-modify-write updates that must avoid lost updates:
collection.replace(key, snapshotB.contentAsObject());
~~~

When `replace` omits `ReplaceOptions.cas(...)`, the Server does not check whether the current version still matches what B read. Negative tests on an **exclusive collection** can demonstrate the difference, but never run intentionally unsafe races on critical data.

### 7.4. Read Raw Body to Catch Mapping Bugs

After Spring Data writer A saves, SDK raw JSON should show:

~~~java
var json = collection.get(key).contentAsObject();

assertEquals(9, json.getInt("available_units"));
assertEquals("A", json.getString("last_writer"));
assertFalse(json.containsKey("id"));
~~~

If a developer accidentally writes `@Field("availble_units")`, repository save–read could share the typo and PASS; the SDK raw JSON check catches it.

## 8. Testing Two True Parallel Updates with CountDownLatch

The sequential test in Section 6 verifies stale CAS deterministically. However, when business flows handle concurrent requests, you also want to verify two threads executing concurrently through the **real repository path**.

A common mistake is submitting two futures and hoping they happen to read the same CAS:

~~~java
pool.submit(() -> readModifySave("A"));
pool.submit(() -> readModifySave("B"));
~~~

One task can finish completely before the other even reads; both saves succeed cleanly and the test never produces a conflict.

**Solution:** use two latches:

- `loaded`: both writers have read their snapshots.
- `release`: only once **both snapshots share the same CAS** are both allowed to proceed to save.

~~~mermaid
sequenceDiagram
    participant Test as JUnit thread
    participant A as Worker A
    participant B as Worker B
    participant CB as Couchbase
    Test->>A: submit A
    Test->>B: submit B
    A->>CB: findById -> body10, CAS C0
    B->>CB: findById -> body10, CAS C0
    A-->>Test: loaded.countDown()
    B-->>Test: loaded.countDown()
    Test-->>A: release.countDown()
    Test-->>B: release.countDown()
    A->>CB: save CAS C0
    B->>CB: save CAS C0
    CB-->>A: One success or conflict
    CB-->>B: Opposite outcome
    Test->>CB: findById final state
~~~

### 8.1. Outcome Separating Success and Conflict

Inside test class `StockCasIT`, declare a small record:

~~~java
private record Outcome(
    String writer,
    Long readCas,
    boolean saved,
    boolean conflict
) {}
~~~

Do not group arbitrary exceptions into `conflict`; catch only `OptimisticLockingFailureException`. Network or authentication failures must fail the test.

### 8.2. Worker Helper: Read First, Then Wait at the Barrier

~~~java
private Outcome reserveFromSameSnapshot(
        String key,
        String writer,
        CountDownLatch loaded,
        CountDownLatch release) throws Exception {

    StockDocument snapshot =
        stocks.findById(key).orElseThrow();

    Long originalCas = snapshot.getCas();
    loaded.countDown();

    if (!release.await(15, TimeUnit.SECONDS)) {
        throw new AssertionError(
            "Did not receive signal to start save");
    }

    snapshot.reserveOne(writer);

    try {
        stocks.save(snapshot);
        return new Outcome(writer, originalCas, true, false);
    } catch (OptimisticLockingFailureException conflict) {
        return new Outcome(writer, originalCas, false, true);
    }
}
~~~

Imports in the class:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.springframework.dao.OptimisticLockingFailureException;
~~~

**Why is `loaded.countDown()` placed after `findById`?** If signaled before reading, the test thread could let writer A finish saving before writer B even reads the new CAS—eliminating the guaranteed conflict.

### 8.3. Complete Concurrent Race Test

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

@Test
void exactlyOneConcurrentWriterCanSaveTheOldCas()
        throws Exception {

    String key = "it::" + UUID.randomUUID()
        + "::stock::race";

    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch loaded = new CountDownLatch(2);
    CountDownLatch release = new CountDownLatch(1);

    try {
        stocks.save(new StockDocument(key, "coffee-250g", 10));

        Future<Outcome> fa = pool.submit(() ->
            reserveFromSameSnapshot(
                key, "A", loaded, release));

        Future<Outcome> fb = pool.submit(() ->
            reserveFromSameSnapshot(
                key, "B", loaded, release));

        // BOTH have read before any save is allowed.
        assertTrue(loaded.await(20, TimeUnit.SECONDS));
        release.countDown();

        Outcome a = fa.get(30, TimeUnit.SECONDS);
        Outcome b = fb.get(30, TimeUnit.SECONDS);

        assertNotNull(a.readCas());
        assertEquals(a.readCas(), b.readCas());

        // Independent of whether A or B wins.
        assertEquals(1, java.util.stream.Stream.of(a, b)
            .filter(Outcome::saved).count());
        assertEquals(1, java.util.stream.Stream.of(a, b)
            .filter(Outcome::conflict).count());

        StockDocument stored =
            stocks.findById(key).orElseThrow();

        assertEquals(9, stored.getAvailableUnits());
        assertTrue(Set.of("A", "B")
            .contains(stored.getLastWriter()));

        Outcome winner = a.saved() ? a : b;
        assertEquals(winner.writer(), stored.getLastWriter());
    } finally {
        // Unblock threads if the test times out during await/assertions.
        release.countDown();
        pool.shutdownNow();
        pool.awaitTermination(10, TimeUnit.SECONDS);

        if (stocks.existsById(key)) {
            stocks.deleteById(key);
        }
    }
}
~~~

**The two most critical assertions** are:

~~~java
assertEquals(1, successes);
assertEquals(1, conflicts);
~~~

plus final state `availableUnits == 9`. If both writes succeed from the stale snapshot, there is a bug or missing CAS guard. If both fail, the environment, setup, or mapping is broken—never treat that as a passing CAS check.

### 8.4. What Infrastructure Issues Can Still Fail This Test?

- Container not ready yet; bucket/collection not provisioned.
- A thread stalls under CI CPU contention, timing out `loaded.await`.
- Spring Data converter fails rather than throwing a CAS conflict.
- Missing runtime permissions, network drop, or stopped container.
- Another test modifies the **same key** due to a fixed fixture key.
- Cleanup runs before futures finish if test lifecycle handling is wrong.

That is why the test uses **UUID keys**, keeps both futures inside one test class, and sets explicit timeouts on barriers/`get()` rather than `Thread.sleep(500)` to manufacture a race.

### 8.5. Why Avoid Thread.sleep to Force a Race?


## 9. Behavior on Conflict: Reject or Retry?

The test in Section 8 intentionally **does not retry**. One reservation succeeds, one is rejected, and 9 units remain. That is the right outcome for **a single optimistic write without retries**, though not the final outcome when the business flow wants to fulfill both requests.

There are two distinct contracts:

| Contract | Handling the Writer That Lost CAS | Expected Stock from 10 with 2 Requests |
| --- | --- | --- |
| **Fail fast** | Return conflict/409; caller decides whether to retry | 9 and one request fails |
| **Bounded retry** | Read fresh state, re-check invariants, save with new CAS | 8 if both requests are valid and retry succeeds |
| **Out of stock** | Re-read sees insufficient units | Never negative; reject remaining request |
| **Infrastructure error** | Timeout, auth failure, ambiguous mutation | Never treat as CAS; classify separately |

**Never write a test asserting “both threads must succeed” against code with only a single `save`.** That belongs to service retry/idempotency logic, not CAS itself.

### 9.1. Proper Retry: Always Re-Read the Document Before Writing Again

Example business service with a small retry budget:

~~~java
package com.example.shop.inventory;

import org.springframework.dao.OptimisticLockingFailureException;

public class StockReservationService {

    private static final int MAX_ATTEMPTS = 5;
    private final StockRepository stocks;

    public StockReservationService(StockRepository stocks) {
        this.stocks = stocks;
    }

    public StockDocument reserveOneWithRetry(
            String key, String writer) {

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            // Each attempt must read the latest CAS and state.
            StockDocument current =
                stocks.findById(key).orElseThrow();

            // May throw a domain error if available_units == 0.
            // This error MUST NOT be retried as a CAS conflict.
            current.reserveOne(writer);

            try {
                return stocks.save(current);
            } catch (OptimisticLockingFailureException conflict) {
                if (attempt == MAX_ATTEMPTS) {
                    throw conflict;
                }
                // Next iteration reloads; never re-saves stale current.
            }
        }
        throw new IllegalStateException("Unreachable");
    }
}
~~~

This is a **foundational algorithm**, not a complete production implementation. Real applications add backoff + jitter, timeouts, metrics, cancellation, idempotency, and handling for ambiguous connection errors where it is unknown whether the mutation applied.

Never retry unrelated exceptions like `DocumentNotFoundException` or authentication failures under the same policy without verifying the cause and intended behavior.

### 9.2. Wrong Retry Pattern: Retrying the Exact Stale Object

~~~java
StockDocument stale = stocks.findById(key).orElseThrow();

for (int attempt = 0; attempt < 5; attempt++) {
    try {
        stocks.save(stale); // If CAS is stale, retrying keeps the same stale CAS.
    } catch (OptimisticLockingFailureException ignored) {
        // WRONG: neither reloads state nor recomputes changes.
    }
}
~~~

A stale CAS will not magically become fresh simply by sleeping or retrying `save`. Business actions must also be **recomputed over the new state** to avoid clobbering quantities updated by another request.

### 9.3. Deterministic Retry Test

Even before injecting the retry service into the test slice, we can verify **reload-and-second-write semantics**:

~~~java
@Test
void aRejectedReservationCanSucceedAfterReload() {
    String key = "it::" + UUID.randomUUID()
        + "::stock::retry";

    try {
        stocks.save(new StockDocument(key, "coffee-250g", 10));

        StockDocument first = stocks.findById(key).orElseThrow();
        StockDocument stale = stocks.findById(key).orElseThrow();

        first.reserveOne("A");
        stocks.save(first); // 10 -> 9

        stale.reserveOne("B");
        assertThrows(
            OptimisticLockingFailureException.class,
            () -> stocks.save(stale));

        // B must reload before trying again.
        StockDocument refreshed =
            stocks.findById(key).orElseThrow();

        assertEquals(9, refreshed.getAvailableUnits());

        refreshed.reserveOne("B");
        stocks.save(refreshed); // 9 -> 8

        StockDocument finalState =
            stocks.findById(key).orElseThrow();

        assertEquals(8, finalState.getAvailableUnits());
        assertEquals("B", finalState.getLastWriter());
    } finally {
        if (stocks.existsById(key)) {
            stocks.deleteById(key);
        }
    }
}
~~~

This test clearly contrasts **no retry gives one success** vs **reload and retry allows two successes**. It also confirms CAS does not permanently “lock” a document after a conflict.

### 9.4. Out of Stock: The Invariant Matters More Than Retry Count

If `available_units = 1` and two requests both try to reserve 1:

1. Both initially read 1 / CAS C0.
2. One writer saves successfully, leaving 0 / CAS C1.
3. The second writer hits CAS mismatch.
4. On retry, the losing writer reads 0.
5. Domain `reserveOne` must throw an **out-of-stock** error and never persist `-1`.

Tests must assert **final `available_units == 0`** and **only one reservation accepted**. If a test only asserts that a CAS exception occurred without checking business invariants, negative inventory could still slip through in the retry path.

### 9.5. Timeouts or Ambiguous Mutation Outcomes Differ from CAS Mismatch

In distributed systems, a client can time out after the Server applied a mutation but before the client received the response. That is an **ambiguous outcome**, unlike a Server-confirmed CAS mismatch.

- A CAS mismatch confirms the expected CAS no longer matched.
- On a timeout/ambiguous mutation, it is **uncertain** whether the operation succeeded or failed.
- Blindly retrying a stock-decrement command without an idempotency key risks **decrementing twice**.
- Query state/reconcile or use an explicit idempotency protocol.

**Never catch `Exception.class` and retry as if it were a CAS mismatch.** That operational bug causes duplicate side effects.

## 10. Idempotency: A Resent Request Is Not a New Request

CAS prevents lost updates between two snapshots, yet does not stop a client from retrying the same **business command** with a fresh read or after a timeout.

Example:

~~~text
Order requestId = req-789
Client sends reserveOne(req-789)
Response is lost
Client resends reserveOne(req-789)

If we simply read latest stock and subtract 1:
  We can subtract twice for the exact same request.
~~~

Distinguish clearly:

- **Concurrency control:** CAS checks whether a document version changed.
- **Idempotency:** an already-processed `requestId` is not applied again.
- **Transactional consistency:** multiple documents/side-effect records commit together.

### 10.1. Idempotency Design Approaches

1. Create an operation document with a deterministic key, e.g. `reservation::req-789`, written insert-only with processing state.
2. When stock and operation records must update atomically, consider Couchbase Transactions, outbox patterns, or reconciliation workflows.
3. Operation tokens can be recorded inside the Stock document for single-document atomicity, provided you **never let an array of request IDs grow unboundedly**.
4. Set expiry/retention on idempotency records matching the business duplicate window.
5. Test replaying a request **after the first attempt succeeded**, not only two requests with distinct IDs.

Storing only `last_writer` in the Stock example **is insufficient** to block replayed old requests; it exists merely to observe the winner in CAS tests.

### 10.2. Required Test Cases for Idempotent Reservations

| Scenario | Expectation |
| --- | --- |
| `req-1` first time | Decrements by 1 exactly once |
| `req-1` resent after lost response | Does not decrement a second time |
| `req-1` and `req-2` compete, enough stock | Both succeed per retry/transaction policy |
| `req-1` and `req-2` compete, only 1 unit left | Only one accepted; stock never negative |
| Timeout between stock update and operation record | Reconciliation determines exact state |
| Same idempotency key with different payload | Rejected or handled explicitly, never silent |

A pure CAS test **is not enough** to prove all idempotency scenarios; keep a dedicated suite when idempotency is a product feature.

## 11. Write Paths That Can Accidentally Bypass CAS Guards

Having `@Version` on an entity class does not guarantee **every code path in the application** uses CAS. Audit all paths:

- Repository `save(entity)` with version mapping.
- `CouchbaseTemplate` executing save/replace per its API and metadata.
- Direct SDK `Collection.upsert(...)` called unconditionally.
- SDK `Collection.replace(...)` **with vs without** `ReplaceOptions.cas(...)`.
- Sub-document `mutateIn(...)` **with vs without** `MutateInOptions.cas(...)`.
- SQL++ `UPDATE` by predicate with or without version checks.
- Transaction wrappers with their own conflict/rollback semantics.

| Mutation Path | Automatic CAS Because Java Entity Has `@Version`? | What to Test |
| --- | --- | --- |
| Spring Data repository saves loaded entity | Per repository mapping/version | Test stale snapshot |
| Spring Data `CouchbaseTemplate` saves entity | Per specific API/config | Test that template path directly |
| SDK `replace` with `cas(expected)` | Yes, SDK CAS condition | Test `CasMismatchException` |
| SDK `replace` without CAS | No expected CAS from caller | Test lost-update risk if used |
| Regular SDK `upsert` | Does not inspect Java `@Version` | Never substitute for CAS-safe RMW |
| SDK sub-document `mutateIn` with CAS options | Yes if expected CAS passed | Test path + metadata |
| SQL++ `UPDATE` by field | Does not understand Java `@Version` | Test predicate/version/transaction semantics |

**Rule:** test the exact write path used in production. Never test repository `save` and claim an SDK `upsert` in another adapter is equally safe.

### 11.1. Sub-Document Mutations and CAS

Sub-document `mutateIn` edits a path without transmitting the whole JSON body, while **the same document still carries CAS metadata**. If business rules require “update only if the document has not changed”, pass CAS options on the sub-document mutation:

~~~java
import static com.couchbase.client.java.kv.MutateInOptions.mutateInOptions;
import com.couchbase.client.java.kv.MutateInSpec;
import java.util.List;

var before = collection.get(key);

collection.mutateIn(
    key,
    List.of(MutateInSpec.upsert("last_writer", "sdk-A")),
    mutateInOptions().cas(before.cas())
);
~~~

The snippet above **does not reserve stock**; it only illustrates a CAS guard on a sub-document path. If incrementing/decrementing quantities atomically with subdoc counters, understand counter operation semantics and domain invariants; a counter mutation does not enforce `available_units >= 1` by itself.

### 11.2. SQL++ UPDATE Is a Separate Test

A SQL++ `UPDATE` does not automatically apply Spring Data Java entity optimistic locking just because the class has `@Version`. If the project executes SQL++ mutations, test predicates using `META().cas` or the appropriate transaction/guard mechanism **for your Server version**, verifying the modified document count and final state.

Never write `UPDATE ... WHERE id = ...` without a CAS condition and treat it as equivalent to a versioned repository `save`.

## 12. CAS and Multi-Document Transactions

Suppose confirming an order must:

1. Decrement stock in `warehouse.stocks`.
2. Update `sales.orders` to CONFIRMED.
3. Write an operation/outbox event.

CAS on Stock protects **a single document**, and does not guarantee all three mutations commit together. Stock could decrement while updating Order fails.

### 12.1. Distinguish Test Questions

| Question | Mechanism to Verify |
| --- | --- |
| Can two writers updating the same Stock lose updates? | Per-document CAS |
| Do Stock and Order commit/abort together? | Couchbase Transactions or workflow consistency |
| Can Kafka side effects duplicate? | Outbox/idempotency |
| Does losing a node during writes affect durability? | Multi-node topology, replicas/quorum |
| Does SQL++ immediately see mutations? | Index consistency and query options |

A single-node Couchbase container can verify **CAS behavior** and basic transaction flows, but is insufficient for multi-node failover/quorum scenarios.

### 12.2. @Transactional Does Not Mean JPA-Style Test Rollback

Do not assume adding `@Transactional` to a JUnit test rolls back all Couchbase data automatically. Spring Data Couchbase transaction configuration and Couchbase SDK Transactions have distinct mechanics that must be verified per version. Tests should **clean up created document keys** explicitly.

### 12.3. Transaction Conflicts Are Not Just One CAS Exception

Transactions perform internal retries and conflict resolution depending on SDK/configuration. When a test requires atomicity, inspect **both documents** after commit/abort rather than merely asserting an exception. The CAS tests in Sections 6 and 8 focus on **non-transactional KV writes** to highlight pure compare-and-swap behavior.

## 13. TTL, Removal, and Recreation Between Two Snapshots

A race is not limited to two `replace` calls. For example:

~~~text
Writer A: GET key -> CAS C0
Writer B: REMOVE key
Writer C: INSERT key again -> CAS Cnew
Writer A: REPLACE key with C0
~~~

Writer A's expected CAS is no longer valid. Depending on timing and operation, the Server can return **not found** if deleted, or **CAS mismatch** if recreated. Do not write brittle tests assuming every delete race throws one fixed exception.

### 13.1. TTL Can Make a Document Disappear Between Read and Write

If Stock has a short TTL and expires before the writer saves:

- This can surface as `DocumentNotFound`, not a typical stale-CAS conflict.
- Do not silently recreate the document with `upsert` if business policy treats missing stock as an error.
- Specify expiry behavior on updates: mutations can preserve, clear, or reset TTL depending on SDK/options.
- Test TTL separately against the **server clock** and deadline-bounded polling, never Java `Clock.fixed` to fake server time.

### 13.2. CAS Tokens and the ABA Pattern

ABA in the sense that body values return to their prior state:

~~~text
Body 10 (CAS C0) -> Body 9 (CAS C1) -> Body 10 (CAS C2)
~~~

Even though the body reads 10 again, a writer holding CAS C0 **must not assume it is still valid**. CAS protects the **mutation version**, not plain JSON content equality. This shows why “just save if current body equals old snapshot” is a flawed lost-update check.

### 13.3. CAS Does Not Guarantee Business Ordering


## 14. Reactive: Keep the Same Proof, Ensure Subscription

With reactive Spring Data Couchbase, you can define:

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveStockRepository
        extends ReactiveCouchbaseRepository<StockDocument, String> {
}
~~~

An unsubscribed `Mono` publisher typically **runs no I/O**. Therefore reactive CAS tests require `StepVerifier` or explicit subscription rather than constructing two `Mono`s and asserting mock data.

### 14.1. Deterministic Reactive Stale CAS

Pattern using `Mono.zip` to load both snapshots and then save A before B:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.springframework.dao.OptimisticLockingFailureException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Mono<Void> race = Mono.zip(
        reactiveStocks.findById(key),
        reactiveStocks.findById(key))
    .flatMap(pair -> {
        StockDocument a = pair.getT1();
        StockDocument b = pair.getT2();

        assertEquals(a.getCas(), b.getCas());

        a.reserveOne("A");
        b.reserveOne("B");

        // Save A first, then B, while both read V0.
        return reactiveStocks.save(a)
            .then(reactiveStocks.save(b))
            .then();
    });

StepVerifier.create(race)
    .expectError(OptimisticLockingFailureException.class)
    .verify();

// Read back from server to assert available_units = 9
// and last_writer = "A", then clean up the test-owned key.
~~~

This is a **stale-snapshot test in a reactive chain**, not two writes executing concurrently. `Mono.zip` ensures both reads complete before saving starts. To test two genuinely concurrent reactive saves, load two snapshots first, run writes concurrently, and capture **both success and conflict** rather than letting one error terminate the pipeline and lose the other writer's outcome.

### 14.2. Reactive Cleanup Must Actually Execute

~~~java
StepVerifier.create(reactiveStocks.deleteById(key))
    .verifyComplete();
~~~

Calling `reactiveStocks.deleteById(key);` and discarding the publisher provides zero proof cleanup executed. `StepVerifier.withVirtualTime` does not fast-forward CAS, bootstrap, index builds, or server TTL.

### 14.3. Never Block the Event Loop

In test setup, you can use the blocking SDK to provision keyspaces before testing the reactive repository, but **never** put `block()` inside production reactive pipelines to handle CAS. For reactive retries, use `retryWhen` **only on classified errors**, with a retry budget, regenerating the operation **after re-reading fresh state**. If the upstream publisher holds a stale entity, resubscribing repeatedly will never fix CAS.

## 15. Monitoring and Performance When a Hot Document Receives Heavy Writes

CAS prevents lost updates, yet a document written too frequently can still become a hot key:

~~~text
100 requests read Stock K / CAS C0 together
    |
    +--> One writer commits
    |
    +--> Many writers lose CAS
                |
                +--> Reload + Retry causes extra I/O
                |
                +--> Competing again on the new version
~~~

### 15.1. Metrics to Measure

| Metric | Meaning |
| --- | --- |
| `stock_cas_conflicts_total` | Mutations failing due to optimistic lock |
| `stock_cas_retry_attempts_total` | Total retries after conflict |
| `stock_cas_retry_exhausted_total` | Requests exhausting retry budget |
| `stock_reservation_rejected_total` | Domain rejections such as out-of-stock |
| `stock_reservation_latency` | Latency and p95/p99 |
| `stock_hot_key_write_rate` | Write rate on hot keys, safely aggregated |
| `stock_ambiguous_mutations_total` | Timeouts / ambiguous mutation outcomes |
| `stock_negative_inventory_violations_total` | Invariant violations, target zero |

Never lump CAS conflicts together with out-of-stock rejections. Conflicts can succeed on retry; out-of-stock is a domain outcome. Track final retries, post-retry success rate, and infrastructure error rates to separate contention from outages.

### 15.2. When to Redesign a Hot Key?

If retry storms drive latency up:

- Limit the number of writers updating a single document concurrently.
- Use queues or serialized processors if the domain accepts ordered coordination.
- Partition/shard inventory when the consistency model allows it.
- Evaluate atomic KV/sub-document operations if invariants still hold.
- Add admission control, backoff + jitter, and request deadlines.
- Use event logs/operation documents and reconciliation where appropriate.
- Measure impact against realistic workloads rather than extrapolating from a two-thread concurrency test.

These options **do not automatically replace CAS**; they are contention-management and system-design techniques.

## 16. Classifying CAS, Mapping, and Infrastructure Failures

| Symptom | Possible Cause | Diagnosis |
| --- | --- | --- |
| Both writers succeed from same snapshot | Missing CAS guard or race not reproduced | Check `@Version`, SDK options, and barrier |
| No conflict in thread test | Writer B read after writer A saved | Compare both `readCas`; put latch after read |
| Both writers fail | Bucket, mapping, network, or permission error | Inspect actual exception class |
| Null CAS token after read | Broken `@Version`/newness mapping | Compare with SDK `get().cas()` |
| SDK throws `CasMismatchException`, repo differs | Cross-layer exception translation | Check Spring exception taxonomy |
| Retries repeatedly fail | Retrying the exact stale entity | Reload and recompute on every attempt |
| Stock drops by 2, only one request recorded | Idempotency / ambiguous outcome bug | Operation IDs, events, and reconciliation |
| App reports two successes, stock drops by 1 | Lost update or premature success response | Compare accepted commands with real state |
| Flips PASS/FAIL by CPU load | Sleeping instead of synchronizing | Use latches and finite timeouts |
| Passes alone, FAILS in suite | Key collisions or cross-test cleanup | UUIDs/ownership, no `deleteAll` |
| Document not found instead of CAS mismatch | Document removed or expired via TTL | Check delete/recreate race |
| Reactive test performs no mutation | Unsubscribed `Mono`/`Flux` | Use `StepVerifier` and terminal signals |

**Catch only CAS errors when testing CAS.** An `assertThrows(Exception.class, ...)` can PASS simply because Docker isn't running, proving nothing about optimistic locking.

### 16.1. API Error Responses Must Match the Contract

An adapter may translate `OptimisticLockingFailureException` to HTTP 409, domain out-of-stock to a business rejection, invalid quantities to a validation error, and timeouts to a state requiring verification. **HTTP status codes are API design choices**, not issued by Couchbase automatically. Adapter unit tests verify response mapping; these integration tests verify the underlying persistence cause.

### 16.2. Log Enough to Investigate Without Leaking Data

Log synthetic test keys, synthetic operation IDs, retry counts, and durations. Never log passwords, PII, full production JSON, or credentials. CAS tokens are technical metadata and do not belong in public APIs.

## 17. Designing a Multi-Layered CAS Test Suite

| Test Class | Focus | Real Couchbase? |
| --- | --- | --- |
| `StockPolicyTest` | Disallow negative stock | Not needed |
| `StockCasStaleIT` | Two snapshots, second writer rejected | Yes |
| `StockCasConcurrentIT` | Two threads sharing CAS, exactly one success | Yes |
| `StockCasSdkIT` | Direct CAS with `ReplaceOptions.cas` | Yes |
| `StockReservationRetryIT` | Reload/recompute and post-retry state | Yes |
| `StockReservationIdempotencyIT` | Replayed request ID does not double-decrement | Yes, plus extra resources if needed |
| `StockCasReactiveIT` | Publisher/exception signals | Yes |
| `StockTtlRaceIT` | Expiry/remove between read and write | Yes |
| `StockTransactionIT` | Atomicity across Order + Stock | Yes, dedicated transaction config |
| `StockLoadIT` | Hot-key p95/p99 and retry contention | Representative environment |

### 17.1. CI Operations Checklist

1. Pin compatible Spring Boot/Spring Data/SDK/Testcontainers/Server versions.
2. Ensure Docker runtime and RAM/CPU quotas; missing Docker means **integration tests did not run**.
3. Provision exact bucket/scope/collection and wait for KV readiness.
4. Never use production URLs or credentials.
5. Seed every test with UUID keys and explicit ownership.
6. Use bounded-timeout barriers for concurrency, never sleeps guessing a race.
7. Clean up **after worker tasks finish**.
8. Classify infrastructure, conflict, and domain errors separately.
9. Avoid running heavy hot-key load in the same CI job as small regression suites if resources are tight.
10. Read final state back from the Server rather than inspecting only local Java objects.

### 17.2. Assertions Independent of Thread Scheduling

Without retry:

~~~text
successes == 1
CAS conflicts == 1
final available_units == 9
last_writer in {A, B}
last_writer == winner.writer
~~~

Never assert:

~~~text
Writer A always wins
new CAS == old CAS + 1
Writer B always finishes after writer A in wall-clock time
~~~

With retry, enough stock for two units:

~~~text
Both business operations with distinct IDs complete
available_units decreases by exactly 2
No negative stock
No duplicate operation IDs
~~~

**A test that throws no exception does not prove CAS safety unless it forced two snapshots to share the same version.**

## 18. Practice Exercise: Two Users Reserving the Last Seat

**Context:** a ticketing app uses `SeatInventory` documents:

~~~json
{
  "event_id": "evt-demo",
  "available_seats": 1,
  "last_reservation_id": null
}
~~~

Document key pattern `it::<runId>::seat::evt-demo`.

### 18.1. Requirements

1. Set up Testcontainers Couchbase and collection `events.seat_inventory`.
2. Define `SeatInventory` with `@Id`, `@Version`, and `@Field("available_seats")`.
3. Sequential test: load snapshots A and B first; A reserves, B saves with stale CAS.
4. Assert optimistic conflict, Server holds `available_seats=0` and `last_reservation_id="A"`.
5. Concurrent test using `CountDownLatch` holding both threads right after `findById`.
6. Allow either A or B to win, requiring **one success + one conflict** when no retries occur.
7. Add bounded retry; losing writer reloading zero must receive a domain sold-out error.
8. Test sending the same `requestId` twice and design explicit idempotency.
9. Cross-check CAS using SDK `get().cas()` and `replace(..., cas)`.
10. Clean up owned keys; never call `deleteAll`.

### 18.2. Outcome Diagram

~~~mermaid
flowchart TD
    A["A and B read seats=1, CAS C0"] --> B{"Who saves first?"}
    B --> C["Winner: seats=0, CAS C1"]
    C --> D["Loser CAS C0 -> conflict"]
    D --> E{"Loser retries?"}
    E -->|"No"| F["Returns conflict, seats stay 0"]
    E -->|"Yes"| G["Reloads seats=0"]
    G --> H["Domain rejects: sold out, never negative"]
~~~

### 18.3. Variant Starting with 2 Seats

If `available_seats=2` initially:

- Without retry: one success, one CAS conflict, 1 seat left.
- With reload-and-retry: two reservations with distinct IDs can both succeed, 0 seats left.
- Without CAS guard: risk reporting both succeeded while 1 seat still remains.

If only 1 seat exists initially, proper retries **cannot let both succeed**, because domain invariants override retries.

### 18.4. Self-Check Knowledge Quiz

1. **Where does CAS live?** Couchbase document metadata.
2. **What does `@Version` map to?** The CAS token.
3. **Is CAS a +1 counter?** No, it is an opaque token.
4. **Are two Java variables pointing to the same object two snapshots?** No.
5. **Why must A and B both read before any write?** So they share the same expected CAS.
6. **Should `loaded.countDown` run before or after `findById`?** After reading completes.
7. **Can two CAS writes from the same version both succeed?** No.
8. **Can a test assume writer A always wins?** No.
9. **Without retry, starting from 10 units with two requests, how many remain?** 9 when one succeeds.
10. **With valid retry for two requests, how many remain?** 8.
11. **Starting from 1 unit, what happens when the loser retries?** Domain out-of-stock/sold-out error.
12. **Does retrying the exact same stale entity fix CAS?** No.
13. **Which SDK option enables conditional replace?** `ReplaceOptions.cas(expectedCas)`.
14. **What is the usual SDK CAS exception?** `CasMismatchException`.
15. **What is the Spring exception?** `OptimisticLockingFailureException` or an appropriate subclass.
16. **Does CAS commit two documents atomically together?** No.
17. **Does TTL expiration always throw CAS mismatch?** No.
18. **Does an SDK `upsert` without CAS get protected automatically by `@Version`?** No.
19. **Does an unsubscribed reactive publisher run KV I/O?** Never assume so.
20. **Does CAS automatically deduplicate replayed request IDs?** No.

## 19. Checklist Before Concluding CAS Is Tested

- [ ] Tests run against real Couchbase Server, not Mockito alone.
- [ ] Bucket/scope/collection match the entity and are KV-ready.
- [ ] Entity has accurate `@Id` and `@Version` mappings.
- [ ] Never assign or increment CAS manually; let Server issue tokens.
- [ ] Seed with an isolated UUID key and reload to obtain real CAS.
- [ ] Read two independent snapshots **before writing**.
- [ ] Assert both snapshots start with the same initial CAS.
- [ ] Verify the stale writer throws an optimistic locking exception.
- [ ] Inspect final server state to catch lost updates.
- [ ] Include an SDK test with `ReplaceOptions.cas` and `CasMismatchException`.
- [ ] Use `CountDownLatch` after reads and before saves in concurrency tests.
- [ ] Apply timeouts to futures and barriers; clean up after workers finish.
- [ ] Never assume A or B always wins.
- [ ] Assert exactly one successful save and one CAS conflict without retry.
- [ ] Retries reload state and recompute actions with a bounded attempt limit.
- [ ] Test domain invariants when stock/seats run out.
- [ ] Maintain a dedicated idempotency policy when a `requestId` is replayed.
- [ ] Distinguish optimistic conflicts from ambiguous mutation timeouts.
- [ ] Verify SDK/template/SQL++/sub-document paths do not bypass CAS guards.
- [ ] Do not infer multi-document transactions or failover from CAS tests.
- [ ] Ensure reactive tests and cleanup subscribe.
- [ ] Never use fixed sleeps to manufacture races.
- [ ] CI reports missing infrastructure clearly instead of turning skipped tests into PASS.
- [ ] Expose conflict/retry/exhaustion metrics and safe logs.
- [ ] Perform academic content QA as a separate step from file authoring.

## Official References

- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Id`, `@Version`, CAS metadata.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): CRUD and optimistic locking.
- [Spring Data Couchbase — CouchbaseTemplate](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): template API and mapping.
- [Couchbase Java SDK — Concurrent Document Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html): CAS and conditional replace.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): read, replace/upsert, and CAS errors.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `mutateIn` and CAS options.
- [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): multi-document transactions and retries.
- [Testcontainers Java — Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/): `CouchbaseContainer` and `BucketDefinition`.
- [Testcontainers Java — JUnit Jupiter](https://java.testcontainers.org/test_framework_integration/junit_5/): container lifecycle.
- [Spring Boot — Testcontainers Support](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `ServiceConnection`, `CouchbaseConnectionDetails`.
- [Spring Boot — Data Couchbase Tests](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `DataCouchbaseTest`.
- [Project Reactor — StepVerifier](https://projectreactor.io/docs/test/release/reference/): reactive assertions and error signals.
