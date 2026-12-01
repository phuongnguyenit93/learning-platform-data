# Integration Testing Against Real Systems vs. Mocks and Emulators

## 1. Green Tests, Broken Production: Why?

Suppose a Java application uses NoSQL to process order requests. A repository class accepts:

```text
reserve(productId="P42", operationId="R100", quantity=1)
```

In a unit test, we swap in a `HashMap` to fake the database. The test invokes the repository twice with the same `operationId` and verifies only one reservation record exists. Every test passes.

After deployment, two API instances receive the same request concurrently. Both read “no reservation yet”, both deduct stock, and each writes to the database through the driver. The item gets reserved twice. Elsewhere, a query passing on `HashMap` fails because a compound index is missing or the cluster’s consistency level behaves differently from the fake.

**The mistake lies in treating a passing test against a fake object as proof that the real database will behave properly.**

A mock returns whatever answers the developer programmed into it. An in-memory fake simulates simple behavior. A real database also enforces:

- Driver protocols and versions.
- Codecs, serialization, and physical data types.
- Primary/partition/shard keys, indexes, and size limits.
- Atomicity and transaction isolation.
- Write concern, read concern, and consistency guarantees.
- Retryable errors, timeouts, and unknown commit outcomes.
- Connection pooling, DNS, TLS, and authentication.
- Concurrent writes across multiple processes.
- Replication, failover, tombstones, TTLs, and compaction.
- Query planners, latency profiles, and resource limits.

This lesson in **NoSQL Database — Java Integration** explains **integration testing against real databases**, when to use mocks/fakes/emulators, how to write deterministic tests, and how to structure verification from laptop to CI and staging.

> **Principle:** Use mocks to test application logic and collaborator interactions; use a real storage engine to verify everything only the real storage engine actually decides.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish unit tests, mocks, stubs, fakes, emulators, integration tests, contract tests, and end-to-end tests.
2. Identify limitations of `HashMap`, embedded DBs, and service emulators compared to real NoSQL systems.
3. Choose the right test level for drivers, schemas/indexes, consistency, transactions, timeouts, and failovers.
4. Write JUnit 5 integration tests against a real MongoDB running in a container.
5. Apply Testcontainers with sound lifecycle, resource cleanup, and test isolation.
6. Understand differences between real Redis vs fakes, DynamoDB Local vs managed DynamoDB, and single-node vs multi-node Cassandra.
7. Verify retries, duplicate requests, lost ACKs, optimistic concurrency, and idempotency.
8. Write stable tests free of fixed sleeps or execution-order dependencies.
9. Separate tests needing Docker from tests requiring managed-environment credentials.
10. Design CI gates, test matrices, observability, fault injection, and security checklists.
11. Recognize which tests prove local engine semantics vs distributed system behavior.

## 2. The First Question: What Are You Trying to Prove?

Suppose a Java service runs:

```text
POST /orders
  -> validate payload
  -> check tenant
  -> build order
  -> save to NoSQL
  -> publish event
  -> return response
```

A test asserting “`OrderService.create()` calls `repository.save()` once” proves only one property **of orchestration under test**. It does not prove:

- `repository.save()` actually writes the right structure.
- The unique index exists.
- The write concern is strong enough.
- The codec serializes money and timestamps accurately.
- A post-timeout retry will not create a second order.
- Two concurrent JVMs will not race.
- Events publish cleanly upon DB commit.
- Production database credentials hold the required privileges.

**Test assertions must match the guarantees actually enforced by the test environment.**

### 2.1. Question-to-Test-Level Matrix

| Question | Typically Appropriate Test Level |
|---|---|
| Does validation reject negative quantities? | Unit test with pure functions |
| Does the service call the repository when valid? | Unit test + mock |
| Is Java ↔ BSON/JSON codec mapping accurate? | Codec test + DB integration |
| Does the unique constraint reject duplicates? | Integration against real engine |
| Are `updateOne` + condition atomic? | DB integration, concurrency test |
| Are retries after unknown outcomes safe? | Integration + fault injection |
| Can replica reads go stale within contract? | Multi-node integration / staging |
| Do authentication and TLS work? | Environment integration / staging |
| Does GSI / managed throughput throttle properly? | Managed-service staging |
| When one node drops, does quorum remain safe? | Multi-node fault / chaos test |
| Do users receive accurate messages? | API / E2E against user contract |
| Do index rebuilds avoid leaking data? | E2E + staging / rehearsal |

### 2.2. No Single Test Proves Everything

Running a MongoDB container to check queries and indexes is valuable, yet it never proves **the behavior of a multi-region production sharded cluster**, because topology and failure modes differ.

Conversely, testing exclusively against managed staging gives slow feedback and costs money; pure Java calculation rules still belong in fast unit tests.

## 3. Distinguishing Mocks, Stubs, Spies, Fakes, Emulators, and Real Engines

### 3.1. Stub

A **stub** returns canned responses:

```java
when(repository.findById("O42"))
    .thenReturn(Optional.of(order));
```

It exercises conditional branches—for example, verifying the controller returns `409` if an order is already `CANCELLED`.

Stubs do not verify interaction protocols or emulate real database behavior.

### 3.2. Mock

A **mock** verifies interactions with collaborators:

```java
verify(repository).save(any(Order.class));
verify(eventPublisher, never()).publish(any());
```

Mocks help verify:

- Did the service call the expected collaborator?
- Did error branches skip calling downstream gateways?
- Did timeouts/failures map to expected error codes?
- Was a stable operation ID forwarded to the repository?

However, mocks easily create **implementation-coupled tests**: valid internal refactors can break tests even when external behavior stays intact.

### 3.3. Spy

A spy observes and records calls on a real or partially real object. Spies do not synthesize external database semantics.

### 3.4. In-Memory Fake

An `InMemoryOrderRepository` backed by `Map<String,Order>` provides a simple working implementation:

```java
public final class InMemoryOrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    public void save(Order order) {
        orders.put(order.id(), order);
    }

    public Optional<Order> find(String id) {
        return Optional.ofNullable(orders.get(id));
    }
}
```

Fakes work well for:

- Testing use cases without opening sockets.
- Fast domain rule feedback.
- Demoing API layers.
- Offline algorithm checks.
- Dependency injection wiring.

A fake **is not MongoDB, DynamoDB, Cassandra, or Redis** just because its class implements the same interface.

### 3.5. Emulators / Local Implementations

An emulator implements a subset of a service’s public API, such as DynamoDB Local. It helps verify HTTP/client SDK wiring and basic data semantics, yet rarely reproduces:

- IAM and service permission policies.
- Autoscaling, capacity, and throttling.
- Multi-region replication.
- Physical partitions.
- Operational quotas and tail latency.
- Backups/PITR and disaster recovery.
- Certain background jobs and TTL behaviors.

Fidelity varies **by emulator, version, and specific feature**.

### 3.6. Real Database Engine in a Container

A MongoDB/Redis/Cassandra container runs **actual database server binaries** (when using official or compatible images), catching issues mocks hide: wire protocols, codecs, indexes, command semantics, and server error codes.

Still, a single container is not a sharded, multi-AZ, managed production cluster. Distinguish **real engine** from **production-equivalent topology**.

### 3.7. Managed Staging Environment

Cloud-managed NoSQL staging environments verify IAM, TLS, networking, throughput controls, consistency modes, and managed features. Trade-offs include financial cost, quotas, slower execution, config drift, and isolation challenges.

### 3.8. Comparison Table

| Dimension | Mock/Stub | In-Memory Fake | Emulator | Real Engine Container | Managed Staging |
|---|---|---|---|---|---|
| Feedback speed | Very fast | Very fast | Fast | Moderate | Slower |
| Java domain logic | Good | Good | Possible | Possible | Possible |
| Driver wire protocol | No | No | Often simulated API | Yes | Yes |
| Query/index semantics | No | Often diverges | Partial | Close to engine | Matches target service |
| Atomicity / races | Hand-coded by author | Easily missed | Per emulator | Per engine/topology | Per service |
| Real IAM / TLS | No | No | Usually limited | Needs setup | Fully testable |
| Failover / distributed behavior | No | No | Usually missing | Only if multi-node setup | Depends on staging topology |
| Managed-specific behavior | No | No | Insufficient | Insufficient | Yes |
| Cost / complexity | Low | Low | Moderate | Moderate | High |
| “Production guarantee” | No | No | Partial | Partial | Still requires config/topology audit |

## 4. Layering Tests by Speed and Purpose

Do not argue “mocks are bad” vs “Testcontainers is good”; each layer answers a different question.

```mermaid
flowchart TB
    U["Unit tests: domain, validation, mapping"]
    C["Contract/adapter tests: Java port ↔ fake/real implementations"]
    I["Integration: real NoSQL engine + driver"]
    S["System/staging: cluster, auth/TLS, network, real services"]
    F["Failure/chaos: partition, failover, lost ACK"]
    U --> C --> I --> S --> F
```

### 4.1. Unit Tests

Verify persistence-free domain invariants:

```java
public static long calculateTotal(long unitPriceMinor, int quantity) {
    if (unitPriceMinor < 0L || quantity <= 0) {
        throw new IllegalArgumentException();
    }
    return Math.multiplyExact(unitPriceMinor, quantity);
}
```

Test negative values, overflow, and rounding rules—no container required.

### 4.2. Adapter Contract Tests

One shared suite specifies repository contract behavior, running against fakes for fast feedback and real DBs to prove true engine conformance.

Sample contract assertions:

- `saveIfAbsent(id, value)` never overwrites an existing record.
- `find(id)` returns committed data per contract.
- `compareAndSet(id, expectedVersion, next)` lets at most one concurrent writer win.
- `delete(id)` obeys deletion semantics.
- Retrying the same operation ID creates no duplicates.

### 4.3. Integration Tests

Exercise the driver, repository, and real database engine (often containerized) to verify:

- Schema and index setup.
- Insert, query, update, and delete commands.
- Codecs and result mapping.
- Atomic conditions.
- Topology-supported transactions.
- Real server error codes.
- Connection lifecycles.

### 4.4. System / Staging Tests

Verify live environmental controls:

- Cloud IAM credentials.
- TLS certificates, CAs, and hostnames.
- Firewalls, VPCs, DNS, and service discovery.
- Credential rotation.
- Replica consistency and quorums.
- Driver failover discovery.
- Service quotas and rate limits.

### 4.5. Failure Injection / Chaos Tests

Target races and failures mocks cannot authentically reproduce:

- DB commits while ACK drops.
- Replica network isolation.
- Primary election.
- Driver timeouts.
- Transaction write conflicts.
- Network latency and packet loss.
- Restarts mid-migration.
- Duplicate event redeliveries.

Do not run heavy chaos tests on every local edit; keep them in dedicated suites with appropriate runtime budgets and permissions.

## 5. Structuring Java Code to Test Both Fakes and Real Adapters

A ports-and-adapters layout keeps domain logic decoupled from driver specifics:

```text
Application / Domain
    |
    v
OrderRepository interface
    |                   |
    v                   v
FakeOrderRepository    MongoOrderRepository
(in-memory)            (MongoClient)
```

