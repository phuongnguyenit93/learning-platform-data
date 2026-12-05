# Network and Data Isolation Between Tests

## 1. The Isolation Contract: Tests Must Never Alter Each Other's Outcomes

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, `@ApplicationModuleTest` suites verify the behavior of individual Spring application modules, alongside `ApplicationModules.verify()` protecting architectural boundaries and dependency rules. When Testcontainers brings real PostgreSQL, Kafka, RabbitMQ, or Redis into tests, **a properly working container does not automatically mean tests are isolated**.

Consider two concurrently running tests:

- Test A publishes `OrderPaid(orderA)`, and the shipping listener inserts `Shipment(orderA, READY)`.
- Test B publishes `OrderPaid(orderB)` and waits for B's shipment.
- Both share the PostgreSQL container, the `shipments` table, and the Spring `ApplicationContext`.

If A's callback executes an unconditional `DELETE FROM shipments`, it can delete B's row. If B merely asserts "at least one shipment exists," B can pass because of A's row even when B's listener never ran. **Test outcomes depend on scheduling**, no longer verifying actual business behavior.

**A verifiable isolation contract requires:**

1. **Addressing:** A client in environment A resolves only aliases and endpoints belonging to A, except for intentionally shared dependencies.
2. **Data:** Queries/assertions in A never mistakenly read records, messages, or cache entries belonging to B.
3. **Writes/deletes:** Setup and cleanup in A never modify or delete fixtures belonging to B.
4. **Timing:** Async tasks and retries from A never corrupt B's outcome after A completes.
5. **Lifecycle:** A never stops a network, container, or connection pool that B is still using.
6. **Reproducibility:** Running a test alone, running the full suite, reversing order, and running in parallel must all yield the same verdict against the contract.

| Isolation Layer | Common Mechanism | What Is **Not** Automatically Guaranteed |
| --- | --- | --- |
| **Network** | `Network.newNetwork()`, `withNetwork(...)`, per-network aliases | External databases outside the network having separate data |
| **Container/process** | Dedicated instances/containers per test or suite | Bind-mounted data or external services being separated |
| **Database/schema** | Dedicated databases/schemas or business-ID-scoped fixtures | Spring singletons, broker offsets, independent async tasks |
| **Message/cache** | Topic/queue/group/key prefixes, event IDs/correlation IDs | Listeners having committed to DB, end-to-end exactly-once |
| **Scheduling** | No shared mutable globals; `@ResourceLock` when truly needed | Network isolation or locking across **two CI jobs** |

**No single annotation guarantees all six conditions.** Design must start from which resources are shared, which tests run in parallel, and which evidence must be observed.

## 2. Docker Networks: What Scope Do Aliases and Hostnames Belong To?

Testcontainers supports Docker user-defined networks:

```java
Network network = Network.newNetwork();

GenericContainer<?> redis =
        new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
                .withNetwork(network)
                .withNetworkAliases("cache");
```

Here `Network` is `org.testcontainers.containers.Network`; `GenericContainer` and `DockerImageName` also belong to Testcontainers. This is a configuration snippet; containers must be started and networks closed along the proper lifecycle.

There are **two distinct connection paths**:

| Path | Right Endpoint | When Used |
| --- | --- | --- |
| **JVM/JUnit on host → container** | `container.getHost()` + `container.getMappedPort(port)` or `postgres.getJdbcUrl()` | Spring `DataSource`, HTTP/JDBC tests running on the machine/runner |
| **Container A → Container B on the same Docker network** | `<network-alias>:<internal-port>` | App container calling Redis `cache:6379`, DB `db:5432` |

From **another container on the same network**, `cache` is a DNS name/alias. From the **JVM on the host**, `cache` is normally **not** a directly resolvable hostname. Conversely, the JVM's mapped port should not be hardcoded for container-to-container communication.

### Creating a Dedicated Network per Group

```java
try (Network networkA = Network.newNetwork();
     Network networkB = Network.newNetwork()) {
    // Start containers belonging to each network within this scope.
}
```

