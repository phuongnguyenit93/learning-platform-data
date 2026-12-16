# Investigating Tests That Fail Only in CI or Full-Suite Runs

> **Chapter:** Diagnostics and Maintenance  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Scope:** Learn integration test design to verify real interactions across API, service, database, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable CI suite.

## Learning Objectives

After this lesson, you can:

1. Distinguish four failure patterns: tests that **fail even when run alone**, **fail only in the full suite**, **fail only in CI**, or **fail intermittently**; avoid calling every issue "flaky."
2. Plan **controlled reproductions** varying test order, parallelism, Spring `ApplicationContext`, database/container lifecycles, JDK/OS/images, seeds, timezones, and resources.
3. Capture evidence at the exact boundary: **JUnit results and root causes, HTTP responses, committed transactions, PostgreSQL queries/locks, Testcontainers logs, Docker daemon, Kafka consumer checkpoints, Hikari connection metrics, executor state**.
4. Investigate test-order dependencies, leaked fixture data, static singletons, `ThreadLocal`s, unreset mocks/stubs, cross-thread transactions, and the Spring TestContext cache.
5. Spot the differences between **Docker API reachable**, **container started**, **dependency ready**, **migrations valid**, and **business assertions valid**.
6. Diagnose failures involving **parallel tests, resource saturation, race conditions, eventual consistency, timeouts, networking, randomness, and clocks** without ignoring unexpected errors.
7. Author **JUnit Jupiter + Spring Boot + PostgreSQL Testcontainers** tests with isolated namespaces, state readbacks, bounded timeouts, safe cleanup, and CI-reproducible diagnostics.
8. Classify **FAIL_TEST / FAIL_INFRA / FAIL_SETUP / INCONCLUSIVE / NOT_RUN** and produce fixes, preventions, regression tests, and incident reports instead of merely retrying.

## 1. Why Does a Test PASS Alone Yet FAIL in the Full Suite?

Suppose a test verifies the item reservation API:

~~~text
ReservationApiIT.reserveTwoItems()
    POST /v1/reservations
    → Spring MVC
    → ReservationService @Transactional
    → JDBC/PostgreSQL Testcontainers
    → Assert HTTP 201 + one reservation + stock decreased by 2
~~~

When run alone:

~~~text
ReservationApiIT.reserveTwoItems()   PASS
~~~

Yet when run alongside other tests:

~~~text
InventoryConcurrencyIT.oversellGuard()    PASS
ReservationApiIT.reserveTwoItems()        FAIL
Expected stock=3, actual=1
~~~

Or on a local machine:

~~~text
./gradlew integrationTest  → PASS
~~~

In CI:

~~~text
./gradlew integrationTest  → FAIL
org.postgresql.util.PSQLException:
  Connection refused
~~~

**These two phenomena do not share a single default cause.**

A test that fails only when run with other tests may depend on **data, contexts, caches, mocks, global properties, ports, schedulers, test ordering, or a background worker**. A test that fails only in CI may be caused by **the Docker daemon, mapped ports, container images, architecture, credentials, CPU/RAM, timezone, JDK, Gradle tasks, database migrations**, or a race exposed only when CI runs slower.

Good investigation starts with **classifying evidence**, not editing assertions or raising `Thread.sleep`.

### 1.1. Four Symptom Groups to Separate

| Symptom | Example | Primary Hypothesis (Not Yet Conclusion) |
|---|---|---|
| **FAILS when run alone** | Same input always returns HTTP 500 | Logic, fixture, or config bug in test or app |
| **PASSES alone, FAILS in suite** | Duplicate rows after an earlier test | Shared state, test order, context/DB/cache leakage |
| **PASSES locally, FAILS in CI** | No Docker environment, timeout | Runtime, network, images, credentials, resources, or race |
| **Sometimes PASSES, sometimes FAILS** | 3 rows once, 2 rows next time | Non-determinism, concurrency, async readiness, randomness/time |

A single incident can span **multiple groups**: running the full suite in parallel in CI exhausts the Hikari pool, so local isolated runs PASS while CI full-suite runs FAIL. Never force a single label before gathering facts.

### 1.2. The Goal Is Pinpointing the Broken Layer, Not Making Tests Green Blindly

~~~mermaid
flowchart TD
    A[CI/full suite failure] --> B{Did the test actually execute?}
    B -->|No| X[NOT_RUN / build discovery]
    B -->|Yes| C{Did Docker/dependencies start?}
    C -->|No| D[INFRA / setup / image / network]
    C -->|Yes| E{Were app/context/migrations ready?}
    E -->|No| F[Spring wiring / migration / configuration]
    E -->|Yes| G{Was a business invariant violated?}
    G -->|Yes| H[Application bug or test isolation]
    G -->|Unclear| I[Async / timeout / incomplete evidence]
    H --> J[Controlled reproduction + smallest failing set]
    I --> J
    J --> K[Root cause + regression evidence]
~~~

A red pipeline because **PostgreSQL failed to pull its image** says nothing about whether reservation code is right or wrong; a red pipeline because **two reservations with the same `requestId` committed** is strong evidence of a data defect once containers, migrations, and fixtures are verified.

### 1.3. Terminology Glossary to Avoid Misdiagnosis

- **Flaky test:** same code, inputs, and nominally equivalent environment, yet outcomes vary unexpectedly; can stem from races, async timing, external dependencies, or unstable environments.
- **Order-dependent test:** B's outcome depends on whether A ran beforehand; an isolation defect or undeclared dependency.
- **Environment-dependent test:** requires infrastructure configuration that differs between local and CI, or relies on uncontrolled setup.
- **Shared-state leak:** a test leaves behind DB rows, Redis keys, Kafka offsets, static state, Spring beans, mocks, or background tasks affecting later tests.
- **Timeout/unknown outcome:** the caller ran out of wait budget without knowing whether an out-of-process operation committed.
- **Regression:** a contract or business invariant broke; never label it flaky merely because reruns occasionally PASS.

## 2. Golden Rule: Preserve the Failure Before Altering the Environment

### 2.1. What to Record Immediately Upon Seeing a Failure

~~~text
run_id / CI job URL / commit SHA
test suite, class, method, parameterized case
test execution status: failed / skipped / not discovered
full exception class and root cause
first failure timestamp and duration
runner OS + architecture
Java/Gradle/Spring/Testcontainers versions
Docker daemon version; image references/digests
Spring active profiles and migration version
JUnit parallel execution and Gradle forks
tenant/testRunId/requestId and random seed (test-safe)
observed HTTP status/body-code and DB invariant values
~~~

**Never** store tokens, Authorization headers, database passwords, Docker TLS private keys, raw user PII, or full environment dumps. Reproduction data must be **test-safe evidence**.

### 2.2. Keep the First Failure; Do Not Report Only Green Reruns

A sequence like:

~~~text
Run 1: FAIL (reservation count 2, expected 1)
Run 2: PASS
Run 3: PASS
~~~

does not prove the bug disappeared. It could be a 1-in-100 race. Preserve **run ID, fixture IDs, seed, runtime, selected tests, root exception, and DB readback** from the failing run. Never update the expected assertion to 2 just because that appeared in logs.

### 2.3. Do Not Change Multiple Variables at Once

If you simultaneously turn off JUnit parallelism, upgrade Java, swap the PostgreSQL image, increase timeouts, and add `@DirtiesContext` and the test PASSES, you have no idea what fixed it. Good investigation uses **controlled experiments**: change one justified axis at a time, compare FAIL/PASS counts, and preserve evidence.

### 2.4. Defining Outcomes of a Reproduction Experiment

| Outcome | Meaning | Next Step |
|---|---|---|
| REPRODUCED | Same failure fingerprint observed | Shrink test set / interleaving |
| NOT_REPRODUCED | Did not occur within trial count | Do not conclude bug is gone; shift axis/observation |
| DIFFERENT_FAILURE | Different error appeared | Classify independently; never mix fingerprints |
| BLOCKED_INFRA | Cannot run tests due to Docker/registry | Fix runtime before judging business logic |
| INCONCLUSIVE | Async operation still UNKNOWN or runner killed | Reconcile / collect more evidence |

**Failure fingerprints** should combine boundary + exception/error code + broken invariant—never exact stack-trace line numbers, which shift after refactors.

## 3. Reproduction Matrix: Vary Exactly One Dimension at a Time

### 3.1. A Typical Experimental Table

| Mode | Isolated | Class Only | Full Suite | Parallel | Runner |
|---|---|---|---|---|---|
| R1 | PASS | — | — | OFF | Local |
| R2 | — | FAIL | — | OFF | Local |
| R3 | — | — | FAIL | OFF | Local |
| R4 | — | — | Random FAIL | ON | Local |
| R5 | PASS | — | — | OFF | CI |
| R6 | — | — | FAIL | ON | CI |

From the matrix:

- If R1 PASSES and R2 FAILS, suspect state leaking between methods in the same class.
- If R2 PASSES and R3 FAILS, suspect shared contexts or fixtures across classes.
- If parallel OFF PASSES and ON FAILS, suspect shared mutable state, pools/locks/ports, or races.
- If an isolated CI run also FAILS, focus on runtime, config, images, networking, or OS/clock behavior.
- If the sequential full suite FAILS too, test ordering and shared state likely outweigh saturation.

Never treat the matrix as automatic causal proof; it **narrows hypotheses**.

### 3.2. Variables to Pin Before Rerunning

- **Commit SHA, test sources, migration SQL**.
- **Images/digests** for PostgreSQL/Kafka/Redis, Java/Gradle dependency locks.
- **Test inputs/seeds** and initial fixture rows.
- **JVM timezone/locale, feature flags**, active Spring profile.
- **JUnit order/parallel settings**, Gradle `maxParallelForks`.
- **Container topology**, Docker endpoints, networks/ports.
- **CPU/RAM quotas**, or at least record resource metrics to explain variance.

If a variable cannot be pinned (e.g., an updated CI runner image), **record that variable** and note the reproducibility limit.

### 3.3. Running One Method, an Entire Class, and the Full Suite

Gradle examples assuming tests live in a configured **`integrationTest`** task:

~~~bash
./gradlew integrationTest \
    --tests "example.integration.ReservationApiIT.reserveTwoItems"

./gradlew integrationTest \
    --tests "example.integration.ReservationApiIT"

./gradlew integrationTest
~~~

Package and test names are illustrative; **`integrationTest` is not built into every project**, and filtering parameterized tests varies by JUnit/Gradle version. In practice, invoke your project's configured task and verify discovered tests exceed 0.

### 3.4. Reducing Parallelism Layer by Layer

At least three layers exist:

~~~text
Gradle test tasks / forks
  → JUnit classes/methods parallelism
    → ExecutorService / async workers inside each test
~~~

Gradle Kotlin DSL example when the task exists:

~~~kotlin
tasks.named<Test>("integrationTest") {
    useJUnitPlatform()
    maxParallelForks = 1
}
~~~

And JUnit platform properties for a diagnostic check:

~~~properties
junit.jupiter.execution.parallel.enabled=false
~~~

**`maxParallelForks=1` does not disable `ExecutorService`s created inside tests.** Conversely, turning off JUnit parallelism does not guarantee every async consumer or Kafka worker stops before the next test starts. Pinpoint where concurrency actually originates.

### 3.5. Random Order Exposes Coupling, Not a Fix

JUnit Jupiter:

~~~java
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.TestMethodOrder;

@TestMethodOrder(MethodOrderer.Random.class)
class OrderSensitivityIT {
    // Test methods must be independent of execution order.
}
~~~

For exact reproduction, log the random seed and actual test execution order via a JUnit extension or test execution report matching your JUnit version. A test that PASSES only when A precedes B can be hidden with **`@Order`**, yet that never cures the underlying fixture or leakage defect.

### 3.6. When an Experiment Fails to Reproduce

Preserve the fingerprint and expand observation:

~~~text
Current evidence:
  CI full suite parallel: 3 FAIL / 10 runs
  local one test sequential: 0 FAIL / 50 runs

Hypothesis:
  parallel collision or resource pressure

Next experiment:
  same CI runner, same image, full suite sequential
  measure total active DB connections
~~~

**Never** conclude "the test is stable" from 50 green runs if the conditions required to trigger the bug (parallelism, shared context, connection limits) were stripped from the experiment.

## 4. Shrinking the Failing Set: From Full Suite to Pair A → B

### 4.1. Finding the Polluter and the Victim

Suppose:

~~~text
Full suite:
  A = CacheInvalidationIT
  B = ReservationApiIT
  C = BillingIT
  D = InventoryIT

B alone: PASS
A then B: FAIL
C then B: PASS
D then B: PASS
~~~

This suggests A **leaves behind state** that B fails to initialize or clean:

- A mutates a static `Clock`, `Locale`, or System property.
- A writes a shared Redis key.
- A inserts a reservation row under a shared tenant/SKU.
- A alters a fake HTTP server's behavior without resetting it.
- A dirties a Spring bean holding mutable state in a context cached across B.

**Do not automatically blame only A:** B is also flawed if it assumes shared state is clean without declaring or seeding its own fixtures.

### 4.2. Bisecting While Preserving Order

With hundreds of classes in a full suite:

1. Identify victim B and a reliable way to reproduce FAIL.
2. Run **a batch of tests before B**, keeping B last.
3. Split the candidate polluters in half and run each half + B in the same relative order.
4. Repeat until only a few classes remain.
5. If no single class suffices, test **multi-test interactions** or concurrency races among them.
6. Record the minimal reproduction rather than merely "full suite fails."

Bisecting assumes a single polluter triggers the defect relatively independently. If the bug fires only when **two tests run concurrently** or under resource saturation, sequential bisection will erase the failure. Keep **concurrency and load conditions** alongside the test subset.

### 4.3. Repeating with a Fixed Seed

A randomized test:

~~~java
long seed = 734291L;
java.util.Random random = new java.util.Random(seed);
int quantity = 1 + random.nextInt(4);
~~~

If CI generates seeds from the wall clock without logging them, reruns struggle to reproduce. On failure, record **seed, test inputs, iteration index, and outcomes**. Once a failing interleaving is identified, convert it into a **deterministic test using latches, barriers, or hooks**.

### 4.4. Investigation Flowchart After Finding Pair A → B

~~~mermaid
flowchart TD
    A[Test B fails after A] --> S{B uses external/shared state?}
    S -->|DB/Redis/Kafka/S3| D[Compare fixture IDs + cleanup]
    S -->|Static/system props| P[Inspect global mutation/restore]
    S -->|Spring beans/context| C[Context cache, mocks, @DirtiesContext]
    S -->|Background tasks| T[Termination/checkpoint]
    D --> V[Reproduce B in fresh namespace]
    P --> V
    C --> V
    T --> V
    V --> F[Fix root cause + regression test]
~~~

**Acceptance basis:** once A no longer leaks state or B seeds/cleans within its own scope, **A → B** PASSES without sleeps or forced execution ordering.

## 5. Cause-to-Evidence Reference Table