Interface:

```java
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> find(String tenantId, String orderId);

    // Only one caller may create the record for the same logical key.
    boolean insertIfAbsent(Order order);

    // Returns true when version matches and the valid update committed.
    boolean updateIfVersion(
        String tenantId,
        String orderId,
        long expectedVersion,
        Order next
    );
}
```

### 5.1. Domain Services Should Not Instantiate `MongoClient` Directly

```java
public final class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public boolean create(Order order) {
        // Check domain rules, then delegate atomic uniqueness
        // to the repository/data store.
        return repository.insertIfAbsent(order);
    }
}
```

Constructors opening live DB connections make unit testing brittle and environment-bound.

### 5.2. Avoid Over-Abstracting Semantics Away

`insertIfAbsent` must explicitly specify:

- Which fields define uniqueness (e.g., tenant + orderId)?
- Is retrying after timeout permitted?
- What happens on replay with a mismatched payload?
- What returns when replicas lose quorum?
- At what commit durability level does `true` return?
- Can an unknown outcome state arise?

A tidy interface with an ambiguous contract causes fake and real implementations to diverge silently.

### 5.3. Fakes Can Model Basic Contracts

A fake can use `ConcurrentHashMap.putIfAbsent` for local atomicity, yet it never replicates DB networking, disk persistence, transaction aborts, or distributed write concerns.

### 5.4. Keep Contract Tests Decoupled from Implementation

A strong test verifies observable effects:

```text
Given no order O42,
When two callers insert O42 concurrently,
Then exactly one insert is accepted
And one authoritative record exists.
```

A weak test checks only:

```text
verify(mongoCollection).insertOne(...)
```

since the method might run only to be rejected by the DB or miswired via mocked driver callbacks.

## 6. Test Fixtures Must Establish Intentional State

Every integration test needs clarity on:

- Which database/namespace belongs to this test.
- Current schema and index state.
- Seeded record IDs.
- Permitted insert/delete/drop actions.
- Cleanup behavior on test failure.
- Parallel execution safety.

### 6.1. Isolate Each Test in Its Own Namespace

Example:

```text
test_4c2a/orders
test_7a11/orders
```

Or assign a unique tenant ID per test so runs never collide.

Advantages:

- Zero execution-order coupling.
- No guessing what leftover records exist.
- Safe parallelization within resource bounds.
- Deterministic cleanup.

### 6.2. Never Run Destructive Cleanup on Shared Staging DBs

A test calling `dropDatabase()` against a shared database wipes teammates’ data. CI/staging environments require **allowlisted resource prefixes**, dedicated credentials, resource tags, and pre-cleanup guards.

### 6.3. Seed via API or Direct DB Writes?

- Seed via repository/public APIs when exercising normal creation behavior.
- Seed directly in the DB when reproducing rare states blocked by normal APIs.
- Never seed in ways that skip indexes or schema constraints absent in production.
- Test migrations against realistic older schema versions, not purely fresh in-memory objects.

### 6.4. Post-Test Fixture Cleanup

Even when assertions fail, release resources inside `finally` or lifecycle hooks. Testcontainers terminates ephemeral containers after the suite, whereas shared staging records persist unless explicitly cleaned up.

### 6.5. Configure Test Timeouts to Prevent Hanging Builds

An unreachable DB makes tests hang endlessly under long default socket/server-selection timeouts. Configure sensible suite timeouts with clear endpoint/phase errors—**without abusing tiny timeouts to assert production latency**.

## 7. Dependencies and Docker / Testcontainers Setup

Typical stack:

- Java 17+.
- JUnit Jupiter 5.
- MongoDB Java Sync Driver.
- Testcontainers core + MongoDB module + JUnit Jupiter integration.
- Docker Engine or compatible container runtime.
- Gradle or Maven.

Conceptual Gradle dependency block (**pin real compatible versions via your project BOM/build**):

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:<pin-version>")
    testImplementation("org.testcontainers:junit-jupiter:<pin-version>")
    testImplementation("org.testcontainers:mongodb:<pin-version>")
    testImplementation("org.mongodb:mongodb-driver-sync:<pin-version>")
}

tasks.test {
    useJUnitPlatform()
}
```

`<pin-version>` is a placeholder, **not a runnable literal**. Artifact and package names can shift across major releases; consult docs for your pinned version and keep all Testcontainers modules aligned.

### 7.1. Why Avoid `latest` Image Tags?

`mongo:latest` tomorrow might pull a new major server version, breaking test repeatability. Pin explicit tags, or image digests where supply-chain policy requires.

### 7.2. Version Skew Checks

- Are driver and server versions officially compatible?
- Does the test container match production’s major/minor release?
- Which features depend on newer server releases?
- Are authentication mechanisms supported by both?
- Do query planner or index behaviors change across versions?
- Are version upgrades accompanied by migrations?

Passing locally on MongoDB 7 does not guarantee zero behavioral shifts on production MongoDB 8. Run a **version matrix** during upgrades.

### 7.3. Never Hard-Code Ports

Multiple CI jobs may run simultaneously. Always read the dynamically mapped port exposed by Testcontainers rather than assuming `localhost:27017`.

### 7.4. Never Rely on Pre-Populated Local Docker Volumes

Fresh containers start clean; tests must create their own indexes and seed fixtures rather than leaning on a local dev database created months earlier.

## 8. Real Example: JUnit 5 + MongoDB Testcontainers

This structural example follows **Testcontainers 1.x `MongoDBContainer` style**. Across newer major releases, imports, modules, and images can change—align with your project’s pinned version. `MongoDBContainer` typically starts a single-node MongoDB configured as a replica set suitable for certain tests, yet **not** equivalent to a 3-node production replica set or sharded cluster.

```java
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
public class MongoRepositoryIntegrationTest {
    @Container
    static MongoDBContainer mongo =
        new MongoDBContainer(
            DockerImageName.parse("mongo:7.0")
        );

    private MongoClient client;
    private MongoDatabase database;
    private MongoCollection<Document> orders;

    @BeforeEach
    void setUp() {
        // Testcontainers provides the endpoint once the container is ready.
        client = MongoClients.create(mongo.getReplicaSetUrl());

        String uniqueDatabase =
            "orders_it_" + UUID.randomUUID().toString().replace("-", "");

        database = client.getDatabase(uniqueDatabase);
        orders = database.getCollection("orders");

        // Test fixtures must create the exact application indexes.
        orders.createIndex(
            Indexes.ascending("tenantId", "operationId"),
            new IndexOptions().unique(true)
        );
    }

    @AfterEach
    void tearDown() {
        try {
            if (database != null) {
                database.drop();
            }
        } finally {
            if (client != null) {
                client.close();
            }
        }
    }

    @Test
    void uniqueIndexRejectsDuplicateBusinessOperation() {
        orders.insertOne(
            new Document("_id", "order-A")
                .append("tenantId", "tenant-17")
                .append("operationId", "create-42")
                .append("status", "CREATED")
        );

        MongoWriteException duplicate = assertThrows(
            MongoWriteException.class,
            () -> orders.insertOne(
                new Document("_id", "order-B")
                    .append("tenantId", "tenant-17")
                    .append("operationId", "create-42")
                    .append("status", "CREATED")
            )
        );

        assertEquals(11000, duplicate.getError().getCode());
        assertEquals(
            1L,
            orders.countDocuments(
                Filters.eq("tenantId", "tenant-17")
            )
        );
    }

    @Test
    void conditionalDecrementIsAtomicForOneDocument() {
        orders.insertOne(
            new Document("_id", "SKU-42")
                .append("available", 1)
                .append("revision", 7)
        );

        var predicate = Filters.and(
            Filters.eq("_id", "SKU-42"),
            Filters.eq("revision", 7),
            Filters.gte("available", 1)
        );

        var mutation = Updates.combine(
            Updates.inc("available", -1),
            Updates.inc("revision", 1)
        );

        assertEquals(
            1L,
            orders.updateOne(predicate, mutation).getModifiedCount()
        );

        // A stale request expecting revision 7 cannot decrement again.
        assertEquals(
            0L,
            orders.updateOne(predicate, mutation).getMatchedCount()
        );

        Document latest =
            orders.find(Filters.eq("_id", "SKU-42")).first();

        assertNotNull(latest);
        assertEquals(0, latest.getInteger("available"));
        assertEquals(8, latest.getInteger("revision"));
    }
}
```

### 8.1. What the Unique Index Test Proves

- The Java driver connects to a real containerized MongoDB instance.
- Compound unique index creation succeeds.
- The server enforces uniqueness across two documents sharing `(tenantId, operationId)` despite different `_id` values.
- The driver throws a real duplicate-key exception rather than a mocked exception.
- Only one document persists for that tenant fixture.

### 8.2. What the Atomic Decrement Test Proves

- Filter and update on one document execute as one atomic document mutation per engine contract.
- A second attempt targeting stale revision 7 fails to match once revision increments.
- Final values equal `available=0` and `revision=8`.

**Note:** it does **not** prove two requests with **distinct operation IDs** preserve invariants across multi-document workflows, nor does it prove retrying the same command after timeout yields an idempotent result—you need an operation ledger, transaction, or recovery protocol for that.

### 8.3. What Neither Test Proves

- Production MongoDB authentication and TLS.
- Failover in a 3-node replica set.
- Unique index builds over pre-existing duplicate data.
- Retries across network partitions.
- Cross-shard transactions.
- Read concern and replica lag behavior.
- Performance under heavy load.
- Service account RBAC permissions.
- Backup/restore behavior over deleted records.

An integration test proves behavior **only within the test’s exact configuration and conditions**, never universally.

### 8.4. Why Real Unique Indexes Beat Fake `containsKey`

A fake running:

```java
if (!map.containsKey(key)) {
    map.put(key, value);
}
```

races if two threads check before putting. Real database unique indexes enforce uniqueness atomically at the storage authority. Even when a fake uses `putIfAbsent`, you still need integration tests proving **the schema index actually exists in the real DB environment**.

## 9. Spinning Up a Container Is Not Enough: Verify Real DB Config

Tests hitting a real engine while **omitting critical production settings** still create a false sense of security.

### 9.1. Indexes

Tests should verify:

- Does the unique index exist?
- Does the compound index follow exact field ordering?
- Do sparse/partial index options alter uniqueness?
- Are TTL indexes created?
- Are indexes ready before tests start?
- Do queries still use indexes efficiently at scale?

A test over 10 documents never predicts which index the planner chooses across 10 million documents.

### 9.2. Collation and String Comparison

Case sensitivity, locale rules, Unicode normalization, and sort order can differ from Java `String.equals` or `Collator`. Verify email uniqueness and sorting against actual database collation and normalization rules.

### 9.3. Null, Missing, and Empty

NoSQL stores often distinguish:

- Missing field.
- Explicit `null` field.
- Empty string.
- Empty array.
- Mismatched type (e.g., number vs string).

Fake POJOs often collapse all of these into Java `null` or defaults, masking query discrepancies against the server.

### 9.4. Numeric Types and Precision

`Document("amount", 100)` writes a different BSON numeric type than `Document("amount", 100L)`. Drivers map numbers to `Integer`, `Long`, or `Decimal128` based on persisted encoding. Monetary values need an explicit representation, currency, and rounding contract.

### 9.5. Time and Timezones

- Java `Instant`, `LocalDateTime`, and `OffsetDateTime` carry different semantics.
- Timestamp persistence generally standardizes on UTC.
- TTL indexes purge via background sweeps rather than deleting instantaneously at the exact expiration second.
- Client clocks diverge from server clocks.
- Range queries interact with DST and timezones.

Do not test solely with neat midday UTC timestamps; test boundaries explicitly.

### 9.6. Nested Arrays and Query Semantics

Engine “array contains” operators can behave quite differently from Java `equals` checks, and compound/multikey indexes carry strict restrictions. Seed explicit nested fixtures with missing and `null` fields.

## 10. Testing Java ↔ NoSQL Serialization and Codecs

A test mocking the repository to return `Order` skips the entire pipeline:

```text
Java Order
  -> codec / serializer
  -> driver wire protocol
  -> database persisted fields
  -> query response
  -> codec / deserializer
  -> Java Order
