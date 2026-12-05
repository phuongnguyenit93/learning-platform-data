# Container Reuse and the Risk of Shared State

## 1. Why Is Reusing Containers Both Useful and Dangerous?

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, we verify Spring Modulith's **architectural boundaries** using `ApplicationModules` and module dependency rules; and verify **behavior** via `@ApplicationModuleTest`, events, databases, integration, and CI quality gates.

In the **Testcontainers** chapter, restarting PostgreSQL, Kafka, or RabbitMQ for every test can be expensive: pulling images, booting processes, creating schemas, running migrations, connecting clients, and waiting for readiness. **Container reuse** reduces part of that overhead.

Yet the critical question is not merely:

> "Can we reuse a container?"

It is also:

> **"When a container is reused, what state from the previous test remains, and how do we ensure the next test stays independent?"**

For example, Test A publishes `OrderPaid(A)` and the shipping listener inserts `Shipment(A, READY)`. If PostgreSQL remains running when Test B starts:

- The `shipments` table may still hold A's record.
- Test B using a hardcoded ID may hit a unique constraint error.
- Queries without an ID filter may accidentally read A's shipment and produce a **false pass**.
- The Event Publication Registry may still hold pending retry publications from A.
- A's asynchronous listener might finish **after B starts**.
- A Kafka consumer reusing a group may have shifted offsets.
- Spring's mutable singletons/caches may also retain A's state.

**Learning objective:** distinguish **reusing infrastructure** from **reusing data**, master the lifecycles of Testcontainers/Spring/JUnit, and design tests independent of other tests' state.

## 2. Four Distinct Reuse Scopes

The single word "reuse" can refer to very different behaviors.

| Scope | Mechanism | How Long Does the Container Live? | Does Data Persist? |
| --- | --- | --- | --- |
| **Within one JUnit class** | `@Testcontainers` + `static @Container` | From before the first method until after the last method of the test class | **Yes**, if not deleted |
| **Same Spring `ApplicationContext`** | `@TestConfiguration @Bean @ServiceConnection` | Tied to context lifecycle; may be cached across test classes | **Yes**, if not deleted |
| **Singleton container in one JVM** | A static container started manually, shared across test classes | Typically until JVM/test run exit unless stopped earlier | **Yes**, if not deleted |
| **Across multiple runs/JVMs** | `withReuse(true)` with opt-in Testcontainers reusable containers | May keep running after the test process exits | **Yes**, even across separate runs |

Do not conflate them:

- **Spring TestContext cache** is a Spring Framework mechanism; it does **not** mean Testcontainers experimental reuse is enabled.
- **`static @Container`** only shares within one test class via the JUnit extension; it does **not** guarantee survival for the whole Spring test suite sharing a context.
- **`withReuse(true)`** is an experimental Testcontainers feature requiring opt-in config and special lifecycle handling; it is **unsuitable as a default in CI**.
- **A fresh container** also does not automatically mean fresh application state everywhere if Redis, a broker, a singleton, or an external service is shared.

### Distinguishing Four Layers of State

| State Layer | Examples | Can It Leak Between Tests? |
| --- | --- | --- |
| **Spring** | Singleton maps, caches, mock configs, executors | Yes, when `ApplicationContext` is cached |
| **Database** | Rows, sequences, transaction logs, migration history | Yes, when reusing a DB/container |
| **Event/message** | Event registry, Kafka offsets, RabbitMQ queues, retry state | Yes, even after a test method finishes |
| **External system / JVM** | Static fields, files, HTTP stubs, external Redis | Yes; wiping PostgreSQL does not wipe them |

**Principle:** keep infrastructure reusable when beneficial, but **never implicitly share business fixtures**.

## 3. Timeline Diagram: Container Still Alive After Test A Ends

```mermaid
sequenceDiagram
    participant A as Test A
    participant S as Spring ApplicationContext
    participant P as PostgreSQL Testcontainer
    participant L as @ApplicationModuleListener
    participant B as Test B

    Note over S,P: Container bean reused with the same context
    A->>S: Scenario.publish(OrderPaid(A))
    S->>L: After commit, async processing
    L->>P: INSERT shipment(A, READY)
    P-->>L: COMMIT
    P-->>A: findByOrderId(A) = READY
    Note over A: A asserts and cleans up A
    A-->>S: Test A finishes

    B->>S: Test B starts on the same context
    Note over B,P: PostgreSQL/schema still exist
    B->>P: findByOrderId(B)
    P-->>B: No record for B
    B->>S: Scenario.publish(OrderPaid(B))
    S->>L: Processes B
    L->>P: INSERT shipment(B, READY)
    P-->>B: findByOrderId(B) = READY
    Note over B: B asserts and cleans up B
```

The diagram depicts **a sound design**: each test uses a distinct ID, waits for the DB commit, and cleans up by ID. If A calls `deleteAll()` while B is running, or B only queries `SELECT COUNT(*) FROM shipments` without filtering by order, sharing the container causes race conditions or false passes.

## 4. Why Is a Spring-Managed Container Usually the Safer Choice?