The two networks have separate DNS scopes, so the `cache` alias can exist in **both A and B** without conflict. A client attached to A resolves A's `cache`; a client attached to B resolves B's `cache`.

**Limitations to understand:**

- Per current Testcontainers Java documentation, a container attaches to at most **one** custom network via this networking API.
- User-defined networks do not replace authentication/authorization on PostgreSQL, Kafka, or Redis.
- If a container also **publishes ports to the host**, clients with host access can connect via the host/mapped port; never treat a private network as an absolute security firewall.
- If two tests still hit the **same external PostgreSQL** or external Kafka cluster, putting client containers on separate networks does not isolate data on that server.
- With `Testcontainers.exposeHostPorts(...)` or special host access, you intentionally open an extra path; enable only when the contract test genuinely requires it.

**Rule:** network isolation governs *who resolves which endpoint via Docker DNS*, whereas data isolation governs *who can see or mutate business state*.

## 3. JUnit Verifying Two Networks Sharing an Alias Without Data Cross-Talk

The standalone runnable example below creates **two Redis servers**, one on network A and one on network B. Both carry the `cache` alias. Each network gets its own "probe" container using `redis-cli` to query the alias within **its own network**.

There is no need to publish Redis ports to the host; every query runs inside the probe containers via `execInContainer(...)`. This verifies the **real network + data path**, rather than just comparing configuration strings.

```java
package com.acme.testing;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.Network;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;

class DockerNetworkIsolationTests {

    private static final DockerImageName REDIS =
            DockerImageName.parse("redis:7.4-alpine");

    @Test
    void sameAliasResolvesToDifferentRedisByNetwork()
            throws Exception {

        try (Network a = Network.newNetwork();
             Network b = Network.newNetwork();

             GenericContainer<?> redisA = new GenericContainer<>(REDIS)
                     .withNetwork(a)
                     .withNetworkAliases("cache")
                     .waitingFor(Wait.forLogMessage(
                             ".*Ready to accept connections.*\\n", 1)
                             .withStartupTimeout(Duration.ofSeconds(60)));

             GenericContainer<?> redisB = new GenericContainer<>(REDIS)
                     .withNetwork(b)
                     .withNetworkAliases("cache")
                     .waitingFor(Wait.forLogMessage(
                             ".*Ready to accept connections.*\\n", 1)
                             .withStartupTimeout(Duration.ofSeconds(60)));

             GenericContainer<?> probeA = new GenericContainer<>(REDIS)
                     .withNetwork(a)
                     .withCommand("sh", "-c",
                             "echo probe-ready; sleep 600")
                     .waitingFor(Wait.forLogMessage(
                             ".*probe-ready.*\\n", 1));

             GenericContainer<?> probeB = new GenericContainer<>(REDIS)
                     .withNetwork(b)
                     .withCommand("sh", "-c",
                             "echo probe-ready; sleep 600")
                     .waitingFor(Wait.forLogMessage(
                             ".*probe-ready.*\\n", 1))) {

            redisA.start();
            redisB.start();
            probeA.start();
            probeB.start();

            assertThat(a.getId()).isNotEqualTo(b.getId());

            var writeA = redisA.execInContainer(
                    "redis-cli", "SET", "shared-key", "alpha");
            var writeB = redisB.execInContainer(
                    "redis-cli", "SET", "shared-key", "beta");

            assertThat(writeA.getExitCode()).isZero();
            assertThat(writeB.getExitCode()).isZero();

            var readA = probeA.execInContainer(
                    "redis-cli", "-h", "cache",
                    "GET", "shared-key");
            var readB = probeB.execInContainer(
                    "redis-cli", "-h", "cache",
                    "GET", "shared-key");

            assertThat(readA.getExitCode()).isZero();
            assertThat(readB.getExitCode()).isZero();
            assertThat(readA.getStdout().trim()).isEqualTo("alpha");
            assertThat(readB.getStdout().trim()).isEqualTo("beta");
        }
        // Reverse close order: probes -> Redis servers -> networks.
    }
}
```

### What Is Verified?