```

### 10.1. Fields Worth Testing Explicitly

| Field Type | Risk |
|---|---|
| `UUID` | Binary subtype, string encoding, provider formatting |
| `Instant` | Millisecond vs nanosecond truncation and timezone |
| `BigDecimal` | `Decimal128` vs string vs double precision, rounding |
| `enum` | Renaming enum constants breaks persisted records |
| `null` | Missing field vs explicit `null` |
| `List<T>` | Mixed element types, ordering, generic codecs |
| `Map<String, ?>` | Field-name restrictions and illegal key chars |
| `boolean` | Default `false` when primitive field is absent |
| Nested objects | Schema evolution and unknown fields |
| IDs | `ObjectId` vs string vs stable business ID |
| Binary payloads | Size caps, encoding, compression |

### 10.2. Round-Trip Tests Miss Symmetric Bugs

A buggy codec might encode money as `double` and decode it back to `BigDecimal` without noticing precision loss on tiny fixtures. Inspect **persisted physical representations** directly via raw driver documents rather than relying solely on Java object equality.

### 10.3. Legacy and New Schema Versions

Production retains old documents for years. Seed schema v1 documents:

```json
{
  "_id": "O42",
  "schemaVersion": 1,
  "totalPrice": 120000
}
```

and test that v2 readers/upcasters read and update them safely without corrupting legacy fields.

### 10.4. Never Assert Arbitrary JSON Field Order

JSON object key order carries no business meaning unless mandated by contract. Compare canonical parsed fields or structural equality instead of brittle raw string matching.

## 11. Transaction Tests: Real Engine Yet Topology Still Matters

A mock running:

```text
save(order)
decrement(stock)
return success
```

simply pretends both are atomic.

Real engines vary:

- Atomic only within one document/item.
- Bounded multi-item transactions with strict item/partition caps.
- Requiring replica sets or specific deployment modes.
- Enforcing transaction timeouts and write conflicts.
- Triggering driver retries or unknown commit outcomes.

### 11.1. Multi-Write Transaction Scenario

Pseudocode:

```text
BEGIN TRANSACTION
  INSERT operation(op=R42)
    condition not_exists
  UPDATE inventory(SKU42)
    condition available>=1
    decrement available
  INSERT reservation(R42)
COMMIT
```

Integration tests must verify:

1. With sufficient stock, all three effects persist.
2. When stock is zero, zero partial effects commit.
3. Two concurrent reservations with different IDs never oversell.
4. Retrying the same ID never deducts stock twice.
5. Unknown commits reconcile cleanly via the operation ledger.
6. Transaction callbacks trigger no duplicate external side effects.

### 11.2. Single-Node Replica Set Container != Production Cluster

A single-node container validates transaction APIs and local atomicity. It does not prove behavior under:

- Primary network isolation.
- Replication lag.
- Mid-commit elections.
- Cross-shard transactions.
- Availability zone loss.

Complement single-node tests with topology-accurate or staging suites.

### 11.3. Never Guess Isolation Levels

Having transactions does not mean isolation equals serializable or reads are linearizable. Write tests specifically targeting domain anomalies (lost update, write skew, phantom, stale read) against real engine guarantees.

## 12. Concurrency Tests: Distinct Requests vs Retried Requests

Two fundamentally different scenarios:

**Same logical operation ID replayed:**

```text
R42 attempt A
R42 attempt B
```

Goal: at most one business effect.

**Two distinct logical operations contending for scarce capacity:**

```text
R42 reserve 1 seat
R43 reserve 1 seat
available seats = 1
```

Goal: at most one reservation succeeds.

### 12.1. Invariants to Assert

\[
confirmedReservations\le initialAvailable
\]

\[
stockFinal=stockInitial-\sum confirmedQuantities
\]

measured against authoritative committed states and any valid cancellations/refunds.

### 12.2. Concurrent Contention Must Actually Overlap

Use barriers like `CountDownLatch` so worker threads launch simultaneously. Even then, running once **never proves race freedom** across all thread interleavings.

### 12.3. Iterate Across Seeds and Interleavings

Run multiple iterations with varied request mixes, injected faults, and resource contention—keeping durations bounded so CI stays responsive.

### 12.4. Never Count Only HTTP 2xx Responses

After a dropped ACK, a write can commit while the client observes a timeout. Always check the authoritative ledger/database state before counting committed operations.

## 13. Testing Lost ACKs, Timeouts, and Unknown Commit Outcomes

Unit mocks typically do:

```java
when(repository.save(any())).thenThrow(new TimeoutException());
```

This tests exception handling without distinguishing timeouts **before vs after commit**.

### 13.1. Two Distinct Fault Points

**Before DB commit:**

```text
Client -> API -> [network fails] -> DB never receives write.
```

**After DB commit, before ACK:**

```text
Client -> API -> DB commits
                   -> [response lost]
Client sees timeout.
```

The application may recover identically—**same logical ID, lookup or idempotent retry**—yet tests must simulate both fault windows.

### 13.2. Fault-Injection Proxies

In system integration tests, placing a **network proxy** (e.g., Toxiproxy) between driver and DB injects real latency, resets, and bandwidth caps. Keep in mind dropping a socket alone does not inherently guarantee the drop happened *after* commit; use server logs, commit hooks, or deterministic markers to confirm post-commit drops.

### 13.3. Exercising the Operation Ledger

```text
R42:
  status=COMMITTED
  resultId=RSV42
```

When the client times out and retries `R42`, the ledger resolves the prior outcome without creating a duplicate reservation.

### 13.4. Test External Side Effects Independently

A database commit for a payment intent does not prove the payment provider only charged once. Test provider sandbox idempotency contracts, duplicate webhooks, and reconciliation paths separately.

## 14. Reusable Repository Contract Tests for Fakes and Real Adapters

Given:

```java
interface KeyValueStore {
    boolean createIfAbsent(String key, String value);
    String get(String key);
}
```

An abstract contract test defines shared behavior:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

abstract class KeyValueStoreContractTest {
    abstract KeyValueStore newStore();

    @Test
    void createIfAbsentDoesNotOverwrite() {
        KeyValueStore store = newStore();

        assertTrue(store.createIfAbsent("K1", "first"));
        assertFalse(store.createIfAbsent("K1", "second"));
        assertEquals("first", store.get("K1"));
    }
}
```

Concrete subclasses supply either the fake or the real containerized adapter.

### 14.1. Contracts Must Be Explicit

If production accepts empty strings while the fake rejects them, the contract suite must capture that rule. If the real adapter has TTLs or eventual reads, a shared `get()` promising “immediately latest” misrepresents reality.

### 14.2. When Should Contracts Diverge?

For engine-specific capabilities:

- Strongly consistent vs eventual reads.
- Multi-region replication.
- Cross-item transactions.
- Server-side TTL sweeps.
- Full-text search scoring.
- Query planner execution.

write **capability-specific integration tests** instead of forcing an in-memory fake to mimic everything.

## 15. Real Redis vs In-Memory Fake

Redis commonly backs caches, rate limiters, distributed leases, and queues.

A Java `Map` stores key-value pairs, whereas real Redis enforces:

- Commands such as `SET NX PX`, `INCR`, `HSET`, `EXPIRE`, and `TTL`.
- Atomic Lua scripts and `MULTI`/`EXEC` constraints.
- Byte/string serialization encodings.
- Lazy and active server-side expiration.
- Memory eviction policies.
- Pub/Sub, Streams, and consumer groups.
- Persistence (RDB/AOF) and replication/failover.
- Redis Cluster hash slots and cross-slot rules.
- Socket timeouts, reconnects, and connection pooling.

### 15.1. Rate-Limit Counter

A fake:

```java
int count = map.getOrDefault(key, 0) + 1;
map.put(key, count);
```

fails to test atomic Redis `INCR` alongside concurrent clients and TTL lifecycles.

### 15.2. Fragile TTL Assertions

Wrong:

```java
Thread.sleep(1000);
assertNull(redis.get("K1"));
```

With a 1-second TTL, sleeping 1 second races against OS scheduling and network jitter, plus lazy/active expiration mechanics.

Prefer **bounded eventual assertions** verifying expiration semantics over a safe deadline rather than asserting millisecond-exact eviction.

### 15.3. Redis Container Lock Tests Do Not Prove Distributed Fencing

`SET NX PX` verifies single-primary lease acquisition, yet an old worker paused by GC past TTL can still overwrite downstream MongoDB records. Prove end-to-end safety with **target-side fencing tokens** or idempotent operations.

### 15.4. Redis Cluster

A single Redis container never catches `CROSSSLOT` errors caused by multi-key commands spanning separate hash slots. If production runs Redis Cluster, run at least one suite against a real Redis Cluster topology.

## 16. DynamoDB Local vs Managed DynamoDB

**DynamoDB Local** is valuable for exercising the Java AWS SDK, table schemas, key queries, condition expressions, and basic transaction flows. Still, it is **not** a miniature replica of the managed cloud service.

### 16.1. What Works Well Locally

- SDK endpoint overrides.
- Put/Get/Query/Scan within supported features.
- Key schemas and most condition expressions.
- `AttributeValue` serialization.
- Basic `TransactWriteItems` flows.
- Partition/sort-key query logic.
- Application mapping and contracts.

### 16.2. What Requires Managed-Service Testing

- IAM policies and role assumptions.
- TLS, VPC endpoints, and network ACLs.
- Service quotas and throughput throttling.
- Provisioned and on-demand capacity modes.
- Adaptive capacity and hot partitions.
- Global Table replication and conflict modes.
- PITR and backups.
- Real background TTL sweeps and DynamoDB Streams.
- Latency and errors under real multi-tenant load.
- Cross-region failover and operational limits.

Never conclude from green DynamoDB Local tests that production can never hit `ProvisionedThroughputExceededException` or hot partitions.

### 16.3. AWS SDK for Java 2.x Local Endpoint Example

Configuration sketch:

```java
import java.net.URI;
import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

DynamoDbClient dynamo = DynamoDbClient.builder()
    .endpointOverride(URI.create("http://localhost:8000"))
    .region(Region.US_EAST_1)
    .credentialsProvider(
        StaticCredentialsProvider.create(
            AwsBasicCredentials.create("dummy", "dummy")
        )
    )
    .build();
```

`localhost:8000` is purely **illustrative** if bound locally; in Testcontainers/CI, substitute dynamic host and mapped port. `dummy` credentials belong **strictly to local emulators**, never production.

Against managed staging, remove fake `endpointOverride` and hardcoded credentials; use standard IAM credential chains and least-privilege roles.

### 16.4. Never Expect Exact-Second Local TTL Deletion

TTL behavior differs between emulators and the managed service, and even managed DynamoDB deletes expired items asynchronously without exact-second guarantees. Test that queries tolerate expired-yet-unpurged items if strict timing matters.

## 17. Real Cassandra vs Map Query Mocks

Cassandra introduces partitioning, consistency levels, clustering keys, tombstones, LWTs, and compaction. A fake Java Map misses:

- CQL type compatibility.
- Partition key and clustering ordering.
- Query restrictions (`ALLOW FILTERING`) and secondary indexes.
- Paging state tokens.
- TTLs and tombstones.
- Batch semantics.
- Async and reactive driver execution.
- Session and prepared-statement lifecycles.
- Multi-datacenter consistency (`LOCAL_QUORUM`).
- Replication and repair.

### 17.1. Sample CQL Schema

```sql
CREATE TABLE orders_by_customer (
    tenant_id text,
    customer_id text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_minor bigint,
    PRIMARY KEY (
        (tenant_id, customer_id),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

A fake easily returns “all orders by customer” regardless of filter order, whereas real Cassandra rejects invalid predicates or exposes `ALLOW FILTERING` anti-patterns immediately.

### 17.2. LWT Differs from Normal Writes

```sql
INSERT INTO order_claims (
    tenant_id, operation_id, status
) VALUES (
    't17', 'create-O42', 'COMMITTED'
)
IF NOT EXISTS;
```

Real integration tests verify `[applied]` columns, driver results, and contention behavior instead of fake `containsKey`.

### 17.3. Single-Node Cassandra Does Not Test Multi-Node Quorum

Single-node containers catch CQL, codec, and driver bugs, yet fail to prove:

- `CL=QUORUM` resilience when replicas drop.
- Read repair and consistency under partitions.
- Cross-datacenter replication.
- Compaction and repair under load.
- Token ring rebalancing.

Separate **CQL compatibility tests** from **distributed topology tests**.

## 18. Real MongoDB Container vs Production Deployments

Containerized MongoDB runs the real database engine, with important distinctions:

### 18.1. Standalone vs Replica Set

Transactions and change streams require replica sets. A standalone MongoDB instance behaves differently from a replica set; match your container mode to tested features.

### 18.2. Read / Write Concerns

Default driver settings in tests may differ from production `majority`/`linearizable` concerns or read preferences. Explicitly configure and assert required concerns whenever invariants depend on them.

### 18.3. Sharding

A single replica-set container fails to catch:

- Missing shard keys.
- Scatter-gather fan-out queries.
- Cross-shard transactions.
- Hot shards from monotonic range keys.
- Shard-key immutability or migration limits.
- Zone-aware routing differences.

Verify sharding rules in sharded test clusters or staging.

### 18.4. Search / Indexes

Dedicated search features such as MongoDB Atlas Search or cloud-managed capabilities may not exist in standard MongoDB Community images.

## 19. Consistency, Transaction, and Error-Semantic Skew

In-memory fakes make every read instantaneous:

```text
write(key,v2)
read(key) -> v2
```

In eventual read paths:

```text
write to leader/source -> ACK
read from lagging replica -> v1
```

That stale read **may be completely legal** under eventual consistency. Align test assertions with the API contract:

- Where read-your-writes is promised, configure matching session/routing/consistency or authoritative fallback.
- Where eventual reads are expected, use bounded polling or watermark checks.
- Where linearizable reads are required, test the exact linearizable primitive rather than assuming single-node behavior generalizes.

### 19.1. Bounded Polling Instead of Blind Sleeps

Helper pattern:

```java
static void awaitUntil(
        java.time.Duration timeout,
        java.util.function.BooleanSupplier condition
) {
    long deadline =
        System.nanoTime() + timeout.toNanos();

    while (System.nanoTime() < deadline) {
        if (condition.getAsBoolean()) {
            return;
        }
        try {
            Thread.sleep(50);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new AssertionError(
                "Interrupted while awaiting condition",
                interrupted
            );
        }
    }

    throw new AssertionError(
        "Condition did not become true before deadline"
    );
}
```

This **minimal polling sketch** omits fine-grained exception handling. Libraries like Awaitility handle transient vs fatal exceptions cleanly—never swallow permission or schema errors as “still waiting for eventual consistency”.

### 19.2. Never Use Eventual Assertions for Strict Atomic Invariants

If two reservations both succeed initially and background reconciliation cancels one later, waiting only until final count equals 1 hides the invariant violation: two customers already received ACKs!

Assert **full operation outcome histories** and emitted side effects, not merely final document counts.

## 20. Connection Pooling and Resource Lifecycles

Mocks never open TCP sockets or manage pools. Real Java drivers manage:

- Pool sizes.
- Connection setup timeouts.
- Socket/read timeouts.
- Server-selection timeouts.
- Idle connection eviction.
- DNS discovery and topology updates.
- Credential refreshes.
- Heartbeats.
- Reactive/backpressure queues.
- Thread and event-loop lifecycles.

### 20.1. Never Create a Client per Request

Anti-pattern:

```java
public Order load(String id) {
    try (var client = MongoClients.create(uri)) {
        return query(client, id);
    }
}
```

creating a full client and pool per request adds severe overhead and fails under concurrency. Manage `MongoClient`/SDK clients at application scope, closing at shutdown, while keeping sessions/transactions short-lived.

### 20.2. Verify Pool Startup and Shutdown in Integration Tests

- Client initializes its pool cleanly.
- On shutdown, clients and sessions close cleanly.
- No threads or pools leak across runs.
- Concurrent requests reuse the shared client instead of spawning 100 pools.
- Broken sockets recover per driver configuration.

### 20.3. Be Careful with Static Clients Across Tests

Reusing one static client saves startup time, yet can share connection/cache state between tests. Isolate data per namespace and avoid mutating global client configuration inside individual tests.

### 20.4. Pool Exhaustion Tests

Drive concurrency above `maxPoolSize` and observe queue waits, acquire timeouts, and backpressure. Instant-return mocks hide pool starvation entirely.

## 21. Security: Local Tests Easily Mask Misconfiguration

Local test engines commonly run without authentication or TLS, whereas production enforces:

- DB credentials or IAM roles.
- Private CA certificates.
- Mutual TLS (mTLS) client certs.
- SASL, Kerberos, or OIDC.
- Secret rotation.
- VPCs, firewalls, and security groups.
- Least-privilege RBAC.
- Audit logging.
- In-transit encryption.
- Strict tenant isolation.

### 21.1. Two Security Test Tiers

**Local container:** focus on queries, indexes, schemas, plus targeted auth/TLS container tests when warranted.

**Secure staging:** verify real service accounts can access only allowed collections/tables, validate real TLS hostnames/certs, and test credential rotation and reconnects.

### 21.2. Tests Should Fail on Invalid Certificates

Disabling TLS certificate validation in tests and reusing that config in production creates a critical vulnerability. Never install an insecure trust-all manager as a default or CI shortcut.

### 21.3. Keep Secrets Out of Code and Logs

Use secret managers or CI secret injection with short-lived, least-privilege test credentials. Scrub passwords, tokens, and PII from test logs.

### 21.4. Tenant Isolation Is an Integration Concern

Two tenants share `orderId=O42`. A query:

```text
findById("O42")
```

missing a `tenantId` predicate leaks another customer’s record. Single-tenant mocks miss this bug. Seed **multiple tenants with colliding business IDs** in integration tests and verify reads, updates, and deletes remain strictly tenant-scoped.

## 22. Document Test Environment Configuration Explicitly

Every integration suite should specify:

```text
DB engine:
  product/version/image digest

Driver:
  Java runtime/version
  SDK/driver version

Topology:
  single node / replica set / cluster
  replication factor / zones

Consistency:
  write concern / read concern / CL

Security:
  auth/TLS enabled?
  test credentials scope?

Data:
  indexes, schema migration version
  seed dataset size

Faults:
  none / latency / disconnect / failover

Assertions:
  business outcomes, count, invariants