| Failure Class | Typical Symptom | Decisive Evidence | Proper Resolution |
|---|---|---|---|
| **Fixture leakage** | Row counts depend on earlier classes | Queries by tenant/`testRunId`, teardown trace | Seed uniquely and clean up by owner |
| **Spring context cache** | Earlier bean config/mock affects later class | Context identity, test config diffs | Isolate contexts/configs, reset state, or evict deliberately |
| **Container lifecycle** | Later class gets connection refused on old port | Container start/stop times and JDBC URL | Align lifecycles with contexts |
| **Shared static/`ThreadLocal`** | Full suite fails in order-dependent ways | Pre/post-test state; clear/remove calls | Avoid mutable globals; restore in `finally` |
| **JUnit/Gradle parallelism** | Sequential PASS, parallel FAIL | Thread dumps, pools/locks, per-task outcomes | Fix shared state/correctness or capacity |
| **Docker/registry** | No valid Docker, unauthorized pull | Docker API vs registry error | Fix runtime or credentials |
| **DNS/mapped ports** | Docker daemon OK, JDBC refused | Host/port seen by JVM vs Docker | Dynamic endpoints, matching topology |
| **Async race** | Consumer has not applied when asserting | Event IDs, offsets/checkpoints, terminal state | Bounded polling/awaiting progress |
| **Clock/locale/randomness** | Fails on CI timezone/seed differences | Inputs/locale/timezone/seed | Inject `Clock`, normalize business inputs |
| **Resource starvation** | Hikari timeout/OOM in full suite | Pool metrics, memory, connection counts | Increase capacity or tune concurrency |
| **Genuine regression** | Invariant wrong even in clean environment | Response ↔ persisted rows, conservation | Fix production code, keep regression test |
| **Test not run** | Green build with zero XML/cases | Test discovery/task/report counters | Fix task/gate, report NOT_RUN |

Work from the **nearest provable cause** (root exception, operation boundary) to the **systemic cause** (why config drifted, why state leaked or overlapped) rather than patching surface symptoms.

## 6. Spring TestContext Cache: `ApplicationContext` Is Not a Clean Fixture

### 6.1. Spring Can Reuse Contexts Across Test Classes

Spring TestContext caches `ApplicationContext` instances keyed by configuration elements (configuration classes, profiles, test property sources, context customizers). Two classes with equivalent configurations share **one live context across multiple test methods and classes**:

~~~text
InventoryApiIT
  → ApplicationContext #42
     → DataSource/Hikari pool
     → CacheManager
     → Stateful test bean?

ReservationApiIT
  → ApplicationContext #42 (cache hit)
     → Reuses same DataSource and singleton beans
~~~

Caching a context **does not reset internal singleton state or database rows** between tests. A mutable bean altered in A can corrupt B.

### 6.2. Example of Mutable Singleton State Causing Order Dependence

~~~java
@Component
class PricingOverrides {
    private final java.util.concurrent.ConcurrentHashMap<String, Integer>
        overrides = new java.util.concurrent.ConcurrentHashMap<>();

    void override(String sku, int cents) {
        overrides.put(sku, cents);
    }

    int price(String sku) {
        return overrides.getOrDefault(sku, 500);
    }

    void clear() {
        overrides.clear();
    }
}
~~~

Two tests sharing the context:

~~~java
@SpringBootTest
class PricingOverrideIT {
    @Autowired PricingOverrides prices;

    @Test
    void addsPromotion() {
        prices.override("SKU-SHARED", 100);
        assertEquals(100, prices.price("SKU-SHARED"));
        // Forgot to restore.
    }
}

@SpringBootTest
class CheckoutPriceIT {
    @Autowired PricingOverrides prices;

    @Test
    void usesStandardPrice() {
        assertEquals(500, prices.price("SKU-SHARED"));
        // PASSES alone; FAILS after addsPromotion.
    }
}
~~~

Better solution: **tests must seed expected state** and clean up their own overrides, or design pricing services statelessly. If using a real system singleton with mutable state, define an explicit scoped reset policy rather than hoping the context cache happens to evict.

### 6.3. `@DirtiesContext`: A Costly Tool, Not a Cure-All

~~~java
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class PricingOverrideIT {
    // ...
}
~~~

This annotation tells Spring to **evict/close the context** after the class completes (per lifecycle/test config). It is appropriate when a test **intentionally mutates the `ApplicationContext`** in a way that cannot be safely restored.

However:

- It **does not roll back committed PostgreSQL rows**.
- It **does not delete Redis keys, Kafka messages, or S3 objects**.
- It **does not stop external workers** if they live outside the context or lack clean management.
- It makes the full suite pay repeated context startup costs.
- Overusing it masks non-isolated fixture designs.

**Never add `@DirtiesContext` to every class** just because a full suite is red. Prove which bean or context state was dirtied first.

### 6.4. Static Fields and Spring's Context Cache Have Different Scopes

Static Java state lives per **classloader/JVM**, unaffected by Spring context eviction. Example:

~~~java
class FeatureSwitch {
    static volatile boolean simplifiedPricing;
}

@Test
void enableForScenario() {
    FeatureSwitch.simplifiedPricing = true;
}
~~~

Adding `@DirtiesContext` does not reset static flags back to `false`. Avoid mutable static test state, or restore it inside `finally` and forbid parallel execution across tests touching that global flag.

### 6.5. Spring Test Mocks/Stubs and Reset Lifecycles

A test may stub a mock's behavior:

~~~java
when(externalClient.quote(any()))
    .thenReturn(new Quote(100));
~~~

If the mock is a bean inside a cached context, know which **mock reset** mechanism your framework or test harness configures. Different Spring Boot and Spring Framework versions handle test mock annotations and reset policies differently; never assume every mock resets automatically or stays dirty across every version.

On failure:

1. Confirm the mock belongs to the expected context and test class.
2. Check the active reset mode or extension running.
3. Verify whether mock server state was cleaned up.
4. Never use `verifyNoMoreInteractions` as a substitute for "resetting state."
5. Where needed, isolate scenarios or reset explicitly at the stub/interaction boundary.

### 6.6. Test Property Sources and Feature Flags

Spring `@ActiveProfiles`, `@TestPropertySource`, `@DynamicPropertySource`, and context customizers shape the context cache key. By contrast, mutating JVM-wide `System.setProperty` between tests causes code outside Spring's context to read stale or altered values regardless of caching.

When a test needs a different feature flag, prefer:

- Fixed test properties creating a dedicated context.
- Dedicated scoped bean/test configuration.
- Parameter injection into domain services.
- Restoring global settings in `finally` if unavoidable, without parallel execution over that global state.

Never mutate a shared property after context initialization and assume Spring automatically refreshes every bean that already read it.

## 7. Testcontainers Lifecycle and Spring Contexts: Stale URLs After Container Stop

### 7.1. A Classic Full-Suite Failure Mode

~~~text
Class A:
  @Container static PostgreSQLContainer A starts
  @DynamicPropertySource registers JDBC URL A
  Spring ApplicationContext C starts with DataSource to A

Class A finishes:
  JUnit Testcontainers extension stops A
  Spring TestContext may keep C cached

Class B:
  reuses C (when cache configuration permits)
  JDBC DataSource still points to A's stopped port
  → Connection refused
~~~

Whether reuse actually occurs depends on context cache keys and dynamic-property sources; this diagram represents a **failure mode to verify via logs and context identity**, not a claim that every class with its own container always shares contexts.

### 7.2. Reading Lifecycle Properly from Logs

Capture:

~~~text
testClass
Spring context identity (test-safe)
Docker container ID (short)
container start timestamp
container stop timestamp
JDBC host + mapped port (no password)
first failed connection timestamp
~~~

A timeline such as:

~~~text
05:00:00 Postgres container A started on mapped port 32791
05:02:00 Postgres container A stopped
05:02:02 Class B DataSource connects to port 32791
05:02:02 Connection refused
~~~

is strong proof of a lifecycle mismatch. Do not raise Hikari timeouts before fixing container ownership.

### 7.3. Valid Lifecycle Strategies

| Strategy | When Appropriate | Risks to Manage |
|---|---|---|
| Container per class + context per class | Strong isolation, smaller suites | Startup overhead |
| Suite-shared container across test lifecycle | Many classes sharing DB/container | Fixture namespaces and cleanup |
| Spring Boot Testcontainers integration | Supplies connection details via Spring mechanism | Requires aligned context lifecycle and compatible versions |
| Intentional `@DirtiesContext` | Context bound to replaced/stopped resources | Longer runtime; does not clean DB |
| Database/schema per test run | Shared daemon/container with isolated data | Migrations, quotas, cleanup |

No single strategy fits every project. What matters is that **no `DataSource` ever points to a stopped container**, and tests never leak data across boundaries.

### 7.4. Dynamic Ports Must Never Be Cached as Immutable Literals

Wrong:

~~~properties
spring.datasource.url=jdbc:postgresql://localhost:5432/testdb
~~~

Correct for a Testcontainers lifecycle within a test context:

~~~java
@DynamicPropertySource
static void datasource(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url",
        postgres::getJdbcUrl);
    registry.add("spring.datasource.username",
        postgres::getUsername);
    registry.add("spring.datasource.password",
        postgres::getPassword);
}
~~~

This snippet assumes the static `postgres` container is created and started under a compatible lifecycle. It prevents hardcoding ports, yet **does not by itself solve** a cached context outliving its container.

### 7.5. Docker CLI Works Yet Testcontainers Fails to Start

Check in order:

1. Does the test JVM run on the host or inside a job container?
2. Is the Docker daemon endpoint / Unix socket / TLS reachable from the JVM?
3. Are registry image pulls authorized and architecture-compatible?
4. Are resource reaper/helper containers permitted to start and connect?
5. Is the mapped host/port published by the daemon routable from the JVM?
6. Is PostgreSQL ready to execute queries and migrations?

**`docker --version` proves only that the CLI binary exists**; it does not prove the Docker daemon, Testcontainers, or PostgreSQL JDBC work.

## 8. Database Fixture Leakage: The Most Frequent Integration Suite Bug

### 8.1. Tests A and B Sharing a Static Tenant and SKU

~~~text
Initial shared table:
  inventory_stock(tenant=TEST, sku=SKU-1, available=5)

Test A:
  reserve 2 → available=3
  INSERT reservation A
  no teardown

Test B (expects stock=5):
  reserve 2 → available=1
  assert available=3 → FAIL
~~~

Running B alone against a fresh DB PASSES. Running full suite A → B makes B FAIL. The defect may be A **failing to clean up**, B **failing to seed its own data**, or both.

### 8.2. Good Fixtures Have Clear Ownership and Scope

~~~java
record ReservationFixture(
    String tenantId,
    String sku,
    int initialStock
) {}

ReservationFixture newFixture() {
    return new ReservationFixture(
        "tenant-it-" + UUID.randomUUID(),
        "sku-it-" + UUID.randomUUID(),
        5
    );
}
~~~

**Tenant + SKU + `requestId`** must be used consistently across requests, SQL setup, and assertions. Never generate a fresh UUID during readback queries and accidentally read an empty scope.

### 8.3. Real Schemas with Constraints Expose Bugs

In the illustrative project's PostgreSQL migration:

~~~sql
CREATE TABLE inventory_stock (
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    request_id UUID NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(30) NOT NULL,
    CONSTRAINT uq_reservations_tenant_request
        UNIQUE (tenant_id, request_id),
    FOREIGN KEY (tenant_id, sku)
        REFERENCES inventory_stock(tenant_id, sku)
);
~~~

Tests must run on **real PostgreSQL** to verify unique constraints, isolation, and locking; substituting H2 when CI lacks Docker never proves behavioral equivalence.

### 8.4. Deliberate Setup and Cleanup

~~~java
private String tenant;
private String sku;

@BeforeEach
void seedOwnInventory() {
    tenant = "tenant-it-" + UUID.randomUUID();
    sku = "sku-it-" + UUID.randomUUID();

    jdbc.update(
        """
        INSERT INTO inventory_stock(
            tenant_id, sku, available, version
        ) VALUES (?, ?, 5, 0)
        """, tenant, sku
    );
}

@AfterEach
void deleteOnlyOwnedData() {
    if (tenant == null) return;

    jdbc.update(
        "DELETE FROM reservations WHERE tenant_id = ?", tenant
    );
    jdbc.update(
        "DELETE FROM inventory_stock WHERE tenant_id = ?", tenant
    );
}
~~~

**Assumptions:** no writers are still running when `@AfterEach` begins, the PostgreSQL connection is alive, and JDBC writes committed outside a test-managed transaction. When async writers may still run or foreign keys reference outbox/inbox tables, clean up in proper order after quiescence rather than deleting rows mid-flight under a background worker.

### 8.5. Readback Queries Must Share the Exact Tenant, SKU, and Request ID

Wrong:

~~~sql
SELECT COUNT(*) FROM reservations;
~~~

In multi-test runs, global counts include other tests' rows. Better:

~~~sql
SELECT COUNT(*)
FROM reservations
WHERE tenant_id = :tenant
  AND request_id = :requestId;
~~~

And to verify the business invariant:

~~~sql
SELECT COALESCE(SUM(quantity), 0)
FROM reservations
WHERE tenant_id = :tenant AND sku = :sku
  AND status = 'RESERVED';
~~~

**Note:** this conservation example assumes no restocks or cancellations. If returns, version ledgers, or extra statuses exist, incorporate them into the equation rather than forcing arbitrary DB assumptions.

### 8.6. `TRUNCATE` Is Dangerous in Parallel CI

~~~sql
TRUNCATE TABLE reservations CASCADE;
~~~

When A and B share a database/container, A's teardown can wipe B's rows while B is asserting. Results depend on scheduling and turn flaky. Use **`DELETE` scoped by test-owned IDs/tenants** or **isolated databases/schemas** where appropriate.

If `TRUNCATE` is used to reset a dedicated schema owned by one test context, prove **no other test shares that schema** first.

### 8.7. When Transaction Rollback Still Leaks Data

Suppose a service uses:

~~~java
@Transactional
public ReservationReceipt reserve(...) {
    // Write inventory + reservations.
}
~~~

If a non-transactional test method calls the service through its Spring proxy, the service commits upon return. The test's **`@AfterEach`** must delete those rows. Never assume every JUnit test rolls back automatically without `@Transactional`.

Even when a JUnit test method carries **`@Transactional`**, HTTP requests on **`RANDOM_PORT`** run on separate server threads and `ExecutorService` tasks run on worker threads—neither joins the test-managed transaction automatically.

### 8.8. Use `@Sql` Mindfully of Transaction Semantics

~~~java
@Sql(scripts = "/sql/fixture.sql")
@Test
void operation() { ... }
~~~

**`@Sql`** is a setup convenience, not a guarantee that statements commit independently of the test transaction. `SqlConfig` transaction modes and the active `TransactionManager`/context govern semantics. Whenever server threads or background consumers must read fixtures, verify the **seed actually committed** before the other side reads.

Never rely on `@Sql` or `@Transactional` as magic cleanup for leaked Redis keys, Kafka offsets, S3 objects, or static Java state.

## 9. Transactions, Threads, and Spring Proxies: Two Kinds of False PASS

### 9.1. Test-Managed Transactions Bind to Threads

~~~mermaid
sequenceDiagram
    participant J as JUnit thread
    participant S as HTTP server thread
    participant D as PostgreSQL
    J->>D: BEGIN test transaction
    J->>D: INSERT fixture (uncommitted)
    J->>S: HTTP request on RANDOM_PORT
    S->>D: SELECT fixture
    D-->>S: Fixture may be invisible
    S-->>J: Unexpected 404/409
    J->>D: ROLLBACK test transaction
