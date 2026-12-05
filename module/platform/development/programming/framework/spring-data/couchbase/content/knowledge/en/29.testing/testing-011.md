# StepVerifier for Reactive Repositories and Templates in Spring Data Couchbase

In **Spring Data Couchbase**, calling `ReactiveCouchbaseRepository.save(entity)` or `ReactiveCouchbaseTemplate.findById(...).one(id)` typically returns a **`Mono<T>`**, while multi-result queries return a **`Flux<T>`**. These are publishers: they describe an asynchronous stream emitting `onSubscribe`, `onNext`, `onError`, and `onComplete` signals. Merely creating a publisher in a test is **not enough** to prove the Couchbase command executed or that data was persisted.

`StepVerifier` from `reactor-test` lets you **subscribe** to a publisher and verify signal order, entity contents, errors, timeouts, backpressure, and cancellation. Used properly, it catches bugs that `assertNotNull(repository.save(entity))` completely misses: publishers never subscribed, missing SQL++ indexes, wrong bucket/scope/collection, unhandled `Mono.empty()`, swallowed CAS conflicts, or auditing reading the wrong principal in a reactive flow.

This lesson belongs to the **Testing** chapter of the `SPRING_DATA_COUCHBASE` module. We build our testing strategy from **Reactor operator unit tests** to **real Couchbase integration tests**, covering repositories, the fluent Template, SQL++, `@Version`/CAS, TTL, transactions, auditing, and Reactor Context. Each example distinguishes copy-ready snippets from parts needing fixtures/infrastructure—never treating a mocked `Mono.just(...)` as proof that the database wrote anything.

## 1. Learning Objectives and Scope

After this lesson, you will be able to:

1. Describe the signals of `Mono` and `Flux` accurately, and explain why `verify()` is the step that triggers execution.
2. Write `StepVerifier.create(...)` assertions for values, counts, completion, and errors.
3. Test repository `save`, `findById`, derived queries, and `deleteById` using real publishers.
4. Test fluent `ReactiveCouchbaseTemplate.upsertById/findById/findByQuery`, including scopes/collections and SQL++ consistency.
5. Write negative tests for `Mono.empty()`, optimistic-lock failures, missing permissions, or missing Query Indexes.
6. Verify created/modified auditors in the **Reactor subscriber context**.
7. Use `StepVerifier.withVirtualTime(...)` in the right place: scheduler-driven operators, **never simulating network or Couchbase server time**.
8. Test cancellation/backpressure/retries while avoiding side effects in pipelines that can resubscribe.
9. Organize Testcontainers/CI, fixture keys, SDK KV oracles, and a reliable test matrix.

## 2. Reactive Signals: What Is Actually Verified

```mermaid
sequenceDiagram
    participant T as StepVerifier
    participant P as Mono / Flux
    participant C as Couchbase Server

    T->>P: subscribe()
    P-->>T: onSubscribe(Subscription)
    T->>P: request(n)
    P->>C: KV / SQL++ operation
    C-->>P: Result, empty, or error
    alt Data present
      P-->>T: onNext(entity)
      P-->>T: onComplete()
    else Not found
      P-->>T: onComplete() with no onNext
    else Operation failed
      P-->>T: onError(throwable)
    end
```

Per the Reactive Streams contract:

- `onSubscribe`: the subscriber receives a `Subscription`.
- `onNext(T)`: emits at most the requested number of items; a `Mono<T>` emits **0 or 1** item.
- `onComplete`: the stream ends successfully; `Mono.empty()` simply completes and **never emits null**.
- `onError(Throwable)`: terminates with an error, with no subsequent `onComplete`.
- `cancel()`: the subscriber signals it wants no further items; **this is not a rollback** for Couchbase commands already sent to the server.

A `Flux<OrderDocument>` has no guaranteed ordering by ID or timestamp by default. If a SQL++ query has no `ORDER BY`, never write `expectNext(orderA, orderB)` relying on incidental order.

## 3. How StepVerifier Differs from Regular Assertions

| Test Approach | What It Proves | Limitation |
| --- | --- | --- |
| `assertNotNull(repo.save(order))` | The method returned a publisher object. | Does not prove subscription, mutation, or completion. |
| `StepVerifier.create(repo.save(order)).assertNext(...).verifyComplete()` | The publisher was subscribed, emitted a matching entity, and completed. | Needs an SDK oracle to prove the right collection if routing might be wrong. |
| `StepVerifier.create(repo.findById(id)).verifyComplete()` | The publisher completed without emitting items. | Only valid when intentionally testing a missing key. |
| `expectErrorMatches(predicate)` | The publisher terminated with an error matching the predicate. | Predicate must classify the error accurately, not just `e != null`. |
| `expectNextCount(n)` | Exactly `n` items were received in that verification segment. | Does not verify business fields of individual items. |
| `thenCancel()` | The subscriber canceled the subscription at that step. | Does not guarantee KV mutations did not commit. |
| `withVirtualTime(...)` | Fast-tests operators driven by a Reactor scheduler. | Does not speed up real network timeouts or Couchbase Server TTL. |

**Common oversight:** calling `expectNext(...)` or `expectComplete()` alone **does not execute the test**. You must terminate with `verify()`, `verifyComplete()`, `verifyError()`, or an equivalent verify method.

## 4. Dependencies and Version Compatibility

Gradle example in a Spring Boot app with BOM version management:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-couchbase-reactive")

    testImplementation("io.projectreactor:reactor-test")
    testImplementation("org.springframework.boot:spring-boot-starter-test")

    // When integrating Spring Security with reactive auditing:
    implementation("org.springframework.boot:spring-boot-starter-security")

    // When running real Couchbase via Testcontainers:
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    // Add the Couchbase module matching Testcontainers 1.x or 2.x.
}
```

In Testcontainers **2.x**, the Couchbase module typically uses coordinates `org.testcontainers:testcontainers-couchbase`; in **1.x**, artifact and package names differ. Never mix 2.x Javadoc snippets with 1.x dependencies. Keep core and Testcontainers modules on the same major version.

Reactor Test imports:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.test.StepVerifierOptions;
```

With the Spring Boot BOM, there is no need to override `reactor-core`, `reactor-test`, or `spring-data-couchbase` versions manually unless specific compatibility demands it. When upgrading Spring Data, check the Javadoc for the **resolved** release; fluent APIs and callback interfaces can vary across 4.x, 5.x, and 6.x.

**No Gradle/build execution was run while authoring this lesson**; commands and test snippets below are examples for learners to adapt in their projects.

## 5. Illustrative Entity and Repository

Assume bucket `shop_test`, scope `commerce`, and collection `orders` are already provisioned in the test environment.

```java
package example.shop.persistence;

import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    private String tenantId;
    private String status;

    @Version
    private long version;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant lastModifiedAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String lastModifiedBy;

    public OrderDocument() {}

    public OrderDocument(
            String id, String tenantId, String status) {
        this.id = id;
        this.tenantId = tenantId;
        this.status = status;
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public long getVersion() { return version; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getLastModifiedAt() { return lastModifiedAt; }
    public String getCreatedBy() { return createdBy; }
    public String getLastModifiedBy() { return lastModifiedBy; }
}
```

Reactive repository:

```java
package example.shop.persistence;

import reactor.core.publisher.Flux;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {

    Flux<OrderDocument> findByStatus(String status);

    Flux<OrderDocument> findByTenantIdAndStatus(
        String tenantId, String status);
}
```

Watch the imports: Couchbase's `@Scope` and `@Collection` belong to `org.springframework.data.couchbase.repository`, not Spring bean scoping. Couchbase `@Version` maps CAS metadata; never increment it manually like a revision counter.

The two derived queries above typically use the SQL++ Query Service, so tests need `query_select` permission and matching indexes. `findById` normally takes the KV path—one passing `findById` does not prove SQL++ finders work.

## 6. Setting Up Integration Test Infrastructure

**Unit tests** with mock repositories are great for Reactor service logic. However, to verify mapping, CAS, SQL++, transactions, TTL, or real Couchbase behavior, you need a properly provisioned **test Couchbase Server**.

Testcontainers 2.x setup example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest(properties =
    "spring.data.couchbase.bucket-name=shop_test")
@Testcontainers
class ReactiveCouchbaseIT {

    @Container
    @ServiceConnection
    static CouchbaseContainer couchbase =
        new CouchbaseContainer(
            DockerImageName.parse(
                System.getProperty("it.couchbase.image")
            )
        ).withBucket(new BucketDefinition("shop_test"));