```

### 22.1. Never Pretend Custom Fakes Equal Production

If production uses transactions, fakes should reflect contract semantics locally while real engines confirm true transaction behavior. If production uses eventual reads, a strongly consistent fake helps domain tests without proving production read-your-writes.

### 22.2. Functional Data Size Need Not Match Production Everywhere

Functional integration suites can run cleanly on 10–100 records. Separate performance, index-plan, and rebalance suites require production-representative sizes and key distributions.

### 22.3. Separate Engine Contracts from Environment-Dependent Behavior

A duplicate-key error code is an engine contract; 50 ms latency is an environment property. Avoid flaky `assertTrue(latency < 10ms)` checks on shared CI runners outside dedicated controlled benchmark environments.

## 23. Match “Realness” Level to the Risk Under Test

Not every integration test needs a miniature production cluster. Map **risk → test environment**:

| Risk | Appropriate Test Environment | Why |
|---|---|---|
| POJO/JSON/BSON mapping bugs | Real engine container | Exercises true driver codecs |
| Missing index or wrong unique key | Real engine container | Server actually enforces indexes |
| CQL query breaking partition rules | Cassandra container | Real CQL query restrictions apply |
| Wrong DynamoDB `ConditionExpression` | DynamoDB Local, then key managed tests | Emulators catch syntax; managed confirms cloud parity |
| Cloud IAM denials | Managed staging | Emulators rarely enforce full IAM |
| TLS certificate rotation | Secure staging | Needs real certs, trust chains, and lifecycles |
| Redis Cluster hash slots | Redis Cluster suite | Standalone Redis ignores cross-slot errors |
| Cross-shard transactions | Sharded cluster | Single-node hides shard coordination |
| Quorum under partition | Multi-node cluster + fault injection | Needs multiple replicas and quorums |
| Managed service throttling | Real cloud staging | Emulators lack true capacity policies |
| High-cardinality index performance | Representative benchmark dataset | Tiny fixtures mislead query planners |
| Background TTL / deletes | Real engine + bounded eventual checks | Timing is non-deterministic |
| Lost ACK after commit | Fault-injection proxy + ledger | Mock exceptions miss commit boundaries |
| Primary-failover reconnects | Multi-node failover test | Exercises real topology discovery |
| Data residency, privacy, and grants | Secure staging / audit | Beyond driver API responses |

### 23.1. A Pragmatic Rule of Thumb

- **Fastest feedback:** unit tests + fakes for persistence-free logic.
- **Reliable DB command verification:** real-engine containers.
- **Reliable deployment verification:** staging with real auth, TLS, topology, and managed services.
- **Reliable resilience verification:** fault and chaos suites.
- **Reliable SLA verification:** representative load/capacity benchmarks.

Whenever an invariant is tested only on a fake, never let green unit tests diminish the need to verify against the real authority.

### 23.2. Code Coverage Is Not Failure-Mode Coverage

A thousand unit tests can miss one critical failure window:

```text
DB commit succeeded.
ACK lost.
Client retried.
Business side effect duplicated.
```

Enumerate critical failure modes and assign targeted tests instead of chasing line-coverage percentages alone.

## 24. Organizing Testcontainers Lifecycle for Speed and Isolation

Testcontainers executes:

1. Select image.
2. Start container.
3. Wait for readiness/health.
4. Expose dynamic endpoints.
5. Connect Java driver.
6. Create schemas and fixtures.
7. Execute tests.
8. Clean up and dispose.

### 24.1. Container per Test Method?

Starting a fresh database per test method guarantees isolation at heavy time cost. A common sweet spot is **one container per test class**, with each test method using a unique database or tenant namespace (as in the MongoDB example).

### 24.2. Container per Test Suite?

Faster still, provided you manage:

- Namespace isolation.
- Schema migrations.
- Connection pool hygiene.
- Parallel test data separation.
- Cleanup after aborted runs.
- Resource contention.
- Order-independent setup.

Do not enable reusable container mode blindly in multi-job CI if state leaks between runs; align reuse strictly with version guidance and security policy.

### 24.3. Readiness Is Not Just “Open TCP Port”

An open TCP port does not prove the database has:

- Joined the cluster.
- Elected a primary.
- Built indexes.
- Applied migrations.
- Become ready for required commands.

Configure readiness wait strategies checking real engine readiness (e.g., ping, primary election, API health) rather than hardcoding `Thread.sleep(10_000)`.

### 24.4. Pin Image Digests When Strict Repeatability Is Required

Mutable tags like `redis:7.2` still update upstream. Where strict reproducibility is required, pin immutable image digests under a managed dependency-update process.

### 24.5. Resource Limits

CI runners have finite RAM and CPU. Launching 20 MongoDB/Cassandra containers concurrently triggers OOM kills and flaky timeouts unrelated to code bugs. Cap test parallelism and watch runner headroom.

### 24.6. Network Names and Host Mapping

- Tests running on the host: use `container.getHost()` + `getMappedPort(...)`.
- Tests running inside another container: use shared Docker network aliases.
- Never point one containerized app at `localhost` expecting to reach a separate DB container lacking shared network namespaces.

### 24.7. Guarded Test-Data Cleanup

On staging databases shared across teams, restrict cleanup strictly to the test run’s assigned prefix/tenant ID, with hard guards blocking `dropDatabase` against non-test environments.

## 25. JUnit 5 + Redis Container Example for Command Semantics

This example uses Testcontainers `GenericContainer` and a Jedis-style API. Pin compatible project versions; Jedis constructors and pooled client APIs can vary across major releases.

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import redis.clients.jedis.JedisPooled;
import redis.clients.jedis.params.SetParams;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class RedisCommandIntegrationTest {
    @Container
    static GenericContainer<?> redis =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.2-alpine")
        ).withExposedPorts(6379);

    @Test
    void setNxProtectsClaimOnOneRedisPrimary() {
        String host = redis.getHost();
        int port = redis.getMappedPort(6379);

        try (JedisPooled jedis = new JedisPooled(host, port)) {
            String key = "it:claim:R42";

            String first = jedis.set(
                key,
                "worker-A",
                SetParams.setParams().nx().px(10_000)
            );

            String duplicate = jedis.set(
                key,
                "worker-B",
                SetParams.setParams().nx().px(10_000)
            );

            assertEquals("OK", first);
            assertNull(duplicate);
            assertEquals("worker-A", jedis.get(key));
        }
    }
}
```

### 25.1. What Does This Test Prove?

It verifies `SET key value NX PX` executes on **a single Redis server** with expected semantics, and the Java client encodes/decodes commands cleanly under that configuration.

### 25.2. What Does It Not Prove?

- Claim survival across asynchronous primary failover.
- Stale Worker A pausing cleanly when its TTL expires.
- External MongoDB/payment targets rejecting stale workers.
- Monotonically increasing fencing tokens from `SET NX`.
- Identical behavior for multi-key Lua scripts in Redis Cluster.
- Millisecond-exact TTL removal.

If distributed locks protect external state, pair them with **target-side fencing/CAS** or stronger protocols. Never cite a `SET NX` test as proof that two writers can never overlap.

### 25.3. Additional Replay and TTL Tests

Consider testing:

- `INCR` invoked twice increments by 2.
- Repeating `SET` with an identical value leaves value unchanged.
- Repeating `SET EX` shifts key expiration.
- `EXPIRE` and `TTL` honor time limits.
- Lua compare-and-delete refuses to delete another owner’s lock.
- Multi-key scripts respect Redis Cluster hash-slot rules.

Precisely these differences explain why a `Map` fake cannot serve as an oracle for Redis semantics.

## 26. Testing TTLs: Don’t Just Watch the Clock

TTLs often confuse teams because “logically expired” and “physically deleted” do not happen simultaneously.

### 26.1. Three Distinct Moments

1. **No longer readable:** expired items disappear from valid read APIs.
2. **Physically reclaimed:** background sweeper frees storage.
3. **Deletion event emitted:** streams/CDC publish the expiration notice.

Timings vary by engine, managed tier, and secondary indexes.

### 26.2. Minimum TTL Test Design

- Seed records with a realistic short TTL.
- Confirm visibility before expiration where contract permits.
- Poll within a bounded deadline until reads stop seeing the item.
- Never assert instantaneous physical disk deletion at the exact second.
- Test deletion event streams separately if workflows depend on them.
- Never rely on TTL alone as a durable financial or uniqueness guard.

### 26.3. Inject `Clock` for Domain Logic, Use Real Engines for TTL Semantics

When Java computes business expiration (e.g., “expires after 30 minutes”), inject `Clock` for deterministic unit tests:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class ExpirationPolicy {
    private final Clock clock;

    public ExpirationPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant createdAt) {
        return !Instant.now(clock).isBefore(
            createdAt.plus(Duration.ofMinutes(30))
        );
    }
}
```

In integration tests, still verify timestamp serialization, server-side TTL behavior, and read semantics. **A fake `Clock` governs Java logic only—never the container’s clock or background sweeper.**

## 27. Testing Optimistic Concurrency and Lost Updates

Two clients read order version 7. A transitions to `PAID`, B transitions to `CANCELLED`.

Without a version condition in the update:

```text
A: SET status=PAID
B: SET status=CANCELLED
```

B silently overwrites A; sequential fakes never trigger that interleaving.

### 27.1. CAS with `version`

```text
UPDATE order
WHERE id=O42 AND version=7
SET status=PAID, version=8
```

Once A commits, B’s update expecting version 7 must fail or enter conflict resolution per contract.

### 27.2. Concurrent Integration Test Pattern

Pseudocode:

```java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch go = new CountDownLatch(1);

// Two tasks wait on the same gate to maximize contention.
Callable<Boolean> pay = () -> {
    ready.countDown();
    go.await();
    return repository.updateIfVersion(
        tenantId, orderId, 7L, paidOrder
    );
};

Callable<Boolean> cancel = () -> {
    ready.countDown();
    go.await();
    return repository.updateIfVersion(
        tenantId, orderId, 7L, cancelledOrder
    );
};

