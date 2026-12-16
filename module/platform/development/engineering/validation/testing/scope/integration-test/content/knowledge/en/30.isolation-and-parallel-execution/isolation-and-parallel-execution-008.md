# Balancing Startup Cost Against Isolation

> **Chapter:** Isolation and Parallel Execution  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies; practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep test suites stable in CI.

## Learning Objectives

After this lesson, you can:

1. Distinguish **data isolation**, **Spring ApplicationContext state isolation**, **process isolation**, **database/schema isolation**, **broker/topic isolation**, and **container infrastructure isolation**.
2. Explain why spinning up a dedicated PostgreSQL container or Spring context for every test raises cost yet does not automatically prevent all forms of state leakage.
3. Build a simple **cost model** covering startup, migrations, fixture setup/cleanup, test execution time, and parallelism—without equating test count directly with CI duration.
4. Choose appropriate sharing scopes—**per-test fixtures**, per-class containers, Spring-cached contexts, or dedicated per-suite/job infrastructure—according to resource risk.
5. Write Spring Boot `RANDOM_PORT` + PostgreSQL Testcontainers integration tests with JUnit Jupiter and `@Execution(CONCURRENT)` using independent business keys and owner-scoped cleanup.
6. Avoid the `@Transactional`-on-test-thread trap when endpoints run on separate server threads, avoid `TRUNCATE` on shared databases, and understand real transaction commit/rollback semantics.
7. Know when `@DirtiesContext` resolves context state vs. when blanket usage slows the suite or masks poor fixture design.
8. Isolate Kafka topics/groups/event IDs, Redis namespaces/TTLs, WireMock request journals/scenarios, dynamic ports, schedulers/failpoints, and mutable singleton beans.
9. Use JUnit `@ResourceLock`/`@Isolated` or disable parallelism **only for unisolatable resources**, recognizing those locks do not synchronize across JVMs/CI runners.
10. Design a test matrix and evaluation process for flakiness, runtime/cost, CI resources, independence evidence, and scope of conclusions.

## 1. The Problem: Faster Does Not Automatically Mean Safer

An integration testing module may boot Spring Boot, PostgreSQL, Kafka, Redis, WireMock, migrations, and fixtures. Suppose there are 80 tests:

- **Approach A:** Every test boots a fresh `@SpringBootTest` context, PostgreSQL container, and runs migrations from scratch. Each test is more isolated in infrastructure, yet startup cost is huge.
- **Approach B:** The entire suite shares one database, one Kafka topic, and one WireMock server, with tests calling `DELETE FROM enrollments` or `resetAll()`. Startup is fast, yet parallel tests wipe each other's data and stubs.
- **Approach C:** Share **expensive, configuration-immutable infrastructure** at clear scopes, while generating dedicated `requestId`, `tenantId`, `courseId`, Kafka groups/topics, or namespaces per test, cleaning up by ownership, and isolating context/process or locking access for tests touching global config.

Approach C is usually a strong starting point, though **not an absolute rule**. Destructive migrations, failovers, global clock/static state mutations, or broker resets may still require dedicated containers/processes.

> **Core principle:** Share **startup cost** where tests cannot interfere with each other; isolate **mutable state** where test correctness is at stake.

### 1.1. Two Concepts Easily Confused

- **Reuse:** using the same instance/container/context across multiple tests to save time.
- **Independence:** Test A's outcome does not depend on Test B having run earlier, concurrently, or having failed.

Reuse is a resource-lifecycle decision; independence is **a property the tests must prove**. A reusing suite can stay independent when data/keys/side effects are separated cleanly. Conversely, starting a fresh context per test can still fail cross-contamination checks if all contexts hit a shared Redis DB, Kafka topic, or API sandbox account.

### 1.2. Symptoms of a Wrong Balance

| Symptom | Likely cause | Option to examine |
|---|---|---|
| Every test takes seconds despite 200 ms logic | Context/container/migrations recreated too often | Context caching, per-class/suite containers |
| Passes alone, fails when run in suite | Shared fixtures, singleton state, global cleanup | Unique business keys, state resets, narrower sharing |
| Fails only under JUnit parallelism | Cross-`DELETE`/`TRUNCATE`, WireMock `resetAll`, static gates | Per-test scoping or resource locks |
| Spring test hits a stopped DB container | Cached context retains `DataSource` pointing to old port | Align container–context lifecycles |
| Kafka consumer reads another test's record | Unisolated group/topic/key | Per-run group/topic + filter by event ID |
| Random Hikari pool timeouts | Parallelism exceeds connection budget | Pool sizing, reduce parallelism, split layers |
| CI Docker launches 20 PostgreSQLs at once and OOMs | Per-test/class containers everywhere | Cap parallelism, share by risk |
| `@DirtiesContext` appears on almost every test | Undesigned mutable shared beans/fixtures | Isolate test state rather than resetting entire contexts |

## 2. "Degree of Independence" Has Multiple Axes

You cannot summarize isolation with a single boolean "dedicated container or not." A test can be isolated at the database yet share a static mutable cache, or have a separate Spring context yet share a Kafka topic.

### 2.1. Six Axes to Evaluate

| Axis | Resources / scenarios | Boundary to protect |
|---|---|---|
| **Business data** | `enrollment`, `course`, `order`, `requestId` | Never read, delete, or overwrite another test's rows |
| **Transactions and connections** | PostgreSQL, Hikari, locks | Never hold locks/connections beyond expectations |
| **Spring context/bean state** | `@MockBean`, singleton caches, mutable beans | Never leak configs/probes/mocks across tests |
| **External state** | Kafka groups/topics, Redis keys, WireMock journals, provider sandboxes | Never consume/delete another test's events/cache/stubs |
| **Process/OS** | Static fields, ports, system properties, filesystem, clock | Never depend on scheduling or another JVM's state |
| **Infrastructure/CI** | Docker CPU/RAM, broker processes, DB volumes, runners | Never oversubscribe budgets or break shared resources |

### 2.2. Independent Fixtures Differ from Separate Databases

For two parallel tests:

```text
Test A:
    courseId = A-UUID
    requestId = A-UUID
    INSERT course_capacity(A, 1)
    POST /courses/A/enrollments

Test B:
    courseId = B-UUID
    requestId = B-UUID
    INSERT course_capacity(B, 1)
    POST /courses/B/enrollments

Shared:
    Spring ApplicationContext
    PostgreSQL Testcontainers process
    schema/migrations
    HTTP server instance

Independent:
    business keys, rows, HTTP requests, assertions, cleanup
```

There is no reason to spawn two PostgreSQL containers if the database handles row-level isolation and code/tests do not alter the whole schema. Yet if Test A runs `DROP TABLE course_capacity` to test a migration, sharing the schema is **no longer safe**.

### 2.3. Testing Independence with Three Questions

1. Reversing the order of A and B, does each test preserve its expected result?
2. Running A and B concurrently, do they ever share **mutable state**?
3. If A fails between setup and cleanup, can B still run properly?

If any answer relies on "A must run first" or "B must not wipe all rows," the suite has not achieved the desired independence.

## 3. Isolation Levels and Costs

| Level | Design | Startup/cost | Interference protection | When appropriate |
|---|---|---|---|---|
| L0 | All tests share state + global cleanup | Low | Very weak | Rarely suitable for parallel CI |
| L1 | Shared infra, **per-test business keys/fixtures** | Low | Strong with proper row-scoped code | Typical CRUD, HTTP/DB integration |
| L2 | Shared infra, reset/namespace per **test class** | Medium | Good when classes avoid global contention | Stateful adapters needing resets |
| L3 | Separate DB schema/tenant/topic namespace per test/class | Medium–high | Good for schema-scoped state | Migration/schema tests, multi-tenant |
| L4 | Separate Spring `ApplicationContext` or `@DirtiesContext` | High | Isolates bean/context state | Bean mutations, per-test configs |
| L5 | Dedicated DB/broker/container per class/test | High–very high | Protects destructive infra state | Schema drops, broker restarts, failovers |
| L6 | Dedicated process/CI worker/namespace | Highest | Isolates host/OS and broader resources | Stress/chaos/destructive cases |

Levels **are not strictly linear**. A fresh context can still hit a shared external database; a fresh DB can still share global Java static state. Choose independently along each axis based on real resources.

### 3.1. Just-Enough Isolation

For `POST /enrollments` + PostgreSQL:

- Distinct business row per `requestId`.
- Distinct resource row per `courseId`.
- Shared Spring TestContext and PostgreSQL container scoped to the test class.
- Tests do not alter Spring beans or truncate schemas.
- Cleanup executes `DELETE` strictly by test-owned keys.
- Assert committed state over HTTP/DB.

This typically suffices for interaction/transaction testing and parallel execution.

For migrations:

- A test verifying Flyway migrating **empty schema → new schema**.
- Tests intentionally altering schema versions/history or rolling back migrations.
- Sharing a database schema/container with CRUD tests crosses the wrong boundary.
- Use a dedicated schema/container with full cleanup.

