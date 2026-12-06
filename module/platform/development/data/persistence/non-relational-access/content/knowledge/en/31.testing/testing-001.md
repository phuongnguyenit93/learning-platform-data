# Unit Testing Adapters Without Over-Mocking Storage Semantics

## 1. The Problem: Green Tests Yet Broken Production Data

A Java application uses MongoDB as the authoritative store for Orders, Redis for caching, Cassandra for writing telemetry, and Neo4j for relationship queries. The engineering team tests the adapters with Mockito. In unit tests, every `find` returns the expected document, every `save` succeeds, and every `delete` removes data exactly as defined in the mock. Line coverage is high; yet in production, the application hits these bugs:

- MongoDB encounters a duplicate key or updates with `matchedCount=0`, yet the mock always returned "updated."
- Real Redis values already expired past TTL, yet the fake cache stored an in-memory `Map` that never expires.
- Cassandra reads fail to see writes due to consistency levels and replication, yet the fake always returned the object just written.
- Neo4j `MERGE` violates uniqueness expectations without a constraint, yet the mock always returned a single node.
- A dropped network response after a successful write triggers a retry, doubling a counter or overwriting a newer revision.

The issue is **not that using Mockito is wrong**, but using mocks to **decide the outcome of the exact thing you need to verify**. Such tests prove one method calls another, not that the adapter works properly with the storage engine.

This lesson belongs to the **Testing** chapter in the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module examines Java applications accessing document, key–value, wide-column, and graph NoSQL stores with MongoDB, Redis, Cassandra, and Neo4j, while considering indexes, consistency, transactions, scaling, and failures. The goal of this lesson is to build a **layered testing strategy**: fast unit tests for controllable adapter logic, contract/integration tests with real stores for driver/server semantics, and fault/observability tests for guarantees under failure conditions.

### 1.1. Learning Objectives

After this lesson, you can:

1. Identify the **unit of responsibility** of an adapter and the boundaries between business ports, adapters, drivers, and databases.
2. Choose when to use stubs, fakes, mocks, spies, and when a **real database** is required.
3. Unit test mapper/codec policies, query specifications, key generation, validation, error classification, and retry decisions without simulating the entire DB.
4. Understand why over-mocking `MongoCollection`/`FindIterable`/`MongoCursor` creates brittle tests.
5. Write contract/integration tests using JUnit 5 and Testcontainers for MongoDB; extend the approach to Redis, Cassandra, and Neo4j.
6. Test hard outcomes: unmatched updates, duplicate keys, TTL, optimistic concurrency, tombstones, eventual consistency, transaction rollbacks, and retries after unknown outcomes.
7. Separate fast daily tests from tests requiring Docker/clusters without leaving behavioral gaps.
8. Evaluate test quality by **business invariants and observable outcomes**, not solely by coverage or mock invocation counts.

## 2. Where Does an Adapter Sit in a Java Application?

### 2.1. Dependency Diagram

~~~mermaid
flowchart LR
    API["REST / Message Handler"]
    DOM["Domain Service"]
    PORT["OrderRepository Port"]
    ADAPTER["MongoOrderRepository Adapter"]
    DRIVER["Mongo Java Driver"]
    DB[("MongoDB Server")]
    API --> DOM --> PORT
    ADAPTER -.->|"implements"| PORT
    ADAPTER --> DRIVER --> DB
~~~

The **Port** describes the capability the domain needs, such as `findById(tenantId, orderId)` or `transitionIfVersionMatches(...)`. The **Adapter** decides how to translate that capability into Mongo filters, Redis keys, CQL statements, or Cypher queries. The **Driver** handles serialization/transport and the **database** executes commands with real semantics.

When testing, ask: *what is under the adapter's control, and what is driver/database behavior?*

### 2.2. Three Distinct Test Layers

| Layer | Goal | What is replaced? | What must not be concluded |
|---|---|---|---|
| **Domain unit test** | Business policies, state transitions, orchestration | Repository **port** via purposeful stub/mock | Mongo/Cassandra/Redis query is correct |
| **Adapter logic unit test** | Mapping, query/filter construction, key codecs, timeout/retry policies | Extract pure helpers; stub dependencies **outside** the logic under test | Real DB constraints, transactions, TTL, or replication |
| **Adapter integration/contract test** | Driver + adapter + DB server fulfill the contract together | Use a real test DB or verified compatible server | Production cluster always has identical latency/topology/failover |

Add **system/fault tests** for multi-service consistency, Kafka/CDC, failover, network partitions, or data migrations. Not every test should spin up a cluster, yet properties enforced by the database must have **evidence from where they actually execute**.

### 2.3. Do Not Confuse "Testing the Adapter" with "Mocking the Whole Adapter"

If testing a service that calls a repository:

~~~text
OrderService (subject under test)
    -> fake/stub OrderRepository port
~~~

That is a valid **service unit test**, not a test of the Mongo adapter implementation.

If testing the adapter:

~~~text
MongoOrderRepository (subject under test)
    -> real Mongo Java Driver
    -> disposable MongoDB instance
~~~

That is usually an **adapter integration test**. You can unit test mappers/filter helpers inside the adapter, yet having Mockito return `first() = expectedDocument` does not prove the real Mongo filter isolates tenants correctly.

### 2.4. Good Tests Start from Observable Behavior

Low-value expectation:

~~~text
verify(collection).find(any(Bson.class));
verify(cursor).close();
~~~

Higher-value expectation:

~~~text
Given:
  Orders T1/O-1 and T2/O-1 already exist in the test DB.

When:
  adapter.find(T1, O-1)

Then:
  Returns only T1's data,
  with exact ID, exact types, and proper missing/null semantics.
~~~

Verifying `close` can be useful for resource ownership, yet it does not replace testing **actual results**. A test packed with dozens of `verify` calls can still miss cross-tenant data leakage.

## 3. Distinguishing Mocks, Stubs, Fakes, Spies, and Real Databases

### 3.1. Practical Vocabulary

| Type | Nature | Appropriate for | Easily misused when |
|---|---|---|---|
| **Stub** | Returns canned responses | Domain services calling repository ports | Used as proof of DB queries |
| **Mock** | Records/verifies interactions | Side-effect calls, retry policies, orchestration | Asserting every internal driver call |
| **Fake** | Simplified stateful implementation, e.g., in-memory | Service tests, modeling small well-defined contracts | Imitating databases with unique constraints/TTL/transactions/consistency |
| **Spy** | Wraps an implementation to observe parts | Verifying a specific side effect | Coupling tests to internal call structure |
| **Real test DB** | Real DB server in an ephemeral environment | Queries/constraints/TTL/transactions/indexes/codecs | Insufficient when production topology differs drastically |

A `Map<String, Order>` can fake simple `put/get` operations for testing business logic. Yet a `Map` cannot simulate Cassandra timestamp arbitration, Redis expiration, Mongo unique indexes, Neo4j Cypher `MERGE`, or network timeouts. As a fake grows into a "mini database," maintenance cost rises while accuracy remains unguaranteed.

### 3.2. Four Questions Before Creating a Mock

1. **Who owns this behavior?** If the app defines BSON→domain mapping, unit test it; if the server defines index uniqueness, use a real DB.
2. **Is the test configuring the exact answer it claims to prove?** If we stub `updateOne` to return `modifiedCount=1` and assert the service treats it as success, we prove only branch handling.
3. **Is the mock tightly coupled to internal APIs?** A `find→projection→sort→limit→iterator→hasNext→next` chain breaks easily on harmless refactors.
4. **Could a production bug happen even while this test is green?** If yes, add tests at the appropriate layer.

### 3.3. Rule to Avoid "Test Doubles That Know Too Much"

A test double for a business port should have a **small, understandable** contract:

~~~java
public interface OrderRepository {
    java.util.Optional<OrderSnapshot> findById(
            String tenantId, String orderId);
}
~~~

It does not need to fake `find()`, `filters`, `CodecRegistry`, or `MongoCursor`. Domain tests decide whether the port returns present, empty, or error per scenario. Adapter tests are where you prove how MongoDB produces those outcomes.

### 3.4. Signs of Over-Mocking

A 200-line adapter test just configuring `when(findIterable.projection(any())).thenReturn(findIterable)`, `when(sort(...)).thenReturn(...)`, `when(cursor.hasNext()).thenReturn(...)` signals the wrong test layer.

Problems:

- Mocks only a **call protocol**, not server query evaluation.
- Refactoring `first()` to `iterator()` breaks the test even when the API returns exact data.
- Easily misses timeout/network errors, missing fields, collations, and duplicate writes.
- Mocks can return outcomes **impossible on a real server**.
- Test results are mistaken for proof the adapter works on MongoDB/Redis/Neo4j.

You do not need to ban mocks entirely. Simply know **what a mock-based test actually proved**, and never use it in place of testing storage semantics.

## 4. Choosing the Right Test Seam: Abstract by Responsibility, Not by Method

### 4.1. Good Seam: Pure Transformation

~~~text
Raw Mongo Document
    -> OrderDocumentMapper
    -> Domain OrderSummary
~~~

The mapper is application-owned logic: field names, null behavior, decimal/date semantics, tenant/ID validation. Unit testing with real `Document` objects is fast and needs no server.

### 4.2. Good Seam: Policy with Explicit Input and Output Data

~~~text
Driver error category / write result
    -> ErrorClassifier
    -> DOMAIN outcome
~~~

For example, mapping `duplicate key` to `ALREADY_EXISTS` on create, or `matchedCount=0` to `VERSION_CONFLICT` on conditional update. Unit tests can feed typed results/exceptions into the classifier, while **integration tests** confirm the real server produces those results.

### 4.3. Dangerous Seam: An Overly Abstract "Generic Database"

An interface like this looks easy to mock:

~~~java
interface GenericNoSql {
    Object execute(String language, Object command);
    boolean transactionSupported();
    Object scanAll();
}
~~~

Yet MongoDB BSON filters, Redis commands, Cassandra CQL/partitions/CL, and Neo4j Cypher have vastly different semantics. Collapsing them into a generic API hides timeouts, transaction scopes, conditional writes, and pagination. **Ports should express business needs**, while concrete adapters own store-specific details.

### 4.4. Test Distribution Instead of 100% Unit Tests Everywhere

A minimal portfolio:

~~~mermaid
flowchart TD
    REQUIRE["OrderRepository contract"]
    UNIT["Unit: mappers / key codecs / policies"]
    SERVICE["Unit: OrderService using port stub"]
    DB["Integration: adapter + real DB"]
    FAULT["Fault: timeout/retry/concurrency"]
    E2E["E2E: representative business flow"]
    REQUIRE --> UNIT
    REQUIRE --> SERVICE
    REQUIRE --> DB
    REQUIRE --> FAULT
    REQUIRE --> E2E
~~~

Test count matters less than **failure-mode coverage**. Fast unit tests support daily refactoring; integration tests verify database semantics; fault tests protect recovery and isolation. All should run periodically in pipelines within reasonable time/cost budgets.

## 5. Building Test Cases from Contracts Rather Than Driver Calls

### 5.1. Repository Contract

Suppose the business needs:

~~~java
public record OrderSummary(
        String tenantId,
        String orderId,
        String status,
        long totalMinor
) {}

public interface OrderReadPort {
    java.util.Optional<OrderSummary> findSummary(
            String tenantId, String orderId);
}
~~~

Contract:

- `tenantId` comes from the authenticated context, never trusting client-supplied privileges.
- `findSummary` returns only entities belonging to that tenant.
- Missing documents return `Optional.empty()`.
- Missing required fields or wrong types must follow an **explicit policy**, never silently defaulting total amount to `0`.
- `totalMinor` is minor currency units, preserving integer precision.
- DB timeout/permission errors must propagate an accurate error category, **never turned into "not found."**

This contract serves as the **test specification** for any adapter implementing the port: MongoDB, a Cassandra projection, or a Redis read-through cache if semantics match. They need not share internal APIs.

### 5.2. Initial Behavior Matrix

| Input / condition | Required outcome | Test layer |
|---|---|---|
| Valid ID, row in right tenant | Accurate domain summary | Mapper unit + DB integration |
| Nonexistent row | Empty, no spurious error | DB integration |
| Row with same ID in another tenant | Never leak row | DB integration + security test |
| Large long `totalMinor` | No precision loss | Mapper unit + codec integration |
| Missing required `status` | Reject/diagnose per policy | Mapper unit, malformed fixture integration |
| Backend timeout | Error category, not empty | Fault test / adapter error-mapping unit |
| Retry after lost ACK | No duplicated side effects | Integration/fault test |
| Concurrent writes at same version | One winner or proper conflict | Multi-client integration |