// Run both tasks in an ExecutorService with >=2 workers,
// await ready, release go, collect both outcomes, and verify:
//   successfulUpdates == 1
//   authoritative order.version == 8
//   status matches the winning writer's state.
```

This is a structural sketch rather than a complete compilable class. Always run with timeouts and executor shutdown cleanup so worker threads never leak.

### 27.3. When Both Concurrent Updates Should Merge?

Some domains merge rather than picking one winner (such as accumulating two telemetry deltas). CAS prevents lost updates while requiring retry against fresh state or commutative/CRDT types. Tests must reflect **business semantics**, not force “one writer wins” when both inputs matter.

### 27.4. Testing Transaction Write Skew

When invariants span multiple records, single-record CAS is insufficient. Two transactions modifying distinct records based on overlapping reads can both commit under snapshot isolation. Add dedicated write-skew tests matching your isolation guarantees.

## 28. Idempotency: Storage Primitives Alone Do Not Guard Whole Workflows

Consider a service workflow:

```text
1. INSERT order O42
2. DECREMENT inventory
3. PUBLISH OrderCreated
4. SEND email
```

A mock checking `verify(orderRepository).insertOne(...)` says nothing about failures mid-workflow.

### 28.1. Testing Stable Operation IDs

When the same logical request arrives twice:

```text
operationId = "create-O42-v1"
```

Verify:

- Same key + identical payload → identical business result.
- Same key + different payload → conflict error.
- Two concurrent attempts → one business effect.
- Crash after claiming key but before side effects → safe recovery.
- DB commits, ACK lost → retry creates no duplicate order.
- Broker redelivery → zero duplicate downstream effects.

### 28.2. Operation Ledger

Sample ledger record:

```json
{
  "tenantId": "t17",
  "operationId": "create-O42-v1",
  "fingerprint": "sha256:<digest>",
  "state": "COMMITTED",
  "resultId": "O42"
}
```

must share the required atomicity boundary with the business mutation. Whenever ledger and business record live in separate stores, integration tests must simulate crashes right between those two writes.

### 28.3. Outbox and Inbox

- **Outbox:** commits business state and event intent atomically; publisher safely retries.
- **Inbox / dedup:** consumers process each event ID once per effect contract.
- **Never** assume an outbox guarantees the broker delivers every event strictly once.
- **Never** treat a broker ACK as proof the downstream database committed if the consumer ACKed out of order.

### 28.4. Single-JVM Testing Is Insufficient

If deduplication relies on `synchronized` or a local `ConcurrentHashMap`, two separate API instances still double-apply. Integration tests driving two independent clients/processes expose single-JVM illusions immediately.

## 29. Fault Injection: Verify Recovery Paths, Not Just Happy Paths

Faults can disrupt networks in distinct ways:

- Blocking new connections.
- Severing active TCP sockets.
- Injecting high latency.
- Throttling bandwidth.
- Dropping packets.
- Pausing containers or processes.
- Killing and restarting nodes.
- Isolating a replica from quorum.
- Halting the broker between publish and ACK.
- Dropping responses specifically *after* DB commits.

These are not interchangeable.

### 29.1. Toxiproxy or Network Proxies

Testcontainers supports proxy integrations (depending on version) letting Java connect through a proxy to inject latency, resets, or bandwidth toxics.

**Strength:** reproduces real driver transport errors.

**Limitation:** closing sockets alone does not prove whether the write committed beforehand; verify authoritative DB state and operation ledgers.

### 29.2. Pass / Fail Matrix

| Fault | Expected Safety Invariant | Additional Checks |
|---|---|---|
| Socket severed before send | Zero business effects if never delivered | Retry with same ID |
| Socket severed after commit | No duplicate side effect | Unknown outcome reconciliation |
| Primary election | No divergent committed states per contract | Driver retry and primary rediscovery |
| Follower lag | API never promises fresher reads than delivered | Read routing and session tokens |
| Broker redelivery | Consumer deduplicates side effects | Inbox / ledger |
| Duplicate HTTP requests | One logical operation executed | Atomic claim |
| DB restart during index build | Never serve unready schema/data | Migration state check |
| Redis lock TTL expires | Stale worker blocked at target | Fencing check |
| CDC lag | Read model stays within lag SLO or degrades cleanly | Watermarks / reconciliation |
| Cloud `429` / throttling | Backoff + jitter prevent retry storm | Latency / error budgets |

### 29.3. Separate Safety from Availability

A minority partition rejecting writes may be **exact expected correctness** when preserving consistency. Never mark a test “failed” solely because requests stopped returning 2xx during a network partition if the contract mandates fail-closed safety.

### 29.4. Restarts Do Not Substitute for Partitions

Killing a process differs sharply from a live process partitioned from quorum or experiencing asymmetric reachability. Split-brain and stale-lease bugs often surface only under partial network reachability.

## 30. Multi-Node, Replication, and Failover Testing

A single-node container runs real engine code, yet **cannot validate guarantees grounded in replication or quorum**.

### 30.1. Replica Sets

A sound failover test:

1. Spins up a multi-member topology matching target deployment/version.
2. Discovers primaries via driver APIs rather than hardcoding hostnames.
3. Sends writes using required write concerns.
4. Cuts connectivity or steps down/stops the primary cleanly.
5. Awaits election within an explicit condition and deadline.
6. Verifies driver reconnects and topology refresh.
7. Reconciles ACKed writes alongside unknown outcomes.
8. Restores the stopped member and checks data plus retry outcomes.

### 30.2. Sharded Clusters

Test shard keys, targeted queries vs scatter-gather, hot partitions/ranges, chunk migrations, query/index limits, and cross-shard transactions. Never extrapolate cluster performance from 100 documents on one shard.

### 30.3. Consistency Levels

Cassandra `RF=1, CL=ONE` does not test `RF=3, CL=QUORUM` during partitions. Standalone MongoDB does not test automatic primary failover. Services with strong invariants need at least one suite aligned to real topology and consistency levels.

### 30.4. Asymmetric Networks

Process crashes differ from a process staying alive while reachable from clients yet cut off from quorum. Split-brain and stale-owner races often require network-partition fault injection rather than container restarts.

### 30.5. Safety Guards

Run chaos and failover strictly inside authorized environments. Tests must verify cluster ID, account, and environment tags before breaking networks, killing nodes, or wiping data—**failing closed** if anything resembles production.

## 31. Functional Integration Tests Are Not Performance Benchmarks

A test doing:

```text
INSERT 1 record
GET record
assertEqual(...)
```

proves basic functionality—not p99 under 100 ms across 100 million records.

### 31.1. Small Datasets Hide Real Bottlenecks

- Everything fits in RAM cache.
- Planners pick collection scans over indexes.
- Zero compaction or tombstone buildup.
- Zero hot shards.
- Zero write amplification or index lock contention.
- Zero realistic read/write concurrency.

### 31.2. Separate Performance Suites

Benchmarks require realistic datasets, access skew, warm-up/steady-state windows, read/write ratios, offered load profiles, payload sizes, tuned pools, realistic hardware, real indexes, matching consistency levels, and p95/p99/error tracking.

Never assert `assertTrue(queryLatencyMs < 20)` inside shared CI runners as an SLO test. Run performance verification in controlled dedicated environments with repeated sampling.

### 31.3. Inspect Query Plans Separately

Inspect `explain` plans and execution stats against real engines to catch scans, blocking sorts, scatter-gather fan-out, and unused indexes. Plan formats evolve across server releases; avoid fragile exact-string assertions over raw explain JSON.

## 32. Testing Migrations and Legacy Data

Production databases are never blank slates. Integration suites should test:

- Fresh database migrating up to current schema.
- N-1 schema migrating cleanly to N.
- Legacy v1 documents missing new fields read by v2 code.
- Legacy duplicate records blocking unique index builds.
- Re-running interrupted migrations after restarts.
- Mid-migration timeouts and safe recovery.
- Mixed old/new app versions running concurrently during rolling deploys.
- Dropping/renaming indexes without breaking active live queries.
- Restoring older backups while respecting tombstones/deletes.

### 32.1. Unique Index Migrations

A fake cannot reproduce an index build crashing on legacy duplicates. Seed a real collection with two documents sharing the unique business key, run the migration, and verify remediation/rollback logic.

### 32.2. Schema v1 / v2 Coexistence

If v1 wrote `totalPrice` while v2 writes `totalMinor` + `currency`, test backward readers, upcasters, mixed-version concurrent writes, and safe retirement criteria for the old field.

### 32.3. Non-Transactional Migrations

Many DDL and index operations do not participate in document transactions. Never assume schema changes roll back atomically—check your engine’s real migration guarantees.

## 33. Integrating Tests into CI Pipelines

Tiered strategy:

```mermaid
flowchart TD
    A["Commit/PR"] --> B["Unit + mocks"]
    B --> C["Repository contract tests"]
    C --> D["Real-engine Testcontainers"]
    D --> E["Build artifact"]
    E --> F["Secure staging tests"]
    F --> G["E2E / deployment checks"]
    G --> H["Scheduled load + failover"]
```

### 33.1. What Runs on Every Commit?

- Unit and domain invariant tests.
- Key driver, codec, index, and repository integration tests.
- Critical transaction and idempotency checks on real engines.

### 33.2. What Runs on Release?

- Staging IAM, TLS, and network connectivity.
- Deployment readiness and driver compatibility.
- Source/target consistency and read paths.
- Migrations over legacy-shaped data.
- Authentication and multi-tenant isolation checks.

### 33.3. What Runs on Schedule or Before Major Changes?

- Leader elections, partitions, and chaos drills.
- Load, capacity, and hot-key skew benchmarks.
- Backup, restore, and reconciliation drills.
- Major driver/server version matrix checks.

### 33.4. CI Runner Requirements

Testcontainers requires a compatible container runtime, image pull access, sufficient CPU/RAM/disk, open local networking, and container permissions. Use unique per-job resource names, guarded cleanup, and pinned image versions.

**Never fall back silently to mocks and report the same green coverage** when CI lacks Docker. Clearly mark missing infrastructure as `BLOCKED`/`SKIPPED` or route to Docker-capable runners.

### 33.5. CI Security

Use dedicated test credentials, least privilege, secret injection, and log masking. Never supply production connection strings to tests running `dropDatabase` or fault injection.

## 34. Verifying Java Connectivity in Staging

Connectivity spans multiple checkpoints:

```text
Configuration
  -> DNS / routing
  -> TLS handshake / CA validation
  -> Authentication
  -> Server selection / primary discovery
  -> Authorization
  -> Write / read / conditional update
  -> Commit / response
```

### 34.1. A `ping` Is Not Enough

A passing `ping` does not prove write or index privileges. Run an isolated canary inside a dedicated test namespace: insert, consistent read, conditional update, delete, and cleanup.

### 34.2. Never Touch Live Business Data

Canaries must never trigger real payments or emails. Redesign any health check carrying real external side effects.

### 34.3. Granular Failure Classification

- DNS / network routing.
- TLS certificate / hostname mismatch.
- Authentication failure.
- Authorization denial.
- Server selection / timeout.
- Connection pool exhaustion.
- Missing quorum / unavailable primary.
- Unique / conditional conflict.
- Unknown commit outcome.

Never flatten all of these into `DB_DOWN` when operations and retry policies need clear distinctions among retryable, permanent, and unknown states.

## 35. Flaky Tests: Common Sources of Noise

A **flaky test** passes or fails non-deterministically due to timing, shared state, environment contention, or races.

### 35.1. Fixed Sleeps

Wrong:

```java
Thread.sleep(200);
assertEquals("READY", loadState());
```

Slow CI runners easily miss fixed delays. Use bounded condition polling with explicit deadlines and failure diagnostics—while never masking strong-read violations behind eventual polling.

### 35.2. Shared Test IDs

Two tests writing `orderId=O42` concurrently into one shared database collide unpredictably. Use isolated IDs/namespaces and scoped cleanup.

### 35.3. Execution-Order Dependencies

`testUpdate()` must never rely on `testCreate()` running earlier. Each test initializes its own state or verifies a complete workflow self-contained.

### 35.4. TTL / Background Sweeps

Never assert physical key deletion at the exact TTL second. Test bounded read-visibility expiry contracts matching lazy/background server sweeps.

### 35.5. Overloaded CI Runners

Slow Cassandra/MongoDB startup from CPU/RAM starvation is not an adapter bug. Collect startup logs, limit concurrent containers, and size CI runners properly.

### 35.6. Retrying Whole Tests Until Green

Blind test retries bury real race conditions. Restrict retries strictly to genuine transient setup or explicit eventual conditions; diagnose underlying races rather than hiding them.

### 35.7. Post-Restart Bugs

Tests always starting fresh empty containers miss migration, schema-version, and tombstone bugs triggered on restarts against persisted volumes. Include a persistence-across-restart suite when stateful upgrades matter.

## 36. Test Data Must Reflect Real NoSQL Complexity

A handful of clean happy-path fixtures falls short. Seed:

- Two tenants sharing identical business IDs.
- Nulls, missing fields, empty strings, and empty lists.
- Vietnamese Unicode, diacritics, emojis, and special field names.
- Large integers, `Decimal128`/`BigDecimal`, and currency representations.
- UTC timestamps, offsets, leap days, and DST boundaries if relevant.
- Duplicate logical operation IDs.
- Concurrent clients racing on the same version.
- Low-cardinality and hot partition keys.
- Monotonic keys on range-sharded systems.
- Deeply nested arrays.
- Near-limit document sizes and partial bulk failures.
- Near-expiry TTLs, deletions, and tombstones.
- Coexisting schema v1 and v2 records.
- Retries reusing an idempotency key with altered payloads.
- Stale replicas and lagging read projections.

### 36.1. Property-Based Testing

Generate diverse schema-valid payloads and verify:

1. Java serialization → real engine persistence.
2. Read back → Java and verify semantic equality.
3. Inspect persisted physical types/fields.
4. Query by business keys.
5. Verify strict tenant isolation.
6. Verify conditional version guards.

Generators must produce domain-meaningful shapes rather than random gibberish hitting only input validation.

### 36.2. Metamorphic Testing

When exact expected outputs are hard to hardcode, assert invariant relationships:

- Two `createIfAbsent` calls on one key → at most one record.
- Replaying the same event → zero duplicate business effects.
- Applying v19 then stale v17 → never regresses versioned projections.
- Deleting then replaying an old update → never resurrects when tombstone guards exist.
- Paginating over a fixed snapshot → zero duplicate or skipped IDs.
- Re-running a transaction callback → never triggers a second payment charge.

### 36.3. Functional vs Performance Datasets

Keep functional integration tests fast and small; give query-plan and load suites realistic data volume and skew separately instead of seeding millions of rows on every PR commit.

## 37. Error Taxonomy and Retry Classification

| Error | Appropriate Handling |
|---|---|
| Duplicate key | May indicate prior success or business conflict; check operation ID |
| Conditional check failed | Inspect business state/revision; never hot-loop forever |
| Invalid schema | Payload/migration bug; do not retry unchanged |
| Authentication denied | Fix credentials; do not hammer retries |
| Authorization denied | Fix RBAC roles/policies; never elevate silently |
| Timeout after send | **Outcome unknown**; idempotent retry or authoritative lookup |
| No primary / quorum | Fail closed or bounded retry per contract |
| Throttling / 429 | Exponential backoff + jitter within retry budget |
| Transaction transient conflict | Retry per SDK contract; zero external side effects in callback |
| TTL / index not ready | Wait for readiness or fail deployment |
| Quota / disk exhausted | Operational intervention and backpressure |
| Unknown commit result | Query ledger; never assume aborted |
| Poison event / unknown schema | Quarantine/DLQ + replay after fix |

### 37.1. Test Adapter Error Mapping Against Real Driver Errors

Mocks throw `IllegalStateException`, whereas real drivers emit specialized exception classes, numeric codes, and error labels. Integration tests must prove adapters classify real driver exceptions cleanly while preserving root causes and trace context.

### 37.2. Driver Retries Differ from Business Retries

Drivers may auto-retry individual commands. Applications retry multi-step use cases involving DB writes plus external calls. Never treat command retryability as license to repeat entire business workflows blindly.

### 37.3. Never Weaken Consistency Just to Make Tests Pass

If production enforces `majority`/quorum writes, testing with weaker settings validates only weaker guarantees. Either run the real topology or document explicitly that strong commit guarantees remain untested there.

## 38. Observability of Integration Suites

A trustworthy suite always reports:

- Which DB engine and version ran?
- Which Java driver version ran?
- Single-node or multi-node topology?
- Were auth and TLS active?
- Which index and migration versions ran?
- Which test ID/namespace executed?
- Did failures come from the driver, engine, network, or assertions?
- Were any tests skipped?
- Did cleanup succeed?

Sample run metadata:

```json
{
  "suite": "MongoRepositoryIntegrationTest",
  "test": "uniqueIndexRejectsDuplicateBusinessOperation",
  "engine": "MongoDB",
  "engineVersion": "pinned-by-image",
  "driverVersion": "pinned-by-build",
  "topology": "testcontainers-replica-set",
  "testRunId": "it-7eaf",
  "result": "PASS"
}
```

### 38.1. Failure Diagnostics

Capture container logs, DB error codes, timings, retry counts, transaction statuses, pool stats, and trace IDs—**while scrubbing passwords, tokens, and PII**.

### 38.2. Report Honest Pipeline Statuses

A green pipeline whose container suite silently skipped due to missing Docker proves nothing about real database behavior. Report honestly:

- PASS — suite ran and succeeded.
- FAIL — assertion or infrastructure failure.
- BLOCKED — required runtime resource unavailable.
- SKIPPED — intentionally excluded by explicit policy.

### 38.3. Track Flake Rate as a First-Class Metric

Monitor flaky tests, container startup timeouts, image-pull errors, resource leaks, and cleanup failures so chronic flakiness never trains teams to ignore real failures.

## 39. End-to-End Example Scenario: Reserving Product Stock with Java and NoSQL

### 39.1. Requirements

An item has `available=1`. Two distinct users must never both receive `CONFIRMED`. One user retrying the same `operationId` must never deduct stock twice.

### 39.2. Domain API

```text
reserve(tenantId, sku, quantity, operationId)