1. `Network.newNetwork()` creates two Docker networks with distinct IDs.
2. `redisA` and `redisB` both use the `cache` alias, but on **two different networks**.
3. `SET shared-key alpha` and `SET shared-key beta` write to **two separate Redis processes**.
4. Probe A resolves `cache` via DNS on network A and reads `alpha`; probe B reads `beta`.
5. Neither dataset **crosses into the other** despite identical keys and aliases.
6. `try-with-resources` closes containers before networks, even if an assertion throws.

**Do not overgeneralize:** this test does not prove Docker networks block an actor with Docker daemon access, nor does it prove two Redis servers sharing an external persistence volume would be safe. It verifies the exact *path and state* the test sets up.

### Run Conditions and Interpreting Failures

- Requires JUnit 5, AssertJ, Testcontainers Core, and a Docker-compatible runtime; uses Java with `var` and `try-with-resources`.
- Redis image `redis:7.4-alpine` includes `redis-cli`, `sh`, and `sleep`; that is why the same image serves as the probe.
- `Wait.forLogMessage(...)` waits for startup logs; if upgrading the image changes log output, switch to an equivalent readiness strategy. A timeout at startup is a **readiness** failure, not a Redis key isolation bug.
- If both probes return the same value, inspect network attachment/aliases instead of blindly raising timeouts.
- If the CI Docker runtime restricts network creation, the test fails before assertions; fix runner permissions and infrastructure.

An **evidence-backed network isolation test** should observe behavior from both sides like this, rather than merely asserting `withNetwork(...)` was called.

## 4. Network Scope and Cleanup Lifecycle Must Stay Aligned

Networks, containers, and Spring contexts can live across different scopes.

| Desired Scope | Appropriate Management | What to Avoid |
| --- | --- | --- |
| **One JUnit method** | `try (Network n = Network.newNetwork(); GenericContainer<?> ... )` | Closing the network before containers finish using it |
| **One JUnit class** | Create network in class setup; manage containers/teardown in the same class | Letting `@AfterEach` close the network between methods |
| **One Spring `ApplicationContext`** | Declare containers as Spring beans or import matching lifecycle configs | JUnit `static @Container` stopping before a cached context closes |
| **Multiple test classes in one JVM** | Network/containers owned by an explicit shared scope | One class calling `network.close()` while another class still needs it |
| **One CI job** | Isolated runner/daemon, resources tagged to the job | Deleting Docker networks/containers from another job |

`Network` implements `AutoCloseable`; `GenericContainer` also provides close/stop. In Section 3's example, resources are declared **network first, containers second**, so Java closes the containers before calling `Network.close()`.

### Do Not Confuse "Exposed Port" with "Private Network"

If Redis A only needs to talk to probe A on **the same Docker network**, publishing `6379` to the host is unnecessary. When Java/JDBC tests **run from the host**, they need the mapped port and container host returned by Testcontainers.

Never hardcode `localhost:5432`/`localhost:6379` because:

- Testcontainers assigns dynamic mapped ports to avoid collisions between test processes.
- On remote Docker/CI setups, the container host may not be `localhost`.
- A host address is not equivalent to an alias inside a user-defined Docker network.

### Do Not Use Networks to Mask Data Bugs

If two tests hit the **same Redis server** from two separate client Docker networks (via a host route or gateway), both still mutate the same `shared-key`. To keep data independent, use **distinct Redis instances**, distinct key prefixes, or separate databases/namespaces per contract.

## 5. PostgreSQL: Choosing Isolation Levels from Business Keys to Dedicated Containers

Most flaky tests in `@ApplicationModuleTest` come from **shared data**, not from lacking a dedicated Docker network.

