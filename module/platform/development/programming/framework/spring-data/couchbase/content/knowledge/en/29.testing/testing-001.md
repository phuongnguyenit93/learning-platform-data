# Layering Business, Mapping, and Data Integration Tests in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **business unit tests**, **entity–JSON mapping tests**, **repository/template tests**, and **data/workflow integration tests** in a Spring Data Couchbase application.
2. Choose the right **test double** (stub/mock/fake) or **real Couchbase in an isolated environment** depending on the bug you need to catch.
3. Write JUnit 5 tests for business rules **without starting Spring or a database**.
4. Configure tests with `@DataCouchbaseTest`, Testcontainers, `@ServiceConnection`, or explicit connection configuration according to your Spring Boot version.
5. Verify `@Document`, `@Id`, `@Field`, `@Version`, nested objects, constructors, and actual JSON content, rather than only checking returned Java objects.
6. Test **KV by key**, **SQL++ by attributes**, **indexes and scan consistency**, **CAS**, **TTL**, **transactions**, and **reactive publishers** separately.
7. Design fixtures, cleanup, isolation, CI, and a failure matrix so your test suite is stable, reproducible, and never touches production data.

This topic belongs to the **Testing** chapter of the **SPRING_DATA_COUCHBASE** module. This module builds the Couchbase data access layer using Spring Data document mapping, repositories, `CouchbaseTemplate`, and SQL++, while also managing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs. Because those parts involve **server-executed behavior**, testing with mocks alone is not enough to prove they work properly.

## 1. Do Not Call Everything a “Repository Unit Test”

A sales service may contain three groups of rules:

- **Business logic:** an order must have at least one line item; quantities must be positive; total amount must not overflow; a cancelled order cannot be confirmed.
- **Mapping:** `@Id` becomes the Couchbase document key, `@Field("total_amount_vnd")` stores the right JSON field name, `@Version` reflects CAS, and nested value objects can be read back.
- **Data integration:** the repository uses the right keyspace, indexes serve SQL++, concurrent writes detect conflicts, TTL expires documents, and transactions leave no half-applied state.

You cannot replace these three groups with a single test. **Business unit tests** can run in milliseconds and test only Java; **mapping tests** need the real converter mechanism; **data integration tests** need real server/query/index capabilities.

~~~mermaid
flowchart TB
    U["Business unit test\nNo Spring, no DB"]
    M["Mapping / persistence test\nSpring Data + real Couchbase"]
    I["Integration test\nRepository, Query, index, CAS, TTL"]
    E["Workflow / E2E test\nAPI, multiple services, transactions"]
    E --> I
    I --> M
    M --> U
~~~

The diagram illustrates **verification scope**, not a claim that all four layers must always use four different frameworks. In practice, an integration test can cover mapping as well, but it should not replace small, fast, isolated business tests.

### 1.1. Test Layer Matrix

| Layer | What Actually Runs | Are Mocks/Fakes Appropriate? | Bugs to Catch |
| --- | --- | --- | --- |
| **Business unit** | Domain objects, policies, calculators | Yes; especially for clock/ID generator or storage ports | Invalid invariants, rounding, states, limits |
| **Service unit** | Service + fake/mock repository port | Yes, if testing orchestration | Proper calls, retry decisions, mapping exceptions to HTTP |
| **Mapping test** | Spring Data converter + SDK/Couchbase test | Mocks are not enough to prove real JSON | Wrong `@Field`, key/CAS, constructors, type hints, null/missing |
| **Repository/Template integration** | Minimal Spring context + Couchbase | Real database should be used | Wrong collection, query/index, scan consistency |
| **Concurrency/expiry/transaction** | Multiple conditional server operations | Cannot substitute with mocks to conclude correctness | CAS lost updates, TTL, transaction commit/rollback |
| **API/workflow integration** | HTTP controller, service, persistence, optionally message broker | Fakes for external systems if not the focus | End-to-end flows, authorization, connection errors, idempotency |
| **Load/resilience test** | Production-like infrastructure | Mocks do not reflect server performance | p95/p99, index lag, throughput, failover, resource limits |

A mock repository returning `Product` from a `Map` only proves that the service uses that port as expected; it **does not prove** that `ProductRepository.findById` will read the right `@Collection` or that a SQL++ query will see a newly written document.

## 2. An End-to-End Example Domain: Draft Order and Cart

To avoid having each test use unrelated document types, we use **Order** in bucket `shop`, scope `sales`, collection `orders`:

- Key: `order::125`.
- Contains `customer_id`, `status`, list `lines`, `total_amount_vnd`.
- `@Version` to verify CAS when two requests modify one Order.
- Each line contains `sku`, `unit_price_vnd`, `quantity`.
- Statuses `DRAFT`, `CONFIRMED`, `CANCELLED`.

Expected JSON body after saving:

~~~json
{
  "_class": "com.example.shop.sales.Order",
  "customer_id": "customer::u100",
  "status": "DRAFT",
  "lines": [
    {
      "sku": "coffee250",
      "unit_price_vnd": 150000,
      "quantity": 2
    }
  ],
  "total_amount_vnd": 300000
}
~~~

`_class` may appear depending on the type mapper, `order::125` is the **document key stored outside the body**, and CAS is **server metadata**. Do not assume the body must contain `"id":"order::125"` or `"version":42`.

### 2.1. Separating Domain Rules from Persistence

An `OrderLine` is a value object that can be tested completely in Java:

~~~java
package com.example.shop.sales;

import org.springframework.data.couchbase.core.mapping.Field;