~~~

Under PostgreSQL `READ COMMITTED`, another transaction cannot see the JUnit thread's uncommitted inserts. Local `MockMvc` tests running on the same thread may PASS by sharing the transaction context, then FAIL on `RANDOM_PORT`/real HTTP in CI due to the separate transaction boundary.

**Solution:** seed and commit fixtures before issuing HTTP requests; let services run their own transactions; read back state after service commits. Do not rely on default test rollbacks to prove production behavior.

### 9.2. `MockMvc` Is Not an HTTP Socket

| Test Style | Execution Path | What It Verifies |
|---|---|---|
| `@WebMvcTest` + mocked service | MVC mapping/filters per slice config | Web contract; no DB commits |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | In-process Spring MVC; real services/JDBC if unmocked | Controller + Spring beans + DB transactions |
| `@SpringBootTest(webEnvironment=RANDOM_PORT)` | HTTP client over TCP, separate server threads | HTTP socket boundary + app/DB |

`MockMvc` is valuable, yet proves nothing about **network timeouts, TCP resets, reverse proxies, TLS**, or cross-thread transaction boundaries the way `RANDOM_PORT` does.

### 9.3. `@Transactional` Self-Invocation Bypasses Transactions

~~~java
@Service
class ReservationOrchestrator {
    public void run() {
        writeReservation(); // Direct call on same instance.
    }

    @Transactional
    public void writeReservation() {
        // ...
    }
}
~~~

In proxy-based Spring transaction management, self-invocation **bypasses the transactional proxy**. The method may run outside the expected transaction. A test calling `writeReservation` directly through the proxy PASSES, while an API calling `run()` FAILS with partial writes.

Design fixes:

- Move `@Transactional` to the public entry method invoked via the proxy, or
- Extract the transactional operation into a separate Spring bean, or
- Configure transaction management to match your architecture.

Tests should verify **real commit/rollback outcomes** at the API/service boundary rather than checking for annotations via reflection.

### 9.4. `CompletableFuture`/`ExecutorService` Do Not Inherit Transactions

~~~java
@Transactional
void testOperation() {
    jdbc.update("INSERT INTO ...");
    executor.submit(() -> {
        // Different thread: different connection/transaction context.
        service.consume(...);
    });
}
~~~

Never assume the caller's transaction wraps worker threads. Commit fixtures beforehand if async operations need them. Always await worker `Future`s and collect exceptions; a JUnit assertion throwing inside a worker without calling `Future.get()` gets **swallowed inside the `Future`**.

### 9.5. Cross-Checking Service Failures Against Real Rollbacks

Suppose initial stock=5 and reserving 9 units must fail:

~~~text
HTTP 409 STOCK_NOT_AVAILABLE
reservation rows for requestId = 0
available stock after operation = 5
outbox events for requestId = 0 (if module uses outbox)
~~~

If HTTP 409 returns yet a reservation row persists, the transaction broke. If stock stayed 5 yet an outbox event published, external consistency broke. **Counting `repository.save()` calls does not prove rollback.**

### 9.6. Transaction Timeouts and Lock Timeouts Are Not Out-of-Stock

A SQL `UPDATE` affecting 0 rows means insufficient stock **only when SQL actually executed cleanly**. If the driver throws a lock timeout, serialization error, or connection error, classify it as a **concurrency/infrastructure failure** rather than catching `Exception` and returning `STOCK_NOT_AVAILABLE`.

When sequential local runs PASS yet contended CI full suites increase lock pressure, conflating infrastructure errors with business rejections can make count-based assertions pass falsely. Preserve each task's exact exception class and root cause.

## 10. Shared State Outside PostgreSQL

### 10.1. Categories of External Shared State

| Source | What a Test Can Leak | Isolation Strategy |
|---|---|---|
| **Redis** | Cache keys, TTLs, rate-limit counters, distributed locks | Prefix keys by `testRunId`/tenant, owner-scoped cleanup |
| **Kafka** | Topic records, consumer group offsets, pending events | Unique `eventId`/`aggregateId` namespaces, dedicated groups, progress tracking |
| **S3-compatible storage** | Object keys, multipart uploads, metadata | Dedicated buckets/prefixes, clean up by version/key |
| **Fake HTTP servers** | Queued responses, recorded requests, fault modes | Server per test or synchronized resets |
| **System properties** | Feature flags, timezones, log config | Restore in `finally`, avoid parallel runs |
| **Static mutable fields** | Singleton configs, counters, mock state | Avoid global mutable state; controlled resets |
| **`ThreadLocal`** | `RequestContext`/tenant/security contexts | `remove()` in `finally`; watch pooled thread reuse |
| **In-memory caches** | Caffeine/Guava/Maps inside Spring beans | Test-unique keys or scoped resets |
| **Scheduled jobs** | Async DB writes after test ends | Disable deliberately or await terminal state |

If cleanup wipes only PostgreSQL rows, a full-suite test can still FAIL because **Redis returned stale cache entries** or a Kafka consumer processed an earlier run's record.

### 10.2. Shared Redis Keys Causing Test B to Read Stale Stock

~~~text
Test A:
  GET stock tenant=TEST sku=S
  Redis key stock:TEST:S = 3, TTL 60s

Test B:
  Seed DB stock=5 for tenant=TEST sku=S
  GET stock
  Redis still returns 3
  assert 5 → FAIL
~~~

Never run **`FLUSHALL`** on a Redis instance shared across tests. Fix by:

- Using unique tenant/`testRunId` namespaces.
- Including full tenant/SKU/version in cache keys per contract.
- Invalidating exact keys whenever fixtures change authoritative state.
- Writing dedicated tests for cache invalidation, TTL, and consistency.
- Cleaning only keys matching the test prefix rather than assuming DB cleanup clears Redis.

### 10.3. Kafka Consumer Group Offsets Varying Across Runs

A test produces event E and uses an **old consumer group** with committed offsets. Alone locally it may read E; in the full suite, a shared group or advanced offset prevents the consumer from seeing the new event as expected.

To test Kafka integration cleanly:

- Use a fresh **`eventId`/`aggregateId`** per test.
- Pick consumer group identities matching the scenario (fresh group to read new events; stable group when testing resume semantics).
- Remember **`auto.offset.reset`** never rewinds already-committed offsets on an existing group.
- Wait on a consumer **processing checkpoint** or inbox event ID rather than counting `poll()` calls.
- Match event IDs against projections rather than merely asserting non-empty topics.

Where redelivery can occur, assert **idempotent business effects** instead of demanding every broker deliver strictly one record.

### 10.4. Shared HTTP Stub Queues in Parallel Tests

Suppose two tests share one `MockWebServer`:

~~~text
Test A enqueues HTTP 429
Test B enqueues HTTP 200
Both send requests concurrently

Possible:
  B receives 429
  A receives 200
~~~

This is a **shared scripted response queue** defect, not an app bug if the server uses FIFO responses across unsynchronized tests. Fixes:

1. Dedicated server per test, or a dispatcher routing by **request path/`requestId`**.
2. Never share mutable stub configs across parallel JUnit methods.
3. Assert by request identity rather than assuming arrival order.
4. When test logic truly requires FIFO, document FIFO as contracted and synchronize appropriately.

### 10.5. `ThreadLocal` and Tenant Contexts in Pooled Threads

~~~java
final class TenantContext {
    static final ThreadLocal<String> CURRENT =
        new ThreadLocal<>();

    static void set(String id) {
        CURRENT.set(id);
    }

    static String get() {
        return CURRENT.get();
    }

    static void clear() {
        CURRENT.remove();
    }
}
~~~

Wrong:

~~~java
executor.submit(() -> {
    TenantContext.set("tenant-A");
    service.doWork();  // If an exception throws, clear is skipped.
});
~~~

Correct inside worker scope:

~~~java
executor.submit(() -> {
    TenantContext.set("tenant-A");
    try {
        service.doWork();
    } finally {
        TenantContext.clear();
    }
});
~~~

Never assume `ThreadLocal` propagates automatically to async executors. Derive business auth/tenant from Spring Security principals with explicit propagation policies or pass tenant identity explicitly after authentication—never rely on leftover `ThreadLocal` values from earlier tests.

### 10.6. S3 Object Storage and Late Cleanup

Test A uploads to a key, test B overwrites that key, and A's teardown deletes B's object. With versioning or multipart lifecycles, `DeleteObject` acknowledgement does not guarantee in-flight PUTs or parts are gone.

Remedies:

- Embed `testRunId`/tenant/`uploadId` in object keys.
- Assert hashes/ETags/metadata matching the API contract.
- Clean up test-owned keys, multipart uploads, and versions explicitly.
- Wait for outstanding uploads or enforce reconciliation policies.
- Never delete a shared bucket to clean one test's objects.

## 11. Parallel CI: Resource Contention or Business Race?

### 11.1. Three Concurrency Tiers to Distinguish

~~~text
Gradle forks / concurrent CI jobs
      ↓
JUnit classes/methods parallel
      ↓
ExecutorService + Kafka consumers + scheduled workers
      ↓
Hikari connection pool / PostgreSQL locks
~~~

Increasing concurrency at any tier can change outcomes. One test contending over 3 stock units with 8 threads works fine alone, yet running 16 classes concurrently with 16 Hikari pools can saturate PostgreSQL `max_connections` or runner CPU/RAM.

### 11.2. Capacity Accounting Example

~~~text
Gradle forks = 4
Spring contexts active/fork = 3
Hikari max pool/context = 10
Potential JDBC connections = 4 × 3 × 10 = 120
~~~

If all contexts hit a shared PostgreSQL container with a low connection cap, CI reports **too many clients**. If each context spins up its own DB container, the bottleneck shifts to **RAM/Docker startup pressure**. Measure the real topology before blaming a component.

### 11.3. Detecting Hikari Pool Saturation

Signals:

- **active** hovers near `maxPoolSize`.
- **pending** climbs steadily.
- **idle** stays at 0.
- Connection acquisition timeouts.
- Prolonged transaction/SQL lock waits.

Never "fix" this by bumping `maxPoolSize` arbitrarily: that pushes contention into PostgreSQL and worsens runner thrashing. Determine whether you have a **connection leak** (unclosed `ResultSet`/connections), slow queries/locks, or peak parallelism exceeding capacity.

### 11.4. Deadlocks, Serialization Failures, and Business Rejections Are Distinct

| Outcome | Meaning | Right Assertion |
|---|---|---|
| COMMITTED | Business transaction succeeded | Receipt + row + stock |
| BUSINESS_REJECTED | Business rule rejected (e.g., low stock) | Stable error code, zero partial commit |
| LOCK_TIMEOUT | Transaction failed to acquire lock in time | Infrastructure/concurrency error; not out-of-stock |
| DEADLOCK_DETECTED | DB aborted a victim transaction | Retry per policy or fail with root cause |
| SERIALIZATION_FAILURE | Transaction aborted under isolation level | Retry entire transaction if safe |
| CONNECTION_TIMEOUT | Pool/DB/network unavailable | Never classify as business rejection |
| UNKNOWN_OUTCOME | Client timed out after sending request | Reconcile via idempotency key / authoritative DB |

If a test expects **3 commits + 5 out-of-stock rejections** yet actually gets 3 commits + 5 connection timeouts, it must **FAIL**, even though final `available=0`.

### 11.5. Never Paper Over Races by Relying on Scheduler Timing

Wrong:

~~~java
startEightThreads();
Thread.sleep(500);
assertEquals(0, availableStock());
~~~

Sleep proves nothing about whether threads started, finished, or committed. Use:

- Start barriers / `CountDownLatch` with deadlines.
- `Future.get` or `CompletionStage` error collection.
- `ExecutorService.shutdown` / `awaitTermination`.
- DB readbacks only after all relevant writers are quiescent.
- Stock invariants and exact sets of committed `requestId`s.

If any worker fails to terminate, the test must FAIL or mark INCONCLUSIVE—**never clean up fixtures and declare the final DB state valid**.

### 11.6. Concurrency Correctness vs Stress/Load Suites

| Suite | Goal | Design |
|---|---|---|
| Correctness race | No overselling, idempotency | 2–16 tasks with barriers and exact assertions |
| Connection pool saturation | Capacity/rejection handling | Small configured pool, controlled faults |
| Load/performance | Throughput, P95/P99 latency | Dedicated runner, representative traffic |
| Long-running soak | Leaks, long-term stability | Monitoring, cleanup, resource policies |

Do not run thousands of threads in every PR just for "confidence" if CI ends up testing OS scheduler starvation instead of transaction logic.

### 11.7. CPU Throttling and GC Can Make Fixed Timeouts Flaky

Under tight runner CPU quotas or long GC pauses, an operation normally finishing in 100 ms can breach a 300 ms deadline even though logic is sound. Yet infinite deadlines are equally wrong.

Separate:

- **Business SLA deadlines:** explicit product requirements tested in matched environments.
- **Test safety timeouts:** generous enough to catch real deadlocks/hangs rather than brittle 100 ms guesses.
- **Dependency startup timeouts:** image pulls and cold DB initialization.
- **Async eventual consistency timeouts:** awaiting consumer checkpoints.

Log per-stage durations so you can tell Docker pull lag apart from Spring context init, JDBC locks, or HTTP calls.

## 12. Async and Messaging: Never Turn Eventual Consistency Into Timing Assertions

### 12.1. Classic Failure: HTTP 201 Yet Projection Missing

~~~text
Client POST /reservations
  → PostgreSQL transaction COMMIT reservation + outbox
  → HTTP 201

Outbox publisher:
  reads event asynchronously
  → sends Kafka record

Consumer:
  receives event
  → updates read model

Test:
  after HTTP 201 immediately query projection
  expected 1, actual 0 on slower CI
~~~

Under **eventual consistency**, projections are **not guaranteed** to update the instant the source transaction commits. Immediate assertions flake—yet dropping the assertion altogether misses genuinely broken consumers.

### 12.2. Break Checkpoints Down by Boundary

| Checkpoint | Evidence to Capture | Safe to Assert After |
|---|---|---|
| HTTP completed | Status/`receiptId`/`requestId` | Request returns |
| Source DB committed | Reservation + stock + outbox intent | Transaction commits |
| Publisher progressed | Event ID published or outbox status updated | Publisher completes step |
| Broker record observable | `eventId`/key/semantic payload | Broker accepts record |
| Consumer checkpoint | Inbox/offset/terminal marker | Consumer finishes |
| Projection terminal | Row/aggregate state matching IDs | Contracted checkpoint |

**Never** infer consumer processing merely because the Kafka container is ready or the outbox row moved to `SENT`. Each checkpoint proves only its own layer.

### 12.3. Bounded Awaitility Polling Instead of `Thread.sleep`

Test using **Awaitility** against a real projection repository:

~~~java
import static org.awaitility.Awaitility.await;
import java.time.Duration;

await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        ProjectionView actual = projectionRepository
            .findByReservationId(reservationId)
            .orElseThrow();

        assertEquals("RESERVED", actual.status());
        assertEquals(tenant, actual.tenantId());
        assertEquals(2, actual.quantity());
    });
~~~

This applies to suites with a real consumer/projection repository, not standalone snippets creating Kafka out of thin air. **`atMost`** is an illustrative budget tuned to CI capacity and contract; polling intervals must not overload rate-limited services.

