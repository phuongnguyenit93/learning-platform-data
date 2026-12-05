# Limits of Mocks When Verifying Couchbase Semantics

## Learning Objectives

After this lesson, you will be able to:

1. State precisely what a **mock repository, mock SDK, or in-memory fake** proves and what it does not prove.
2. Identify Couchbase semantics that must be tested against a **real server**: document keys, bucket/scope/collection, Java–JSON mapping, KV, SQL++, secondary indexes, CAS, TTL, transactions, and sub-document operations.
3. Separate **orchestration unit tests** from **persistence integration/contract tests** to avoid both extremes: mocking everything or starting a database for every small check.
4. Build a practical test suite with JUnit 5, Mockito, Spring Data Couchbase, Testcontainers, and the Couchbase Java SDK.
5. Spot “false green” tests: stubbed `save` returning objects, queries never compiled/executed, improperly simulated optimistic locking, unready indexes, and expiry ignoring the server clock.
6. Set quality gates for CI: fast checks at the unit layer, real semantics checks at the integration layer, and upgrade/load tests in dedicated environments.

This lesson belongs to the **Testing** chapter of the **SPRING_DATA_COUCHBASE** module, which builds the data layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++, while selecting buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to ensure consistency, performance, and operability.

**Core thesis:** mocks can verify *how our code reacts to an assumed behavior*, but **cannot by themselves prove that real Couchbase will behave that way**.

## 1. Mocks Replace a Contract, Not Storage Execution

Suppose a service executes:

~~~java
Product saved = productRepository.save(product);
~~~

With Mockito, we might write:

~~~java
when(productRepository.save(any(Product.class)))
    .thenAnswer(invocation -> invocation.getArgument(0));
~~~

The service test will receive back the exact `Product` passed in. However, in this test:

- No document is created in Couchbase.
- No JSON is serialized.
- No `@Id` is used to determine a real document key.
- No scope/collection is accessed.
- No CAS is issued or checked by the server.
- No TTL, secondary index, Query Service, or transaction is executed.
- There is no proof that the repository is configured properly by Spring Data.

If `@Field("price_vnd")` were accidentally changed to `@Field("price_vndd")`, the stubbed test above would still PASS. If the repository pointed to the wrong collection, the test would still PASS. If Couchbase lacked Query Service or the required index, the test would still PASS.

This is **not Mockito's fault**. The mock is doing its exact job: replacing a dependency with responses written by the test.

~~~mermaid
flowchart TB
    A["Service calls repository.save()"] --> B{"Test type?"}
    B -->|"Mock"| C["Mockito returns stubbed object"]
    B -->|"Integration"| D["Spring Data converter + Couchbase SDK"]
    D --> E["Couchbase Server / Keyspace"]
    E --> F["Key, JSON, CAS, expiry"]
    C --> G["Checks service logic branches"]
    F --> H["Checks real persistence semantics"]
~~~

### 1.1. Definitions to Avoid Confusion

| Tool | Role | Fundamental Limitation |
| --- | --- | --- |
| **Mock** | Predefines answers/exceptions; verifies interactions | Does not execute the real implementation of the dependency |
| **Stub** | Supplies fixed responses for a scenario | Cannot verify store behavior when responses are constructed by the test |
| **Spy** | Wraps a real object, tracks or intercepts certain calls | Still not a database; can alter call paths |
| **In-memory fake** | Provides a simple implementation like `Map<String, Product>` | Differs from Couchbase on JSON, CAS, queries, TTL, transactions |
| **Converter-focused test** | Runs the real mapping framework on sample data | Does not prove server/keyspace/index/CAS behavior works |
| **Couchbase integration test** | Runs Spring Data + SDK + real Couchbase | Slower; requires infrastructure, fixtures, cleanup, and consistency handling |
| **Load/resilience test** | Measures under concurrent writers, faults/latency, and large datasets | Requires a representative environment; does not replace small logic tests |

A fake can be programmed to **mimic CAS or TTL**, yet that test only proves *the fake logic we wrote*, not that the real Couchbase API and version behave the same way. Complex fakes quickly turn into a “second database” that is hard to maintain.

## 2. Layering by the Question You Need to Answer

Do not decide to use a mock just because “unit tests usually use mocks”. Ask: **what does this test need to prove?**

| Question | Appropriate Test | Is Real Couchbase Required? |
| --- | --- | --- |
| Must order price never be negative? | JUnit unit test, pure domain function | No |
| Must the service reject updates when status is CLOSED? | Unit test + fake/mock port | No |
| When the repository reports a conflict, does the service map it to HTTP 409? | Mockito exception stub + controller/service test | No |
| Does `@Field("price_vnd")` store the exact JSON key? | Mapping/round-trip test and raw JSON inspection | **Yes**, to verify the real read/write path |
| Does `@Id` use the document key instead of JSON `id`? | KV integration + SDK body read | **Yes** |
| Which scope/collection does `findById` query? | Integration with explicit keyspace | **Yes** |
| Does `findByExternalCode` generate SQL++ and use the right index? | Repository/SQL++ integration, `EXPLAIN` | **Yes** |
| Do two writers using an old CAS conflict? | Integration with two independent snapshots | **Yes** |
| Does TTL expire the document? | Integration with server time and polling | **Yes** |
| Do multi-document transactions maintain atomicity? | Transaction integration/fault injection | **Yes** |
| Are retries capped at 3 and stopped properly? | Policy unit test with mocks | No; though an IT is needed to see which real exceptions occur |
| Does the reactive API subscribe and emit real errors? | `StepVerifier` + real repository | **Yes**, if testing real I/O and server errors |
| Do 10,000 writers create a hot document? | Load test in an appropriate environment | **Yes**, small Testcontainers may not be representative |