Spring Boot lets you define containers as **Spring beans** in the test context. Spring Boot documentation highlights:

- Container beans are created and started **before** beans that depend on them.
- Container beans are stopped **after** beans using them are destroyed.
- Container beans are normally started **once per `ApplicationContext`**.
- When Spring TestContext caches the same context, multiple tests/test classes can share one container instance.

This is **context-scoped reuse**, not the experimental `withReuse(true)` mechanism.

### 4.1. Reference Dependencies

Example using **Testcontainers Java 2.x** and PostgreSQL:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-testcontainers</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-postgresql</artifactId>
    <scope>test</scope>
</dependency>
```

This example assumes compatible Spring Boot BOM, Spring Modulith BOM, and Testcontainers dependency management. If a project still uses Testcontainers 1.x, the artifact is `org.testcontainers:postgresql` and the class import is `org.testcontainers.containers.PostgreSQLContainer`; do not mix versions.

To run real migrations, the application also needs Flyway/Liquibase and version-compatible PostgreSQL dependencies. A complete Maven file also includes the Spring Boot parent/plugins; the snippet above focuses only on the relevant dependencies.

### 4.2. Declaring the PostgreSQL Container as a Test Bean

File `src/test/java/com/acme/shipping/SharedPostgresTestConfig.java`:

```java
package com.acme.shipping;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.postgresql.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class SharedPostgresTestConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer postgres() {
        return new PostgreSQLContainer("postgres:17-alpine")
                .withDatabaseName("shipping_test")
                .withUsername("test")
                .withPassword("test");
    }
}
```

In Testcontainers Java 2.x:

- The PostgreSQL artifact is `testcontainers-postgresql`.
- Import `PostgreSQLContainer` from `org.testcontainers.postgresql`.
- The `PostgreSQLContainer` type **does not use `<?>` generics** as in 1.x code.
- Do not call `start()` or `stop()` manually inside this bean method; Spring Boot manages the lifecycle.

`@ServiceConnection` lets Spring Boot generate `ConnectionDetails` for `DataSource`. It does not automatically wipe the DB before each test. When the Spring context is cached, the container and its data persist.

### 4.3. Importing Configuration into the Target Module Test

```java
package com.acme.shipping;

import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
@Import(SharedPostgresTestConfig.class)
class ShippingModuleDatabaseTests {
    // Actual tests live here.
}
```

`@ApplicationModuleTest` defaults to bootstrapping the module containing the test class (`STANDALONE`), here `shipping`. The PostgreSQL container does not make Spring automatically boot all other modules. If the shipping handler is the bean under verification, place the test class in the shipping module package or configure bootstrapping explicitly.

### 4.4. One Context Does Not Mean One Test Method

Spring Framework caches `ApplicationContext` by **configuration** (cache key), not by test method name. Factors like `@Import`, properties, bean overrides, test customizers, and context settings determine whether two test classes share a cache key.

Therefore, never assume "all classes share one PostgreSQL container" if their configurations differ, nor assume "every class always gets a fresh container." To know for sure, inspect Spring TestContext cache and container lifecycle logs.

## 5. Defining the Business Scenario: Shipping Persisting a Shipment

Suppose the `order` module publishes `OrderPaid`, and the `shipping` module receives the event and saves a `READY` shipment in PostgreSQL.

### 5.1. Public Event Contract

`src/main/java/com/acme/order/OrderPaid.java`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

An event in the root package `com.acme.order` is part of the public module API under default Spring Modulith conventions. If the project places events in a subpackage, expose it via a named interface; never let `shipping` import internal classes from `com.acme.order.internal.*`.

### 5.2. Migrations/Schema

A realistic migration might define:

```sql
CREATE TABLE shipments (
    order_id UUID PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    carrier VARCHAR(32) NOT NULL
);
```

Use the application's Flyway/Liquibase migrations to create the table inside the PostgreSQL container. The filename/version must fit the existing migration chain—never create a duplicate `V1` file conflicting with the real app.

**When reusing a container, migrations do not automatically "drop and recreate" for each test.** Flyway keeps a version history table; adding or editing migrations after a container has already been used must be verified like a real schema upgrade rather than relying on stale data matching by chance.

### 5.3. JDBC Repository with Idempotent Upsert

`src/main/java/com/acme/shipping/ShipmentRepository.java`:

```java
package com.acme.shipping;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class ShipmentRepository {

    private final JdbcTemplate jdbc;

    ShipmentRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void saveReady(UUID orderId) {
        jdbc.update("""
                INSERT INTO shipments(order_id, status, carrier)
                VALUES (?, 'READY', 'STANDARD')
                ON CONFLICT (order_id)
                DO UPDATE SET
                  status = EXCLUDED.status,
                  carrier = EXCLUDED.carrier
                """, orderId);
    }

    Optional<String> statusOf(UUID orderId) {
        List<String> rows = jdbc.query(
                "SELECT status FROM shipments WHERE order_id = ?",
                (rs, index) -> rs.getString(1), orderId);

        return rows.stream().findFirst();
    }

    int countByOrderId(UUID orderId) {
        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM shipments WHERE order_id = ?",
                Integer.class, orderId);
        return count == null ? 0 : count;
    }

    void deleteByOrderId(UUID orderId) {
        jdbc.update("DELETE FROM shipments WHERE order_id = ?", orderId);
    }
}
```

Records are keyed by `order_id`. `ON CONFLICT` prevents duplicate rows if the same event is processed again. However, **UPSERT on the shipment table does not automatically make all other side effects idempotent**, such as calling a carrier API or publishing a Kafka message.

### 5.4. After-Commit Listener

`src/main/java/com/acme/shipping/ShippingHandler.java`:

```java
package com.acme.shipping;