### 12.4. Proving Absence Requires a Terminal Checkpoint

Suppose a test checks **no email sent** after a rejected request. Checking an empty mailbox right after `409` can PASS while the mail worker simply has not run yet, emitting the email moments later.

To prove a negative async effect:

- Identify the operation/event IDs.
- Wait until producers, publishers, and workers reach a **terminal checkpoint** for that operation, or run a controlled flush/drain hook.
- After the checkpoint, assert zero email/event side effects for that operation ID.
- If no checkpoint exists, report the check as a **bounded observation** rather than claiming an email can never appear.

200 ms of silence is not proof of absence in distributed systems.

### 12.5. Kafka At-Least-Once Delivery and Consumer Group Reuse

Under at-least-once delivery, events can redeliver after crashes or rebalances. Test what matters:

~~~text
eventId=E appears one or more times at transport layer
consumer inbox dedup by (consumerName,eventId)
business projection effect for E occurs once
~~~

Do not assert strictly one Kafka record when publisher retries are valid; assert **unique business effects**. If test B reuses test A's consumer group, offsets and partition reassignments can make B see unexpected records; scope **groups, keys, and test namespaces** intentionally per scenario.

### 12.6. Read-Your-Writes Differs from Eventual Consistency

If an API guarantees **GET immediately after POST 201 from the same client sees the reservation**, assert immediately—do not mask a read-your-writes violation behind a 20-second Awaitility poll. Match assertion timing to the actual contract:

- **Strong read-your-writes:** assert immediately.
- **Eventual projection:** bounded await on expected version/`eventId`.
- **Asynchronous accepted (HTTP 202):** assert operation status and polling protocol.

CI stability never justifies silently relaxing product contracts.

### 12.7. Background Workers Must Quiesce Before Cleanup

When JUnit times out yet a worker can still `INSERT` after the test method exits:

~~~text
T0  test starts worker A
T1  test times out
T2  @AfterEach deletes reservation rows
T3  worker A commits late INSERT
T4  next test finds unexpected row
~~~

Fix: manage `ExecutorService`/consumer lifecycles, await terminal states, or **isolate/dispose the resource** when writers fail to stop. **`Future.cancel(true)`** is merely an interrupt request, not a guarantee that DB transactions rolled back.

## 13. Clocks, Timezones, Locales, Randomness, and Ordering

### 13.1. Timezone Differences

A test:

~~~java
assertEquals(
    "2026-12-12 00:00:00",
    formattedTimestamp
);
~~~

can PASS in a local timezone and FAIL on a UTC runner. If the contract specifies UTC ISO-8601 timestamps, compare:

~~~java
Instant observed =
    Instant.parse("2026-12-12T00:00:00Z");
assertEquals(
    Instant.parse("2026-12-12T00:00:00Z"),
    observed
);
~~~

This illustrates standard parsing; real tests read the value from the API. To freeze time for business expiry logic, **inject `Clock.fixed`** into domain services rather than pinning real CI wall-clock dates.

### 13.2. App Clocks and Database Clocks Are Two Separate Sources

If a Java service uses `Clock.fixed` while PostgreSQL uses **`DEFAULT clock_timestamp()`**, persisted `createdAt` will not match the JVM's frozen clock. Exact equality assertions will FAIL due to **two distinct time sources**.

Pick one strategy:

- Pass one **authoritative clock** down to persistence when contracted.
- Or assert the timestamp is a valid `Instant` matching DB write time within a specified tolerance.
- Or compute `expiresAt` relations consistently from the same clock source.

Never widen tolerances to several hours just to hide timezone bugs; distinguish offset formatting from duration/precision.

### 13.3. Locales Affect Formatting

~~~text
en_US: 1,234.50
de_DE: 1.234,50
vi_VN: 1.234,50 (depending on formatting policy)
~~~

If an API contract specifies JSON numeric **`1234.50`**, never rely on the default `Locale` to format numbers. For localized CSVs/reports, pass `Locale` as an **explicit test input** and assert per specification.

### 13.4. SQL Queries Without `ORDER BY` Have Undefined Row Order

~~~sql
SELECT reservation_id
FROM reservations
WHERE tenant_id = :tenant;
~~~

Without `ORDER BY`, PostgreSQL makes no row-order guarantee. A test asserting:

~~~java
assertEquals(List.of(id1, id2), actualIds);
~~~

can fail when CI chooses a different index or query plan. If the contract is an unordered set of IDs, use **set/multiset comparison**; if sorted order is contracted, add **`ORDER BY` plus a deterministic tie-breaker** and assert order.

### 13.5. UUIDs and Sequence IDs Do Not Define Execution Order

When IDs come from **`UUID.randomUUID()`**, never hardcode literal IDs; assert parseability, uniqueness, and response ↔ DB matching. When PostgreSQL sequences leave gaps after rollbacks, never assert contiguous IDs unless formally contracted.

In concurrency tests, future completion order need not match submission or commit order. Never assert "task 0 always wins" unless the architecture genuinely guarantees FIFO.

### 13.6. Random Test Seeds Must Appear in Failure Reports

~~~java
long seed = 734291L;
Random random = new Random(seed);

for (int i = 0; i < 100; i++) {
    int qty = 1 + random.nextInt(5);
    // Run scenario and record iteration/inputs on failure.
}
~~~

Generating unlogged seeds on every run loses clues for rare races or invalid inputs. Property-based frameworks should log **seed + minimal counterexample** so you can promote them into deterministic regression tests.

### 13.7. File Paths, OS Separators, and Charsets

A test hardcoding:

~~~text
C:\temp\fixture.csv
~~~

will fail on Linux CI runners. Use JUnit's **`@TempDir`** and `Path.resolve` APIs instead of concatenating OS separators manually.

For charsets, whenever content is contracted as UTF-8, specify **`StandardCharsets.UTF_8`** explicitly and verify bytes/encoding per contract rather than relying on platform default charsets.

### 13.8. Missing or Divergent Environment Variables

CI may omit variables injected implicitly by local IDEs (`API_BASE_URL`, `TZ`, feature flags), or define production-like variables overriding `application-test` configs.

Preflight checks should log **required config names and present/missing status**, **never secret values**. Use a dedicated test Spring profile, typed config validation, and safe defaults only. Never fall back silently from a missing `TEST_DB_URL` to a production database.

## 14. CI Docker/Testcontainers: Inspect Infrastructure Before Business Tests

### 14.1. Five Independently Failing Boundaries

~~~mermaid
flowchart LR
    A[CI job JVM] -->|Docker API| B[Docker daemon]
    B -->|Pull image| C[OCI registry]
    B -->|Create and start| D[PostgreSQL container]
    A -->|Mapped host:port| D
    D --> E[Ready SQL + migrations]
    E --> F[Business assertions]
~~~

| Step | Failure Symptom | What You Cannot Conclude |
|---|---|---|
| Docker API | No valid Docker environment | Business SQL is wrong |
| Registry pull | Unauthorized, rate limit, manifest | Migrations are wrong |
| Container startup | Exits early, OOMKilled, resource reaper fails | Transaction code is wrong |
| Mapped port/TLS/auth | Connection refused, auth failed | API returned wrong receipt |
| Migration/SQL | Relation missing, Flyway validation failed | HTTP contract ran fine |
| Business assertion | Actual state differs from expected | Infrastructure definitely broke |

A full-suite failure caused by **a stopped container whose URL remained cached in a Spring context** looks like a network error, yet originates in **test lifecycle design**. Never judge solely from the outermost exception.

### 14.2. Docker CLI Does Not Prove the JVM Sees the Docker API

A runner diagnostic check:

~~~bash
set -eu
java -version
./gradlew --version
docker version
docker info --format 'Server={{.ServerVersion}} OS={{.OSType}} Arch={{.Architecture}}'
~~~

If the `docker` CLI runs as a different user than Gradle/JVM, results may diverge. Inspect the JVM process user, **`DOCKER_HOST`**, Docker socket permissions/TLS, and the job's effective environment—without dumping secrets.

### 14.3. Host-Native, Socket Mount, and Docker-in-Docker Differ

~~~text
Host-native:
  JVM on runner host → Unix Docker socket
  JVM → Testcontainers mapped host port

Job container + host socket:
  JVM inside job container → mounted Docker socket
  JVM localhost != runner host localhost

Docker-in-Docker:
  JVM inside job container → docker:2376 TLS daemon
  JVM → docker:<mappedPort> when topology routes that way
~~~

In DinD setups, **`DOCKER_HOST`** sets the daemon control endpoint while **`TESTCONTAINERS_HOST_OVERRIDE`** can tell the JVM which host routes to mapped ports. Never set overrides blindly on host-native runners.

### 14.4. Image Errors Often Misdiagnosed as Flaky Tests

~~~text
no matching manifest for linux/arm64
manifest unknown
unauthorized: authentication required
toomanyrequests: pull rate limit
TLS certificate verify failed
~~~

These are **image/registry/architecture/security failures**, occurring before any business assertion runs. Use approved image majors/tags/digests, verify platform compatibility, read-only registry pull tokens, CA trust, and Docker daemon connectivity.

Mutable image tags can change bytes underneath unchanged code. For reproducibility, record **image digests** (not just `latest`), JDK/Testcontainers versions, and CPU architecture.

### 14.5. Readiness and Initialization Are Distinct States

A **running** container does not mean PostgreSQL is ready. PostgreSQL may still be initializing, Flyway may still be migrating, or Kafka may lack advertised-listener metadata.

Verification order:

~~~text
Image pulled
  → Container process started
  → Service protocol ready (e.g., SQL SELECT 1)
  → Application migration completed
  → Test fixture committed
  → HTTP/service operation executed
  → Business assertions checked
~~~

Never replace readiness with **`Thread.sleep(5000)`**. Use Testcontainers modules/wait strategies, finite startup timeouts, and migration/fixture assertions.

### 14.6. Resource Reaper / Ryuk and Cleanup

Many Testcontainers setups run a resource reaper (commonly Ryuk). If the helper cannot pull, start, or connect due to network/permissions, suites can fail or leave orphaned containers/networks.

Never disable it globally with **`TESTCONTAINERS_RYUK_DISABLED=true`** as a blanket fix. Where approved environments require disabling it, enforce **monitored job-scoped cleanup** and runner isolation. On shared Docker hosts, never prune all volumes/images just to free disk space.

### 14.7. Configure Registry Credentials at the Right Boundary

A registry pull token is not a PostgreSQL password or Docker daemon TLS client cert. For private images, both Docker CLI and the JVM's Testcontainers need proper auth context (`DOCKER_CONFIG` or runtime credential helpers).

**Never** expose production registry admin tokens to untrusted PR jobs. On fork PRs, run suites using only public/approved images on isolated runners; scope secrets and cloud OIDC roles strictly to trusted workflows per policy.

## 15. Collecting Evidence: Logs Must Answer a Specific Question

### 15.1. Organize Data Along a Timeline

A helpful diagnostic log:

~~~text
05:00:00  CI run started (commit=<sha>)
05:00:03  Docker API reachable
05:00:15  PostgreSQL container started (image=<digest>)
05:00:17  PostgreSQL ready; Flyway V7 applied
05:00:18  Fixture tenant=T sku=S stock=5 committed
05:00:18  RequestId=K POST reservation qty=2
05:00:19  HTTP=201 receiptId=R
05:00:19  DB readback: reservation count=1, stock=1
05:00:19  FAIL expected stock=3
~~~

This immediately proves Docker and HTTP worked and isolates the bug to stock updates/conservation. A bare **`AssertionError expected=3 actual=1`** lacking tenant, `requestId`, and DB state costs many extra triage cycles.

### 15.2. Carry Correlation IDs Across Boundaries

Generate safe correlation IDs as test inputs:

~~~text
testRunId
tenantId
requestId / idempotencyKey
reservationId / business resource ID
eventId / aggregateId (messaging)
traceId / spanId (when distributed tracing exists)
~~~

They do not all have to share one UUID. What matters is linking:

~~~text
HTTP request K
   ↔ transaction/DB row R
   ↔ outbox event E
   ↔ consumer projection R
~~~

When assertions fail, printing **expected vs actual ID sets** is far more diagnostic than raw row counts. If tests ever touch sensitive data (discouraged), apply masking and strict retention policies.

### 15.3. Error Classification Before Reading Long Stack Traces

Prioritize preserving:

- **Exception class** and root cause.
- SQLSTATE when PostgreSQL fails.
- Public HTTP status/error code.
- Container exit code and startup logs on setup failure.
- Thread/pool/lock snapshots on timeouts.
- Test phase: setup, context, execute, await, assert, or teardown.

An exception inside `@AfterEach` can fail a test even when business assertions PASSED. Distinguish:

~~~text
setup failure → operation never executed
execution failure → business/infrastructure call failed
assertion failure → observed state violated contract
teardown failure → cleanup not completed, may pollute next test
~~~

### 15.4. JUnit XML and Gradle HTML Reports

Typical JUnit XML output:

~~~xml
<testsuite name="ReservationApiIT"
           tests="2" failures="1" errors="0" skipped="0">
  <testcase name="reserveTwoItems">
    <failure message="stock expected 3, actual 1">
      Relevant assertion failure and stack trace
    </failure>
  </testcase>
</testsuite>
~~~

Reports must confirm **tests actually ran**, how many methods/classes passed or skipped, and which phase failed. Seeing **`BUILD SUCCESSFUL`** with zero executed integration tests is **`NOT_RUN`**, never PASS.

### 15.5. Never Print Secrets to Debug

Avoid:

~~~bash
# Anti-pattern when runner holds tokens/certs:
printenv
~~~

And avoid:

~~~text
Authorization: Bearer <real-token>
spring.datasource.password=<real-password>
DOCKER_TLS_CERT_PATH + contents
Registry authentication JSON
~~~

Log only an allowlist of non-sensitive configuration (OS, Java version, Docker daemon version, image digests, test case, timestamps, test-safe IDs). Protect JUnit XML/HTML/artifacts with retention limits and access controls.

### 15.6. Diagnostic Collection Must Not Break Tests Further

A diagnostic hook may **query PostgreSQL** when a test fails. If PostgreSQL itself is down, that hook fails too. Never let a hook failure **overwrite the primary root cause** or break `@AfterEach`.

Design:

1. Preserve the original failure.
2. Collect bounded diagnostics best-effort.
3. If the diagnostic collector fails, record a **suppressed error or separate log**.
4. Never retry endlessly.
5. Cleanup must still respect resource ownership and worker quiescence.

### 15.7. Observability Separates Bugs from Starvation

| Signal | Usual Meaning |
|---|---|
| Hikari active/pending/idle | Pool connection saturation |
| PostgreSQL lock waits | Contention / deadlocks |
| JVM thread dump | Workers blocked / waiting / deadlocked |
| GC pauses / CPU throttling | Scheduling or capacity timeouts |
| Docker container OOMKilled | Runtime memory exhaustion |
| Kafka consumer lag/offsets | Projection falling behind |
| Executor active/queue | Test tasks unstarted or unfinished |
| HTTP requests by `requestId` | Retries, duplicate commands, response mapping |
| DB row counts + unique IDs | Committed business state |

**Metrics support diagnosis**, never replace assertions. Hikari active=max does not automatically mean the test is wrong; check for connection leaks, legitimate load, pool sizing, or long-held transaction locks.