    @Test
    void contextLoads() {
        // After scope/collection/indexes have been provisioned.
    }
}
```

This is only an **infrastructure skeleton**, not a full test with auto-created collections and indexes. Set system property `it.couchbase.image` to a CI-approved image/version, and provision `commerce.orders` and indexes using a setup identity in tests. `@ServiceConnection` requires compatible Spring Boot/Testcontainers integration; do not mix version imports.

### Restricting Application Account Privileges

Containers are usually bootstrapped with admin credentials. If the application under test also runs with admin credentials, missing `query_select` or collection-permission bugs can stay hidden. Maintain:

- Setup/admin identity: provisions buckets, scopes, collections, and indexes.
- Application-under-test identity: holds only required KV/Query permissions.
- Negative-test identity: intentionally lacks KV or Query permissions to test failures.
- SDK oracle: reads raw JSON/CAS using the setup account in the exact keyspace.

This is an integration testing requirement, not something `StepVerifier` handles automatically.

## 7. Fixture Structure and Isolation

A shared test database can hold documents from previous tests. Avoid:

```java
// Do not use as cleanup in a shared cluster:
repository.deleteAll();
```

Use unique keys per test:

```java
String orderId = "it::orders::" + java.util.UUID.randomUUID();

OrderDocument candidate =
    new OrderDocument(orderId, "tenant-acme", "NEW");
```

During cleanup, remove only keys created by the test in the right collection, ideally in `@AfterEach` or a lifecycle fixture. Even for intentionally failing tests, cleanup must run when `StepVerifier` assertions fail. One pattern is tracking IDs and using the SDK setup account to remove them idempotently without wiping the entire collection.

### Fixtures Must Establish Preconditions

Before testing `findById`, confirm the key was seeded. Before testing CAS conflicts, load two **independent instances** sharing the same CAS. Before testing SQL++, ensure indexes are ONLINE and the user has Query privileges. Before testing TTL, configure short test expiry rather than production data.

You can chain `save(...).flatMap(...)` to seed and verify inside a single `StepVerifier`; just be mindful if `repository.save` returns a mutated entity so it isn't shared across concurrent tests.

## 8. Basic StepVerifier API for Mono

Example completely independent of Couchbase:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class StepVerifierBasicsTest {

    @Test
    void emitsExactlyOneValueThenCompletes() {
        StepVerifier.create(Mono.just("CREATED"))
            .expectSubscription()
            .expectNext("CREATED")
            .verifyComplete();
    }

    @Test
    void emptyMonoHasNoOnNext() {
        StepVerifier.create(Mono.<String>empty())
            .expectSubscription()
            .verifyComplete();
    }

    @Test
    void failedMonoMustProduceOnError() {
        StepVerifier.create(
                Mono.<String>error(
                    new IllegalArgumentException("invalid order")
                )
            )
            .expectError(IllegalArgumentException.class)
            .verify();
    }
}
```

From these three tests:

- `Mono.just(value)`: emits one `onNext(value)`, then `onComplete`.
- `Mono.empty()`: emits only `onComplete`, never `null`.
- `Mono.error(e)`: emits `onError(e)` instead of normal completion.
- Both `verifyComplete()` and `verify()` subscribe and verify; `expectNext(...)` does **not** run on its own.

### Add Timeouts to DB Tests

When testing real Couchbase operations, apply a finite timeout:

```java
StepVerifier.create(publisher)
    .expectNextMatches(item -> item != null)
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(10));
```

`publisher` is the test's `Mono<T>`/`Flux<T>`. Reactor Test does not guarantee short default timeouts on every verify call; prevent tests from hanging indefinitely on network/DB outages.

## 9. Testing repository.save: Entity and Terminal Signals

This is an **integration test body** with an injected `ReactiveOrderRepository orders` and provisioned collection:

```java
String id = "it::save::" + java.util.UUID.randomUUID();

OrderDocument newOrder =
    new OrderDocument(id, "tenant-acme", "NEW");

StepVerifier.create(orders.save(newOrder))
    .assertNext(saved -> {
        assertEquals(id, saved.getId());
        assertEquals("NEW", saved.getStatus());
        assertEquals("tenant-acme", saved.getTenantId());

        // Never assert CAS == 1, 2, 3: CAS is an opaque token.
        assertTrue(saved.getVersion() != 0L);
    })
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(10));
```

Include JUnit assertion imports and test context setup. The `version` field maps CAS when `@Version` is present; verify exact mapping for your resolved release. In a plain test with auditing enabled without an actor, `createdBy` may be blank—do not assert that field unless the fixture supplies an auditor.

**Do not write:**

```java
Mono<OrderDocument> save = orders.save(newOrder);
assertNotNull(save); // Does not prove the document was saved.
```

Nor should you call bare `save.subscribe()` and assert immediately, because subscription is asynchronous and errors can be missed. `StepVerifier` coordinates subscription and terminal signals so tests produce deterministic results.

## 10. Testing repository.findById After Writing

One way to avoid races is **chaining write and read in the same publisher**:

```java
String id = "it::roundtrip::" + java.util.UUID.randomUUID();
OrderDocument candidate =
    new OrderDocument(id, "tenant-acme", "NEW");

Mono<OrderDocument> roundTrip =
    orders.save(candidate)
        .flatMap(saved -> orders.findById(saved.getId()));

StepVerifier.create(roundTrip)
    .assertNext(found -> {
        assertEquals(id, found.getId());
        assertEquals("NEW", found.getStatus());
        assertTrue(found.getVersion() != 0L);
    })
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(10));
```

`flatMap` subscribes to `findById` only after the save publisher emits, avoiding a parallel race where read fires before write like `Mono.zip(save, find)`.

**Important:** this proves save/read work through the same repository, **not that the keyspace is right** if the repository is misconfigured to another collection where both operations hit the same wrong target. The SDK oracle section below addresses this gap.

### Testing Empty on a Missing Key

```java
String missingId =
    "it::missing::" + java.util.UUID.randomUUID();

StepVerifier.create(orders.findById(missingId))
    .expectSubscription()
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(10));
```

Never expect `null` from `Mono<OrderDocument>`. Never turn empty into an error if the repository contract returns empty for missing keys. At the service layer, use `switchIfEmpty(Mono.error(...))` to translate missing entities into domain errors.

## 11. Testing Services Translating Mono.empty to a Domain Error

Example service:

```java
package example.shop.application;

import reactor.core.publisher.Mono;

public final class OrderLookupService {

    private final ReactiveOrderRepository orders;

    public OrderLookupService(ReactiveOrderRepository orders) {
        this.orders = orders;
    }

    public Mono<OrderDocument> requireOrder(String id) {
        return orders.findById(id)
            .switchIfEmpty(Mono.error(
                new OrderNotFoundException(id)
            ));
    }
}
```

Domain exception:

```java
package example.shop.application;

public class OrderNotFoundException
        extends RuntimeException {

    public OrderNotFoundException(String id) {
        super("Order not found");
    }
}
```

Test:

```java
StepVerifier.create(
        lookupService.requireOrder(
            "it::missing::" + java.util.UUID.randomUUID()
        )
    )
    .expectErrorMatches(error ->
        error instanceof OrderNotFoundException
    )
    .verify(java.time.Duration.ofSeconds(10));
```

This is a test fragment needing injected `lookupService` and imported domain/exception classes. `expectErrorMatches` should check a **meaningful error type**, not just `error != null`, since timeouts, missing permissions, or connection failures also emit errors.

## 12. Testing Flux from Derived Queries and SQL++ Indexes

For `ReactiveOrderRepository.findByStatus("NEW")`, results can contain multiple documents with **no guaranteed order** if the SQL++ query lacks `ORDER BY`. You can test via `collectList` once results are scoped by fixture tenant:

```java
String tenant = "it-tenant-" + java.util.UUID.randomUUID();

OrderDocument a = new OrderDocument(
    "it::a::" + java.util.UUID.randomUUID(),
    tenant,
    "NEW"
);
OrderDocument b = new OrderDocument(
    "it::b::" + java.util.UUID.randomUUID(),
    tenant,
    "NEW"
);

Mono<java.util.List<OrderDocument>> result =
    orders.saveAll(java.util.List.of(a, b))
        .thenMany(
            orders.findByTenantIdAndStatus(tenant, "NEW")
        )
        .collectList();

StepVerifier.create(result)
    .assertNext(list -> {
        assertEquals(2, list.size());

        var ids = list.stream()
            .map(OrderDocument::getId)
            .collect(java.util.stream.Collectors.toSet());

        assertTrue(ids.contains(a.getId()));
        assertTrue(ids.contains(b.getId()));
    })
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(20));
```