import com.acme.order.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingHandler {

    private final ShipmentRepository shipments;

    ShippingHandler(ShipmentRepository shipments) {
        this.shipments = shipments;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        shipments.saveReady(event.orderId());
    }
}
```

`@ApplicationModuleListener` runs after the source transaction commits, asynchronously and in its own transaction. When Testcontainers is reused, **Test A's listener might still be executing** when JUnit starts Test B; hence, wait for an appropriate completion signal.

## 6. Independent Tests on a Reusable PostgreSQL Container

Within an `@ApplicationModuleTest` class, two test methods normally share the same Spring context/container bean, yet each test must have **its own data identity**.

`src/test/java/com/acme/shipping/ShippingIsolationTests.java`:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import com.acme.order.OrderPaid;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.transaction.support.TransactionTemplate;

@ApplicationModuleTest
@Import(SharedPostgresTestConfig.class)
class ShippingIsolationTests {

    @Autowired ShipmentRepository shipments;
    @Autowired TransactionTemplate transactions;

    @Test
    void firstOrderIsIndependent(Scenario scenario) {
        verifyReadyShipment(UUID.randomUUID(), scenario);
    }

    @Test
    void secondOrderIsIndependent(Scenario scenario) {
        verifyReadyShipment(UUID.randomUUID(), scenario);
    }

    private void verifyReadyShipment(UUID orderId, Scenario scenario) {

        // GIVEN: unique orderId for this test; do not assume a blank DB.
        assertThat(shipments.statusOf(orderId)).isEmpty();

        scenario.publish(new OrderPaid(orderId))
                .andCleanup(() ->
                        transactions.executeWithoutResult(tx ->
                                shipments.deleteByOrderId(orderId)))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> shipments.statusOf(orderId),
                        status -> status.filter("READY"::equals)
                                .isPresent())
                .andVerify(status -> {
                    assertThat(status).contains("READY");
                    assertThat(shipments.countByOrderId(orderId))
                            .isEqualTo(1);
                });
    }
}
```

### Why Does This Example Prevent State Leakage?

1. **No test-order dependency:** neither test depends on a record created by the other.
2. **Unique ID:** `UUID.randomUUID()` prevents business key collisions.
3. **Explicit Given:** asserts no record exists yet for the current ID.
4. **Single stimulus:** `Scenario.publish(new OrderPaid(orderId))` triggers the shipping flow.
5. **Right state:** the supplier queries PostgreSQL until `READY`, rather than merely waiting for an internal Java event.
6. **Meaningful assertion:** `countByOrderId(orderId) == 1` confirms one shipment for that ID.
7. **Targeted cleanup:** deletes only the current order's row inside its own transaction.

Testcontainers does not do this automatically. It is the **test design** that keeps each method's data isolated even when the container is reused.

### Two Things to Remember

- **Container reuse ≠ fixture reuse:** the container lives longer; test data must be created/cleaned per contract every time.
- **Cleanup code can run when a test fails:** `Scenario.andCleanup(...)` helps clean up side effects, though it does not replace cleaning up Given data created before `Scenario` starts.

## 7. Transactions: Why `@Transactional` Is Not Enough to Wipe Data

Spring TestContext normally rolls back transactions managed by `@Transactional` on a test. However, Spring Modulith's `Scenario.publish(...)` / `stimulate(...)` runs the stimulus in a **new transaction** to support transactional listeners.

`@ApplicationModuleListener` also runs in its own after-commit transaction. Therefore:

> Data **independently committed** by Scenario and listeners does not automatically roll back merely because the JUnit method has `@Transactional`.

Anti-pattern example:

```java
@Transactional
@Test
void assumesListenerChangesAreRolledBack(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderPaid(orderId))
            .andWaitForStateChange(
                    () -> shipments.statusOf(orderId),
                    status -> status.filter("READY"::equals)
                            .isPresent())
            .andVerify(status -> assertThat(status).contains("READY"));

    // Wrong if you believe JUnit's rollback will delete the shipment
    // committed by @ApplicationModuleListener in a separate transaction.
}
```

**Solution:** clean up in an explicit transaction such as `TransactionTemplate`, or provision a dedicated database/schema per test suite and reset under controlled lifecycle management.

### Given Also Needs to Commit If Read by a Listener in Another Transaction

If Given inserts an `OrderRow` in an uncommitted test transaction, an async listener will not see that data under standard isolation levels.