For broker restarts:

- Tests intentionally stopping/restarting Kafka.
- Other tests consuming on the same broker will be disrupted.
- Use a dedicated broker/container or separate CI job/worker; a separate Kafka group ID **does not stop the broker from shutting down**.

## 4. A Cost Model Good Enough to Guide Decisions

Let:

- $N$: number of test methods.
- $C$: number of test classes.
- $T_c$: database/broker container startup time.
- $T_s$: Spring context startup time.
- $T_m$: migration/schema initialization time.
- $T_f$: per-test fixture setup + cleanup time.
- $T_b$: per-test business/assertion logic time.
- $P$: effective parallel workers.

Do not assume $T_c + T_s + T_m$ adds linearly in reality—some steps overlap or cache—yet the model exposes where costs concentrate.

### 4.1. Fresh Initialization for Every Test

A **sequential** estimate:

\[
T_{\text{fresh-per-test}}
\approx N (T_c + T_s + T_m + T_f + T_b)
\]

### 4.2. Sharing Containers and Contexts

When safe for the suite to share:

\[
T_{\text{shared}}
\approx T_c + T_s + T_m + N(T_f + T_b)
\]

For large $N$, the startup gap becomes huge. Yet if sharing induces flakiness or forces repeated reruns, **real engineering cost** can exceed the time saved.

### 4.3. Under Parallel Execution

You cannot simply divide sequential runtime by $P$:

- Hikari connections are bounded.
- PostgreSQL row locks create contention.
- Docker CPU/RAM and image pulls contend for resources.
- Spring contexts may be rebuilt across multiple JVMs/CI runners.
- HTTP client/thread pools cap simultaneous requests.
- Migrations, port allocation, and container lifecycles carry sequential parts.

A better estimate:

\[
T_{\text{parallel}}
\gtrsim T_{\text{critical startup}}
+ \frac{\sum (T_f+T_b)}{P_{\text{effective}}}
+ T_{\text{contention/retries}}
\]

where $P_{\text{effective}}$ is actual effective parallelism, not just the configured number.

### 4.4. Illustrative Calculation

Assume **purely for back-of-the-envelope estimation**, not as a benchmark:

| Component | Illustrative duration |
|---|---:|
| PostgreSQL container cold startup | 4 seconds |
| Spring context + migration | 3 seconds |
| Fixture setup/cleanup | 0.05 seconds/test |
| HTTP + assertions | 0.15 seconds/test |
| Test count | 50 |

Creating a context and container per test gives sequential time near:

\[
50 \times (4 + 3 + 0.05 + 0.15)
= 360\ \text{seconds}
\]

Sharing infrastructure/context with dedicated fixtures gives:

\[
4 + 3 + 50 \times (0.05 + 0.15)
= 17\ \text{seconds}
\]

Yet **17 seconds is not a promise**: context cache misses, connection pools, OS scheduling, cleanup, build-tool startup, and contention all apply. Base decisions on **real CI measurements** within allowed scopes, never treating examples as SLAs.

### 4.5. Indirect Costs of Failures

A fast test that flakes 10% of the time triggers CI reruns, blocks merges, and wastes manual debugging hours. A slower dedicated schema/container that catches defects reliably is often **cheaper**. Balancing is not just CPU seconds—it weighs:

- Non-reproducible failure rate.
- Time spent debugging failures.
- Docker/CI quotas and cloud spend.
- Blast radius when one test corrupts state.
- Suite scalability and parallelism headroom.
- Confidence in business/integration conclusions.

## 5. Real Lifecycles of Spring and Testcontainers Resources

### 5.1. Spring TestContext Cache

Spring TestContext Framework can **cache `ApplicationContext`** across test classes whose configurations are deemed equivalent, avoiding repeated bean graphs, servlet servers, DataSources, and migrations. However:

- Caching is **inside one test JVM process**, not automatically shared across Gradle/Maven forks or CI runners.
- Cache keys depend on configs, profiles, test properties, context customizers, mocks, and other metadata.
- Tests differing in properties/profiles/mocks spawn separate contexts.
- A cached context still holds **mutable singleton state** left by prior tests.
- Caching does not automatically reset database fixtures, Redis, or Kafka.
- Contexts can be evicted when cache capacity fills or when marked dirty.

To benefit from caching, keep unnecessary configuration differences stable; never assign a unique profile/property per test merely to pass a business key—use fixture IDs instead.

### 5.2. `@DirtiesContext`

`@DirtiesContext` tells Spring a test dirtied the context so it should not remain cached:

```java
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class DestructiveContextMutationIT {
    // Here the test intentionally alters context-level state.
}
```

Use it when a test genuinely alters context state that cannot be safely reset, or to tie context lifetime to a class-owned container. Never sprinkle it on every test because:

- Spring re-initializes the context after the class/test.
- DataSource pools, embedded web servers, and caches rebuild.
- Kafka listeners/schedulers may restart.
- Migrations/initialization may re-run.
- Impact hits the entire suite, not just one method.

If a test merely inserted an `enrollment` row, clean up by `requestId` rather than using `@DirtiesContext` to "clean the DB"—that annotation **does not** wipe an external database.

### 5.3. Testcontainers `static @Container`

```java
@Testcontainers
class EnrollmentIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
```