**Fixture prerequisites:** Query Service and an index for tenant/status must exist. Query indexes can lag right after KV writes; `thenMany` enforces subscription order, **not** index catch-up. For deterministic tests, configure appropriate scan consistency (such as `REQUEST_PLUS` on supported Template/query paths) or bounded consistency polling in integration tests. Never rely on arbitrary 100 ms sleeps.

### Do Not Assert Incidental Ordering

Wrong:

```java
// Wrong if the query has no ORDER BY.
StepVerifier.create(orders.findByStatus("NEW"))
    .expectNext(a, b)
    .verifyComplete();
```

Better: assert an explicitly ordered query with `ORDER BY`, or assert the set of IDs/values on an isolated fixture. Also avoid `collectList()` on a potentially **unbounded** or huge `Flux`; keep queries and test datasets bounded.

## 13. ReactiveCouchbaseTemplate: Fluent KV Upsert and Find

Spring Data Couchbase provides `ReactiveCouchbaseTemplate`/`ReactiveCouchbaseOperations` to specify domain types and options via a fluent API.

Integration test example:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;

String id = "it::template::" + java.util.UUID.randomUUID();
OrderDocument order =
    new OrderDocument(id, "tenant-acme", "NEW");

Mono<OrderDocument> writeThenRead =
    reactiveTemplate
        .upsertById(OrderDocument.class)
        .one(order)
        .flatMap(saved ->
            reactiveTemplate
                .findById(OrderDocument.class)
                .one(saved.getId())
        );

StepVerifier.create(writeThenRead)
    .assertNext(found -> {
        assertEquals(id, found.getId());
        assertEquals("NEW", found.getStatus());
    })
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(10));
```

Here `reactiveTemplate` is injected from the test context. `upsertById(...)` has **upsert** (create-or-replace) semantics, unlike insert-only; to enforce duplicate key checks, use `insertById(...)` and test the duplicate error.

**Notably:** if a Template has custom converter/callback wiring, auditing behavior can differ from repositories. Test the exact Template bean injected in production rather than treating `repository.save` tests as proof all Templates are configured properly.

## 14. Testing inScope/inCollection on the Fluent Template

With multiple scopes/collections, use explicit overrides in tests:

```java
Mono<OrderDocument> pipeline =
    reactiveTemplate
        .upsertById(OrderDocument.class)
        .inScope("commerce")
        .inCollection("orders")
        .one(order)
        .flatMap(saved ->
            reactiveTemplate
                .findById(OrderDocument.class)
                .inScope("commerce")
                .inCollection("orders")
                .one(saved.getId())
        );
```

In modern Spring Data Couchbase fluent APIs, `inScope(...)` transitions to a step exposing `inCollection(...)`. Check the Javadoc for your exact version rather than copying a newer fluent chain onto an older dependency.

**Common mistake:** `inScope("commerce")` does not switch the bucket bound to the Template. In multi-bucket apps, verify `CouchbaseClientFactory`/Template targets the right bucket and confirm with a raw KV oracle.

This test should seed the **same ID in a different collection** with a different status as a negative control, avoiding false confidence from a misrouted pipeline succeeding on the wrong collection.

## 15. ReactiveCouchbaseTemplate.findByQuery and Consistency

The Template exposes a fluent SQL++ query operation:

```java
import com.couchbase.client.java.query.QueryScanConsistency;

import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

var criteria = Query.query(
    QueryCriteria.where("tenantId").is(tenant)
);

Flux<OrderDocument> queried =
    reactiveTemplate
        .findByQuery(OrderDocument.class)
        .consistentWith(QueryScanConsistency.REQUEST_PLUS)
        .matching(criteria)
        .all();
```

`REQUEST_PLUS` waits for indexes up to query time to support read-after-write where appropriate; it can increase latency and **does not** create indexes, grant `query_select` privileges, or guarantee business ordering without `ORDER BY`.

Test:

```java
StepVerifier.create(queried.collectList())
    .assertNext(rows -> {
        assertFalse(rows.isEmpty());
        assertTrue(rows.stream().allMatch(
            row -> tenant.equals(row.getTenantId())
        ));
    })
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(20));
```

This is a **test fragment**, requiring seeded fixtures, indexes, permissions, and version-appropriate imports. You can narrow criteria by adding status:

```java
Query query = Query.query(
    QueryCriteria.where("tenantId").is(tenant)
        .and("status").is("NEW")
);
```

Some projects configure custom query/Template rules that emit a distinct SQL++ type discriminator; if a test finds nothing, inspect `_class`, indexes, tenant filters, and scan consistency before changing `expectNextCount`.

## 16. SDK KV Oracle: Verifying Real Data and Keyspaces

A test like `template.upsertById(...).one(order).flatMap(saved -> template.findById(...).one(id))` can pass even when **both operations point to the wrong collection**. You need an independent oracle: the Java SDK reading the raw document at the exact required **bucket.scope.collection**.

Example after `StepVerifier` confirms the save succeeded:

```java
import com.couchbase.client.java.Cluster;

var sdkResult = sdkCluster
    .bucket("shop_test")
    .scope("commerce")
    .collection("orders")
    .get(id);

var raw = sdkResult.contentAsObject();

assertEquals("NEW", raw.getString("status"));
assertEquals("tenant-acme", raw.getString("tenantId"));
```

This **integration test snippet** runs outside the event loop after `StepVerifier` completes; `sdkCluster` comes from the test context and `id` is the saved key. Calling the blocking SDK on the test thread as an oracle is completely different from blocking a production event loop.

### Checking @Version Against CAS

If the entity uses `@Version long`, after materializing via Spring Data you can compare `entity.getVersion()` with `sdkResult.cas()` for the **same document in the same keyspace**. However:

- CAS is opaque metadata; never assert increments like 1, 2, 3.
- Do not compare CAS across collection A and collection B even for identical IDs.
- Never add a JSON `version` field as a substitute for CAS.
- Any raw SDK mutation makes previously loaded Spring Data entities stale.

### Why Check Type Discriminators?

Spring Data Couchbase may write type metadata such as `_class`, or use type aliases and custom conversions. Raw SDK writes omit that mapping automatically. A document created via raw SDK might be readable by KV yet skipped by a SQL++ repository finder's type predicate. Therefore the oracle should verify both critical JSON fields and Spring Data read-back.

## 17. Testing Insert-Only, Duplicate Keys, and Mono.error Outcomes

`ReactiveCouchbaseTemplate.upsertById(...)` uses create-or-replace semantics. When business rules forbid **overwriting** an existing document, test `insertById(...)` and duplicate key errors.

Integration test fragment:

```java
String id = "it::unique::" + java.util.UUID.randomUUID();

OrderDocument initial =
    new OrderDocument(id, "tenant-acme", "NEW");

StepVerifier.create(
        reactiveTemplate
            .insertById(OrderDocument.class)
            .one(initial)
    )
    .assertNext(saved ->
        assertEquals(id, saved.getId())
    )
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(10));

OrderDocument duplicate =
    new OrderDocument(id, "tenant-acme", "NEW");

StepVerifier.create(
        reactiveTemplate
            .insertById(OrderDocument.class)
            .one(duplicate)
    )
    .expectErrorMatches(error ->
        isDocumentAlreadyExists(error)
    )
    .verify(java.time.Duration.ofSeconds(10));
```

`isDocumentAlreadyExists(Throwable)` is a **test helper**, not a built-in Reactor/Spring Data API. Inspect the exception/cause chain for your Spring Data and Couchbase Java SDK versions; never check only `error != null` or grep for `"already exists"`.

After the negative insert, use the SDK oracle to confirm raw JSON/CAS was not overwritten by the duplicate attempt. Cross-layer exception translation may wrap the underlying SDK class in a different top-level Spring exception.

## 18. Testing removeById and Mono<Void>

A successful `Mono<Void>` **emits no `onNext`**. Verify terminal completion with `verifyComplete()` or `expectComplete().verify(timeout)`:

```java
String id = "it::delete::" + java.util.UUID.randomUUID();