public record OrderLine(
        String sku,
        @Field("unit_price_vnd") long unitPriceVnd,
        int quantity) {

    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (unitPriceVnd < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid price/quantity");
        }
    }

    public long amountVnd() {
        return Math.multiplyExact(unitPriceVnd, quantity);
    }
}
~~~

A business function independent of Couchbase:

~~~java
package com.example.shop.sales;

import java.util.List;

public final class OrderPolicy {
    private OrderPolicy() {}

    public static long totalVnd(List<OrderLine> lines) {
        if (lines == null || lines.isEmpty() || lines.size() > 50) {
            throw new IllegalArgumentException("Order requires 1 to 50 lines");
        }

        long total = 0;
        for (OrderLine line : lines) {
            if (line == null) {
                throw new IllegalArgumentException("Null order line");
            }
            total = Math.addExact(total, line.amountVnd());
        }
        return total;
    }
}
~~~

`Math.multiplyExact` and `Math.addExact` detect `long` overflow. In a real payment system, currency, rounding, tax, and discount policies are also needed; this example focuses on layered testing.

`@Field("unit_price_vnd")` on the record component is a mapping detail that must be verified at the persistence layer: the Java name is `unitPriceVnd`, while the sample JSON uses `unit_price_vnd`. Unit tests for price calculation do not catch typos in this field name.

## 3. Layer 1 — Business Unit Tests: No Spring, No Couchbase

JUnit 5 example:

~~~java
package com.example.shop.sales;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class OrderPolicyTest {

    @Test
    void totalsTwoLines() {
        long total = OrderPolicy.totalVnd(List.of(
            new OrderLine("coffee250", 150000, 2),
            new OrderLine("cup01", 50000, 1)
        ));

        assertEquals(350000L, total);
    }

    @Test
    void refusesEmptyOrder() {
        assertThrows(IllegalArgumentException.class,
            () -> OrderPolicy.totalVnd(List.of()));
    }

    @Test
    void refusesInvalidQuantity() {
        assertThrows(IllegalArgumentException.class,
            () -> new OrderLine("coffee250", 150000, 0));
    }

    @Test
    void detectsArithmeticOverflow() {
        assertThrows(ArithmeticException.class,
            () -> OrderPolicy.totalVnd(List.of(
                new OrderLine("huge", Long.MAX_VALUE, 2)
            )));
    }
}
~~~

This unit test does not use `@SpringBootTest`, `@DataCouchbaseTest`, or Testcontainers. Benefits:

- Runs very fast and fails close to the faulty logic.
- Does not depend on ports, index builds, networks, or container startup.
- Can be executed with hundreds or thousands of input parameters.
- Can use **property-based testing** to verify invariants such as “the total always equals the sum of line amounts when there is no overflow” or “no line has a non-positive quantity”.

**This is not proof of correct Couchbase mapping.** The unit test above cannot catch a typo in `@Field("total_amout_vnd")` or a repository pointing to the wrong scope.

### 3.1. Service Unit Tests with a Fake Repository

If a service depends on a business port `OrderStore`, use a fake to verify orchestration:

~~~java
public interface OrderStore {
    java.util.Optional<OrderDraft> findByKey(String key);
    OrderDraft save(OrderDraft order);
}

public record OrderDraft(
        String key, String customerId, List<OrderLine> lines) {

    public OrderDraft {
        lines = List.copyOf(lines);
    }

    public OrderDraft add(OrderLine line) {
        var next = new java.util.ArrayList<>(lines);
        next.add(line);
        return new OrderDraft(key, customerId, next);
    }
}
~~~

In-memory fake:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryOrderStore implements OrderStore {
    final Map<String, OrderDraft> values = new HashMap<>();

    @Override
    public Optional<OrderDraft> findByKey(String key) {
        return Optional.ofNullable(values.get(key));
    }

    @Override
    public OrderDraft save(OrderDraft order) {
        values.put(order.key(), order);
        return order;
    }
}
~~~

You can use a fake to test whether the service **calls save after creating a modified copy**, but you must not claim this fake simulates CAS, TTL, indexes, or transactions. If you need to prove real concurrency, move to the integration layer.

### 3.2. Time and ID Dependencies Must Be Controllable

Instead of calling `Instant.now()` or `UUID.randomUUID()` deep inside policy code, inject a `Clock` or `IdGenerator` when you want to test time-based or idempotency rules:

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2026-11-25T08:00:00Z"),
    ZoneOffset.UTC
);
Instant createdAt = fixed.instant();
~~~

Do not use system time to assert `createdAt` with `==` or expect millisecond-exact matches. For TTL, real server time and the server's expiration scheduler require a dedicated integration test.

## 4. Layer 2 — Entity/JSON Mapping Tests: Exercising Real Converters and Metadata

Mapping tests need to catch errors that pure unit tests miss:

- `@Id` is the **document key** and does not automatically become an `id` field in the JSON body.
- `@Field("customer_id")` maps the Java name `customerId`.
- Nested value objects serialize into the right objects/arrays.
- `@Version` receives CAS metadata, and saving with a stale CAS is rejected.
- Constructors/`@PersistenceCreator` or record canonical constructors can materialize entities.
- MISSING fields, NULL, zero/false, enums, timestamps, and historical data are decoded properly.
- `@TypeAlias` and type discriminators work if root/nested polymorphism requires type information.

Merely calling:

~~~java
assertEquals(order.getCustomerId(), order.getCustomerId());
~~~

is meaningless for mapping: no serialization/deserialization occurs.

### 4.1. Sample Entity for Testing

~~~java
package com.example.shop.sales;

