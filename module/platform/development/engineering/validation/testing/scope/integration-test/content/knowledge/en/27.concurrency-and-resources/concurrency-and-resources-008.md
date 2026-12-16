# Separating Product Concurrency Bugs from Shared Fixture Bugs

## 1. Why Is a Parallel Test Failure Insufficient to Conclude a Product Race Condition?

A learning platform allows requests to enroll a learner into a course. Per the business contract, a `(tenantId, studentId, courseId)` tuple may be enrolled **only once**. When two requests arrive simultaneously, the product must handle write contention consistently: one enrollment record, one outbox signal for the enrollment event, and responses aligned with the idempotency or conflict policy.

In CI, an integration test for this scenario can fail for **two very different reasons**:

- **Real product concurrency bug:** two transactions both read “not yet enrolled” and both try to insert a row; missing unique constraints, locking, or conflict handling leads to two rows or two events.
- **Test suite shared-fixture bug:** Test A and Test B accidentally use the same `studentId`/`courseId`, the same idempotency key, the same Kafka group ID, the same export file, or the same mock server; one test alters the preconditions of the other.

There are also **test harness resource/lifecycle bugs**, such as a container stopping while Spring's context still holds connections, un-shutdown thread pools, unready consumers, or one test wiping shared data while another test uses it.

These three bug classes require different fixes. Turning off parallel runs may make the suite green without proving product logic is safe; adding locking to the application will not fix colliding test fixtures either. This lesson aims to separate them with evidence.

This lesson belongs to the **Concurrency and Resources** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. The module teaches **designing integration tests that verify real interactions across API, service, database, messaging, and external dependencies**, practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI runs.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **application races**, **cross-test fixture collisions**, and **shared infrastructure/test-context bugs**.
2. Design a test for a single business invariant with multiple concurrent requests intentionally sharing one fixture.
3. Design independent tests running in parallel over **distinct** fixtures with explicit namespaces and lifecycles.
4. Use JUnit 5, Spring Boot, Testcontainers, database transactions, latches/barriers, and post-commit oracles to verify the right boundaries.
5. Prove failures using request IDs, SQL rows/constraints, transaction timing, outbox events, and broker observations.
6. Know when to use `@ResourceLock`, `@Execution`, `@TempDir`, unique keys, and container-per-context; recognize each tool's limitations.
7. Build a controlled triage workflow to pinpoint root causes instead of “fixing” flakiness with `sleep`, bigger timeouts, or disabling all parallelism.

## 2. Two Independent Axes: Product Concurrency vs Suite Parallelism

There are four possible combinations:

| Requests Within One Test | Tests Running Simultaneously | Goal |
| --- | --- | --- |
| Sequential | Sequential | Verify baseline behavior |
| **Concurrent** | Sequential | Reproduce a product race without interference from other tests |
| Sequential | **Parallel** | Expose accidentally shared fixtures/resources |
| **Concurrent** | **Parallel** | Verify both layers once each is stable independently |

JUnit parallel execution running **multiple test methods/classes** simultaneously is one thing. A test spawning two HTTP requests inside one method via an executor is another. You can enable one while disabling the other.

For instance, test `enrollTwiceConcurrently` spawns two requests using the **same** `studentId` and `courseId` as an intentional collision to test product invariants. Two tests `enrollStudentA` and `enrollStudentB` accidentally reusing `studentId=42` is an unintended fixture collision.

**First question whenever seeing a “race”:** which two actors are contending, and were they *intentionally* sharing that data according to the test design?

### Three Ownership Layers to Declare Explicitly

| Layer | Example Owner | Safe Scope |
| --- | --- | --- |
| Business resource | Enrollment per tenant + student + course | Multiple business requests may contend intentionally |
| Test fixture | Student, course, tenant, job, and event IDs of one test | No other test may mutate or delete |
| Infrastructure | DB container, Spring context, Kafka topic, WireMock server, thread pool | Shared only when lifecycles and reset/cleanup are coordinated |

Never equate “shared DB container” with “shared fixture”. One `PostgreSQLContainer` can safely serve many parallel tests if row IDs, schemas, transactions, and cleanups are designed cleanly. Conversely, even two separate DB containers won't fix a product bug when two requests contend inside a single test.

## 3. Initial Symptoms and Competing Hypotheses

| Symptom | Suspect Product Race | Suspect Fixture/Harness Collision |
| --- | --- | --- |
| Two identical enrollment rows after two concurrent requests | Missing unique constraint, check-then-insert race | Two tests sharing fixtures skewed the count |
| `DuplicateKeyException` only during full suite run | Valid duplicate business requests need handling | `studentId` or cleanup was shared |
| Passes standalone, fails in parallel | Timing/load exposed a real race | Shared fixture/state, context cache, cross-stub reset |
| Total `count()` assertion fails | Two requests in one test wrote duplicates | Another test's rows inflated the count |
| Test A's API returns unexpected 503 | Circuit breaker or concurrent service bug | Test B swapped WireMock stubs/proxies on shared endpoint |
| Consumer misses message | Real concurrency/rebalance or backpressure | Two tests shared a Kafka group/queue or consumer wasn't ready |
| Exported file vanishes | Concurrent file write/delete race in product | Another test's `@AfterEach` deleted a shared directory |
| Test times out in CI | Deadlock/contention in product code | Container/pool/CPU overloaded by too many parallel tests |

Every symptom only generates **hypotheses**, not conclusions. Gather evidence on what each actor did, which resource they contended on, and which invariant broke.

## 4. Mapping the Contention Boundary Before Testing

