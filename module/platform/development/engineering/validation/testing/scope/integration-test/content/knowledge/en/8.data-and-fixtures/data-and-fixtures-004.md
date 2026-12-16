# Generating Unique Values Across Multiple Tests or Workers

In integration testing, using fixed values like `customerId = "test-user"`, `orderId = 1`, or `idempotencyKey = "request-1"` seems simple when running a single test. However, when multiple tests, JUnit processes, or CI workers connect concurrently to PostgreSQL, Redis, a message broker, or external systems, fixed values easily cause data collisions. As a result, a test may pass in isolation yet fail intermittently when run in parallel—or worse, **pass accidentally by reading data created by another test**.

The solution is not merely calling `UUID.randomUUID()` everywhere. You must design **data ownership boundaries**, generate keys sufficiently unique within those boundaries, keep values stable when required within the same scenario, enforce database constraints, and properly clean up resources after tests finish.

This lesson belongs to the **Data and Fixtures** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. We will practice designing fixtures to verify real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, and Testcontainers, while addressing transactions, cleanup, and data isolation so suites remain stable across multiple CI workers.

## 1. Why Does Duplicate Data Cause Integration Failures?

Consider two tests running against the same test database:

- **Test A** creates an order with `externalReference = "IT-ORDER-1"` and verifies the order is in `CREATED` status.
- **Test B** also creates an order with `externalReference = "IT-ORDER-1"` and updates it to `CANCELLED`.

When executed sequentially on a reset environment, both may pass. When run in parallel, several bad outcomes can occur: a `UNIQUE` constraint throws an error, one test reads another test's state, or Test B's cleanup deletes Test A's order.

```mermaid
sequenceDiagram
    participant A as Test A / Worker 1
    participant DB as Shared PostgreSQL
    participant B as Test B / Worker 2
    A->>DB: INSERT external_ref = IT-ORDER-1
    B->>DB: INSERT external_ref = IT-ORDER-1
    DB-->>B: Unique constraint violation
    A->>DB: SELECT external_ref = IT-ORDER-1
    DB-->>A: CREATED
    B->>DB: DELETE external_ref = IT-ORDER-1
    A->>DB: SELECT external_ref = IT-ORDER-1
    DB-->>A: Not found
```

Contention can persist even when each test uses a separate Java object because **shared resources live outside the test JVM's memory**. Databases, caches, topics/consumer groups, directories, or sandbox accounts can all become collision points.

| Collision type | Possible consequence | Common symptom |
|---|---|---|
| Duplicate business key/unique column | `INSERT` fails, `UPSERT` overwrites wrong data | Fails only when tests run together |
| Tests querying by the same ID | Reads a record created by another test | Test passes falsely; assertions do not reflect its own request |
| Duplicate idempotency key across tests | A different request is treated as a retry of an older one | API returns an old result or an unexpected `409` |
| Duplicate Redis/cache key | TTL and value overwritten | Test fails intermittently depending on timing |
| Shared topic/consumer group | Messages distributed unexpectedly or offsets shift | Consumer misses the expected event |
| Duplicate file/object storage name | Overwrites or deletes each other's data | Missing artifacts/files, wrong checksums |
| Duplicate synthetic username/email | Unique constraint error, logging into wrong account | Staging environment fails only under concurrent runs |
| Cleanup by fixed name | Deletes data belonging to another worker | Later test fails even though current test completed |

To resolve this, first separate **value uniqueness** from **resource isolation**. Generating a UUID for an order does not prevent two tests from deleting the same Kafka topic, truncating a shared table, or sharing the same consumer group.

## 2. Three Concepts to Separate Clearly

### 2.1. Unique identifier: values unlikely to collide

A unique ID distinguishes data across tests, workers, or runs. Common options:

- **Random UUID:** well-suited for entity IDs, event IDs, correlation IDs, and external references.
- **Time-ordered ULID/UUID versions:** useful if the system requires sortability; still use a compliant generator and check storage column types.
- **Counter combined with namespace:** workable if the namespace is globally unique across the shared scope and counter increments are properly coordinated.
- **Database-generated ID:** suitable for primary keys within one specific database; does not automatically become globally unique across databases or jobs.
- **ID prefixed with test run/worker and suffixed with randomness:** helpful when you want both easy log tracing and low collision probability.

**Do not treat** test names, worker names, PIDs, millisecond timestamps, or a per-process `AtomicLong` as sufficiently unique across machines/workers. Two workers can execute the same test at the exact same millisecond or with the same seed.

### 2.2. Isolation: restricting where a test may act

Data with different IDs can still collide if tests:

- Delete an entire table instead of only the records they own.
- Share mutable schema names, tenants, cache namespaces, or topic configurations.
- Share a sandbox user with shared quotas, state, or transaction history.
- Mutate a fake clock or global configuration variable.
- Share a subscriber carrying offsets from a previous run.