**Never mock returning the expected summary and consider the tenant query tested.** Tests must seed a cross-tenant row **in the real database** and prove the filter via the real adapter.

## 6. Unit Testing Mappers with Real BSON Documents, Not Mocked Documents

### 6.1. A Mapper Intentionally Keeping a Strict Contract

Java 17 code, MongoDB Java Sync Driver. `OrderSummary` is the record defined earlier:

~~~java
import org.bson.Document;

public final class OrderDocumentMapper {
    public OrderSummary toSummary(Document document) {
        if (document == null) {
            throw new IllegalArgumentException("document required");
        }
        String tenantId = requiredString(document, "tenantId");
        String orderId = requiredString(document, "orderId");
        String status = requiredString(document, "status");

        Object rawTotal = document.get("totalMinor");
        if (!(rawTotal instanceof Long)
                && !(rawTotal instanceof Integer)) {
            throw new IllegalArgumentException(
                    "totalMinor must be an integer");
        }
        long total = ((Number) rawTotal).longValue();
        if (total < 0) {
            throw new IllegalArgumentException(
                    "totalMinor must not be negative");
        }
        return new OrderSummary(
                tenantId, orderId, status, total);
    }

    private static String requiredString(
            Document source, String key
    ) {
        Object value = source.get(key);
        if (!(value instanceof String text)
                || text.isBlank()) {
            throw new IllegalArgumentException(
                    "invalid required field: " + key);
        }
        return text;
    }
}
~~~

The mapper makes zero DB calls and involves no async, network, or driver cursors. Using a real `Document` tests how the mapper handles **BSON types decoded into Java values**; Mockito is unnecessary to fake `Map.get(...)`.

### 6.2. JUnit 5: Valid Data and Type Mismatches

~~~java
import org.bson.Document;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OrderDocumentMapperTest {
    private final OrderDocumentMapper mapper =
            new OrderDocumentMapper();

    @Test
    void mapsValidOrderAndPreservesLongPrecision() {
        Document source = new Document("tenantId", "t1")
                .append("orderId", "O-108")
                .append("status", "PAID")
                .append("totalMinor", 9_007_199_254_740_993L);

        OrderSummary actual = mapper.toSummary(source);

        assertEquals("t1", actual.tenantId());
        assertEquals("O-108", actual.orderId());
        assertEquals("PAID", actual.status());
        assertEquals(9_007_199_254_740_993L,
                actual.totalMinor());
    }

    @Test
    void rejectsMissingStatusInsteadOfFabricatingValue() {
        Document source = new Document("tenantId", "t1")
                .append("orderId", "O-108")
                .append("totalMinor", 123L);

        assertThrows(IllegalArgumentException.class,
                () -> mapper.toSummary(source));
    }

    @Test
    void rejectsDecimalOrFloatingMoneyUnexpectedly() {
        Document source = new Document("tenantId", "t1")
                .append("orderId", "O-108")
                .append("status", "PAID")
                .append("totalMinor", 123.45d);

        assertThrows(IllegalArgumentException.class,
                () -> mapper.toSummary(source));
    }
}
~~~

Key takeaway: **this test checks mapping policy**, not wire-layer MongoDB codecs, custom codec registries, field projections, or return types of a real query. Those belong in integration tests.

### 6.3. What Else to Unit Test in Mappers?

Add cases for `null`/missing, empty strings, Unicode IDs, numeric overflow, unknown enum values, timestamp timezones, `Decimal128`, and Mongo `ObjectId` if supported by the domain. Never use Mockito to mock BSON types; use **real library objects**. Whenever a mapper can be expressed as `input → output/error`, tests are fast and reliable.

## 7. Unit Testing Key Design, Filters, and Query Policies

### 7.1. Stable Keys Are Application Logic

If destination `_id` combines tenant and order, never blindly concatenate `tenant + "|" + order` because components may contain `|`. A simple encoding uses length prefixing:

~~~java
public final class OrderKeyCodec {
    public static String toMongoId(
            String tenantId, String orderId
    ) {
        if (tenantId == null || tenantId.isBlank()
                || orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                    "tenantId and orderId required");
        }
        return tenantId.length() + ":" + tenantId + ":"
                + orderId;
    }
}
~~~

In this format, the prefix records the number of UTF-16 code units in `tenantId`, followed by tenant and order; it is **an application format**, not automatically an interoperable codec shared with other services. For cross-service interoperability, specify normalization, encoding, and escaping explicitly. With large or Unicode inputs, test collision resistance and codec versioning rather than only one ASCII value.

### 7.2. Unit Testing the Key Codec

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderKeyCodecTest {
    @Test
    void tenantDelimitersDoNotCollide() {
        String first = OrderKeyCodec.toMongoId("t|1", "A");
        String second = OrderKeyCodec.toMongoId("t", "1|A");

        assertNotEquals(first, second);
    }

    @Test
    void rejectsBlankTenant() {
        assertThrows(IllegalArgumentException.class,
                () -> OrderKeyCodec.toMongoId(" ", "O-108"));
    }
}
~~~

This unit test hits **the right seam**. It needs no database. Yet if `_id` is stored in Mongo, integration tests must still confirm queries use the same codec, unique key, and tenant filter.

### 7.3. Should You Assert BSON Filter Structure?

A filter builder helper can be unit tested at the **BSON representation** level to catch missing tenant predicates:

~~~java
import static com.mongodb.client.model.Filters.*;
import org.bson.conversions.Bson;

public final class OrderMongoFilter {
    public static Bson byTenantAndId(
            String tenantId, String orderId
    ) {
        return and(
                eq("tenantId", tenantId),
                eq("_id", OrderKeyCodec.toMongoId(
                        tenantId, orderId)));
    }
}
~~~

You can compare field names/values by converting `Bson` to `BsonDocument` with the right codec registry. Yet `toBsonDocument` proves only that **the filter builder includes the expected predicates**, not that the server evaluates collations, indexes/filters, or plans correctly. To catch tenant leakage in a real datastore, write an integration test seeded with both tenants.

### 7.4. Do Not Assert Non-Contract Implementation Details

Tests like:

~~~text
verify(findIterable).projection(...);
verify(findIterable).sort(...);
verify(findIterable).limit(50);
verify(findIterable).batchSize(100);
~~~

have value when a limit/timeout policy is part of the contract and unobservable from output alone. Yet if the goal is "API returns at most 50 results from the right tenant," an integration test with 70 real documents is far more valuable because it proves the application **actually caps** the returned rows.

## 8. Complete MongoDB Adapter: Small Enough to Verify

### 8.1. Implementing an Explicit Port

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Projections;
import org.bson.Document;

import java.util.Optional;

public final class MongoOrderReadAdapter
        implements OrderReadPort {

    private final MongoCollection<Document> orders;
    private final OrderDocumentMapper mapper;

    public MongoOrderReadAdapter(
            MongoCollection<Document> orders,
            OrderDocumentMapper mapper
    ) {
        this.orders = orders;
        this.mapper = mapper;
    }

    @Override
    public Optional<OrderSummary> findSummary(
            String tenantId, String orderId
    ) {
        var filter = OrderMongoFilter.byTenantAndId(
                tenantId, orderId);
        Document found = orders
                .find(filter)
                .projection(Projections.include(
                        "tenantId",
                        "orderId",
                        "status",
                        "totalMinor"))
                .first();

        return Optional.ofNullable(found)
                .map(mapper::toSummary);
    }
}
~~~

Intentional design choices:

- Filter always includes tenant, not `_id` alone.
- `_id` is encoded with the shared key policy.
- Projection restricts fields; mapping validates required fields.
- `first()` returns null when missing → `Optional.empty()`.

**Never** catch every `RuntimeException` and return empty. Permission, network, codec, or server errors do not mean "order does not exist." Production adapters map error cases into domain exceptions at a designated layer; test that classification separately.

### 8.2. Unit Tests Should Not Mock an Entire Query Chain

With this implementation, building mocks like:

~~~java
// Illustrates an anti-pattern only, not a complete test.
when(collection.find(any())).thenReturn(findIterable);
when(findIterable.projection(any()))
        .thenReturn(findIterable);
when(findIterable.first()).thenReturn(
        new Document("status", "PAID") /* ... */);
~~~

never runs a Mongo query. It can hide a filter missing `tenantId`; `any()` accepts any filter whatsoever. Even asserting the output verifies only that the mapper processed an object **constructed by the test itself**.

**Solution:** unit test `OrderKeyCodec`, `OrderDocumentMapper`, and policies separately; use an integration test against real MongoDB to verify the full adapter and driver mapping. When `first()` is refactored to a properly managed cursor, the contract test stays unchanged.

### 8.3. Testing Domain Services Using Stub Ports Remains Valid

Example domain service deciding display status from the repository:

~~~java
import java.util.Optional;

public final class OrderLookupService {
    private final OrderReadPort repository;

    public OrderLookupService(OrderReadPort repository) {
        this.repository = repository;
    }

    public String displayStatus(
            String tenantId, String orderId
    ) {
        return repository.findSummary(tenantId, orderId)
                .map(OrderSummary::status)
                .orElse("NOT_FOUND");
    }
}
~~~

Unit test:

~~~java
import org.junit.jupiter.api.Test;
import java.util.Optional;
import static org.junit.jupiter.api.Assertions.*;

class OrderLookupServiceTest {
    @Test
    void showsStatusFromRepositoryContract() {
        OrderReadPort stub = (tenant, id) ->
                Optional.of(new OrderSummary(
                        tenant, id, "PAID", 2500L));

        OrderLookupService service =
                new OrderLookupService(stub);

        assertEquals("PAID",
                service.displayStatus("t1", "O-108"));
    }

    @Test
    void returnsNotFoundOnlyForEmptyResult() {
        OrderReadPort stub = (tenant, id) ->
                Optional.empty();
        assertEquals(
                "NOT_FOUND",
                new OrderLookupService(stub)
                        .displayStatus("t1", "missing"));
    }
}
~~~

These two tests prove the service uses the port according to contract. They **must not be named or reported** as "Mongo adapter tested." State accurately what each test proves to avoid false confidence.

## 9. MongoDB Integration Testing with Testcontainers

### 9.1. Why Real MongoDB?

Only a real server evaluates filters, picks indexes, enforces unique constraints, verifies transaction/write concerns, and returns driver results with authentic semantics. A Testcontainers MongoDB instance lets you run the adapter through the **real Mongo Java Driver** without requiring a long-lived shared DB.

Testcontainers generally needs a Docker-compatible runtime. Container tests skip or fail in environments lacking a compatible runtime, while unit tests still execute. In CI, pin images/dependencies to operational versions and manage image provenance.

### 9.2. JUnit 5 Testcontainers Example

This example assumes `OrderReadPort`, `OrderSummary`, `MongoOrderReadAdapter`, `OrderKeyCodec`, and the mapper from earlier sections exist in the test project.

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class MongoOrderReadAdapterIT {
    @Container
    static final MongoDBContainer mongo = new MongoDBContainer(
            DockerImageName.parse("mongo:7.0"));

    @Test
    void isolatesTenantsAndMapsActualMongoResults() {
        try (MongoClient client =
                     MongoClients.create(
                             mongo.getReplicaSetUrl())) {
            MongoCollection<Document> collection =
                    client.getDatabase("order_test")
                            .getCollection("orders");
            collection.deleteMany(new Document());

            collection.insertOne(order("t1", "O-108", "PAID"));
            collection.insertOne(order("t2", "O-108", "CANCELLED"));

            OrderReadPort repository =
                    new MongoOrderReadAdapter(
                            collection,
                            new OrderDocumentMapper());

            OrderSummary actual = repository
                    .findSummary("t1", "O-108")
                    .orElseThrow();

            assertEquals("t1", actual.tenantId());
            assertEquals("PAID", actual.status());
            assertEquals(255_000L, actual.totalMinor());
            assertTrue(repository
                    .findSummary("t3", "O-108").isEmpty());
        }
    }

    private static Document order(
            String tenant, String id, String status
    ) {
        return new Document(
                "_id", OrderKeyCodec.toMongoId(tenant, id))
                .append("tenantId", tenant)
                .append("orderId", id)
                .append("status", status)
                .append("totalMinor", 255_000L);
    }
}
~~~