```mermaid
flowchart TD
    S["Test method A"] --> F1["Fixture A: tenant, student, course, operationId"]
    S2["Test method B"] --> F2["Fixture B: tenant, student, course, operationId"]
    F1 --> R1["Request A1"]
    F1 --> R2["Request A2"]
    F2 --> R3["Request B1"]
    R1 --> API["Real application"]
    R2 --> API
    R3 --> API
    API --> DB[("PostgreSQL")]
    API --> O[("Outbox / broker")]
    A{"Which two requests intentionally share keys?"} -.-> R1
    A -.-> R2
```

In this diagram, **A1 and A2** intentionally share business keys to test idempotency or unique constraints. **B1** carries distinct fixtures so it never touches the same rows or alters A's counts.

A contention path should define:

- **Target:** `(tenant, student, course)` key or row version?
- **Read point:** existence checks, stock/seat quota reads, job status reads?
- **Write point:** INSERT, UPDATE, outbox INSERT, message publish, or object write?
- **Transaction boundary:** which transaction each HTTP request uses and when it commits?
- **Timing skew:** can callbacks/retries/messages run after the request returns?
- **Oracle:** one row or two, 201/200/409 responses, version increments, event count?

Without explicitly written invariants, a test might see two 201 responses and “pass” without knowing whether creating two rows is permitted or a bug.

## 5. Distinguishing a Concurrency Test from a Suite Isolation Test

**A product concurrency test** intentionally shares one fixture *strictly inside that single test*:

```text
testId = T-A
tenantId = tenant-T-A
studentId = student-T-A
courseId = course-T-A

request 1 -> enroll(tenant-T-A, student-T-A, course-T-A)
request 2 -> enroll(tenant-T-A, student-T-A, course-T-A)
```

**A suite isolation test** gives each test its own fixtures:

```text
test T-A: tenant-T-A / student-T-A / course-T-A / job-T-A
test T-B: tenant-T-B / student-T-B / course-T-B / job-T-B
```

Keep one test that runs concurrency **internally** to prove the product, and another running **multiple test methods/classes** to prove fixture isolation. Combining both prematurely makes failures harder to attribute.

### Data Naming Rules

Use UUIDs/ULIDs or atomic allocators to generate unique identifiers. Never rely solely on class names, second-precision timestamps, hardcoded sequence numbers, or `Thread.currentThread().getId()`. Thread IDs get reused, and a single test can run across multiple workers/processes.

```java
import java.util.UUID;

String testId = UUID.randomUUID().toString();
String tenantId = "tenant-" + testId;
String studentId = "student-" + testId;
String courseId = "course-" + testId;
String operationId = "enroll-" + testId;
```

If columns enforce length limits, pick a schema-fitting format. Link related unique IDs via `testId`/correlation IDs to simplify investigation.

## 6. Hidden Sources of Shared Fixtures Causing Collisions

Fixtures are more than rows created in `@BeforeEach`. Several forms of state outlive a single test method:

| Source | Why It Gets Shared Unintentionally | How to Control |
| --- | --- | --- |
| `static` mutable collections/counters | Shared JVM-wide across methods/classes | Avoid global mutable state; scope per test |
| Spring singleton beans | Context cache reuses beans across tests | Hold no per-request/test state; reset by owner if applicable |
| PostgreSQL rows/sequences | Multiple tests share schema/database | Distinct business IDs; query/clean up by ID |
| Fixed `@Sql` scripts | Inserts identical primary keys every test | Use unique fixture builders or isolated schemas |
| JPA second-level cache | Context/`EntityManager` caches stale state | Query in proper transactions; flush/clear when needed |
| WireMock stubs/scenarios | `resetAll` affects the entire server | Dedicated server or lock test resource |
| Kafka topic/group offsets | Consumers in same group split partitions | Per-suite/test group IDs/namespaces |
| RabbitMQ queues | Competing consumers share messages | Dedicated queue/binding for independent observation |
| Temp files | Fixed filenames, cross-cleanup | `@TempDir` or dedicated operation directories |
| Object storage | Shared bucket/prefix/key | Dedicated prefix per test/run |
| Redis/caches | Keys missing tenant/test namespace | Unique cache keys and proper TTL/cleanup |
| Executors/background tasks | Previous task still running when next test starts | Await completion, shut down by lifecycle |
| Circuit breaker registries | `OPEN` state carried over from another test | Separate registries/instances or owner-scoped reset |

**A shared resource can be valid.** The hazard is when one test **mutates, resets, destroys, or cleans up** state that another test simultaneously owns.

## 7. Controlling JUnit Parallel Execution: Know the Exact Execution Level

JUnit Jupiter can run tests across multiple threads when configured. Example enabling concurrent execution:

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
```

These settings change test scheduling; they **do not isolate fixtures automatically**. Inside a JVM, annotations fine-tune scope:

```java
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@Execution(ExecutionMode.SAME_THREAD)
class SharedFixtureLegacyIT {
    // Temporary workaround until state is separated.
}

@ResourceLock(value = "legacy-broker-admin",
              mode = ResourceAccessMode.READ_WRITE)