## 16. JUnit + Spring TestContext + `PostgreSQLContainer` Example for Preserving Evidence

### 16.1. A Verifiable API Contract

Consider an illustrative Spring Boot application:

~~~http
POST /v1/reservations
Idempotency-Key: <UUID>
Authorization: Bearer <test-principal>
Content-Type: application/json

{"sku":"SKU-42","quantity":2}
~~~

Contract:

- `201 Created` for a new reservation; receipt contains `reservationId`, SKU, and quantity.
- `200 OK` on replay with the same tenant/`requestId`/payload, returning the original receipt ID.
- `409 STOCK_NOT_AVAILABLE` when stock is insufficient; transaction rolls back business writes.
- At most one reservation row per tenant/`requestId`.
- Stock is non-negative; in a reserve-only workflow, `available + total reserved = initial`.

These are **assumptions for the example**. Real APIs may choose different status/error codes per contract. This lesson illustrates diagnostics and fixture isolation, not a requirement that every application expose this endpoint.

### 16.2. PostgreSQL Migration Giving Tests Real Constraints

~~~sql
CREATE TABLE inventory_stock (
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    request_id UUID NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(30) NOT NULL,
    UNIQUE (tenant_id, request_id),
    FOREIGN KEY (tenant_id, sku)
        REFERENCES inventory_stock(tenant_id, sku)
);
~~~

Migrations live in the application project (e.g., Flyway/Liquibase) and must run before tests. Never create tables manually by pasting SQL into every test class if your goal is proving production-compatible migrations.

### 16.3. Full Integration Test with a Fresh Fixture Namespace per Method