A `static @Container` managed by the JUnit Testcontainers extension has a **per-class lifecycle** (starts once for the class's methods, stops after the class). It is not a suite-wide singleton.

If Spring's cache reuses an `ApplicationContext` whose `DataSource` points to the just-stopped container, the next class hits `Connection refused`. Keep **container and context lifecycles compatible**: e.g., `@DirtiesContext(AFTER_CLASS)` when the class owns the container, or manage a suite-shared container that does not stop before contexts using it.

**Parallelism note:** The Testcontainers JUnit Jupiter extension has limitations under parallel test execution depending on version and environment. The JUnit parallel example in Section 8 **does not** use the `@Testcontainers` extension; instead it uses a **Spring-managed `@Bean @ServiceConnection`** container so its lifecycle aligns with the `ApplicationContext`, while test methods isolate via fixture IDs. Never conflate those two lifecycle models.

### 5.4. `@ServiceConnection` and Dynamic Properties

Spring Boot 3.1+ provides `@ServiceConnection` to derive connection details from supported containers:

```java
@Container
@ServiceConnection
static PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");
```

An alternative is `@DynamicPropertySource`:

```java
@DynamicPropertySource
static void postgresProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.datasource.url", postgres::getJdbcUrl);
    registry.add(
        "spring.datasource.username", postgres::getUsername);
    registry.add(
        "spring.datasource.password", postgres::getPassword);
}
```

Do not configure both mechanisms simultaneously without understanding precedence. Dynamic ports change per container; if a context caches across endpoint changes, Spring beans retain stale addresses. Specifically, `@DynamicPropertySource` can trigger cross-class caching mismatches when a base test config is reused across differing dynamic values; consider `@DirtiesContext` or explicit separation between contexts.

### 5.5. Reusable Testcontainers Are Not a CI Default

Testcontainers supports an opt-in **reusable containers** mode (depending on version/config) to skip cold starts in local development. However:

- Not automatically suitable for CI.
- Risks leftover state across runs.
- Container lifetime diverges from JUnit lifecycles.
- Requires ownership rules, cleanup, and disk quotas.
- Can make tests pass locally on stale schemas yet fail on clean CI.

Use test-owned container lifecycles and explicit CI cleanup unless governed by a controlled reuse policy. **Never** enable reuse indiscriminately to hide startup costs.

## 6. Choosing Sharing Scope Based on **Mutable State**

### 6.1. Usually Safe to Share

- Pulled PostgreSQL image, or a per-class container when tests use distinct rows.
- Spring context with stateless beans/services, without mutating singletons or test mocks.
- Dynamic-port HTTP test server shared within the class.
- Migrations applied once to the class-owned container schema.
- Randomly generated per-test business IDs, never stored in static globals.
- JDBC connection pool used inside proper transactions and released after requests.

### 6.2. Share Only with Explicit Ownership/Isolation

- Kafka broker: distinct event IDs, topics/groups, and offset policies.
- Redis: distinct key prefixes and TTLs.
- WireMock server: stub mappings, request journals, and scenario states that never reset peers.
- File storage: per-run temp paths/bucket prefixes.
- Schedulers/workers: job IDs and leases/failpoints keyed per job.
- System clock/config: an injectable `Clock` with scoped setup instead of global `TimeZone.setDefault`.

### 6.3. Prefer Dedicated Infrastructure or Serialization

- Destructive `DROP`/`ALTER` schema tests.
- Database/broker restart/shutdown tests.
- Tests mutating global ports/environment/system properties.
- Performance/soak/stress tests requiring an unnoisy environment.
- Failure-recovery tests disrupting networks or draining shared queues.
- Tests hitting a single external sandbox account that lacks namespace support.
- Tests exercising a truly global singleton that cannot be keyed.

**Business-key independence** covers many tests, yet does not make infrastructure-breaking operations safe.

## 7. Illustrative Problem: Course Seat Enrollment over HTTP and PostgreSQL

A course has `remaining=1`. Creating an enrollment flows from API to service, decrements capacity, and inserts into `course_enrollments` within one transaction.

### 7.1. Business Invariants

For each test-created `courseId`:

- Before request: `remaining=1`; zero enrollments.
- After valid request: HTTP `201 Created`, `remaining=0`, exactly one enrollment.
- When another valid request competes for the full course: HTTP `409 Conflict`, no second row inserted.
- Another test using its own `courseId` is completely unaffected.
- If a request fails before commit, the transaction rolls back.
- `requestId` is a logical command key; this minimal example enforces a unique constraint without **implementing full idempotent replay** (a separate policy is required if replaying the same key).

### 7.2. PostgreSQL Migration

```sql
CREATE TABLE course_capacity (
    course_id UUID PRIMARY KEY,
    remaining INTEGER NOT NULL
              CHECK (remaining >= 0)
);

CREATE TABLE course_enrollments (
    enrollment_id UUID PRIMARY KEY,
    course_id UUID NOT NULL
              REFERENCES course_capacity(course_id),
    request_id UUID NOT NULL UNIQUE,
    learner_sub VARCHAR(160) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
               DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_course_enrollments_course
    ON course_enrollments(course_id);
```

This migration belongs to the illustrative project and must run before tests via Flyway/Liquibase. Do not create a separate migration file as part of this lesson.

**Note:** Do not add `UNIQUE(course_id)` if the business permits multiple enrollments when capacity > 1. Constraints and cardinality must match the domain model.

### 7.3. Spring-Managed Transactional Service

```java
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record EnrollInput(String learnerSub) {}
record EnrollResult(
    UUID enrollmentId, UUID courseId, String state) {}

class CourseFull extends RuntimeException {
    CourseFull(UUID courseId) {
        super("Course has no seats: " + courseId);
    }
}

@Service
class EnrollmentService {

    private final JdbcTemplate jdbc;

    EnrollmentService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public EnrollResult enroll(
            UUID courseId, UUID requestId,
            String learnerSub) {

        int updated = jdbc.update("""
            UPDATE course_capacity
            SET remaining = remaining - 1
            WHERE course_id = ?
              AND remaining > 0
            """, courseId);

        if (updated != 1) {
            throw new CourseFull(courseId);
        }

        UUID id = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO course_enrollments(
                enrollment_id, course_id,
                request_id, learner_sub)
            VALUES (?, ?, ?, ?)
            """, id, courseId, requestId, learnerSub);

        return new EnrollResult(id, courseId, "ACTIVE");
    }
}
```

Under PostgreSQL `READ COMMITTED`, the conditional `UPDATE` prevents decrementing capacity past `remaining=0` across concurrent row updates, while `@Transactional` wraps both the decrement and `INSERT`. If `INSERT` fails, the entire transaction rolls back.

For a duplicate `requestId`, the unique violation raises a DB exception; this is **not** full API idempotency yet. Never send two requests with the same key when testing "two competing business intents" expecting `{201, 409}`.

### 7.4. Controller and HTTP Contract

```java
import java.util.UUID;

import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/courses")
class EnrollmentController {

    private final EnrollmentService service;

    EnrollmentController(EnrollmentService service) {
        this.service = service;
    }

    @PostMapping("/{courseId}/enrollments")
    ResponseEntity<EnrollResult> create(
            @PathVariable UUID courseId,
            @RequestHeader("Idempotency-Key") UUID requestId,
            @RequestBody EnrollInput input) {

        EnrollResult result =
            service.enroll(
                courseId, requestId, input.learnerSub());

        return ResponseEntity.status(HttpStatus.CREATED)
            .body(result);
    }

    @ExceptionHandler(CourseFull.class)
    ResponseEntity<ProblemDetail> full(CourseFull ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT, "Course full"));
    }
}
```

Production needs Spring Security, tenant/ownership validation, Bean Validation, and proper idempotency recording/replay. Accepting `learnerSub` from the request body is **strictly for synthetic tests**—never trust it as an authenticated identity in production.

## 8. JUnit Parallel: Shared Container, Independent Fixtures

### 8.1. Illustrative Design

This example chooses **one PostgreSQL container and one Spring ApplicationContext per test class**, while creating dedicated data per method:

- `@BeforeEach` generates `courseId`/`requestId` UUIDs and commits the fixture before sending HTTP requests.
- `@AfterEach` deletes only rows matching the method's `courseId`, child before parent.
- JUnit's default `PER_METHOD` lifecycle gives each invocation separate instance fields; never store fixture IDs in `static`.
- `@Execution(CONCURRENT)` lets methods run in parallel once Jupiter parallelism is enabled.
- Real API on `RANDOM_PORT`, real `@Transactional` service, real PostgreSQL engine.
- The container is declared as a **Spring bean** in test configuration; Spring Boot ties the container's lifetime to the `ApplicationContext`, preventing cached contexts from hitting a container stopped by the JUnit extension.

This scenario tests **cross-method fixture independence**; testing a race requires sending multiple requests against the same resource inside **another** dedicated test.

### 8.2. Reference Gradle Kotlin DSL Dependencies

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.flywaydb:flyway-core")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Depending on Flyway version, a separate PostgreSQL adapter module may be needed per dependency management/BOM. The project requires Section 7's migration and a real Spring transaction manager; never mock `JdbcTemplate` or repositories.

### 8.3. Complete Test Class at the HTTP + DB Boundary

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;

import org.testcontainers.containers.PostgreSQLContainer;

import static org.assertj.core.api.Assertions.*;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(EnrollmentParallelIT.DatabaseContainerConfig.class)
@Execution(ExecutionMode.CONCURRENT)
class EnrollmentParallelIT {

    @TestConfiguration(proxyBeanMethods = false)
    static class DatabaseContainerConfig {
        @Bean
        @ServiceConnection
        PostgreSQLContainer<?> postgresContainer() {
            return new PostgreSQLContainer<>(
                "postgres:16-alpine");
        }
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    // Jupiter default: PER_METHOD lifecycle.
    // Non-static fields; one fixture per method.
    private UUID courseId;
    private UUID requestId;

    @BeforeEach
    void seedOwnedFixture() {
        courseId = UUID.randomUUID();
        requestId = UUID.randomUUID();

        // JDBC outside @Transactional test -> commits fixture.
        jdbc.update("""
            INSERT INTO course_capacity(course_id, remaining)
            VALUES (?, 1)
            """, courseId);
    }

    private ResponseEntity<String> enroll(
            UUID key, String learnerSub) {
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("Idempotency-Key", key.toString());

        return http.exchange(
            "/courses/" + courseId + "/enrollments",
            HttpMethod.POST,
            new HttpEntity<>(
                new EnrollInput(learnerSub), headers),
            String.class);
    }

    private int remaining() {
        return jdbc.queryForObject("""
            SELECT remaining FROM course_capacity
            WHERE course_id=?
            """, Integer.class, courseId);
    }

    private int enrollmentCount() {
        return jdbc.queryForObject("""
            SELECT COUNT(*) FROM course_enrollments
            WHERE course_id=?
            """, Integer.class, courseId);
    }

    @Test
    void createOnlyAffectsItsOwnCourse() {
        ResponseEntity<String> result = enroll(
            requestId, "learner-it-unique");

        assertThat(result.getStatusCode())
            .as("courseId=%s requestId=%s", courseId, requestId)
            .isEqualTo(HttpStatus.CREATED);

        assertThat(remaining()).isZero();
        assertThat(enrollmentCount())
            .as("courseId=%s committed rows", courseId)
            .isEqualTo(1);

        UUID storedKey = jdbc.queryForObject("""
            SELECT request_id FROM course_enrollments
            WHERE course_id=?
            """, UUID.class, courseId);

        assertThat(storedKey).isEqualTo(requestId);
    }

    @Test
    void secondIntentIsRejectedWhenThisCourseIsFull() {
        ResponseEntity<String> first = enroll(
            requestId, "learner-it-first");
        ResponseEntity<String> second = enroll(
            UUID.randomUUID(), "learner-it-second");

        assertThat(first.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(second.getStatusCode())
            .isEqualTo(HttpStatus.CONFLICT);
        assertThat(remaining()).isZero();
        assertThat(enrollmentCount()).isEqualTo(1);
    }

    @AfterEach
    void cleanupOnlyOwnedFixture() {
        // Respects FK order and deletes only test-owned courseId.
        jdbc.update("""
            DELETE FROM course_enrollments
            WHERE course_id=?
            """, courseId);

        jdbc.update("""
            DELETE FROM course_capacity
            WHERE course_id=?
            """, courseId);
    }
}
```

### 8.4. What Is Proven — and What Is Not Proven

**Proven:** real HTTP over `TestRestTemplate`, real transactions/JDBC/PostgreSQL, 201/409 responses matching contract, committed rows/remaining matching fixtures; two test methods do not wipe each other's rows when using distinct course IDs.

**Not proven:** two concurrent SQL `UPDATE`s contending on the same row, multi-pod deployments, Kafka delivery, idempotent replay for **the same `requestId`**, auth/tenant isolation, p95 latency, or throughput under load. The second test sends two **sequential** requests within one method; never label it a concurrent oversell test.

When code adds outbox/events, add assertions by event ID/transaction boundary and clean up child rows within scope. If the API uses async workers, await worker completion before cleanup.

### 8.5. Why Does Whole-Table Cleanup Make Parallel Tests Flaky?

```text
Test A creates enrollment(courseId=A)
Test B creates enrollment(courseId=B)
Test A runs DELETE FROM course_enrollments;
Test B queries COUNT(B) -> 0, although B succeeded
```

Replace with `DELETE ... WHERE course_id=?`. `TRUNCATE CASCADE` in a shared schema can also wipe data in other tables unintentionally. Only if a test owns an exclusive DB is schema-wide cleanup valid, **and strictly within the DB the test genuinely owns**.

### 8.6. Enabling Jupiter Parallelism in a Controlled Way

Reference `junit-platform.properties` (documentation only—do not create files outside assigned targets):

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=same_thread
junit.jupiter.execution.parallel.mode.classes.default=same_thread
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
```

- When parallel is enabled, `@Execution(CONCURRENT)` opts eligible classes/methods into concurrency.
- Keeping classes sequential by default prevents starting too many containers/contexts simultaneously.
- With `@TestInstance(PER_CLASS)`, mutable instance fields can be **shared**, requiring separate state or locks/disabling concurrency.
- Gradle `maxParallelForks` raises **JVM process count**, distinct from JUnit threads in one process. Both layers multiply resource pressure.

## 9. Choosing Per-Method Fixtures, Per-Class Schemas, or Dedicated Databases

### 9.1. Per-Method Fixtures

The Section 8 approach: each method generates UUIDs and cleans up by exact keys. Low startup via shared context/container; fits standard API + DB integration when code mutates no global state or schemas.

### 9.2. Per-Class Schema

You can allocate a dedicated PostgreSQL schema per class, provided you synchronize:

- Migration target schema.
- JDBC/Hibernate default schema and connection search paths.
- Native queries, sequences, functions, and triggers.
- Hikari connection reuse and cleanup.
- Spring `ApplicationContext`/`DataSource` endpoints/configs.
- Worker threads, background jobs, and unclosed DB connections.

**Trap:** calling `SET search_path` on a pooled JDBC connection without resetting can cause request B to read schema A. Never assume `CREATE SCHEMA` automatically isolates the full stack. Schema-per-class fits migration/index tests needing isolated schemas, yet requires intentional provisioning and cleanup.

### 9.3. Per-Class Container

When tests intentionally `DROP TABLE`, alter Flyway schema history, restart PostgreSQL, or run state-breaking migrations, use a dedicated container/database per class with a matching context lifecycle. Startup cost exceeds per-method fixtures, yet safeguards against destructive side effects.

### 9.4. Per-Method Container

Some cases genuinely demand a blank DB per test method. Yet:

- `@Container` instance fields follow the Testcontainers extension's **per-method** lifecycle.
- Spring's context cache **does not** automatically spin up a fresh `DataSource` for each per-method container.
- `@DynamicPropertySource` is typically a `static` method bound at context startup, not easily swapped for per-method containers inside a cached context.
- For true per-method Spring environments, design explicit context recreation/dynamic registration and startup ordering—or test the JDBC adapter directly if a full web context is unnecessary.
- `@DirtiesContext(AFTER_EACH_TEST_METHOD)` is a **costly** option, not magic wiring for per-method containers.

### 9.5. Isolation Levels Do Not Stack Linearly

A fresh schema can still share a Spring singleton cache. A fresh context can still hit stale Redis keys. A fresh DB container can still hit a shared external sandbox account. Identify **every mutable boundary along the test path**, not just the database.

## 10. Transaction Rollback Does Not Create Cross-Thread Independence

### 10.1. `@Transactional` on the JUnit Thread

With `@SpringBootTest(RANDOM_PORT)`, the HTTP server executes on separate threads and transactions:

- Fixture `INSERT`s inside an uncommitted JUnit test transaction may be invisible to the server.
- JUnit rollback does not roll back transactions committed by the server.
- Long-lived JUnit transactions holding snapshots/locks skew assertions or stall the server.
- Mockito/repository persistence caches can fool tests into thinking the DB committed when only the persistence context updated.

Use committed fixtures and query committed DB state as in Section 8. `@Transactional` on JUnit helps single-thread service/repository tests, **not** as explicit cleanup in HTTP/broker tests.

### 10.2. `@Sql` Helps Only with Proper Isolation

`@Sql` scripts are handy for seeding/cleaning in TestContext. However:

- Script transaction modes and commits must be controlled.
- Unfiltered `DELETE FROM course_enrollments` is dangerous under parallelism.
- `TRUNCATE CASCADE` affects tables outside test scope.
- Fixed fixture IDs across classes cause unique constraint collisions.

With `RANDOM_PORT`, data must commit before HTTP calls. Under parallel tests, prefer runtime UUID fixture helpers or dedicated schemas rather than trusting global cleanup scripts just because they run "after the test."

### 10.3. DB Rollback Does Not Roll Back Remote Effects

Provider POSTs, Kafka publishes, Redis `SET`s, and filesystem writes sit outside the PostgreSQL transaction. If the test rolls back the DB while Test A's external side effect persists, Test B can be corrupted. Use namespaces/event IDs, idempotency keys, fake ledger cleanup, or dedicated dependencies.

### 10.4. Shared Lock Keys Can Hide Inside Services

Even when A and B use distinct `courseId`s, a service might update a global quota row, write a shared outbox sequence, or acquire a shared advisory lock. A "separate fixture" test is truly independent only after auditing **every mutated resource key**.

## 11. Test Isolation vs. Contending on One Resource Are Two Different Problems

### 11.1. Intentionally Use Distinct Resources When Testing Isolation

In Section 8, Test A uses `courseId=A` and B uses `courseId=B`. Neither operation **contends on the same seat row**; that is the right design when proving "parallel tests do not break each other."

Main oracles:

- Each test sees only records matching its own `courseId`.
- Cleaning up Test A never deletes B's data.
- A and B share no static mutable test state.
- Tests pass alone, in reversed order, and in a parallel suite.

### 11.2. Intentionally Share One Resource When Testing Oversell

When proving "two requests competing for the last seat cannot double-book," run two business requests **inside one dedicated test** against the same resource:

```text
Fixture of Test C:
  courseId=C (distinct from other tests' fixtures)
  remaining(C)=1

Two HTTP participants inside Test C:
  requestId=K1 -> course C
  requestId=K2 -> course C
  K1 != K2

Expected unordered outcomes:
  {HTTP 201, HTTP 409}

Expected after committed transactions:
  remaining(C)=0
  enrollmentCount(C)=1
```

Never split two participants of one race scenario across two separate JUnit methods; that depends on scheduler/ordering and destroys test independence. Spawn two HTTP clients/futures/barriers inside **one** method, with teardown awaiting all futures.

### 11.3. Placing Barriers at the Right Point

- **Gate before service transaction:** confirms two HTTP handlers reached the checkpoint, without guaranteeing SQL-level overlap.
- **Gate after `SELECT`, before `UPDATE`:** used when testing unsafe algorithms to reproduce check-then-act; requires two JDBC connections and deadlines.
- **Gate after `UPDATE` holding a row lock:** demanding both transactions pass the gate before commit easily deadlocks the harness because the losing transaction waits on the row lock.
- Release/await all gates and futures in `finally`; never clean up rows while HTTP requests still run.
- Assert DB state **post-commit**, not just response codes.

**Isolating from other tests** and **forcing intentional contention within one test** do not conflict; they operate at two different ownership levels.

## 12. JUnit Resource Locks and Splitting Classes When State Cannot Be Isolated

### 12.1. What Each Tool Protects vs. Leaves Unprotected

| Tool | Protects | Does NOT protect |
|---|---|---|
| `@Execution(SAME_THREAD)` | Disables parallelism within that Jupiter scope | External shared state across processes |
| `@ResourceLock("X")` | Nodes declaring lock `X` **within one Jupiter engine** | Other Gradle forks/CI runners |
| `@Isolated` | Class does not run concurrently with other classes in the same Jupiter engine | Shared Docker brokers/cloud sandboxes |
| `@DirtiesContext` | Prevents reusing a Spring context dirtied by a test | Out-of-context DB/Kafka/Redis cleanup |
| Dedicated schema/container | Isolates external DB/broker within chosen scope | Java static globals in the same JVM |
| Dedicated process/CI job | Isolates process/JVM and optionally resources/namespaces | A shared external provider account if still reused |

### 12.2. JUnit `@ResourceLock` for Legacy System Properties

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

class LegacySystemPropertyIT {

    @Test
    @ResourceLock(
        value = "legacy.systemProperties",
        mode = ResourceAccessMode.READ_WRITE)
    void temporarilyChangesGlobalFlag() {
        String old = System.getProperty("legacy.flag");
        try {
            System.setProperty("legacy.flag", "enabled");
            // Invoke legacy code relying on system property.
        } finally {
            if (old == null) {
                System.clearProperty("legacy.flag");
            } else {
                System.setProperty("legacy.flag", old);
            }
        }
    }
}
```

Other tests reading/writing the same property must declare the **exact same lock name** and matching mode so the scheduler coordinates them. Unannotated tests receive no protection. Across separate JVMs, this lock has no effect.

### 12.3. `@Isolated`

```java
import org.junit.jupiter.api.parallel.Isolated;

@Isolated
class LegacyClockMutationIT {
    // Isolated at the JUnit engine/class level.
}
```

Use when unrefactored global static/timezone/Clock mutations occur; still restore state inside `finally`. Prefer injecting `Clock` via Spring beans or fake clocks in separate contexts rather than mutating JVM-wide `TimeZone.setDefault`.

### 12.4. `@DirtiesContext` Is Not "Data Cleanup"

If a test creates an enrollment leaving a row in PostgreSQL, `@DirtiesContext` merely forces the Spring context to close and rebuild—it **does not delete the row** from the external PostgreSQL container.

Conversely, a mutable singleton bean altered by one test can break the next method even after DB rows are deleted. Match cleanup to the specific state layer; never conflate the two kinds of independence.

### 12.5. Disabling Parallelism Can Be the Right Decision

If a legacy feature mutates global state that cannot be safely namespaced or reset, running it sequentially via `@Isolated` or a dedicated CI job is better than forcing parallelism with `Thread.sleep`. Document **the reason, owner, and plan to eliminate shared state** rather than marking every test serial forever.

## 13. Kafka: Broker Cost and Message State Isolation

### 13.1. Sharing a Broker Differs from Sharing Topics/Groups

Starting a Kafka container is expensive. Producer/consumer tests can share a broker if:

- Topics, consumer groups, or namespaces are allocated per test/class.
- Every event carries unique synthetic `eventId` and `aggregateId`.
- Tests filter by exact key/`eventId`, rather than checking "topic has at least one record."
- Consumers are subscribed/assigned before triggering observed events, or offset policies match.
- Tests do not concurrently alter shared topic configs, retention, or ACLs.
- No test stops the broker or deletes active topics.

You can isolate topics per class/test, or share a topic with distinct event IDs and consumer groups when topic creation overhead hurts throughput. **Choose by contract and cost**: topic-per-method gives strong namespaces yet topic creation/metadata cleanup also consumes resources.

### 13.2. Dedicated Consumer Groups Alone Are Insufficient

Two tests with distinct group IDs on the same topic still see **each other's events** if `auto.offset.reset=earliest`. Hence:

```text
Test A:
  topic=integration.events.test-run-1
  group=consumer-A-UUID
  eventId=A-UUID
  aggregateId=A-UUID

Test B:
  topic=integration.events.test-run-1
  group=consumer-B-UUID
  eventId=B-UUID
  aggregateId=B-UUID

Each consumer:
  poll records
  filter by own eventId/aggregateId
  assert payload, key, schema, correlation
```

With shared topics, **filter semantically**. With per-test topics, manage namespaces, readiness, and cleanup—never delete a shared topic from one test.

### 13.3. Offsets and Readiness

- `auto.offset.reset=latest` starts at latest when a group has no committed offset; publishing **before assignment** causes consumers to miss the event.
- `auto.offset.reset=earliest` avoids missed records from late assignment, yet replays stale records on shared topics.
- Reading a Kafka record does not prove the business consumer committed its DB effect.
- Committing a consumer offset does not automatically prove the inbox/business transaction succeeded.
- Under redelivery, contracts may demand one **logical effect**, not a single physical Kafka record.

Pick explicit offset policies, assignment readiness, and business oracles—never `Thread.sleep` to guess consumer readiness.

### 13.4. When a Dedicated Kafka Broker Is Needed

- Broker restart, network partition, or failover tests.
- Destructive admin operations, topic deletion/partition mutations.
- Performance/soak/consumer-lag tests at fixed workloads.
- Tests needing clean logs and distinct retention policies.
- Cluster replication/partition leadership tests that a single broker cannot model.

Never share a chaos test's broker with other tests. Provision dedicated brokers within clear Docker/CI resource budgets and separate jobs.

## 14. Redis: Namespaces and TTLs Instead of `FLUSHALL`

### 14.1. Shared Redis Container, Separate Key Prefixes

Suppose one Redis service serves multiple tests:

```text
test A prefix: it:run-7:case-A:
  it:run-7:case-A:quota:course-A
  it:run-7:case-A:lock:course-A

test B prefix: it:run-7:case-B:
  it:run-7:case-B:quota:course-B
  it:run-7:case-B:lock:course-B
```

Tests can clean up **only owned keys**, keeping in mind `KEYS it:*` can block large datasets; in small test environments with dedicated prefixes, use tracked keys or `SCAN`/scoped cleanup. If the production key builder lacks namespacing, adding a prefix only inside test assertions provides **no real isolation**.

### 14.2. TTL Tests Must Respect Clock/Expiration Boundaries

If two tests share `session:test` and Test A sets a 100 ms TTL while B expects 30 s, tests flake. Dedicated namespaces prevent most collisions, though:

- The Redis server clock and event loop remain shared.
- Expiration runs via lazy/active expiry; asserting right at the millisecond cutoff is flaky.
- Await TTL expiry via Awaitility with a deadline rather than `Thread.sleep(100)` followed by asserting absence.
- If tests mutate Redis server configs/clocks or restart Redis, use a dedicated container.

### 14.3. Never Call `FLUSHDB`/`FLUSHALL` on Shared Redis

`FLUSHALL` wipes every DB in the Redis instance, breaking all tests. `FLUSHDB` wipes the entire current DB. Call them only on a Redis instance **exclusively owned by that test** with zero concurrent workers. When sharing, delete keys strictly by ownership.

## 15. WireMock: Stub Journals Are Shared Mutable State

### 15.1. What Can Leak Between Tests

A WireMock server holds:

- Stub mappings.
- Request journal.
- Scenario states (`STARTED`/second call).
- Global/default response behaviors.
- Ports/addresses and extension configurations.

Calling `wireMock.resetAll()` in Test A's `@BeforeEach` wipes stubs Test B just registered in parallel. Therefore, `resetAll` on a shared server is **unsafe by default**.

### 15.2. Choosing the Right Scope

| Situation | Option | Trade-off |
|---|---|---|
| Sequential tests inside one class | Class-scoped WireMock + `resetAll` before each test | Minimal startup; no parallel execution on same server |
| Parallel tests with distinguishable requests | Stubs keyed by test-specific path/header/key; filtered journal queries | Matching must prevent overlapping mappings |
| Tests needing exclusive stateful scenarios | Dedicated WireMock server per test/class or lock | Consumes ports/startup |
| Test resetting whole server | Exclusive scope or `@ResourceLock` across all JVM users | Does not protect cross-process shared servers |
| Real provider sandbox contract needed | Dedicated sandbox account/namespace | Rate limits, quotas, out-of-JVM cleanup |

### 15.3. Request-ID-Scoped Stub Pattern

```java
UUID requestId = UUID.randomUUID();

provider.stubFor(post(urlEqualTo("/v1/holds"))
    .withHeader(
        "Idempotency-Key",
        equalTo(requestId.toString()))
    .willReturn(
        aResponse().withStatus(201)
            .withHeader("Content-Type", "application/json")
            .withBody("""
                {"holdId":"HOLD-IT","state":"HELD"}
                """)));

// Invoke real HTTP client against dynamic WireMock base URL.
service.reserveWithProvider(requestId, courseId);

provider.verify(1, postRequestedFor(
        urlEqualTo("/v1/holds"))
    .withHeader(
        "Idempotency-Key",
        equalTo(requestId.toString()))));
```

This illustrative snippet requires a `WireMockServer provider`, dynamic URL/RestClient wiring, and test imports. If multiple stubs share a path with different headers, keep matchers specific and avoid deleting B's requests during cleanup. If unsafe, use dedicated servers or serialize.

### 15.4. Dynamic Ports and Context Caches

If each test starts a new WireMock server on a dynamic port while a cached Spring `RestClient` bean points at the old port, requests hit `Connection refused` or the wrong server. Keep endpoint injection and context lifecycles consistent:

- One WireMock server per context/class aligned with context lifetime.
- Or a fresh context when endpoints change (at startup cost).
- Or a client/provider adapter supporting properly scoped endpoints (if part of the system contract).

Never mutate a global `system property` to swap base URLs for one parallel test expecting already-initialized beans to rebind endpoints.

## 16. Schedulers, Failpoints, Singleton Beans, Filesystems, and Clocks

### 16.1. Schedulers + Background Workers

A `POST 202` test can launch an async worker. If `@AfterEach` deletes the job row right after HTTP 202, the active worker writes errors against a missing row.

Do this instead:

1. Generate a unique `jobId`.
2. Await terminal state or stop the worker per contract.
3. Ensure workers/futures completed or cancelled cleanly.
4. Clean up jobs, artifacts, and outbox/consumer state in FK order.
5. Never reset a global scheduler while other tests rely on it.

Tests intentionally altering scheduler/executor queue policies need separate contexts or scoped test hooks.

### 16.2. Static Mutable Failpoints Are Hazardous in Parallel

Wrong:

```java
static volatile boolean failNextPayment = false;

@Test
void failureCase() {
    failNextPayment = true;
    // If another test calls payment concurrently,
    // either test might trigger the failure.
}
```

A better design keys failpoints by `requestId` or `testRunId`:

```java
final ConcurrentMap<UUID, Boolean> injectedFailures =
    new ConcurrentHashMap<>();

void failNextFor(UUID requestId) {
    injectedFailures.put(requestId, true);
}

boolean shouldFail(UUID requestId) {
    return injectedFailures.remove(requestId) != null;
}
```

This illustrates ownership only; add cleanup and TTLs/deadlines in case requests never reach the failpoint. Never expose static test hooks where they could affect non-test application traffic.

### 16.3. `Clock` Instead of `TimeZone.setDefault`

Expiration/scheduling tests should inject `Clock`, controlled per context/fixture rather than altering OS/JVM time. Sharing a mutable singleton `Clock` across parallel tests still collides: use separate contexts, per-request clocks, or serial execution per policy.

Never mutate the system default timezone across concurrent methods. When forced to test legacy global behavior, restore in `finally` and use JVM-level locks/isolation; cross-process runs still require auditing shared external state.

### 16.4. Filesystem and Temporary Resources

JUnit `@TempDir` provides dedicated temp directories per test (by configuration/lifecycle). Use fixture paths rather than writing shared `/tmp/report.csv` or fixed outputs.

When uploading to S3-compatible storage, use synthetic bucket prefixes/object keys per run and clean up only that prefix; never wipe a shared bucket. File-lock, disk-quota, or destructive tests may require dedicated processes/containers.

## 17. CI Parallelism: Stacked Parallel Layers Amplify Total Pressure

### 17.1. Different Layers of Concurrency

In a pipeline, concurrency comes from more than `@Execution(CONCURRENT)`:

```mermaid
flowchart TD
    A["CI pipeline"] --> B["Parallel CI jobs / shards"]
    B --> C["Gradle/Maven test forks (JVMs)"]
    C --> D["JUnit Jupiter parallel worker threads"]
    D --> E["HTTP clients / async workers per test"]
    E --> F["Spring server threads"]
    F --> G["Hikari JDBC connections"]
    G --> H[("PostgreSQL / Kafka / Redis")]
```

With two Gradle forks, four JUnit workers per fork, and two concurrent HTTP requests per test, the app may see **more than eight** in-flight operations. Still, you cannot apply one simple multiplication across every pipeline: pools, queuing, JUnit scheduling, locks, and blocking govern actual concurrency.

### 17.2. Gradle `maxParallelForks` and Jupiter Workers

Reference configuration:

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    maxParallelForks = 2
}
```

And in Jupiter configuration:

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
```

These are **two independent knobs**:

- `maxParallelForks=2` allows Gradle up to two test JVM forks.
- `fixed.parallelism=4` configures Jupiter parallelism inside each JVM when enabled; it does not fix exact HTTP/DB request counts.
- Spring context caches are per-JVM, not shared across forks.
- Bean-managed PostgreSQL containers per context/fork do not merge into one CI-wide container.
- Docker/host CPU/RAM and DB connections can jump sharply when adding forks.

Dropping from 3 minutes to 2 minutes while introducing intermittent connection-starvation failures is a net loss.

### 17.3. Budgeting Shared Resources

Illustrative budget table:

| Resource | Budget to watch | Over-budget symptom |
|---|---|---|
| Docker/CI host | Concurrent containers, CPU, RAM, disk I/O | OOM, port/startup timeouts |
| Spring contexts | Context instances/cache misses | Long startups, pool proliferation |
| Hikari | Active/pending, `connectionTimeout` | Requests fail to acquire connections |
| PostgreSQL | `max_connections`, CPU, locks, WAL | Test-induced deadlocks/timeouts/slowness |
| Kafka | Topics/partitions/consumer groups, backlog | Metadata/rebalance lag |
| Redis | Memory/eviction/command latency | Flaky TTL tests |
| WireMock | Stub count, journal size, server threads | Mis-matched requests, heavy resource use |
| Test executor | Workers, queue depth, scheduled tasks | Barrier starvation |
| CI artifact storage | Logs/traces/screenshots, retention | High quotas/costs |

Never crank Hikari `maxPoolSize` up infinitely to "fix" timeouts: PostgreSQL caps connections and each connection costs memory/CPU. Reducing parallelism on heavy classes or grouping resource lifecycles is often more effective.

### 17.4. CI Shards Differ from JUnit Resource Locks

Two CI jobs on two workers may:

- Run independent PostgreSQL containers, avoiding DB contention.
- Share one cloud/sandbox provider, contending on accounts/quotas.
- Share one Kafka/Redis staging cluster, requiring per-job namespaces.
- Generate distinct UUIDs while colliding on a fixed external username/email.

`@ResourceLock` and `@Isolated` apply only within their Jupiter engine/JVM—they **do not** lock external provider accounts across CI jobs. If a dependency lacks namespacing, allocate one provider account per job or enforce explicit cross-process coordination.

### 17.5. Never Confuse Raising Parallelism with Reducing Total Work

If every test class boots its own PostgreSQL, running 10 classes concurrently does not eliminate 10 container startups and migrations—it piles them onto the host simultaneously. Proper context caching and fixtures cut **total work**, whereas concurrency only trims wall-clock within resource limits.

## 18. Measuring Runtime and Isolation with Evidence, Not Gut Feel

### 18.1. Three Suite Quality Metrics

1. **Wall-clock duration:** how long the pipeline actually takes, not summed method times.
2. **Resource cost:** CPU/RAM, container counts, peak connections, Kafka/Redis load.
3. **Test reliability:** flaky failure rate, setup timeouts, cross-test contamination, failure diagnosability.

A 30-second suite requiring frequent reruns can lose to a 45-second suite with trustworthy failures.

### 18.2. How to Measure a Change

Example change: moving from per-class PostgreSQL containers to a bean-managed container tied to Spring context lifetime.

For an A/B comparison:

- Keep test count, fixtures, JDK, Docker/runtime, and CI runner class equivalent.
- Count Spring context initializations, Testcontainers starts, and migrations.
- Measure wall-clock **multiple times** to smooth cold image pulls/caches.
- Track peak CPU/RAM and Hikari pending/acquisition metrics.
- Run with JUnit parallelism both on and off to expose shared-state bugs.
- Do not extrapolate API p95 latency from 1–2 integration tests; this optimizes **test suite runtime**, not production benchmarks.
- Check for tests that fail alone yet pass alongside other classes (or vice versa).

### 18.3. The "Reversed-Order" Test

For independent A and B, run:

```text
Sequence 1: A -> B
Sequence 2: B -> A
Sequence 3: A and B parallel
Sequence 4: A fails before cleanup; B still runs
```

Depending on the harness, testing "A fails before cleanup" may need fault injection or teardown simulation. The goal is uncovering ambiguous state ownership, **not** forcing every PR to run all permutations. For suites suspected of contamination, this is an invaluable diagnostic strategy.

### 18.4. Domain-Driven Thresholds

No universal rule like "80% shared containers" fits every module. Categorize instead:

- CRUD/HTTP transactional tests: favor fixture isolation + shared infra.
- Cross-service messaging: favor event namespaces + consumer group/topic isolation.
- Destructive migrations/failovers: favor dedicated schemas/containers.
- Global mutable JVM behaviors: favor refactoring; temporarily serial/isolated.
- Performance/soak: dedicated stable environment free from noisy neighbors.

Escalate isolation scope only when evidence shows lower scopes fall short or operational risk is too high.

## 19. Decision Table by Test Category

| Scenario | Safe to share | Must isolate | Reason |
|---|---|---|---|
| HTTP POST → PostgreSQL INSERT | Spring context, DB engine | course/request IDs, cleanup | Mutates only row-scoped state |
| Two requests competing for last seat | Context, DB engine | Test's course ID vs. other tests | Contention **inside** the test is intentional |
| Flyway migration from empty schema | Docker image/cache | Schema/database or container | DDL alters shared schema |
| Migration rollback/destructive | Minimal | Dedicated DB/container | Must not break CRUD tests |
| JPA cache/dirty bean test | DB if keys separate | Context/bean state | DB cleanup does not reset singletons |
| Kafka event producer contract | Broker if stable | Event IDs; group/topic namespaces | Avoid reading another test's events |
| Kafka broker restart | Docker host within budget | Dedicated broker/container | Restarts break all shared consumers |
| Redis TTL | Redis process | Key prefixes, TTL fixtures | Avoid key collisions |
| Redis `FLUSHALL` test | Never use shared instance | Dedicated Redis | Flush wipes the entire server |
| WireMock stateless endpoint | Per-class server | Request-specific stubs/headers | Never reset peer journals |
| WireMock scenario `resetAll` | Do not share in parallel | Dedicated server or serial lock | Mutates global scenario state |
| OAuth provider sandbox | Network client | Test-scoped account/tenant/credentials | Avoids rate-limit/token overwrites |
| Scheduler claiming rows | DB engine | `jobId`, owner, lease state | Parallel workers contend only when intended |
| Static default timezone | Test JVM if serial | Test lock/process or injected `Clock` | Global JVM state |
| File export | Filesystem root | `@TempDir`/object prefix | Prevents output overwrites |
| Hikari exhaustion test | App/DB only under controlled scope | Dedicated pool config/context or serial | Can cause peer tests to time out |
| Performance/load test | Never use PR shared test env | Dedicated environment/workload | Avoids noisy neighbors |
| Multi-pod race | **Intentionally** shared DB | Separate app instances, unique fixture | Verifies cross-instance locking |

### 19.1. Decision Tree

```mermaid
flowchart TD
    A["What resource will the test mutate?"] --> B{"Only business rows/keys?"}
    B -->|Yes| C["Unique IDs/namespace per test + scoped cleanup"]
    B -->|No| D{"Alters global config/schema/broker?"}
    D -->|Yes| E["Dedicated context/schema/container/process"]
    D -->|No| F["Map mutable Kafka/Redis/WireMock/job state"]
    F --> G{"Reliable namespace and cleanup?"}
    G -->|Yes| C
    G -->|No| E
    C --> H{"Parallel execution preserves invariants?"}
    H -->|Yes| I["Share startup, run parallel within budget"]
    H -->|No| J["Find shared key/lock; raise isolation or serialize temporarily"]
    E --> K["Pay startup cost only for high-risk group"]
```

This decision tree is a **heuristic**, not a substitute for contract analysis. For instance, a multi-pod race test intentionally shares a database and contends on one row inside a scenario; you cannot split each participant onto a separate database if you want to verify real DB coordination.

## 20. Debugging a Suite That Fails Randomly in Parallel

| Symptom | High probability | Check / fix |
|---|---|---|
| Passes alone, fails in suite | Shared fixture/static state | Log synthetic IDs, audit global cleanup |
| DB row vanishes randomly | Another test ran `DELETE`/`TRUNCATE` | Scope `DELETE` by owner; ban `TRUNCATE` |
| Duplicate key violation | Fixed IDs/emails/usernames | UUID per test; tenant namespace |
| HTTP 503/timeout in setup | Too many contexts/containers/low CPU | Lower forks, budget containers/readiness |
| `Connection refused` in later class | Cached context holds `DataSource` to stopped container | Align context/container lifecycles |
| All tests slow after adding `@DirtiesContext` | Context cache misses | Dirty only when context actually mutated |
| Unexpected events appear | Shared Kafka topic with weak filter | Filter by `eventId`/aggregate, separate group/topic |
| Periodic Kafka poll timeouts | Consumer assignment/offset race | Poll readiness, proper offset policy |
| WireMock sees 0/3 instead of 1 | Cross-test `resetAll` or stale port | Isolate server/journal, dynamic config lifecycle |
| Redis TTL test fails on busy runner | Key collision/expiration timing | Key prefixes, bounded polling |
| Job cleanup fails with FK error | Worker still running or wrong delete order | Await terminal state, child before parent |
| Deadlock only in parallel | Shared DB locks/global quotas | Lock ordering, per-resource fixtures |
| Hikari pool exhaustion | Tests hold tx/connections too long | Never gate inside tx; budget pool/parallelism |
| `@ResourceLock` ignores another CI job | Lock is Jupiter-engine-only | Cross-process namespaces/accounts |
| Same test fails on rerun | Missing cleanup / reusable container state | Clean DB state, own IDs, lifecycle |
| Port conflicts | Hard-coded ports across forks | Random ports/dynamic endpoints |
| Mock behavior leaks across methods | Shared mutable mocks/bean state | Per-test resets or separate contexts |
| Flaky in CI, fine locally | Noisy neighbors, OS scheduling, cold images | Reasonable deadlines + root-cause evidence |

### 20.1. Useful Diagnostic Log

```text
test=EnrollmentParallelIT.createOnlyAffectsItsOwnCourse
testRunId=<synthetic UUID>
courseId=<synthetic UUID>
requestId=<synthetic UUID>
springContextId=<safe context identifier>
postgresContainer=<test-owned container ID/redacted>
junitExecution=CONCURRENT
httpStatus=201
committedRemaining=0
committedEnrollmentRows=1
cleanupRows=1
result=PASS
```

On failure, log a safe error category, SQLSTATE, and last observed state. Never print database passwords, JWTs, real learner emails, or provider bearer tokens. Keep synthetic UUIDs in traces/logs per policy rather than turning them into high-cardinality metric labels.

## 21. Practice Lab: Cutting Startup While Preserving Independence

### 21.1. Context

A team has 60 integration tests for the Enrollment API:

- Every test creates its own PostgreSQL container + Spring context.
- Some tests use `@Sql` to wipe entire tables.
- 10 producer/consumer tests share one Kafka topic.
- Multiple tests hit one WireMock server and call `resetAll` before every test.
- CI runs 2 forks × 4 JUnit workers.
- Lately tests fail intermittently with missing data or missed Kafka events.

Requirement: **cut startup time without lowering confidence in business assertions**.

### 21.2. Redesign into Three Groups

**Group A — HTTP/PostgreSQL CRUD (e.g., 40 tests):**

- Stable Spring context/cache, container bean-managed per context/class.
- Dedicated `courseId`, `requestId` per test.
- Fixtures committed before HTTP, cleaned up by IDs after response.
- Never use `@Transactional` on tests to fake rolling back server transactions.
- Never `TRUNCATE` shared tables.
- Enable parallel methods once all mutable state along the test path is separated.

**Group B — Kafka/WireMock Integration (e.g., 15 tests):**

- Broker/server shareable per class/suite with explicit ownership.
- Namespaced topics/groups/event IDs; verify consumer readiness.
- Request-specific WireMock stubs or dedicated servers for stateful scenarios.
- Never call `resetAll` across parallel tests on a shared server.
- Await async effects/consumer commits before cleanup.

**Group C — Destructive Migrations/Failover (e.g., 5 tests):**

- Dedicated PostgreSQL/Kafka container or schema per class/test.
- Spring context never reuses endpoints of stopped containers.
- Run sequentially or in a dedicated CI job within budget.
- Clean up/drop only resources owned by Group C.

### 21.3. Back-of-the-Envelope Cost Comparison

Assume 4s per PostgreSQL startup, 3s per Spring context+migration, and 0.2s per test logic+fixture (illustrative only):

```text
Per-method fresh across 40 CRUD tests:
  40 × (4 + 3 + 0.2) = 288 seconds (sequential estimate)

Shared context/container for those 40 tests:
  4 + 3 + 40 × 0.2 = 15 seconds (sequential estimate)

Remaining 20 integration tests:
  isolation level chosen by risk, not forced shared
```

After redesigning, measure **actual CI wall-clock**, context initializations, container starts, resource peaks, and flaky rates. Never promise the pipeline will finish in exactly 15s, as the model omits Gradle startup, scheduling, and I/O.

### 21.4. Detailed Lab Steps

1. Inventory every mutable resource: DB tables/indexes/sequences, Kafka topics/groups, Redis keys, WireMock stubs/journals, schedulers, static state, ports, and filesystem.
2. For each test, label resources as **test-owned**, shared read-only, or shared mutable.
3. Replace fixed fixture IDs with test-scoped UUIDs; query by ID rather than whole-table `COUNT(*)` in parallel.
4. Rewrite `@Sql` cleanups not to wipe peer data, or move truncate-heavy scripts onto dedicated schemas.
5. Migrate CRUD tests to bean-managed PostgreSQL Testcontainers + stable contexts where suitable.
6. Separate schema/broker-breaking tests from the CRUD group.
7. Enable JUnit parallelism only for audited groups; keep destructive classes sequential.
8. For Kafka, assign `eventId` and consumer group/topic namespaces; verify both broker events and DB consumer effects in scope.
9. For WireMock, isolate scenario states or use request-specific stubs; never `resetAll` a shared server during concurrent tests.
10. For async flows, await terminal state before releasing resources.
11. Run each test alone, in reversed order, and in parallel to hunt down contaminations.
12. Measure startup costs and failure rates; adjust grouping based on evidence.

### 21.5. Completion Oracle

| Condition | Expected |
|---|---|
| A/B CRUD running concurrently | Both PASS, never seeing or deleting each other's data |
| A before B, B before A | Each test's outcome stays identical |
| One test fails before assertions | Peer fixtures stay intact; cleanup/lifecycle clear |
| Kafka producer test | Asserts only events matching its `eventId` |
| WireMock test | Journals/stubs never reset by peer tests |
| Destructive migration | Leaves CRUD test DB untouched |
| Container/context lifecycle | Zero `DataSource` references to stopped ports |
| Parallel load in CI | Zero self-inflicted OOMs or connection starvation |
| Suite runtime | Measured comparison against baseline |
| Flaky rate | Does not increase when reducing startup |

### 21.6. Self-Assessment Questions

1. Why does a dedicated container not automatically guarantee test independence?
2. What distinguishes sharing a container from sharing mutable fixtures?
3. When is a unique `courseId` enough, and when do you need a separate database/schema?
4. Why does `@DirtiesContext` not replace `DELETE`ing rows?
5. Does the Spring TestContext cache operate per JVM or across all of CI?
6. What is the lifecycle of a Jupiter extension `static @Container`?
7. Why can a cached context point to a stopped container?
8. When should you use Spring-managed `@Bean @ServiceConnection`?
9. What caveats apply to the Testcontainers Jupiter extension under JUnit parallelism?
10. Why does a non-static `@Container` not automatically update a cached `DataSource`?
11. Why does JUnit `@Transactional` not roll back HTTP server transactions?
12. When is `@Sql TRUNCATE` dangerous?
13. Why does a per-test UUID not automatically protect a global quota row?
14. Does a separate Kafka group prevent seeing another test's events?
15. When is a per-test topic worth its creation/cleanup cost?
16. Why can `auto.offset.reset=latest` miss events?
17. What happens when calling Redis `FLUSHALL` on a shared instance?
18. Why is WireMock `resetAll` unsafe on a concurrently used server?
19. Does `@ResourceLock` work across two Gradle forks?
20. When should you mark `@Isolated` instead of configuring suite-wide parallelism?
21. Why must scheduler tests await terminal worker state before cleanup?
22. What separates a concurrency integration test from a load test?
23. Does raising `maxParallelForks` always shorten wall-clock time?
24. Which metrics confirm startup optimization actually worked?
25. In parallel runs, why do failure reports need fixture IDs and error categories?

## 22. Checklist Before Optimizing Startup and Enabling Parallelism

### 22.1. Defining Goals and Boundaries

- [ ] I distinguish **cutting startup cost** from **proving independence**.
- [ ] Tests have clear business/integration targets (HTTP, DB, messaging, external clients).
- [ ] I know every state a test mutates, not just the primary entity.
- [ ] Every state has an owner: row, topic, group, key, stub, file, context, port.
- [ ] I specify resource scopes: test method, class, Spring context, JVM, CI job, or suite.
- [ ] I never assume a dedicated container means every external provider is dedicated too.
- [ ] Independent tests never rely on `@Order` or data left by another class.

### 22.2. Spring TestContext and Testcontainers

- [ ] Context caching is used when tests share equivalent config and avoid unsafe singleton mutations.
- [ ] I know the difference between per-class JUnit `static @Container` and per-context Spring-managed `@Bean @ServiceConnection`.
- [ ] Containers never stop while cached `ApplicationContext`/`DataSource` instances still reuse them.
- [ ] `@DirtiesContext` is used purposefully, not sprayed suite-wide to wipe data.
- [ ] Dynamic endpoints/ports are injected at the right lifecycle phase.
- [ ] Testcontainers reach readiness and complete migrations before HTTP requests arrive.
- [ ] When using the Testcontainers Jupiter extension, I verified parallel execution limits for the pinned version.
- [ ] Reusable Testcontainers are not enabled in CI without an ownership/cleanup policy.
- [ ] When per-method containers are needed, contexts/`DataSource`s are rebuilt properly rather than just swapping container instances.
- [ ] Different JVM forks/CI jobs are never assumed to share a Spring context cache.

### 22.3. Databases, Transactions, and Fixtures

- [ ] Every test uses synthetic UUIDs for tenant/course/`requestId`.
- [ ] `@BeforeEach` fixture setups commit whenever the HTTP server needs to read them.
- [ ] `@AfterEach` cleans up by owner, child-before-parent, never `DELETE`ing whole tables.
- [ ] Zero `TRUNCATE CASCADE` on shared schemas.
- [ ] `@Sql` scripts use proper transaction modes, ID ownership, and isolation.
- [ ] `@Transactional` on JUnit methods is never used as a rollback mechanism for server/worker threads.
- [ ] Query assertions read committed state rather than JPA first-level caches.
- [ ] Atomicity, unique constraints, and version guards match business invariants.
- [ ] Shared row locks, global quotas, and sequences are identified.
- [ ] Destructive migrations run inside dedicated schemas/containers owned by that test.
- [ ] Tests never delete fixtures while async workers or HTTP futures are still running.
- [ ] DB rollbacks are never assumed to roll back Kafka/Redis/provider side effects.

### 22.4. Kafka, Redis, WireMock, and Schedulers

- [ ] Kafka topics/groups/`eventId`/`aggregateId` are properly namespaced and filtered.
- [ ] Consumer assignment/offset policies guarantee observing the right events.
- [ ] Shared brokers/topics are never stopped or deleted under active peer tests.
- [ ] Consumer idempotency and outbox are asserted by logical effect, not just method calls.
- [ ] Redis keys carry per-test/run prefixes and sensible TTLs; never `FLUSHALL` shared instances.
- [ ] WireMock servers/journals/scenarios are never wiped via `resetAll` by concurrent peers.
- [ ] Outbound HTTP clients target the dynamic endpoint of the current context.
- [ ] Any external sandbox accounts/credentials have dedicated namespaces/quotas/cleanup.
- [ ] Schedulers/failpoints are keyed by job/`requestId`, never shared static booleans.
- [ ] Async tasks terminate before cleanup or context teardown.
- [ ] Temp files/bucket objects have dedicated paths/prefixes without overwriting shared outputs.
- [ ] Clocks/timezones are injected/isolated without mutating JVM globals in parallel.

### 22.5. JUnit Parallelism and CI Budgets

- [ ] Jupiter parallel execution is explicitly enabled before relying on `@Execution(CONCURRENT)`.
- [ ] JUnit `PER_METHOD`/`PER_CLASS` lifecycles are understood with mutable fields.
- [ ] `@ResourceLock`/`@Isolated` are used strictly for the Jupiter/JVM scope they actually protect.
- [ ] CI forks/runners use independent naming/ownership for shared external resources.
- [ ] I measure context/container startups, wall-clock duration, and resource peaks together.
- [ ] Parallelism does not starve Hikari, PostgreSQL, Kafka, or Docker.
- [ ] Destructive/chaos/stress tests are separated from shared-DB CRUD tests.
- [ ] Timeouts are never inflated infinitely to hide shared-state contamination.
- [ ] Tests are verified alone, in reversed order, and in parallel to catch hidden dependencies.
- [ ] On failure, CI reports include synthetic IDs, source, expected/actual, and safe error categories.
- [ ] Zero bearer tokens, passwords, API keys, session cookies, or PII leak into diagnostics.
- [ ] I compare runtime **and** flaky rate before and after optimization.
- [ ] I can clearly state which boundaries are isolated and which remain shared.

## 23. Takeaways

**Balancing startup cost against independence** does not mean guessing blindly between "one container per test" and "one shared database for everything." Separate **expensive infrastructure lifecycles** from **mutable data and state**: leverage Spring TestContext caching and Spring-managed containers where appropriate, while generating dedicated business IDs/fixtures, querying by owner, and cleaning up within exact scopes; reserve dedicated contexts, schemas, containers, or processes for destructive operations that cannot be safely isolated.

Running `@Execution(CONCURRENT)` can trim wall-clock duration, yet running multiple JUnit methods concurrently **does not** by itself prove a specific race condition or production throughput. Understand the boundaries of Spring context/container lifecycles, JUnit forks, Hikari connections, Kafka offsets, Redis keys, and WireMock scenarios. Whenever adding parallelism, measure **cost and reliability together**: cutting startup while increasing flakiness is not a sound optimization. A healthy integration suite is one that runs **alone, in reversed order, or in parallel within its stated scope**, produces identical business conclusions, and leaves clear diagnostic evidence in CI.