class BrokerAdminMutatingIT {
    // Locks named resource within the corresponding JUnit engine scope.
}
```

**Limits of `@ResourceLock`:** it coordinates tests only within that JUnit launcher/engine scope. It is **not** a distributed lock across two Gradle test workers, two JVMs, two CI jobs, or separate application deployments. Across processes, isolate resources, use real inter-process locks if unavoidable, or split jobs so they share no state.

`@Execution(SAME_THREAD)` on one class also does not stop it from overlapping with *other* classes sharing the same dependency. Lock the exact shared resource or eliminate fixture sharing from the start.

### Why Not Disable All Parallelism?

Sequential runs help **narrow down diagnostics**. Yet leaving `parallel.enabled=false` without fixing shared state leaves the hazard exposed across Gradle forks, CI shards, multiple application instances, and production. Never treat turning off parallelism as proof the product is race-free.

## 8. How `@TestInstance` and Test Order Affect Fixtures

By default, JUnit Jupiter usually creates a new test instance per method. With `@TestInstance(PER_CLASS)`, methods share instance fields; under concurrency, mutable fields get overwritten.

```java
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class ExampleIT {
    // Holding a mutable currentStudentId field and changing it across tests
    // lets concurrent tests read the wrong value.
}
```

`@BeforeEach` must never write a fixed file path, reuse the same business ID, or alter JVM-wide system properties expecting tests not to collide. `@Order` only specifies desired sequence; it does not make tests independent.

Prefer local fixture variables, immutable records, factories generating distinct IDs, and cleanup methods receiving the exact fixture scope created.

## 9. Spring TestContext Cache and Bean Persistence

Spring TestContext caches `ApplicationContext`s across classes sharing configuration. Reusing a context means reusing singleton beans, connection pools, async executors, HTTP clients, Kafka listeners, and registries.

Checklist:

1. **Does a service bean hold mutable per-request/test state?** If so, that may be a product bug since services are singletons.
2. **Did a test mutate a shared bean/stub?** If so, that is harness interference.
3. **Did static Testcontainers stop while a cached context still points to old ports?** If so, lifecycle mismatch.
4. **Do container and context live long enough together?** Per-class containers paired with cached contexts for later classes cause `Connection refused`.
5. **Is `@DirtiesContext` used judiciously?** It evicts cached contexts at a startup cost, yet does not delete external rows, topics, or buckets.

When sharing one context across tests, keep connection/container and listener lifecycles aligned. When each class owns separate infrastructure, ensure contexts follow that same lifetime.

## 10. Designing a Race Integration Test with Real HTTP and Database

Our running rule: **a learner cannot have more than one enrollment for the same course within the same tenant**.

Illustrative API contract:

- `POST /enrollments` with body `tenantId, studentId, courseId` and header `Idempotency-Key`.
- When two concurrent requests share the same idempotency key, the app replies per its replay policy: e.g., one `201 Created` and one `200 OK`, or `409 Conflict` if the contract rejects in-flight duplicates.
- The database ends with **exactly one** enrollment for that business key.
- The outbox has **exactly one** success event for that enrollment, regardless of attempts.
- If the app only returns conflict, the test accepts the published status yet never accepts two persisted rows.

Defense typically relies on a database unique constraint:

```sql
CREATE TABLE enrollments (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    student_id VARCHAR(80) NOT NULL,
    course_id VARCHAR(80) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uk_enrollment_business
        UNIQUE (tenant_id, student_id, course_id)
);
```

**Unique constraints are the final line of defense.** When two transactions both see “not found”, pre-checking with `SELECT` is never enough. The application must map exceptions/duplicates per API contract while preventing duplicate events/outbox rows.

### Two Contention Styles to Test Separately

| Style | Two Requests | Oracle |
| --- | --- | --- |
| Duplicate request | Same business key **and same idempotency key** | One effect, replay/conflict per policy |
| Two independent requests for same resource | Same business key, **different request/idempotency keys** | One winner or one conflict per contract; zero duplicates |
| Same user enrolling in two courses | Same student, different courses | Both succeed; no wrongful lock or fixture collision |
| Two tenants with identical internal IDs | Same student/course string, different tenants | No key collision when uniqueness includes tenant |

Never use one generic test for all of them. Request idempotency and business resource uniqueness are related yet distinct policies.

## 11. JUnit Example: Launching Two HTTP Requests Nearly Simultaneously

The sample uses Spring Boot 3.x, Java 17+, JUnit Jupiter, `TestRestTemplate`, and illustrative application types `EnrollmentRepository`, `OutboxRepository`, `EnrollmentRequest`, `EnrollmentResponse`. The learner's app needs `POST /enrollments` and both repositories. This is an **integration test skeleton** to integrate into a real application before running.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class EnrollmentConcurrentIT {

    @Autowired TestRestTemplate http;
    @Autowired EnrollmentRepository enrollmentRepository;
    @Autowired OutboxRepository outboxRepository;

    @Test
    void twoDuplicateRequestsCauseExactlyOneBusinessEffect()
            throws Exception {
        String suffix = UUID.randomUUID().toString();
        String tenantId = "tenant-" + suffix;
        String studentId = "student-" + suffix;
        String courseId = "course-" + suffix;
        String idempotencyKey = "request-" + suffix;

        // Tenant/student/course fixtures created and COMMITTED
        // in app setup (never relying on test-managed rollback).
        createCommittedFixture(tenantId, studentId, courseId);

        var body = new EnrollmentRequest(
                tenantId, studentId, courseId);

        var executor = Executors.newFixedThreadPool(2);
        var ready = new CountDownLatch(2);
        var start = new CountDownLatch(1);

        Callable<ResponseEntity<EnrollmentResponse>> call = () -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Start gate timed out");
            }

            var headers = new HttpHeaders();
            headers.set("Idempotency-Key", idempotencyKey);
            return http.exchange("/enrollments", HttpMethod.POST,
                    new HttpEntity<>(body, headers),
                    EnrollmentResponse.class);
        };

        try {
            Future<ResponseEntity<EnrollmentResponse>> first =
                    executor.submit(call);
            Future<ResponseEntity<EnrollmentResponse>> second =
                    executor.submit(call);

            assertTrue(ready.await(5, TimeUnit.SECONDS),
                    "Both workers must reach the start gate");
            start.countDown();

            var result1 = first.get(10, TimeUnit.SECONDS);
            var result2 = second.get(10, TimeUnit.SECONDS);

            // Example contract accepting 200/201 for replay.
            Set<Integer> accepted = Set.of(200, 201);
            assertTrue(accepted.contains(result1.getStatusCode().value()));
            assertTrue(accepted.contains(result2.getStatusCode().value()));

            // Query repository after requests finish.
            assertEquals(1, enrollmentRepository.countByTenantIdAndStudentIdAndCourseId(
                    tenantId, studentId, courseId));
            assertEquals(1, outboxRepository.countEnrollmentCreatedFor(
                    tenantId, studentId, courseId));
        } finally {
            start.countDown(); // prevent stuck workers on precondition failure
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(5, TimeUnit.SECONDS));
            cleanupCommittedFixture(tenantId, studentId, courseId);
        }
    }
}
```