This is an **integration pattern**; configure matching Testcontainers/JUnit dependency versions, a Docker runtime, and a valid MongoDB image. The fixture clears documents inside an **isolated test database**; never point `collection.deleteMany(new Document())` at a production URI. You can use a distinct database name per test to support parallel execution and prevent shared-state flakiness.

### 9.3. What Does This Test Prove?

It genuinely tests:

- Schema-compliant `_id` encoding and querying.
- Tenant predicate evaluated by MongoDB.
- Projection and Mongo driver deserializing fields to `Document`.
- Mapper producing the right domain DTO.
- Missing record returning empty.

It **does not yet test** replica set failover, index plans, production auth roles, large payloads, network timeouts, or consistency under differing read preferences. Those requirements need dedicated tests; never claim one happy-path Testcontainers test covers every production failure.

### 9.4. Choosing MongoDB Topology for the Feature Under Test

When testing transactions or change streams, deployment must be a **replica set or supported topology**. Testcontainers' `MongoDBContainer` typically starts a replica set serving a driver URI; verify setup details for your image/module version. If production runs a sharded cluster and logic relies on shard routing or retryable writes, a single-node test container is insufficient: add a staging/integration environment with representative topology.

Never try to simulate sharding with a Map or build a "replica set simulator" in unit tests. When behavior belongs to distributed servers, mocks lack matching consensus/failover semantics.

## 10. Testing Write Errors: Matched Count, Duplicate Key, and Optimistic Concurrency

### 10.1. `matchedCount=0` Is Not a Java Exception

A conditional update:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

public final class MongoOrderTransition {
    private final MongoCollection<Document> orders;

    public MongoOrderTransition(
            MongoCollection<Document> orders
    ) {
        this.orders = orders;
    }

    public boolean markPaidIfVersion(
            String tenantId,
            String orderId,
            long expectedVersion
    ) {
        UpdateResult result = orders.updateOne(
                Filters.and(
                        Filters.eq("_id",
                                OrderKeyCodec.toMongoId(
                                        tenantId, orderId)),
                        Filters.eq("tenantId", tenantId),
                        Filters.eq("status", "PENDING"),
                        Filters.eq("version", expectedVersion)),
                Updates.combine(
                        Updates.set("status", "PAID"),
                        Updates.set("version",
                                Math.addExact(expectedVersion, 1))));

        return result.getMatchedCount() == 1;
    }
}
~~~

If a write fails to match because of a stale version, MongoDB returns a valid `UpdateResult` with matched count 0 **without throwing an exception**. Unit tests can verify the policy "count 0 → conflict," yet an integration test must prove the filter and atomic update actually block stale writers.

### 10.2. Version Contention Integration Test

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.bson.Document;
import org.junit.jupiter.api.Test;

// Run inside a MongoDB container fixture:
@Test
void staleWriterCannotTransitionSameOrderTwice() {
    var collection = mongoClient
            .getDatabase("order_test")
            .getCollection("orders");
    collection.deleteMany(new Document());
    collection.insertOne(
            new Document("_id",
                    OrderKeyCodec.toMongoId("t1", "O-108"))
                    .append("tenantId", "t1")
                    .append("status", "PENDING")
                    .append("version", 8L));

    var repository = new MongoOrderTransition(collection);
    assertTrue(repository.markPaidIfVersion(
            "t1", "O-108", 8L));
    assertFalse(repository.markPaidIfVersion(
            "t1", "O-108", 8L));

    Document stored = collection.find(
            new Document("_id",
                    OrderKeyCodec.toMongoId("t1", "O-108")))
            .first();
    assertNotNull(stored);
    assertEquals(9L, stored.getLong("version"));
    assertEquals("PAID", stored.getString("status"));
}
~~~

This snippet sits inside a test class whose `mongoClient` is fixture-managed; **it is not a standalone file**. Two sequential calls prove stale versions are rejected, not true race contention across two threads. Add multi-client concurrency tests with barriers whenever multiple writers can contend.

### 10.3. Duplicate Keys Must Be Verified with a Real Index

Suppose the app uses a unique index `(tenantId, externalId)`. Unit testing a classifier on error code `11000` does not prove the index was actually created right. The integration fixture needs:

~~~javascript
db.customers.createIndex(
  {tenantId: 1, externalId: 1},
  {unique: true, name: "uk_tenant_external"}
);
~~~

Then actually insert two documents with the same business keys and confirm the server rejects the second; verify the same key pair in **another tenant** is still allowed per policy. Never merely assert `verify(indexCreator).createIndex(...)` and assume the index exists.

### 10.4. Transaction Rollbacks Need a Real Server

A mock throwing an exception on the second statement does not prove the first statement rolled back. Transaction tests must execute two mutations **inside a real transaction**, trigger an error on the second, abort/raise, and read back state to verify no partial commit occurred. MongoDB, Neo4j, and DynamoDB differ in transaction semantics and scope; Cassandra logged batches and Redis pipelines are **not** equivalent to ACID transactions. Never reuse one "all-or-nothing" fake test across every store.

## 11. Redis: Where Is a Fake Map Allowed, and Where Is Real Redis Needed?

### 11.1. A `Map` Cannot Redefine Redis

A fake may implement:

~~~java
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

public final class FakeOrderCache {
    private final Map<String, String> values =
            new ConcurrentHashMap<>();

    public void put(String key, String serialized) {
        values.put(key, serialized);
    }

    public Optional<String> get(String key) {
        return Optional.ofNullable(values.get(key));
    }

    public void invalidate(String key) {
        values.remove(key);
    }
}
~~~

This fake is useful when **a service needs cache hit/miss to test fallback paths**. However, it lacks TTL, expiration/eviction, Redis Cluster slots, Redis serialization protocols, network latency, connection failures, `WATCH/MULTI`, and Lua atomicity.

If you turn the fake into:

~~~text
Map + timestamp + scheduled expiry
    + transaction queue
    + cluster routing
    + Lua interpreter
    + Redis persistence/replication simulator
~~~

you are building an untrustworthy fake database. Instead, keep the fake small for service contracts and use **real Redis in integration tests** for behaviors executed by Redis.

### 11.2. Unit Testing Cache Keys, TTL Policies, and Codecs

Three application pieces can usually be unit tested independently:

- **Key builder:** tenant+business ID encoding, collision resistance, namespace and versioning.
- **TTL selection policy:** which data types get a 30-second TTL, which must not be cached.
- **Value codec:** domain object ⇄ bytes, schema version, null/missing, and Unicode.

A TTL policy can be a pure function, for example:

~~~java
import java.time.Duration;

public final class OrderCacheTtlPolicy {
    public Duration ttlFor(String status) {
        return switch (status) {
            case "PENDING" -> Duration.ofSeconds(10);
            case "PAID" -> Duration.ofMinutes(2);
            case "CANCELLED" -> Duration.ofSeconds(30);
            default -> throw new IllegalArgumentException(
                    "unsupported status");
        };
    }
}
~~~

Unit tests verify `PENDING` returns `10s`, `PAID` returns `2m`, and unknown statuses are rejected. **Do not** conclude real Redis keys expire per policy from that unit test alone: the adapter must also invoke `SET EX/PX` or the matching command properly.

### 11.3. Redis Integration Test with Testcontainers + Lettuce