Thus, beyond IDs, choose an appropriate level of **resource isolation**: per record, per namespace, schema/database, topic/consumer group, container, or CI job.

### 2.3. Stable identity within the same scenario

Not every value should be regenerated for **every request**. In an idempotency test, two retry requests must use the **same idempotency key**; in a duplicate-handling consumer test, two publishes must use the **same event ID**.

| Value | Across tests/workers | Within the same scenario |
|---|---|---|
| `customerId` for independent fixtures | Should differ | Kept stable when steps refer to the same customer |
| `orderId` of the test order | Should differ | Preserved when reading, updating, or canceling the same order |
| `correlationId` | Should differ across independent flows | Reused across API, outbox, messages, and logs of one flow |
| `idempotencyKey` | Must differ across unrelated logical requests | **Reused** when intentionally retrying the same request |
| `eventId` | Differs across independent logical events | **Reused** when simulating duplicate delivery |
| `consumerGroup` | May need separation between test workers | Kept stable across the test consumer's lifecycle |

**Rule:** generate unique values when instantiating a **logical object or flow**, then pass that exact value through every step under test. Generating a fresh UUID right before each retry turns a retry test into two distinct requests, defeating the test's purpose.

## 3. Choosing the Scope for Unique Value Generation

In CI, a helpful model has four layers:

```mermaid
flowchart TD
    R["Test run / CI execution"] --> W1["Worker / shard 1"]
    R --> W2["Worker / shard 2"]
    W1 --> T1["Test invocation A"]
    W1 --> T2["Test invocation B"]
    W2 --> T3["Test invocation A on another worker"]
    T1 --> D1["A's order / event / cache keys"]
    T2 --> D2["B's order / event / cache keys"]
    T3 --> D3["Other worker's A order / event / cache keys"]
```

Each layer has a distinct role:

| Scope | Purpose | Source of value |
|---|---|---|
| **Run** | Links resources and logs of one CI execution | Run ID provided by CI, or generated token for local runs |
| **Worker/shard** | Distinguishes processes/agents running the suite concurrently | Worker/shard ID assigned by orchestration |
| **Test invocation** | Distinguishes each test call, including parameterized/repeated tests | Fresh UUID per invocation |
| **Entity/operation** | Distinguishes records within a test | UUID/sequence within scope, or DB-generated ID |

Example of a readable naming convention:

```text
it_<run-prefix>_<worker-prefix>_<random-uuid>

Example:
it_285419_03_15f83413c30f4caaad6c3f54ef4c21c2
```

Here `random-uuid` is a fresh UUID created for each test invocation; `run-prefix` and `worker-prefix` aid debugging and are **not the sole guarantee of uniqueness**. Even if two CI jobs accidentally configure the same worker ID, the random component still prevents most collisions. If a system requires strict application-level uniqueness guarantees, database constraints or coordination at the storage layer are still required.

### 3.1. Tailoring uniqueness to the resource

Not every field needs a raw UUID:

- Primary key `UUID` can be generated once per entity.
- Synthetic email can take the form `<scope>@example.test` to pass email validation.
- Redis key can take the form `it:<scope>:cart:<id>`.
- Database/schema names have character limits and must contain only valid characters.
- Kafka topic/consumer group names have their own naming rules and do not accept arbitrary characters by default.
- File paths must avoid collisions and never construct paths directly from untrusted input.
- Correlation ID can keep one UUID for an entire flow even as multiple events are emitted, while each event gets its own `eventId`.

Account for length limits, encoding, case sensitivity, and normalization. For example, PostgreSQL limits standard identifier names to 63 bytes; a long UUID-based string may be valid as a **column value** yet get truncated as a generated schema/table name, creating unexpected collisions.

### 3.2. Do UUIDs guarantee zero collisions?

UUID version 4 uses mostly random bits, so the probability of two values colliding across typical test volumes is vanishingly small, though **not a mathematical proof of impossibility**. For `n` independently generated UUID v4 values, collision probability is approximated by the birthday problem:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2 \cdot 2^{122}}
\]

This approximation helps explain why UUIDs suit many scenarios; it assumes a quality PRNG and independent generation. In real systems, database constraints, resource locks, or controlled retries remain the final line of defense.

**Do not use `Math.random()` or overly short random numbers for IDs requiring high reliability** simply because current test counts are low. In particular, truncating a UUID to 6–8 characters drastically shrinks the value space when many workers run continuously.

## 4. Designing a Reusable FixtureScope in JUnit

Instead of building independent strings in scattered places, use a `FixtureScope` object acting as the **identity context of one test invocation**. It provides stable values throughout the test and helps readers identify which scope owns which data.

Java example using standard JDK APIs:

```java
import java.util.Locale;
import java.util.UUID;

public final class FixtureScope {

    private final String namespace;
    private final UUID eventId;

    private FixtureScope(String namespace, UUID eventId) {
        this.namespace = namespace;
        this.eventId = eventId;
    }

    public static FixtureScope create() {
        String run = safePrefix(System.getenv("TEST_RUN_ID"), "local");
        String worker = safePrefix(System.getenv("TEST_WORKER_ID"), "dev");
        String nonce = UUID.randomUUID()
                .toString()
                .replace("-", "");

        // "it_" + 8 + "_" + 8 + "_" + 32 => max 53 ASCII chars.
        String namespace = "it_" + run + "_" + worker + "_" + nonce;

        return new FixtureScope(namespace, UUID.randomUUID());
    }

    private static String safePrefix(String value, String fallback) {
        if (value == null || value.isBlank()) {
            return fallback;
        }

        String clean = value.toLowerCase(Locale.ROOT)
                .replaceAll("[^a-z0-9]", "");

        if (clean.isEmpty()) {
            return fallback;
        }

        return clean.substring(0, Math.min(clean.length(), 8));
    }

    public String namespace() {
        return namespace;
    }

    public String customerId() {
        return namespace + "_cust";
    }

    public String idempotencyKey() {
        return namespace + "_idem";
    }

    public UUID eventId() {
        return eventId;
    }

    public String redisKey(String logicalName) {
        // logicalName is a test constant, not arbitrary external input.
        return "it:" + namespace + ":" + logicalName;
    }

    public String testEmail() {
        return namespace + "@example.test";
    }
}
```

**Key properties to note:**

- `create()` is called **per test invocation**, yielding a fresh nonce even when the same test name runs on two workers.
- `TEST_RUN_ID` and `TEST_WORKER_ID` are illustrative environment variables; actual names must be injected by your pipeline. When absent, fallback values remain collision-safe thanks to the fresh UUID.
- `namespace` is normalized to lowercase ASCII letters, digits, and underscores, making it convenient as a prefix or identifier.
- `customerId()`, `idempotencyKey()`, and `eventId()` return the **exact same value each time they are called on the same object**.
- `redisKey()` appends a logical purpose so one test can own multiple keys while preserving scope.
- `@example.test` is a reserved domain for examples/testing, avoiding real personal email addresses.

This scope is a code organization pattern, not a rigid rule for every system. If IDs have stricter length caps, separate the **human-readable debug code** from a **long random value stored in a dedicated column**, or use native UUID columns instead of long concatenated strings.

### 4.1. Initializing scope at the right lifecycle point

With JUnit Jupiter:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class FixtureScopeExampleTest {

    private FixtureScope scope;

    @BeforeEach
    void createIndependentFixtureScope() {
        scope = FixtureScope.create();
    }

    @Test
    void firstScenario() {
        String key = scope.idempotencyKey();
        // All steps in the scenario share the same key.
    }

    @Test
    void secondScenario() {
        String key = scope.idempotencyKey();
        // This test's key differs from firstScenario.
    }
}
```

Under JUnit Jupiter's default lifecycle (one test instance per method), `scope` is an instance field. If using `@TestInstance(PER_CLASS)` or parallel execution on the same instance, **do not share a mutable field** without isolation. Create `FixtureScope` as a local variable in each method or manage it via an extension/parameter resolver with proper lifecycle scoping.

For parameterized or repeated tests, `@BeforeEach` also runs per invocation, so never rely on the method name as a unique ID. When a test has multiple iterations, log `scope.namespace()` in diagnostics to pinpoint which iteration failed.

### 4.2. When randomness is needed alongside reproducible results

Test data can consist of two parts:

1. **Invocation unique identity:** per-invocation UUID/namespace to avoid cross-worker collisions.
2. **Deterministic business data from a fixed seed:** quantities, item lists, or operation sequences generated via `Random(seed)` to reproduce bugs.

Example:

```java
long seed = 20261212L;
var generator = new java.util.Random(seed);
int quantity = 1 + generator.nextInt(5);

FixtureScope scope = FixtureScope.create();
String customerId = scope.customerId();

// Log both seed and scope on failure:
// seed reproduces the data, scope locates the invocation's state/logs.
```

Using a fixed seed **does not guarantee unique IDs across workers** if IDs themselves come from a PRNG with the same seed. Separating independent identity from reproducible data avoids collisions while preserving debuggability.

## 5. Real Integration Example: JUnit, Spring TestContext, and PostgreSQL Testcontainers

Suppose a Spring Boot application exposes `POST /api/orders`, taking `customerId` and an item list, and supports an `Idempotency-Key` header. It persists to PostgreSQL and has `OrderRepository.countByIdempotencyKey(String)` for tests to verify created order counts.

An integration test needs to prove that two requests with the **same idempotency key within one test** do not create two orders, while every other test/worker uses its own key.

Typical Gradle dependencies with compatible Spring Boot/Testcontainers versions:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    // Requires PostgreSQL JDBC driver at test runtime,
    // plus application JPA/JDBC repository and migrations.
}
```