**How to read the example:**

- `createCommittedFixture` and `cleanupCommittedFixture` are illustrative project helpers implemented using real application transactions; they are not built into Spring.
- Both callables **intentionally** share `body` and `idempotencyKey` **inside the same test**; this differs from two separate test methods sharing fixtures.
- `CountDownLatch` launches both client threads close together. It **does not guarantee** both database transactions hit the exact read/write step simultaneously; deterministic race reproduction needs a narrow synchronization seam in the service, proxy, or DB test.
- Future timeouts stop CI from hanging forever and aid deadlock tracing; these are **test harness** timeouts, not client/server timeout replacements.
- `Set.of(200, 201)` matches only the chosen replay contract. If the API specifies `409` on duplicate requests, adjust the oracle accordingly.
- The test method **must not** carry `@Transactional` because requests run on separate server threads/transactions; test-thread rollbacks will not undo server side effects.
- Cleanup must wait for workers to finish; never delete tenant/student/course while requests remain active.

To adapt this into a real test, add request/response validation and valid schema/domain fixtures. Ensure cleanup assertions never mask the original business error when multiple exceptions occur (e.g., via dedicated extensions/lifecycles or recording secondary failures).

## 12. Proving Overlap at the Target Check Point

A simultaneous `start.countDown()` only creates an opportunity for a race; the scheduler might run request A to completion before B hits the DB. If the test passes, the honest conclusion is “no violation observed in this run”, not “every interleaving is safe”.

Options for greater determinism:

1. **Test synchronization seam:** hook active only under a test profile, placed right after reading “enrollment absent” and before writing; both requests meet at the barrier and proceed. Changes execution timing without altering business decisions.
2. **Database locking orchestration:** coordinated transactions/latches holding locks and commits when testing isolation/locking.
3. **Repeated stress:** many attempts/batches with fresh data to surface rare schedules; great for discovery, does not replace deterministic tests.
4. **Model-based/property testing:** generate concurrent sequences and verify invariants across schedules; log seeds to reproduce.

### Caution When Adding Barriers to Test Code

Placing a barrier **inside a transaction holding a row lock** can block the second request before it reaches the barrier, creating a test-induced deadlock. Place seams thoughtfully based on the target point, use short timeouts, and guarantee release in `finally`. Never ship test hooks into production paths where they could affect security or behavior.

Conceptual flow:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as PostgreSQL
    participant Gate as Test barrier

    A->>DB: SELECT enrollment (absent)
    B->>DB: SELECT enrollment (absent)
    A->>Gate: Reach injection point
    B->>Gate: Reach injection point
    Gate-->>A: Release
    Gate-->>B: Release
    A->>DB: INSERT / commit
    B->>DB: INSERT / conflict
    Note over DB: Invariant: only 1 enrollment, 1 outbox
```

A system with proper constraints and transactions may still return a conflict to one request, per contract. Assertions must check **both responses and final committed state**.

## 13. The Strongest Oracle: Post-Commit Business Invariants

For a two-enrollment race, verify at least four oracles:

1. **Response:** accurate HTTP status/body for every caller, zero unhandled 500s.
2. **Database:** exactly one row for the business key, zero duplicates or lost updates.
3. **Outbox/messaging:** exactly one logical event for the operation if contracted; redeliveries may happen, so consumers must be idempotent.
4. **Audit/trace:** distinct request IDs distinguishing callers and transaction ordering on failure.

A test asserting `repository.count() == 1` can fail because the repository holds rows from another test. Always filter by your own `tenantId`, `studentId`, `courseId`, or `operationId`.

Example SQL oracle:

```sql
SELECT COUNT(*)
FROM enrollments
WHERE tenant_id = :tenant_id
  AND student_id = :student_id
  AND course_id = :course_id;

SELECT COUNT(*)
FROM outbox_events
WHERE tenant_id = :tenant_id
  AND event_type = 'EnrollmentCreated'
  AND aggregate_id = :enrollment_id;
```

Depending on schema, `outbox_events` may track event IDs differently from aggregate IDs; query per contract. **One outbox row** does not guarantee Kafka consumers receive a single physical delivery: brokers redeliver. Under at-least-once semantics, assert final effects/idempotency rather than demanding a single physical broker delivery unless explicitly guaranteed.

## 14. Test Thread Transactions Do Not Cover Request Threads

A common trap:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Transactional
class BadConcurrentIT {
    @Test
    void test() {
        // Fixture INSERT inside uncommitted test-managed transaction.
        // HTTP request runs a transaction on a different server thread.
        // Server may not see the fixture.
    }
}
```