**Practical guideline:** the closer code is to storage decisions, the more essential it is to have at least one test running through the real implementation and server. Mocks remain very valuable **outside the persistence boundary**.

## 3. Product Example Used Throughout the Lesson

Suppose a retail app stores Products in bucket `shop`, scope `catalog`, collection `products`; to keep the initial test snippet self-contained, the Java entity below uses the **default scope/collection of the test bucket**. Testing named collections is covered separately rather than inferred from default-collection tests.

~~~java
package com.example.shop.catalog;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class Product {

    @Id
    private String id;

    @Version
    private Long cas;

    @Field("display_name")
    private String displayName;

    @Field("price_vnd")
    private long priceVnd;

    protected Product() {
        // Spring Data materialization.
    }

    public Product(String id, String displayName, long priceVnd) {
        if (id == null || id.isBlank()
                || displayName == null || displayName.isBlank()
                || priceVnd < 0) {
            throw new IllegalArgumentException("Invalid Product");
        }
        this.id = id;
        this.displayName = displayName;
        this.priceVnd = priceVnd;
    }

    public String getId() { return id; }
    public Long getCas() { return cas; }
    public String getDisplayName() { return displayName; }
    public long getPriceVnd() { return priceVnd; }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        this.displayName = newName;
    }

    public void changePrice(long newPrice) {
        if (newPrice < 0) {
            throw new IllegalArgumentException("Price cannot be negative");
        }
        this.priceVnd = newPrice;
    }
}
~~~

Repository:

~~~java
package com.example.shop.catalog;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {

    List<Product> findByDisplayName(String displayName);
}
~~~

A business service:

~~~java
package com.example.shop.catalog;

import org.springframework.stereotype.Service;

@Service
public class CatalogService {
    private final ProductRepository products;

    public CatalogService(ProductRepository products) {
        this.products = products;
    }

    public Product rename(String id, String newName) {
        Product current = products.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Product not found"));
        current.rename(newName);
        return products.save(current);
    }
}
~~~

The following examples distinguish three identifiers where relevant: **document key** `product::coffee250`, **JSON field** `display_name`, and **CAS metadata**. Do not conflate these three just because all of them affect entity reads/writes.

## 4. Useful Mock Tests: Verifying Service Orchestration

JUnit 5 + Mockito example, without a Spring context:

~~~java
package com.example.shop.catalog;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class CatalogServiceTest {

    @Test
    void renamesAndSavesProduct() {
        ProductRepository repository = mock(ProductRepository.class);
        CatalogService service = new CatalogService(repository);

        Product product = new Product(
            "product::coffee250", "Old Name", 150000);

        when(repository.findById("product::coffee250"))
            .thenReturn(Optional.of(product));

        when(repository.save(any(Product.class)))
            .thenAnswer(call -> call.getArgument(0));

        Product result = service.rename(
            "product::coffee250", "New Coffee");

        assertEquals("New Coffee", result.getDisplayName());
        verify(repository).findById("product::coffee250");
        verify(repository).save(product);
        verifyNoMoreInteractions(repository);
    }

    @Test
    void doesNotSaveIfProductIsMissing() {
        ProductRepository repository = mock(ProductRepository.class);
        CatalogService service = new CatalogService(repository);

        when(repository.findById("product::missing"))
            .thenReturn(Optional.empty());

        assertThrows(IllegalArgumentException.class,
            () -> service.rename("product::missing", "Other Name"));

        verify(repository, never()).save(any(Product.class));
    }
}
~~~

**Valid conclusions** when this PASSES:

- The service calls `findById` with the supplied key.
- The service updates the object's name and calls `save` once in the stubbed scenario.
- If `findById` returns empty, the service throws an error and does not write.

**Invalid conclusions**:

- The Product was saved in Couchbase.
- `@Field("display_name")` worked properly.
- `findById` searched the right collection.
- `save` enforces CAS, TTL, or overwrite protection.
- The `findByDisplayName` query has an index or generates valid SQL++.

A test can PASS even if you rename `@Field("display_name")` to `@Field("wrong_name")`, because the mock path never passes through the converter.

### 4.1. Do Not Over-Constrain Implementation Details Unnecessarily

In unit tests, `verify(repository).save(product)` can be useful. However, if the service is refactored to use another domain port or an immutable copy method, overly granular interaction assertions can break even when business behavior is unchanged.

Prefer asserting:

1. Domain outcomes and exceptions visible to callers.
2. Interactions **with business significance**, such as not writing when validation fails.
3. Call counts when they matter for idempotency, retries, or side effects.

Do not make `verifyNoMoreInteractions` a blanket rule across the entire system. Mocks excel at verifying a **controlled contract**, not replacing system behavior testing.

## 5. Mapping Drift: Mocks Stay Green Even When JSON Is Wrong

Suppose a developer accidentally edits:

~~~java
@Field("display_nmae") // Typo; real JSON name must be display_name.
private String displayName;
~~~

A mock-based unit test still passes because it only touches Java objects.

In real Couchbase, the document gets written as:

~~~json
{
  "_class": "com.example.shop.catalog.Product",
  "display_nmae": "New Coffee",
  "price_vnd": 150000
}
~~~

SQL++ clients or other applications expecting `display_name` will fail to read the expected field. If both `save` and `findById` use **the same wrong mapping**, a simple round-trip test can still PASS. Therefore, verify the **raw JSON body via the SDK** as well:

~~~java
Product saved = repository.save(
    new Product(key, "Coffee Beans", 150000));

var sdkResult = cluster.bucket("shop_test")
    .defaultCollection()
    .get(saved.getId());