import java.util.ArrayList;
import java.util.List;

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

    @Field
    private String status;

    @Field
    private List<OrderLine> lines = new ArrayList<>();

    @Field("total_amount_vnd")
    private long totalAmountVnd;

    protected Order() {}

    public Order(String id, String customerId) {
        if (id == null || id.isBlank() ||
                customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Invalid ID");
        }
        this.id = id;
        this.customerId = customerId;
        this.status = "DRAFT";
        this.lines = new ArrayList<>();
    }

    public void addLine(OrderLine line) {
        if (!"DRAFT".equals(status)) {
            throw new IllegalStateException("Order is no longer a draft");
        }
        if (line == null || lines.size() >= 50) {
            throw new IllegalArgumentException("Too many lines");
        }
        long extra = line.amountVnd();
        this.totalAmountVnd = Math.addExact(totalAmountVnd, extra);
        this.lines.add(line);
    }

    public String getId() { return id; }
    public Long getCas() { return cas; }
    public String getCustomerId() { return customerId; }
    public String getStatus() { return status; }
    public long getTotalAmountVnd() { return totalAmountVnd; }
    public List<OrderLine> getLines() { return List.copyOf(lines); }
}
~~~

The example uses the default scope/collection to keep the test snippet simple and independent of custom keyspace creation. In real projects, annotate with `@Scope("sales")`/`@Collection("orders")` and create the exact scope/collection in the fixture; **testing on the default collection does not prove that a named collection configuration is correct**.

### 4.2. “save then findById” Is Still Not Enough Without Inspecting the JSON Body

~~~java
Order expected = new Order("order::test-001", "customer::u100");
expected.addLine(new OrderLine("coffee250", 150000, 2));

Order saved = orderRepository.save(expected);
Order actual = orderRepository.findById(saved.getId()).orElseThrow();

assertEquals("customer::u100", actual.getCustomerId());
assertEquals(300000L, actual.getTotalAmountVnd());
assertEquals(1, actual.getLines().size());
~~~

This is a good round-trip check, but to catch cases where **both writer and reader use the same wrong field name**, use the **raw SDK independently** to read the JSON body and verify it:

~~~java
var sdkResult = cluster.bucket("testbucket")
    .defaultCollection()
    .get(actual.getId());

var body = sdkResult.contentAsObject();

assertEquals("customer::u100", body.getString("customer_id"));
assertEquals(300000L, body.getLong("total_amount_vnd"));
assertFalse(body.containsKey("id")); // Under standard @Id mapping.
assertNotEquals(0L, sdkResult.cas());
~~~

If the application intentionally configures storing the ID in the body, the `containsKey("id")` assertion should match that contract; tests must follow the **actual configuration**, not a hidden assumption.

### 4.3. Testing Reads of JSON Written by External Sources

Another important case is **inserting JSON via the SDK** and then reading it through the repository:

~~~java
var collection = cluster.bucket("testbucket").defaultCollection();

String key = "order::external-import";
collection.insert(key, JsonObject.create()
    .put("customer_id", "customer::u100")
    .put("status", "DRAFT")
    .put("total_amount_vnd", 0L)
    .put("lines", JsonArray.create())
);

Order imported = orderRepository.findById(key).orElseThrow();
assertEquals("customer::u100", imported.getCustomerId());
~~~

This checks **whether the reader depends on the `_class` field**, and catches issues with data imported by the raw SDK or legacy systems without going through Spring Data. If the mapper is configured to require a type hint or subtype, prepare the appropriate JSON/type alias or expect the intentional failure.

## 5. Layer 3 — Persistence Tests with Real Couchbase and Testcontainers

A **Spring Boot test slice** does not mean the database is mocked. `@DataCouchbaseTest` primarily auto-configures `CouchbaseTemplate`/`ReactiveCouchbaseTemplate`, repositories, and entity mapping while restricting beans outside the data layer. For repositories to perform I/O, a **reachable Couchbase Server** is still required.

Combining it with **Testcontainers Couchbase** helps:

- Create an isolated Couchbase environment close to real Server behavior.
- Avoid depending on “a database running on the developer's laptop”.
- Run consistently in CI where Docker/container runtime is permitted.
- Test real SQL++ queries, indexes, CAS, TTL, and KV/Query/Index services.

Current Spring Boot documentation provides `@ServiceConnection` for `CouchbaseContainer`; check your Spring Boot/Testcontainers versions because package imports and Testcontainers artifacts vary across major versions.

### 5.1. Minimum Test Dependencies

A Java Spring Boot project needs the following dependency groups:

| Dependency | Purpose |
| --- | --- |
| `spring-boot-starter-data-couchbase` | Entity mapping and repositories |
| `spring-boot-starter-test` | JUnit 5, assertions, and Spring testing |
| Spring Boot **Testcontainers support** | `@ServiceConnection` and connection details |
| Testcontainers Couchbase module | Starts an isolated Couchbase Server |
| Testcontainers JUnit Jupiter integration | Manages `@Container` lifecycle |

**Version note:** Testcontainers Java 1.x typically uses Maven modules `org.testcontainers:couchbase` and `org.testcontainers:junit-jupiter`; 2.x versions split artifacts into `testcontainers-couchbase`/`testcontainers-junit-jupiter`. To avoid build errors, use a **matching BOM version** and check the exact coordinates for your chosen version. Spring Boot 3.x and 4.x also differ in the package of `@DataCouchbaseTest`.

### 5.2. @DataCouchbaseTest + @ServiceConnection Example

The following example illustrates the Boot **3.x** path with Boot 3.x test-slice imports; when using Boot 4.x, check the current test module/package before copying. Some Testcontainers versions may require a different supported image/version.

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
import org.testcontainers.couchbase.CouchbaseService;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@DataCouchbaseTest(properties =
    "spring.data.couchbase.bucket-name=testbucket")
@Testcontainers
class OrderRepositoryIT {