| Isolation Level | Strategy | Best For | Limits / Risks |
| --- | --- | --- | --- |
| **Row/business key** | `UUID.randomUUID()`; query and `DELETE WHERE order_id = ?` | Concurrent CRUD/event-flow tests on a shared DB | Global queries, triggers, sequences, retries can still interact |
| **Test transaction rollback** | `@Transactional` with Spring TestContext | Repository tests writing only inside the test transaction | **Does not roll back** independent transactions committed by `Scenario`/async listeners |
| **Dedicated schema** | Schema per suite/test context + matching datasource/migrations | Multiple tables, SQL names, and datasets needing separation | `search_path`/default schema/connection pools must match; switching schemas on a shared datasource is risky |
| **Dedicated database** | Separate database name + credentials/migrations | Large integration suites/partitions | Shared PostgreSQL process still shares instance CPU/locks and certain globals |
| **Dedicated container** | `PostgreSQLContainer` per test class/suite/method | Migration tests, retry/recovery, destructive DDL | Higher startup, RAM, and Docker resource cost |

**Practical default:** if tests only insert/read/delete shipments by `orderId`, unique IDs, ID-scoped predicates, and conditional cleanup usually suffice. When tests verify **migrations from an empty state**, destructive schema/global DDL, or uncontrolled recovery, use a **dedicated database/container**.

### Anti-Pattern: Global Cleanup

```sql
-- Dangerous in a shared database when tests run in parallel:
DELETE FROM shipments;
TRUNCATE TABLE shipments CASCADE;
```

Test A can wipe Test B's row before B asserts. `TRUNCATE ... CASCADE` can also wipe multiple related tables.

**Test-scoped cleanup:**

```sql
DELETE FROM shipments WHERE order_id = ?;
```

If business logic also writes `shipment_items`, `audit_entries`, or outbox rows, clean up **by the same correlation/business key** in proper foreign-key order. Tables lacking a correlation ID need a different fixture/test-namespace strategy.

### Why Is `@Transactional` Insufficient?

`Scenario.publish(...)` creates its stimulus in a new transaction to trigger transactional listeners, and `@ApplicationModuleListener` runs **after commit, asynchronously, in its own transaction**. Data from those transactions **does not automatically roll back** when JUnit rolls back the test transaction.

For Given state that an async listener in another transaction must read, ensure setup **committed** before publishing. Use `TransactionTemplate` when the test has no outer transaction; if it does, separate setup or transaction propagation explicitly.

## 6. `@ApplicationModuleTest`: Independent Shipment Data Despite Sharing PostgreSQL

This example uses real PostgreSQL, a Spring-managed Testcontainer, and two test methods sharing the same context configuration. It verifies that each `OrderPaid(id)` creates a shipment only for the **current ID**, reads the result **after commit**, and cleans up without deleting another method's data.

### 6.1. Container Configuration per Spring Context

For **Testcontainers Java 2.x**:

```java
package com.acme.shipping;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.postgresql.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class ShippingPostgresTestConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer shippingDatabase() {
        return new PostgreSQLContainer("postgres:17-alpine")
                .withDatabaseName("shipping_test")
                .withUsername("test")
                .withPassword("test");
    }
}
```

Requires compatible Spring Boot / Spring Modulith / Testcontainers BOMs, `spring-boot-testcontainers`, `testcontainers-postgresql`, the JDBC driver, and the application's JDBC/JPA starter. **Do not** annotate this bean with `@Testcontainers`/`@Container`: the container is Spring-managed and lives alongside a potentially cached `ApplicationContext`.

### 6.2. Target Schema and Implementation

Illustrative PostgreSQL migration (must use a non-conflicting real migration version in your project):

```sql
CREATE TABLE shipments (
    order_id UUID PRIMARY KEY,
    status   VARCHAR(32) NOT NULL
);
```

Event in the `order` module's public API:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