Proper setup when **there is no outer transaction**:

```java
transactions.executeWithoutResult(tx ->
        orders.insertPaidOrder(orderId));

scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipments.statusOf(orderId),
                status -> status.filter("READY"::equals).isPresent())
        .andVerify(status -> assertThat(status).contains("READY"));
```

`orders` is a hypothetical application repository; the minimal example in Section 5 does not require an orders table. `TransactionTemplate` with default `REQUIRED` propagation only commits after the callback if there is **no** enclosing outer transaction. If the test has an outer transaction, commit Given in an independent transaction before the stimulus.

## 8. Cleanup When Multiple Tables Have Foreign Key Relationships

A real handler may write to `shipments`, `shipment_items`, and `audit_entries`, or even publish to a broker. Deleting only `shipments` may violate foreign keys or leave audit state behind.

Illustrative helper:

```java
void cleanOrder(UUID orderId) {
    transactions.executeWithoutResult(tx -> {
        shipmentItems.deleteByOrderId(orderId);
        auditEntries.deleteByOrderId(orderId);
        shipments.deleteByOrderId(orderId);
        orders.deleteById(orderId);
    });
}
```

Here `shipmentItems`, `auditEntries`, and `orders` are beans **provided by the real project**, not Spring Modulith APIs. Deletion order must follow the real schema's foreign keys.

### Never Do Full-Table Cleanup When Tests May Run in Parallel

```java
// Dangerous with shared PostgreSQL:
@AfterEach
void cleanup() {
    jdbc.update("DELETE FROM shipments");
}
```

Test A could delete Test B's shipment while B is waiting for `READY`. Test B times out even though its listener worked properly.

Replace it with:

```java
transactions.executeWithoutResult(tx ->
        shipments.deleteByOrderId(orderId));
```

If a test truly requires a **completely blank** DB to verify migrations or global invariants, use a dedicated schema/database/container or explicit sequential locking; never wipe shared suite state during parallel execution.

### Cleanup Must Wait on a Strong Enough Signal

If a listener publishes a Spring event **before committing** to the DB, a test waiting on the event and immediately running cleanup can race with the in-flight transaction. Choose `andWaitForStateChange(...)` querying the DB from another transaction when committed data is the goal.

If secondary async tasks or retries can still run after the DB reaches `READY`, design a stronger completion signal or container/schema-level isolation. No timeout guarantees a task will "never run again" in the future.

## 9. JUnit-Style Reuse: `static @Container` Shares Only Within a Class

A common pattern with the Testcontainers JUnit extension:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.postgresql.PostgreSQLContainer;

@Testcontainers
class PostgreSqlJunitTests {

    @Container
    static PostgreSQLContainer postgres =
            new PostgreSQLContainer("postgres:17-alpine");

    @Test
    void firstTest() {
        // Shares the same container with secondTest().
    }

    @Test
    void secondTest() {
        // Database still contains firstTest's data unless cleaned up.
    }
}
```

Lifecycle under Testcontainers JUnit 5:

| Container Field | Start | Stop | Data Scope |
| --- | --- | --- | --- |
| `static @Container` | Before the class's methods | After the class's last method | Shared across methods |
| Instance `@Container` | Before each method | After each method | Typically isolated container per method |
| `@Bean` in Spring context | When context creates the bean | When context closes | Can be shared across test classes sharing a context |

**Warning:** the Testcontainers JUnit extension is documented as tested for sequential execution; do not assume it is parallel-safe without designing resource isolation.

### Conflict with the Spring Context Cache

Suppose test class A uses `@SpringBootTest` or `@ApplicationModuleTest` with `static @Container`; once class A finishes, the JUnit extension **stops the container**. Yet Spring TestContext may **keep caching the `ApplicationContext`**; class B with matching configuration may receive a datasource pointing to class A's **already-stopped** container URL.

Typical symptoms:

- Test A passes, Test B throws `Connection refused`.
- `DataSource` still holds the stale JDBC URL/port.
- Bean destruction at context shutdown fails because the external service already stopped.

**Recommendation for Spring Boot tests:** prefer `@TestConfiguration @Bean @ServiceConnection` or an appropriate container bean import so the container and context share lifecycles. Only use JUnit-managed containers when you explicitly need class-scoped lifecycle and control context caching.

## 10. Singleton-Style Reuse Within a Single JVM

Another strategy starts one container in a base class static initializer so multiple test classes share it. This is the **singleton container pattern**, **distinct** from experimental `withReuse(true)`.

```java
package com.acme.testinfra;

import org.testcontainers.postgresql.PostgreSQLContainer;

public abstract class SharedPostgresBase {

    protected static final PostgreSQLContainer POSTGRES =
            new PostgreSQLContainer("postgres:17-alpine");