    @Container
    @ServiceConnection
    static final CouchbaseContainer couchbase =
        new CouchbaseContainer(
            DockerImageName.parse("couchbase/server:community-7.2.5"))
            .withEnabledServices(
                CouchbaseService.KV,
                CouchbaseService.QUERY,
                CouchbaseService.INDEX)
            .withBucket(new BucketDefinition("testbucket"));

    @Autowired
    private OrderRepository orderRepository;

    @Autowired
    private Cluster cluster;

    @Test
    void savesAndReadsRealDocument() {
        String id = "order::it::" + UUID.randomUUID();

        try {
            Order order = new Order(id, "customer::u100");
            order.addLine(new OrderLine("coffee250", 150000, 2));

            Order saved = orderRepository.save(order);
            Order reloaded = orderRepository.findById(id).orElseThrow();

            assertEquals("customer::u100", reloaded.getCustomerId());
            assertEquals(300000L, reloaded.getTotalAmountVnd());
            assertEquals(1, reloaded.getLines().size());

            var raw = cluster.bucket("testbucket")
                .defaultCollection().get(id);

            assertEquals(
                "customer::u100",
                raw.contentAsObject().getString("customer_id"));
            assertEquals(
                300000L,
                raw.contentAsObject().getLong("total_amount_vnd"));
            assertNotEquals(0L, raw.cas());
        } finally {
            orderRepository.deleteById(id);
        }
    }
}
~~~

Repository in the same package (or discovered by the test context scanner):

~~~java
package com.example.shop.sales;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository extends CouchbaseRepository<Order, String> {
}
~~~

This is an **integration pattern** that requires dependency and image configuration compatible with your project, rather than a guarantee of copy–paste execution across all versions. In Boot 4.x, Spring Boot documentation uses the test module/package `org.springframework.boot.data.couchbase.test.autoconfigure.DataCouchbaseTest`; in Boot 3.x it is typically `org.springframework.boot.test.autoconfigure.data.couchbase.DataCouchbaseTest`.

**What the test above actually confirms:** Spring Data connected to the container, looked up keys, wrote JSON, reconstructed the entity, and the SDK read the right body/CAS. It **does not yet confirm** named scopes, secondary indexes, transactions, or TTL unless dedicated tests are added.

### 5.3. When Not Using @ServiceConnection

With older Spring Boot versions or without Boot Testcontainers support, you can:

1. Start `CouchbaseContainer` before creating the Spring context.
2. Supply the **connection string, username, password, and bucket name** into Spring properties using `@DynamicPropertySource` (or equivalent configuration).
3. Keep the container static for the test class and create the right keyspace.
4. Never hardcode `localhost:8091` or developer-machine usernames/passwords.

Property names and `Cluster` creation must be verified against your Boot version. `@ServiceConnection` simplifies supplying Couchbase connection details, but **does not automatically create custom scopes, collections, or business indexes**.

## 6. Choosing @DataCouchbaseTest vs @SpringBootTest

| Need | Test Choice |
| --- | --- |
| Only repository, entity, converter, template | `@DataCouchbaseTest` |
| Domain service isolatable via ports | JUnit unit test with fake/mock |
| Service + repository + config + event publisher | `@SpringBootTest` or integration test with explicit bean selection |
| HTTP controller, security filter, transaction, persistence | `@SpringBootTest` and appropriate HTTP testing |
| Reactive repositories alone | `@DataCouchbaseTest` with supported reactive repository/template |
| End-to-end with broker/external APIs | High-level workflow tests, fakes/mocks where needed and real containers for key dependencies |

`@DataCouchbaseTest` **does not scan all regular `@Service` or `@Component` beans**; if a specific service is needed, use `@Import`, filters, or switch to `@SpringBootTest`. Avoid accidentally writing a test expecting a service to be injected and then switching the entire suite to `@SpringBootTest` just because the test slice scope wasn't understood.

Do not apply the default JPA mental model to Couchbase: tests annotated with `@Transactional` or assuming Spring automatically rolls back all changes after each test **do not inherently mean “roll back the database to its initial state”**. With Couchbase, verify actual transaction integration/version behavior and perform explicit cleanup/isolation.

## 7. Testing Keyspace: Bucket, Scope, Collection, and Document Key

In production, an entity may use:

~~~java
@Document
@Scope("sales")
@Collection("orders")
public class Order { /* ... */ }
~~~

Tests must create the **bucket `shop` (or corresponding test bucket), scope `sales`, and collection `orders`** before the repository runs. The same document key `order::125` in `_default._default` is not a document in `sales.orders`.

Matrix to verify:

| Scenario | Expectation |
| --- | --- |
| Key exists in the right collection | `findById` reads it |
| Key exists in a different collection | Typed repository does not look it up elsewhere |
| Key is missing | `findById` returns `Optional.empty()` |
| Scope/collection is missing | Test fails with a clear configuration error, never silently falling back to default |
| Test user lacks collection permission | Access/authorization error, not “document not found” |
| Same key in two collections | They remain two distinct documents |
| JSON body has `id` different from key | `@Id` follows document key, not body `id` |

**When using named collections**, you can create the keyspace via the Couchbase management API/SDK or supported SQL++ DDL before tests run. Use idempotent fixture setup and wait for services/indexes to become ready; never just sleep for a fixed duration hoping the cluster has initialized.

## 8. Testing KV vs SQL++: The Index Consistency Issue

Reading by key:

~~~java
Order found = orderRepository.findById(id).orElseThrow();
~~~

typically uses **Key-Value** and needs no secondary index. However, querying by attributes:

~~~sql
SELECT META(o).id AS orderKey, o.customer_id, o.status
FROM `testbucket`.`_default`.`_default` AS o
WHERE o.customer_id = $customerId;
~~~