var raw = sdkResult.contentAsObject();
assertEquals("Coffee Beans", raw.getString("display_name"));
assertFalse(raw.containsKey("display_nmae"));
assertEquals(150000L, raw.getLong("price_vnd"));
~~~

This is a mapping test with **independent verification**: Spring Data generates the JSON, and the SDK reads the raw body. When importing data from SDK/legacy sources, test the reverse direction too:

~~~java
collection.insert(key, JsonObject.create()
    .put("display_name", "Name from external system")
    .put("price_vnd", 150000L));

Product actual = repository.findById(key).orElseThrow();
assertEquals("Name from external system", actual.getDisplayName());
~~~

When the app uses `_class` type hints or subtypes, JSON fixtures must match the exact type-mapping contract. Do not confuse a failure caused by a missing type hint with a field-name failure.

### 5.1. Mocks Do Not Catch Wrong Scope/Collection

Suppose production Products live in `shop.catalog.products`, while the test entity or config uses the default collection. A mocked `findById(key)` still returns Product because it **has no knowledge of keyspaces**.

Real tests must create the corresponding scope/collection and verify two cases:

- A document with the key in the **right** collection is found.
- A document with the **same key string** in a different collection is **not accidentally read**.

`bucket + scope + collection + document key` uniquely determines the actual location. A `product::` prefix does not auto-select a collection, and a JSON `id` field does not replace the document key.

### 5.2. Constructors, Records, and Legacy Data

A mock can return a pre-constructed entity directly, bypassing Spring Data's constructor or canonical constructor invocation. It cannot catch V1 documents missing V2 fields, JSON nulls, wrong types, changed `@TypeAlias` values, or immutable constructors failing to receive CAS.

Real fixtures are required:

| Data | Default Mock Entity | Raw JSON → Spring Data Test |
| --- | --- | --- |
| `currency` field MISSING | Test may hardcode `"VND"` | Verifies whether the reader applies schema defaults properly |
| `currency:null` | Easily conflated with MISSING | Detects differences if business rules require it |
| `price_vnd:"150000"` | Developer supplies `150000L` | Tests converter handling of string vs number |
| Old FQCN type hint | No type-resolution step | Catches subtype/class refactoring issues |
| `@Id` omitted from body | Test object already has `id` | Verifies real key metadata handling |

These cases are **contract tests** between stored data and the mapper, and cannot be proven solely from Java-constructed objects.

### 5.3. Mocking CouchbaseTemplate Does Not Cross That Boundary Either

When an application uses `CouchbaseTemplate` instead of a repository—for example `template.findById(Product.class).one(key)`—a mock returning a canned `Product` still only proves the service invoked the fluent API according to test assumptions. It **does not prove** the real template resolves entity metadata, collections, document keys, converters, or CAS properly. If production code uses the template, write at least one integration test executing **that exact template path**, and inspect the result with the SDK and an independent JSON fixture. Do not substitute a repository in tests for a template path and treat both as equally verified.

## 6. KV Semantics: insert, replace, upsert, and Race Conditions

The Couchbase SDK provides operations with distinct semantics:

| SDK Operation | Concept | Can a Mock Verify Server Behavior? |
| --- | --- | --- |
| `insert(key, value)` | Create only; fails if key already exists | No |
| `upsert(key, value)` | Create or overwrite value at that key | No |
| `replace(key, value)` | Replace an existing document; supports CAS | No |
| `remove(key)` | Delete document by key; supports CAS | No |
| `get(key)` | KV read by key | No |
| `lookupIn/mutateIn` | Read or update part of a document | No |

Real SDK test for `insert`:

~~~java
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

Collection products = cluster.bucket("shop_test")
    .defaultCollection();

String key = "product::insert-test";

products.insert(key,
    JsonObject.create().put("display_name", "First version"));

assertThrows(DocumentExistsException.class,
    () -> products.insert(key,
        JsonObject.create().put("display_name", "Second version")));

assertEquals("First version",
    products.get(key).contentAsObject().getString("display_name"));
~~~

Remember to clean up by test key or use unique keys. When testing `upsert`, check **after the operation** that the body actually changed; never rely on a mocked `upsert` returning success to infer overwrites occurred properly.

### 6.1. Non-Atomic Check-Then-Insert

Common mistake:

~~~java
if (!repository.existsById(key)) {
    repository.save(product);
}
~~~

A mock can be scripted to return `false` for `existsById` and then let `save` succeed. Yet between those two calls, another request can write the same key.

For “at most one document per business ID”, prefer a **server-atomic insert-only operation** and handle duplicate errors. If uniqueness is needed on a non-key body field, ordinary secondary indexes do not enforce uniqueness automatically; design a key/claim document or equivalent mechanism.

Race-condition semantics must be exercised with multiple real operations or by verifying the SDK insert contract—never script a mock sequence and claim concurrency is proven.

## 7. SQL++: Mocks Have No Query Service, Parser, or Optimizer

A repository might declare:

~~~java
List<Product> findByDisplayName(String displayName);
~~~

or:

~~~java
@Query("SELECT p.* FROM `shop_test`._default._default p WHERE p.display_name = $1")
List<Product> findMatchingName(String name);
~~~

Specific `@Query` usage must follow Spring Data Couchbase's projection/metadata rules for your running version; the query above merely illustrates the testing need.

A mock can return `List.of(product)` for any input. It does not check:

- Whether SQL++ syntax is **valid**.
- Whether the keyspace and aliases in the query exist.
- Whether the query carries Spring Data's type filter.
- Whether `@Field` points to the right body field.
- Whether a suitable index exists or Query/Index Services are ready.
- How `MISSING` behaves differently from `NULL`.
- Whether the query returns enough ID/type metadata to materialize entities.
- Whether the planner picks the intended index and latency meets SLOs.