    static {
        POSTGRES.start();
    }
}
```

Tests extending `SharedPostgresBase` can read `POSTGRES.getJdbcUrl()`. With Spring contexts, `@DynamicPropertySource` is usually declared on the base class or inherited configuration.

**Do not attach `@Container`/`@Testcontainers` to this singleton** if it must survive across multiple test classes: the JUnit extension will stop it after the first class.

**Limitations:**

- The container lives for the JVM lifetime, not across separate runs by default.
- State is shared **across every class** using the singleton.
- Harder to manage when test classes have different Spring context configurations or run across multiple JVM forks.
- If you want clean Spring context lifecycles, Spring Boot-managed container beans are usually clearer.

Having a static singleton **does not replace** cleanup, schema migrations, and correlation IDs. It only saves startup time; it does not provide test independence.

## 11. Experimental Reusable Containers: `withReuse(true)`

Testcontainers Java also offers **Reusable Containers (Experimental)**. It looks up a running container with a matching configuration and reuses it across **program runs**, rather than stopping it after the suite.

Official documentation warns:

- This feature remains **experimental** and behavior may change;
- Containers stay running after tests finish;
- Unsuitable for CI;
- Certain capabilities like networking/resource cleanup have limitations;
- Old containers carry over state, schemas, and data from prior runs.

### 11.1. Enabling Opt-In on a Developer Machine

Option 1: set an environment variable **on your personal machine**:

```text
TESTCONTAINERS_REUSE_ENABLE=true
```

Option 2: add to `~/.testcontainers.properties` on your personal machine:

```properties
testcontainers.reuse.enable=true
```

Never place a `testcontainers.properties` on the project's classpath to enable this for all collaborators. It is a personal environment preference, not something to silently enforce repository-wide or in CI.

### 11.2. Manual Start Without the JUnit Extension

```java
import org.testcontainers.postgresql.PostgreSQLContainer;

class LocalReusablePostgres {

    static final PostgreSQLContainer POSTGRES =
            new PostgreSQLContainer("postgres:17-alpine")
                    .withDatabaseName("local_reuse")
                    .withUsername("test")
                    .withPassword("test")
                    .withReuse(true);

    static {
        POSTGRES.start();
    }
}
```

**Usage conditions:**

- `withReuse(true)` only requests reuse; the environment must also opt in.
- Call `start()` manually.
- **Do not** let the JUnit extension or try-with-resources call `stop()/close()` if you want the container to outlive the process.
- Container configuration must **match** so subsequent runs recognize the previous container.
- When removing a reusable container, developers must clean it up manually; do not assume standard cleanup handles it.

**Do not combine `withReuse(true)` with `@Bean` and assume the container lives forever:** Spring manages bean shutdown when the context closes. Pick **one clear lifecycle owner**; Spring-managed beans have a different goal than cross-JVM reusable containers.

### 11.3. Why Avoid Experimental Reuse in CI?

A reliable pipeline requires **deterministic, reproducible starting state**. Containers surviving across jobs/runs can contain:

- Stale test data and old seeds;
- Flyway migration history applied at a previous revision;
- Stale Kafka topics/offsets/consumer groups;
- RabbitMQ queues with unacknowledged messages;
- Redis keys, caches, tokens, or files;
- Event Publication Registry entries still pending or failed.

When CI runners are reused, two pipelines can invisibly corrupt each other. Instead of `withReuse(true)`, rely on **Spring context caching** or standard Testcontainers lifecycles **within a single test run**, combined with intentional data resets.

## 12. Database Migrations and Schema Drift with Long-Lived Containers

Reusing PostgreSQL saves startup time, but can prevent migration tests from **reflecting a clean state**.

For example:

1. Run A applies a migration creating the `carrier` column.
2. Run B edits the code/migration while reusing container A.
3. Test B passes because the column already exists, even though a fresh database would fail migration.
4. Another developer boots a fresh container and hits a different error than B.

Or the reverse: Test B fails because an old schema mismatches new code, even though a clean DB with fresh migrations works fine.

### Solutions

- Ensure at least one test group applies **migrations from an empty database** in CI.
- To verify schema upgrades, write dedicated **migration upgrade tests** with intentionally prepared prior state.
- Do not casually edit already-released migrations and expect reused containers to reflect the new state.
- Do not use `ddl-auto=create-drop` as the sole substitute for Flyway/Liquibase when production uses real migrations.
- Avoid resetting/dropping `flyway_schema_history` on a database actively used by other tests.

**Distinguish goals:** a clean database verifies bootstrapping from scratch; a populated database verifies upgrades/backward compatibility. Never blur the two due to container reuse.

## 13. Kafka and RabbitMQ Hold More State Than DB Rows

Reuse is not only hazardous with PostgreSQL. Brokers hold state **hidden from ordinary Java assertions**.

### 13.1. Kafka

| Shared State | Risk |
| --- | --- |
| Existing topic | Test passes due to stale topic even if topic-creation code is missing. |
| Consumer group offsets | A new consumer with the same group may skip records already read in an earlier test. |
| Messages / retention | A probe may pick up records from an earlier test if not filtering by `eventId`/`orderId`. |
| Partition assignment | Two consumers in the same group compete for partitions, making tests timing-sensitive. |
| Broker config/ACL | Tests miss new configuration because they reuse an old broker. |

Weak condition example:

```java
await().atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
                assertThat(probe.anyShipmentRequested()).isTrue());