requires a **matching index**. Create a dedicated index for tests/queries:

~~~sql
CREATE INDEX ix_orders_customer_status
ON `testbucket`.`_default`.`_default`(
    customer_id,
    status
);
~~~

This query must run after the index is ready for use. **Do not assume `CREATE INDEX` finishing means the index is already online in every version/deployment mode**; check index state, `EXPLAIN`, or a bounded wait/poll mechanism.

### 8.1. Read-After-Write and REQUEST_PLUS

After calling `save` on a document, `findById(id)` may see it via KV before a SQL++ query on `customer_id` sees it. The usual reason is **secondary index lag**, not a failed `save`.

The Couchbase Java SDK lets you specify scan consistency:

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;
import com.couchbase.client.java.json.JsonObject;

var result = cluster.query(
    """
    SELECT META(o).id AS orderKey
    FROM `testbucket`.`_default`.`_default` AS o
    WHERE o.customer_id = $customerId
    """,
    queryOptions()
        .parameters(JsonObject.create()
            .put("customerId", "customer::u100"))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
);
~~~

- `NOT_BOUNDED` (default in many SQL++ queries) can use the latest index state and **miss a newly written mutation**.
- `REQUEST_PLUS` waits for the index to catch up to the query request, improving read-after-write reliability at the cost of potential latency.
- **Mutation tokens/consistentWith** in the SDK can be used when consistency is only needed with known mutations; choose based on workload.

In tests, **do not turn `Thread.sleep(2000)` into `Thread.sleep(3000)` until it “stops flaking”**. Specify the consistency level under test and wait for index readiness with a bounded timeout.

### 8.2. Testing Repository Queries with Type Filters

Spring Data Couchbase may inject **type metadata** into generated SQL++ queries for repositories. If a query filters only on `customer_id` while the index does not match the predicate/type key, results or performance may differ from a handwritten SDK query.

For a derived method:

~~~java
List<Order> findByCustomerId(String customerId);
~~~

verify the actual JSON field name `customer_id`, the `_class`/type alias configuration, and the generated query. If the query runs frequently, use `EXPLAIN` and an index designed for the actual predicate (including sort/status), rather than only testing `findById`.

## 9. Concurrency Layer — CAS and Optimistic Locking

A proper CAS test must use **two independent snapshots of the same document**, not two references pointing to the same Java object.

Test flow:

~~~text
T0: INSERT Order -> CAS A
T1: Request 1 GET Order -> snapshot A1, CAS A
T2: Request 2 GET Order -> snapshot A2, CAS A
T3: Request 1 updates and SAVEs -> CAS B
T4: Request 2 SAVEs using CAS A -> expect conflict
~~~

JUnit example:

~~~java
@Test
void rejectsStaleWriter() {
    String id = "order::cas::" + UUID.randomUUID();

    try {
        orderRepository.save(new Order(id, "customer::u100"));

        Order first = orderRepository.findById(id).orElseThrow();
        Order second = orderRepository.findById(id).orElseThrow();

        first.addLine(new OrderLine("coffee250", 150000, 1));
        orderRepository.save(first);

        second.addLine(new OrderLine("cup01", 50000, 1));

        assertThrows(
            org.springframework.dao.OptimisticLockingFailureException.class,
            () -> orderRepository.save(second)
        );
    } finally {
        orderRepository.deleteById(id);
    }
}
~~~

This test is meaningful when the entity actually uses `@Version`/CAS and the repository implementation detects the conflict. When using the raw SDK, also test `replace` with an old CAS and verify the corresponding CAS mismatch error.

**Do not write tests asserting that CAS increments by 1.** CAS is an opaque token; you only need to know that the new value differs from the prior one after mutation.

### 9.1. What Else Needs Testing?

- Two writers modifying **different fields of the same document** also share a single CAS.
- Retries must **re-read → recompute business decisions → re-write**, not merely retry `save(staleObject)`.
- When side effects like sending email or charging payment exist, retries must not duplicate actions without idempotency.
- A `@Version` document can also be updated externally via SQL++; CAS changes and the stale entity becomes outdated.

Fake unit tests can verify **retry policy**, but real server tests are required to prove **CAS actually detects conflicts**.

## 10. TTL/Expiry Layer — Do Not Test with a Fake Clock

Suppose a Cart document has a TTL:

~~~java
@Document(expiry = 5)
public class EphemeralCart {
    @Id private String id;
    // ...
}
~~~

`expiry = 5` illustrates seconds under the annotation's default configuration. In real tests, verify:

1. Write the Cart via repository or template with the right TTL configuration.
2. Read immediately by key and verify the Cart exists.
3. Poll until the Cart is no longer readable within a reasonable maximum timeout.
4. Check whether reads touch TTL (`touchOnRead`) or updates refresh expiry.
5. Confirm TTL applies to the **entire document**, not individual nested elements.

A polling test with timeout, using Awaitility if available in the project:

~~~java
import static org.awaitility.Awaitility.await;
import static java.util.concurrent.TimeUnit.SECONDS;

await()
    .atMost(30, SECONDS)
    .pollInterval(1, SECONDS)
    .until(() -> cartRepository.findById(key).isEmpty());
~~~

Use a dedicated test key, and avoid accessing it in a way that accidentally refreshes TTL. `Clock.fixed` is useful for business time, but **does not make Couchbase Server's TTL clock run faster**.

Note: TTL/expiry depends on Spring Data version, `@Document` options, collection/bucket maxTTL, and mutation options. Tests should compare against the **active policy**, not a hard millisecond-exact expiration timestamp.