Example using Testcontainers `GenericContainer`, Lettuce, and Awaitility. It runs against a **test-dedicated** Redis container, never a shared production cache.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.time.Duration;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class RedisExpirationIT {
    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>(
                    DockerImageName.parse("redis:7-alpine"))
                    .withExposedPorts(6379);

    @Test
    void valueExpiresOnTheRealServer() {
        String uri = "redis://" + redis.getHost() + ":"
                + redis.getMappedPort(6379);

        RedisClient client = RedisClient.create(uri);
        try {
            try (StatefulRedisConnection<String, String> connection =
                         client.connect()) {
                var commands = connection.sync();
                commands.setex("test:order:O-108", 2L, "PAID");

                assertEquals("PAID",
                        commands.get("test:order:O-108"));

                await().atMost(Duration.ofSeconds(8))
                        .untilAsserted(() ->
                                assertNull(commands.get(
                                        "test:order:O-108")));
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

The test uses an **eventual assertion** because OS scheduling and test load can shift exact millisecond observation. Never call `Thread.sleep(2000)` and demand exact timing on a 2-second TTL—that creates flaky tests. In parallel suites, use isolated key prefixes/generations and clean up per test ownership.

### 11.4. Command Semantics That Must Not Be Decided by a "Fake Map"

Cases requiring real Redis whenever correctness depends on them:

| Behavior | Why fakes usually get it wrong |
|---|---|
| `SET NX` with multiple clients racing for a lock | Server atomicity and concurrency |
| `EXPIRE`/`TTL` across writes/updates | Expiration timing and lifecycle |
| `INCR` on wrong-type value | Redis reply/type errors differ from Java parsing |
| `WATCH/MULTI/EXEC` conflicts | Transaction semantics, watched keys, concurrent writes |
| Multi-command pipelines | Per-reply errors; pipelines are not atomic |
| Lua scripts / Redis Functions | Atomic execution and Redis-specific constraints |
| Cluster `CROSSSLOT` | Hash-slot routing and multi-key restrictions |
| Client disconnect after `INCR` | Unknown outcome; retries may double-count |
| Eviction/persistence | `maxmemory`, replication, and AOF/RDB configuration |

Not every scenario must run on every pull request, yet invariants relying on the Redis server must be tested against real Redis with representative configuration.

### 11.5. Fake Time Differs from Redis Time

In domain unit tests, using `Clock.fixed(...)` to verify "token remains valid until 10:00" is great. Yet Java's `Clock.fixed` **does not control the Redis server clock**. Never write a test advancing a fake clock by 30 minutes and claim Redis TTL was tested. Use a real Redis container, short test-friendly TTLs, or test clock logic and Redis commands separately per layer without conflating conclusions.

## 12. Cassandra: Fake Collections Cannot Simulate Partitions, CL, and LWT

### 12.1. Challenges of the Wide-Column Model

A Cassandra adapter typically decides:

- **Partition keys** and clustering keys matching access patterns.
- Consistency levels for reads/writes and latency/availability trade-offs.
- Prepared statements and type codecs.
- `INSERT/UPDATE`, TTL/tombstone semantics, and timestamp reconciliation.
- Lightweight transactions (LWT) / conditional updates when compare-and-set is required.
- Paging state, query size, large partitions, and read-after-write expectations.

A fake `Map<PartitionKey,Row>` returning expected results can serve domain unit tests, yet cannot verify whether real CQL queries hit the right partition or how coordinators process `IF NOT EXISTS`.

### 12.2. What Application Logic Should Be Unit Tested?

Example key/bucket selection for telemetry:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

public final class TelemetryBucket {
    public static LocalDate dayBucket(Instant observedAt) {
        if (observedAt == null) {
            throw new IllegalArgumentException("time required");
        }
        return observedAt.atZone(
                ZoneOffset.UTC).toLocalDate();
    }
}
~~~

Unit test boundaries at `23:59:59Z` and `00:00:00Z` to prove the app picks **UTC day buckets** accurately. Still, integration tests must verify prepared CQL writes to and reads from the real partition without omitting tenant/device keys.

### 12.3. Testing CQL Against a Real Cassandra Server

Suppose the schema is:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry_by_device_day (
    tenant_id text,
    device_id text,
    day_bucket date,
    observed_at timestamp,
    event_id text,
    value double,
    PRIMARY KEY (
        (tenant_id, device_id, day_bucket),
        observed_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    observed_at DESC,
    event_id ASC
);
~~~

Minimum contract tests:

1. Write two events for the same device+day at different timestamps.
2. Query using the **full partition key** and a time range filter.
3. Verify descending clustering order enforced by Cassandra.
4. Write an event with a different `event_id` at the same timestamp, confirming no accidental overwrite.
5. Write on another day, verifying no leak into the old partition.
6. Read using timestamp/date codecs without timezone date shifts.

A mocked `ResultSet` can return two rows in order even when `PRIMARY KEY`/`CLUSTERING ORDER BY` is written wrong. Integration tests must execute the statement and read real rows.

### 12.4. Conditional Writes and LWT

Suppose a requirement is "record each event ID at most once." CQL `IF NOT EXISTS` uses Cassandra LWT conditional semantics, unlike unconditional upserts. Using the Java Driver:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class CassandraConditionalInsert {
    private final CqlSession session;
    private final PreparedStatement insertOnce;

    public CassandraConditionalInsert(CqlSession session) {
        this.session = session;
        this.insertOnce = session.prepare("""
            INSERT INTO telemetry_by_device_day
                (tenant_id, device_id, day_bucket,
                 observed_at, event_id, value)
            VALUES (?, ?, ?, ?, ?, ?)
            IF NOT EXISTS
            """);
    }

    public boolean insertIfAbsent(
            String tenant,
            String device,
            java.time.LocalDate day,
            java.time.Instant timestamp,
            String eventId,
            double value
    ) {
        var result = session.execute(insertOnce.bind(
                tenant, device, day,
                timestamp, eventId, value));
        return result.wasApplied();
    }
}
~~~

Real tests must write a row twice with the exact **full primary key**, asserting the first is applied, the second is not applied, and state did not mutate unintentionally. For concurrent writers, use two `CqlSession`s/tasks or an appropriate race setup. Never fake `wasApplied()` and claim LWT eliminates double inserts.

### 12.5. A Single Cassandra Container Does Not Simulate Distributed CL

A single-node Cassandra instance helps verify syntax, schemas, type codecs, and LWT at small scale, yet is **insufficient** to verify behavior when a replica is unavailable under `QUORUM`, network partitions, or cross-node repair/compaction. Those tests need multi-node topologies or staging fault tests with guardrails protecting production data.

| Goal | Suitable environment |
|---|---|
| Java ↔ CQL type mapping | Unit + single-node integration |
| Primary/clustering key queries | Real Cassandra integration |
| LWT conditional outcomes | Real Cassandra, concurrency tests |
| Driver paging state | Real Cassandra across multiple pages |
| CL `ONE`/`QUORUM` under node failure | Multi-node test cluster |
| Tombstone/TTL compaction impact | Suitable integration/staging |
| Large-partition throughput | Realistic performance test workload |

**Never conflate correctness with performance:** a query running fast on a container with a few hundred rows does not prove a 20-million-row partition meets production p99.

## 13. Neo4j: Cypher Query Semantics Must Run Against a Real Graph

### 13.1. Mocked Nodes/Paths Can Hide Query Bugs

A traversal query can fail due to:

- Wrong relationship direction, e.g., `(a)-[:OWNS]->(b)` vs. `(a)<-[:OWNS]-(b)`.
- Cross-tenant reads when node IDs overlap across tenants.
- `OPTIONAL MATCH` and null/missing properties mapped inaccurately.
- `MERGE` lacking uniqueness constraints or racing across concurrent clients.
- Traversals with cycles or high-degree nodes generating duplicates or path explosions.
- Retried transaction callbacks firing duplicate side effects.

A mocked `Record`/`Node` returning test-supplied data cannot prove real Cypher matches the right edge direction or avoids duplicates.

### 13.2. Minimal Query Tests

~~~cypher
CREATE (c:Customer {tenantId: 't1', id: 'C-1'})
CREATE (o:Order {tenantId: 't1', id: 'O-1'})
CREATE (c)-[:PLACED]->(o);

MATCH (c:Customer {tenantId: 't1', id: 'C-1'})
      -[:PLACED]->(o:Order)
WHERE o.tenantId = 't1'
RETURN o.id AS orderId;
~~~

An integration test must verify:

- Matching relationship in the right direction.
- Reversed relationship **does not** match when direction matters.
- Similar nodes in another tenant never leak.
- Nodes/relationships missing properties follow the contract.
- Paths with cycles, parallel edges, and supernodes behave per query semantics.

### 13.3. JUnit with Neo4j Driver (Logic Excerpt)

The snippet below assumes a **Neo4j test instance** and `Driver` initialized by a fixture/Testcontainers:

~~~java
import org.neo4j.driver.Driver;
import org.junit.jupiter.api.Test;
import java.util.Map;
import static org.junit.jupiter.api.Assertions.*;

class Neo4jGraphAdapterIT {
    private Driver driver; // Initialized by fixture before test.

    @Test
    void relationDirectionAndTenantAreEnforced() {
        try (var session = driver.session()) {
            session.executeWrite(tx -> {
                tx.run("""
                    CREATE (c:Customer {
                      tenantId:'t1', id:'C-1'
                    })
                    CREATE (o:Order {
                      tenantId:'t1', id:'O-1'
                    })
                    CREATE (c)-[:PLACED]->(o)
                    """).consume();
                return null;
            });

            long count = session.executeRead(tx ->
                    tx.run("""
                        MATCH (c:Customer {
                          tenantId:$tenant, id:$customer
                        })-[:PLACED]->(o:Order)
                        WHERE o.tenantId = $tenant
                        RETURN count(o) AS n
                        """,
                        Map.of(
                                "tenant", "t1",
                                "customer", "C-1"))
                            .single()
                            .get("n")
                            .asLong());
            assertEquals(1L, count);
        }
    }
}
~~~

**This is a snippet of an integration-test class**, not runnable standalone until `driver` is initialized; the fixture must provision a clean DB/container and close `Driver`. Parallel tests need isolated databases, labels, or IDs. Never run Cypher `CREATE` with duplicate IDs in an unreset shared graph and blame failures on flaky networking.

### 13.4. Testing Transaction Rollback via Observable State

~~~text
Begin transaction:
    CREATE node A
    CREATE relationship A -> B
    Inject exception before commit
Abort transaction

Verify using separate session:
    A does not exist
    relationship does not exist
~~~

An application throwing after the first statement does not prove the server rolled back when using a mocked `Transaction`. Run a real Neo4j transaction covering both mutations in scope; note that `CALL ... IN TRANSACTIONS` across chunks has **different** rollback semantics than a single transaction.

### 13.5. Ordering and Transaction Callbacks

`UNWIND` does not guarantee row order; managed transaction callbacks can retry on transient errors. Never let mocks assume "rows always run in input order" or "callbacks run only once." Enforce idempotency/constraints on the server and assert final state. Never invoke email/HTTP side effects directly inside a retriable callback.

## 14. Testing Error Classification Without Requiring a DB for Every Branch

### 14.1. Extracting Error Handling into Explicit Data-Driven Policy

For example, normalizing a driver outcome into:

~~~java
public enum StorageOutcome {
    APPLIED,
    CONFLICT,
    RETRYABLE,
    PERMANENT_FAILURE,
    UNKNOWN_OUTCOME
}

public record WriteEvidence(
        boolean acknowledged,
        long matchedCount,
        boolean temporaryError,
        boolean integrityViolation,
        boolean responseMissing
) {}

public final class WriteOutcomePolicy {
    public StorageOutcome classify(WriteEvidence e) {
        if (e.responseMissing()) {
            return StorageOutcome.UNKNOWN_OUTCOME;
        }
        if (e.integrityViolation()) {
            return StorageOutcome.CONFLICT;
        }
        if (e.temporaryError()) {
            return StorageOutcome.RETRYABLE;
        }
        if (!e.acknowledged()) {
            return StorageOutcome.UNKNOWN_OUTCOME;
        }
        return e.matchedCount() == 1
                ? StorageOutcome.APPLIED
                : StorageOutcome.CONFLICT;
    }
}
~~~

This is an **illustrative policy specific to a conditional update expecting exactly one matched document**. It is **unsuitable** for inserts, deletes, unacknowledged writes, partial-result bulk writes, or updates where `matchedCount=0` is a valid no-op. Unit testing the policy is straightforward; the real adapter must build `WriteEvidence` according to **driver-specific semantics** without flattening every exception into a boolean.

### 14.2. Unit Testing the Policy

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class WriteOutcomePolicyTest {
    private final WriteOutcomePolicy policy =
            new WriteOutcomePolicy();

    @Test
    void ambiguousTimeoutIsNotCertainFailure() {
        WriteEvidence evidence = new WriteEvidence(
                false, 0, true, false, true);
        assertEquals(
                StorageOutcome.UNKNOWN_OUTCOME,
                policy.classify(evidence));
    }

    @Test
    void missingVersionMatchIsConflict() {
        WriteEvidence evidence = new WriteEvidence(
                true, 0, false, false, false);
        assertEquals(
                StorageOutcome.CONFLICT,
                policy.classify(evidence));
    }

    @Test
    void acknowledgedMatchSucceeds() {
        WriteEvidence evidence = new WriteEvidence(
                true, 1, false, false, false);
        assertEquals(
                StorageOutcome.APPLIED,
                policy.classify(evidence));
    }
}
~~~

Valid conclusion: **the policy classifies inputs as intended**. Not yet proven: that MongoDB error codes, Cassandra read timeouts, or Redis command errors map accurately into `WriteEvidence`. That is a separate contract/integration task.

### 14.3. Never Simulate Errors the Database Cannot Throw

A mock configured to throw an arbitrary `RuntimeException` anywhere can create scenarios **unrepresentative** of the server. For real driver exceptions, distinguish:

- Request never sent; deadline expired before acquiring a connection.
- Server applied the write, yet acknowledgement was lost.
- Unique constraint / LWT conflict with a deterministic outcome.
- Transient throttling/failover safe to retry when idempotent.
- Serialization error raised before transmission.

Unit tests force code down specific branches, while integration/fault tests prove those branches wire up to real failures. Record both the scenario and **observable error evidence**.

## 15. Using Fault Injection at the Right Boundaries

### 15.1. Faults You Can Intentionally Trigger in Unit Tests

- Advance `Clock` to test TTL **policies** or retry deadlines.
- Stub ports returning empty/error to test domain fallbacks.
- Fake transport with a **small contract** throwing typed timeouts to test retry decisions.
- Feed malformed `Document`s, null fields, or unknown enums to mappers.
- Trigger cancellation tokens to verify shutdown logic.

Never claim these tests verify TCP disconnects, replica failovers, Kafka rebalances, or real transaction recovery.

### 15.2. Failures Requiring Test Infrastructure

| Failure | Evidence-backed testing approach |
|---|---|
| Socket drop before server processes | Observable network proxy / fault injection |
| Lost ACK after successful write | Proxy / server instrumentation and readback |
| MongoDB primary failover | Replica set test topology |
| Redis key expiry/eviction | Real Redis with matching configuration |
| Cassandra node unavailable | Multi-node cluster consistency tests |
| Neo4j transaction rollback | Real Neo4j transaction |
| Retries / partial bulk | DB server + real records/errors |
| Expired CDC token | Source/connector integration recovery test |
| Permission denied | Real DB users/roles/ACLs |
| Deserialization across protocol versions | Driver + server compatibility per release matrix |

Specifically, an **unknown outcome** after a timeout must never be assumed unapplied. When a write could have committed, retrying `$inc` or `INCR` without an event ID guard duplicates effects.

### 15.3. One Failure Requiring Both Unit and Integration Tests

Scenario: request attempts to update Order `version=8` when source already holds `version=9`.

- **Unit:** policy classifies `matchedCount=0` as `CONFLICT`; service returns contract error instead of retrying infinitely.
- **Integration:** filter and compare-and-update execute atomically; a stale writer genuinely leaves state untouched.
- **Fault:** when ACK is lost, the system avoids blindly retrying version-bumping writes and reconciles via stable ID/revision.

Layering keeps suites fast and logic diagnosable without **skipping where the DB actually executes**.

## 16. Contract Tests: One Contract, Multiple Implementations

### 16.1. Why Do We Need a Contract Suite?

Suppose `OrderReadPort` has two adapters: MongoDB for authoritative reads and Redis for cache-backed reads. Both must uphold:

~~~text
findSummary(tenantId, orderId):
  present if entity belongs to tenant with valid data;
  empty if absent;
  never leaks another tenant;
  never turns connection failures into not-found;
  preserves data types and totalMinor precision.
~~~

A contract suite prevents implementations from silently drifting from the port's semantics. However, running the same test against a fake Map and a Mongo adapter does not turn the fake into a **source of truth for Mongo behavior**. At least one implementation in the contract suite must run **against a real backend**.

### 16.2. Test Abstraction with Fixture Lifecycle

~~~java
import org.junit.jupiter.api.Test;
import java.util.Optional;
import static org.junit.jupiter.api.Assertions.*;

abstract class OrderReadContract {
    abstract OrderReadPort repository();
    abstract void seedOrder(OrderSummary summary);
    abstract void resetFixture();

    @Test
    void returnsOnlyOwnTenant() {
        resetFixture();
        seedOrder(new OrderSummary(
                "t1", "O-1", "PAID", 10_000L));
        seedOrder(new OrderSummary(
                "t2", "O-1", "CANCELLED", 10_000L));

        Optional<OrderSummary> found =
                repository().findSummary("t1", "O-1");

        assertTrue(found.isPresent());
        assertEquals("t1", found.orElseThrow().tenantId());
        assertEquals("PAID", found.orElseThrow().status());
        assertTrue(repository()
                .findSummary("t3", "O-1").isEmpty());
    }
}
~~~

A `MongoOrderReadContractIT extends OrderReadContract` creates a MongoDB fixture, seeds real documents, and supplies the real adapter. An `InMemoryOrderReadContractTest` can test the port fake supporting domain tests, yet **cannot replace** Mongo integration tests.

Lifecycle note: calling `resetFixture()` inside `@Test` simplifies the example. In real integration suites, use `@BeforeEach` or isolated databases per test so parallel runs never trample each other's fixtures.

### 16.3. Must Every Test Run on Every Implementation?

Share only behaviors **belonging to the common contract**. For example, MongoDB supports schema-based conditional document updates; Redis caches have TTL; Cassandra has consistency levels; Neo4j has graph traversals. Do not force `OrderReadPort` to pretend it has Mongo transactions, Redis `EXPIRE`, or Neo4j `MATCH` just to share a generic suite.

| Belongs to shared port | Test per specific adapter/store |
|---|---|
| Tenant isolation | Mongo unique indexes / collation |
| Missing → empty | Redis TTL/eviction |
| Field/type mapping | Cassandra partition keys, CL, LWT |
| Errors not swallowed | Neo4j path semantics / transactions |
| Stable business IDs | Search NRT refresh / external versions |

Keep ports small enough for clear contracts, and test vendor-specific behavior at each adapter. Never delete a store-specific behavior from the test suite simply because the shared port cannot express it.

## 17. Testing State Instead of Verifying Interactions Alone

### 17.1. Contrasting Two Testing Styles

**Interaction-only:**

~~~java
verify(repository).save(any());
verify(cache).evict("order:O-108");
~~~

This helps verify domain orchestration, yet leaves unknown whether the entity persisted with the right tenant, version, transaction, or cache key.

**State-based adapter integration:**

~~~text
Given:
  Source order version=12, status=PENDING.

When:
  Adapter transitionIfVersion(12, PAID).

Then:
  Readback version=13, status=PAID.
  Transition with version=12 again is conflict.
  No row for another tenant is modified.
~~~

State-based tests prove observable outcomes. Still, observe at the right consistency/read concern; reading from a stale secondary does not prove a write failed.

### 17.2. When Is Verifying Interactions Still Appropriate?

Some requirements **belong to adapter APIs and are hard to observe via state alone**:

- Deadlines/timeouts must be passed down to the driver.
- Retry policies must not exceed max attempts.
- Metrics must record exact outcome codes without leaking PII.
- Circuit breakers must avoid opening connections while `OPEN`.
- Cancellation must close cursors/sessions.

Here you can mock a **small transport seam** or use a fake clock to verify branch logic. You do not need to mock the whole server just to verify `maxAttempts=3`; conversely, never treat `verify(transport).send(...)` as proof of durable writes.

### 17.3. Testing Resource Cleanup

When an adapter allocates cursors/transactions/sessions, tests should prove resources close across all paths:

~~~text
success path
first page empty
mapper throws
driver throws timeout
client cancellation
early return / page limit reached
~~~

Unit tests can use mocked `AutoCloseable`/custom cursor wrappers with a `closed` flag to verify `try-with-resources`. Integration tests should verify driver sessions/connections do not leak under stress, because calling `close()` on a mock **does not guarantee real pools or native resources are reclaimed** if the wrapper mismanages ownership.

### 17.4. Do Not Pin Exact DB Call Counts Rigidly

Suppose an adapter replaces `findOne` with `find(...).first()` or adds an index hint during tuning while business output and consistency stay identical. If 30 tests break because `verify(collection).find(...)` changed invocation patterns, the suite is guarding implementation details instead of contracts. Assert call counts only when **explicitly mandated**, such as preventing N+1 queries or enforcing a measured `max 2 requests` budget.

## 18. Testing Invariants Under Concurrency

### 18.1. A Sequential Unit Test Does Not Prove Atomic Races

Code like:

~~~text
read version 8
if equal:
    update to version 9
~~~

works fine in a single-threaded unit test, yet two concurrent workers both read version 8 and both update. If an adapter does **read-then-write** without a server-side conditional update, lost updates happen.

### 18.2. Scenarios Needing Real Contention

~~~mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant DB as NoSQL database
    A->>DB: Conditional update version=8
    B->>DB: Conditional update version=8
    DB-->>A: MATCHED=1
    DB-->>B: MATCHED=0
    Note over A,DB: Only one transition accepted
~~~

Which writer wins or loses **can swap**, yet the invariant is **exactly one writer wins**—not that A always wins because Thread A started first.

### 18.3. Concurrency Tests Should Avoid Fake Scheduling

In integration tests, use a barrier/latch so two tasks start closely together, then assert:

~~~text
successCount == 1
conflictCount == 1
finalRevision == 9
finalStatus is one of the two valid transitions
~~~

Run multiple iterations against a suitable test DB, without relying on `Thread.sleep(1)` to force a stable race. For rare hard-to-hit races, use fault hooks, failpoints, or controlled proxies in test environments. Always **test invariants**, never asserting one specific interleaving.

### 18.4. Cache Stampedes and Compare-and-Set

Concurrent Redis cache misses can send 100 requests straight to MongoDB, even though every fake-cache unit test passed. Integration/load tests should measure source query counts, cache-fill coordination, and TTL/locking. If using Redis `SET NX EX` as a lock, verify real atomicity/expiration and behavior when a lock holder dies—never just mock a boolean `acquired=true`.

### 18.5. Cassandra and Neo4j Races Differ from MongoDB

- Cassandra `IF NOT EXISTS` uses LWT with consistency/latency costs; test concurrent writes against the server.
- Neo4j `MERGE` may require uniqueness constraints to preserve invariants under concurrent transactions, not just unit mocks.
- Redis increments/sets offer atomic command semantics within scope, yet event replay differs from single-command atomicity.
- MongoDB updates with version predicates are atomic per document, yet do not protect invariants **across two documents** without a transaction.

Concurrency tests must therefore target **the store's real atomicity boundary**. No single "generic NoSQL concurrent fake" fits them all.

## 19. Testing Retries, Timeouts, and Unknown Outcomes

### 19.1. A Single Exception Does Not Determine DB State

Suppose Java sends `INCR counter` or an Order update, the server applies it, and the TCP connection drops before the client receives the ACK:

~~~text
Java client -----> DB: update
DB commits
DB --X----------> client: ACK lost
Java sees timeout
~~~

If a mocked driver throws `TimeoutException` and the test asserts "retry succeeds," the test can overlook **the effect already applied on the first attempt**. Operations like `SET key = same value` may be idempotent under certain conditions; `INCR` and unkeyed appends are not.

### 19.2. Classifying Outcomes for Proper Testing

| Outcome | Signal | Handling |
|---|---|---|
| `CONFIRMED_APPLIED` | Contract-compliant acknowledgement | Checkpoint/complete |
| `CONFIRMED_NOOP` | Stale/duplicate/condition failed with reason | Business outcome or safe ignore |
| `RETRYABLE` | Classified throttle/transient error | Backoff and retry if idempotent |
| `PERMANENT_FAILURE` | Schema/permission/invalid input | Quarantine/fix input |
| `UNKNOWN` | ACK lost; server may have written | Reconcile by business key, revision, or ledger |
| `NOT_ATTEMPTED` | Ordered bulk stopped before item | Retry once dependency allows |

Never use a mock `save() -> false` that collapses every failure mode into "failed."

### 19.3. Unit Testing Retry Policies

Contract:

~~~text
maxAttempts = 4
maxElapsed = 5 seconds
retry only: retryable and idempotent/guarded requests
backoff: bounded exponential + jitter
interrupt/cancel: stop without swallowing signal
~~~

Unit tests use a fake clock/scheduler and typed failure outcomes to verify attempt counts, delays, and cancellation **without sleeping in real time**. No network traffic is needed in every test. An additional integration/fault test must exercise disconnect/resume with the real driver to confirm compatibility with real behavior.

### 19.4. Bounded Retries Do Not Equal "Exactly Once"

Even driver-supported retryable writes have specific scope and idempotency boundaries. Never assume every `bulkWrite`, Redis `INCR`, or Cassandra counter update gives end-to-end exactly-once. Whenever a critical side effect needs replay detection, design a stable operation ID/ledger and test all of these:

~~~text
write succeeds, checkpoint fails -> replay
write request timeout, DB may have applied
duplicate key with same payload
duplicate key with different payload
old revision arrives after new revision
permanent error between valid batch items
~~~

### 19.5. Do Not Always Have Retries Turn Green

A fake transport can always return `RETRYABLE` three times then `SUCCESS` so the test goes green, whereas production may suffer a multi-hour outage. Tests must include **deadline exceeded**, circuit breaker open, rate limiting, DLQ, and alerting cases. What needs proof is that the system **stops safely, avoids overload, and provides reconciliation**, not that every call eventually gets a mocked success.

## 20. Unit Testing Transaction Orchestration Differs from Testing Transaction Semantics

### 20.1. Valid Orchestration Tests

A domain service:

~~~text
check precondition
reserve inventory
create outbox entry
report success or conflict
~~~

You can unit test sequencing with fake ports to verify the service does not emit an outbox event when validation fails. That is service policy. Yet if the adapter opens a MongoDB or Neo4j transaction to commit two changes together, **all-or-nothing** behavior must be tested against a real DB.

### 20.2. Transaction Tests Matched to Each Store's Capabilities

| Store | Critical test | Must not infer from mocks |
|---|---|---|
| MongoDB | Multi-document transaction abort/commit, version conflict | Rollback when mock throws on command 2 |
| Redis | `MULTI/EXEC`, `WATCH`, and runtime command errors | Redis rolls back like SQL |
| Cassandra | Logged/unlogged batches, LWT, timestamps, CL | CQL `BATCH` has cluster-wide ACID isolation |
| Neo4j | Managed transaction rollback/retries, uniqueness | Cypher `MERGE` is always unique concurrently without constraints |
| DynamoDB (if used) | `ConditionExpression`, `TransactWriteItems` | `BatchWriteItem` is an atomic transaction |

Adapter unit tests can verify "when a transaction opens, code triggers rollback on policy error" if that is application logic. Yet how commit/abort actually behaves on the server requires matching integration tests.

### 20.3. Side Effects Outside the Transaction

A managed transaction callback may be rerun by the driver on transient errors. If the callback sends an email or makes an HTTP call, DB rollback **does not roll back external side effects**. Unit tests can mock a mailer to prove the service writes an outbox entry instead of sending inside the callback; integration tests must prove the outbox record exists or is absent matching commit/abort.

### 20.4. Testing Migration Compatibility

When adding a unique index or changing a schema/driver, regression suites must build **the new schema via real migrations** in the test fixture, not just use new Java classes. Embedded fakes that skip migrations can stay green while production lacks indexes or fails type conversions. Test migrations against legacy-versioned data with real typed records whenever backward compatibility is required.

## 21. Organizing Test Data to Catch Bugs Rather Than Rubber-Stamp Code

### 21.1. Fixtures Should Include "Troublesome" Records

A good fixture does not contain only `Order O-108, status PAID`. Include:

~~~text
tenant t1: order O-108, PAID, version 9
tenant t2: order O-108, CANCELLED, version 13
tenant t1: order O-109, missing optional note
tenant t1: order O-110, status not recognized
tenant t1: large totalMinor > 2^53
tenant t1: old schema revision missing new field
tenant t1: malformed field type (for mapper/error test)
~~~

Each case targets a bug class: tenant leakage, key collisions, missing fields, numeric precision, backward compatibility. If every fixture uses one tenant and one ID, tests can barely prove filtering works.

### 21.2. Seed via Real Drivers, Not via the Adapter Under Test

When testing `MongoOrderReadAdapter`, seed MongoDB via test fixtures/direct driver APIs; never seed through `MongoOrderReadAdapter` or a sibling write adapter and read back through the same key encoding, because shared encoding bugs in write and read can mask each other. When testing a write adapter, verify via an **independent read path** or direct DB query.

### 21.3. Isolate Tests by ID, Database, or Container

Prefer:

- Dedicated database/key namespace/collection per test or guaranteed resets.
- Zero reliance on test execution order.
- Never use production credentials; test DBs need controlled roles/permissions.
- Never share global mutable test data in parallel runs.
- Never wipe "all collections" unless the database is exclusively owned by that test.
- Clean up even on failure; container lifecycles managed by the runtime.

Do not spin up a single shared container and crank up parallelism unchecked; that breeds races and flaky tests. Giving each class its own DB lets you reuse container processes to save time while preserving isolation.

### 21.4. Test Data Realism

Tiny uniform datasets do not represent:

- MongoDB documents with huge arrays/fields or BSON size limits.
- Redis hot keys, TTL distributions, and pipeline queues.
- Cassandra huge partitions/tombstones.
- Neo4j supernodes, cycles, and multi-hop fan-outs.
- CDC backlogs, replays, and duplicates.

Keep **small deterministic cases** for correctness suites; add large/realistic distributions for performance/capacity suites. Do not force every CI run to seed 100 million rows.

## 22. Testing Eventual Consistency Without Fabricating Results

### 22.1. Consistency Is a System Property, Not a Method Return

Suppose writing an Order to MongoDB updates Search/Redis via CDC:

~~~text
t0 MongoDB commits Order rev 42
t1 Outbox consumer receives event
t2 Search index acknowledges write
t3 Search refresh makes result visible
~~~

A service unit test can stub `OrderReadPort` returning rev 42. Yet that **does not prove** CDC didn't drop events, Search sees rev 42 within freshness SLO, or Redis caches invalidated properly.

An integration test must produce real events, observe the target, enforce a deadline, and compare revisions/visibility per contract.

### 22.2. Await Assertions with Deadlines, Not Fixed Sleeps

For eventual consistency:

~~~java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;

// Integration test snippet: searchRead and sourceWrite
// are real adapters configured by the fixture.
sourceWrite.save(orderWithRevision42);

await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        var current = searchRead.findById("t1", "O-108");
        assertTrue(current.isPresent());
        assertEquals(42L,
                current.orElseThrow().sourceRevision());
    });
~~~

This is a **snippet inside a test fixture**, not a standalone class. `Awaitility` waits until the assertion holds or the deadline expires, avoiding arbitrary fixed timing and scheduler flakiness. Yet an arbitrary 20-second deadline **is not itself a freshness SLO**; measure from source commit to target visibility, record latency distributions, and check against business thresholds.

### 22.3. Negative Assertions Require Care

When testing `DELETE`:

~~~text
Source DELETE O-108
Immediately query search -> not found
~~~

an immediate "not found" could occur because the search index never held the document or the test queried the wrong key, rather than proving the delete event applied. Instead:

1. Seed the document into the target and **confirm the target sees it**.
2. Execute `DELETE` through the source path.
3. Await until the **target is no longer active** or the newer tombstone revision applies.
4. Inspect source/target event checkpoints where needed.
5. Replay an old `UPSERT` (if the protocol allows) to ensure no resurrection.

Checking both initial and final states prevents tests from "passing because data never existed."

### 22.4. Eventual Consistency Does Not Mean Infinite Patience

If a test polls for 5 minutes and eventually passes while the SLO is p99 ≤ 10 seconds, passing the functional test does not mean meeting the SLA. Use:

- Functional tests with reasonable timeouts to catch mapping/dropped-event bugs.
- Dedicated performance/freshness tests measuring p95/p99 and exceedance rates.
- Production monitoring for consumer lag, applied checkpoints, and DLQ errors.

Never just bump test timeouts to mask a slow pipeline.

## 23. Testcontainers, API Emulators, and Production Topologies

### 23.1. Choosing the Right Fidelity

| Environment | Strengths | Does not prove |
|---|---|---|
| Pure unit/mock/fake | Very fast, isolates policy | DB server semantics |
| Embedded/in-memory alternative | Fast, easy state setup | Usually differs from real engine |
| Single-node Testcontainers | Queries, codecs, indexes, basic transactions | Failover/replication and large-scale perf |
| Multi-node test cluster | CL, elections, replication, failover | Full production traffic/latency |
| Production-like staging | Better integration and security/capacity parity | Cannot guarantee every rare failure |
| Production canary/monitoring | Limited real-world evidence | Never run destructive fault tests |

"Using a container" does not automatically mean "real integration test." If the container runs an emulator instead of the genuine server binary, document compatibility gaps. If the driver is newer than the server image, verify the supported-version matrix.

### 23.2. Pin Images and Dependencies

For reproducible tests:

- Pin dependency versions consistently with the project build.
- Pin DB image tags/digests; avoid `latest` silently changing servers between CI runs.
- Pick images matching architecture (x86/ARM), Linux constraints, and licensing.
- Never embed real database credentials/secrets in tests.
- In CI lacking a Docker-compatible runtime, mark integration tests **skipped by environment** transparently rather than reporting "PASS" without running them.

Name classes clearly: `OrderReadMapperTest` (unit), `MongoOrderReadAdapterIT` (integration), `OrderCDCFailureIT` (fault). Suffixes like `IT` are not strictly mandatory, provided pipelines execute the right groups.

### 23.3. Check Readiness Instead of "Port Open"

A DB process binding a port may not yet have:

- Completed MongoDB replica set initiation.
- Created the Cassandra keyspace and reached schema agreement.
- Initialized Neo4j auth/roles/constraints.
- Loaded Redis scripts/config.

Testcontainers provides dedicated wait strategies and modules; use proper readiness checks and justified timeouts. Never use `Thread.sleep(30000)` as the sole wait strategy; it is both slow and still prone to flaking.

### 23.4. Test Provisioning Must Be Independent of the Target Adapter

For example, if testing a Mongo read adapter, seed fixtures via direct `insertOne` and read through the adapter. If testing a write adapter, verify via an independent query/driver so implementation and test do not share the same bug.

For Cassandra, create test schemas using approved migration/schema scripts; if production uses different compaction, TTL, or CL, run at least one staging pass. For Neo4j, mirror deployment constraints/indexes; missing constraints in tests can hide data races.

### 23.5. Things Never to Do Against Production

Never point JUnit `deleteMany({})`, `FLUSHDB`, `DROP KEYSPACE`, Cypher `MATCH(n) DETACH DELETE n`, or node kills at production connection strings. In shared staging environments, use an **explicit test namespace/database/tenant with scoped cleanup**. Destructive fault injection belongs strictly in isolated infrastructure.

## 24. CI Strategy: Fast Feedback Without Semantic Blind Spots

### 24.1. Three Testing Tracks

~~~mermaid
flowchart TD
    CODE["PR / Commit"]
    U["Fast unit tests\nmappers, policies, domain"]
    I["Adapter integration\nreal DB / Testcontainers"]
    F["Fault + compatibility\nmulti-node, CDC, overload"]
    G["Release candidate\nreconcile and gate"]
    CODE --> U --> I --> F --> G
~~~

A practical setup:

| Tier | When it runs | Contents |
|---|---|---|
| Fast unit | Every change/PR | Pure policies, mappers, key codecs, domain ports |
| Adapter integration | Every PR or merge per budget | Real Mongo/Redis/Cassandra/Neo4j semantics |
| Compatibility | Driver/server upgrades or nightly | Version matrices, schema evolution, permissions |
| Fault/recovery | Nightly / pre-release | Lost ACKs, failover, replay/TTL, transaction rollbacks |
| Performance/load | Pre-release or on-demand | p95/p99, resources, large records, concurrent writers |

This is an organizational example, not a mandate that every project maintain 5 separate pipelines. The minimum bar is **never dropping adapter integration tests completely** just because Docker startup takes a few seconds.

### 24.2. Reducing Integration Test Cost

- Reuse containers within a test class/suite while **isolating data**.
- Use small deterministic fixtures; do not load millions of rows into correctness tests.
- Run independent store suites in parallel when CI has sufficient CPU/RAM without oversubscribing.
- Split tests by adapter to run targeted subsets on changes alongside scheduled full runs.
- Cache test server images where policy permits.
- Never start a brand-new container for **every single assertion**.
- Avoid resetting an entire cluster when resetting a test namespace suffices.

Runtime optimization must preserve repeatability; shared dirty state makes CI look faster on paper while breeding flaky failures.

### 24.3. Do Not "Fix" Flaky Tests with Infinite Retries

Random integration test failures often stem from:

- Hardcoded ports colliding.
- Shared collections/data with parallel writers.
- Testing TTL/eventual outcomes with fixed sleeps.
- Not waiting for DB readiness or schema agreement.
- Tests depending on prior tests' outputs.
- Unclosed clients/sessions/connections.
- Starved CI runners with timeouts lacking headroom.

Never slap `@RepeatedTest(10)` or pipeline retries onto failing tests to mask bugs without investigating. Test harnesses may retry bounded **infrastructure provisioning failures** per policy, yet behavioral failures must be recorded and fixed.

### 24.4. Mutation Testing and Test Value

If removing the tenant predicate in `OrderMongoFilter` still leaves integration tests green, the suite has a hole. A "mutation" like deleting `Filters.eq("tenantId", ...)` should break the tenant-isolation test. Similarly:

~~~text
Change <= to < on version compare
Swap relationship direction in Cypher
Remove Redis TTL call
Drop CQL partition key predicate
Map timeout to Optional.empty()
Allow unknown outcome to retry INCR twice
~~~

A strong suite catches mutations that **break the contract**. Do not chase line coverage alone; tests earn their keep when breaking a critical invariant makes them fail.

## 25. Data Security in Adapter Tests

### 25.1. Tenant Isolation Must Be Tested From the DB Up

Seed data:

~~~text
Tenant t1, order O-108, amount 1,000
Tenant t2, order O-108, amount 9,999
~~~

Calling the adapter under context `t1` must prove it never returns `t2`'s record under:

- Missing/wrong tenant in Mongo query filters.
- Redis keys missing tenant namespaces.
- Cassandra partition keys omitting tenant when required by the model.
- Neo4j traversals touching nodes from another tenant.

A mocked test where `repository.find("t1")` returns Order t1 **proves none of these**. Security contracts must exercise real keys and queries.

### 25.2. DB User Permissions and Field Projections

Integration tests running as an admin user do not prove the production service account has the right permissions. When least privilege is required, provision test roles/credentials per policy and verify reads/writes work only on designated collections/keyspaces/graphs. Exclude sensitive fields before caching/indexing when unneeded; unit test field allowlists and integration test that forbidden fields are never returned.

### 25.3. Never Use Real PII in Fixtures

Synthetic IDs, names, and amounts should be varied enough to expose bugs while containing zero real emails, tokens, or addresses. Container logs, failed assertions, and CI artifacts are often archived: never log raw JWTs, credentials, BSON with PII, or full Redis values. When production-like distributions are needed, use properly de-identified data with access controls.

### 25.4. Do Not Treat Absence as a Permission Check

A user failing to see a document could mean:

~~~text
Wrong key
Data not seeded
Tenant filter working properly
Read replica lagging
DB threw permission error swallowed by adapter
~~~

Security tests must **separate each cause**: include positive controls (authorized document found), negative controls (cross-tenant not found), and error tests (permission denial never turns into empty). Similarly for TTL/caching, never mistake a missing key from an unseeded fixture for proof that expiration worked.

## 26. Practical Test Matrix by Layer and Datastore

### 26.1. Test Type Selection Table

| Question to prove | Unit | Adapter integration | Fault/topology |
|---|:---:|:---:|:---:|
| Java mapper preserves Decimal/long | ✓ | Add codec round-trip | – |
| Tenant-aware key encoding avoids collisions | ✓ | Add query test | – |
| Mongo query filter actually isolates tenants | – | ✓ | – |
| Mongo unique index rejects duplicates | – | ✓ | Concurrent test if needed |
| Mongo stale-version update does not overwrite | Policy ✓ | ✓ | Multi-client race |
| Redis cache TTL policy picks right Duration | ✓ | – | – |
| Redis server actually expires TTL | – | ✓ | Test under pressure if needed |
| Redis `WATCH` conflict works | Policy ✓ | ✓ | Multi-client race |
| Cassandra UTC bucket calculation is accurate | ✓ | – | – |
| Cassandra CQL partition/clustering order works | – | ✓ | Data skew/load |
| Cassandra CL under replica failure | – | Limited on 1 node | ✓ |
| Neo4j record mapper handles nulls | ✓ | Add codec tests | – |
| Neo4j Cypher direction/constraints work | – | ✓ | Concurrent `MERGE` |
| Retry policy stops at deadline | ✓ | Add driver paths | ✓ |
| Lost ACK does not double-increment counter | Policy ✓ | Needs real DB/ledger | ✓ |
| CDC replay does not drop `DELETE` | – | Pipeline integration | Replay/fault |
| Cursor closed on errors | ✓ with small seam | Pool/leak observation | Cancel/network |
| Query p99 meets SLO at 2k QPS | – | Insufficient on small fixture | Performance/staging |
| Permissions/ACLs actually block access | Validation ✓ | ✓ with real roles | Security environment |

**✓** means only that the layer provides part of the evidence. Even when unit is checked ✓, if DB behavior matters, you still need a test in integration or fault. No "100% unit test" suite proves distributed consistency.

### 26.2. Minimal Suite for a Read/Write Mongo Adapter

~~~text
UNIT:
  mapper_valid_data
  mapper_missing_required_field
  mapper_large_integer
  key_codec_tenant_collision
  version_conflict_policy
  unknown_outcome_policy

INTEGRATION (MongoDB):
  find_correct_tenant_and_id
  missing_is_empty
  query_projection_maps_fields
  unique_index_rejects_duplicate
  stale_update_does_not_apply
  correct_write_concern_or_transaction_scope
  malformed_schema_does_not_silently_default

FAULT / PERIODIC:
  response_lost_after_server_commit
  primary_failover_and_retry
  concurrent_version_race
  large_document_boundary
  cancellation_closes_cursor
~~~

Not every system needs every test on every PR, yet required application behaviors must have **clear evidence and run schedules**.

### 26.3. Minimal Suite for a Redis Cache Adapter

~~~text
UNIT:
  key_builder
  TTL_selection
  serializer_round_trip
  cache_miss_fallback_policy

INTEGRATION (Redis):
  GET/SET actual_codec
  server_TTL_expires
  WRONGTYPE_handling
  SET_NX_if_required
  WATCH_or_Lua_atomicity_if_required
  reconnect_and_credential_behavior

FAULT / PERIODIC:
  disconnect_after_INCR
  cache_stampede
  cluster_cross_slot
  eviction_when_maxmemory_applies
~~~

If Redis is purely an evictable cache that falls back to the source, not every system needs AOF/fsync/replication tests for every action. Match the **actual contract**: cache TTL differs from a durable event log.

### 26.4. Minimal Suite for Cassandra and Neo4j

| Cassandra | Neo4j |
|---|---|
| Bucket/key generation unit | Node/relationship ID codec unit |
| Type codec/nullable mapping unit | Record/value mapper unit |
| Prepared CQL integration | Cypher direction/labels integration |
| Partition/clustering order integration | Traversal cycles/fan-out integration |
| LWT applied false/true integration | Uniqueness constraints/`MERGE` integration |
| Paging state / multi-page tests | Transaction rollback integration |
| TTL/tombstone semantics integration | Delete relationship projection integration |
| Multi-node CL fault tests when needed | Multi-client retry/concurrency when needed |

A fake Cassandra result can match a DTO, and a fake Neo4j path can match expected output, yet neither proves **real CQL/Cypher executed accurately**. Direct datastore verification must always live in an integration suite.

### 26.5. Measuring Test Quality

Ask yourself:

1. Which test fails if the tenant filter is removed?
2. Which test fails if `<` changes to `<=` in the version check?
3. Which test fails if the adapter ignores `matchedCount=0`?
4. Which test fails if TTL is omitted when calling Redis?
5. Which test fails if CQL uses the wrong partition key?
6. Which test fails if Cypher reverses relationship direction?
7. Which test fails if a timeout exception turns into `Optional.empty()`?
8. Which test fails if retrying after an unknown outcome increments a counter twice?
9. Which test fails if Kafka offsets commit before the target write?
10. Which test fails if a driver upgrade breaks date/decimal codecs?

If the answer to all of them is "Mockito verifies a method was called," the test suite needs redesigning around contracts.

## 27. Anti-Patterns to Avoid When Testing NoSQL Adapters

| Anti-pattern | Why it is dangerous | Alternative |
|---|---|---|
| Mocking `MongoCollection→FindIterable→Cursor` | Checks API chain, not query execution | Unit test mapper/filter; DB integration |
| Stubbing results to always return the expected object | Test supplies its own "right answer" | Seed test DB and read via real adapter |
| Mocking DB constraint via `if (duplicate) throw` | Constraint/timing differs from server | Create real unique index and write duplicates |
| Faking Redis with a Map and calling TTL `PASS` | Map lacks server expiration | Unit test TTL policy, Redis integration |
| Mocking Cassandra `ResultSet` already sorted | Never checks clustering/query execution | Real CQL and read back rows |
| Mocking Neo4j `MERGE` as always unique | Misses constraints/concurrency | Real graph, unique constraints, races |
| Mapping all exceptions to empty | Hides permission/network/schema errors | Typed errors, positive/negative/failure cases |
| Rigorous `verify` counts on `find()` | Brittle coupling to implementation | Assert business output; assert counts only for budgets |
| Testing update success with mocked count 1 | Never proves server filter | Real conditional update with stale data |
| Testing transactions with mocked `rollback()` | Unknown if server actually rolled back | Real transaction + independent readback |
| Testing timeouts with arbitrary `throw new IOException` | May not match driver failure | Separate unit policies and fault injection |
| Retrying `INCR` and asserting fake adds 1 | Misses lost-ACK duplicates | Ledger/idempotency tests against real Redis |
| Advancing Java time to fake Redis TTL | Different clock from server | Real Redis + await; unit policy clock separately |
| Fixed sleeps for eventual assertions | Flaky / hides real latency | Await until deadline + measure SLOs |
| Deleting without positive control first | Item may never have existed | Seed, verify visible, delete, verify absent |
| Seeding and verifying with the same buggy adapter | Symmetric bugs hide each other | Independent seed and readback |
| Running unisolated tests on a shared DB | Data races / order dependencies | Separate test namespaces/DBs, safe cleanup |
| Using production URIs in tests | Risk of deleting/leaking live data | Disposable test DBs and credentials |
| Claiming CL correctness from a 1-node container | No replica failures possible | Multi-node/fault tests |
| Test schemas missing migration indexes | Misses real deployment failures | Apply migrations and verify metadata |
| Happy-path-only tests, no missing/duplicate/error | Critical gaps remain open | Contract matrix by failure mode |
| Measuring line coverage without invariants | High coverage with broken DB filters | Mutation testing and real contract tests |
| Catching retry exceptions so tests always succeed | No bounded failure handling | Deadlines, cancellation, DLQ, reconciliation |
| Building sprawling fake classes for every driver | Rebuilding an inaccurate mini database | Pure helpers + real DBs |
| Running full DB integration for every `if` | Slow, hard-to-maintain suite | Push pure policy to unit; reserve integration for semantics |
| Using `:latest` image tags and random fixtures | Unreproducible tests | Pin versions, deterministic data |
| Reporting `PASS` when Docker was unavailable | Skipped tests masquerade as passing | Report skipped/error honestly and provision CI |
| Retrying schema errors infinitely | Overloads system, makes zero progress | Permanent failure / quarantine |
| Testing query perf on 5 records | Unrepresentative of indexes/scale | Load test with realistic distributions |
| Logging raw tenant/order payloads in CI | Data leakage | Synthetic data and redacted logs |

## 28. Scenario Exercises and Reference Answers

### Exercise 1 — Mock Returns Desired Result

A test sets `when(findIterable.first()).thenReturn(orderT1)` and calls `MongoOrderReadAdapter.findSummary("t1","O-108")`. The test passes. Has it proven the MongoDB tenant filter works?

**Answer:** No. The mock supplies the object even if the filter omits the tenant. Unit test the filter builder for structure, and run an integration test seeding the same ID across two tenants so real MongoDB evaluates the filter.

### Exercise 2 — Should Mockito Be Banned?

A service needs to test "if repository returns empty, return `NOT_FOUND`." Should that test start MongoDB?

**Answer:** No. That is service orchestration policy, and the repository port can be stubbed. Name the class clearly (`OrderLookupServiceTest`) and never mistake it for adapter coverage.

### Exercise 3 — Does a Mapper Need Testcontainers?

`OrderDocumentMapper` converts a `Document` with required fields into `OrderSummary`, performing zero I/O. Does it need a DB server to test nulls and wrong types?

**Answer:** No. Use real `Document` objects and JUnit to test mapping, Unicode/Decimal/long/missing cases. Keep at least one real-adapter integration test to verify codecs/queries return the `Document` shape the mapper expects.

### Exercise 4 — Testing Duplicate Key by Error Code Alone

A unit test fakes an exception with code `11000` and asserts it maps to `ALREADY_EXISTS`. Does that prove the unique index works?

**Answer:** No. The unit test proves only error classification. Integration tests must create the unique index per schema/migration and execute duplicate-key inserts, including testing identical business IDs across two tenants.

### Exercise 5 — Unmatched Update

The adapter calls `updateOne` filtering `version=8`. A test mocks `matchedCount=1` and asserts success. In reality, the source holds `version=9`. What is missing?

**Answer:** The test never exercises the conflict path or atomic version guard. Unit test policy `matched 0 → conflict`, and integration test that stale versions actually return matched 0 without changing data.

### Exercise 6 — Redis TTL on a Fake Map

A fake cache backed by `ConcurrentHashMap` has no clock or expiration. A test calls `put`, then `fake.invalidate`, and asserts absent. Does that prove `SETEX` works?

**Answer:** No. It proves only fake invalidation. Unit test TTL policies separately; real integration tests must send `SETEX`/`EXPIRE` via Lettuce and `await` key absence past TTL.

### Exercise 7 — Fake Clock in Redis Tests

A unit test advances `Clock.fixed` by 60 seconds and asserts a Redis key expired. What is wrong?

**Answer:** A Java fake clock never changes the Redis server clock. It can test app-managed expiration policies if the app tracks timestamps itself, yet server TTL requires Redis integration.

### Exercise 8 — Pre-Sorted Cassandra `ResultSet`

A test mocks `ResultSet` returning rows ordered `observedAt DESC`. Does that prove the CQL `CLUSTERING ORDER BY` query is right?

**Answer:** No. Execute the CQL against test Cassandra, seed out-of-order timestamps, and assert read ordering. Unit tests should cover only DTO mapping or day-bucket policies.

### Exercise 9 — Cassandra Consistency Levels

A single-node Cassandra container test writes with CL `ONE` and reads back successfully, then reports "`QUORUM` under replica failure proven." Is that valid?

**Answer:** No. A single node cannot simulate disconnected replicas. Testing CL/availability requires a multi-node topology with matching replication factors and fault injection.

### Exercise 10 — Neo4j Relationship Direction

A Cypher query mistakenly writes `(order)-[:PLACED]->(customer)` instead of `(customer)-[:PLACED]->(order)`. A mocked `Record` still returns the desired order ID. Why did the test pass?

**Answer:** Mocks do not execute Cypher. Seed a real graph with properly directed relationships, run the adapter query, and verify the opposite direction does not match.

### Exercise 11 — `MERGE` and Uniqueness

Two concurrent requests create a node by business key, yet the test calls `MERGE` once on an empty graph. Is that sufficient?

**Answer:** No. Enforce a real schema uniqueness constraint and test concurrent writers whenever duplicate risk matters. Single-threaded `MERGE` never proves concurrent uniqueness in all cases.

### Exercise 12 — Transaction Rollback

A mocked Mongo transaction receives two commands; the second throws an exception and code calls `abortTransaction`. Does that prove the first command left no data?

**Answer:** Not yet. Verifying `abort` proves the code branch; run a real server transaction test and read back via an independent session to prove zero partial commit.

### Exercise 13 — Redis Pipeline Treated as a Transaction

A fake pipeline processes all `SET`s inside a Java `synchronized` block and restores the `Map` if one errors. Production uses Redis pipelines. Is the test trustworthy?

**Answer:** No. Real Redis pipelines do not roll back like the fake. Test real Redis with a `WRONGTYPE` command between two writes, inspecting every reply and the final state.

### Exercise 14 — Timeout After Commit

The app calls `INCR`; the server executes it, yet the client loses the ACK. A mock throws timeout returning "not updated" and the app retries. What goes wrong?

**Answer:** The counter increments twice. Tests must guard unknown outcomes/replays with event IDs/ledgers or recomputable designs, and fault test lost ACKs where needed.

### Exercise 15 — Resource Cleanup

An adapter iterates a Mongo cursor and the mapper throws on the fifth record. What tests should exist?

**Answer:** Unit test wrapper/cursor ownership confirming `close()` runs on exception paths; add integration/load tests verifying zero leaked sessions/connections/buffers. Use `try-with-resources` where applicable.

### Exercise 16 — Asserting Only Absence at the End

An integration test runs `DELETE` on an order and asserts a search query cannot find it, without checking if search ever held the order before `DELETE`. What is the flaw?

**Answer:** The test could pass because search was never seeded, queried the wrong key, or hadn't refreshed. Include an initial positive control, delete at the source, `await` target/tombstone revision, and confirm replays do not resurrect it.

### Exercise 17 — CI Without Docker

A PR passes 100 unit tests, while Testcontainers skipped due to unavailable Docker. Can you report "all adapter tests PASSED"?

**Answer:** No. Report integration tests as unexecuted/skipped and ensure CI has a compatible runtime before release. Never turn omitted tests into passed tests.

### Exercise 18 — Should You Build a Full Fake MongoDB?

A developer proposes writing a fake supporting query filters, indexes, transactions, and change streams to speed up integration tests. When is this a bad direction?

**Answer:** Whenever the fake must reimplement complex database semantics, drifting from the real source of truth and creating false confidence. Unit test pure helpers/ports; use real MongoDB via Testcontainers for Mongo behaviors.

### Exercise 19 — Testing Schema Migrations

Production applies unique indexes via deployment scripts, yet tests spin up an empty indexless MongoDB and test only the mapper. What is missing?

**Answer:** Integration fixtures must run migrations/index creation or verify equivalent schemas, testing duplicate keys and versioned data evolution. Skipping schemas in tests lets bugs appear only during deployment.

### Exercise 20 — Overly Rigid Assertions

After refactoring an adapter from `first()` to `iterator()`, every mock test breaks even though the data contract stayed identical. What happened?

**Answer:** Tests were coupled to the internal API call chain. Use contract/state assertions against a real DB; verify method calls only when call behavior is an independent requirement.

### Exercise 21 — Security Testing with One Tenant

Every fixture uses only tenant `t1`. The test calls `findSummary("t1","O-108")` and succeeds. Is that enough to guard against cross-tenant leakage?

**Answer:** No. Seed the same business ID under `t2` and run at least one negative tenant test through the real adapter; verify error paths never turn permission denials into empty results.

### Exercise 22 — Multiple Tests Sharing One Collection

Two parallel integration tests both call `deleteMany({})` on the same collection and fail intermittently. How many retries should be added?

**Answer:** Never band-aid with retries. Isolate data per database/collection/namespace or lock shared fixtures, keeping cleanup scoped so tests cannot destroy each other's data.

### Exercise 23 — p99 on a Tiny Container

A laptop MongoDB container with 50 documents responds in 5 ms, so the team claims production p99 will stay under 10 ms at 100k QPS. Is that justified?

**Answer:** No. Correctness integration does not model production topology, data scale, write load, networking, or throughput. Run dedicated load/staging tests with realistic datasets, distributions, and SLOs.

### Exercise 24 — Count-Only CDC Validation

A CDC projector from MongoDB to Neo4j yields the same node count as the source, so the test PASSes—yet a deleted relationship lingers in the graph. What went wrong?

**Answer:** Node counts ignore relationships and tombstone correctness. Test delete events, graph traversals, relationship counts/IDs/revisions, and post-restart replays.

### Exercise 25 — Optimizing a Test Suite

A team plans to run 2,000 Testcontainers integration tests on every PR, 1,800 of which only check mapper null-field handling. What should they do?

**Answer:** Move pure mapper/policy tests to fast JUnit unit tests; keep integration tests for real query/index/codec/consistency/transaction semantics. Use small deterministic fixtures, safe container reuse with isolation, and scheduled full fault/performance runs.

## 29. Checklist Before Calling a NoSQL Adapter Tested

### 29.1. Scope and Responsibilities

1. **Port contract:** Does each method clearly define present/empty/conflict/error, tenant scope, types, and consistency?
2. **Subject under test:** Does each test clarify whether it tests the service, mapper/policy, or adapter implementation?
3. **Test doubles:** Do stubs/mocks/fakes replace only unverified dependencies rather than supplying answers to the query under test?
4. **Unit logic:** Are key encoding, field mapping, null/missing, and time/Decimal/ID precision covered by pure unit tests?
5. **Vendor semantics:** Are unique constraints, TTL, LWT, Cypher, and transactions verified against real servers/engines?
6. **Contract suite:** Is the shared port checked across real implementations without forcing disparate vendor semantics into one fake?
7. **Interaction assertions:** Are method calls verified only for independent observable requirements rather than coupling to query chains?
8. **Negative controls:** Do tests go beyond happy paths to cover missing, stale, duplicate, wrong-tenant, and malformed data?

### 29.2. Store-Specific Checks

9. **MongoDB:** Are `find` filters, `_id` codecs, projections, and mappers genuinely tested on a real collection?
10. **MongoDB writes:** Are `matchedCount=0`, duplicate keys/unique indexes, and version conflicts tested?
11. **MongoDB transactions:** Where atomicity is required, are abort/commit readbacks verified on a supported topology?
12. **Redis:** Are TTL/server expiration verified on real Redis, not just a `Map` fake or fake Java clock?
13. **Redis commands:** Are `SET NX`/`INCR`/pipelines/`WATCH` or Lua properly tested wherever logic depends on them?
14. **Cassandra:** Are CQL partitions/clustering/schemas, codecs/paging, and LWT run against real Cassandra?
15. **Cassandra CL:** Do multi-replica consistency/failure claims have multi-node tests or staging evidence?
16. **Neo4j:** Are Cypher direction, labels, tenant filters, constraints/`MERGE`, and transaction rollbacks verified?
17. **Graph data:** Are cycles, repeated relationships, and fan-out/supernodes tested per use case?
18. **Derived stores:** If caches/search/graphs consume CDC, are replays, deletes, and non-regressing source revisions tested?

### 29.3. Failures, Recovery, and Security

19. **Errors:** Are permission/network/schema errors prevented from turning into missing results?
20. **Retries:** Are max attempts/deadlines, backoff/jitter, cancellation, and permanent error handling enforced?
21. **Unknown outcomes:** Are post-commit timeouts treated as potentially applied with safe replay?
22. **Idempotency:** Do inserts/upserts/increments/deletes use stable IDs, versions, or ledgers across retries?
23. **Concurrency:** Are invariants requiring atomicity tested via multi-client DB tests?
24. **Resources:** Are cursors/sessions/transactions/connections closed on exceptions and cancellations?
25. **ACL/tenants:** Are positive and negative controls run against real data rather than a single tenant?
26. **Test data:** Are fixtures synthetic, free of logged PII/secrets, and cleaned up strictly inside test namespaces?

### 29.4. Suite Operations and Quality

27. **Schemas:** Do test fixtures apply schemas/indexes/migrations matching production?
28. **Environment:** Are DB image/driver versions pinned, with Docker readiness and topology limits documented?
29. **Parallel isolation:** Are tests independent of execution order and free of shared mutable DB state?
30. **CI evidence:** Are PASS/FAIL/SKIPPED reported distinctly per unit/integration/fault tier without counting unrun tests as PASS?
31. **Mutation value:** Does dropping a tenant predicate, TTL, or version guard cause at least one test to fail?
32. **Eventual assertions:** Do tests use bounded deadlines/awaits and verify initial state instead of fixed sleeps or infinite waits?
33. **Performance:** Are separate workloads used for size/skew/throughput instead of treating 5 laptop records as an SLO?
34. **Failure runbooks:** Are disconnects, crash/replay, failover, and stale data tested within appropriate scope?
35. **Documentation:** Does every major test state what it **proves** and what it **does not** prove?

**Completion criteria:** an adapter does not need thousands of mocks; it needs the right tests in the right places, where **server-enforced invariants** are verified against real servers and application logic is covered by fast, readable unit tests.

## 30. References and Conclusion

### 30.1. Official Technical Documentation for Verification

APIs, lifecycles, and testing capabilities evolve across drivers, servers, and versions. When implementing for real, verify docs matching your active dependencies and images:

- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — unit/integration test lifecycles, assertions, and extensions.
- [Mockito Documentation](https://site.mockito.org/) — stubbing, verification, and limits of test doubles.
- [Testcontainers Java](https://java.testcontainers.org/) — JUnit integration, MongoDB/Redis/Cassandra/Neo4j modules, Docker requirements, and container lifecycles.
- [MongoDB Java Sync Driver](https://www.mongodb.com/docs/drivers/java/sync/current/) — typed BSON filters, CRUD, result counts, transactions, and error behavior.
- [MongoDB Manual — Indexes](https://www.mongodb.com/docs/manual/indexes/) — unique constraints and index semantics.
- [MongoDB Transactions](https://www.mongodb.com/docs/manual/core/transactions/) — transactional guarantees and limitations.
- [Lettuce Reference Guide](https://redis.github.io/lettuce/) — Redis Java clients, connection lifecycles, futures, and commands.
- [Redis Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) — `MULTI/EXEC`, `WATCH`, and errors.
- [Redis Key Expiration](https://redis.io/docs/latest/develop/use/keyspace/) — keys, expiration, and TTL by version.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — CQL schemas, partitions, consistency, and LWT.
- [Apache Cassandra Java Driver Documentation](https://docs.datastax.com/en/developer/java-driver/4.17/) — prepared statements, codecs, paging, and session lifecycle (version-specific).
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/) — sessions/transactions/results and managed retries.
- [Neo4j Cypher Manual](https://neo4j.com/docs/cypher-manual/current/) — `MATCH/MERGE`, constraints, and transaction behavior.
- [Awaitility](https://github.com/awaitility/awaitility) — eventual assertions with deadlines and polling.
- [OpenTelemetry](https://opentelemetry.io/docs/) — instrumentation helping verify latency/errors/resources in integration/staging.

Documentation describes what an API **can do**, yet never replaces integration test results in your project's actual environment. Java snippets in this lesson use common APIs from JUnit 5, MongoDB Java Sync Driver, Lettuce, Cassandra Java Driver 4.x, Neo4j Java Driver, and Testcontainers; production builds must lock versions, declare exact dependencies, protect credentials, and run tests in authorized environments.

### 30.2. One-Minute Decision Rule

~~~text
Who determines what I want to prove?

Application (mapping, validation, keys, retry policy):
    -> Pure unit test / stub business port.

Driver + database (queries, indexes, TTL, transactions,
                     LWT, traversals, write results):
    -> Adapter integration test with real DB.

Distributed system (failover, lag, retries, replication,
                    CDC, large workloads):
    -> Multi-node/staging/fault/performance tests.

Mocks are fine:
    when the mock replaces only dependencies outside
    the behavior the test is proving.

Never:
    let a mock define database semantics
    and claim that as proof the adapter works.
~~~

### 30.3. Conclusion

**Unit testing adapters without over-mocking storage behavior** does not mean abandoning unit tests or launching databases for every assertion. It means **aligning test boundaries with behavior ownership**:

- Unit test **Java-owned logic**: mappers, key codecs, policies, validation, error classification, orchestration over business ports.
- Adapter integration test **driver- and store-owned behavior**: MongoDB filters/indexes/transactions, Redis TTL/atomic commands, Cassandra CQL/partitions/LWT, Neo4j Cypher/traversals/constraints.
- Fault/system test **distributed behavior**: lost acknowledgements, concurrency, retries, lag, failover, delete/replay, and performance.

An elaborately mocked test can look "solid" because every call is verified, yet still miss the biggest failures: **queries picking the wrong tenant, data getting overwritten, caches never expiring, or transactions failing to roll back as business expects**.

**A trustworthy test suite is one where breaking an invariant causes a real failure**, while staying fast, clear, and decoupled enough for developers to refactor Java adapters confidently without being chained to internal method call sequences. That is the foundation for testing NoSQL access in a long-lived application.