When a test class uses `@Transactional`, the test method's transaction belongs to the test thread. HTTP requests execute on web server threads with separate transactions; they do not “inherit” the test transaction. Therefore:

- Fixtures needed by the server must **commit before sending requests**.
- Post-HTTP queries must use a transaction/connection seeing those commits.
- Automatic test rollbacks do not revert side effects committed on server threads.
- Cleanup must delete by fixture ID in an appropriate transaction, or use isolated test DBs/schemas.
- When calling services directly from an executor, give each task its own Spring-proxied transaction; never share non-thread-safe `EntityManager`/JDBC connections across tasks.

A test can fail with `EntityNotFound` because its fixture was uncommitted even though the product has zero races. That is a textbook **test harness bug**.

## 15. Isolation Levels, Locks, and Unique Constraints: Test the Right Layer

Not all database races are identical:

| Phenomenon | Example | Typical Mechanism |
| --- | --- | --- |
| Duplicate insert | Two requests create the same enrollment | Unique constraint + conflict handling |
| Lost update | Two requests edit progress; later overwrites earlier | Optimistic locking/version or atomic update |
| Write skew | Two transactions read shared condition, write distinct rows, breaking invariant | Serializable isolation or explicit constraint/lock |
| Deadlock | Two transactions lock rows in reverse order | Consistent lock ordering, transaction retry per policy |
| Double consumption | Two workers claim the same `PENDING` job | Atomic claim/lease, `FOR UPDATE SKIP LOCKED` when fitting |
| Quota oversell | Two requests decrement remaining seats | Atomic conditional update or locking/constraints |

### Atomic Update Example for Quotas

```sql
UPDATE course_capacity
SET seats_available = seats_available - 1
WHERE tenant_id = :tenant_id
  AND course_id = :course_id
  AND seats_available > 0;
```

Affected row count 1 means a seat was claimed; 0 means no seats remain or row missing. Two callers cannot both “succeed” when one seat remains if backend and transactions are sound. Tests seed `seats_available=1`, run two API calls, await commits, and assert **one** success and final seats = 0.

Do not blame everything on isolation levels. Uniqueness invariants are usually protected best by unique constraints. Raising isolation to `SERIALIZABLE` carries overhead and serialization failures requiring retry logic; tests must verify exception handling and transaction rollbacks.

## 16. Separating Product Races from Fixture Bugs with a Controlled Matrix

A diagnostic procedure using four runs:

| Experiment | In-Method Request Concurrency | Suite Parallelism | Fixture | Purpose |
| --- | --- | --- | --- | --- |
| **A: baseline** | No | No | Fresh/unique | Confirm basic business path works |
| **B: product-race** | Yes | No | One shared fixture per test intentionally | Verify product invariant free from other tests |
| **C: suite-isolation** | No | Yes | Distinct fixture per test | Expose unintended shared fixture/harness state |
| **D: combined** | Yes | Yes | Distinct per test; requests contend internally | Verify real CI conditions |

Interpretation:

- **B fails, C passes:** suspect product race or concurrency test instrumentation; inspect DB locks and request timelines.
- **B passes, C fails:** look first for shared fixtures, WireMock resets, static state, or context/container lifecycles.
- **Both B and C fail:** likely two independent bugs; isolate one boundary at a time.
- **A fails:** basic setup/fixture or app logic is unstable; do not draw concurrency conclusions yet.
- **Only D fails:** resource limits under load, subtle cross-test coupling, or rare schedules; inspect pools and logs by run ID.

This table **narrows hypotheses** rather than giving rigid causal proof. A rare race might not fire in B with few runs. Capture seeds, worker counts, CPU contention, SQL logs, and fault timelines.

## 17. Signs of Fixture Collisions in Spring/JUnit

Faulty fixture builder example:

```java
@BeforeEach
void setup() {
    studentRepository.save(new Student("student-001"));
    courseRepository.save(new Course("course-001"));
}

@AfterEach
void tearDown() {
    studentRepository.deleteAll(); // Dangerous on a shared DB!
}
```

When two tests run simultaneously, both insert the same IDs. When one finishes, `deleteAll()` wipes the other test's data. The second test fails with `404` or a foreign-key violation, obscuring the teardown bug.

Safer pattern:

```java
record EnrollmentFixture(String tenantId,
                         String studentId,
                         String courseId) {}

EnrollmentFixture createFixture() {
    String suffix = UUID.randomUUID().toString();

    // Fixture service writes and commits suffix-scoped rows.
    return fixtureService.createCommittedEnrollmentPrerequisites(
            "tenant-" + suffix,
            "student-" + suffix,
            "course-" + suffix);
}

void cleanup(EnrollmentFixture fixture) {
    // Delete only rows owned by this fixture in FK order,
    // after workers/consumers have finished.
    fixtureService.deleteCommittedFixture(fixture);
}
```

The `fixtureService` helpers here are **project-built application/test-support code**, not built-in Spring APIs. Key point: the returned fixture owner travels with the test and cleans up strictly by its own keys. When teardown fails, log the operation ID and cleanup error instead of silently wiping whole tables.

## 18. Using `@TempDir` to Avoid File Races Across Runs