## 11. Transaction Layer — Testing Multi-Document Invariants

An inventory reservation flow may need to update both `Order` and `Inventory`:

~~~mermaid
flowchart LR
    A["Reserve order"] --> B["Read Inventory"]
    B --> C["Decrease available stock"]
    C --> D["Mark Order RESERVED"]
    D --> E["Commit"]
    C -.-> F["Failure after inventory change"]
    F --> G["Rollback / compensation"]
~~~

Transaction tests must prove **both succeed together or no half-applied state remains** according to the chosen mechanism, not just that the service called `save` twice.

Scenario:

- Prepare a DRAFT Order and Inventory with 3 units.
- Trigger a controlled failure at a step before commit (never rely on random faults).
- After failure, re-read **both documents** using an observation mode consistent with the transaction mechanism.
- Verify Order is not confirmed while Inventory was decremented — or if the system uses **saga/compensation**, verify compensation state and idempotency.
- Test the happy-path commit and concurrent reservation exceeding stock.

**Do not assume `@Transactional` in a Spring unit test rolls back all Couchbase mutations** like some JPA tests. Spring-managed transaction support depends on framework/configuration, SDK, and services used. If the app uses the Couchbase Transactions SDK directly, test that transaction API; if it uses a saga, test the compensation flow.

A multi-document transaction is not the answer for every query; choose based on invariants and actual latency/throughput needs.

## 12. Reactive Layer — Verify Publishers Are Subscribed and Completed

With a reactive repository:

~~~java
public interface ReactiveOrderRepository
        extends org.springframework.data.couchbase.repository
            .ReactiveCouchbaseRepository<Order, String> {
}
~~~

Test using Reactor `StepVerifier`:

~~~java
import reactor.test.StepVerifier;

String id = "order::rx::" + UUID.randomUUID();
Order newOrder = new Order(id, "customer::u100");

StepVerifier.create(
        reactiveOrderRepository.save(newOrder)
            .flatMap(saved ->
                reactiveOrderRepository.findById(saved.getId())))
    .assertNext(saved -> {
        assertEquals(id, saved.getId());
        assertEquals("customer::u100", saved.getCustomerId());
    })
    .verifyComplete();
~~~

Key points:

- `Mono`/`Flux` typically execute only when **subscribed**; creating a publisher without verifying means the test ran no I/O.
- `StepVerifier` verifies terminal signals, result counts, ordering, and expected errors.
- Cleanup must also actually be subscribed; calling `repository.deleteById(id);` and discarding the publisher may delete nothing.
- Do not call `.block()` in production reactive flows; tests can use `StepVerifier` or `block` with a timeout when setup/cleanup truly requires it.
- Reactor `VirtualTimeScheduler` does not fast-forward real Couchbase Server TTL or index build times.

For concurrent request tests, use independent threads and synchronization barriers when reproducing races, but avoid tests assuming fixed scheduler ordering without synchronization controls.

## 13. Testing Legacy Data, MISSING, NULL, and Polymorphism

Couchbase's flexible schema means mapping tests need fixtures **inserted directly by the SDK**, not just JSON serialized by new entities.

Sample matrix:

| Fixture | JSON Body | What to Check |
| --- | --- | --- |
| Missing new field | No `discount_percent` | Does legacy converter/reader handle it per version rules? |
| Explicit `null` | `"discount_percent":null` | Not conflated with MISSING if the domain distinguishes them |
| Valid zero | `"discount_percent":0` | Not treated as absent data |
| Wrong type | `"total_amount_vnd":"350000"` | Does not silently miscalculate money |
| Unknown enum | `"status":"UNKNOWN_V9"` | Intentional error/migration handling |
| Renamed field | `"customerId"` instead of `"customer_id"` | Old/new reader compatibility per plan |
| Old `_class` FQCN | Pre-refactor Java class name | Can type mapper/alias still read it? |
| Nested subtype | `choice._class` indicates subtype | Mapper instantiates the right concrete type |
| Missing type hint | SDK JSON without `_class` | How reading via concrete vs abstract type behaves |
| Key differs from body.id | Document key differs from JSON `id` | `@Id` still tracks document key |
| Nested null/empty field | `lines:[]`, `lines:null`, `lines` MISSING | Constructor/validation works properly |
| Mixed timestamps | ISO text or legacy format | Converter handles compatibility plan |

Test not only “can it be read”, but also **whether reading and re-writing** drops fields, alters type hints, turns MISSING into NULL, or unintentionally resets TTL.

### 13.1. Cross SDK and Spring Data Round-Trip Testing

There are two directions:

1. **Spring Data writes → SDK reads:** verifies actual JSON field names, ID/CAS, nested arrays.
2. **SDK writes → Spring Data reads:** verifies imported/legacy data lacking automatic framework metadata.

If you only use Spring Data in both directions, the writer and reader can share a mapping bug that the test never notices.

## 14. Do Not Mix Performance Tests with Unit Tests

A 2-second test may PASS while production suffers slow `p99` reads due to large documents or missing indexes. Maintain a separate **performance/resilience test** layer:

- p50/p95/p99 for `findById`, `save`, and filtered/sorted queries.
- Document size, growing arrays, index entries, heap/GC, and network bytes.
- Concurrent load on the same hot key to measure CAS conflicts/retries.
- Index builds, rebalance/failover if the architecture needs verification.
- Query `EXPLAIN` to confirm the optimizer picks the expected index.
- Timeouts, retry budgets, durability, and reactive backpressure.

Do not use **a single Testcontainers run on a laptop** as a benchmark to predict production reliably. Use a dedicated performance test environment with production-like configuration, representative datasets, and controlled resources. Set thresholds from business SLOs rather than an arbitrary “under 100 ms”.