Example test:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class OrderIdempotencyIT {

    @Container
    static final PostgreSQLContainer<?> db =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository orders;

    @Test
    void retryWithSameKey_createsOnlyOneOrder() throws Exception {
        FixtureScope scope = FixtureScope.create();

        String json = """
            {
              "customerId": "%s",
              "items": [{"sku":"book-01","quantity":2}]
            }
            """.formatted(scope.customerId());

        mvc.perform(post("/api/orders")
                    .header("Idempotency-Key", scope.idempotencyKey())
                    .header("X-Correlation-ID", scope.namespace())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json))
                .andExpect(status().isCreated());

        // Keep key and body identical: this is a retry of the SAME request.
        mvc.perform(post("/api/orders")
                    .header("Idempotency-Key", scope.idempotencyKey())
                    .header("X-Correlation-ID", scope.namespace())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json))
                .andExpect(status().is2xxSuccessful());

        assertThat(
            orders.countByIdempotencyKey(scope.idempotencyKey())
        ).isEqualTo(1L);
    }
}
```

The example assumes the contract specifies that retrying with the same key after a successful request returns a 2xx status without creating a new order. Another API may return a different status per its contract; adjust assertions to match the real specification. Classes like `OrderRepository`, DTOs/controllers, and migrations must exist in the application, and the test must configure security or other adapters if required.

What is verified is **API → service → real PostgreSQL behavior**, not merely whether `save()` was called. `MockMvc` tests the MVC stack inside the same JVM; it does not verify TLS/reverse proxies or out-of-JVM HTTP networking.

### 5.1. Dedicated PostgreSQL does not replace unique constraints

If concurrent requests share an idempotency key, checking "not yet exists" followed by `INSERT` without locking suffers from a race condition:

```text
Request A: SELECT key K -> not found
Request B: SELECT key K -> not found
Request A: INSERT K
Request B: INSERT K
```

Therefore, the database should enforce a constraint matching the invariant, such as uniqueness per tenant and idempotency key:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    customer_id VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(120) NOT NULL,
    status VARCHAR(30) NOT NULL,
    CONSTRAINT uq_order_idempotency
        UNIQUE (tenant_id, idempotency_key)
);
```

This is an illustrative schema. A real app must define valid domains, expiration, and idempotency key semantics, including handling **same key with a different request body**. A `UNIQUE` constraint blocks two rows with the same key, yet **by itself does not implement returning the same response or handling concurrency**. The service must manage transactions and responses per contract.

To test true concurrency, add a test where two requests execute across two independent transactions coordinated to overlap, asserting that only one order is created. Do not rely on `@Transactional` on the test method to simulate two separate transactions if the framework runs both in one transaction on the same thread.

## 6. Unique Fixtures Are Not the Same as Fully Independent Data

Giving each test its own `customerId` is a good step, yet many forms of state can still interfere:

| State | Is one unique ID enough? | Solution for parallel runs |
|---|---|---|
| Order row in database | Usually sufficient if queries/cleanup use the right scope | Unique key + scoped queries + constraints |
| Table with global sequences/aggregates | Insufficient if assertions rely on `COUNT(*)` or ID ordering | Filtered queries, separate schema if testing global aggregates |
| Redis key/value | Sufficient if every key has a unique prefix and no `FLUSHDB` runs | `it:<scope>:...`, TTL, and deletion by key |
| Kafka topic | Insufficient if tests mutate retention/ACL or share subscriptions | Dedicated topics per suite/worker when needed, event ID filtering |
| Kafka consumer group | Insufficient if multiple test consumers compete for partitions/offsets | Dedicated group IDs or one coordinated scoped consumer |
| RabbitMQ queue | Messages with different event IDs still share routing/acks | Dedicated queues/bindings or coordinated topology |
| S3/object storage | Unique object keys usually suffice for GET/PUT | Run-based prefixes, avoid deleting the entire bucket |
| Payment sandbox | Unique keys do not prevent quota or account state collisions | Dedicated test accounts/merchants, stubs for regression |
| Global config/feature flags | Entity IDs do not isolate config | Configuration namespaces or separate environments/jobs |

**Rule for choosing isolation level:** if you only need to distinguish records and queries, unique IDs usually suffice. If a test alters configuration or deletes shared state, use dedicated resources or proper synchronization.

### 6.1. Do not infer isolation from `@Transactional`

Spring TestContext allows `@Transactional` on a test method to roll back certain changes afterward. However, rollback applies only within the transaction controlled by the test:

- A real HTTP server with `webEnvironment = RANDOM_PORT` handles requests in another thread/transaction.
- Kafka/RabbitMQ consumers process asynchronously and commit independently.
- Services using `REQUIRES_NEW` transaction propagation commit separately.
- Side effects already sent to Redis, HTTP dependencies, or brokers are not undone by a DB rollback.

If the goal is to verify **after-commit** behavior, let the business transaction genuinely commit and read from an appropriate transaction. Clean up state by other means or provision a dedicated database/schema. Never assume unique UUIDs solve all transaction issues.