Repository in the `shipping` module:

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

    void saveReady(UUID id) {
        jdbc.update("""
                INSERT INTO shipments(order_id, status)
                VALUES (?, 'READY')
                ON CONFLICT (order_id)
                DO UPDATE SET status = EXCLUDED.status
                """, id);
    }

    Optional<String> statusOf(UUID id) {
        List<String> values = jdbc.query(
                "SELECT status FROM shipments WHERE order_id = ?",
                (rs, rowNum) -> rs.getString(1), id);
        return values.stream().findFirst();
    }

    int countOf(UUID id) {
        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM shipments WHERE order_id = ?",
                Integer.class, id);
        return count == null ? 0 : count;
    }

    void deleteByOrderId(UUID id) {
        jdbc.update(
                "DELETE FROM shipments WHERE order_id = ?", id);
    }
}
```

Listener in the `shipping` module:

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

`ON CONFLICT` reduces the risk of duplicate **rows** when an event is re-sent. It does not prove exactly-once semantics for external side effects (Kafka, email, external carriers).

### 6.3. Two JUnit Methods, One Isolation Principle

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
@Import(ShippingPostgresTestConfig.class)
class ShippingDataIsolationTests {

    @Autowired ShipmentRepository shipments;
    @Autowired TransactionTemplate transactions;

    @Test
    void orderAIsIndependent(Scenario scenario) {
        assertIsolatedShipment(scenario);
    }

    @Test
    void orderBIsIndependent(Scenario scenario) {
        assertIsolatedShipment(scenario);
    }

    private void assertIsolatedShipment(Scenario scenario) {
        UUID id = UUID.randomUUID();
        UUID unrelatedId = UUID.randomUUID();

        assertThat(shipments.statusOf(id)).isEmpty();

        scenario.publish(new OrderPaid(id))
                .andCleanup(() ->
                        transactions.executeWithoutResult(tx ->
                                shipments.deleteByOrderId(id)))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> shipments.statusOf(id),
                        value -> value.filter("READY"::equals).isPresent())
                .andVerify(value -> {
                    assertThat(value).contains("READY");
                    assertThat(shipments.countOf(id)).isEqualTo(1);
                    assertThat(shipments.statusOf(unrelatedId)).isEmpty();
                });

        assertThat(shipments.statusOf(id)).isEmpty();
    }
}
```

**What the test verifies:**

1. Each invocation generates a different `UUID`; tests do not depend on JUnit running A/B in a specific order.
2. `Scenario.publish` emits the input event **once**, without repeating the stimulus inside the polling supplier.
3. `forStateChange(...)` re-queries the database until `READY` appears for `id`; it will not pass on `Optional.of("PENDING")` or another test's row.
4. `andVerify(...)` asserts that exact row rather than asserting over the whole table.
5. `andCleanup(...)` deletes **the current ID's** row in a separate transaction. The callback executes after `Scenario` finishes—whether succeeding or failing—once registered.
6. The final assertion verifies cleanup on the **happy path**. If `Scenario` throws, the trailing statement does not execute—so do not treat that line as proof of failure-path cleanup.

This example can be implemented inside a Spring Boot project that **already has migrations, a datasource, and a transaction manager**. It cannot run simply by copying the test class alone without application/DB setup.

**Important note:** if `Scenario` times out while the listener is still running or later retries occur, the cleanup callback can run **before** late side effects appear. In recovery/async tests with unpredictable retries, choose stronger isolation (a dedicated database/container, awaiting explicit task completion, or controlled end-of-lifecycle cleanup).

## 7. Event and Transaction Isolation: Correlation IDs Must Be in Every Wait

A dedicated Docker network **does not prevent** Spring application events from tests sharing an `ApplicationContext` from being misread. TestContexts can be cached; executors, singleton beans, and event publishers can be shared.

### False-Pass Case

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentPrepared.class)
        .toArrive();
```

If another test just published `ShipmentPrepared` for a different order, this test can pass even before the current `orderId`'s shipment finishes processing.

### Waiting for the Exact Event Instance

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentPrepared.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.orderId()).isEqualTo(orderId));
```

`ShipmentPrepared` is a **project-defined** output event; Section 6's example listener only writes to the DB, so this event-based snippet is a **contract variant** for applications that actually emit `ShipmentPrepared`.

**Three correlation layers should align:**

- Stimulus: `OrderPaid(orderId)`.
- Observation: DB predicate `WHERE order_id = ?` or matcher `event.orderId()`.
- Cleanup: `DELETE ... WHERE order_id = ?` or deleting publications/fixtures by the matching ID.

### Event Registry and Late Tasks

When Spring Modulith's persistent Event Publication Registry is enabled, a failed/pending publication can be retried/resubmitted after the first test finishes. Event handlers need **idempotency**, and recovery tests should use isolated database/registry fixtures. Never wipe the entire registry table if multiple tests share the same DB.