## 15. Isolation and Cleanup: What Makes Tests Reliable

### 15.1. Use Unique Document Keys

Each test should use a key with a fixed namespace and a unique component:

~~~java
String key = "it::orders::" + UUID.randomUUID();
~~~

Do not share a fixed `order::125` across parallel tests and blame Couchbase when data is overwritten. Generating keys per test avoids collisions; for tests requiring determinism, inject an ID generator and isolate them separately.

### 15.2. Clean Up by Key, Not by Clearing a Shared Collection

~~~java
String key = "it::" + UUID.randomUUID();

try {
    // Run test with this key...
} finally {
    repository.deleteById(key);
}
~~~

When tests run in parallel, `deleteAll()` can wipe another test's fixtures. For TTL tests, you can use a dedicated collection/bucket and let expiry clean up data, while still ensuring the test environment does not accumulate unbounded resources.

In reactive tests, cleanup must be a subscribed/verified publisher:

~~~java
StepVerifier.create(reactiveOrderRepository.deleteById(key))
    .verifyComplete();
~~~

### 15.3. Common Sources of Flakiness

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| KV sees document, query misses it | Secondary index lag | `REQUEST_PLUS` or appropriate consistency |
| Query test fails after startup | Index not ONLINE yet or Query Service not ready | Bounded wait/readiness check |
| Passes alone, fails in suite | Key collisions, missing cleanup, shared static state | Unique IDs, isolated datasets, cleanup |
| TTL test intermittently fails | Expecting exact-moment expiration | Poll with timeout, check touch/expiry |
| CAS test does not fail as expected | Two references not independent or `@Version` misconfigured | Load two snapshots, verify real CAS |
| “Rollback” test leaves data behind | No real transaction or cleanup | Test real transaction API; delete fixtures |
| Reactive test does not run | Publisher never subscribed | `StepVerifier`/subscribe |
| Testcontainers slow to start | Image pull, low memory, missing services | Pin image/version, timeouts, CI resources |
| Permission error after creating collection | RBAC/permissions not configured | Fixture sets right test user/roles |
| Query results vary | Non-deterministic dataset/consistency/ordering | `ORDER BY` with tie-breaker, explicit consistency |

## 16. CI Pipeline: Fast Feedback with Real Data Proof

Suggested job/stage split:

~~~mermaid
flowchart LR
    C["Commit"] --> F["Format / static checks"]
    F --> U["Unit tests\nno database"]
    U --> M["Mapping + repository IT\nTestcontainers Couchbase"]
    M --> I["Query / CAS / TTL / transactions\nselective"]
    I --> P["Performance / resilience\nnightly or pre-release"]
~~~

Layering enables:

- **Small PRs:** formatting, compile, unit tests, and essential mapping/repository ITs.
- **PRs changing entities/queries/indexes:** also run migration fixtures, SQL++ `EXPLAIN`, and relevant CAS/TTL tests.
- **Nightly/pre-release:** transaction fault injection, concurrency, load, upgrade compatibility, and backup/restore if applicable.

What CI must guarantee:

1. Container runtime/Docker works and has enough resources for Couchbase.
2. The Couchbase image version is explicitly pinned, matching production and license terms.
3. Tests have finite timeouts; never hang indefinitely when Query Service is missing.
4. No production credentials; CI secrets are managed and never logged to stdout.
5. Tests never access production clusters or customer data.
6. Infrastructure failures are categorized separately; **never silently skip** critical integration tests.
7. Reports are layered: unit, mapping, repository/SQL++, concurrency, contract.
8. Test Couchbase/Spring Data upgrades against a compatibility matrix before changing dependencies.

**Do not mark a PR “Couchbase-tested” if the Testcontainers job was actually skipped due to missing Docker.** A local profile may allow skipping, but CI gates must clearly reflect completion requirements.

## 17. Sample Test Plan for a Real Entity Change

**Change request:** Product previously had JSON `"name"`; the new version uses `"display_name"`, adds `"currency":"VND"`, and the API allows updating the price.

Write tests by layer:

| Layer | Cases |
| --- | --- |
| Domain unit | Non-negative price, supported currency, rejects invalid-state updates |
| Service unit | V1 reader falls back to `name` conditionally, V2 missing currency rejected |
| Mapping | `@Field("display_name")`, `@Id`, CAS, constructor/record materialization |
| SDK ↔ Spring Data | Raw V1 JSON readable via transitional reader, raw V2 accurate |
| Repository | `findById` by key, save and reload new fields |
| SQL++ | Query on `display_name` with new index; does not miss V1 during migration |
| Concurrency | Two users updating price simultaneously detect CAS conflict |
| Migration | Idempotent batch, does not corrupt `currency:null`, preserves TTL |
| Rollback | V1 reader/writer has clear strategy when encountering V2 |
| API contract | JSON response exposes `id` from document key, does not leak `_class`/CAS |
| Performance | Query p95 meets SLO after indexing and migration |

### 17.1. Why Fallback Unit Tests Still Need Mapping Tests

Suppose a unit test for a normalizer reads raw V1 JSON and returns the right name. However, Spring Data mapping in the repository still only knows `@Field("display_name")`; if the production service goes straight through the repository instead of the normalizer, V1 data can become `null`.

**Tests must follow the exact code path that will execute**, not just a helper that “looks right”. Every layer must clarify the path:

~~~text
HTTP request
   -> Application service
      -> Repository/CouchbaseTemplate
         -> Mapping converter
            -> KV/SQL++/Server
~~~

For a new feature, at least one integration test must exercise **the full critical path** from service to server on appropriate fixtures.

## 18. Exercise: Design a Test Suite for a Cart with TTL and CAS