Mono<Void> createThenRemove =
    orders.save(new OrderDocument(
            id, "tenant-acme", "NEW"
        ))
        .then(orders.deleteById(id));

StepVerifier.create(createThenRemove)
    .expectSubscription()
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(10));

StepVerifier.create(orders.findById(id))
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(10));
```

These two `StepVerifier` blocks subscribe sequentially in program order; the first completes before the second starts. To express it as a single pipeline:

```java
Mono<Boolean> deleted =
    orders.save(new OrderDocument(
            id, "tenant-acme", "NEW"
        ))
        .then(orders.deleteById(id))
        .then(orders.existsById(id));

StepVerifier.create(deleted)
    .expectNext(false)
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(10));
```

**Note:** some delete-by-ID APIs succeed even when the document does not exist; never assume `Mono<Void>` completion proves the document **existed** beforehand. If existence is a business precondition, load first or use an expected-semantics delete operation, then assert server state afterward.

On TTL expiry or direct SDK/SQL++ deletes, Spring domain callbacks do not fire automatically; this tests persistence, not an audit log.

## 19. Classifying Errors in StepVerifier Instead of “Any Error Passes”

A Couchbase error can surface directly from the SDK or be translated by Spring Data into a `DataAccessException`. Scenarios:

| Case | Semantic Meaning | Assertion to Distinguish |
| --- | --- | --- |
| Read non-existent key | `Mono.empty()` for standard repository `findById` | `verifyComplete()` without `expectNext`. |
| Duplicate key insert | Duplicate-document / write conflict | Exact error class/cause for version; not timeout. |
| Save entity with stale CAS | Optimistic locking conflict | `OptimisticLockingFailureException` or SDK CAS mismatch cause per release. |
| Missing Query privilege | Authorization/permission failure | Never accept “missing index” in place of permission error. |
| Missing index | Query planning/index failure | Query fixtures and user permissions verified beforehand. |
| Wrong bucket/scope/collection | Keyspace not found / routing failure | Never treat as an empty business result. |
| Service timeout | Network/timeout/ambiguous outcome | Never assume mutation definitely did not commit. |
| Converter failure | Mapping/serialization failure | Read raw JSON and inspect schema/aliases. |

Assertion pattern:

```java
StepVerifier.create(service.confirm(orderId))
    .expectErrorSatisfies(error -> {
        assertTrue(
            isOptimisticLockingFailure(error),
            "Expected CAS conflict, not any error"
        );
    })
    .verify(java.time.Duration.ofSeconds(10));
```

`service` and `orderId` come from the test fixture; `isOptimisticLockingFailure` is an internal helper checking the class/cause chain for your dependency version. In Java tests you can check `org.springframework.dao.OptimisticLockingFailureException` when that repository translates to it; verify against real tests rather than hardcoding a wrapper assumption.

**Never write:**

```java
StepVerifier.create(publisher)
    .expectError()
    .verify(); // Too weak for permission/CAS tests.
```

That test will PASS on any error—even “Couchbase Server isn't running”.

## 20. @Version and Optimistic Locking: Testing Two Independent Writers

A dangerous concurrency bug: A and B read the same entity, B saves after A, and accidentally overwrites A's changes. With `@Version`, document CAS detects stale saves per Spring Data semantics.

Test design:

```mermaid
sequenceDiagram
    participant T as Test
    participant R as Reactive Repository
    participant C as Couchbase

    T->>R: findById(id) -> A
    T->>R: findById(id) -> B
    R->>C: GET #1 & #2 (CAS=X)
    T->>R: save(A, status=CONFIRMED, CAS=X)
    R->>C: Conditional mutation
    C-->>R: Success, CAS=Y
    T->>R: save(B, status=CANCELLED, CAS=X)
    R->>C: Conditional mutation
    C-->>R: CAS mismatch
    R-->>T: onError(...)
```

Use **two independent entity instances** from two reads:

```java
Mono<OrderDocument> staleWriteScenario =
    Mono.zip(
        orders.findById(id),
        orders.findById(id)
    ).flatMap(pair -> {
        OrderDocument a = pair.getT1();
        OrderDocument b = pair.getT2();

        assertEquals(a.getVersion(), b.getVersion());

        a.setStatus("CONFIRMED");
        b.setStatus("CANCELLED");

        return orders.save(a)
            .then(orders.save(b));
    });

StepVerifier.create(staleWriteScenario)
    .expectErrorMatches(this::isOptimisticLockingFailure)
    .verify(java.time.Duration.ofSeconds(15));
```

This is an **illustrative test method**, needing a seeded `id`, repository, matching predicate, and JUnit imports. For greater clarity, you can read two snapshots sequentially first and verify CAS via the SDK oracle; never share the same object reference for A and B. Also confirm final server state stays `CONFIRMED` and was not overwritten by stale B.

### Avoid Bypasses by Other JSON Writers

If a direct SDK writer calls `collection.upsert(id, json)` without CAS, it can bypass the application's optimistic locking convention even though the Spring Data entity declares `@Version`. Combining an SDK writer with a stale repository save exposes that risk.

## 21. Reactive Auditing with StepVerifier and Reactor Context

Enable reactive auditing:

```java
package example.shop.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.auditing.EnableReactiveCouchbaseAuditing;

@Configuration
@EnableReactiveCouchbaseAuditing(
    auditorAwareRef = "securityReactiveAuditor",
    dateTimeProviderRef = "auditClockProvider",
    modifyOnCreate = true
)
public class ReactiveAuditConfig {
}
```

Actor source:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

@Bean("securityReactiveAuditor")
ReactiveAuditorAware<String> securityReactiveAuditor() {
    return () -> ReactiveSecurityContextHolder.getContext()
        .flatMap(ctx ->
            Mono.justOrEmpty(ctx.getAuthentication())
        )
        .filter(Authentication::isAuthenticated)
        .filter(a ->
            !(a instanceof AnonymousAuthenticationToken)
        )
        .map(Authentication::getName);
}
```

`DateTimeProvider` can use `Clock.systemUTC()`:

```java
@Bean("auditClockProvider")
org.springframework.data.auditing.DateTimeProvider auditClockProvider() {
    return () -> java.util.Optional.of(
        java.time.Instant.now(java.time.Clock.systemUTC())
    );
}
```

These are **configuration method snippets** to place inside a Spring-scanned `@Configuration`; Spring Security must create an authenticated principal at entrypoints. Never turn `AuditorAware` into an authentication/authorization mechanism.

### StepVerifier Attaching a Principal to the Subscriber

```java
import java.util.List;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;

var alice = new UsernamePasswordAuthenticationToken(
    "user:alice", "unused", List.of()
);

String id = "it::audit::" + java.util.UUID.randomUUID();

Mono<OrderDocument> saved =
    orders.save(
        new OrderDocument(id, "tenant-acme", "NEW")
    ).contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(alice)
    );

StepVerifier.create(saved)
    .assertNext(order -> {
        assertEquals("user:alice", order.getCreatedBy());
        assertEquals("user:alice", order.getLastModifiedBy());
        assertNotNull(order.getCreatedAt());
    })
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(10));
```

The 3-argument `UsernamePasswordAuthenticationToken` constructor creates an authenticated token for tests. This verifies the auditor, **not HTTP security filters or tenant authorization**—those need dedicated API-layer security tests.

### Testing Two Principals Concurrently

```java
Mono<OrderDocument> left =
    orders.save(new OrderDocument(
        idAlice, "tenant-acme", "NEW"
    )).contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(alice)
    );

Mono<OrderDocument> right =
    orders.save(new OrderDocument(
        idBob, "tenant-acme", "NEW"
    )).contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(bob)
    );

StepVerifier.create(Mono.zip(left, right))
    .assertNext(pair -> {
        assertEquals(
            "user:alice", pair.getT1().getCreatedBy());
        assertEquals(
            "user:bob", pair.getT2().getCreatedBy());
    })
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(10));
```

Generate two independent IDs and two independent authenticated tokens. If an auditor relies on a mutable singleton `currentUser`, concurrent tests reveal mixed-up identities. Never infer from `publishOn` threads that Reactor Context shares `ThreadLocal` behavior.

## 22. StepVerifierOptions, scenarioName, as, and Timeouts

Multi-step integration tests are hard to debug if they report only “expected onNext”. Name the scenario:

```java
StepVerifierOptions options = StepVerifierOptions.create()
    .scenarioName("order-save-and-get-by-id");

StepVerifier.create(orders.findById(id), options)
    .expectSubscription()
    .assertNext(order -> {
        assertEquals(id, order.getId());
        assertEquals("NEW", order.getStatus());
    })
    .as("read materialized order")
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(10));
```

`as(String)` labels the preceding expectation without altering the publisher or DB. Scenario names locate failures quickly, though assertions thrown inside `assertNext` are not always wrapped with the `as` label in JUnit output—write clear assertion messages too.

### Test Suite Timeouts

`StepVerifier.verify()` may have **no default time limit**, depending on configuration. Use:

- `verify(Duration.ofSeconds(...))` on every integration test.
- Or `StepVerifier.setDefaultTimeout(...)` in suite setup (mindful of global impact on parallel tests).
- Combine with appropriate SDK/`QueryOptions` timeouts and test runner deadlines.

If a test hangs because Couchbase isn't running, never raise timeouts blindly; inspect readiness, connection settings, and logs.

## 23. withVirtualTime: Right for Time Operators

Reactor provides `StepVerifier.withVirtualTime(Supplier<Publisher<T>>)` to test pipelines using `delay`/`interval`/`timeout` on Reactor schedulers without waiting in wall-clock time.

Unit test example:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(
        () -> Mono.delay(Duration.ofHours(1))
    )
    .expectSubscription()
    .thenAwait(Duration.ofHours(1))
    .expectNext(0L)
    .verifyComplete();
```

Construct the publisher **inside the `Supplier`**, because the virtual scheduler must be installed before time-based operators are created.

### Testing Retry Backoff with Virtual Time

Suppose a service wrapper retries with backoff over a synthetic source:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;
import reactor.test.StepVerifier;

AtomicInteger attempts = new AtomicInteger();

StepVerifier.withVirtualTime(() ->
    Mono.defer(() -> {
        int n = attempts.incrementAndGet();

        if (n < 3) {
            return Mono.<String>error(
                new IllegalStateException("transient")
            );
        }
        return Mono.just("OK");
    }).retryWhen(
        Retry.fixedDelay(2, Duration.ofSeconds(5))
    )
)
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(10))
    .expectNext("OK")
    .verifyComplete();

assertEquals(3, attempts.get());
```

This is a Reactor retry unit test: it **does not** open a Couchbase connection and does not prove SDK transaction retries, server timeouts, or CAS recovery. `Retry.fixedDelay` requires appropriate Reactor imports/versions; when testing random jitter/backoff, control the scheduler or bound variance.

### Watch Out for Timeouts

If code uses Reactor's `timeout(Duration)` operator, virtual time advances that clock cleanly. If it relies on **SDK network timeouts** managed inside the Couchbase SDK, Reactor virtual time may not control internal SDK timers. Test real network timeouts via fault-injection/integration environments.

## 24. Do Not Use Virtual Time to Simulate Couchbase TTL or Commit Time

Mistake:

```java
StepVerifier.withVirtualTime(() ->
    repository.findById(id).delayElement(
        java.time.Duration.ofHours(2)
    )
)
    .thenAwait(java.time.Duration.ofHours(2))
    .verifyComplete();
```

This snippet even has the wrong expectation if the document exists: it emits `onNext` after the delay and cannot `verifyComplete()` without expecting `onNext`. Moreover, advancing Reactor's scheduler by two hours **does not jump Couchbase Server's clock by two hours** to expire TTL.

Right separation:

- **Operator time** (`delay`, `interval`, `retryWhen` backoff): virtual time on non-network test publishers.
- **Couchbase TTL**: integration tests with short Server-managed expiry, checking state with bounded retry polling—never expecting exact-millisecond physical deletion.
- **Business clocks**: inject Java `Clock.fixed(...)` to test `createdAt`/`modifiedAt`.
- **Transaction commits**: test with transaction APIs and database oracles; `thenAwait(...)` cannot simulate server commits.

### Clocks That Are Not Interchangeable

| Clock | Effect of Virtual Time |
| --- | --- |
| Reactor scheduler time | Controlled when operators use the matching scheduler. |
| Application Java `Clock` | Unchanged automatically; inject separately. |
| Couchbase Server TTL/expiry time | Unchanged. |
| Couchbase SDK network timeouts | Not controlled by default. |
| Cluster transaction commit/unstaging | Not virtualized by `StepVerifier`. |

## 25. request(n), Backpressure, and thenCancel

With `Flux<T>`, you can test reactive behavior under explicit demand:

```java
StepVerifier.create(
        Flux.just("A", "B", "C"),
        0
    )
    .expectSubscription()
    .thenRequest(1)
    .expectNext("A")
    .thenRequest(1)
    .expectNext("B")
    .thenCancel()
    .verify(java.time.Duration.ofSeconds(5));
```

`StepVerifier.create(publisher, 0)` starts with zero demand and issues demand via `thenRequest(n)`. This verifies how a **`Flux` operator** respects downstream demand.

However, with `ReactiveCouchbaseRepository.findAll()` or SQL++ queries:

- Spring Data/SDK may perform prefetching/buffering.
- `thenCancel()` does not prove the server stopped executing the query.
- `take(1)` or cancellation does not guarantee zero network bytes or server work happened beforehand.
- For writes, cancellation **never rolls back** a KV command already dispatched.

Where strict performance/backpressure matters, measure resource behavior via benchmarks/metrics and integration tests; `StepVerifier` verifies publisher signal contracts at the subscriber boundary.

## 26. TestPublisher and PublisherProbe for Service Unit Tests

When testing a **business service with mocked repositories**, `reactor-test` lets you drive upstream signals without real Couchbase. This is supplementary and **never replaces integration tests**.

### TestPublisher Emits Signals Manually

```java
import reactor.test.publisher.TestPublisher;
import reactor.test.StepVerifier;

TestPublisher<String> source = TestPublisher.create();

StepVerifier.create(
        source.flux().map(String::toUpperCase)
    )
    .then(() -> source.next("ok"))
    .then(source::complete)
    .expectNext("OK")
    .verifyComplete();
```

Depending on Reactor version, ensure the source is subscribed before emitting `next`; `StepVerifier`'s `then(...)` runs post-subscription. `TestPublisher.createNonCompliant(...)` can intentionally violate Reactive Streams to test edge-case operators, but never use it to mimic Couchbase SDK failures when testing ordinary business errors.

### PublisherProbe Checks Fallback Branches

A service using `switchIfEmpty`:

```java
public Mono<String> getOrFallback(
        Mono<String> primary,
        Mono<String> fallback) {

    return primary.switchIfEmpty(fallback);
}
```

Testing the fallback branch:

```java
import reactor.test.publisher.PublisherProbe;

PublisherProbe<String> fallback =
    PublisherProbe.of(Mono.just("DEFAULT"));

StepVerifier.create(
        getOrFallback(Mono.empty(), fallback.mono())
    )
    .expectNext("DEFAULT")
    .verifyComplete();

fallback.assertWasSubscribed();
fallback.assertWasRequested();
fallback.assertWasNotCancelled();
```

`PublisherProbe` proves which publisher branch was subscribed, useful for cache → repository fallbacks or command → alternate paths. It does not prove a real “repository” fallback called Couchbase if it was just a mocked `Mono`.

## 27. Testing Reactor Context Is Not Testing ThreadLocal

A service using Reactor Context to propagate a trace ID or principal:

```java
Mono<String> actor =
    Mono.deferContextual(ctx ->
        Mono.just(ctx.get("actorId"))
    );

StepVerifier.create(
        actor.contextWrite(context ->
            context.put("actorId", "user:alice")
        )
    )
    .expectNext("user:alice")
    .verifyComplete();
```

`Mono.deferContextual(...)` reads downstream context at subscription time. With Spring Security, use `ReactiveSecurityContextHolder` rather than trusting a user-supplied `actorId` key as an authenticated identity.

Never do this:

```java
// Unsafe for multiple concurrent subscribers:
private static String currentActor;
```

A mutable singleton actor causes concurrent tests to stamp wrong metadata; `ThreadLocal` also lacks Reactor Context's propagation semantics across scheduler switches.

## 28. Retries and Idempotency: StepVerifier Does Not Make Mutations Exactly-Once

Retry pattern:

```java
Mono<OrderDocument> command =
    Mono.defer(() ->
        orders.findById(id)
            .flatMap(order -> {
                requireCanConfirm(order);
                order.setStatus("CONFIRMED");
                return orders.save(order);
            })
    ).retryWhen(
        reactor.util.retry.Retry.backoff(
            2, java.time.Duration.ofMillis(50)
        ).filter(this::isOptimisticLockingFailure)
    );
```