**Observing an event does not mean the DB committed:** a listener might emit a Spring event **before its transaction commits**. When the contract is "DB is ready," prefer `andWaitForStateChange(...)` querying committed state before cleaning up.

### Why Doesn't Rollback Automatically Protect Event Flows?

`@Transactional` on a JUnit test only rolls back the TestContext-managed transaction. Independent transactions committed by `Scenario` and `@ApplicationModuleListener` are **not automatically rolled back**. Therefore:

- Given data needed by an async listener must commit before the stimulus.
- Assertions must wait for the true final state.
- Cleaning up committed data requires a separate transaction or an isolated test database.
- If a handler publishes to Kafka/AMQP, DB rollback cannot "recall" a message already sent to the broker.

## 8. Brokers, Caches, and Namespaces: A Separate Network Is Not Enough

A single Kafka broker or RabbitMQ server **can be reached by multiple tests over different network paths**. When sharing the server, internal state is still shared.

| Technology | State That Can Interfere | Isolation Strategy |
| --- | --- | --- |
| **Kafka** | Topics, consumer groups, offsets, retained messages | Dedicated topics per suite when clean topology is needed; dedicated probe groups; per-test record keys/`eventId` |
| **RabbitMQ** | Exchanges, queues, bindings, unacked/redelivered messages | Dedicated queue/exchange namespaces; routing keys/correlation IDs; owner-scoped queue cleanup |
| **Redis** | Keys, TTLs, locks, sessions, rate limits | Key prefixes `it:<runId>:<id>`; prefix-scoped cleanup or dedicated Redis/container |
| **PostgreSQL** | Rows, sequences, locks, schemas, event registry | Business keys + cleanup; dedicated schemas/databases for global state |

### Kafka: Topic, Group, and Key Are Three Separate Targets

Example names generated per **suite run**:

```java
String runId = UUID.randomUUID().toString().replace("-", "");
String topic = "shipping-requests-it-" + runId;
String consumerGroup = "shipping-probe-" + runId;
String recordKey = orderId.toString();
```

In a real test, `topic` and `consumerGroup` must be wired into **producer, consumer, and admin/topic declarations** before Spring clients/listeners start. Simply generating three strings inside a test method **does not** make `@KafkaListener` switch its registered topic.

Record verification must check **topic, key, and payload/`eventId`**, not merely "some message arrived." For tests proving the business consumer processed the event, check committed DB state rather than Spring `PublishedEvents` alone.

**A dedicated consumer group does not erase old records:** a fresh group using `auto.offset.reset=earliest` reads retained records from earlier tests. Hence correlation IDs/record keys and offset/topology strategies are still essential.

### RabbitMQ: Never Purge a Shared Queue

If Test A purges `shipping.requests` in `@AfterEach` while Test B is waiting for delivery, B can time out. If each suite needs clean topology, create dedicated queues per run ID, configure bindings properly, and delete **only that suite's queues** after consumers stop.

With custom exchanges, check exchange + binding + routing key; a healthy broker does not prove messages routed to the right queue.

### Redis: Never Randomize Keys Only in Assertions

When sharing a Redis container, actual application code must use the test/suite prefix for **every write**, not just test queries. For example:

```java
String key = "it:" + runId + ":" + orderId + ":shipment";
```

When production handlers hardcode `shipment:<orderId>`, a local `key` variable inside a test won't make the handler adopt that prefix. Either inject the namespace via explicit configuration or provision dedicated Redis instances/databases.

## 9. Parallel Tests, Spring Context Cache, and Diagnostic Scenarios

Even sound network and DB isolation can be broken by mismatched **lifecycles**.

### JUnit Static Containers Differ from Spring Bean Containers

- `@Testcontainers` + **instance `@Container`**: JUnit extension starts/stops per **method**.
- `@Testcontainers` + **static `@Container`**: starts/stops per **class**.
- `@TestConfiguration @Bean @ServiceConnection`: Spring Boot starts/stops per **`ApplicationContext`**, which may be cached across classes.