### 6.2. Query by scope instead of counting the whole table

Suppose two workers write to the same `orders` table:

```sql
-- Easily polluted when the shared database holds other tests' data.
SELECT COUNT(*) FROM orders;

-- Checks only records owned by the current test.
SELECT COUNT(*)
FROM orders
WHERE tenant_id = :test_tenant
  AND idempotency_key = :test_request_key;
```

Scoped queries ensure assertions reflect the request under test. However, if the business requirement is "create no out-of-scope orders at all," isolate the environment strongly enough to measure before/after state accurately without noise from other workers.

## 7. Generating Unique Values for Messaging

Messaging involves at least four identifiers with distinct meanings:

1. **`eventId`:** identifies a logical event, used for deduplication.
2. **`correlationId`:** links messages/requests belonging to the same business flow.
3. **`message key / routing key`:** affects partitioning or routing; not necessarily always unique.
4. **`consumer group / queue name`:** determines consumers and offsets; may need suite-level isolation.

Example event fixture:

```json
{
  "eventId": "3d0ff9b5-25bd-4a37-b03c-518fecc133e8",
  "correlationId": "it_run12_worker2_83dc4ec2a30c4e2fa6f85c2a73e2d2fa",
  "orderId": "99b9d8a4-5bdd-4f80-862c-b76f02c7b94e",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "quantity": 2
}
```

This is illustrative data; in real tests, `eventId` and `correlationId` must be generated per invocation rather than copied from static examples.

### 7.1. Intentionally keeping the same event ID for duplicate tests

```java
FixtureScope scope = FixtureScope.create();

UUID eventId = scope.eventId();
String correlationId = scope.namespace();

OrderCreated event = new OrderCreated(
        eventId, correlationId, orderId, 2
);

publisher.publish(event);
publisher.publish(event); // Intentionally republish the SAME logical event.

// Wait for consumer processing, then assert only one reservation exists.
// Do not generate a new eventId before the second publish.
```

When testing a **new event** for the same order (e.g., `OrderCancelled` after `OrderCreated`), generate a new `eventId` while keeping `correlationId` linked to the flow if the contract requires it. Reusing the same event ID for two distinct events can cause deduplication to drop a valid event by mistake.

### 7.2. Bounded observation of asynchronous data

Tests should not call `Thread.sleep(5000)` and assume the message arrived. Use Awaitility or polling against business state:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() ->
        assertThat(
            reservationRepository.countByEventId(eventId)
        ).isEqualTo(1L)
    );
```

This example requires the Awaitility dependency and the corresponding repository method. Timeouts must be calibrated from CI measurements rather than blindly treating 15 seconds as universal.

**A subtle point:** asserting "no event appeared" in an async system is hard to prove with a single immediate read. For negative tests, establish a finite observation window, ensure processing/flushing completes, scope by event ID, and avoid concluding from a single instant right after sending.

### 7.3. Dedicated consumer groups are not enough in every topology

In Kafka, each consumer group normally receives its own stream of records from a topic. If two tests use **two different groups on the same topic**, each group can read **records belonging to the other test**. Distinct group IDs prevent offset contention across groups, but **do not automatically filter data per test**.

Appropriate options depending on the goal:

- Separate topics per run/worker/test suite when altering topology or needing strong isolation.
- Shared topic with consumers/filters/assertions keyed by `correlationId`/`eventId` and explicit offset management.
- Avoid unconditionally creating a brand-new topic per method if the broker has quotas, admin overhead, or difficult cleanup.
- If a test exercises routing/partitioning, keys must reflect the routing logic under test; do not force every message key to a UUID just to make it "unique."

In RabbitMQ, queues and bindings have different semantics from Kafka consumer groups; design according to the broker's topology rather than applying one naming scheme everywhere.

## 8. Unique Values for Redis, Files, S3, and External Services

### 8.1. Redis/cache

Example of scoped cache keys:

```java
FixtureScope scope = FixtureScope.create();
String cartKey = scope.redisKey("cart");
String sessionKey = scope.redisKey("session");