~~~java
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class ReservationDiagnosticsIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("integration_db")
            .withUsername("integration_user")
            .withPassword("test-only-password");

    @DynamicPropertySource
    static void testDb(DynamicPropertyRegistry properties) {
        properties.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        properties.add(
            "spring.datasource.username", postgres::getUsername
        );
        properties.add(
            "spring.datasource.password", postgres::getPassword
        );
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    String tenant;
    String sku;
    volatile boolean workersQuiescent = true;

    @BeforeEach
    void seed() {
        workersQuiescent = true;
        tenant = "tenant-it-" + UUID.randomUUID();
        sku = "sku-it-" + UUID.randomUUID();
        jdbc.update(
            """
            INSERT INTO inventory_stock(
                tenant_id, sku, available
            ) VALUES (?, ?, 5)
            """,
            tenant, sku
        );
    }

    @AfterEach
    void cleanup() {
        if (tenant == null) return;
        if (!workersQuiescent) {
            // CI must mark failure and isolate resources;
            // never delete fixtures while workers may still commit.
            throw new AssertionError(
                "Workers still running: final state/cleanup unsafe"
            );
        }
        jdbc.update(
            "DELETE FROM reservations WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM inventory_stock WHERE tenant_id = ?",
            tenant
        );
    }

    MvcResult reserve(UUID requestId, int quantity)
            throws Exception {
        String payload = json.writeValueAsString(
            new ReserveRequest(sku, quantity)
        );
        return mvc.perform(
            post("/v1/reservations")
                .with(jwt()
                    .jwt(j -> j.claim("tenant_id", tenant))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_reservations.write"
                        )
                    ))
                .header(
                    "Idempotency-Key", requestId.toString()
                )
                .contentType(MediaType.APPLICATION_JSON)
                .content(payload)
        ).andReturn();
    }

    record ReserveRequest(String sku, int quantity) {}

    JsonNode response(MvcResult result) throws Exception {
        return json.readTree(
            result.getResponse().getContentAsString()
        );
    }

    int available() {
        return jdbc.queryForObject(
            """
            SELECT available FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, tenant, sku
        );
    }

    int rowCount(UUID requestId) {
        return jdbc.queryForObject(
            """
            SELECT count(*) FROM reservations
            WHERE tenant_id = ? AND request_id = ?
            """,
            Integer.class, tenant, requestId
        );
    }

    @Test
    void reserveTwoItemsCommitsOneRowAndCorrectStock()
            throws Exception {
        UUID requestId = UUID.randomUUID();

        MvcResult result = reserve(requestId, 2);
        assertEquals(201, result.getResponse().getStatus());

        JsonNode body = response(result);
        assertEquals(sku, body.path("sku").asText());
        assertEquals(2, body.path("quantity").asInt());
        UUID receiptId = UUID.fromString(
            body.path("reservationId").asText()
        );

        UUID persistedId = jdbc.queryForObject(
            """
            SELECT reservation_id FROM reservations
            WHERE tenant_id = ? AND request_id = ?
            """,
            UUID.class, tenant, requestId
        );

        assertAll(
            "reservation evidence for request " + requestId,
            () -> assertEquals(receiptId, persistedId),
            () -> assertEquals(1, rowCount(requestId)),
            () -> assertEquals(3, available())
        );
    }

    @Test
    void rejectionRollsBackAllBusinessWrites()
            throws Exception {
        UUID requestId = UUID.randomUUID();
        MvcResult result = reserve(requestId, 9);

        assertEquals(409, result.getResponse().getStatus());
        assertEquals(
            "STOCK_NOT_AVAILABLE",
            response(result).path("code").asText()
        );
        assertEquals(0, rowCount(requestId));
        assertEquals(5, available());
    }

    @Test
    void replayDoesNotDecrementAgain() throws Exception {
        UUID requestId = UUID.randomUUID();
        MvcResult first = reserve(requestId, 2);
        MvcResult replay = reserve(requestId, 2);

        assertEquals(201, first.getResponse().getStatus());
        assertEquals(200, replay.getResponse().getStatus());
        assertEquals(
            response(first).path("reservationId").asText(),
            response(replay).path("reservationId").asText()
        );
        assertEquals(1, rowCount(requestId));
        assertEquals(3, available());
    }
}
~~~

**Requirements to run:** the project needs a Spring Boot application, controller/service, transaction manager, security filters, JDBC driver, matching migrations, and Spring Security Test/JUnit/Testcontainers dependencies. The **`jwt()`** helper creates a test principal **without verifying real JWT signatures, issuers, or audiences**; if the app enables Resource Server, the test context also needs a `JwtDecoder` configured to boot. This is a teaching example, not proof of having compiled or executed in a live repo.

### 16.4. Why Does This Pattern Help Investigate Full-Suite Failures?

- Each test creates a **fresh tenant/SKU**, reducing state leaks to other classes.
- No test-level `@Transactional` hides committed rows.
- **`PostgreSQLContainer`** preserves real SQL transactions and unique constraints.
- **`@DynamicPropertySource`** supplies dynamic endpoints instead of hardcoded localhost.
- Assertions cross-check **receipt ID ↔ DB row ↔ stock**, not just HTTP status.
- Cleanup scopes by tenant only once no related workers remain active.
- Failure messages carry **`requestId`**, making scoped rows and logs easy to find.

**What this pattern does not prove yet:** cross-class JVM/context sharing, TCP/TLS HTTP, Kafka, Redis, all concurrency interleavings, or lifecycles when contexts are reused across classes. Write supplementary suites to verify those boundaries.

### 16.5. On Test FAIL: What to Print and What Never to Print

Allowed:

~~~text
Test=reserveTwoItemsCommitsOneRowAndCorrectStock
tenant=tenant-it-...
sku=sku-it-...
requestId=...
HTTP status=201
DB reservation count=1
DB stock expected=3 actual=1
~~~

Forbidden:

~~~text
Authorization: Bearer <real JWT>
Database password=<secret>
Docker config auth=<registry secret>
Customer PII...
~~~

Use synthetic data, and restrict retention and read access on JUnit artifacts.

## 17. Controlled Concurrency Reproduction: Collecting Every Worker's Outcome

### 17.1. Scenario: Eight Requests Contending for Three Stock Units

~~~text
Initial stock = 3
Eight distinct requestIds
Quantity = 1 per request
No restock or cancellation during test

Expected final:
  3 newly committed reservations
  5 business rejections (out of stock)
  0 unexpected failures/timeouts
  stock available = 0
  persisted requestIds == successful requestIds
~~~

A test asserting only `stock=0` can PASS even when clients received 4 successes while the DB wrote 3 rows. Assert **per-task outcomes and final invariants** together.

### 17.2. Test Harness Collecting `Future` Results Without Sleeps

Example added to an integration class having **`@Autowired ReservationService service`**, the tenant/SKU/PostgreSQL setup from Section 16, and `java.util` / `java.util.concurrent` imports:

~~~java
record Attempt(
    UUID requestId,
    String outcome,
    UUID reservationId,
    Throwable cause
) {}

@Test
void concurrentRequestsKeepStockInvariant()
        throws Exception {
    jdbc.update(
        """
        UPDATE inventory_stock SET available = 3
        WHERE tenant_id = ? AND sku = ?
        """, tenant, sku
    );

    List<UUID> ids = java.util.stream.IntStream
        .range(0, 8)
        .mapToObj(i -> UUID.randomUUID())
        .toList();

    ExecutorService executor = Executors.newFixedThreadPool(8);
    CountDownLatch ready = new CountDownLatch(8);
    CountDownLatch go = new CountDownLatch(1);
    List<Future<Attempt>> futures = new ArrayList<>();
    List<Attempt> outcomes = new ArrayList<>();

    try {
        for (UUID id : ids) {
            futures.add(executor.submit(() -> {
                ready.countDown();
                try {
                    if (!go.await(5, TimeUnit.SECONDS)) {
                        return new Attempt(
                            id, "TIMEOUT", null,
                            new TimeoutException("start barrier")
                        );
                    }

                    ReservationReceipt receipt = service.reserve(
                        tenant, id, sku, 1
                    );
                    return new Attempt(
                        id, "COMMITTED",
                        receipt.reservationId(), null
                    );
                } catch (StockUnavailableException e) {
                    return new Attempt(
                        id, "BUSINESS_REJECTED", null, e
                    );
                } catch (Exception e) {
                    return new Attempt(
                        id, "UNEXPECTED_FAILURE", null, e
                    );
                }
            }));
        }

        assertTrue(
            ready.await(5, TimeUnit.SECONDS),
            "All workers must reach start barrier"
        );
        go.countDown();

        long deadline = System.nanoTime()
            + TimeUnit.SECONDS.toNanos(15);

        for (int i = 0; i < futures.size(); i++) {
            Future<Attempt> future = futures.get(i);
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0 && !future.isDone()) {
                future.cancel(true);
                outcomes.add(new Attempt(
                    ids.get(i), "TIMEOUT", null, null
                ));
                continue;
            }

            try {
                outcomes.add(future.get(
                    Math.max(1L, remaining),
                    TimeUnit.NANOSECONDS
                ));
            } catch (TimeoutException e) {
                future.cancel(true);
                outcomes.add(new Attempt(
                    ids.get(i), "TIMEOUT", null, e
                ));
            } catch (ExecutionException
                     | CancellationException e) {
                outcomes.add(new Attempt(
                    ids.get(i), "UNEXPECTED_FAILURE", null, e
                ));
            }
        }
    } finally {
        go.countDown();
        executor.shutdownNow();
        boolean terminated = false;
        try {
            terminated = executor.awaitTermination(
                5, TimeUnit.SECONDS
            );
        } finally {
            workersQuiescent = terminated;
        }
    }

    assertTrue(
        workersQuiescent,
        "Workers may still commit; do not trust final DB readback"
    );
    assertEquals(8, outcomes.size());
    assertEquals(3, outcomes.stream()
        .filter(x -> x.outcome().equals("COMMITTED"))
        .count(), outcomes.toString());
    assertEquals(5, outcomes.stream()
        .filter(x -> x.outcome().equals("BUSINESS_REJECTED"))
        .count(), outcomes.toString());
    assertFalse(outcomes.stream().anyMatch(x ->
        x.outcome().equals("UNEXPECTED_FAILURE")
            || x.outcome().equals("TIMEOUT")
    ), outcomes.toString());

    Set<UUID> successIds = outcomes.stream()
        .filter(x -> x.outcome().equals("COMMITTED"))
        .map(Attempt::requestId)
        .collect(java.util.stream.Collectors.toSet());

    Set<UUID> persistedIds = new HashSet<>(jdbc.query(
        """
        SELECT request_id FROM reservations
        WHERE tenant_id = ? AND sku = ?
        """,
        (rs, rowNum) -> rs.getObject(
            "request_id", UUID.class
        ),
        tenant, sku
    ));

    assertEquals(successIds, persistedIds);
    assertEquals(3, persistedIds.size());
    assertEquals(0, available());
}
~~~

**The application dependencies in this example** — `ReservationService.reserve` and `StockUnavailableException` — represent an illustrative contract your project must implement; this snippet is not a standalone Java file and needs project-specific imports and signatures. Catch business exceptions **separately** from infrastructure errors so connection timeouts are never counted as out-of-stock rejections.

### 17.3. Harness Limitations and Critical Notes

1. Eight threads hitting a start barrier **do not prove all interleavings**; they simply create controlled contention.
2. Calling a Spring service bean skips HTTP sockets and JWT verification.
3. **`Future.get`** must run for every task, not merely `Future.isDone`.
4. **`Future.cancel(true)`** does not guarantee DB transactions rolled back; wait for workers to finish before querying authoritative state.
5. If `awaitTermination` is interrupted or fails, **`workersQuiescent=false`**; `@AfterEach` must refuse to delete fixtures while writers may still run.
6. With a test-owned `PostgreSQLContainer`, coordinate container teardown so other tests stay untouched. Never share one container with other tests if runaway workers can outlive the test lifecycle.
7. Never assert which request won unless business logic guarantees FIFO.
8. If the Hikari pool exhausts or DB locks time out, the test must **FAIL** with that exact cause, never counting toward `BUSINESS_REJECTED`.

### 17.4. An Assertion Stronger Than a Total Count

A thorough check reconciles:

~~~text
For each COMMITTED attempt:
  requestId ↔ reservations.request_id
  reservationId ↔ reservations.reservation_id
  tenant/SKU/quantity ↔ row fields

For each BUSINESS_REJECTED attempt:
  no reservation row with its requestId

At final checkpoint:
  available stock >= 0
  sum(reserved quantity) + available = initial stock
~~~

This catches **swapped receipts**, double-decrements, and cross-tenant row corruption even when total counts look right.

### 17.5. Separating Concurrency Invariant Suites from Capacity Suites

If a correctness test with N=8 hits Hikari pool timeouts due to heavy full-suite load, reduce concurrency across **unrelated tests** or run the correctness suite on a runner with proper capacity to isolate the race cleanly. Then build a dedicated **saturation suite** with pool size 2 checking infrastructure error handling.

Never "fix the test" by loosening **5 `BUSINESS_REJECTED`** to **5 arbitrary failures**; that strips away proof of the business contract.

## 18. Controlled Fault Injection: Turning an Intermittent Bug Into a Deterministically Diagnosed Test

### 18.1. Catching the Exact Bug Window Instead of Sleeping

Suppose a lost update happens when two transactions run:

~~~text
T1 SELECT available=1
T2 SELECT available=1
T1 UPDATE available=0
T2 UPDATE available=0
T1 + T2 both return success → oversell
~~~

A random 10,000-request test might stumble upon it, yet struggles to reproduce. A controlled test uses **latches or database hooks** to force both readers past `SELECT` before either writes; then verifying **two successes with only one unit of stock** catches the broken invariant immediately.

Production fix using a guarded `UPDATE`:

~~~sql
UPDATE inventory_stock
SET available = available - :qty
WHERE tenant_id = :tenant
  AND sku = :sku
  AND available >= :qty;
~~~

Only one transaction modifies the row when `stock=1` and `qty=1`. **Unique request keys + local transactions** remain necessary when the API supports idempotent retries. Tests should assert **one success, one business rejection, and one reservation row**.

### 18.2. Database Lock Timeout Across Two Independent Transactions

A controlled test:

1. Transaction A starts, `UPDATE`s the row, and holds the lock.
2. A barrier signals that A holds the lock.
3. Transaction B attempts to `UPDATE` the same row with a test-only `lock_timeout`.
4. Assert B receives the right timeout/lock error rather than mapping it to `STOCK_NOT_AVAILABLE`.
5. Commit/roll back A inside `finally`.
6. Once both transactions finish, read back DB state.

Never place the barrier at a point B can reach only after acquiring the lock; that creates a **test-induced deadlock**.

### 18.3. Network Timeout After Server Commit

An HTTP request can hit:

~~~text
Client sends POST requestId=K
Server COMMIT reservation K
Proxy drops response
Client observes TIMEOUT
~~~

**A client timeout does not prove the server rolled back.** Recovery test:

- Query operation status by idempotency key K, or retry with identical key and payload.
- Assert only one committed reservation and one stock decrement.
- Verify the receipt ID stays identical across retries.
- Never generate a new `requestId` on retry for the same logical operation.

Testing HTTP socket resets requires **`RANDOM_PORT`/real server + a fault proxy/transport hook**; never claim MockMvc verified TCP resets.

### 18.4. Kafka Consumer Redelivery

Intentionally re-publish `eventId` E:

~~~text
E delivery #1 → consumer apply state
E delivery #2 → consumer sees inbox E, no second effect
~~~

Assert the projection/ledger effect occurs once and processing reaches the checkpoint. Never use physical Kafka topic record counts as proof of exactly-once semantics in an at-least-once workflow.

### 18.5. Fault Injection Must Stay Safe

Inject faults strictly against **test-owned `PostgreSQLContainer`, `KafkaContainer`, HTTP stubs, or sandboxes**. Never kill production databases, wipe shared queues, drop networks on runners serving other jobs, or use production credentials.

The goal is **controlled reproduction** at a known boundary with clean teardown and diagnostics—not breaking live systems just to watch tests fail.

## 19. Symptom-Based Failure Triage Runbook

### 19.1. Quick Diagnostic Matrix

| First Log / Symptom | Investigation Scope | Evidence to Gather |
|---|---|---|
| **No tests found** | Gradle task / JUnit engine / tags | Executed cases = 0, source sets, filters |
| **No valid Docker environment** | Job → Docker API | `docker info` as JVM user, socket/TLS/`DOCKER_HOST` |
| **Image unauthorized / rate limit** | Registry auth / availability | Pull scope, image ref/digest, HTTP status |
| **No matching manifest** | Image ↔ CPU architecture | `amd64`/`arm64` manifest, runner arch |
| **Container startup timeout** | Docker / process / readiness | Exit codes, logs, health, resource limits |
| **Connection refused** | JVM → mapped port | JDBC URL host/port, container lifecycle, firewall |
| **Password authentication failed** | DB credentials / auth config | Active profile, test credentials, database name |
| **Relation does not exist** | Schema / migrations | Flyway history, wrong schema/DataSource |
| **Expected N rows, actual N+1** | Fixtures / duplicate business op | Tenant/`requestId`, cleanup, outbox, idempotency |
| **Stock unexpectedly changed** | Parallel tests / DB transactions | Stock ledger, `requestId`s, locks, service outcomes |
| **Context startup failed after class A** | Spring TestContext / cache | Context key, singleton state, stopped container URL |
| **Mockito verification failed in full suite** | Shared mock state / reset | Stub lifecycle / context reuse, intended contract |
| **Cache stale value** | Redis / cache lifecycle | Key/tenant/version/TTL/invalidations |
| **Kafka projection missing** | Publisher / consumer progress | `eventId`, group offsets, checkpoints, lag |
| **Timeout only on CI** | CPU/RAM/network/locks/GC | Timelines, pool pending, OOM, thread dumps |
| **Test B fails only after A** | Polluter state | A→B reproduction, before/after state |
| **Wrong timestamp/string formatting** | Timezone / locale / charset | Clock source, `ZoneId`, `Locale`, UTF-8 |
| **Intermittent external HTTP 503** | Stub / service / retries | Stub routes, request correlation, HTTP status |
| **Cleanup SQL FK exception** | Fixture ownership / order | Foreign keys, background writes, teardown phase |

Never draw conclusions from a single log line using this table; use it to choose **which evidence to inspect first**.

### 19.2. Runbook A — Full Suite Red While Single Class Green

~~~text
Input:
  - failing class B
  - CI commit, runner and full suite configuration

Experiment:
  1. B alone, same task/profile
  2. B full class
  3. full suite sequential
  4. full suite parallel
  5. minimal A then B

Observe:
  - state before/after A and B
  - Spring context identity
  - active containers and JDBC endpoints
  - DB rows/cache keys/events by testRunId
  - background workers still alive

Decision:
  - fix polluter cleanup, victim seed or shared state
  - preserve regression test for A then B
~~~

If it **cannot** narrow sequentially, preserve parallel overlap or peak load—never conclude the bug does not exist.

### 19.3. Runbook B — Connection Refused Only in CI

1. Confirm the Docker daemon is reachable by the **JVM user**.
2. Confirm the PostgreSQL container **started and is ready**, not stopped prematurely by an extension.
3. Log **secret-free host + mapped port** from Testcontainers.
4. Identify whether the JVM runs on the host, inside a job container, or against DinD.
5. Verify `DOCKER_HOST` and `TESTCONTAINERS_HOST_OVERRIDE` match the topology.
6. Check whether `ApplicationContext` reused a `DataSource` pointing to a stopped container.
7. Check firewalls, DNS, proxies, and TLS.
8. Only once JDBC connects cleanly should you evaluate SQL and migrations.

Never hardcode `jdbc:postgresql://localhost:5432` or wipe the entire Spring context cache blindly before knowing which endpoint was wrong.

### 19.4. Runbook C — Test Fails in `@AfterEach`

Distinguish:

~~~text
Business assertion PASS
@AfterEach DELETE fails because FK outbox row remains
~~~

from:

~~~text
Business assertion FAIL
@AfterEach cleanup also fails due closed datasource
~~~

Preserve **both the original test failure and the teardown failure**. For FKs, delete child tables before parents per ownership. For closed datasources, check container/context lifecycles. For async writers, wait for quiescence before cleanup. Never remove `@AfterEach` or swallow exceptions, or subsequent suites inherit polluted state.

### 19.5. Runbook D — Local PASS, CI Timeout

Ask sequentially:

- Is CI pulling a **cold image** while local had it cached?
- How long did startup, readiness, and migrations take?
- Did the runner suffer CPU throttling, OOMs, full disks, or GC pauses?
- Did Hikari active/pending grow or PostgreSQL hit lock waits?
- Did the Kafka consumer receive `eventId` and advance checkpoints?
- Was `Thread.sleep` used, or did assertions run immediately after async publish?
- Did Gradle forks + JUnit parallelism + inner executors overload the runner?

Increase timeouts only after confirming **the budget was too small for the allowed contract/environment** and diagnostics confirm zero hangs or deadlocks. Never use infinite timeouts.

### 19.6. Runbook E — Some `Future` Results Never Surface

Avoid:

~~~java
for (int i = 0; i < 8; i++) {
    executor.submit(() -> {
        doReservation();
    });
}
assertEquals(0, available());
~~~

Tasks may not have finished, and exceptions stay hidden inside unread `Future`s. Use `Future.get` with deadlines, retain causes, await termination, and read back DB state only when quiescent. When a task times out, DB state remains `UNKNOWN`; reconcile by `requestId`.

### 19.7. Runbook F — 409 Returned When Stock Exists

Do not treat every 409 as out-of-stock:

~~~text
409 STOCK_NOT_AVAILABLE
409 IDEMPOTENCY_CONFLICT
409 business version conflict
~~~

Inspect the **stable error code**, input `requestId`/quantity, and DB state. On database connection timeouts, the API must classify infrastructure errors per contract rather than catching everything and returning 409. If the same `requestId` was reused with a different payload due to fixture reuse, suspect **test contamination**.

### 19.8. Runbook G — Concurrency Test Fails Only in Parallel Full Suite

Record:

~~~text
number of test JVM forks
JUnit parallel classes/methods
worker threads per test
Hikari active/idle/pending/max
PostgreSQL active connections / lock waits
runner memory/CPU pressure
per-request outcomes including unexpected causes
~~~

Lowering suite parallelism helps isolate saturation, yet the regression test must keep testing concurrent tasks **inside the test itself**. When fixing a production race, add controlled interleaving so detection never relies on CI luck.

## 20. Diagnostic CI Pipelines: Report FAIL Instead of Erasing Trails

### 20.1. An Illustrative GitHub Actions Workflow

Assumes the project has an **`integrationTest`** task and a Linux runner with a Docker daemon; adapt to your build's real task names.

~~~yaml
name: integration-diagnostics

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  integration:
    runs-on: ubuntu-24.04
    timeout-minutes: 35
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Safe environment summary
        run: |
          set -eu
          java -version
          docker version
          docker info --format 'Server={{.ServerVersion}} Arch={{.Architecture}}'

      - name: Execute integration tests
        run: |
          set -eu
          chmod +x ./gradlew
          ./gradlew --no-daemon --console=plain integrationTest

      - name: Check report existence
        if: always()
        run: |
          set -eu
          test -d build/test-results/integrationTest
          find build/test-results/integrationTest \
            -name 'TEST-*.xml' -print | grep -q .

      - name: Save reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: integration-diagnostics
          path: |
            build/test-results/integrationTest/
            build/reports/tests/integrationTest/
          if-no-files-found: warn
          retention-days: 7
~~~

This is an **illustrative template**, not a workflow executed against a live repo. Runner images and action versions evolve; organizations often pin actions by **approved commit SHA** and apply internal secrets policies.

### 20.2. Existing XML Files Do Not Prove Tests Ran

A Gradle task can report **`UP-TO-DATE`**, leave stale report files behind, or discover 0 tests. Release gates should check:

- The integration task actually **executed** in the current run when required.
- Total executed tests **exceeds 0**.
- Required classes/cases are present and not skipped outside policy.
- Failure/error counts and exit codes are accurate.
- Artifacts match the current commit and run ID.

During an investigation, you can run **`--rerun-tasks`** on the test task to rule out Gradle caching/up-to-date issues, without turning uncached builds into an unconditional default for every CI run.

### 20.3. Upload Artifacts Even on Failure While Keeping the Pipeline Red

**`if: always()`** preserves reports when the test step fails. Yet it must never suppress failure status: never put **`continue-on-error`** on a release gate without an aggregator that preserves the red exit code.

Artifacts should contain test IDs, statuses, root causes, and appropriate context. Never upload raw `docker inspect` or full environment dumps that can leak registry credentials, database passwords, or TLS key material.

### 20.4. Runner Security During Reproduction

CI diagnostic code runs with runner privileges. Never:

- Execute untrusted PR code on self-hosted runners carrying privileged Docker sockets, cloud admin tokens, or production secrets.
- Use a private registry push token merely to pull images.
- Disable TLS verification when troubleshooting handshake errors.
- Prune host-wide Docker resources inside diagnostic jobs.

Prefer ephemeral isolated runners, approved image digests, short-lived scoped credentials/OIDC for trusted jobs, and short artifact retention.

### 20.5. Operational Reports Must Not Dump Every Failure Into "Flaky"

| Outcome | What to Display |
|---|---|
| PASS | Executed integration case count, versions, run ID |
| FAIL_TEST | Wrong assertion/invariant/side effect, test-safe correlation |
| FAIL_INFRA | Docker/registry/network/runner resources |
| FAIL_SETUP | Spring context/migrations/configuration |
| NOT_RUN | Task did not run / zero tests discovered |
| INCONCLUSIVE | Timeout or unreconciled operation status |

Even if a CI provider's UI displays fewer states, reports must preserve exact root causes for investigators.

## 21. A Repeatable Investigation Process You Can Hand Off

### 21.1. Step 1 — Identify the Exact Failure

Record test class/method, commit SHA, runner, JUnit XML, root exception, phase, and environment versions. Never edit source or test setup before locking down a failure fingerprint.

### 21.2. Step 2 — Prove the Suite Actually Executed

Verify the Gradle task/test engine, required suite discovery, executed count, and skipped count. If zero tests ran, report `NOT_RUN` instead of diagnosing business invariants.

### 21.3. Step 3 — Verify Minimum Infrastructure

Confirm Docker daemon reachability, image pulls, mapped service ports routable from the JVM, PostgreSQL readiness, applied migrations, and Spring context startup. Any failure here records **`FAIL_INFRA`/`FAIL_SETUP`** and gets fixed at that boundary.

### 21.4. Step 4 — Build the Reproduction Matrix

Run single method, full class, sequential full suite, parallel full suite, CI isolated, and CI full suite as needed. Keep commits, images, inputs, and seeds constant; collect logs for each run without changing everything at once.

### 21.5. Step 5 — Shrink the Failing Set

For order dependence, narrow to minimal A→B. For concurrency, preserve the concurrency profile. For resource contention, measure pools, CPU, RAM, disk, and network instead of lowering load until green.

### 21.6. Step 6 — Verify Data and Transaction Boundaries

Reconcile HTTP responses ↔ `requestId` ↔ persisted rows ↔ stock invariants. Check fixture ownership, teardown, test-managed vs service transactions, active background workers, cache keys, and outbox/consumer progress.

### 21.7. Step 7 — Fix the Root Cause, Never Mask Symptoms

Examples:

- Fixture leak → unique tenant/`testRunId` and owner-scoped cleanup.
- Mutable Spring bean → explicit reset or stateless design.
- Stale context URL → synchronize container/context lifecycles.
- Async projection → bounded checkpoint awaits.
- Exhausted JDBC pool → fix leaks, sizing, or parallelism.
- Lost update → guarded SQL/transactions/unique keys.
- Wrong CI Docker mapping → valid endpoint or host-override fix.

### 21.8. Step 8 — Prove the Fix via Regression Tests

Do not run victim B just once. Rerun the **minimal reproduction**, the full suite in the mode that previously failed, and the matching CI topology. Log controlled run/attempt counts and retain failure history to distinguish real fixes from luck.

### 21.9. Step 9 — Publish Evidence and Explicit Scope Limits

~~~text
Root cause: stale Redis key shared by tests A and B
Minimal reproduction: A→B, 10/10 FAIL before fix
Fix: per-test tenant/key namespace + owned cleanup
After fix: A→B 20/20 PASS; full suite CI 3 runs PASS
Coverage: PostgreSQL + Redis integration verified
Not covered: production Redis failover, Kafka pipeline
Artifacts: sanitized JUnit XML and test-safe state readback
~~~

A report like this beats "increased timeout and CI turned green."

## 22. Case Study: Test PASSES Alone, FAILS in Full CI Suite

### 22.1. Initial Context and Data

A Spring Boot system has:

- PostgreSQL Testcontainers for inventory and reservations.
- Redis cache-aside for the read stock API.
- Kafka outbox/consumer updating projections.
- JUnit test classes: `InventoryApiIT`, `CacheInvalidationIT`, `ReservationReplayIT`, and `ReservationProjectionIT`.

One pipeline run:

~~~text
CI full suite:
  CacheInvalidationIT.invalidateOnReserve  PASS
  ReservationReplayIT.sameIdempotencyKey   FAIL

Failure:
  Expected available=3
  Actual available=1
  HTTP first=201, replay=200
~~~

Running **`ReservationReplayIT.sameIdempotencyKey`** alone: PASS.

### 22.2. Do Not Jump to "CI Is Slow"

Adding a 3-second sleep before the assertion still FAILS because **actual `available` is 1**. Since that value committed in PostgreSQL, sleeping will never bring stock back to 3. Query how many rows/requests actually persisted:

~~~sql
SELECT request_id, reservation_id, sku, quantity
FROM reservations
WHERE tenant_id = :tenant
ORDER BY request_id;
~~~

Suppose it returns:

~~~text
Row A: requestId=K1, qty=2
Row B: requestId=K2, qty=2
available=1
~~~

This proves **two distinct business operations** ran, not a replay decrementing twice. Next question: who created K1?

### 22.3. Narrowing Down the Polluter

Experiments:

~~~text
ReservationReplayIT alone       20/20 PASS
CacheInvalidationIT alone       20/20 PASS
CacheInvalidationIT → Replay   20/20 FAIL
InventoryApiIT → Replay        20/20 PASS
~~~

Inspecting fixtures:

~~~text
CacheInvalidationIT:
  tenant=IT
  sku=SKU-1
  requestId=K1
  writes reservation row, no teardown

ReservationReplayIT:
  tenant=IT
  sku=SKU-1
  requestId=K2
  assumes initial stock=5 in shared row
~~~

**Root cause:** both tests hardcode **the same static tenant/SKU**; test A skips cleanup while B fails to seed its own state. Cache invalidation may be completely sound while fixture isolation is broken. The app returned `stock=1` accurately for the committed operations.

### 22.4. Fix at the Right Layer

Replace:

~~~java
String tenant = "IT";
String sku = "SKU-1";
~~~

with:

~~~java
String tenant = "tenant-it-" + UUID.randomUUID();
String sku = "sku-it-" + UUID.randomUUID();
~~~

And:

- Seed the `inventory_stock` row for the fresh tenant/SKU before each method.
- Clean up reservations, outbox, and stock **strictly by the test's tenant** after workers stop.
- Namespace Redis keys by tenant/SKU and invalidate/clean within that namespace.
- Isolate Kafka `eventId`, `requestId`, and consumer progress per test.
- Never `TRUNCATE` the shared database to reset.

### 22.5. Verifying the Fix

~~~text
Before:
  A→B: 20/20 FAIL

After:
  B alone: 20/20 PASS
  A→B: 20/20 PASS
  Full suite sequential: 10/10 PASS
  Full suite parallel on CI: 5/5 PASS
~~~

Trial counts illustrate post-execution reporting after **actually running tests**; never fabricate numbers in real project reports. One green run is insufficient for low-probability bugs; choose run counts proportional to frequency and risk.

### 22.6. If CI-Only `Connection refused` Persists After the Fix

That can be an **independent second defect**:

~~~text
PostgreSQLContainer stopped at end of class A
Spring context cached DataSource URL for A
Class B reuses context and connects to stopped port
~~~

Do not go back to adding sleeps or dropping fixture isolation. Capture container start/stop times, Spring context identities, and URL hosts/ports, and align container/context lifecycles. **A single pipeline can suffer two consecutive root causes.**

### 22.7. If the Kafka Projection Still Arrives Late

After HTTP 201 and source DB commit, read models can lag briefly. Under an eventual contract:

~~~text
POST 201 + DB commit
  → outbox event E
  → publisher
  → Kafka
  → consumer inbox/checkpoint
  → projection row
~~~

Replace `Thread.sleep` with bounded polling keyed by `eventId`/projection ID awaiting the checkpoint, without demanding Kafka deliver strictly one physical record under at-least-once semantics. Yet if the API promises synchronous read-your-writes, keep the immediate assertion and never relax it to hide a contract breach.

### 22.8. Summary Report Template

~~~text
Incident: CI full-suite ReservationReplayIT failure
First observed: CI run <run-id>, commit <commit>
Fingerprint: HTTP replay OK but stock expected 3, actual 1
Minimal reproduction: CacheInvalidationIT then ReservationReplayIT
Root cause: shared static tenant/SKU fixture + missing cleanup
Evidence: DB contained two distinct requestIds, matching two operations
Fix: per-test tenant/SKU/UUID; owned cleanup; cache namespace
Validation: minimal repro and full suite, sequential and parallel
Secondary issue: container/context lifecycle investigated separately
No production secrets or customer data in artifacts
Scope not proven: Kafka regional failover, real payment sandbox
~~~

**Takeaway:** A test failing only in CI or the full suite is rarely "just timing sensitivity." More often it exposes **an unisolated truth about shared system state**. Fix **state ownership and boundary evidence** instead of weakening assertions.

## 23. Long-Term Maintenance: Preventing Recurrence

### 23.1. Define a Test Isolation Contract

Every integration test is responsible for:

- Identifying the data it **owns**: tenant/SKU/`requestId`, Redis key prefix, Kafka `eventId`, storage object prefix.
- Seeding committed fixtures before HTTP servers or background threads read them.
- Never mutating global state without restoring it.
- Waiting for async tasks/workers to reach terminal states or checkpoints before cleanup.
- Deleting **only its own resources**, or using disposable containers.
- Asserting within its own scope rather than counting the entire DB.

Passing **only when run first** is never enough to approve a merge.

### 23.2. Minimize Shared Mutable Singletons

Inject configurations as immutable dependencies; control clocks and ID generators through dedicated test configs; avoid keeping request-specific mutable state inside singleton beans. When mutable caches or feature switches are architectural requirements, design explicit reset APIs or owner-scoped namespaces.

### 23.3. Keep CI Configuration Reproducible

Record and pin:

~~~text
Java toolchain + Gradle wrapper version
Spring Boot/Testcontainers/JUnit versions
Docker daemon type/version
PostgreSQL/Kafka/Redis image refs and digests
OS/CPU architecture
Spring test profiles
JUnit/Gradle parallelism configuration
Required integration test suites and minimum executed count
~~~

Never scatter `latest` tags across runners and assume environments stay frozen. Deliberate upgrades require Testcontainers smoke checks, migration tests, and regression runs before rolling out to primary runners.

### 23.4. Split Suites by Failure Domain

| Suite | Focus | Runner |
|---|---|---|
| Unit/domain | Business rules and validation | Lightweight, no Docker |
| HTTP/web slice | Routing, security, error mapping | Spring MVC slice |
| PostgreSQL integration | Transactions, constraints, idempotency | Docker/Testcontainers |
| Messaging integration | Outbox, consumers, projections | PostgreSQL + Kafka |
| Storage integration | Object consistency and cleanup | S3-compatible test dependency |
| Concurrency correctness | Races/invariants with small N | Containers + controlled barriers |
| Resource saturation | Pools, timeouts, bulkheads | Dedicated runner/config |
| Performance/soak | SLOs, leaks, sustained load | Isolated measurement infra |

Never lump every category into one giant uncontrolled suite. When a suite fails, you immediately know **which slice of the system was exercised and where evidence ends**.

### 23.5. Anti-Patterns to Catch in Code Review

| Anti-Pattern | Why It Is Dangerous | Replace With |
|---|---|---|
| Adding `Thread.sleep` | Scheduler/cold-start timings shift | Barriers, readiness, Awaitility + deadlines |
| Ignoring `Future` exceptions | False PASS | `Future.get` / collect causes |
| `@Order` to force green tests | Hides state dependencies | Isolated fixtures, independent tests |
| `@DirtiesContext` everywhere | Slow and fails to clean external state | Reset scoped state, align lifecycles |
| `TRUNCATE` on shared tables | Wipes other tests' data | Tenant-owned cleanup / isolated schemas |
| Hardcoding `localhost:5432` | Wrong network/port in CI | Testcontainers dynamic URLs |
| Disabling Docker helpers / skipping tests | `NOT_RUN` reported as PASS | Fix daemon/permissions/cleanup |
| Disabling TLS verification | Leaks credentials / MITM risk | Proper CA/trust configuration |
| Dropping stock assertions when flaky | Masks overselling | Verify invariants, fix races |
| Mapping SQL errors to business 409 | Masks infrastructure failures | Typed error classification |
| Rerunning until green | Loses failure evidence | Track failure rates and fingerprints |
| Sharing one Kafka group across tests | Offset contamination | Explicit namespace/group policies |
| Treating running container as ready DB | Startup timings vary | Protocol readiness + migrations |
| Asserting exact random UUIDs/timestamps | Non-determinism | Validate formats and relationships |
| Raising Hikari max unboundedly | Pushes contention onto DB | Resource sizing / leak diagnosis |

### 23.6. Assign Owners per Failure Domain

Effective routing allocates responsibility:

- **Feature teams:** business invariants, API contracts, idempotency, service transactions.
- **Test infrastructure owners:** fixture utilities, context/container lifecycles, JUnit setup.
- **Platform/CI teams:** runners, Docker daemons, registries, networking, resource budgets.
- **Messaging/storage owners:** consumer checkpoints, object store lifecycles, retry semantics.
- **Security team:** secrets, runner trust boundaries, TLS policies.

Ownership drives coordination, not finger-pointing: a defect can cross multiple boundaries, and correlation IDs let teams connect the dots.

### 23.7. Quarantined Tests and Release Gates

When a flaky test guards a critical invariant (e.g., **no double charges, no overselling**), deleting or permanently skipping it creates a blind spot.

Quarantine (where policy permits) must have:

- An issue, owner, failure fingerprint, and fix deadline.
- A dedicated lane that still executes it and retains failure history.
- Honest reporting that suite coverage is incomplete while skipped.
- No suppression of release risk if it guards critical financial or data-safety invariants.
- A deterministic regression test before unquarantining.

**Quarantine is a transparent governance state, not a technical fix.**

### 23.8. When Fixing Tests, Never Weaken Assertion Strength

Old test:

~~~java
assertEquals(3, availableStock());
~~~

After a few flakes, a developer edits it to:

~~~java
assertTrue(availableStock() >= 0);
~~~

This passes even when `stock=1` after reserving 2 from 5. **That is an assertion-quality regression.** Fix fixture isolation or transaction synchronization instead, keeping exact expected values and conservation equations intact.

### 23.9. Responsible Test-Fix Policy

1. Preserve the failure report before editing.
2. Write a testable root-cause hypothesis.
3. Build a minimal reproduction or deterministic failure injection.
4. Fix only the broken state, lifecycle, scheduling, or config.
5. Keep business invariant assertions at least as strong as before.
6. Rerun in every mode that previously failed (full suite, parallel, CI).
7. Record seeds, run IDs, and verified scope in the PR.
8. Review impacts on security, runner privileges, and cleanup.

## 24. Hands-On Diagnostic Exercises

### Exercise A — Building a Matrix When Test B FAILS After A

Given:

~~~text
B alone: 20/20 PASS
Full suite: 10/10 FAIL
A→B: 10/10 FAIL
C→B: 10/10 PASS
~~~

Tasks:

1. Identify the victim and polluter candidates.
2. Build a before/after state checklist for A: PostgreSQL rows, Redis keys, static fields, Spring context identity, background workers.
3. Explain why A is not solely to blame if B relies on pre-existing shared fixtures.
4. Design a minimal standalone A→B reproduction independent of the full suite.
5. Contrast one proper fix and one bad fix (such as adding `@Order`).
6. Write an evidence-backed root cause report rather than calling it flaky.

**Passing criteria:** reproduction verifies order dependence without relying on sleeps or weakened expectations.

### Exercise B — Spring TestContext and Mutable Singletons

Given:

~~~java
@Component
class Flags {
    private boolean enabled;
    void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }
    boolean isEnabled() {
        return enabled;
    }
}
~~~

Test A sets `enabled=true` without restoring it; test B expects `false` by default. Both share a cached Spring context.

Tasks:

- Explain why each passes alone yet fails in the full suite.
- Compare resetting bean state, dedicated test configs, immutable configs, and `@DirtiesContext`.
- Explain why `@DirtiesContext` does not reset static Java mutable state or Redis.
- Propose how to keep tests independent in parallel runs.
- Write a failing assertion proving B observes leaked state before the fix.

**Passing criteria:** avoids using global context resets as the default cure-all.

### Exercise C — `DataSource` Pointing to a Stopped `PostgreSQLContainer`

Scenario:

~~~text
Class A starts Postgres container port 32791
Spring context C creates DataSource for port 32791
Class A ends; container A stops
Class B starts and reuses context C
JDBC connection refused on 32791
~~~

Tasks:

1. Distinguish a Docker daemon outage from a Spring context/container lifecycle mismatch.
2. List logs and IDs to collect: container start/stop, context key, JDBC host/port, timestamps.
3. Design an aligned shared-container lifecycle or per-class context lifecycle.
4. Explain why `@DynamicPropertySource` alone does not prevent cached contexts from outliving containers.
5. Write a regression test running A→B together.

**Passing criteria:** avoids hardcoding `localhost:5432` or raising JDBC timeouts indefinitely.

### Exercise D — `@Transactional` Fixture Invisible to the HTTP Server

Test method:

~~~java
@Transactional
@Test
void testApi() {
    jdbc.update("INSERT INTO inventory_stock ...");
    // HTTP client calls server at RANDOM_PORT
    // Server queries in another thread/transaction.
}
~~~

Tasks:

- Explain why PostgreSQL `READ COMMITTED` hides uncommitted inserts from other threads.
- Contrast same-thread `MockMvc` with real HTTP server threads.
- Design committed fixture setup before the HTTP call.
- Verify service `@Transactional` execution through the Spring proxy.
- Assert authoritative row/stock state after API completion.
- Clean up test-owned tenant rows without relying on test rollback for Kafka or S3.

**Passing criteria:** works cleanly when the test thread and server thread differ.

### Exercise E — Fixture Pollution in Parallel Tests

Two classes share:

~~~text
tenant=TEST
sku=SKU-1
initial stock=5
~~~

Class A keeps 2 rows and its teardown runs `TRUNCATE` across the whole table; class B just inserted/selected and loses its rows.

Tasks:

1. Give each fixture its own tenant, SKU, and `testRunId`.
2. Design cleanup by ownership and FK order.
3. Explain why `TRUNCATE CASCADE` breaks concurrent tests.
4. Assert counts scoped by tenant/`requestId` instead of global DB counts.
5. Propose a strategy when a shared schema cannot guarantee isolation.

**Passing criteria:** A and B PASS concurrently without locking down the whole suite.

### Exercise F — Kafka Projection Unupdated After HTTP 201

Given:

~~~text
HTTP 201
Source reservation committed
Outbox event E exists
Kafka consumer has not processed E
Projection row count=0
~~~

Tasks:

- Determine whether the contract is eventual consistency or read-your-writes.
- If eventual, use bounded Awaitility polling keyed by `eventId` and expected projection IDs.
- Await consumer checkpoints/offsets or terminal markers.
- Re-send E and verify consumer deduplication.
- Explain why `Thread.sleep(200)` does not prove the projection completed.
- If the contract is synchronous read-your-writes, explain why relaxing assertions is forbidden.

**Passing criteria:** assertions match contract semantics without hiding consumer side-effect failures.

### Exercise G — `Future` Exceptions Swallowed in Parallel Tests

Eight workers return:

~~~text
T1-T3 COMMITTED
T4-T6 BUSINESS_REJECTED
T7 SQLException: connection pool timeout
T8 Future cancelled
~~~

A developer checks `stock=0` and declares PASS.

Tasks:

1. Collect all eight `Future.get` outcomes with a deadline.
2. Separate business rejections, exceptions, cancellations, and timeouts.
3. Preserve root causes and `requestId`s for T7/T8.
4. Await `executor.shutdown`/`awaitTermination`.
5. Refuse to clean up fixtures while writers remain active.
6. Assert stock and `persistedRequestIds` **only after quiescence**.
7. Explain why this run must FAIL even though final stock equals 0.

**Passing criteria:** never maps `SQLException` to out-of-stock or treats `Future.isDone` as success.

### Exercise H — CI Has Docker CLI Yet Lacks Daemon or Has Broken Networking

Two logs:

~~~text
Run 1: docker --version succeeds
       docker info cannot connect to daemon

Run 2: docker info succeeds
       Testcontainers starts PostgreSQL
       JDBC connection refused at localhost:32791
~~~

Tasks:

- Classify the two distinct boundaries.
- Write a secret-free Docker API preflight check.
- For DinD, explain `DOCKER_HOST` vs `TESTCONTAINERS_HOST_OVERRIDE`.
- Determine where the JVM runs (host vs job container) and where mapped ports route.
- Avoid disabling TLS verification or hardcoding `localhost:5432`.
- State the evidence required before investigating business SQL.

**Passing criteria:** diagnoses Docker API vs JDBC networking independently rather than lumping them into one application error.

### Exercise I — Timezones, Clocks, and Random Seeds

A test expiring reservations at exactly 30 minutes fails only on Linux CI:

~~~text
Local timezone: Asia/Ho_Chi_Minh
CI timezone: UTC
Java Clock: system default
PostgreSQL created_at: clock_timestamp()
Expected local formatted: 2026-12-12 12:30
~~~

Tasks:

1. Distinguish `Instant`, `LocalDateTime`, and `ZoneId`.
2. Express business expiry relations using one authoritative clock.
3. Inject `Clock.fixed` in domain tests to assert `+30 minutes`.
4. For PostgreSQL time sources, verify persisted timestamps per contract/tolerance.
5. Avoid widening tolerances to hours to "fix" timezone drift.
6. Log random seeds for generated inputs.

**Passing criteria:** tests are deterministic per contract and independent of runner default timezones.

### Exercise J — XML Report Exists Yet Zero Tests Executed

CI:

~~~text
Gradle BUILD SUCCESSFUL
build/test-results/integrationTest/TEST-Old.xml exists
Executed integration tests in current run: 0
CI dashboard green
~~~

Tasks:

- Inspect tasks, JUnit engines, filters, tags, and source sets.
- Enforce a gate distinguishing current-run reports from stale artifacts.
- Verify required suites/cases and executed count > 0.
- During investigation, use `--rerun-tasks` deliberately to rule out up-to-date caching.
- Upload artifacts even on failure while preserving nonzero exit codes.

**Passing criteria:** classifies as **`NOT_RUN`**, never PASS.

### Exercise K — CI Resource Saturation and Lock Waits

Runner setup:

~~~text
Gradle test forks: 3
JUnit classes parallel per fork: 4
Hikari maxPoolSize per context: 10
Shared PostgreSQL max_connections: lower than peak demand
~~~

Tasks:

1. Calculate peak potential connections across contexts.
2. Record Hikari active/pending/idle metrics alongside PostgreSQL active connections.
3. Distinguish pool acquisition timeouts from PostgreSQL lock timeouts.
4. Check for connection leaks, pending requests, or GC/CPU throttling.
5. Separate concurrency correctness suites from capacity/stress suites.
6. Never loosen expected business rejections to let connection timeouts PASS.

**Passing criteria:** produces quantitative capacity diagnostics instead of raising JDBC timeouts indefinitely.

### Exercise L — Writing a Postmortem and Regression Test

A full-suite CI test fails 4/50 runs; the real bug is read-model lag combined with occasional `eventId` reuse from an earlier fixture.

Tasks:

1. Define the failure fingerprint and evidence IDs.
2. Prove source DB commit and consumer checkpoint occur at separate times.
3. Give every fixture its own `eventId` and `testRunId`.
4. Add an Awaitility deadline for eventual projections per contract.
5. Test duplicate redelivery with the same `eventId` to prove deduplication.
6. Rerun minimal reproduction and full-suite CI repeatedly, reporting real pass/fail ratios.
7. Write an incident report covering root cause, fix, validation, coverage, and limitations.
8. Never permanently skip the test or merely update baselines to turn CI green.

**Passing criteria:** yields a properly bounded regression test, explains prior flakiness clearly, and retains strong assertions to catch real consumer bugs.

## 25. Checklist for Investigating CI-Only and Full-Suite Failures

### 25.1. Immediately Upon Failure

- [ ] Captured **commit SHA, CI run ID, test class/method, and test phase**.
- [ ] Saved first failing JUnit XML/logs before rerunning.
- [ ] Captured exception class/root cause and error fingerprint, not merely `AssertionError`.
- [ ] Captured test-safe expected/actual values and HTTP/DB/correlation IDs.
- [ ] Captured runner OS/architecture and JDK/Gradle/Spring/Testcontainers versions.
- [ ] Captured Docker daemon version and image references/digests where needed.
- [ ] Zero JWTs, registry tokens, database passwords, Docker cert private keys, or PII logged.
- [ ] Distinguished **execution failure** from **zero tests executed**.
- [ ] Did not edit assertions or raise timeouts before preserving evidence.

### 25.2. Controlled Reproduction

- [ ] Ran single method, single class, sequential full suite, parallel full suite, and matching CI modes.
- [ ] Recorded pass/fail counts and failure fingerprints for each run.
- [ ] Varied one justified variable at a time or documented every change explicitly.
- [ ] Recorded random seeds, fixture IDs, timezones, locales, and profiles.
- [ ] Used **Gradle `--tests`** only after verifying source sets and test discovery.
- [ ] Checked Gradle test forks separately from JUnit class/method parallelism.
- [ ] Accounted for executors, Kafka listeners, and scheduled workers even when JUnit parallelism is OFF.
- [ ] When B FAILS after A, attempted minimal A→B reproduction.
- [ ] When failures require concurrency, kept the needed load/overlap in reproduction.
- [ ] Never concluded "it's fixed" from one or two passing reruns.

### 25.3. Spring TestContext and In-JVM State

- [ ] Understood when `ApplicationContext` is cached/reused across classes.
- [ ] Audited mutable singleton beans, static variables, and `ThreadLocal`s.
- [ ] Verified mock/stub reset lifecycles match the framework version.
- [ ] Did not abuse `@DirtiesContext` in place of DB/Redis/Kafka/S3 cleanup.
- [ ] Documented specific context-mutation reasons wherever `@DirtiesContext` is used.
- [ ] Verified System properties/feature flags are restored inside `finally`.
- [ ] Did not assume refreshing contexts resets static Java state.
- [ ] Ensured `@DynamicPropertySource` containers outlive cached `DataSource`s.
- [ ] Verified zero contexts point to stopped Docker ports/containers.
- [ ] Avoided self-invocation bypassing `@Transactional` Spring proxies.

### 25.4. PostgreSQL, Fixtures, and Transactions

- [ ] Used real PostgreSQL whenever proving transactions, locking, or constraints.
- [ ] Verified migrations ran against the target database/schema/version and completed.
- [ ] Gave fixtures dedicated tenant/SKU/`requestId`/`testRunId` namespaces instead of suite-wide literals.
- [ ] Committed seed data before HTTP servers or background threads read it.
- [ ] Did not assume test-managed rollbacks undo HTTP/`ExecutorService`/Kafka commits.
- [ ] Scoped queries by tenant/`testRunId`/`requestId`, never global table counts.
- [ ] Avoided `TRUNCATE` on shared schemas during parallel runs.
- [ ] Cleaned up test-owned rows in child-before-parent FK order.
- [ ] Refused to delete fixtures while background workers could still commit.
- [ ] Verified unique/idempotency constraints when contracted as business invariants.
- [ ] Verified business rejections roll back cleanly with zero orphan reservations/outbox rows.
- [ ] Matched per-task success IDs against persisted IDs and verified stock conservation.
- [ ] Never mapped SQL/connection/lock timeouts into business rejections.

### 25.5. Kafka, Redis, HTTP Stubs, and Object Storage

- [ ] Namespaced Redis keys by tenant/test run; never ran `FLUSHALL` on shared Redis.
- [ ] Verified cache invalidation/TTLs when DB fixtures change.
- [ ] Aligned Kafka `eventId`/`aggregateId` and consumer group policies with each scenario.
- [ ] Did not mistake `auto.offset.reset` for rewinding already-committed offsets.
- [ ] Observed consumer progress/checkpoints before final eventual assertions.
- [ ] Verified idempotent handling of duplicate/redelivered `eventId`s under at-least-once contracts.
- [ ] Never used `Thread.sleep` as proof of consumer completion.
- [ ] Never asserted zero async side effects purely from a short quiet window.
- [ ] Prevented fake HTTP servers from sharing FIFO response queues across parallel tests.
- [ ] Correlated HTTP requests by `requestId`/path instead of assuming arrival order.
- [ ] Isolated S3 object keys/multiparts per test and cleaned up by owner.
- [ ] Treated network timeouts after commit requests as **`UNKNOWN`** until reconciled.

### 25.6. Docker, Images, Networking, and Runner Resources

- [ ] Verified the Docker daemon is reachable by the JVM user, not just CLI presence.
- [ ] Matched Docker socket/TLS/`DOCKER_HOST` to topology and trust policy.
- [ ] Verified image pull auth, manifests/platforms, registry DNS/TLS, and rate limits.
- [ ] Recorded Docker runner OS/arch and image digests for reproducibility.
- [ ] Never treated `container STARTED` as `DB/Kafka READY`.
- [ ] Used `getJdbcUrl`/`getHost`/`getMappedPort` accurately from the JVM's network location.
- [ ] Set `TESTCONTAINERS_HOST_OVERRIDE` only when genuinely required.
- [ ] Synchronized container lifecycles with Spring context caching.
- [ ] Kept resource reaper/Ryuk enabled unless approved with alternative scoped cleanup.
- [ ] Measured CPU, RAM, disk, inodes, and GC pauses on CI-only timeouts.
- [ ] Inspected Hikari active/pending/idle metrics alongside DB connection/lock waits.
- [ ] Sized Gradle forks, JUnit parallelism, and container counts to runner quotas.
- [ ] Avoided host-wide `docker prune` or disabling TLS verification as quick fixes.
- [ ] Never granted host Docker sockets or cloud admin secrets to untrusted PR jobs.

### 25.7. Assertions, Logs, and Reports

- [ ] Verified JUnit tasks actually ran **`executed tests > 0`**, not `NOT_RUN`.
- [ ] Cross-checked HTTP responses/bodies against authoritative DB state.
- [ ] Asserted meaningful business error codes rather than generic 2xx/4xx ranges.
- [ ] Never substituted mock repository invocations for transaction commit proof.
- [ ] Awaited and checked every `Future`; never ignored exception causes.
- [ ] Never treated client timeouts/cancellations as guaranteed transaction rollbacks.
- [ ] Verified worker termination/quiescence before final DB readbacks.
- [ ] Matched async assertions to strong vs eventual consistency contracts.
- [ ] Avoided pinning unseeded UUIDs/timestamps or unguaranteed row orderings.
- [ ] Saved JUnit XML/HTML logs even on failure without masking red gates.
- [ ] Separated `FAIL_TEST`, `FAIL_INFRA`, `FAIL_SETUP`, `NOT_RUN`, and `INCONCLUSIVE` in reports.
- [ ] Kept secrets out of artifacts with appropriate access controls and retention.
- [ ] Verified fixes with minimal reproductions or deterministic fault injection.
- [ ] Preserved conservation, idempotency, and authorization assertion strength across fixes.
- [ ] Explicitly documented tested scope and unproven boundaries.

### 25.8. Closing an Incident

- [ ] Root cause backed by observed evidence rather than guesswork.
- [ ] Identified exact polluter test or unready dependency instead of saying "flaky."
- [ ] Applied targeted fixes for state, transactions, lifecycles, networking, or resources.
- [ ] Reran minimal reproduction and exact previously failing CI modes.
- [ ] Added regression tests or contract assertions to prevent recurrence.
- [ ] Did not hide failure history via rerun-until-green.
- [ ] Did not permanently quarantine or skip tests guarding critical invariants.
- [ ] Assigned owners, follow-up actions, and review triggers for image/runner/parallelism changes.

## 26. Summary: A Repeatable Investigation Methodology

Keep this reasoning chain in mind:

~~~mermaid
flowchart TD
    A[Detect CI/full-suite failure] --> B[Capture first-failure evidence]
    B --> C[Prove tests actually ran]
    C --> D[Verify Docker/DB/context readiness]
    D --> E[Matrix: single vs full, sequential vs parallel]
    E --> F[Minimal reproduction / controlled interleaving]
    F --> G[Reconcile response against authoritative state]
    G --> H[Classify leak, lifecycle, race, infra, or regression]
    H --> I[Fix right boundary and keep strong assertions]
    I --> J[Regression: minimal case and full CI suite]
    J --> K[Sanitized report + owners + follow-up]
~~~

A test that **PASSES alone yet FAILS in the full suite** points to shared state, context/container lifecycles, fixtures, scheduling, or capacity—never an excuse to scatter `@Order` or `@DirtiesContext` everywhere. A test that **PASSES locally yet FAILS in CI** requires comparing JDKs, Docker APIs, images, networking, mapped ports, migrations, timezones, credentials, and resource budgets before blaming business logic. A test that **flips between red and green** must preserve run IDs, seeds, and exception fingerprints rather than rerunning until lucky.

In the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, trustworthy evidence comes from **executed JUnit results, properly managed Spring TestContexts, real PostgreSQL Testcontainers, committed and isolated fixtures, transaction/rollback readbacks, HTTP/service contracts, Kafka/consumer checkpoints, and complete per-task outcomes**. For operations timing out after network calls, separate **client-observed failure** from **server-committed outcome** and reconcile by idempotency key before declaring a final result.

**Final rule:** Never fix a red test by weakening assertions, swallowing exceptions, adding unconditional sleeps, or skipping the suite in CI. Find **which boundary the first failure broke**, reproduce the triggering condition, fix the exact cause, and verify again in the very environment that failed. That is how you turn integration testing from a flaky pipeline into **a stable, diagnosable, and trustworthy suite of long-term maintenance evidence**.