If JUnit stops a `static @Container` after Class A while Spring keeps reusing the cached context containing A's datasource in Class B, B can hit `Connection refused`. Across multiple `@ApplicationModuleTest` classes sharing a context, **Spring-managed** containers are usually a better fit.

**The Testcontainers JUnit Jupiter extension is documented as tested for sequential execution; parallel execution with the extension is not officially supported.** When running module tests in parallel, never assume all lifecycle combinations are safe simply because your tests use unique UUIDs.

### Locking Global Operations That Cannot Be Namespaced

A test that genuinely must alter a shared schema can use JUnit Jupiter `@ResourceLock`:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(
        value = "shared-shipping-schema",
        mode = ResourceAccessMode.READ_WRITE)
@Test
void migratesSharedSchema() {
    // Intentional shared DDL/schema operation.
}
```

The lock is enforced by the JUnit engine across tests **declaring that same resource key**; it does not lock another CI process or external DB client. Never use locks as an excuse to skip ID-scoped cleanup in CRUD tests.

### Runbook: Test Passes Alone, Fails in the Full Suite

| Symptom | Layer to Check | How to Prove Root Cause |
| --- | --- | --- |
| Probe on network A reads B's value | Docker network/alias | Log `Network.getId()`, container attachments, and query from **both** probes |
| Test B gets `Connection refused` after A | Container/context lifecycle | Check who stops the container; check whether Spring cached the context |
| Duplicate key on PostgreSQL | Fixtures/state | Find hardcoded `orderId` or uncleaned rows from a prior test |
| B passes even with listener B disabled | Overly broad assertion | Force ID-scoped queries/matchers; never use `count(*) > 0` |
| B times out while A runs concurrently | Cleanup/race | Look for `deleteAll()`, `TRUNCATE`, or schema resets from A |
| Kafka consumer misses messages | Groups/offsets/assignments | Check group, assignment, `auto.offset.reset`, and key |
| RabbitMQ receives wrong payload | Queues/routing | Check queue/binding namespaces and correlation IDs |
| Deleted row reappears | Async retries/event registry | Correlate transactions, retry logs, and post-cleanup writes |
| Another CI job loses its container | Docker runner/resource owner | Check resource labels, network/volume ownership; never run global prune |

**Diagnose in order:** check network endpoints → actual datasource/broker → fixture IDs → transaction commits → assertion predicates → cleanup → async listeners/retries → lifecycle and CI concurrency. Never increase `Thread.sleep` or timeouts before identifying the exact layer.

## 10. CI Verification, Checklist, and Practice Exercises

A meaningful test suite should include **two independent proofs**:

- **Network isolation test:** two Docker networks share the `cache` alias; Redis A/B hold distinct values; probes on A/B read their own values.
- **Data isolation / module test:** two `Scenario` invocations use distinct `orderId`s; DB queries wait for `READY` for the exact ID; cleanup never deletes the other invocation's fixtures.

Alongside those, run:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void boundariesRemainValid() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` must be replaced with the real Spring Boot application class. `ApplicationModules.verify()` needs no Docker and does not replace network/data tests; conversely, two isolated Redis containers will not catch `shipping` importing `order.internal.*`.

### Recommended Execution Matrix

| Run Mode | Defects Targeted |
| --- | --- |
| Run Test A alone repeatedly | Baseline stability, no reliance on stale fixtures |
| Run A then B, then reverse order | State leakage and order dependency |
| Run full suite with context caching | Container lifecycle and singleton leakage |
| Run in parallel under supported configuration | Cleanup races, shared groups/locks |
| Run on a clean runner | Real migrations/bootstrap and network permissions |
| Run failure/retry tests with dedicated DB/broker | Late side effects and idempotency |

**Checklist before marking a module test complete:**