// Each test owns its own keys; cleanup deletes only this test's keys:
redisTemplate.delete(cartKey);
redisTemplate.delete(sessionKey);
```

If TTL is under test, **do not** delete the key before TTL assertions finish; clean up afterward. Never run `FLUSHALL` or `FLUSHDB` on a Redis instance shared with other workers.

### 8.2. Files and object storage

A key can include run, worker, invocation, and filename:

```text
integration-tests/<run>/<worker>/<test-nonce>/invoice.json
integration-tests/<run>/<worker>/<test-nonce>/receipt.pdf
```

When allocating keys, prefer test-generated identifiers, validate lengths and allowed characters per the storage API, and never construct paths directly from untrusted external filenames. Cleanup deletes only prefixes/objects owned by that invocation or run.

### 8.3. External sandboxes

Distinct `idempotencyKey` values still do not eliminate risks when multiple workers share a merchant account, quota, or sandbox state. For regression tests of `429`/`503` responses, timeouts, or invalid JSON, prefer controlled HTTP stubs. For compatibility tests truly needing a sandbox, use dedicated test accounts/namespaces per provider policy and avoid sending real transactions or emails.

**Do not ignore external systems' uniqueness constraints:** if a provider caps request IDs at 32 characters, a 60-character namespace is invalid input. Generate IDs conforming to the provider's contract (e.g., shortened UUID within allowed bounds if collision odds are acceptable), while logging a mapping between the short code and full scope for debugging.

## 9. Safe Cleanup When Multiple Workers Share Resources

Generating unique IDs is only half the solution. The other half is **knowing which resources belong to which worker/test so they can be cleaned up safely**.

### 9.1. Attaching ownership to fixtures

You can store `test_run_id`, `test_owner`, or `correlation_id` in test data if the schema/contract permits. When you do not want to alter the production schema, rely on unique business keys/external references, separate databases/schemas, or a dedicated test-only metadata table.

Example SQL cleanup by ownership key:

```sql
-- Delete only the order and dependent data belonging to scope X.
DELETE FROM order_items
WHERE order_id IN (
    SELECT id FROM orders WHERE idempotency_key = :key
);