This is a **service method fragment** needing `requireCanConfirm` and a version-appropriate error matcher. `Mono.defer(...)` ensures **each retry reloads** the latest document/CAS. Retry only domain-permitted errors; after reloading, another command may already have confirmed the order—requiring explicit duplicate/invalid-transition handling.

Never place payment charges, emails, or broker messages inside the retried section. Publishers can resubscribe, and a timeout can be an ambiguous outcome after the server committed. For reliable event delivery, use a transactional outbox and idempotent command IDs.

### Test Retries at Two Levels

- Unit: use `TestPublisher` or `Mono.defer` with a counter and `withVirtualTime` for backoff.
- Integration: trigger real CAS conflicts, assert raw server state and eventual result; never use virtual time to fake KV contention.

**Never assert `expectNextCount(1)` alone** and conclude the command executed once against the database. That counts `onNext` emissions to the subscriber, not attempts sent to the server.

## 29. TTL/Expiry: Test with StepVerifier Using the Server as Oracle

Suppose a document has a short test-policy TTL and is saved through an expiry-supporting Template/entity operation. Test steps:

1. Seed the document with a unique test ID and explicit expiry per your SDK/Template API version.
2. Verify via `StepVerifier` that the write succeeded.
3. Verify immediately via SDK KV GET that the document exists.
4. Under a finite deadline, poll/retry until the server considers the document expired.
5. Assert `findById` eventually returns `Mono.empty()` (or SDK NotFound) in the right keyspace.
6. Clean up remaining fixtures if needed; never use a production collection.

Never run an uncontrolled `Thread.sleep(5000)` and assert once; server clocks, scheduling, and physical cleanup make no millisecond guarantees. Polling helpers in integration tests need timeouts generously longer than expected TTL and must distinguish server timeouts from expiration.

**Verify `preserveExpiry`:** `replace`/`upsert`/`mutateIn` carry different options, so test updates explicitly when business rules require keeping original TTL. Never mistake `lastModifiedAt` for server expiry time.

## 30. Reactive Transactions: StepVerifier Must Observe Commit, Not Just onNext

When a workflow writes an **order** and an **outbox event** in one Couchbase transaction, distinguish:

- The publisher emitting an entity.
- The transaction reaching its commit point.
- Documents finishing unstaging so non-transactional readers see them.
- The broker/consumer processing the event.

A `StepVerifier.create(transactionalService.confirm(...)).expectNext(...).verifyComplete()` proves only the **method's publisher contract**. If the method legitimately emits after commit per the transaction API, it is a useful check, yet **you still need an SDK oracle** verifying both order and outbox coexist.

### Transaction Matrix

| Scenario | Spring/Reactor Test | Couchbase Oracle |
| --- | --- | --- |
| Commit success | Publisher completes per service contract | Both order and outbox reflect committed state. |
| Pre-commit failure | Publisher emits properly classified error | Zero partial mutations exist. |
| CAS conflict / tx retry | May retry per policy without pre-commit side effects | Invariants stay intact. |
| Ambiguous tx commit | Never equate error with guaranteed rollback | Reconcile via stable `commandId`/`outboxId`. |
| Unstaging pending | Never assume all KV readers see changes instantly | Poll/read per protocol and timeout. |
| Unsubscribed reactive publisher | Zero proof the transaction ran | Verify separately with an oracle if needed. |

### Never Use doOnNext to Send Messages “After Commit”

```java
Mono<OrderDocument> pipeline =
    transactionalService.confirm(orderId)
        .doOnNext(saved -> {
            // Avoid sending broker/payment requests here if
            // atomicity and durability are required.
        });
```

`doOnNext` runs when an operator receives `onNext`, and is not promoted into a transaction post-commit hook. If the publisher is resubscribed, it can run again. For durable events, write an outbox inside the **same transaction** and dispatch via an idempotent worker.

## 31. Testing cancel() May Not Roll Back a Write

A test like:

```java
StepVerifier.create(
        reactiveTemplate
            .upsertById(OrderDocument.class)
            .one(order),
        0
    )
    .expectSubscription()
    .thenCancel()
    .verify(java.time.Duration.ofSeconds(5));
```

verifies the subscriber canceled after subscribing, **not that the document wasn't written**. An operation may start before cancellation, or the SDK may already have dispatched the request. Conversely, if canceling before demand avoids a write, that can merely be an implementation detail.

Never use cancellation tests as database transaction rollback tests. For commands needing guaranteed outcome verification, use idempotency keys, inspect server state, and rely on transaction semantics.

### Where Are Cancel Tests Useful?

- A long-running query `Flux` stops emitting downstream items when the subscriber cancels.
- Services transforming a `Flux` release local resources cleanly.
- `take(n)` operators avoid triggering unwanted downstream side effects.
- `PublisherProbe` confirms an upstream source was canceled.

However, never infer server network/CPU work stopped immediately from `StepVerifier.thenCancel()` without metrics/tracing.

## 32. Using verifyThenAssertThat and Dropped/Discarded Signals

Reactor Test supports post-verification assertions:

```java
StepVerifier.create(
        Flux.just("A", "B", "C")
            .take(1)
    )
    .expectNext("A")
    .expectComplete()
    .verifyThenAssertThat();
```

`verifyThenAssertThat()` returns `StepVerifier.Assertions` for post-checks like discarded or dropped elements depending on operator support and hooks. **Do not assume every `take(1)` always emits a discarded element**: that depends on upstream fusion, prefetch, and timing. When deterministic operator assertions are needed, test against controlled publishers.

In Couchbase integration tests, **SDK oracles, error classification, and no-unexpected-mutation checks** are far more valuable. Never treat dropped/discarded signals as an exact count of server queries executed.

## 33. Anti-Patterns That Create False Positives

| Anti-Pattern | Why It Is Wrong | Alternative |
| --- | --- | --- |
| `assertNotNull(repo.save(order))` | Only checks a publisher object was returned, never subscribed. | `StepVerifier...verifyComplete()` plus raw KV oracle. |
| `repo.save(order).subscribe(); assert...` | Does not await completion; errors can go unnoticed. | `StepVerifier` manages subscription/termination. |
| `expectError()` for CAS/RBAC tests | Any error passes. | `expectErrorMatches`/`expectErrorSatisfies` with classification. |
| `expectNext(a,b)` on SQL++ without `ORDER BY` | Ordering is unguaranteed. | Assert ID sets or add explicit sort/order. |
| `expectNextCount(1)` as “exactly once DB write” | Counts `onNext`, not server attempts. | `CommandId` + server oracle + retry logs/tests. |
| `withVirtualTime(repo.findById(id))` | Publisher created before scheduler; DB I/O isn't virtualized. | Virtual time for pure Reactor time logic; real integration for Couchbase. |
| `Mono.zip(save, findById)` for read-after-write | Both branches subscribe concurrently. | `save.flatMap(saved -> findById(...))`. |
| `Thread.sleep(500)` waiting for index | Flaky across CI/server loads. | `REQUEST_PLUS` or deadline polling per semantics. |
| Testing `repository.save`/`find` on same wrong Template | Both hit the same wrong route and pass. | SDK reads the exact `bucket.scope.collection`. |
| Running all tests with admin credentials | Masks RBAC and Query-role bugs. | Limited app account + separate setup admin. |
| Using static mutable actor | Mixes principals across concurrent subscribers. | Reactor Context / `ReactiveSecurityContextHolder`. |
| Testing `Mono<Void>` with `expectNext(null)` | Reactor forbids null `onNext` values. | `verifyComplete()` with no `expectNext`. |
| `verifyComplete()` without timeout in integration | Tests can hang indefinitely. | `expectComplete().verify(Duration)`. |
| Retrying every error | Retries permission/validation errors and duplicates side effects. | Filter transient/CAS errors, add backoff and idempotency. |
| Cleaning up with `deleteAll()` | Can wipe other tests' or production data. | Test key prefix + key-scoped cleanup. |
| Mocking repository and claiming auditing/indexes work | Mocks never run converters, SDK, or Query. | Testcontainers/Couchbase integration. |

## 34. Repository and Template Test Matrix