```

If Kafka still holds Test A's message, Test B may pass before B's message arrives.

Stronger condition:

```java
UUID orderId = UUID.randomUUID();

await().atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
                assertThat(probe.findByOrderId(orderId)).isPresent());
```

`probe` is a **test-only consumer** provided by your app/test, not a built-in Testcontainers class. Broker tests must verify topic/key/payload and proper consumer groups. When proving a downstream consumer updated the DB, wait for committed DB state.

### 13.2. RabbitMQ

State that can persist after a test:

- Exchanges, queues, and bindings;
- Unacknowledged or requeued messages;
- Active consumer subscriptions;
- Dead-letter queues and retry queues;
- Routing keys or policies configured by a prior test.

If a test merely asserts a queue contains a message without checking a correlation ID, it can consume a message from a previous test. **Namespace queues per test/suite** or clean up selectively—never purge a queue still used by other tests.

### 13.3. Redis / Caches

A shared Redis Testcontainer can retain keys, TTLs, locks, or sessions from Test A. When testing caches, namespace keys per test, e.g., `test:<runId>:<orderId>`, and clean up that namespace. `@DirtiesContext` does not clear external Redis.

**General rule:** reusing processes/infrastructure is fine, provided you control **namespaces, keys, groups, topics, queues, and business state**.

## 14. Event Publication Registry, Async Listeners, and Retries

Spring Modulith provides the **Event Publication Registry** to track event delivery to transactional listeners when the corresponding persistence module is configured.

In a shared PostgreSQL container, the registry may still contain:

- Pending publications;
- Failed publications;
- In-flight publications;
- Completed publications (depending on completion mode and version).

If the application supports republishing/resubmission, a publication created by Test A **may be reprocessed** later. When that happens:

1. Test A observed its output event and finished.
2. Cleanup deleted A's shipment.
3. A's retry/resubmission fires afterward.
4. The listener recreates shipment A in the shared PostgreSQL DB.
5. Test B unexpectedly sees A's data or leftover registry state.

**Lesson:** `Scenario.toArrive()` only confirms a matching event arrived within the observation window; it does not prove no retries will happen later.

### Safe Approaches

- Pick a completion condition reflecting the **final committed transaction**, not merely "handler started."
- Use **business keys and idempotent handlers**; unique constraints / idempotent UPSERTs.
- Keep dedicated recovery tests with isolated database/broker fixtures.
- Do not truncate a shared event registry table just to "keep tests green."
- When testing registry lifecycles, pick APIs/contracts matching your Spring Modulith version and actual persistence configuration.
- Distinguish a "completed publication" from "downstream Kafka consumer processed it"; those are two separate contracts.

Not every application enables registry persistence; only write assertions against registry tables if the project includes the persistence module and creates the schema.

## 15. Parallel Execution: Reuse Increases Race Condition Risks

Spring tests can run sequentially or in parallel depending on JUnit/build configuration. When a shared container serves multiple tests:

- Tests A and B update the same hardcoded row;
- A's `@AfterEach` deletes B's data;
- Two Kafka consumers sharing a group receive records unpredictably;
- One test runs schema initialization while another queries;
- A's cleanup races with B's transactional listener;
- Shared thread/connection pools saturate and cause timeouts.

### Designing Independence by Business ID

```java
UUID orderId = UUID.randomUUID();

scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipments.statusOf(orderId),
                status -> status.filter("READY"::equals).isPresent())
        .andVerify(status -> assertThat(status).contains("READY"));
```

Add ID-scoped cleanup and proper transactions. For brokers, include a unique `eventId` or correlation key and dedicated consumer groups.

### When You Truly Have an Unsharable Global Resource

JUnit Jupiter provides `@ResourceLock`:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(
        value = "shared-schema-migration",
        mode = ResourceAccessMode.READ_WRITE)
@Test
void updatesGlobalSchema() {
    // Runs concurrently only with tests not contending for the same lock.
}
```

`@ResourceLock` only coordinates tests respecting that lock inside the test engine; it does **not** block other CI jobs or external processes. Use locks intentionally rather than as a substitute for data isolation whenever isolation is possible.

### Choosing Isolation Matching the Risk

| Risk | Preferred Solution |
| --- | --- |
| Multiple orders in the same table | Unique IDs, cleanup by `orderId` |
| Schema migrations / global DDL | Dedicated database/schema or sequential execution |
| Stale Kafka messages | Correlation IDs + group/offset strategy |
| RabbitMQ routing | Dedicated queue namespaces / exact bindings |
| Shared Redis keys | Per-test/suite key prefixes |
| Mutable singletons | Keyed resets or isolated contexts |
| Post-test async retries | Stop/await tasks per contract, isolated DB/namespaces |

## 16. `@DirtiesContext` Is Not a "Wipe Data" Button

Spring Framework uses `@DirtiesContext` to evict an `ApplicationContext` from the cache and create a fresh one when needed.