A PDF or CSV export test can report “file contents corrupted” when two tasks write `build/output/report.csv`. This could be a product bug if production requests share a path, or a fixture bug if tests share a hardcoded path instead of injecting separate storage roots.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ExportIsolationTest {

    @Test
    void eachOperationOwnsASeparateDirectory(@TempDir Path root)
            throws Exception {
        Path jobA = Files.createTempDirectory(root, "job-");
        Path jobB = Files.createTempDirectory(root, "job-");

        Path resultA = jobA.resolve("report.csv");
        Path resultB = jobB.resolve("report.csv");

        Files.writeString(resultA, "student-A");
        Files.writeString(resultB, "student-B");

        assertNotEquals(resultA, resultB);
        assertEquals("student-A", Files.readString(resultA));
        assertEquals("student-B", Files.readString(resultB));
    }
}
```

This illustrates the fixture mechanism rather than a full export-service integration test. Integration tests must configure the Spring bean's storage root **before context initialization** (`@DynamicPropertySource` or test bean overrides) or pass an operation directory via the API if supported, then assert the service wrote inside that root.

`Files.createTempDirectory` creates unique directories atomically. Building paths with timestamps/UUIDs and checking `Files.exists()` before writing still suffers check-then-act races; use `CREATE_NEW` or safe protocols when overwrites must be prevented.

**JUnit cleanup** of `@TempDir` tracks test lifecycles; if a worker writes files after the test method returns, the root may delete early. Await Futures/job statuses before teardown.

## 19. Testcontainers: Share Brokers/Databases Without Colliding Namespaces

Sharing a container across a suite saves startup time, provided **container liveness** and **resource ownership** are explicit.

### PostgreSQL

- Sharing one DB/schema with uniquely ID'd rows works as long as tests avoid global truncates/resets.
- If running migrations/DDL or full-table locks, use isolated schemas/containers or serialize on that resource.
- Test-thread transaction rollbacks never undo server-side requests.
- Connection pools are bounded. If parallel suites demand too many connections, timeouts come from harness resource contention rather than business code races.

### Kafka

- Sharing topics/group IDs across two tests splits partitions among consumers in the group; one test may miss its own events.
- New groups with `auto.offset.reset=earliest` won't erase old committed offsets of reused groups; topics also keep historical records.
- Use per-suite topics with distinct event + group IDs, or per-test topics for strict isolation. Clean up by owner.
- Await listener partition assignment before publishing when contracts require subscribers ready.
- Tag outbox/event payloads with distinct `testId`/`eventId`s for filtering instead of asserting total topic counts.

### RabbitMQ

- Two consumers on the same queue compete; neither is guaranteed to receive every copy.
- Use separate queues/bindings per test for independent observation.
- Never delete shared exchanges/queues in one test's `@AfterEach`.

### Spring Context and Container Lifecycle

If the Testcontainers extension stops a static container after a class while a cached Spring context still holds client connections to it, the next class fails. Align context/container lifetimes or place `@DirtiesContext` at boundaries. Never create per-method containers while reusing a cached context with stale endpoints.

## 20. WireMock, Redis, and Circuit Breakers: Fake Resources Race Too

A common example:

```java
@BeforeEach
void setup() {
    sharedWireMock.resetAll();
    sharedWireMock.stubFor(get(urlEqualTo("/catalog/c-42"))
            .willReturn(aResponse().withStatus(200)));
}
```

If Test A is mid-call when Test B executes `resetAll()`, A gets 404 from WireMock—easily mistaken for an HTTP client race. Similarly:

- Test B trips Catalog's circuit breaker `OPEN`, making Test A fail fast.
- Test B runs `flushAll()` on Redis while Test A reads cache keys.
- Test B mutates JVM-global system properties like `user.timezone` or `spring.profiles.active`.
- Test B swaps a singleton `Clock` or feature-flag bean under another test.
- Test B enables a Toxiproxy toxic on a shared connection.

Fixes:

1. Use dedicated servers/registries/cache namespaces, or exact `@ResourceLock`s within **one JVM** when shared state cannot be separated.
2. Never reset an entire resource while other tests still use it.
3. Match stubs using distinct paths, headers, or operation IDs.
4. Before a test, verify dependencies are at a healthy baseline; afterward, ensure no owned toxics/stubs remain.
5. Wait for background calls to finish before resetting stubs.

A 404 from WireMock does not prove the Catalog service returned 404; inspect the request journal and active mappings at that timestamp.

## 21. Cleanup Collisions Often Look Like Product Deadlocks

Suppose two tests share `tenant-A`. Test A creates an enrollment and waits for the outbox consumer. Test B finishes, calls `deleteAll()`, and Test A hangs forever waiting for the DB projection. Symptoms look like timeouts or fake deadlocks.

Investigate:

- Did Test A log “consumer received event”?
- Did the DB row exist right before Test B ran cleanup?
- Do correlation IDs from both tests overlap?
- Did Test B invoke a global delete/reset?
- Were Test A's workers/background tasks still running during B's cleanup?
- Is Test A's `Awaitility` predicate scoped by `eventId` or counting the whole table?

**Teardown is part of the test lifecycle and can introduce concurrency bugs.** Every test must know exactly what it owns and avoid deleting data belonging to unfinished tasks or other tests.

### Avoiding Cleanup Contention on Foreign Keys

When multiple tables have foreign keys:

1. Wait for async workers/consumers to finish or stop safely.
2. Delete test-owned outbox/projection rows if policy allows.
3. Delete enrollments matching this test's tenant/student/course fixture.
4. Delete test-owned course/student/tenant rows in dependency order.
5. Close containers/contexts only when no authorized tests remain.

Never assume `@AfterEach` runs if the JVM is hard-killed; CI needs namespaces, TTLs, or ephemeral environments so subsequent runs stay clean.

## 22. Resource Saturation Under Load Differs from Data Races

Running 40 tests in parallel can exhaust:

- JDBC connection pools.
- HTTP connection pools.
- Executor threads and queues.
- Kafka consumer slots/partition assignments.
- File descriptors and ephemeral ports.
- Docker CPU/memory or startup slots.
- WireMock or test-server thread pools.

For example, 20 requests contending for 10 JDBC connections can trigger pool acquisition timeouts even when enrollment code has a valid unique constraint. Conversely, missing unique constraints still create duplicates even with a 2-connection pool.

### How to Distinguish

| Symptom | Resource Contention | Product Logic Race |
| --- | --- | --- |
| `CannotGetJdbcConnectionException` under many tests | Pool saturation or unready DB | Not proof of duplicates |
| Two duplicate rows for same business key | Cannot be explained by pool alone | Broken write invariant / missing constraint |
| Timeouts grow with worker count | CPU/pool exhaustion | Could also trigger rare interleavings |
| Raising pool size makes test pass | Alleviated saturation | Does not prove invariants hold |
| SQL unique violation from two tests sharing fixture ID | Fixture collision | Or product conflict if requests intentionally shared |
| Transaction deadlock | Code lock ordering | Or tests locking shared fixtures/setup |

Inspect connection metrics, thread dumps, request timelines, SQLSTATE, lock waits, and resource configurations. Never raise timeouts indefinitely to force green suites; that only delays discovering bugs.

## 23. Stress and Repeated Runs While Staying Diagnosable

Races depend on execution order. One passing run proves little; yet running 10,000 times and calling it “flaky” gives zero clues either.

Log per batch:

- `testRunId`, `batchId`, worker/JVM ID, JUnit test name.
- Concurrency level and iteration count.
- Business fixture IDs and operation IDs.
- Timestamps before/after HTTP, DB commit, outbox publish, consumer commit.
- Response statuses, root exceptions, SQLSTATE/constraint names.
- Server/container/client endpoint identifiers, pool usage, and thread names.
- Seeds or barrier phases if using controlled scheduling.

Create fresh fixtures per iteration; never reuse `studentId` after a failed iteration without cleanup. When any run fails, keep full diagnostic artifacts for reproduction instead of letting auto-retries wipe evidence. Keep sensitive data out of logs/artifacts.

### Stress-Based Root-Cause Isolation Workflow

1. Run sequential baseline with fresh fixtures.
2. Run internal concurrency in one test, sequential suite.
3. Scale requests inside one test within controllable pool/DB limits.
4. Run multiple independent tests in parallel with isolated fixtures.
5. Compare errors, timelines, and resource metrics.
6. Place barriers at read/write boundaries when deterministic interleavings are needed.
7. After fixing, replay the exact failing schedule/fixture and verify final invariants.

**Never** treat passing iteration counts as formal proof that all schedules are safe. Concurrency tests give empirical evidence over observed schedules; DB constraints and algorithms provide the correctness guarantee.

## 24. Separating Product Bugs from Test Bugs via an Evidence Chain

A diagnostic report should look like:

```text
Test method: EnrollmentConcurrentIT.twoDuplicateRequests...
Run ID: 5fd8...
Request IDs: req-A, req-B
Fixture: tenant=..., student=..., course=...
HTTP: A=201, B=201
SQL: SELECT before insert (both read no row)
DB commit: two distinct enrollment rows
Constraint: missing unique business key
Outbox: two distinct EnrollmentCreated events
Control: a separate nonconflicting enrollment succeeds
Cleanup: only fixture of this test removed
Conclusion: product race under two concurrent requests
```

A fixture-collision report looks different:

```text
Test A: ExportIT.exportCourse...
Test B: EnrollmentIT.enrollStudent...
Both use tenant=demo, course=c-42 (fixture fixed globally)
Test B teardown called deleteAll() while A awaited projection
DB row disappeared before A completed
Run A alone: pass; run B alone: pass
After unique fixtures and scoped cleanup: parallel suite pass
Conclusion: test harness fixture interference
```

Never jump to conclusions just because an exception name contains “Concurrent”, “Optimistic”, or “Timeout”. Determine **who shared what, whether sharing was intentional, and which boundary broke**.

## 25. Given–When–Then Matrix for an Integration Test Module

| Case | Given | When | Then |
| --- | --- | --- | --- |
| Happy path | Enrollment absent, unique fixture | One POST | One row/outbox, 201 |
| Duplicate idempotent | One test-owned fixture, same idempotency key | Two simultaneous POSTs | One business effect, status per policy |
| Concurrent conflict | One fixture, two distinct request IDs | Two POSTs on same business key | One winner/constraint handles, zero duplicates |
| Seat capacity | Only one seat left | Two students enroll concurrently | One succeeds, quota non-negative |
| Lost update | Initial row version 1 | Two competing updates | Final version/value per policy |
| Suite isolation | Two tests with distinct fixtures | Run in parallel | A and B outcomes independent |
| Fixture collision control | One test tries shared teardown | Other test still running | Harness detects/forbids `deleteAll` |
| Async cleanup | Consumer hasn't acked | Test prepares teardown | Await completion or cancel cleanly; no premature delete |
| Kafka isolation | Two distinct topics/groups | Publish interleaved events | Each test sees only its own events |
| WireMock isolation | Two stubs keyed by run ID | Concurrent calls | Test A's reset never breaks B |
| Spring context lifetime | Container stays alive across context | Multiple classes run | Zero stale endpoint connections |
| Resource pressure | Small pool, many requests | Concurrent run | Failure classified as pool timeout, not race |
| CI shard isolation | Two JVMs on one runner | Run integration tests | No unauthorized sharing of files/queues/DB fixtures |

## 26. Practice Exercise: Decoding a “Flaky Duplicate Enrollment”

### Context

The dev team receives a bug report: `EnrollmentConcurrentIT` passes 100% standalone, yet fails randomly when the suite runs concurrently in CI. Sometimes the API returns 409, sometimes row counts equal 2, and occasionally the consumer misses an event.

### Tasks

1. Define the `UNIQUE (tenantId, studentId, courseId)` invariant and HTTP contract for duplicate/idempotent requests.
2. Record JUnit parallel class/method configs and Gradle worker/CI shard counts.
3. Build a fixture builder issuing unique tenant/student/course/event IDs per test.
4. Write an HTTP test actively sending two requests sharing the business key (using `CountDownLatch` and finite deadlines).
5. Query PostgreSQL in an independent transaction, checking rows, outbox, and response codes.
6. Add another single-request test with a separate fixture; run both in parallel and assert zero cross-interference.
7. Audit teardown for `deleteAll`, `TRUNCATE`, static mutable state, shared WireMock resets, shared Redis flushes, or duplicate Kafka group IDs.
8. Toggle `@Transactional` on and off on the test method; explain uncommitted fixture visibility differences. Do not keep the broken test setup beyond reproducing.
9. Have workers process an erroring event and a healthy event interleaved; verify retries/offsets/acks and side effects per event ID.
10. Send multiple calls for the same enrollment with two distinct idempotency keys; check DB uniqueness and conflict semantics.
11. For load-only failures, measure connection pools, thread counts, and container CPU/memory to separate exhaustion.
12. Write a diagnostic report classifying product bug, fixture collision, context lifecycle, or resource pressure with concrete evidence.
13. After fixing the root cause, re-run baseline, product-race, suite-isolation, and combined runs.

### Self-Assessment Questions

1. Is a test sending two requests with the same `studentId` a fixture bug or the point of a concurrency test? What else do you need to know?
2. Why does enabling `junit.jupiter.execution.parallel.enabled=true` not prove the product handles concurrent HTTP requests safely?
3. Can `@ResourceLock` lock across two CI jobs in separate JVMs?
4. Why does `@Transactional` on a test method fail to make fixtures visible to HTTP server threads?
5. Why is `repository.count() == 2` insufficient to conclude the product created duplicates?
6. Which invariants do unique constraints solve; do they replace all optimistic locking?
7. How do two Kafka consumers sharing a group across two tests distribute events?
8. Why can `@AfterEach deleteAll()` cause another test to time out instead of reporting a fixture error?
9. Does `start.countDown()` guarantee two transactions reach the DB read point simultaneously?
10. When tests fail only on busy CI workers, what data separates races from connection pool exhaustion?
11. When the HTTP server already returned 202 while the consumer still runs, what milestone must cleanup wait for?
12. Why avoid using span IDs or current timestamps as idempotency keys?
13. Does `@DirtiesContext` erase PostgreSQL data or Kafka offsets?
14. When tests pass after disabling parallelism, what conclusions are valid and what remains unproven?
15. Where is the boundary between two requests intentionally contending inside one test and two tests accidentally sharing data?

## 27. Checklist Before Adding Concurrency Tests to CI

- [ ] Clearly distinguish request concurrency from JUnit/Gradle/CI parallelism.
- [ ] Document business invariants and status/error contracts before writing tests.
- [ ] Shared business keys inside one concurrency test are intentional.
- [ ] Separate test methods/classes use distinct tenant/student/course/job/event IDs.
- [ ] Fixture setup commits before server/worker threads need to read.
- [ ] Cleanup deletes only test-owned rows/files/objects/broker resources after async tasks stop.
- [ ] Never run `deleteAll`, `TRUNCATE`, or `resetAll` on resources still used by other tests.
- [ ] Spring beans/contexts hold no unauthorized mutable test state.
- [ ] Container lifetimes align with Spring TestContext caching and client connections.
- [ ] Confirmed JUnit `@ResourceLock` covers only the exact scope it manages.
- [ ] Concurrent requests use start coordination and finite Future/Awaitility timeouts.
- [ ] Never use `Thread.sleep` to guess two transactions overlapped.
- [ ] When deterministic reproduction is needed, barriers sit at exact boundaries with timeouts.
- [ ] Assert HTTP outcomes, database commits, unique constraints, and outbox effects.
- [ ] DB assertions always filter by exact test fixtures/business keys.
- [ ] Broker consumers are ready; topic/group/queue namespaces are properly isolated.
- [ ] Temp files and object storage use distinct roots/prefixes/operation IDs.
- [ ] Measured pools/threads/containers when failures occur only under load.
- [ ] Executed baseline, product-race, suite-isolation, and combined scenarios.
- [ ] Logs capture `requestId`/`testRunId`/SQLSTATE/`eventId` for triage without exposing sensitive data.
- [ ] Never use bumped timeouts or disabled parallelism as a permanent fix without identifying root cause.

## 28. Summary

A concurrent integration test can fail because **the product broke an invariant**, because **tests accidentally shared fixtures**, or because **infrastructure/harness lifecycles were mismanaged**. These causes produce deceptive look-alike symptoms: duplicate keys, timeouts, missing rows, lost messages, or wrong responses. Separating them requires pinning down **which requests intentionally contend on a business resource**, **which tests must stay independent**, and **which post-commit oracles verify state**.

In the integration testing module, JUnit, Spring TestContext, Testcontainers, PostgreSQL, messaging, and isolated IDs provide the foundation to prove this. Start with a baseline, trigger internal concurrency on dedicated fixtures, run independent tests in parallel, and combine both. Preserving request/event IDs, logs, timelines, unique constraints, and owner-scoped cleanup pinpoints whether bugs live in the product or the suite, keeping CI stable without masking real races.