Outcomes:
  CONFIRMED(reservationId)
  OUT_OF_STOCK
  IN_PROGRESS
  CONFLICT_DIFFERENT_PAYLOAD
  RETRYABLE_ERROR
  OUTCOME_UNKNOWN
```

### 39.3. Unit / Mock Tests

- Reject non-positive quantities.
- Validate ID and tenant formats.
- Compute deterministic request fingerprints.
- Map domain error outcomes accurately.
- Preserve `operationId` across retries.
- Ensure event publishers are never called on validation failure.

### 39.4. Fake Repository Tests

- `insertIfAbsent` never overwrites.
- Replaying the same operation returns the saved result.
- Reusing the same ID with altered quantity raises conflict.
- Once `COMMITTED`, handlers skip re-running side effects.

### 39.5. Real-Engine Integration Tests

- Unique index `(tenantId, operationId)` exists.
- Condition `available>=quantity` executes atomically.
- Transactions (where supported) leave zero partial effects upon mid-step failure.
- Two concurrent writers with different IDs yield at most one success.
- Concurrent calls sharing one ID yield one valid reservation.
- Persisted types and codec round-trips are exact.
- Duplicate-key and conditional errors map accurately.

### 39.6. Failure Tests

- Commit succeeds, ACK drops: retry causes zero extra deduction.
- Crash right after claim: operation follows documented recovery.
- Failover mid-commit: reconciles confirmed vs unknown cleanly.
- Broker redelivery: zero duplicate downstream effects.
- Stale worker: blocked by target-side fencing/conditional update.
- Payment provider timeout: stable payment intent lookup avoids double charge.

### 39.7. Real Assertions

\[
confirmedReservations \le initialAvailable
\]

\[
availableFinal
=
initialAvailable-\sum confirmedQuantities
\]

measured at the authoritative source. Beyond final state, assert **full ACK history** so two callers could never both observe confirmation for a single item.

### 39.8. Scenario Takeaway

Unit tests confirm orchestration calls the right collaborators. Real-engine integration proves the DB enforces uniqueness, CAS, and transactions. Failure tests prove retries and failovers uphold business contracts. No single tier substitutes for the others.

## 40. Test Matrix for a Java–NoSQL Service

| Concern | Mock / Fake | Engine Container | Multi-Node / Managed Staging |
|---|---|---|---|
| Validation / domain math | Primary | Optional | No |
| Service orchestration | Primary | Optional | No |
| Codecs / serialization | Insufficient | Primary | Version compatibility |
| Queries / indexes | Insufficient | Primary | Performance / managed features |
| Unique keys / CAS | Insufficient | Primary | Topology edge cases |
| Transactions | Insufficient | Within supported mode | Cross-shard / failover |
| TTL behavior | `Clock` fake in Java | Real TTL API semantics | Managed sweeps |
| Post-timeout retries | Mock exception branches | Fault proxy | Unknown commit / failover |
| Pool / socket timeouts | Insufficient | Useful | Essential |
| Redis Cluster slots | No | Cluster container setup | Production-like Cluster |
| DynamoDB IAM / throttling | No | Emulator limited | Managed service |
| Cassandra quorum / multi-DC | No | Single-node insufficient | Multi-node topology |
| Schema migrations | Unit upcasters | Real DB | Staging rehearsal |
| End-to-end idempotency | Domain logic | Business effects | Full fault matrix |
| Availability / latency SLAs | No | Smoke only | Dedicated load / chaos |

## 41. Common Anti-Patterns

| Anti-Pattern | Why It Is Dangerous | Fix |
|---|---|---|
| “Green mocks mean the DB works” | Mocks only echo scripted outputs | Test real drivers and engines |
| Treating a Map fake as a transaction | Lacks crashes, networking, isolation | Real-engine transaction tests |
| Treating emulators as full cloud services | Miss IAM, autoscaling, multi-region | Managed staging checks |
| Treating one container as a cluster | Misses failovers and quorums | Multi-node tests |
| Skipping index creation in setup | Hides uniqueness and query plans | Run migrations/index fixtures |
| Testing replica-set features on standalone | Wrong deployment mode | Match required topology |
| Testing Redis Cluster multi-key ops standalone | Hides cross-slot errors | Run Redis Cluster suite |
| Benchmarking throughput on DynamoDB Local | Misses real capacity and throttling | Cloud staging capacity tests |
| Querying every field in a CQL fake | Masks partition-key restrictions | Test CQL against real Cassandra |
| Checking only happy 2xx responses | Hides post-timeout persisted state | Check ledgers / authoritative reads |
| Minting a new ID on lost-ACK retries | Spawns duplicate operations | Keep stable idempotency keys |
| Mistaking CAS for full idempotency | Retry conflicts obscure prior success | Add ledger and status lookups |
| Calling email/payment inside tx callbacks | Callbacks can re-run | Use outbox / saga workflows |
| Asserting only final row count | Hides double-ACKed callers | Assert operation histories & invariants |
| Hardcoding `localhost` ports | Collides in parallel CI | Use dynamic mapped endpoints |
| `sleep(100)` instead of readiness checks | Flaky timing failures | Use health/condition waits |
| Sharing mutable DB state across tests | Order-dependent flakiness | Isolate namespaces and fixtures |
| Dropping entire shared staging DBs | Destroys teammates’ data | Guard scoped cleanup prefixes |
| Testing only happy paths | Misses retry and failover bugs | Exercise fault matrix |
| Ignoring legacy schemas | Breaks production rollouts | Test mixed-version fixtures |
| Using `:latest` container tags | Silent version drift | Pin explicit tags or digests |
| Testing with a single tenant | Hides missing tenant predicates | Two-tenant colliding-ID tests |
| Reporting PASS when Docker is absent | Real engine never ran | Report `BLOCKED` / skip visibly |
| Asserting exact millisecond TTL expiry | Background sweeps vary | Bounded eventual assertions |
| Checking Java round-trip equality only | Hides wrong persisted BSON/physical types | Inspect raw stored representations |
| Performance testing on 10 rows | Hides scans, skew, cache misses | Representative benchmark datasets |
| Weakening consistency to pass tests | Tests wrong business guarantee | Match RF/CL/read-write concerns |
| Running all tests as DB admin | Hides missing production grants | Least-privilege staging roles |
| Logging passwords or raw PII | Leaks secrets and user data | Redact and use synthetic fixtures |
| Zero network-fault tests | Misses unknown commit paths | Inject proxy faults |
| Never asserting client `close()` | Leaks pools and threads | Assert shutdown lifecycle |
| Auto-retrying whole test suites until green | Masks real races and regressions | Fix underlying root causes |

## 42. Practice Exercises

### Exercise 1 — Choosing Test Doubles

An `OrderService` uses `OrderRepository`. Three tests exist: Mockito stub returning Order, `HashMap` fake, and `MongoDBContainer` running the real engine.

**Task:** Explain what each test proves and fails to prove. Why keep unit tests once integration tests exist?

### Exercise 2 — Unique Business Keys

Orders require `(tenantId, operationId)` deduplication.

**Task:** Design the MongoDB index and JUnit integration test ensuring two documents with different `_id` values cannot both insert the same business key.

### Exercise 3 — Race Inside a Fake

A fake executes:

```java
if (!map.containsKey(id)) {
    map.put(id, value);
    return true;
}
return false;
```

**Task:** Show an interleaving where two threads both return `true`. Propose an atomic primitive for the fake, and explain why real DB testing remains necessary.

### Exercise 4 — Decimal Codecs

Java `BigDecimal("19.99")` represents money.

**Task:** Choose a persisted representation, test round-trip fidelity plus physical persisted type, and explain `double` precision hazards.

### Exercise 5 — Null vs Missing

Document A omits `nickname`, B sets `nickname:null`, and C sets `nickname:""`.

**Task:** Write mapper/query tests preserving contract meaning. Should all three collapse automatically into `Optional.empty()`?

### Exercise 6 — Lost ACK After Commit

A write commits, yet the Java driver times out.

**Task:** Design a test using `operationId`, authoritative ledger lookup, and replay. Why does `assertThrows(TimeoutException.class)` on a mock fail to prove the protocol?

### Exercise 7 — Atomic Conditional Update

Inventory holds 1 unit. Two concurrent requests with different operation IDs try deducting 1.

**Task:** Write the atomic update condition and assert full business outcomes rather than only final stock.

### Exercise 8 — Multi-Document Transaction

A workflow writes a reservation, decrements inventory, and records an operation ledger entry.

**Task:** Design tests for the happy path, transaction abort, duplicate IDs, and unknown commits.

### Exercise 9 — Redis Lease

`SET NX PX` succeeds on one Redis primary.

**Task:** Explain how a stale worker can still corrupt targets after lease expiration, and how to test target-side fencing.

### Exercise 10 — Redis Cluster

An app executes a Lua script across two keys hashing to different slots.

**Task:** Why is a passing single-node Redis test insufficient? How do you structure Cluster testing and hash tags?

### Exercise 11 — TTL Timing

A test calls `Thread.sleep(2000)` and `assertNull(get(key))` for a 2-second TTL.

**Task:** Refactor into a bounded eventual assertion, distinguishing read visibility from physical deletion.

### Exercise 12 — Cassandra Consistency

CQL tests run on a single node (`RF=1`), while production runs `RF=3, CL=QUORUM`.

**Task:** What additional tests verify behavior when one or two replicas become unreachable?

### Exercise 13 — DynamoDB Local

Condition expressions pass locally, while production throttles on a hot key.

**Task:** List features DynamoDB Local omits and design managed staging capacity checks.

### Exercise 14 — IAM and TLS

Local MongoDB skips auth, while production mandates TLS and collection-scoped roles.

**Task:** Design secure staging tests catching invalid certs, auth failures, insufficient privileges, and permitted CRUD.

### Exercise 15 — Testcontainers Isolation

Two concurrent CI jobs both hardcode `localhost:27017` and database `test`.

**Task:** Explain failure modes and convert to dynamically mapped ports and per-run namespaces.

### Exercise 16 — Connection Pool Lifecycle

A Java API creates a `MongoClient` per request.

**Task:** Propose a proper lifecycle and design tests for pool exhaustion and graceful shutdown.

### Exercise 17 — Query Plans

A query over 20 rows finishes in 3 ms, yet scans the full collection at 10 million rows in production.

**Task:** Design a query-plan verification and representative benchmark suite separate from functional tests.

### Exercise 18 — Schema Migrations

Production contains legacy duplicate records while a release adds a compound unique index.

**Task:** Build a fixture reproducing real legacy duplicates, capture index-build failure, and test cleanup/rollback logic.

### Exercise 19 — Broker Redelivery

A Java consumer updates a projection and crashes before sending broker ACK.

**Task:** Verify duplicate delivery never increments a report counter twice, detailing roles of outbox, inbox, and target guards.

### Exercise 20 — Retry Storms

The driver times out under DB load while the Java service immediately retries three times.

**Task:** Analyze DB impact and design backoff, jitter, retry budgets, and preserved operation IDs.

### Exercise 21 — Schema Evolution

v1 clients write `totalPrice`; v2 code reads `totalMinor`.

**Task:** Test mixed-version operation and define criteria before removing backward-compatibility code.

### Exercise 22 — CI Without Docker

A CI job skips all Testcontainers tests when Docker is unavailable yet reports an overall green build.

**Task:** Show how to emit `BLOCKED` and enforce release gates honestly.

### Exercise 23 — Multi-Tenant Isolation

Two tenants share `orderId=O42`.

**Task:** Write real-DB integration tests proving `find`, `update`, and `delete` never touch another tenant’s record.

### Exercise 24 — Comprehensive Test Plan

A Java platform uses MongoDB as source of truth, Redis caching, Kafka events, and OpenSearch projections.

**Task:** Build a test matrix covering unit/mocks, real-engine integration, secure staging, chaos, and load tests across CRUD, unique indexes, TTL, outbox, retries, stale caches, auth, index rebuilds, and privacy deletions.

## 43. Practical Checklist for Java–NoSQL Integration Testing

### Test Scope

- [ ] Defined exact behavior to prove before choosing tools?
- [ ] Distinguished mocks, stubs, fakes, emulators, engine containers, and staging?
- [ ] Identified tests demanding real database semantics?
- [ ] Identified tests needing multi-node topology or managed cloud features?
- [ ] Documented guarantees explicitly left untested at lower tiers?
- [ ] Separated functional, performance, and chaos suites?

### Java Drivers and Configuration

- [ ] Pinned and verified compatible Java, driver, and DB server versions?
- [ ] Injected endpoints/URIs dynamically per environment?
- [ ] Retrieved container ports via Testcontainers dynamic mappings?
- [ ] Covered authentication and TLS in appropriate environments?
- [ ] Verified driver connection pool and session lifecycles?
- [ ] Verified retry/error mapping and timeout configurations?
- [ ] Banned insecure trust-all TLS managers outside explicitly authorized contexts?
- [ ] Kept credentials and secrets out of code and test logs?

### Schema and Data

- [ ] Created required indexes, unique constraints, and TTLs in fixtures or migrations?
- [ ] Tested null vs missing fields, numeric types, timestamps, and UUIDs?
- [ ] Tested legacy schema versions and mixed-version coexistence?
- [ ] Seeded multiple tenants with colliding business IDs?
- [ ] Tested partition-key and query restrictions on real engines?
- [ ] Tested migrations against legacy duplicate records?

### Correctness and Concurrency

- [ ] Tested conditional updates/CAS and transactions?
- [ ] Tested two distinct logical operations racing on shared invariants?
- [ ] Tested concurrent retries carrying the same operation ID?
- [ ] Tested lost ACKs and unknown commit outcome reconciliation?
- [ ] Tested external side effects under transaction callback retries?
- [ ] Tested TTL read semantics on real engines?
- [ ] Tested retries to ensure stale writes never overwrite newer versions?
- [ ] Tested deletions, tombstones, and restores where applicable?

### Test Lifecycle and CI

- [ ] Ensured test fixtures are isolated and order-independent?
- [ ] Used health/condition readiness checks instead of blind sleeps?
- [ ] Avoided fixed sleeps on eventual-consistency assertions?
- [ ] Configured bounded test timeouts and deadlines?
- [ ] Scoped cleanup reliably even when tests fail?
- [ ] Guarded against touching or dropping production databases?
- [ ] Provisioned CI runners with container CPU/RAM headroom?
- [ ] Reported skipped/blocked suites transparently?
- [ ] Masked sensitive fields in test logs and metrics?
- [ ] Maintained runbooks for staging/chaos failures?
- [ ] Tracked test flakiness and resource leaks?

## 44. References

When adapting examples, verify exact **Testcontainers major versions, drivers, engines, deployment modes, and SDK APIs** pinned by your project:

- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — test lifecycles, assertions, and extensions.
- [Testcontainers for Java](https://java.testcontainers.org/) — containers, networking, and JUnit integration.
- [Testcontainers MongoDB](https://java.testcontainers.org/modules/databases/mongodb/) — MongoDB integration module.
- [Testcontainers Toxiproxy](https://java.testcontainers.org/modules/toxiproxy/) — network fault simulation.
- [MongoDB Java Sync Driver](https://www.mongodb.com/docs/drivers/java/sync/current/) — connections, codecs, queries, transactions.
- [MongoDB Atomicity](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/) — single-document atomicity.
- [MongoDB Transactions](https://www.mongodb.com/docs/manual/core/transactions/) — transaction semantics, retries, and deployment prerequisites.
- [MongoDB Indexes](https://www.mongodb.com/docs/manual/indexes/) — indexes, uniqueness, and query design.
- [Redis Commands](https://redis.io/docs/latest/commands/) — `SET`, `INCR`, `EXPIRE`, `TTL`.
- [Redis Cluster Specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — hash slots and multi-key restrictions.
- [Redis Java Clients](https://redis.io/docs/latest/develop/clients/) — clients and connectivity.
- [DynamoDB Local](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.html) — emulator scope and limits.
- [AWS SDK for Java 2.x](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/home.html) — endpoints, credentials, and service clients.
- [DynamoDB Transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html) — transaction limits and semantics.
- [DynamoDB Partition Key Design](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html) — access patterns and hot-key implications.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — CQL, replication, consistency levels, and LWT.
- [Apache Cassandra Java Driver](https://docs.datastax.com/en/developer/java-driver/latest/) — sessions, paging, and driver behavior; verify deployed version.
- [Awaitility](https://github.com/awaitility/awaitility) — bounded waiting in asynchronous tests.
- [Mockito](https://site.mockito.org/) — mocks and stubs for unit testing.
- [Jepsen Analyses](https://jepsen.io/analyses) — fault scenarios and distributed correctness.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — replication, transactions, consistency, and fault tolerance.

Java/Testcontainers snippets here are teaching examples, not compatibility guarantees across all major releases or drop-in production harnesses. Real suites must pin dependencies, versions, and config matching their target environment.

## 45. Conclusion

**Mocks, fakes, emulators, and real databases do not compete to be “best”; they answer fundamentally different engineering questions.**

Mocks prove a service invoked collaborators and handled exceptions as designed. In-memory fakes verify domain workflows rapidly. Emulators validate SDK wiring and basic APIs. Yet whenever you need proof that **a real database accepts commands, enforces unique indexes, evaluates conditional writes atomically, stores exact physical types, speaks the Java driver’s wire protocol, and surfaces real error semantics**, only the real engine or target service can supply that proof.

Even a real containerized engine proves only what that single topology and config support. Quorums, multi-region replication, IAM, managed throttling, primary failover, cross-shard transactions, and production tail latency demand tests in matching topologies and environments.

An effective verification strategy layers:

1. **Unit tests** for business rules and deterministic error handling.
2. **Contract tests** specifying repository interfaces and consistency expectations.
3. **Real-engine integration tests** for drivers, codecs, indexes, transactions, and concurrency.
4. **Secure staging tests** for credentials, TLS, networking, and cloud-managed features.
5. **Fault/chaos tests** for timeouts, lost ACKs, retries, failovers, and stale writers.
6. **Benchmark tests** for query planners, hot keys, and workload throughput/latency.
7. **Observability and CI gates** showing accurately what actually ran, what got skipped, and where failures happened.

When looking at a green test suite, never ask only **“how many tests passed?”**. Ask **“did this test environment actually enforce the exact mechanisms our business invariants rely upon, and which real NoSQL failure modes still remain untested?”**