| ID | Target | Scenario | Primary Assertion |
| --- | --- | --- | --- |
| SV01 | Pure `Mono` | 1 value then complete | `expectNext`, `verifyComplete`. |
| SV02 | Pure `Mono` | Empty | No `onNext`, completes. |
| SV03 | Pure `Mono` | Error | Exact error class/predicate. |
| SV04 | Repository | Save new entity | One saved entity, CAS populated per mapping. |
| SV05 | Repository | Find existing by ID | Exact entity and completion. |
| SV06 | Repository | Find missing ID | Empty completion. |
| SV07 | Repository | Delete by ID | `Mono<Void>` completes, raw key gone. |
| SV08 | Repository Query | Finder by tenant/status | Right `Flux` rows without assuming incidental order. |
| SV09 | Repository Query | Missing query role/index | Exact error class; never accept timeout. |
| SV10 | Template KV | `upsertById(...).one(entity)` | Entity persisted and mapped properly. |
| SV11 | Template KV | `findById(...).one(id)` | Exact keyspace and version. |
| SV12 | Template KV | Duplicate insert | Duplicate error, raw data unchanged. |
| SV13 | Template SQL++ | Query filter + `REQUEST_PLUS` | Matching rows and index ready. |
| SV14 | Template routing | Exact `inScope`/`inCollection` | SDK oracle confirms `bucket.scope.collection`. |
| SV15 | Both | Custom converter/type alias | Raw JSON and materialization compatible. |
| SV16 | Both | `@Version` stale CAS | One writer conflicts, no lost update. |
| SV17 | Reactive auditing | Alice creates, Bob updates | Created fields preserved, modified fields updated. |
| SV18 | Reactor Context | Two concurrent principals | No actor mixing. |
| SV19 | Reactive operators | `withVirtualTime` retry/delay | Does not wait real wall-clock time. |
| SV20 | `Flux` | `Request(1)`, cancellation | Respects downstream demand, expected signals. |
| SV21 | Service branch | `PublisherProbe` fallback | Exact branch subscribed. |
| SV22 | TTL | Document eventually expires | Server oracle, never virtual clock. |
| SV23 | Transaction | Commit order + outbox | Atomic business state on server. |
| SV24 | Transaction | Rollback/failure | Zero partial mutations. |
| SV25 | Retry | CAS reload/revalidate | Bounded attempts, zero external side effects. |
| SV26 | Direct SDK | Raw JSON upsert | Spring Data callbacks do not run automatically. |
| SV27 | Infra | Wrong credentials/keyspace | Error accurately classified. |
| SV28 | CI | Unsupported version/config | Test fails with version diagnostics. |

## 35. Common Errors and Diagnostic Workflow

### Error A: StepVerifier Times Out on repo.findById

Check:

1. Did the test provision the bucket, scope, and collection?
2. Is the SDK `Cluster` ready, with valid connection string/TLS?
3. Are `@ServiceConnection` and bucket properties compatible with your version?
4. Do credentials have KV read permissions?
5. Is the timeout from `StepVerifier` or the SDK request?
6. Is a `publishOn`/`subscribeOn` operator or `block()` causing a deadlock?
7. Did service logic return a publisher that never emits a terminal signal?

Never raise `verify` timeout from 10 seconds to 10 minutes without identifying the root cause.

### Error B: findById OK, findByStatus Fails

`findById` normally uses KV, whereas derived finders use SQL++. Check:

- Is Query Service enabled?
- Does the account hold `query_select` on that exact collection?
- Is the index ONLINE?
- Does the SQL++ query include a type filter matching `_class`?
- Is SQL++ scan consistency / index lag involved?
- Is the tenant filter correct?

Use a raw SDK GET and SQL++ `EXPLAIN` with the setup identity to isolate index vs permission vs mapping failures.

### Error C: Save Test Completes, Raw SDK Does Not See It

- Repository and oracle may target different buckets/scopes/collections.
- Boot test-container bucket properties may have been overridden.
- App account may route to another collection via annotation/template routing.
- Was the SDK oracle called before `StepVerifier` terminated? Always await verify first.
- In transactions, commit/unstaging may still be completing per protocol.
- With short TTLs, the document may already have expired before reading.

Never add sleeps before verifying the keyspace first.

### Error D: StepVerifier Expected Error, Received onNext

- The domain service handled the error via `onErrorResume`.
- The operation was an `upsert`, so duplicates did not error.
- The CAS version was lost/reset when constructing a fresh entity.
- Admin credentials bypassed expected permission restrictions.
- The test queried a different collection and missed the real conflict.

Fix preconditions and test oracles instead of broadening `expectErrorMatches`.

### Error E: Virtual Time Test Hangs

- The publisher was created before `withVirtualTime` installed its scheduler.
- An operator uses a custom scheduler not replaced by the virtual scheduler.
- Forgot `thenAwait` to advance time.
- The test triggered real DB I/O inside a virtual-time scenario.
- An infinite `Flux` or synchronous loop held the thread.
- An operator required demand while `StepVerifier` didn't call `thenRequest(n)`.

Keep time-based pure Reactor unit tests separate from Couchbase integration tests.

## 36. CI/Testcontainers Workflow for Reliable Tests

A sensible pipeline:

```mermaid
flowchart TD
    A["PR / Commit"] --> B["Compile + Reactor unit tests"]
    B --> C["Spring context / bean wiring"]
    C --> D["Couchbase Testcontainers readiness"]
    D --> E["Provision keyspaces + Query Index"]
    E --> F["Reactive Repository StepVerifier"]
    F --> G["Reactive Template StepVerifier"]
    G --> H["CAS/auditing/TTL/transactions"]
    H --> I["SDK raw KV oracle"]
    I --> J["Compatibility matrix / staging smoke"]
```

### Layering Tests

**Every pull request:**

- Business service unit tests using fake publishers/`PublisherProbe`/`TestPublisher`.
- Context tests for Reactor auditing config, mappings, and repositories.
- A Testcontainers integration suite: save, find, missing, Query, Template, CAS.
- Finite timeouts, unique keys, cleanup.
- Positive/negative RBAC checks if the app enforces distinct Query/KV permissions.

**Nightly / pre-release:**

- Candidate Server/SDK/Spring Data version matrix.
- TLS and credential rotation.
- Multi-bucket and multi-scope/collection routing.
- TTL, failover/timeout, and ambiguous transaction fault injection.
- Query index readiness/load/performance.
- Concurrent principals and high-volume `Flux` streaming tests.

### Controlling Flakiness

- Wait for service/index readiness on real conditions, never fixed sleeps.
- When eventual consistency applies, use explicit scan consistency or bounded polling; never retry authentication failures.
- When asserting SQL++ lists, verify sets or explicit `ORDER BY`.
- Never call `Instant.now()` twice and assert exact equality.
- Record a version fingerprint: JDK, Boot, Spring Data, SDK, Server, Testcontainers, cluster settings, index manifest.
- Never let a pipeline report “Couchbase verified” as PASS when integration tests were skipped due to missing Docker.

## 37. Code Review Checklist

- [ ] Added `reactor-test` matching the BOM and Reactor version.
- [ ] Used `StepVerifier.create(publisher)` instead of merely checking publisher non-null.
- [ ] Every script ends with terminal expectations and `verify()`/`verifyComplete()`.
- [ ] Real Couchbase tests specify finite timeouts.
- [ ] Distinguished `Mono.empty()`, `Mono<Void>`, and `Mono.error(...)`.
- [ ] `expectErrorMatches` checks exact error types, never catch-all.
- [ ] Save-then-read tests chain with `flatMap` rather than racing.
- [ ] Derived queries/SQL++ have Query Service, permissions, and indexes.
- [ ] Never assert `Flux` ordering when queries omit `ORDER BY`.
- [ ] Template API tested with the right entity class, scope, and collection.
- [ ] Custom Templates have matching converter/callback wiring.
- [ ] Testcontainers images and modules pinned/aligned to compatible versions.
- [ ] Keyspaces/indexes provisioned explicitly rather than assuming `withBucket` suffices.
- [ ] Tests do not run as admin everywhere and mask RBAC bugs.
- [ ] SDK KV oracle verifies exact `bucket.scope.collection` and raw JSON.
- [ ] `@Version` tests check CAS without incrementing by 1 like a revision counter.
- [ ] Stale CAS negative tests verify server state was not overwritten.
- [ ] Reactive auditing tests actors via the subscriber context.
- [ ] Two concurrent publishers never mix principals.
- [ ] Never rely on `ThreadLocal` or mutable singletons as auditors.
- [ ] `withVirtualTime` used strictly for compatible time operators.
- [ ] Never treat virtual time as Couchbase Server clock or TTL.
- [ ] Cancellation never interpreted as DB rollback.
- [ ] CAS retries reload/revalidate with stable command IDs where needed.
- [ ] Never trigger external side effects inside mapping callbacks or retries.
- [ ] Transaction tests verify commit/rollback with server oracles.
- [ ] Query results tested with explicit scan consistency.
- [ ] Tests use unique IDs and key-scoped cleanup, never `deleteAll()` on shared clusters.
- [ ] Timeouts/flakiness capture diagnostics and classify root causes.
- [ ] Verified fluent Template APIs, annotations, and exception translation against your dependency versions.