```java
@DirtiesContext(
        methodMode = DirtiesContext.MethodMode.AFTER_METHOD)
@Test
void changesGlobalSingletonConfiguration() {
    // Test intentionally dirties context state.
}
```

When the container is a **Spring bean**, closing the context stops the container bean; the next context may start a new container. However:

- `@DirtiesContext` **is not a SQL `TRUNCATE` command**.
- It does not wipe Kafka topics/offsets on an **external broker** or another reusable container.
- It incurs significant bootstrap overhead and undermines reuse efficiency.
- If an experimental reusable container is managed separately, closing the Spring context will not necessarily provision a service with clean state.

**Recommendation:** use `@DirtiesContext` when a test genuinely dirties the **Spring context**, not as a default DB cleanup tool. For committed data, clean up by business key or separate databases/schemas.

## 17. Runbook: Tests Pass Individually but Fail as a Suite

This is a classic symptom of state leakage, though resource exhaustion or timing can also cause it. Check in this order:

```mermaid
flowchart TD
    A["Passes alone, fails in suite"] --> B{"Which container is reused?"}
    B -->|"Spring bean"| C["Compare cache keys and context lifecycle"]
    B -->|"JUnit static @Container"| D["Check if container stopped after prior class"]
    B -->|"withReuse(true)"| E["Inspect state from previous run"]
    C --> F{"Connection error or bad data?"}
    D --> F
    E --> F
    F -->|"Connection refused"| G["Fix lifecycle / @ServiceConnection"]
    F -->|"Duplicate / false pass"| H["IDs, cleanup, schema/offsets"]
    F -->|"Async timeout"| I["Listener, retries, transactions, executors"]
    H --> J["Re-run with isolated fixtures"]
    I --> J
    G --> J
```

| Symptom | Likely Cause | Action |
| --- | --- | --- |
| Test B gets `Connection refused` after A | JUnit stopped container, Spring context stayed cached | Prefer Spring bean containers |
| Duplicate key on PostgreSQL | Reused DB has old rows / fixed IDs | Unique UUIDs and ID-scoped cleanup |
| Test passes even with handler disabled | Reading state/events from a previous test | Check correlation IDs and Given data |
| Flyway checksum mismatch | Migration changed against old schema/history | Enforce migration policy; test clean bootstrap |
| Kafka consumer misses new messages | Shared offsets/groups | Dedicated groups, unique keys, proper offset reset |
| RabbitMQ consumer receives stale messages | Queue kept pending messages | Queue namespaces or controlled cleanup |
| `Scenario` times out on CI | Slow async listener, congested DB pool, or wrong matcher | Log by `orderId`, inspect transactions/executors |
| DB row reappears after cleanup | Retries/resubmissions still active | Wait on stronger completion signal, enforce idempotency |
| Parallel tests delete each other's data | `deleteAll()` / global cleanup | Clean up by ID or isolate DBs |
| Many containers keep restarting | Test contexts have different cache keys | Standardize test config reasonably; measure cache stats |

### Inspecting the Spring Cache

Spring Framework supports DEBUG logging for the context cache:

```properties
logging.level.org.springframework.test.context.cache=DEBUG
```

You can observe cache hits/misses, new contexts, and evictions. The default cache size is bounded; when contexts are evicted or run in separate JVM forks, container beans may restart.

Never assume "every `@ApplicationModuleTest` shares one context": cache keys also depend on test properties, imports, mock/bean overrides, and other configuration attributes.

## 18. CI Quality Gate: Fast Yet Reproducible

A Spring Modulith CI pipeline should be layered:

```text
Quality gate
├── Java unit tests (no containers)
├── ApplicationModules.verify() (architecture)
├── Containerless @ApplicationModuleTest
├── @ApplicationModuleTest + PostgreSQL/Kafka/RabbitMQ
└── Dedicated migration / recovery / idempotency tests
```