- [ ] Every group requiring isolation has `Network.newNetwork()` or equivalent network separation; no accidental global aliases.
- [ ] JVM → container paths use `getHost()/getMappedPort()` or typed connection URLs; container → container paths use network aliases/internal ports.
- [ ] Host ports are not published unnecessarily; networks are not treated as an absolute security boundary.
- [ ] Networks and containers have clear lifecycles/owners; containers close **before** networks.
- [ ] Every test uses its own business ID; every query, event matcher, and cleanup uses that ID.
- [ ] No wiping whole tables/topics/queues while other tests use them.
- [ ] Given data is committed when async listeners must read it; never rely on JUnit rollback for `Scenario`.
- [ ] Committed state awaited via explicit predicates; no arbitrary delays.
- [ ] Events/outbox/retries have idempotency strategies and stronger isolation where required.
- [ ] Spring TestContext cache and container lifecycles do not conflict.
- [ ] For brokers, topics/queues, consumer groups, offsets, and correlation IDs are kept distinct.
- [ ] Dedicated clean-DB migration/schema tests exist rather than relying on accidental DB reuse.
- [ ] CI runtime allows network creation, provides ample resources, and never deletes another job's resources.
- [ ] `ApplicationModules.verify()` remains in the architectural quality gate.

### Practice Exercises with Answer Hints

1. **Two identical aliases:** Spin up two Docker networks, each with a Redis instance aliased `cache`. Write a probe on each network and prove `shared-key` values do not cross-read. *Hint:* `Network.newNetwork()`, `withNetworkAliases(...)`, `execInContainer(...)`.
2. **Host vs. network:** An app container calls `cache:6379` successfully, yet a host Java test cannot resolve `cache`. Why? *Hint:* DNS aliases are scoped to the Docker network; the JVM uses `getHost()/getMappedPort()` if ports are published.
3. **Global cleanup:** Test A runs `DELETE FROM shipments` after B saved its shipment. Why does B time out? *Hint:* delete by `orderId`.
4. **Misguided rollback expectation:** A test uses `@Transactional` with `Scenario.publish`. Why does the listener-committed row remain after the test? *Hint:* new transactions / async listener.
5. **Mismatched event ID:** Test B receives A's `ShipmentPrepared` and passes. How do you fix the matcher? *Hint:* `event.orderId().equals(orderIdB)`.
6. **Stale Kafka records:** Two distinct consumer groups on the same topic still see old records. What else is needed? *Hint:* offset strategy and event IDs/keys; separate groups do not clear retention.
7. **Context cache:** JUnit `static @Container` stops after Class A while the Spring context stays cached. How do you fix the lifecycle? *Hint:* Spring-managed container bean.
8. **Schema migrations:** A test alters the `public` schema and cannot run in parallel. What isolation is stronger than row-level? *Hint:* dedicated schema/database/container, or `@ResourceLock` if unavoidable.
9. **Async cleanup:** `Scenario` times out, cleanup deletes the row, then a retry recreates it. What should change in the test? *Hint:* await meaningful final lifecycle, enforce idempotency, dedicated DB for recovery tests.
10. **Quality gate:** Why do two properly isolated networks still fail to prove the app obeys module dependencies? *Hint:* add `ApplicationModules.verify()`.

## References

- [Testcontainers Java — Networking and communicating with containers](https://java.testcontainers.org/features/networking/): `Network.newNetwork()`, aliases, host/mapped ports, custom networks, and cleanup via `AutoCloseable`.
- [Testcontainers Java — JUnit 5 integration](https://java.testcontainers.org/test_framework_integration/junit_5/): instance/static `@Container`, lifecycles, and parallel execution caveats.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): Spring-managed container beans, `@ServiceConnection`, and interactions with Spring TestContext caching.
- [Spring Framework — TestContext Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): cache keys, eviction, and context lifecycles.
- [Spring Framework — Transaction Management in Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html): test-managed transactions and rollback boundaries.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, state/event waiting, and new transactions.
- [Spring Modulith — Scenario.When Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): `andCleanup(...)` after Scenario completion.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, publication registry, and retries.
- [Spring Modulith — Verification](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and dependency rules.
- [JUnit Jupiter — ResourceLock](https://docs.junit.org/5.14.4/api/org.junit.jupiter.api/org/junit/jupiter/api/parallel/ResourceLock.html): locking shared resources across tests inside the JUnit engine.