### 7.1. Real SQL++ Tests with Indexes

Example index by name:

~~~sql
CREATE INDEX ix_products_display_name
ON `shop_test`.`_default`.`_default`(display_name);
~~~

When testing:

1. Create the index via controlled setup/migration.
2. **Wait for the index to be ONLINE/ready** using status checks and a timeout, not a fixed sleep.
3. Insert one Product with the matching `display_name` and one non-matching Product.
4. Execute the real query/repository method and assert the results.
5. Run `EXPLAIN` if index selection or performance is also in scope.

SDK Query example testing scan consistency:

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryScanConsistency;

var results = cluster.query(
    """
    SELECT META(p).id AS documentKey, p.display_name AS displayName
    FROM `shop_test`.`_default`.`_default` AS p
    WHERE p.display_name = $name
    """,
    queryOptions()
        .parameters(JsonObject.create().put("name", "Coffee Beans"))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
);
~~~

`REQUEST_PLUS` instructs Query Service to wait for the index to catch up to that consistency level, at the trade-off of higher latency. A unit test like `when(repo.findByDisplayName(...)).thenReturn(...)` cannot prove a real query will see newly written mutations under your configured scan consistency.

### 7.2. MISSING, NULL, and Index Coverage

A mock returning a Java object with `discount = null` is insufficient to test these three JSON payloads:

~~~json
{}
~~~

~~~json
{"discount": null}
~~~

~~~json
{"discount": 0}
~~~

In SQL++, `discount IS MISSING`, `IS NULL`, and `IS VALUED` have distinct semantics. A secondary index on a leading key field that is `MISSING` may omit documents lacking that field unless configured appropriately. Therefore, real JSON fixtures + real queries + `EXPLAIN` checks are necessary.

Do not rely on mock outputs to claim `WHERE discount IS NOT NULL` excludes `MISSING`; in Couchbase SQL++, `IS NOT NULL` can still evaluate to true for `MISSING`. Use `IS VALUED` when you need to exclude both.

## 8. CAS / @Version: Mocks Do Not Generate Real Conflicts

Spring Data Couchbase `@Version` binds to document **CAS metadata**, not a plain `version` field in the JSON body. After a mutation, the server assigns a new CAS; writes carrying a stale CAS can be rejected.

Scenario:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Couchbase
    participant B as Request B
    A->>DB: GET key
    B->>DB: GET key
    DB-->>A: Snapshot CAS=V1
    DB-->>B: Snapshot CAS=V1
    A->>DB: SAVE with CAS=V1
    DB-->>A: Success, CAS=V2
    B->>DB: SAVE with CAS=V1
    DB-->>B: CAS mismatch/conflict
~~~

In Mockito, you can write:

~~~java
when(repository.save(any(Product.class)))
    .thenThrow(new OptimisticLockingFailureException("CAS conflict"));
~~~

That test is useful for verifying the service **catches the exception and reports the error properly**. However, it does not prove:

- `Product` has `@Version` configured right.
- Spring Data loads CAS from document metadata.
- The first write changes CAS.
- The second write from a stale snapshot is actually rejected by the server.
- `save` did not inadvertently perform an unchecked upsert bypassing CAS.

### 8.1. CAS Test with Two Independent Snapshots

With Testcontainers/real Couchbase:

~~~java
@Test
void staleSaveMustNotOverwriteNewerValue() {
    String key = "product::cas::" + UUID.randomUUID();

    try {
        repository.save(new Product(key, "Initial Name", 100000));

        Product first = repository.findById(key).orElseThrow();
        Product second = repository.findById(key).orElseThrow();

        first.changePrice(120000);
        repository.save(first);

        second.rename("Name from stale snapshot");

        assertThrows(
            org.springframework.dao.OptimisticLockingFailureException.class,
            () -> repository.save(second)
        );

        Product stored = repository.findById(key).orElseThrow();
        assertEquals(120000, stored.getPriceVnd());
    } finally {
        repository.deleteById(key);
    }
}
~~~

**Conditions:** the test repository must actually use `@Version`, target the same server document, and load **two independent instances**. For immutable entities/records, use the appropriate copy and verify metadata after `save`. CAS is an opaque token: **never write tests expecting CAS to increment by exactly 1**.

A conflict test must verify **the final stored data did not suffer a lost update**, not merely that an exception was thrown.

### 8.2. Hand-Rolled CAS Fakes Are Still Insufficient

A fake `Map<Key, (Value,Version)>` can increment a version counter on `save` and reject stale versions. That helps test **retry policies**, yet:

- Couchbase CAS is not an arbitrary Java-incremented counter.
- SDK APIs may throw different exception types and retryability semantics.
- Spring Data `save` may detect new entities differently from the fake's assumptions.
- External SQL++ or sub-document mutations can alter CAS along paths the mock never models.

At minimum, have one end-to-end test through the actual production repository or SDK adapter.

## 9. TTL/Expiry: Mocks Do Not Control the Server Clock

Couchbase TTL is **document** metadata, not an automatic `expiresAt` JSON field. Service unit tests can check a policy like “Cart is created with a 30-minute TTL” by inspecting passed arguments, but cannot verify real document expiration.

SDK test example:

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;
import java.time.Duration;

String key = "cart::ttl::" + UUID.randomUUID();

collection.insert(
    key,
    JsonObject.create().put("customer_id", "customer::u100"),
    insertOptions().expiry(Duration.ofSeconds(3))
);

// Document initially exists.
assertTrue(collection.exists(key).exists());

// With Awaitility (separate test dependency), poll until expired.
await().atMost(Duration.ofSeconds(30))
    .pollInterval(Duration.ofMillis(250))
    .until(() -> !collection.exists(key).exists());