A system stores `Cart` at `shop.sales.carts`:

- `Cart` has key `cart::u100`, `@Version`, and a 1-hour TTL.
- The `lines` list is capped at 30 items.
- The UI views a cart by ID; the admin screen searches carts by `customer_id`.
- Two devices may edit the same cart concurrently.
- V1 data has `lines` MISSING; V2 always stores `lines:[]` or an array.
- Some requests use a reactive repository.

**Requirement:** split the tests so each layer catches a specific class of defects, specifying setup conditions and how to avoid flakiness.

### 18.1. Reference Solution

**Business unit:**

- Cannot add more than 30 lines.
- Positive quantity; no total overflow.
- When adding an item whose SKU is already present, merge rules are explicit.
- Locked carts reject edits.

**Mapping:**

- `@Id` uses `cart::u100` as the document key.
- `@Version` receives CAS.
- `lines:[]` round-trips cleanly; V1 MISSING is handled per approved business defaults.
- JSON `lines:null` and wrong types produce a result **distinct from V1 MISSING** if the contract requires it.

**Repository/Query:**

- `findById` fetches Cart via KV.
- `findByCustomerId` executes SQL++ on `customer_id` with an index.
- After writes, use appropriate consistency to avoid misdiagnosing index lag.

**CAS and TTL:**

- Load two independent Cart snapshots, update one successfully, second save from stale CAS conflicts.
- Test expiry by polling with timeout; verify `touchOnRead` if enabled.
- Verify TTL does not apply individually to each `CartLine`.

**Reactive:**

- Test `save().flatMap(findById)` with `StepVerifier`.
- Cleanup is genuinely subscribed.
- CAS errors emit via `onError` and are not swallowed by `onErrorResume`.

**CI/isolation:**

- Isolated Couchbase container creating `sales.carts` before tests.
- Keys include UUID or test-specific namespace; never call `deleteAll()` in parallel runs.
- Distinguish container/index-readiness environment failures from genuine mapping failures.

### 18.2. Self-Check Questions

1. **Do unit tests using a mock repository prove SQL++ queries are right?** No.
2. **Does `@DataCouchbaseTest` automatically run an embedded fake Couchbase Server?** No; it still requires connecting to a real server/test container.
3. **Why read raw JSON via the SDK after repository save?** To catch mapping bugs that Spring Data's writer and reader might both hide together.
4. **Does `findById` by key require a secondary index?** No.
5. **If a SQL++ query misses a record immediately after save, is saving definitely broken?** No; it may be due to secondary index lag.
6. **What does `REQUEST_PLUS` help with and trade off?** Waits for the index to catch up, which can increase latency.
7. **Why does a CAS test need two separate snapshots?** To simulate two writers starting from the same prior version.
8. **Can `Clock.fixed` fast-forward Couchbase TTL?** No; TTL uses server time.
9. **Does an unsubscribed reactive publisher write data?** Do not assume so; tests must subscribe/verify.
10. **Should you assume all `@Transactional` Couchbase tests roll back like JPA?** No; you must verify the actual transaction mechanism.
11. **Why avoid calling `deleteAll()` after each test?** It can delete data belonging to other tests running in parallel.
12. **Why is testing only V2 JSON written by the new entity insufficient?** It fails to verify reading historical or external non-framework SDK JSON.

## 19. Checklist to Finalize Your Testing Strategy

- [ ] Identify business invariants that can be tested without Spring or a database.
- [ ] Use fakes/mocks for orchestration, but never as proof of SQL++/CAS/TTL.
- [ ] Have Testcontainers or an isolated test cluster running real Couchbase Server.
- [ ] Document the Spring Boot/Testcontainers versions and `@DataCouchbaseTest` package in use.
- [ ] Test `@Id`, `@Field`, `@Version`, constructors, nested mapping, and raw JSON.
- [ ] Test both Spring Data → SDK and SDK → Spring Data.
- [ ] Create the exact bucket/scope/collection, permissions, and indexes in fixtures.
- [ ] Contrast KV by key with SQL++ by attributes; manage scan consistency.
- [ ] Include CAS conflict tests with two independent snapshots.
- [ ] Test TTL by polling with timeout, without fake clocks or fixed sleeps.
- [ ] Test multi-document transactions/compensation with controlled fault injection.
- [ ] For reactive code, verify subscription, completion, errors, and cleanup with `StepVerifier`.
- [ ] Include fixtures for legacy data, MISSING, NULL, wrong types, old aliases, and nested payloads.
- [ ] Use unique keys, key-scoped cleanup, and bounded parallelism.
- [ ] Do not treat `@Transactional` tests as automatic cleanup without proof.
- [ ] Measure `EXPLAIN`, p95/p99, and index cost in a dedicated pipeline.
- [ ] Have CI clearly report when integration tests are skipped or containers fail to start.
- [ ] Never use production clusters, real customer data, or production secrets in tests.

## Official References

- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@DataCouchbaseTest`, test slices, and auto-configuration scope.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`, `CouchbaseConnectionDetails`, and container integration.
- [Testcontainers for Java — Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/): `CouchbaseContainer`, `BucketDefinition`, connections, and dependencies.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Id`, `@Field`, `@Version`, constructors, and converters.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): Key-based CRUD, query methods, and repository mapping.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): reading JSON bodies, keys, CAS, and mutations.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): `QueryOptions`, `REQUEST_PLUS`, and query consistency.
- [Couchbase Java SDK — Sub-document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): path-based mutate/lookup and single-document atomicity.
- [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): secondary indexes and query plans.
- [Project Reactor — StepVerifier](https://projectreactor.io/docs/test/release/reference/): verifying signals from reactive publishers.