DELETE FROM orders
WHERE idempotency_key = :key;
```

This example assumes matching tables and foreign keys and solely illustrates deletion order. In a real schema, account for all foreign keys, outboxes, payment states, and cleanup transactions. In multi-tenant schemas, include `tenant_id` in predicates to avoid touching other tenants.

**Never run `DELETE FROM orders` without a `WHERE` clause or `TRUNCATE` on a shared database**, as it can wipe other workers' data. Full-table resets are appropriate only when the resource was provisioned exclusively with no concurrent users.

### 9.2. Clean up after asynchronous tasks finish

If a test publishes an event and immediately deletes the order, the consumer may process the event after cleanup and report "order not found." That is a fixture lifecycle bug, not necessarily a product bug.

Recommended sequence:

1. Create fixtures with dedicated scope and IDs.
2. Execute the request/event.
3. Wait until final state or expected error condition is recorded.
4. Assert results using the test's IDs/correlation IDs.
5. Clean up test-owned resources in dependency order.
6. Surface any cleanup errors and retain enough logs for diagnosis.

Do not let a cleanup exception mask the original assertion failure. With ephemeral per-CI-job resources, you can tear down the job's container/database after collecting logs, provided no other test still uses it.

### 9.3. What if a test is killed midway?

`@AfterEach` or `finally` is not guaranteed to run if the process is killed, the runner disconnects, or the pipeline is forcefully canceled. With shared sandboxes/clusters, build out-of-band cleanup for orphaned resources:

- Embed run ID and timestamp/expiry metadata in prefixes when supported by the system.
- Run a scheduled job/TTL/janitor to reap expired, unowned namespaces/records.
- Ensure cleanup targets only test-tagged resources, never production data.
- Capture reports/logs before destroying resources if possible.
- Bound resource quotas tests may allocate to prevent unbounded accumulation.

Never treat a test finishing cleanly as proof that all non-DB side effects were removed.

## 10. When to Use Dedicated Schemas or Containers Instead of Dedicated IDs

| Scenario | Isolation level to consider | Reason |
|---|---|---|
| Testing CRUD with independent records | Dedicated IDs in a shared test DB | Fast, assertions scoped by ID |
| Testing unique constraints on a small dataset | Dedicated IDs + real constraints | Catches races/constraints in the DB engine |
| Tests modifying migrations or schemas | Dedicated database/schema per job/suite | Prevents DDL changes while other workers run |
| Tests running `TRUNCATE` or resetting global sequences | Dedicated database/container | Avoids wiping other workers' state |
| Tests creating/deleting topics, DLQs, ACLs | Dedicated broker namespace/topic/queue | Separates messaging config and state |
| Tests with multiple independent consumers on one topic | Dedicated consumer groups/offset policies, possibly separate topics | Controls who receives whose events |
| Tests upgrading DB/broker versions or fault injection | Dedicated container/service | Avoids disrupting other tests |
| Multi-service deployment and network tests | Ephemeral environment/namespace | Verifies deployments with explicit state and versions |

A per-class Testcontainers `PostgreSQLContainer` can provide strong isolation for that class. However, if multiple methods in the class share `@Container static`, data is still shared across methods. Choose matching fixtures and cleanup before enabling JUnit parallel execution.

### 10.1. Spring TestContext and container lifecycles

Spring TestContext can cache application contexts across classes with compatible configurations. A `static @Container` managed by JUnit Jupiter normally stops at the end of the class lifecycle. If a cached context still points its datasource to a stopped container, the next class fails with connection errors.

Therefore, align container lifecycles with context lifecycles or manage context recreation as needed. Suite/singleton containers require explicit data resets and clean shutdowns; do not speed up CI via container reuse while neglecting fixture ownership.

## 11. Organizing Parallel JUnit Execution and Multiple CI Workers

A test suite can run concurrently at several levels:

- **Within one JVM:** JUnit runs methods/classes in parallel.
- **Across multiple JVMs/forks:** the build tool spawns multiple worker processes.
- **Across multiple shards/CI workers:** the pipeline splits the suite across runners.
- **Across multiple concurrent pipelines:** two PRs or CI runs share a staging/broker/sandbox environment.

A `static AtomicLong` produces unique numbers **within one JVM**, but resets in every fork or runner. A CI-provided run ID may also be identical across shards of the same workflow. Therefore, combine **run/worker scoping** for easy diagnosis with a **strong per-invocation nonce** to prevent collisions.

### 11.1. Passing environment variables to workers

A pipeline can pass illustrative variables such as:

```text
TEST_RUN_ID = <ID of the pipeline run>
TEST_WORKER_ID = <shard or worker ID>
```

Values must be generated or mapped from your CI system; never hardcode `TEST_WORKER_ID=1` across all workers. When omitted, `FixtureScope` still falls back to a random UUID to distinguish invocations.

If you need a **run-level** resource (such as a database or topic created once and shared across all methods), derive its name from the run ID, while preventing two independent pipelines from colliding on run IDs from different CI systems. Add a project/repository namespace and a per-run allocated token.

### 11.2. Do not substitute random IDs for concurrency coordination

Two tests with different orders that both update an inventory summary table for the **same SKU** can still contend on locks or alter total stock. In that case, you need to:

- Create a dedicated SKU/stock item per test if business semantics permit.
- Or run a coordinated concurrency test that intentionally accepts contention as the test condition.
- Or isolate databases/schemas/tenants.
- Or limit parallelism for the subset of tests that genuinely require shared global state.

Do not blindly increase retries or timeouts when failures stem from tests mutating shared resources. Random IDs cannot fix every race condition.

## 12. Designing a Test Matrix to Verify Fixture Independence

| ID | Scenario | Assertion to prove |
|---|---|---|
| F01 | Two invocations create `FixtureScope` | Namespaces and business keys differ |
| F02 | Same scope calls `idempotencyKey()` twice | Returns the exact same value |
| F03 | Two workers run the same test | No record/key collisions; queries stay scoped |
| F04 | Request retried with the same key | Only one business outcome per contract |
| F05 | Two distinct events share a correlation ID | Different event IDs, traces the same flow |
| F06 | Same event published twice | Consumer produces at most one side effect if idempotency is contracted |
| F07 | Two tests share a Redis instance | Test A's keys/TTLs/cleanup do not affect B |
| F08 | Two tests share a Kafka topic | Consumers assert only events in their scope; clear group/offset strategy |
| F09 | Worker A cleans up while worker B still runs | Only A's data is deleted |
| F10 | Test fails before cleanup | End-of-job/TTL mechanism reaps orphaned resources |
| F11 | Repeated or parameterized tests | Each invocation gets a new nonce and trace metadata |
| F12 | Scaling parallelism from 1 to many workers | Equivalent business outcomes, no collision-induced flakiness |

Tests F01–F02 can be unit tests for the helper; F03–F12 are **integration design and verification conditions**. You do not need to turn all of them into heavy E2E tests. Testing directly at the risky boundary yields sharper, easier-to-diagnose signals.

### 12.1. Intentional parallel contention tests

When proving the system survives two concurrent requests with the same key, a test must **deliberately share** the idempotency key, launch two real concurrent tasks, and coordinate their start. That is a clearly defined exception, not a fixture bug.

When testing two independent users placing orders, create two customer IDs and two request keys. If both also touch the same SKU's stock, decide explicitly whether you are verifying stock contention correctness or trying to avoid cross-test interference, and reflect that in the test name and Given–When–Then.

## 13. Common Fixture Design Mistakes

| Mistake | What happens | Fix |
|---|---|---|
| Using `System.currentTimeMillis()` as a unique ID | Two workers can generate the same millisecond | Strong UUID/nonce and appropriate scope |
| Using the same `Random(seed)` to generate IDs across all workers | Generates identical sequences | Use seeds for reproducible data, independent nonces for IDs |
| Using only the method name | Same test on multiple runners collides | Combine run/worker + invocation UUID |
| Truncating UUIDs too short | Collision odds rise across many invocations | Preserve sufficient entropy or use full UUIDs |
| Generating a new key on every retry in an idempotency test | Stops testing retry behavior | Keep the same key for the same logical request |
| Reusing the same event ID for two distinct events | Consumer drops a legitimate event by mistake | Give each logical event its own ID; reuse ID only for duplicates |
| `SELECT COUNT(*)` on a shared table | Assertions depend on external test data | Query by key/tenant/correlation scope |
| Unscoped `DELETE`/`TRUNCATE` on a shared DB | Deletes other workers' data | Clean up by ownership or use dedicated resources |
| Assuming a separate Kafka group filters test data | Still reads other tests' records in the topic | Correlation filters/offsets or separate topics |
| Creating a new namespace while keeping fixed cache keys | Cache still collides | Scope every stateful resource |
| Waiting via fixed sleep then cleaning up | Consumer processes after fixture deletion | Await final state, clean up afterward |
| Generating IDs without logging the scope | Hard to trace failing data back to worker/run | Safely record ID/correlation in test reports |
| Not cleaning up on canceled jobs | Orphaned test resources accumulate | Owner- and run-scoped TTL/janitors |
| Sharing one sandbox account across all cases | External quotas/state cause interference | Stubs for regression, controlled sandbox accounts |

## 14. Practice Exercise: Fixtures for Multiple Workers

**Context:** A Spring Boot application has an order creation API writing to PostgreSQL. After commit, the system publishes `OrderCreated` to Kafka; an inventory consumer creates a reservation record. CI has four workers, each running the same integration test suite against shared database/broker resources.

### Requirements

1. Design `FixtureScope` per invocation so two workers executing the same test name still generate distinct data.
2. Create `customerId`, `idempotencyKey`, `orderId`, `eventId`, and `correlationId` with appropriate lifecycles.
3. Write an API retry case sending the same idempotency key twice and asserting only one order exists.
4. Write a duplicate-event case publishing the same event ID twice and asserting one reservation exists.
5. Configure consumer groups/topics or event filters to avoid consuming other workers' results.
6. Design ownership-based cleanup so one worker never deletes another worker's data.

### Suggested solution: Identifier table

| Identifier | When generated? | When reused? |
|---|---|---|
| `runId` | Start of CI run | All workers in the same run |
| `workerId` | When provisioning a CI worker/shard | Invocations within that worker |
| `scopeId` | Start of each test invocation | Every step of that test |
| `customerId` | When building the customer fixture | Requests referring to the same customer |
| `idempotencyKey` | When constructing a logical request | All retries of that same request |
| `orderId` | When DB creates the order or fixture seeds it | Reads, updates, publishes for the same order |
| `eventId` | When creating a logical event | Duplicate deliveries of that event |
| `correlationId` | When starting a business flow | API → service → outbox → broker → consumer |

**Critical check:** If every test already uses a distinct UUID yet parallel runs still fail, what other resource is shared? Inspect database cleanup, Kafka groups, topics, caches, stock SKUs, global sequences, and sandbox accounts before blaming the UUID generator.

### 14.1. A measurable completion criterion

Run a small suite covering order creation, retry, and duplicate events on one worker, then scale to multiple workers and repeat enough times to uncover interference. Track:

- Non-reproducible failure rate.
- Whether any unintended unique constraint collisions occur.
- Whether any test reads or deletes another worker's data.
- Whether any event/consumer picks up wrong data or hits timeouts.
- Execution time and resource cleanup duration.

The repeat count should be chosen by the team based on cost and criticality; repeating many times **does not prove the system is completely free of race conditions**. Concurrency bugs appearing only under different loads or timings still need dedicated coordinated tests.

## 15. Checklist Before Enabling Fixtures in Parallel CI

- [ ] Identified which resources are shared across methods, classes, processes, workers, and CI runs.
- [ ] Every test invocation gets a new scope ID sufficiently unlikely to collide across the shared boundary.
- [ ] Business keys, emails, cache keys, file keys, and event IDs follow clear policies.
- [ ] Values required to remain stable for retries/duplicates are generated once and reused properly.
- [ ] Real database constraints enforce critical uniqueness/idempotency rules.
- [ ] Assertions query by ownership rather than relying on global state.
- [ ] Consumer groups/topics/routing/offsets are configured to fit the broker sharing model.
- [ ] Tests never wipe/reset other workers' resources; cleanup has clear order and scope.
- [ ] Async side effects finish or synchronize before cleanup runs.
- [ ] Tests respect `@Transactional` rollback boundaries and verify committed state when needed.
- [ ] Resource names comply with character/length limits of databases, brokers, file stores, or providers.
- [ ] Test reports include scope/correlation IDs to locate data and logs without exposing secrets.
- [ ] CI has mechanisms to reap orphaned data/resources when runs are canceled.
- [ ] Verified with multi-worker parallel execution, not solely single-test runs.

## Conclusion

**Generating unique values** is foundational for running multiple integration tests or CI workers concurrently without reading, overwriting, or deleting one another's data. A solid approach combines **run → worker → invocation → entity** scoping, strong UUIDs/nonces, and keeping business keys stable during intentional retries or duplicate deliveries. Even so, **uniqueness does not replace isolation**: you must still choose appropriate boundaries for databases, schemas, topics, consumer groups, caches, and cleanup, verify real transactions and side effects, and rely on system constraints to protect critical invariants. Embedding these rules into fixture helpers, JUnit/Spring TestContext, and Testcontainers makes test suites far more dependable as worker counts grow in CI.