~~~

Test design guidelines:

- Use a dedicated document, a short TTL, and **bounded polling**, rather than expecting expiration at an exact millisecond.
- Do not use `Clock.fixed` or Reactor virtual time to “fast-forward” Couchbase Server time.
- Check bucket/collection `maxTTL` and actual mutation options.
- Check whether reads use **touch-on-read** or updates preserve expiry.
- Add dedicated tests when updates must **preserve** or **refresh** expiry per policy.

Mocking `Clock` is great for testing promo dates or business deadlines, but those are **two different clocks and two different contracts**: application business time vs storage expiry.

## 10. Sub-Document: Mocks Do Not Prove Path Atomicity

The Couchbase Java SDK supports `lookupIn` and `mutateIn` to operate on parts of a JSON document.

Example:

~~~java
import static com.couchbase.client.java.kv.MutateInSpec.upsert;

collection.mutateIn(
    "product::coffee250",
    List.of(
        upsert("inventory.available", 12),
        upsert("inventory.last_reason", "RESTOCK")
    )
);
~~~

A mock `collection.mutateIn` only checks that code built `MutateInSpec`; it does not prove:

- Whether path `inventory.available` is valid on the real document.
- Whether the operation succeeds or fails if parent `inventory` is missing or wrong-typed.
- That multiple sub-document specs in one `mutateIn` execute atomically at the document level.
- That document CAS changes and previously loaded Spring Data entities become stale.
- Whether indexed paths reflect the update.
- Whether arrays/fields grow past document size limits.

A good integration test creates a real document, runs `mutateIn` with **one intentionally failing spec**, and reads the body back to verify no partial update occurred. Then run a valid mutation and compare CAS before and after.

Do not call `arrayAppend` repeatedly against a fake `List` and assume the app can embed an unbounded event history. Sub-document mutations reduce network payload size, **but do not remove document size limits** or solve hot-document contention.

## 11. Transactions and Durability: Two Guarantees You Cannot Stub

### 11.1. Transactions: Multiple Documents Must Stay Consistent

An order placement workflow may need to:

1. Create an Order in `RESERVED` state.
2. Decrement Inventory stock.
3. Write a claim/idempotency key.

With a fake map, `save(order)` and `save(inventory)` mutate in-memory objects sequentially. A test setting `when(saveInventory).thenThrow(...)` and verifying the service called `rollback()` only proves the service **called a method named rollback**, not that Couchbase rolled back mutations.

Real transaction tests must:

- Use the real Couchbase Transactions SDK or Spring-managed transactions **configured and supported on your version**.
- Prepare multiple test documents in known states.
- Inject a controlled failure at a deterministic workflow step, never random network flakiness.
- Observe state after abort/commit using the right transactional read mechanism.
- Verify **no half-applied business state exists**; if using a saga, verify compensation and retry/idempotency.
- Run two concurrent transactions against Inventory to verify non-negative invariants.

**Do not assume `@Transactional` works automatically across every Spring Data Couchbase setup** like JPA. Transaction capabilities and propagation must be verified against the real API and server.

### 11.2. Durability: Mocked Responses Do Not Prove Data Protection