## 38. Applied Questions

**Question 1.** Does `assertNotNull(repository.save(order))` prove Couchbase persisted the document?

**Answer:** No. It proves only that the method returned a publisher. You need subscription and terminal verification via `StepVerifier` plus a raw KV oracle to verify persistence.

**Question 2.** Why is `StepVerifier.verifyComplete()` essential?

**Answer:** It both triggers subscription and verifies the publisher completed cleanly per your declared expectations; without calling `verify*`, none of the expectations execute.

**Question 3.** What does `repository.findById(missingKey)` typically emit?

**Answer:** `Mono.empty()`, meaning zero `onNext` signals followed by `onComplete`. Services can convert it into a domain error with `switchIfEmpty`.

**Question 4.** Should a successful `Mono<Void>` use `expectNext(null)`?

**Answer:** No. Reactive Streams forbids emitting null elements; use a completion expectation.

**Question 5.** Should `expectNext(a,b)` be used for a SQL++ query lacking `ORDER BY`?

**Answer:** No. Ordering is not guaranteed; assert an ID set or add explicit sorting.

**Question 6.** Why can `Mono.zip(save, findById)` produce flaky tests?

**Answer:** Both branches subscribe concurrently, so `find` can execute before `save`. Use `save.flatMap(saved -> findById(...))`.

**Question 7.** Does a passing Testcontainers `findById` test prove SQL++ finders work?

**Answer:** No. KV and Query Service have separate permissions, indexes, and consistency rules.

**Question 8.** Does `StepVerifier.withVirtualTime` make a 60-minute Couchbase TTL expire immediately?

**Answer:** No. It only drives Reactor scheduler time for compatible operators, not Couchbase Server's clock.

**Question 9.** Does `StepVerifier` `thenCancel()` roll back an already-sent write command?

**Answer:** No such guarantee exists. Cancellation is a subscriber signal, not a transaction rollback.

**Question 10.** Why is `expectError()` too weak for RBAC/CAS tests?

**Answer:** Any error—including cluster down—satisfies it. Tests must classify authorization or optimistic-locking conflicts explicitly.

**Question 11.** Is `@Version` in Couchbase a +1 revision counter?

**Answer:** No. It maps the server's opaque CAS token; test stale updates using two independent writers.

**Question 12.** If `repository.save` and `find` both target the wrong collection, how do you catch it?

**Answer:** Use an SDK oracle reading the exact expected `bucket.scope.collection`, and optionally seed the same ID in another collection to verify routing.

**Question 13.** Does a passing virtual-time retry test guarantee Couchbase transaction retries work?

**Answer:** No. It tests only Reactor-level operator retry/backoff; transaction protocols and server outcomes require integration/fault-injection tests.

**Question 14.** Where should reactive auditing obtain the actor to avoid mixing requests?

**Answer:** From the Reactor subscriber context, such as `ReactiveSecurityContextHolder`, never from a mutable static field or arbitrary `ThreadLocal`.

**Question 15.** When should `PublisherProbe` be used?

**Answer:** When proving a publisher branch was subscribed/requested/canceled—for example, a fallback triggered when `Mono.empty()` is returned.

## 39. Practice Exercise with Guided Answers

Build a mini project with:

```text
shop_test.commerce.orders
Spring Data ReactiveCouchbaseRepository
ReactiveCouchbaseTemplate
Couchbase Testcontainers (pinned version)
Query Service + index for tenantId/status
Reactor Test StepVerifier
```

**Exercise A — CRUD.** Write `StepVerifier` tests for save → findById → delete → find missing. Give each operation a timeout and unique ID. Inspect raw SDK at save and after delete.

**Exercise B — SQL++ consistency.** Create two `NEW` orders for the same test tenant, then run both the repository derived query and Template `findByQuery(...).consistentWith(REQUEST_PLUS).matching(...).all()`. Assert the ID set regardless of order. Try removing the index or query permission to observe the exact error.

**Exercise C — CAS.** Load two snapshots sharing CAS; writer A updates status to `CONFIRMED`, writer B saves stale `CANCELLED`. Assert the optimistic locking error and verify raw JSON stays `CONFIRMED`.

**Exercise D — Reactive actor.** Attach `ReactiveSecurityContextHolder.withAuthentication(...)` for concurrent Alice and Bob publishers. Assert `createdBy` matches each order. Never use a global mutable identity.

**Exercise E — Virtual time.** Use `Mono.defer` to create a source failing twice, `retryWhen(Retry.fixedDelay(...))`, and `StepVerifier.withVirtualTime` to verify three attempts without waiting 10 real seconds. Then explain why this technique cannot wait out Couchbase TTL.

**Exercise F — Template routing.** Seed the same document ID in `commerce.orders` and another test collection, use fluent `inScope/inCollection`, and verify keyspace selection with the SDK oracle.

**Exercise G — Fault injection.** Simulate server unavailable or missing credentials and verify `StepVerifier` passes only on the right error class/semantics. Never accept a `TimeoutException` as a CAS mismatch.

**Completion criteria:** every test defines **preconditions**, real publishers, terminal assertions, timeouts, cleanup, and an SDK/DB oracle when testing persistence; every failure is classified without using “any exception passes”.

## 40. Conclusion

`StepVerifier` is the right tool for testing the **asynchronous signal contract** of `Mono`/`Flux` in Spring Data Couchbase: subscription, `onNext`, empty completion, errors, demand, and cancellation. For repositories and `ReactiveCouchbaseTemplate`, build publishers from real operations, trigger verification, inspect domain fields, and use a **Java SDK KV oracle at the exact `bucket.scope.collection`** whenever proving data persisted to the intended location.

SQL++ tests must separate Query permissions, indexes, and consistency from KV reads/writes. CAS tests require two independent writers and raw final-state checks; reactive auditing requires the right principal in subscriber context; TTL and transactions require verification against Couchbase Server. **Virtual time is strictly for compatible Reactor time operators—never a tool to fast-forward Couchbase's clock.**

A strong test suite is not “green” because a mock returned `Mono.just(entity)`: it exercises **real boundaries**, classifies timeouts/permissions/routing/CAS errors accurately, and never hides missing subscriptions or uncommitted writes.

## References

1. [Project Reactor — Testing Reference](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier`, time manipulation, `TestPublisher`, `PublisherProbe`, and timeouts.
2. [Project Reactor — StepVerifier Javadoc](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html): `create`, `assertNext`, `verify`, `withVirtualTime`, `thenCancel`.
3. [Project Reactor — Context Reference](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html): subscriber-driven `contextWrite`/`deferContextual`.
4. [Spring Data Couchbase — Template & Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): fluent Template operations and Query consistency.
5. [Spring Data Couchbase — ReactiveCouchbaseTemplate Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/ReactiveCouchbaseTemplate.html): fluent KV/query operations and overloads.
6. [Spring Data Couchbase — ReactiveFindByQueryOperation Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/ReactiveFindByQueryOperation.FindByQueryWithQuery.html): `matching(Query)` and fluent query options.
7. [Spring Data Couchbase — QueryCriteria Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/query/QueryCriteria.html): `where`, `is`, `and`, and typed criteria.
8. [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Version`, CAS, and auditing.
9. [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): query derivation, KV/query methods, and repository contracts.
10. [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html): reactive callbacks and lifecycles.
11. [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html): created/modified metadata and `ReactiveAuditorAware`.
12. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): raw KV get, CAS, expiry, and timeout semantics.
13. [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): Query Service, indexes, and scan consistency.
14. [Testcontainers Java — Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/): `CouchbaseContainer`, bucket setup, and integration testing.
15. [Spring Boot — Testing with Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`, `ConnectionDetails`, and test context integration.