Independent architecture test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` is the project's actual Spring Boot application class. `ApplicationModules.verify()` catches invalid module dependencies and API package violations **without Docker**. Conversely, container tests verify DB dialects, broker routing, and event flows **without automatically detecting internal package violations**.

### Reuse Rules for CI

- **Do not enable experimental `withReuse(true)` in CI** by default; CI needs reproducible state and thorough cleanup.
- You may use **Spring-managed container beans / context caching within a single run** to cut startup time, while data cleanup remains mandatory.
- Runners must have a Docker-compatible runtime, pinned image tags, bounded resources, and secure permissions.
- When testing migrations from scratch, use a **fresh empty database**.
- Tests exercising retries/recovery or global DDL deserve broader isolation than standard CRUD tests.
- Never let `@Transactional` on JUnit create a false sense of security about rolling back Scenario/listener commits.
- Never fix flaky tests with `Thread.sleep` or arbitrary timeout increases.
- To measure performance gains, compare **startup duration / container counts** and state-leakage defects before/after, rather than optimizing by guesswork.

### Acceptance Checklist

- [ ] Clearly selected the reuse model: JUnit class, Spring context, JVM singleton, or experimental cross-run.
- [ ] Know who starts/stops the container; never mix JUnit lifecycle with a singleton in a way that stops it prematurely.
- [ ] Spring tests prefer `@Bean @ServiceConnection` when lifecycle should track the context.
- [ ] Never implicitly assume a reused container has a clean database.
- [ ] Given data, events, matchers, repository queries, and cleanup all use unique IDs.
- [ ] Committed data from Scenario/listeners is cleaned up in appropriate transactions.
- [ ] No full-table/topic/queue wipes when running in parallel on shared resources.
- [ ] Strategy exists for async retries or tasks still running after a test.
- [ ] Consumer groups, offsets, queues/bindings, and Redis prefixes do not cross-talk.
- [ ] Clean-DB migrations have dedicated verification tests.
- [ ] `@DirtiesContext` used only when context reset is truly needed, never as DB cleanup.
- [ ] CI does not rely on `withReuse(true)` and runs `ApplicationModules.verify()`.

## 19. Practice Exercises

1. **Classifying reuse:** Explain the difference between `static @Container`, Spring `@Bean @ServiceConnection`, and `withReuse(true)`. Which mechanism can preserve containers across separate runs?
2. **Context cache:** Two `@ApplicationModuleTest` classes share configuration and use a Spring-managed PostgreSQL bean. Why might the container start only once? When would that differ?
3. **Mismatched lifecycle:** Class A uses `static @Container` stopped by JUnit, while Class B reuses the Spring context. Describe the resulting error and how to fix it.
4. **Two tests sharing an ID:** Replace random UUIDs with a fixed ID, omit cleanup, and run the suite twice. Predict duplicate key errors or false passes.
5. **Cleanup:** Write `andCleanup(...)` deleting a shipment by `orderId` in its own transaction; why is `deleteAll()` dangerous in parallel runs?
6. **Given:** An async listener needs to read `orders`. Why might a record inserted in an uncommitted test transaction be invisible? How do you create a committed Given?
7. **Event registry:** When Test A finishes with a pending publication, what can Test B experience if the registry and DB are reused?
8. **Idempotency:** The handler receives `OrderPaid(A)` again. Write a DB assertion proving only one shipment A exists; does that prove no duplicate Kafka message was emitted?
9. **Migrations:** A reusable container still holds Flyway history from an earlier revision. Name two kinds of drift that can arise and how to test clean-DB bootstrapping.
10. **Kafka:** Two tests share a consumer group and Test B misses a record with its ID. Explain offsets/partitions and how to design the probe.
11. **RabbitMQ:** A queue retains messages from a prior test. Propose naming/namespacing and cleanup approaches that avoid purging another test's data.
12. **@DirtiesContext:** When does this annotation help? Why doesn't it wipe an external reusable Kafka broker?
13. **Experimental reuse:** List opt-in configuration, `withReuse(true)`, how to start it, and why not to use it with `@Container` or in CI.
14. **Parallelism:** Two tests both run `DELETE FROM shipments` in `@AfterEach`. Point out the race condition and propose ID/fixture isolation.
15. **CI:** Design a quality gate with architecture tests, PostgreSQL module tests, migration-from-empty, and retry/idempotency tests. State which tests require a fresh DB/container.
16. **Diagnostics:** A test passes alone yet fails in the full suite. Create a 5-step runbook distinguishing container lifecycle, state leakage, transactions, and concurrency bugs.

**Answer hints:** (1) only experimental `withReuse` targets cross-run persistence; (2) Spring TestContext cache key; (3) Spring-managed bean; (4) data persists across tests; (5) delete by ID; (6) commit Given before listener; (7) retries create delayed side effects; (8) DB idempotency differs from message deduplication; (9) clean-DB migration verification; (10) groups/offsets/keys; (11) namespaces; (12) context is not the broker; (13) local opt-in + manual start; (14) isolation and `@ResourceLock` when necessary; (15) fresh DB for migrations; (16) inspect logs/cache/IDs/commits/retries.

## References

- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): container bean lifecycle, `@ServiceConnection`, JUnit extension, and Spring context cache caveats.
- [Spring Framework — TestContext Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): cache keys, hits/misses, eviction, and `@DirtiesContext`.
- [Testcontainers Java — Reusable Containers](https://java.testcontainers.org/features/reuse/): `withReuse(true)`, opt-in, manual lifecycle, warning against CI usage.
- [Testcontainers Java — JUnit 5](https://java.testcontainers.org/test_framework_integration/junit_5/): static/instance `@Container`, lifecycle, and parallel test notes.
- [Testcontainers — Lifecycle Management Guide](https://testcontainers.com/guides/testcontainers-container-lifecycle/): JUnit lifecycle, singleton container pattern, and Spring cache pitfalls.
- [Testcontainers — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): PostgreSQL container, module, and matching versions.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, new transactions, and `andCleanup`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, Event Publication Registry, retries, and completion modes.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` for architectural boundary checks.
- [JUnit Jupiter — Parallel Execution](https://junit.org/junit5/docs/current/user-guide/#writing-tests-parallel-execution): `@ResourceLock` and controlling shared resources.