Couchbase supports durability levels such as `MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, and `PERSIST_TO_MAJORITY` depending on operation/version/topology. The requested level governs when the server acknowledges a mutation.

If a mocked SDK returns a `MutationResult`, there is no proof:

- That the cluster has enough replicas/quorum for the requested durability level.
- Whether a node failure causes a timeout or ambiguous result.
- Whether retries create duplicate side effects.
- That the durability level sent to the server matches production configuration.

Failure and ambiguous-result scenarios require dedicated tests with controlled cluster/topology setup; a single container does not fully simulate replicas or failover.

## 12. Reactive: Mono.just Proves No Real I/O

A mocked reactive repository often uses:

~~~java
when(repository.findById(key))
    .thenReturn(Mono.just(product));
~~~

Using `StepVerifier`:

~~~java
StepVerifier.create(service.findProduct(key))
    .expectNext(product)
    .verifyComplete();
~~~

This verifies that the service pipeline **wires up the mock-supplied publisher**. It **does not test** Couchbase connectivity, query result backpressure, timeouts, serialization, cancellation, or real server conflicts.

Reactive integration test:

~~~java
String key = "product::reactive::" + UUID.randomUUID();

StepVerifier.create(
    reactiveRepository
        .save(new Product(key, "Coffee", 100000))
        .flatMap(saved -> reactiveRepository.findById(saved.getId()))
)
    .assertNext(actual -> {
        assertEquals(key, actual.getId());
        assertEquals("Coffee", actual.getDisplayName());
    })
    .verifyComplete();

StepVerifier.create(reactiveRepository.deleteById(key))
    .verifyComplete();
~~~

Key takeaways:

- Publishers typically **perform no I/O upon creation alone**; tests must subscribe.
- Reactive cleanup must also be subscribed/verified.
- For CAS conflicts, verify the actual `onError` signal; tests must not swallow all exceptions via `onErrorResume` and pass.
- Reactor virtual time helps test `delay`/`timeout` **inside the pipeline**, not fast-forward Couchbase TTL.
- Network/SDK errors are often emitted asynchronously; mocking `Mono.error(...)` does not prove the server emits that exact error type in real scenarios.

Reactive unit tests with mocks **remain very useful** for error-handling branches, retry budgets, and domain status mapping; just state their scope clearly.

## 13. Minimum Testing Model: Unit + Mapping + Integration + Resilience

A balanced strategy:

~~~mermaid
flowchart TB
    U["Unit tests: domain + service\nAppropriate mocks/fakes"]
    M["Mapping contract: Spring Data JSON\nCross SDK read/write"]
    I["Couchbase integration\nKV, index, CAS, TTL, query, transactions"]
    R["Resilience/performance\nFailover, durability, concurrent load"]
    U --> M --> I --> R
~~~

Do not skip the unit layer because integration tests seem “more comprehensive”: unit tests give fast feedback and pinpoint bugs easily. Do not skip the integration layer because unit tests PASS: Couchbase semantics live behind the boundary.

| Group | Relative Speed | Scope | When to Run |
| --- | --- | --- | --- |
| Domain/service unit | Very fast | Invariants, error branches, retry policies | Every commit |
| Mapping contract | Medium | Java ↔ JSON, `@Field`, constructors, ID/CAS, legacy | PRs affecting entities/converters; ideally a smoke suite in every CI run |
| Repository/SQL++ integration | Medium to slow | Keyspace, queries, indexes, consistency, CAS, expiry | CI before merge/deploy |
| Transaction/concurrency integration | Slower, needs setup | Multi-document invariants and conflicts | Selective CI + nightly |
| Resilience/load | Resource-heavy | Topology, durability, failover, p95/p99 | Pre-release/nightly, production-like environment |

**Not every individual test needs a full cluster**, yet the overall test suite must provide strong evidence for every critical capability your application relies on.

## 14. Testcontainers: Real Server Instead of a Mock Server

Testcontainers can start Couchbase Server inside a dedicated test container. Combining it with Spring Boot `@DataCouchbaseTest` loads only the data layer. However:

- `@DataCouchbaseTest` **does not provide Couchbase Server itself**; it must connect to a server/container.
- `@ServiceConnection` supplies connection details to Spring Boot on supported versions, but does not auto-create custom scopes, collections, or business indexes.
- Testcontainers requires a working Docker/container runtime and may need substantial RAM/CPU for Couchbase.
- Testcontainers packages and artifacts differ across major versions; pick versions through your project's BOM and check release notes.

Spring Boot 3.x / Testcontainers 1.x style example using the **default collection** to focus on verifying mapping and KV:

~~~java
package com.example.shop.catalog;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;

import com.couchbase.client.java.Cluster;
import org.junit.jupiter.api.Test;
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
    "spring.data.couchbase.bucket-name=shop_test")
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
            .withBucket(new BucketDefinition("shop_test"));

    @Autowired ProductRepository repository;
    @Autowired Cluster cluster;

    @Test
    void persistsActualJsonAndDocumentKey() {
        String key = "product::it::" + UUID.randomUUID();

        try {
            Product saved = repository.save(
                new Product(key, "Arabica Coffee", 150000));

            Product loaded = repository.findById(key).orElseThrow();
            assertEquals("Arabica Coffee", loaded.getDisplayName());

            var result = cluster.bucket("shop_test")
                .defaultCollection().get(key);
            var json = result.contentAsObject();

            assertEquals("Arabica Coffee",
                json.getString("display_name"));
            assertEquals(150000L, json.getLong("price_vnd"));
            assertFalse(json.containsKey("id"));
            assertNotEquals(0L, result.cas());
        } finally {
            repository.deleteById(key);
        }
    }
}
~~~

This is a **version-dependent learning pattern**: the `community-7.2.5` image, imports, and bucket config illustrate one dependency set; pin a team-verified image/artifacts and adjust for your Spring Boot/Testcontainers version. When using named scopes/collections, add setup for that exact keyspace and annotate the entity with `@Scope`/`@Collection`; this default-collection test **does not prove production named collections are configured properly**.

Add dedicated tests for:

1. Spring Data writes → SDK reads raw JSON, ID, CAS.
2. SDK writes legacy JSON → Spring Data reads.
3. Derived methods/`@Query` with ONLINE indexes and consistency.
4. Concurrent updates from two snapshots sharing the same CAS.
5. TTL expiration / preserve expiry.
6. Transactions and sub-document operations if used by the workload.

### 14.1. @DataCouchbaseTest or @SpringBootTest?

Use `@DataCouchbaseTest` when you need entity converters, templates, and repositories; it restricts beans outside the data slice. Use `@SpringBootTest` when your goal includes service orchestration, security, messaging, or relevant transaction configuration.

Do not apply `@SpringBootTest` to every simple calculation. Do not claim `@DataCouchbaseTest` tests services/controllers if those beans are not in the context. Explicitly `@Import` needed beans when appropriate.

### 14.2. If Testcontainers Cannot Be Used Yet

You can use a CI-managed Couchbase test cluster, provided:

- It is completely isolated from production.
- It has dedicated test buckets/scopes/collections.
- Data setup/cleanup is deterministic; never call `deleteAll` on shared collections.
- Index/service readiness is verified.
- The Server version matches compatibility targets.
- Write permissions and credentials are never shared with production.

Some unit suites can also run converter-focused tests without a server to catch basic mistakes. However, those are only **supplementary** and cannot replace full integration tests when verifying Couchbase semantics.

## 15. Design Test Doubles Deliberately: Don't Pretend to Run Couchbase

Guidelines so mocks/fakes never mislead readers:

- Name tests clearly: `CatalogServiceUnitTest`, `ProductMappingIT`, `ProductCasIT`.
- State the test goal in method names: `translatesConflictTo409`, never name a Mockito stub test `couchbaseRejectsStaleWrite`.
- Stub exact **boundary exceptions** that production code handles; never invent exceptions that never occur.
- Avoid `when(save(any())).thenReturn(input)` for tests needing post-save metadata, as that assumption breaks for immutable entities or new CAS values.
- If a fake implements a subset (such as an in-memory Map), explicitly document `NO_CAS`, `NO_TTL`, `NO_QUERY`.
- Use **contract tests** on the real adapter to verify SDK/Spring Data error mapping into domain exceptions.
- When upgrading SDK/framework versions, re-run contract tests rather than just updating mocks.

### 15.1. A Good Example of Mocking Exceptions

Service translating optimistic locking into a domain error:

~~~java
public void updatePrice(String id, long newPrice) {
    Product product = products.findById(id).orElseThrow();
    product.changePrice(newPrice);

    try {
        products.save(product);
    } catch (OptimisticLockingFailureException ex) {
        throw new ProductConflictException(id, ex);
    }
}
~~~

Unit test:

~~~java
@Test
void translatesOptimisticLockToDomainConflict() {
    ProductRepository repository = mock(ProductRepository.class);
    CatalogWriteService service = new CatalogWriteService(repository);

    Product product = new Product("product::a", "A", 100000);
    when(repository.findById("product::a"))
        .thenReturn(Optional.of(product));

    when(repository.save(any(Product.class)))
        .thenThrow(new OptimisticLockingFailureException("stale"));

    assertThrows(ProductConflictException.class,
        () -> service.updatePrice("product::a", 120000));
}
~~~

Valid conclusion: **the service reacts properly when given that exception**. To verify the real repository throws that exception when two writers edit concurrently, run a separate **CAS integration test**.

This snippet illustrates a test assuming your project defines `CatalogWriteService`/`ProductConflictException`, rather than code defined in the earlier service example.

## 16. Network Errors, Retries, and Ambiguous Write Results

A service may retry on timeout. Mocks are great for verifying “at most 3 attempts with backoff”, but mocks cannot tell **whether the server already applied the mutation before the timeout**.

Scenarios to consider:

| Case | Mock Only Returns Error | Consequence Requiring Real-System Testing |
| --- | --- | --- |
| Timeout before sending | No mutation | Safe to retry if operation is idempotent |
| Timeout after server write succeeded | Mock still reports timeout | Retry may create duplicates or alter CAS |
| Node failover/insufficient replicas | Stub throws exception | Real durability/quorum determines the outcome |
| Slow query index after mutation | Stub returns empty list | Could be index lag rather than missing document |
| Key just deleted by TTL | Stub returns `Optional.empty()` | Need to understand expiry/clock and permissions/keyspace |
| CAS mismatch after another writer | Stub throws conflict | Retry must re-read and re-evaluate business rules |

Key/idempotency token choices matter: if each retry generates a new `UUID` for an Order, duplicates can be created. For insert-only operations, the server can return `DocumentExistsException` on a retry after the first attempt actually created the document; the app must distinguish “already created by this request” from a collision with another request.

**Never write tests assuming every timeout is safe to retry.** Classify idempotent vs non-idempotent operations, side-effect timing, and recovery paths; then use fault-injection/topology tests in a dedicated environment for critical cases.

## 17. Key Management, Test Data, and Cleanup Issues Can Mask Results

Even against a real server, poorly configured tests can yield false evidence:

| Anti-pattern | Why It Is Dangerous | Better Approach |
| --- | --- | --- |
| Every test uses `product::1` | Parallel tests overwrite and read wrong fixtures | Unique keys with UUID/namespace |
| Connecting to laptop Couchbase by default | Different machines/CI have different datasets | Testcontainers or dedicated test cluster |
| `deleteAll()` on a shared collection | Wipes fixtures of other tests | Key-scoped cleanup, separate test collections |
| Create index then sleep 1 second | Index readiness is non-deterministic | Poll index status with timeout |
| Query immediately after save with `NOT_BOUNDED` | Flaky due to index lag | Choose consistency deliberately |
| Expect TTL test to vanish at exact 3,000 ms | Server clock/expiry scheduling is not ms-exact | Poll until expired within a reasonable window |
| Catch `Exception.class` and treat as PASS | Config/permission errors pass as success | Assert exact exception and inspect state |
| Disable SSL/auth in tests when prod enforces RBAC | Misses RBAC/TLS failures | Maintain a suite matching security topology |
| Use single Docker container to “test failover” | Lacks replicas/equivalent topology | Dedicated multi-node environment |
| Skip integration tests without Docker and report green CI | No persistence proof | Separate CI gate and mark skips as incomplete |

Regarding sensitivity, never log raw JSON containing personal data in CI logs. Good fixtures use synthetic data, isolated keys, proper cleanup, and safeguards against accidentally targeting production.

## 18. Practice Exercise: Mocks PASS While Stock Reservations Overwrite

**Context:** a retail system stores:

~~~text
Inventory document key: inventory::coffee250
JSON body:
{
  "sku": "coffee250",
  "available": 1
}
~~~

Two concurrent requests each try to reserve 1 unit. The service:

1. `findById("inventory::coffee250")`.
2. If `available >= 1`, decrements it to 0.
3. `save(inventory)`.
4. Creates Order `RESERVED`.

A unit test using a sequential fake `Map` can PASS for both requests: each call receives the state prepared by the test, with no real CAS and no contention. If the service saves the whole document without CAS checking, **both Orders can be confirmed even though only 1 unit existed**.

### 18.1. Learner Requirements

Design at least four tests:

1. A business unit test with `available=0` rejecting the reservation.
2. A mock unit test checking the service handles an optimistic lock conflict from the repository.
3. A CAS integration test with **two independent snapshots** of Inventory.
4. An integration/workflow test ensuring two Orders cannot both become RESERVED for a single unit, matching the transaction or saga mechanism used by the app.

Add two extensions: reservation TTL and a SQL++ query listing ACTIVE reservations.

### 18.2. Reference Answer — Layered

| Test Layer | Setup | Assertion | Must Not Conclude |
| --- | --- | --- | --- |
| Domain unit | Inventory with `available=0` | `reserve(1)` is rejected | CAS/DB is working |
| Service mock | `save` stubbed to throw conflict | Service reports domain conflict/retries properly | Real server enforces conflicts |
| CAS integration | Two entities from same document/CAS | Second writer does not overwrite first writer | Multi-document transactions are atomic |
| Workflow integration | Inventory 1, two requests and Order docs | At most one reservation/order succeeds; remaining state consistent | All failover topologies covered |
| TTL integration | Reservation with short expiry | Expiry occurs and release/cleanup logic works | Fake clock governs TTL |
| SQL++ integration | Multiple reservations, matching index | Filtering/sorting matches real JSON and consistency | Mock queries replace indexes/optimizer |

When testing CAS:

~~~java
Inventory one = inventoryRepository.findById(key).orElseThrow();
Inventory two = inventoryRepository.findById(key).orElseThrow();

// Assumes Inventory.reserve(1) mutates each instance's state.
one.reserve(1);
inventoryRepository.save(one);

two.reserve(1);
assertThrows(OptimisticLockingFailureException.class,
    () -> inventoryRepository.save(two));
~~~

This snippet is an **outline** assuming the project defines `Inventory`, `InventoryRepository`, and `reserve` with `@Version`. Always verify the final state in Couchbase and the corresponding Order. When testing two real concurrent requests, coordinate them so **both read the snapshot before the first writer writes**, rather than hoping a race happens by chance.

### 18.3. Self-Check Questions

1. **Does Mockito returning a stubbed Product prove `@Field` is right?** No; the converter never ran.
2. **Does Mockito throwing a CAS exception prove Couchbase rejects stale writes?** No; it only checks service exception handling.
3. **Why read raw JSON via the SDK after Spring Data save?** To verify the JSON contract independently of Spring Data's reader mapping.
4. **Does `findById` by key require a secondary index?** No; KV operations usually do not.
5. **If a SQL++ query after save misses the document right away, did save fail?** Not necessarily; the index may simply be lagging.
6. **Does `Thread.sleep(2000)` prove exact TTL behavior?** No; bounded polling and the expiry contract are needed.
7. **Do two writers modifying different fields share the same CAS?** Yes, if they modify the same document, even on different fields.
8. **Do sub-document mutations remove document size limits?** No.
9. **Can an in-memory fake fully simulate Couchbase transactions?** It can mimic parts, but cannot prove real Couchbase transaction behavior.
10. **Does `Mono.just(product)` call Couchbase Server?** No, it is merely a publisher of an already-available value.
11. **Is a single-node Testcontainers setup enough to test failover durability?** No; an appropriate multi-node topology is required.
12. **Should mocks be abandoned completely?** No; mocks are great for domain/service orchestration when paired with real-server persistence evidence.
13. **If CI skips integration tests, can you claim Couchbase semantics were verified?** No.
14. **When upgrading the SDK adapter version, what must be done beyond updating mocks?** Run contract/integration tests against the target SDK/Server version.

## 19. Checklist Before Marking a Feature “Couchbase-Tested”

- [ ] Unit tests verify business invariants and error branches with simple data.
- [ ] Mocks/fakes are clearly named and scoped, never claiming to prove server semantics.
- [ ] Tests exercise Spring Data converters and verify real raw JSON via the SDK.
- [ ] `@Id`, `@Field`, `@Version`, constructors/records, and type hints (where used) are tested.
- [ ] Exact buckets/scopes/collections are created in the test environment, not just the default collection.
- [ ] KV insert/upsert/replace/remove semantics and expected errors are tested.
- [ ] Integration tests cover repository derived queries or custom SQL++ queries.
- [ ] Matching indexes, readiness checks, and scan consistency/read-after-write are verified.
- [ ] MISSING, NULL, wrong types, and historical data are tested when schema is flexible.
- [ ] CAS is tested with two independent snapshots, verifying the right exception and no lost updates.
- [ ] TTL is tested via server expiry and bounded polling; preserve-expiry behavior is checked on updates.
- [ ] Multi-document transactions or compensation workflows are verified properly.
- [ ] Sub-document mutations test error paths, atomicity, and CAS where applicable.
- [ ] Reactive I/O is subscribed/verified, and cleanup actually executes.
- [ ] Retries/durability/ambiguous results have idempotency policies and risk-appropriate tests.
- [ ] Tests use isolated keys, targeted cleanup, and never touch production.
- [ ] CI clearly indicates integration tests actually ran and PASSED without silent skips.
- [ ] Performance/failover measurements use suitable environments rather than mocks or single containers.

## Official References

- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): document mapping, `@Id`, `@Field`, `@Version`, and type information.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): repositories, key-based KV, and query methods.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): test slices and choosing `@DataCouchbaseTest`/`@SpringBootTest`.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection` and connection details.
- [Testcontainers for Java — Couchbase](https://java.testcontainers.org/modules/databases/couchbase/): `CouchbaseContainer` and service/bucket configuration.
- [Mockito — API Reference](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html): stubbing, verification, and mock interactions.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): insert/upsert/replace/remove, CAS, and KV operation errors.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): query parameters, scan consistency, and index visibility.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): path-based lookup/mutate and atomicity.
- [Couchbase Java SDK — Concurrent Document Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html): CAS and concurrent writes; combine with SDK durable writes docs when testing durability.
- [Couchbase Server — Transactions](https://docs.couchbase.com/server/current/learn/data/transactions.html): multi-document transaction principles and conditions to test.
- [Project Reactor — StepVerifier](https://projectreactor.io/docs/test/release/reference/): testing reactive publishers and the limits of virtual time.
